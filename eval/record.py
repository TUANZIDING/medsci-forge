"""Blind recording entry point. At registration, only render the frozen request."""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "retro_cases"

def guard(root):
    """Audit accidental Python file reads in the recording/generation worker."""
    root = root.resolve()
    allowed = {root / f"{i:02}" / name for i in range(1, 9)
               for name in ("input.json", "corpus_query.json")}
    def audit(event, args):
        if event == "subprocess.Popen" or event in ("os.system", "os.exec", "os.fork", "os.spawn", "os.posix_spawn"):
            raise PermissionError("Blind worker cannot start a child process")
        if event != "open" or isinstance(args[0], int):
            return
        path = Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(root) and path not in allowed:
            raise PermissionError(f"Sealed research file: {path.name}")
        if any(part in (".git", ".retro-cache", "_sealed") for part in path.parts) or path.name in ("answer.json","candidates.md","manifest.json"):
            raise PermissionError("Sealed research material")
    sys.addaudithook(audit)

guard(ROOT)

from medsci_forge.eval.corpusv1 import query

def request(case, system=False):
    folder = ROOT / case
    data = json.loads((folder / "input.json").read_text())
    if system:
        return query(data["A"], data["cutoff"])
    spec = json.loads((folder / "corpus_query.json").read_text())
    return spec["template"].format(a_model=data["A"]["model"], cutoff=data["cutoff"])

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=[f"{i:02}" for i in range(1,9)])
    parser.add_argument("--system", action="store_true")
    args = parser.parse_args()
    print(request(args.case, args.system))
