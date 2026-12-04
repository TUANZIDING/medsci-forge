"""Stage B transport. The guarded child derives queries; this coordinator uses no answers."""
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
import ssl
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from medsci_forge.eval.corpusv1 import rank

EVAL = Path(__file__).resolve().parent
ROOT = EVAL / "retro_cases"
CACHE = EVAL.parent / ".retro-cache" / "freeze-b"
BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
LOCK = Lock()
last_request = 0.
TLS = ssl.create_default_context(cafile="/etc/ssl/cert.pem" if Path("/etc/ssl/cert.pem").is_file() else None)
if not TLS.cert_store_stats()["x509_ca"]:
    raise RuntimeError("TLS requires a trusted CA bundle")

def guard_coordinator():
    allowed = {ROOT / f"{i:02}" / "input.json" for i in range(1, 9)}

    def audit(event, args):
        if event != "open" or isinstance(args[0], int):
            return
        requested = Path(os.fsdecode(args[0]))
        path = requested.resolve()
        if ".collab" in requested.parts or ".collab" in path.parts:
            raise PermissionError("Blind worker cannot read collaboration files")
        if path.is_relative_to(ROOT) and path not in allowed:
            raise PermissionError(f"Sealed research file: {path.name}")
        if path.is_relative_to(CACHE.parent) and (
            not path.is_relative_to(CACHE) or "audit" in path.relative_to(CACHE).parts
        ):
            raise PermissionError("Answer-side or pre-registration cache")

    sys.addaudithook(audit)


class ImplementationError(Exception):
    pass


class CaseStopped(Exception):
    pass

