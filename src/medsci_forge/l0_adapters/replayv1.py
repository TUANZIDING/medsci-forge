"""Offline HTTP/file replay. The caller owns transport, cache and ledger writes."""
from dataclasses import dataclass
from datetime import date, datetime, UTC
import json
from uuid import uuid4
from xml.etree.ElementTree import ParseError
from medsci_forge.l1_ledger import ResourceFact, Source, digest


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes
    at: datetime
    version: str | None = None


@dataclass(frozen=True)
class Result:
    source: Source
    facts: tuple[ResourceFact, ...]
    outcome: str
    raw: bytes


def replay(provider, url, params, transport, parse, cache=None):
    key = (url, json.dumps(params, sort_keys=True))
    response = None
    sid = "SRC-" + uuid4().hex
    facts = ()
    try:
        response = cache.get(key) if cache is not None else None
        if response is None:
            response = transport(url, dict(params))
        if response.status != 200:
            outcome, rows = f"http_{response.status}", []
        else:
            rows = list(parse(response.body))
            facts = tuple(ResourceFact(id="FAC-" + uuid4().hex, source=sid, kind=kind, fields=fields)
                          for kind, fields in rows)
            empty_count = rows and rows[0][0] == "literature_count" and rows[0][1]["count"] == 0
            outcome = "ok" if rows and not empty_count else "zero"
    except (TimeoutError, OSError) as exc:
        outcome, rows = type(exc).__name__, []
    except (KeyError, ValueError, TypeError, AttributeError, IndexError, ParseError):
        outcome, rows = "malformed", []
    if response is None:
        response = Response(0, b"", datetime.now(UTC))
    source = Source(id=sid, kind="dataset", identifier=provider,
                    acquisition_method="offline replay", acquired_at=response.at, request_url=url,
                    parameters=params, data_version=response.version, retrieval_outcome=outcome, content_hash=digest(response.body),
                    exists="resolved" if outcome == "ok" else "unverified")
    if cache is not None and outcome == "ok":
        cache[key] = response
    return Result(source, facts, outcome, response.body)


def literature(query, transport, cache, provider, url, make_params, parse):
    """One response/source per date window and publication filter."""
    end = query["end"]
    cutoff = date.fromisoformat(end)
    results = []
    for window, years in (("all_time", 0), ("10y", 10), ("5y", 5)):
        try:
            start = cutoff.replace(year=cutoff.year-years)
        except ValueError:
            start = cutoff.replace(year=cutoff.year-years, day=28)
        for category in ("original", "review"):
            params = make_params(query["term"], start.isoformat() if years else None, end, category)
            def records(body):
                count, bibliography = parse(body)
                if count < 0:
                    raise ValueError("invalid count")
                if not count and bibliography:
                    raise ValueError("inconsistent zero count")
                yield "literature_count", dict(provider=provider, window=window,
                                               category=category, count=count, end=end)
                yield from (("bibliography", row) for row in bibliography)
            results.append(replay(provider, url, params, transport, records, cache))
    return results
