"""Provider transport and offline replay of locally recorded responses."""
from base64 import b64decode, b64encode
from collections import Counter
from dataclasses import replace
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
import re
from pathlib import Path
import ssl
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, HTTPSHandler, Request

from . import atlasv1, europepmcv1, omnipathv1, pubmedv1, targetsv1
from .replayv1 import Response

ADAPTERS = {"pubmed": pubmedv1, "europepmc": europepmcv1, "omnipath": omnipathv1,
            "opentargets": targetsv1, "hpa": atlasv1}
HOSTS = {"pubmed": "eutils.ncbi.nlm.nih.gov", "europepmc": "www.ebi.ac.uk",
         "omnipath": "omnipathdb.org", "opentargets": "api.platform.opentargets.org"}


class MissingRecording(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def wire_request(adapter, url, params):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != HOSTS[adapter]:
        raise ValueError("unexpected provider host")
    params = dict(params)
    if adapter == "pubmed":
        if not os.environ.get("NCBI_EMAIL", "").strip():
            raise ValueError("NCBI_EMAIL is required")
        params.update(tool="medsci-forge", email=os.environ["NCBI_EMAIL"])
        if key := os.environ.get("NCBI_API_KEY"):
            params["api_key"] = key
    if adapter == "opentargets":
        params["variables"] = json.loads(params["variables"])
        return Request(url, data=json.dumps(params).encode(), headers={"Content-Type":"application/json"})
    return Request(url + ("?" + urlencode(params) if params else ""))


class Recording:
    def __init__(self, adapter, live=False, folder=Path(".l0-cache")):
        self.adapter = adapter
        self.live = live
        self.folder = folder
        self.stats = Counter()
        self.last = 0.0

    def __call__(self, url, params):
        key = json.dumps([self.adapter, url, params], sort_keys=True).encode()
        path = self.folder / (hashlib.sha256(key).hexdigest() + ".json")
        if not self.live:
            if not path.exists():
                raise MissingRecording("未录制")
            data = json.loads(path.read_bytes())
            self.stats["cache_hits"] += 1
            return Response(data["status"], b64decode(data["body"],validate=True),
                            datetime.fromisoformat(data["at"]), data["version"])
        if self.adapter == "hpa":
            response = Response(200, Path(url).read_bytes(), datetime.now(UTC))
        else:
            response = self.download(wire_request(self.adapter,url,params))
        if response.status == 200:
            self.folder.mkdir(parents=True,exist_ok=True)
            data = dict(status=200, at=response.at.isoformat(),version=response.version,
                        body=b64encode(response.body).decode())
            with NamedTemporaryFile(dir=self.folder,delete=False) as temp:
                temp.write(json.dumps(data).encode())
            Path(temp.name).replace(path)
        return response

    def download(self, req):
        ctx = ssl.create_default_context()
        if not ctx.cert_store_stats()["x509_ca"] and Path("/etc/ssl/cert.pem").exists():
            ctx.load_verify_locations("/etc/ssl/cert.pem")
        if not ctx.cert_store_stats()["x509_ca"]:
            raise ValueError("TLS trust store is empty")
        opener = build_opener(NoRedirect(), HTTPSHandler(context=ctx))
        for attempt in range(3):
            time.sleep(max(0.0, self.last + 0.5 - time.monotonic()))
            self.last = time.monotonic()
            self.stats["requests"] += 1
            try:
                remote = opener.open(req, timeout=30)
            except HTTPError as exc:
                remote = exc
            except OSError:
                self.stats["failures"] += 1
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
                continue
            with remote:
                result = Response(remote.code,remote.read(),datetime.now(UTC),
                                  remote.headers.get("X-Data-Version"))
                delay = remote.headers.get("Retry-After")
            if result.status >= 400:
                self.stats["failures"] += 1
            if result.status == 429:
                self.stats["http429"] += 1
            if attempt == 2 or (result.status != 429 and result.status < 500):
                return result
            wait = int(delay) if delay and delay.isdigit() else 0
            if delay and not delay.isdigit():
                wait = parsedate_to_datetime(delay).timestamp() - time.time()
            time.sleep(max(2**attempt,wait))


def fetch_into(ledger, adapter, query, transport):
    if transport.live and adapter == "pubmed" and not os.environ.get("NCBI_EMAIL", "").strip():
        raise ValueError("NCBI_EMAIL is required")
    if adapter == "hpa":
        origin = urlsplit(query["source_url"])
        if origin.scheme != "https" or not re.fullmatch(r"(?:www|v[0-9]+)\.proteinatlas\.org", origin.netloc):
            raise ValueError("official HPA source URL required")
        date.fromisoformat(query["download_date"])
    results = ADAPTERS[adapter].fetch(query,transport)
    for result in results:
        if transport.live:
            method = "local dataset file" if adapter == "hpa" else "provider API"
            source = result.source.model_copy(update={"acquisition_method":method})
            result = replace(result, source=source)
        ledger.ingest(result)
    return {"outcomes":[r.outcome for r in results], "sources":[r.source.id for r in results],
            "stats":dict(transport.stats)}
