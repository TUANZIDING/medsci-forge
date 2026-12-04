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
    import hashlib
    query_file = Path(__file__).with_name("queries.json")
    receipt = Path(".l0-cache")/("audit-"+hashlib.sha256(query_file.read_bytes()).hexdigest()+".json")
    if not receipt.exists():
        pytest.skip("未录制独立审计回执")
    runpy.run_path(str(Path(__file__).with_name("录制v1.py")))["require_audit"]()


def test_hpa_request_binds_download_provenance():
    from medsci_forge.l0_adapters import atlasv1
    q = dict(gene="gene", level="tissue", sha256="a"*64, file="rna.tsv",
             source_url="https://www.proteinatlas.org/download/test.tsv",download_date="2025-01-01")
    _, params = atlasv1.request(q)
    assert params["source_url"] == q["source_url"] and params["download_date"] == q["download_date"]


def test_cell_type_ncpm_is_unit_preserving():
    import hashlib
    from medsci_forge.l0_adapters import atlasv1
    body = b"Gene\tCell type\tnCPM\nExample\tCell\t8.5\n"
    q = dict(gene="Example",level="cell_type",unit="nCPM",sha256=hashlib.sha256(body).hexdigest())
    rows = atlasv1.parse(q,body)
    assert rows[0][1]["ncpm"] == 8.5 and "ntpm" not in rows[0][1]
    with pytest.raises(ValueError):
        atlasv1.parse({**q,"level":"tissue"},body)