def write(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temp.replace(path)

class Transport:
    def __init__(self, folder):
        self.folder = folder
        self.stats = Counter()

    def get(self, route, **params):
        global last_request
        url = BASE + route + "?" + urlencode(dict(format="json", **params))
        path = self.folder / (hashlib.sha256(url.encode()).hexdigest()+".json")
        if path.exists():
            self.stats["cache_hits"] += 1
            return json.loads(path.read_bytes())
        for attempt in range(3):
            if self.stats["requests"] >= 20000:
                raise CaseStopped("request_ceiling")
            with LOCK:
                time.sleep(max(0., last_request + .5 - time.monotonic()))
                last_request = time.monotonic()
            self.stats["requests"] += 1
            if "query" in params and params["query"].startswith("(SRC:"):
                self.stats["date_requests"] += 1
            try:
                with urlopen(url, context=TLS, timeout=60) as response:
                    raw = response.read()
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ImplementationError("Unexpected response envelope")
                if "errCode" in data:
                    raise ValueError(str(data["errMsg"]))
            except ValueError as exc:
                raise ImplementationError("Malformed provider response") from exc
            except OSError as exc:
                if isinstance(exc, HTTPError) and 400 <= exc.code < 500 and exc.code not in (408,429):
                    raise ImplementationError(f"HTTP {exc.code}") from exc
                self.stats["failures"] += 1
                if isinstance(exc, HTTPError) and exc.code == 429:
                    self.stats["http429"] += 1
                if self.stats["failures"] / max(self.stats["requests"], 20) > .4:
                    raise CaseStopped(f"Failure rate >40%: {exc}") from exc
                if attempt == 2:
                    raise
                backoff = 2 ** (attempt + 1)
                if isinstance(exc, HTTPError):
                    delay = exc.headers.get("Retry-After","")
                    if delay.isdigit():
                        backoff = max(backoff,int(delay))
                    elif delay:
                        backoff = max(backoff,parsedate_to_datetime(delay).timestamp()-time.time())
                time.sleep(backoff)
            else:
                path.write_bytes(raw)
                return data

def candidates(net, query):
    cursor = "*"
    rows = {}
    while True:
        data = net.get("search",query=query,cursorMark=cursor,pageSize=1000,resultType="lite")
        batch = data["resultList"]["result"]
        for r in batch:
            rows[r["pmid"]] = r["firstPublicationDate"]
        if len(rows) == data["hitCount"]:
            return rows
        nxt = data.get("nextCursorMark")
        if not batch or not nxt or nxt == cursor:
            raise ValueError("Candidate enumeration incomplete")
        cursor = nxt

def recent_frontier(net, query, limit=60):
    """Enumerate all rows on or above the last retained date, including ties."""
    rows = {}
    cursor = "*"
    last_day = None
    while True:
        data = net.get("search", query=query, sort="FIRST_PDATE_D desc", cursorMark=cursor,
                       pageSize=1000, resultType="lite")
        batch = data["resultList"]["result"]
        hits = data["hitCount"]
        for item in batch:
            day = item["firstPublicationDate"]
            if last_day is not None and day > last_day:
                raise ValueError("Server did not return descending first publication dates")
            rows[item["pmid"]] = day
            last_day = day
        if len(rows) >= limit and last_day < sorted(rows.values(), reverse=True)[limit - 1]:
            return rows, hits
        if len(rows) == hits:
            return rows, hits
        nxt = data.get("nextCursorMark")
        if not batch or not nxt or nxt == cursor:
            raise ValueError("Recent cutoff tie group incomplete")
        cursor = nxt


def citation_pages(net, pmid):
    citing = set()
    seen_rows = 0
    total = None
    for page in range(1,21):
        data = net.get(f"MED/{pmid}/citations", page=page, pageSize=1000)
        hits = data["hitCount"]
        batch = data.get("citationList",{}).get("citation",[])
        citing.update((r["source"], r["id"]) for r in batch)
        request = data["request"]
        start, size = request["offSet"], request["pageSize"]
        if total is None:
            total = hits
        if hits != total or size <= 0 or start != page - 1 or len(batch) != min(size, hits - seen_rows):
            raise ValueError("Incomplete or inconsistent citation pagination")
        seen_rows += len(batch)
        if seen_rows == hits:
            if len(citing) != hits:
                raise ValueError("unique citing records differ from hitCount")
            return citing, page, False
        if not batch:
            raise ValueError("Missing citation page")
    return citing, page, True

def resolve_dates(net, identities, known):
    missing = sorted(identities - known.keys())
    for start in range(0,len(missing),30):
        batch = missing[start:start+30]
        expr = " OR ".join(f'(SRC:{src} AND EXT_ID:"{key}")' for src,key in batch)
        data = net.get("search",query=expr,pageSize=100,resultType="lite")
        for r in data["resultList"]["result"]:
            if r.get("firstPublicationDate"):
                known[r["source"],r["id"]] = r["firstPublicationDate"]
        if any(k not in known for k in batch):
            raise ValueError("Missing first publication date of citing work")

EXPECTED = {"01":8, "03":124, "04":695, "06":262, "07":936, "08":159}


def freeze_historical(net, rows, common, info):
    known = {("MED", pid): day for pid, day in rows.items()}
    scores = {}
    for round_number in range(3):
        for pid in sorted(rows.keys() - scores.keys(), key=int):
            try:
                ids, pages, truncated = citation_pages(net, pid)
                resolve_dates(net, ids, known)
            except OSError as exc:
                info["unavailable"][pid] = {"citations_unavailable":True, "reason":type(exc).__name__}
                continue
            info["unavailable"].pop(pid, None)
            if truncated:
                info["truncated"][pid] = {"citations_truncated":True, "pages":pages, "seen":len(ids)}
            scores[pid] = {key:known[key] for key in ids}
        if not info["unavailable"]:
            break
    if info["unavailable"]:
        info["status"] = "incomplete"
        return
    cutoff = common["cutoff"]
    ordered = rank(rows.items(), cutoff, "historical", scores)
    records = [{"pmid":pid, "firstPublicationDate":rows[pid],
                "pre_cutoff_citations":sum(day <= cutoff for day in scores[pid].values()),
                **info["truncated"].get(pid, {})} for pid in ordered]
    write(net.folder/"corpus_historical.json", dict(common, mode="historical", records=records,
          sort_key="pre_cutoff_citations DESC, numeric PMID ASC", citations_truncated=info["truncated"],
          citations_unavailable={}))
    info.update(status="complete", frozen={"historical":len(records)})


def attempt_two(case):
    cache = CACHE / case
    status = cache/"status_attempt2.json"
    net = Transport(cache)
    previous = {}
    if status.exists():
        if case not in {"01","03","04","06"}:
            raise SystemExit(f"{case} already attempted")
        previous = json.loads(status.read_bytes())["stats"]
        net.stats.update(previous)
        status = cache/"status_attempt3.json"
        if status.exists():
            raise SystemExit(f"{case} already has a third attempt")
    info = {"case":case, "truncated":{}, "unavailable":{}}
    try:
        query = subprocess.check_output([sys.executable,str(EVAL/"record.py"),case],text=True).rstrip("\n")
        cutoff = json.loads((ROOT/case/"input.json").read_bytes())["cutoff"]
        rows = candidates(net, query)
        info.update(eligible=len(rows), index_drift=len(rows)!=EXPECTED[case])
        write(cache/"eligible-v2.json", rows)
        common = dict(query=query,query_sha256=hashlib.sha256(query.encode()).hexdigest(),limit=60,
                      execution_date=datetime.now(timezone.utc).isoformat(),cutoff=cutoff)
        freeze_historical(net, rows, common, info)
    except CaseStopped as exc:
        info.update(status="historical_unavailable", reason=str(exc))
    except (ValueError, KeyError, TypeError, ImplementationError) as exc:
        info.update(status="implementation_error", reason=f"{type(exc).__name__}: {exc}")
        raise ImplementationError(info["reason"]) from exc
    except OSError as exc:
        info.update(status="incomplete", reason=type(exc).__name__)
    finally:
        info["stats"] = dict(net.stats)
        info["previous_attempt_stats"] = previous
        write(status, info)
        print(case, info.get("status"), net.stats, flush=True)


def run(case):
    folder = ROOT / case
    cache = CACHE / case
    cache.mkdir(parents=True,exist_ok=True)
    if (cache/"status.json").exists():
        return
    net = Transport(cache)
    info = {"case":case,"truncated":{},"unavailable":{},"frozen":{}}
    if case in {"02","05"}:
        info.update(historical_unavailable=True,historical_reason="request budget")
    try:
        query = subprocess.check_output([sys.executable,str(EVAL/"record.py"),case],text=True).rstrip("\n")
        cutoff = json.loads((folder/"input.json").read_text())["cutoff"]
        if info.get("historical_unavailable"):
            rows, info["eligible"] = recent_frontier(net, query)
        else:
            rows = candidates(net, query)
            info["eligible"] = len(rows)
        common = dict(query=query,query_sha256=hashlib.sha256(query.encode()).hexdigest(),limit=60,
                      execution_date=datetime.now(timezone.utc).isoformat(),cutoff=cutoff)
        modes = ["recent"] if info.get("historical_unavailable") else ["recent","historical"]
        for mode in modes:
            scores = {}
            eligible = rows.copy()
            if mode == "historical":
                known = {("MED",pid):dt for pid,dt in rows.items()}
                for index,pid in enumerate(sorted(rows,key=int)):
                    try:
                        ids, pages, truncated = citation_pages(net,pid)
                        if truncated:
                            info["truncated"][pid]=dict(citations_truncated=True,pages=pages,seen=len(ids))
                        resolve_dates(net,ids,known)
                        scores[pid]={k:known[k] for k in ids}
                    except CaseStopped as exc:
                        info["unavailable"][pid] = dict(citations_unavailable=True, reason=str(exc))
                        raise
                    except (OSError,ValueError,KeyError) as exc:
                        info["unavailable"][pid]=dict(citations_unavailable=True,reason=str(exc))
                        del eligible[pid]
                    if index % 25 == 0:
                        write(cache/"progress.json",dict(done=index+1,eligible=len(rows),stats=net.stats))
            ids = rank(eligible.items(),cutoff,mode,scores)
            records=[dict(pmid=pid,firstPublicationDate=rows[pid]) for pid in ids]
            if mode == "historical":
                for item in records:
                    pid=item["pmid"]
                    item["pre_cutoff_citations"]=sum(dt<=cutoff for dt in scores[pid].values())
                    item.update(info["truncated"].get(pid,{}))
            data = dict(common,mode=mode,sort_key=("pre_cutoff_citations DESC" if mode=="historical" else "firstPublicationDate DESC")+", numeric PMID ASC",records=records)
            if mode=="historical":
                data.update(citations_truncated=info["truncated"],citations_unavailable=info["unavailable"])
            write(cache/f"corpus_{mode}.json",data)
            info["frozen"][mode]=len(ids)
        info["status"]="complete"
    except Exception as exc:
        info.update(status="stopped",reason=f"{type(exc).__name__}: {exc}")
    info["stats"]=net.stats
    write(cache/"status.json",info)
    print(case,info["status"],info.get("reason",""),net.stats,flush=True)

if __name__=="__main__":
    if not os.environ.get("NCBI_EMAIL","").strip():
        raise SystemExit("NCBI_EMAIL is required")
    guard_coordinator()
    if sys.argv[1:] == ["--historical-only"]:
        for case in EXPECTED:
            attempt_two(case)
        sys.exit(0)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(run,[f"{i:02}" for i in range(1,9)]))
