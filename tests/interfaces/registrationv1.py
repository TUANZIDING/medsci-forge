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
