"""Replay adapted from VeriBench 75b16df tests/cassettes/*v1.0.yaml and tests/test_doi_verification.py."""
import json
import pytest
from medsci_forge.l0_adapters.literaturev1 import verify, read_jats
from medsci_forge.l0_adapters.cachev1 import LiteratureCache

PMID = "31452104"
DOI = "10.12345/article.1"  # donor's synthetic parser fixture, never queried
SUCCESS = {"result":{"uids":[PMID],PMID:{"uid":PMID,"title":"Molegro Virtual Docker for Docking."}}}


@pytest.mark.parametrize("status,payload,expected", [
    (200, SUCCESS,"resolved"), (429,{"error":"rate limit"},"unverified"),
    (200,{"result":{"uids":[]}},"unresolved"), (200,{"result":{}},"unverified"),
    (200,b"<html>invalid</html>","unverified"), (503,{"error":"unavailable"},"unverified")])
def test_recorded_response(status, payload, expected):
    body = payload if isinstance(payload,bytes) else json.dumps(payload).encode()
    result = verify(PMID, live=True, transport=lambda _: (status,body))
    assert result["status"]["exists"] == expected
    assert result["status"]["supports"] == "unverified"


def test_doi_cache_and_offline(tmp_path):
    cache = LiteratureCache(tmp_path/"cache.sqlite")
    def transport(_):
        return 200, json.dumps({"message":{"DOI":DOI,"title":["fictional fixture"]}}).encode()
    assert verify(DOI, live=True, transport=transport, cache=cache)["source"].identifier == DOI
    def unexpected(_):
        pytest.fail("unexpected provider call")
    assert verify(DOI, live=True, transport=unexpected, cache=cache)["status"]["exists"] == "resolved"
    assert verify(DOI, transport=unexpected, cache=cache)["status"]["exists"] == "unverified"


def test_located_passage():
    # Reuse donor's synthetic DOI. The text below is explicitly fictional.
    xml = f"<article><front><article-meta><article-id pub-id-type='doi'>{DOI}</article-id></article-meta></front><body><sec><title>Results</title><p>Fictional fixture.</p></sec></body></article>".encode()
    source = read_jats(xml, [DOI])
    assert source.passages[0].origin == "extracted"
    assert source.passages[0].locator == "Results, ¶1"
    assert source.passages[0].excerpt == "Fictional fixture."
    assert source.exists == "unverified"
    with pytest.raises(ValueError, match="identifiers differ"):
        read_jats(xml,[PMID])


@pytest.mark.parametrize("status,body,expected", [
    (404,b"", "unresolved"), (429,b"", "unverified"), (503,b"", "unverified"),
    (200,b"not json","unverified"), (200,b'{"message":{}}',"unverified")])
def test_doi_failures(status, body, expected):
    assert verify(DOI, live=True, transport=lambda _: (status,body))["status"]["exists"] == expected
