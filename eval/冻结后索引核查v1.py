"""Answer-side check of essential entity mentions in completed recent corpora."""
import hashlib
import json
import os
from pathlib import Path
import runpy

EVAL = Path(__file__).resolve().parent
transport = runpy.run_path(str(EVAL / "冻结语料v1.py"))
# Only cases that completed recording can make additional audit requests.
TERMS = {
    "02": ["G3BP1", "G3BP-1", "G3BPs", "Ras GTPase-activating protein-binding protein 1"],
    "05": ["DHODH", "dihydroorotate dehydrogenase", "dihydro-orotate dehydrogenase"],
}

def inspect(case):
    folder = EVAL.parent / ".retro-cache" / "freeze-b" / case
    status = json.loads((folder / "status.json").read_text())
    if status["status"] != "complete":
        return
    corpus = (folder / "corpus_recent.json").read_bytes()
    records = json.loads(corpus)["records"]
    cache = folder / "audit"
    cache.mkdir(exist_ok=True)
    if (cache / "result.json").exists():
        return
    net = transport["Transport"](cache)
    net.stats.update(status["stats"])
    ids = " OR ".join("EXT_ID:" + r["pmid"] for r in records)
    base = f"SRC:MED AND ({ids})"
    term = " OR ".join(f'(BODY:"{v}" OR TITLE_ABS:"{v}")' for v in TERMS[case])
    out = {"corpus_sha256": hashlib.sha256(corpus).hexdigest(), "terms": TERMS[case]}
    try:
        core = net.get("search", query=base, resultType="core", pageSize=100)
        rows = core["resultList"]["result"]
        if {r["pmid"] for r in rows} != {r["pmid"] for r in records}:
            raise ValueError("Frozen PMID batch could not be reconstructed")
        out["abstracts_available"] = sum(bool(r.get("abstractText")) for r in rows)
        for key, predicate in [("indexed", "IN_EPMC:Y"), ("mentions", f"({term})")]:
            response = net.get("search", query=f"({base}) AND {predicate}", resultType="lite", pageSize=100)
            rows = response["resultList"]["result"]
            if len(rows) != response["hitCount"]:
                raise ValueError("Audit enumeration incomplete")
            out[key] = sorted([r["pmid"] for r in rows], key=int)
    except Exception as exc:
        out["error"] = str(exc)
    out["stats"] = net.stats
    transport["write"](cache / "result.json", out)

if __name__ == "__main__":
    if not os.environ.get("NCBI_EMAIL", "").strip():
        raise SystemExit("NCBI_EMAIL is required")
    for case in TERMS:
        inspect(case)
