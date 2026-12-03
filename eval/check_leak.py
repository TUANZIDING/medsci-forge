"""Independent answer-aware registration audit. Produces no generator inputs."""
import hashlib
import json
from pathlib import Path
import unicodedata
from medsci_forge.eval.corpusv1 import query

ROOT = Path(__file__).resolve().parent / "retro_cases"

def normalized(value):
    return unicodedata.normalize("NFKC", value).casefold()

def check(root=ROOT):
    manifest=json.loads((root/"manifest.json").read_text())
    files=dict(manifest["files"])
    files[manifest["shortlist"]["path"]]=manifest["shortlist"]["sha256"]
    for entry in manifest.get("amendments", []):
        files.update(entry["files"])
    for name, expected in files.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:
            raise ValueError(f"Registration hash mismatch: {name}")
    for i in range(1,9):
        folder=root/f"{i:02}"
        data = json.loads((folder/"input.json").read_text())
        derived = query(data["A"], data["cutoff"])
        probe = json.loads((folder/"probe.json").read_text())
        if hashlib.sha256(derived.encode()).hexdigest() != probe["query_sha256"]:
            raise ValueError(f"Case {i:02}: query hash mismatch")
        answer=json.loads((folder/"answer_v2.json").read_text())
        inputs=normalized((folder/"input.json").read_text()+(folder/"corpus_query.json").read_text()+(folder/"corpus_query_v2.json").read_text())
        names=set(answer["aliases"])
        for left, _, right in answer["migrated_edges"]+answer["b_novel_edges"]+answer["non_migrated_edges"]:
            names.update((left,right))
        for name in names:
            if normalized(name) in inputs:
                raise ValueError(f"Case {i:02}: leaked entity {name}")
if __name__=="__main__":
    check()
