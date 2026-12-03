import runpy
import subprocess
import sys
from pathlib import Path
import pytest

EVAL = Path(__file__).resolve().parents[2] / "eval"

def test_registered_inputs_and_answers():
    runpy.run_path(str(EVAL / "check_leak.py"))["check"]()

@pytest.mark.parametrize("i",range(1,9))
def test_blind_recording_template(i):
    command=[sys.executable,str(EVAL/"record.py"),f"{i:02}"]
    assert "FIRST_PDATE:" in subprocess.check_output(command,text=True)

@pytest.mark.parametrize("name",["_sealed/candidates.md","01/answer.json","01/probe.json","01/corpus_query_v2.json","01/answer_v2.json","01/answer_v3.json","manifest.json","../.git/HEAD"])
def test_blind_worker_denies_sealed_files(name):
    code = """import runpy,sys
from pathlib import Path
worker=runpy.run_path(sys.argv[1])
root=worker['ROOT']
(root/sys.argv[2]).read_bytes()
"""
    result=subprocess.run([sys.executable,"-c",code,str(EVAL/"record.py"),name],capture_output=True,text=True)
    assert result.returncode and "PermissionError" in result.stderr

def test_blind_generator_on_import():
    code = "import sys;sys.path.insert(0,sys.argv[1]);import record;(record.ROOT/'01/answer_v2.json').read_text()"
    result=subprocess.run([sys.executable,"-c",code,str(EVAL)],capture_output=True,text=True)
    assert "PermissionError" in result.stderr

def test_symlink_worker(tmp_path):
    link=tmp_path/"worker"
    link.symlink_to(EVAL,target_is_directory=True)
    assert "FIRST_PDATE" in subprocess.check_output([sys.executable,str(link/"record.py"),"02","--system"],text=True)

def test_cutoff_leap_day():
    from datetime import date
    seal=runpy.run_path(str(EVAL/"retro_cases/_sealed/seal.py"))
    assert seal["year_before"](date(2020,2,29))==date(2019,2,28)

def test_historical_sort():
    from medsci_forge.eval.corpusv1 import rank
    rows=[("2","2020-01-01"),("10","2020-02-01"),("3","2022-01-01")]
    citations={"2":{"7":"2019-01-01","9":"2021-12-01"},"10":{"11":"2022-01-01"}}
    assert rank(rows,"2020-12-31","historical",citations)==["2","10"]
    assert rank(rows,"2020-12-31","recent",{})==["10","2"]

def test_missing_citation_record():
    from medsci_forge.eval.corpusv1 import rank
    with pytest.raises(ValueError,match="Missing citation records for PMID: 2"):
        rank([("2","2020-01-01")],"2020-12-31","historical",{})


def test_citation_paging_uses_query_parameters_and_actual_page_size():
    read_pages = runpy.run_path(str(EVAL / "冻结语料v1.py"))["citation_pages"]

    class Transport:
        def get(self, route, *, page, pageSize):
            assert route == "MED/42/citations"
            assert pageSize == 1000
            rows = ["1", "2"] if page == 1 else ["2"]
            return {
                "request": {"offSet": (page - 1) * 2, "pageSize": 2},
                "hitCount": 3,
                "citationList": {"citation": [{"source": "MED", "id": key} for key in rows]},
            }

    assert read_pages(Transport(), "42") == ({("MED", "1"), ("MED", "2")}, 2, False)


@pytest.mark.parametrize("name", ["probe.json", "corpus_query_v2.json", "answer_v2.json", "answer_v3.json"])
def test_network_coordinator_denies_registered_material(name):
    code = (
        "import runpy,sys; from pathlib import Path; worker=runpy.run_path(sys.argv[1]); "
        "worker['guard_coordinator'](); (worker['ROOT']/'01'/sys.argv[2]).read_bytes()"
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(EVAL / "冻结语料v1.py"), name], capture_output=True, text=True
    )
    assert result.returncode and "PermissionError" in result.stderr


