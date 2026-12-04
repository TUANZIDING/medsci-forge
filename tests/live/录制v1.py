"""Record approved queries after screening against the independent audit export."""
from datetime import date
import hashlib
import json
from pathlib import Path
import unicodedata

from medsci_forge.l0_adapters.transportv1 import Recording, fetch_into
from medsci_forge.l1_ledger.storagev1 import Ledger

QUERIES = Path(__file__).with_name("queries.json")
CACHE = Path(".l0-cache")


def normalized(value):
    return unicodedata.normalize("NFKC",value).casefold()


def check_queries(queries, audit):
    for cohort in ("original", "C2"):
        names = audit.get(cohort)
        if not isinstance(names,list) or not names or not all(isinstance(n,str) and n.strip() for n in names):
            raise ValueError("missing independent entity list for " + cohort)
        inputs = normalized(json.dumps(queries,ensure_ascii=False))
        if any(normalized(n) in inputs for n in names):
            raise ValueError("query overlaps sealed entity list")


def hpa_query(query, folder):
    metadata = json.loads((folder/(query["level"]+".json")).read_bytes())
    date.fromisoformat(metadata["download_date"])
    path = Path(metadata["file"])
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream,"sha256").hexdigest()
    if metadata.get("sha256",digest) != digest:
        raise ValueError("HPA digest mismatch")
    metadata["sha256"] = digest
    return {**query,**metadata}


def main():
    queries = json.loads(QUERIES.read_bytes())
    check_queries(queries,json.loads((CACHE/"实体排除清单v1.0.json").read_bytes()))
    ledger = Ledger(CACHE/"契约录制v1.0.sqlite")
    for provider, entries in queries.items():
        net = Recording(provider,True,CACHE)
        for query in entries:
            if provider == "hpa":
                query = hpa_query(query,CACHE)
            report = fetch_into(ledger,provider,query,net)
            print(provider, report["outcomes"], dict(net.stats),flush=True)


if __name__ == "__main__":
    main()
