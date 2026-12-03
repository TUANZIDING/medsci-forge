"""Adapted from VeriBench 75b16df scripts/verify_pmid.py, scripts/verify_doi.py
and src/workers/fulltext_reader.py. Only identifier resolution and JATS extraction.
"""
from datetime import UTC, datetime
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import urlopen
from xml.etree import ElementTree as ET
import json
import os
import re
from uuid import uuid4

from medsci_forge.l1_ledger import EvidenceStatus, Passage, Source, digest


def normalized_id(raw):
    value = re.sub(r"^(?:pmid|pmcid|doi)\s*:\s*|^https?://(?:dx\.)?doi\.org/", "", raw.strip(), flags=re.I)
    if re.fullmatch(r"[1-9][0-9]*", value):
        return "pmid", value
    if re.fullmatch(r"PMC[1-9][0-9]*", value, re.I):
        return "pmcid", value.upper()
    if re.fullmatch(r'10\.\d{4,9}/[^\s"<>]+', value, re.I):
        return "doi", value.casefold()
    raise ValueError("invalid article identifier")


def request(url):
    try:
        with urlopen(url, timeout=15) as response:
            body = response.read(4_194_305)
            if len(body) > 4_194_304:
                raise ValueError("response size limit exceeded")
            return response.status, body
    except HTTPError as error:
        return error.code, b""


class VerificationFailure(ValueError):
    def __init__(self, exists, reason):
        self.exists = exists
        super().__init__(reason)


def resolve(kind, identifier, transport):
    if kind == "pmid":
        params = dict(db="pubmed", retmode="json", id=identifier)
        if os.getenv("NCBI_EMAIL"):
            params["email"] = os.environ["NCBI_EMAIL"]
        url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urlencode(params)
    else:
        url = "https://api.crossref.org/works/" + quote(identifier, safe="/")
    status, body = transport(url)
    if kind == "doi" and status == 404:
        raise VerificationFailure("unresolved", "Crossref record missing")
    if status != 200:
        raise VerificationFailure("unverified", f"HTTP {status}")
    payload = json.loads(body)
    if kind == "pmid":
        result = payload["result"]
        ids = result["uids"]
        if not isinstance(ids, list):
            raise ValueError("malformed identifier list")
        if not ids and identifier not in result:
            raise VerificationFailure("unresolved", "PubMed record missing")
        row = result[identifier]
        ok = identifier in ids and row.get("uid") == identifier and row.get("title")
    else:
        row = payload["message"]
        ok = (normalized_id(row["DOI"]) == (kind, identifier) and
              isinstance(row["title"], list) and row["title"] and row["title"][0])
    if not ok:
        raise ValueError("provider identity mismatch")
    return {"body": body.hex(), "at": datetime.now(UTC).isoformat()}


def verify(raw, *, live=False, transport=request, cache=None):
    def outcome(state, reason, source=None):
        return {"status": EvidenceStatus(exists=state).model_dump(), "reason": reason, "source": source}
    if not live:
        return outcome("unverified", "offline")
    try:
        kind, identifier = normalized_id(raw)
        if kind not in ("pmid", "doi"):
            raise ValueError("verification supports PMID and DOI")
        def fetch():
            return resolve(kind, identifier, transport)
        result = cache.query(kind, identifier, fetch) if cache else fetch()
        source = Source(id="SRC-" + uuid4().hex, kind=kind, identifier=identifier,
                        acquisition_method="esummary" if kind == "pmid" else "crossref",
                        acquired_at=result["at"], exists="resolved", content_hash=digest(bytes.fromhex(result["body"])))
        return outcome("resolved", "identifier matches provider record", source)
    except VerificationFailure as exc:
        return outcome(exc.exists, str(exc))
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as exc:
        return outcome("unverified", type(exc).__name__)


def read_jats(data, identifiers):
    if not identifiers:
        raise ValueError("expected at least one identifier")
    known = dict(normalized_id(i) for i in identifiers)
    root = ET.fromstring(data)
    found = {}
    for element in root.findall("./front/article-meta/article-id"):
        kind = element.get("pub-id-type")
        value = (element.text or "").strip()
        if kind == "pmc":
            kind, value = "pmcid", "PMC" + value.upper().removeprefix("PMC")
        if kind in ("pmid", "pmcid", "doi"):
            parsed_kind, parsed = normalized_id(value)
            if parsed_kind != kind or (kind in found and found[kind] != parsed):
                raise ValueError("conflicting article identifiers")
            found[kind] = parsed
    common = known.keys() & found.keys()
    if not common or any(known[k] != found[k] for k in common):
        raise ValueError("article identifiers differ")
    sid = "SRC-" + uuid4().hex
    parents = {child: node for node in root.iter() for child in node}
    original = " ".join("".join(root.itertext()).split())
    passages = []
    for n, paragraph in enumerate(root.findall("./body//p"), 1):
        node = paragraph
        titles = []
        while node in parents:
            node = parents[node]
            if node.tag == "sec":
                titles.append(node.findtext("title") or node.get("sec-type", ""))
        if not any(re.search(r"method|result|实验方法|研究结果", t, re.I) for t in titles):
            continue
        excerpt = " ".join("".join(paragraph.itertext()).split())
        if excerpt:
            if excerpt not in original:
                raise ValueError("excerpt missing from normalized article")
            passages.append(Passage(origin="extracted", source=sid, locator=" / ".join(reversed(titles)) + f", ¶{n}",
                                    excerpt=excerpt, access="fulltext"))
    kind = sorted(common)[0]
    return Source(id=sid, kind=kind, identifier=known[kind], acquired_at=datetime.now(UTC),
                  acquisition_method="local JATS", content_hash=digest(data), passages=passages)