def test_frozen_corpora_are_bound_to_query_and_cutoff():
    import hashlib
    import json
    from medsci_forge.eval.corpusv1 import query, rank

    root = EVAL / "retro_cases"
    manifest = json.loads((root / "manifest.json").read_text())
    files = {name: digest for entry in manifest["amendments"] for name, digest in entry["files"].items()}
    for path in root.glob("[0-9][0-9]/corpus_recent.json"):
        data = json.loads(path.read_bytes())
        ctx = json.loads((path.parent / "input.json").read_bytes())
        assert hashlib.sha256(path.read_bytes()).hexdigest() == files[path.relative_to(root).as_posix()]
        assert data["query"] == query(ctx["A"], ctx["cutoff"])
        assert data["query_sha256"] == hashlib.sha256(data["query"].encode()).hexdigest()
        rows = [(r["pmid"], r["firstPublicationDate"]) for r in data["records"]]
        assert [p for p, _ in rows] == rank(rows, ctx["cutoff"], "recent", {}, limit=data["limit"])


def test_citation_cap_reports_lower_bound():
    read_pages = runpy.run_path(str(EVAL / "冻结语料v1.py"))["citation_pages"]

    class Transport:
        def get(self, route, *, page, pageSize):
            return {
                "request": {"offSet": page - 1, "pageSize": 1},
                "hitCount": 21,
                "citationList": {"citation": [{"source": "MED", "id": str(page)}]},
            }

    identities, pages, truncated = read_pages(Transport(), "42")
    assert pages == 20 and truncated
    assert len(identities) == 20


def test_case_failure_limit_precedes_retry(tmp_path, monkeypatch):
    from urllib.error import HTTPError

    worker = runpy.run_path(str(EVAL / "冻结语料v1.py"))
    net = worker["Transport"](tmp_path)

    def limited(*args, **kwargs):
        raise HTTPError("fixture", 429, "rate limited", {}, None)

    monkeypatch.setitem(net.get.__globals__, "urlopen", limited)
    with pytest.raises(worker["CaseStopped"], match="40%"):
        net.get("search", query="fixture")
    assert net.stats == {"requests": 1, "failures": 1, "http429": 1}
    assert not list(tmp_path.iterdir())


def test_recent_frontier_includes_all_cutoff_date_ties():
    recent = runpy.run_path(str(EVAL / "冻结语料v1.py"))["recent_frontier"]

    class Transport:
        def get(self, route, *, query, sort, cursorMark, pageSize, resultType):
            assert query == "frozen" and sort == "FIRST_PDATE_D desc"
            batch = [("3", "2020-01-02"), ("4", "2020-01-01")] if cursorMark == "*" else [
                ("2", "2020-01-01"), ("7", "2019-12-31")
            ]
            return {"hitCount": 17, "nextCursorMark": "next",
                    "resultList": {"result": [{"pmid": p, "firstPublicationDate": d} for p, d in batch]}}

    rows, hits = recent(Transport(), "frozen", limit=2)
    from medsci_forge.eval.corpusv1 import rank
    assert hits == 17 and rank(rows.items(), "2020-12-31", "recent", {}, 2) == ["3", "2"]


@pytest.mark.parametrize("worker", ["record.py", "冻结语料v1.py"])
def test_blind_workers_deny_collaboration_files(worker, tmp_path):
    file = tmp_path / ".collab" / "reviews" / "example.md"
    file.parent.mkdir(parents=True)
    file.write_text("private review")
    script = """import runpy,sys
from pathlib import Path
worker = runpy.run_path(sys.argv[1])
if 'guard_coordinator' in worker:
    worker['guard_coordinator']()
Path(sys.argv[2]).read_bytes()
"""
    result = subprocess.run([sys.executable, "-c", script, str(EVAL / worker), str(file)],
                            capture_output=True, text=True)
    assert result.returncode and "PermissionError" in result.stderr
