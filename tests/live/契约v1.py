import json
from pathlib import Path
import pytest
from medsci_forge.l0_adapters.transportv1 import MissingRecording, Recording, fetch_into, wire_request
from medsci_forge.l1_ledger.storagev1 import Ledger

QUERIES = json.loads(Path(__file__).with_name("queries.json").read_bytes())


def test_ncbi_wire_parameters_do_not_modify_source(monkeypatch):
    monkeypatch.setenv("NCBI_EMAIL","fixture@example.invalid")
    p = {"db":"pubmed"}
    request = wire_request("pubmed", "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi", p)
    assert "email=fixture%40example.invalid" in request.full_url
    assert "tool=medsci-forge" in request.full_url and p == {"db":"pubmed"}


@pytest.mark.parametrize("provider,query",[(p,q) for p,rows in QUERIES.items() for q in rows])
def test_recorded_roundtrip(provider, query, tmp_path):
    folder = Path(".l0-cache")
    if provider == "hpa":
        metadata = folder / (query["level"]+".json")
        if not metadata.exists():
            pytest.skip("未录制 HPA 文件")
        import runpy
        query = runpy.run_path(str(Path(__file__).with_name("录制v1.py")))["hpa_query"](query,folder)
    try:
        report = fetch_into(Ledger(tmp_path/"test.sqlite"),provider,query,Recording(provider,folder=folder))
    except MissingRecording as exc:
        pytest.skip(str(exc))
    assert report["outcomes"] and all(x == "ok" for x in report["outcomes"])


def test_fixed_queries_against_independent_entities():
    import runpy
    check = runpy.run_path(str(Path(__file__).with_name("录制v1.py")))["check_queries"]
    with pytest.raises(ValueError,match="overlaps"):
        check({"term":"Test-X"}, {"original":["ＴＥＳＴ-x"], "C2":["another"]})
    path = Path(".l0-cache/实体排除清单v1.0.json")
    if not path.is_file():
        pytest.skip("未取得独立的原八案和 C2 禁用实体清单")
    check(QUERIES,json.loads(path.read_bytes()))


def test_hpa_request_binds_download_provenance():
    from medsci_forge.l0_adapters import atlasv1
    q = dict(gene="gene", level="tissue", sha256="a"*64, file="rna.tsv",
             source_url="https://www.proteinatlas.org/download/test.tsv",download_date="2025-01-01")
    _, params = atlasv1.request(q)
    assert params["source_url"] == q["source_url"] and params["download_date"] == q["download_date"]
