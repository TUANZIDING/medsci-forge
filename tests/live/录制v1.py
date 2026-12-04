"""Record approved queries after screening against the independent audit receipt."""
from datetime import date
import hashlib
import json
from pathlib import Path

from medsci_forge.l0_adapters.transportv1 import Recording, fetch_into
from medsci_forge.l1_ledger.storagev1 import Ledger

QUERIES = Path(__file__).with_name("queries.json")
CACHE = Path(".l0-cache")


def require_audit():
    key = hashlib.sha256(QUERIES.read_bytes()).hexdigest()
    path = CACHE / ("audit-" + key + ".json")
    if not path.exists() or json.loads(path.read_bytes()) != {"passed":True,"entries":[]}:
        raise ValueError("fixed queries require independent answer-side audit")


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
    require_audit()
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
