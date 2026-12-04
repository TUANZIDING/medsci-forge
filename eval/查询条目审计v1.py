"""Answer-side check. Only the pass flag and query ordinals leave this process."""
import json
from pathlib import Path
from check_leak import ROOT, normalized

def audit(queries, answers):
    names = set()
    for path in answers:
        answer = json.loads(path.read_bytes())
        names.update(normalized(n) for n in answer["aliases"] if n.strip())
        for field in ("migrated_edges","b_novel_edges","non_migrated_edges"):
            for subject, _, obj in answer.get(field, []):
                names.update((normalized(subject),normalized(obj)))
    hits = []
    for provider, entries in queries.items():
        for i,q in enumerate(entries,1):
            value = normalized(json.dumps(q,ensure_ascii=False))
            if any(name in value for name in names):
                hits.append(f"{provider}-{i}")
    return {"passed":not hits, "entries":hits}


if __name__ == "__main__":
    queries = json.loads((ROOT.parents[1]/"tests/live/queries.json").read_bytes())
    registered = sorted(ROOT.glob("[0-9][0-9]/answer_v3.json"))
    assert len(registered)==8
    other = [p for p in ROOT.rglob("answer*.json") if p.parent not in {x.parent for x in registered}]
    print(json.dumps(audit(queries, registered+other)))
