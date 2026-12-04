"""Independent post-enumeration audit of the frozen recent order."""
import json
from pathlib import Path
from medsci_forge.eval.corpusv1 import rank

root = Path(__file__).resolve().parent
for path in sorted((root.parent/".retro-cache"/"freeze-b").glob("*/eligible-v2.json")):
    frozen = json.loads((root/"retro_cases"/path.parent.name/"corpus_recent.json").read_bytes())
    expected = [r["pmid"] for r in frozen["records"]]
    eligible = json.loads(path.read_bytes())
    actual = rank(eligible.items(), frozen["cutoff"], "recent", {}, frozen["limit"])
    print(path.parent.name, "ok" if actual == expected else "recent_reproduction_mismatch")
