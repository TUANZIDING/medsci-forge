"""Answer-aware Stage A audit; never import into a recorder or generator."""
import hashlib
import json
import os
import re
import ssl
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from check_leak import ROOT, check

CACHE = ROOT.parents[1] / ".retro-cache/probe"
URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def count(query):
    # Europe PMC requires pageSize >= 1. Stop at the header before resultList.
    params = dict(query=query, format="xml", resultType="idlist", pageSize=1)
    key = sha(query.encode())
    path = CACHE / (key + ".json")
    if path.exists():
        entry = json.loads(path.read_text())
        if entry["query"] != query:
            raise ValueError("Cached query mismatch")
        return entry["hitCount"], entry["at"]
    url = URL + "?" + urllib.parse.urlencode(params)
    sent = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["query"]
    if sent != [query] or sha(sent[0].encode()) != key:
        raise ValueError("Encoded request does not match frozen query")
    ctx = ssl.create_default_context()
    for attempt in range(3):
        at = datetime.now(timezone.utc).isoformat()
        try:
            with urllib.request.urlopen(url, timeout=40, context=ctx) as response:
                prefix = bytearray()
                while not prefix.endswith(b"</hitCount>"):
                    byte = response.read(1)
                    if not byte or len(prefix) > 8192 or prefix.endswith(b"<resultList>"):
                        raise ValueError("Missing hitCount header")
                    prefix.extend(byte)
                hits = int(re.search(rb"<hitCount>([0-9]+)</hitCount>$", prefix)[1])
        except (OSError, ValueError) as exc:
            print(at, key, type(exc).__name__, str(exc), flush=True)
            if attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))
            continue
        print(at, key, "HTTP 200", flush=True)
        path.write_text(json.dumps(dict(query=query, hitCount=hits, at=at)))
        time.sleep(0.5)
        return hits, at

def main():
    if not os.environ.get("NCBI_EMAIL","").strip():
        raise SystemExit("NCBI_EMAIL is unset")
    check()
    CACHE.mkdir(parents=True,exist_ok=True)
    for i in range(1,9):
        directory = ROOT / f"{i:02}"
        spec = directory / "corpus_query_v2.json"
        query = json.loads(spec.read_text())["query"]
        prior = json.loads((directory/"answer_v2.json").read_text())["a_prior_refs"][0]["pmid"]
        hits, at = count(query)
        prior_hits, prior_at = count(f"({query}) AND EXT_ID:{prior}")
        if prior_hits not in (0,1) or prior_hits > hits:
            raise ValueError("Inconsistent prior lookup")
        result = dict(hitCount=hits, a_prior_in_results=bool(prior_hits), executed_at=at,
                      prior_checked_at=prior_at, query_sha256=sha(query.encode()),
                      corpus_query_file_sha256=sha(spec.read_bytes()))
        (directory/"probe.json").write_text(json.dumps(result,indent=2)+"\n")
        print(i, hits, prior_hits, flush=True)

if __name__=="__main__":
    main()
