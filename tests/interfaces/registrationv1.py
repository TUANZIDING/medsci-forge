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

@pytest.mark.parametrize("name",["_sealed/candidates.md","01/answer.json","manifest.json","../.git/HEAD"])
def test_blind_worker_denies_sealed_files(name):
    code = """import runpy,sys
from pathlib import Path
worker=runpy.run_path(sys.argv[1])
root=worker['ROOT']
worker['guard'](root)
(root/sys.argv[2]).read_bytes()
"""
    result=subprocess.run([sys.executable,"-c",code,str(EVAL/"record.py"),name],capture_output=True,text=True)
    assert result.returncode and "PermissionError" in result.stderr
