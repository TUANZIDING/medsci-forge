"""Offline HTTP/file replay. The caller owns transport, cache and ledger writes."""
from dataclasses import dataclass
from datetime import date, datetime, UTC
import json
from uuid import uuid4
from xml.etree.ElementTree import ParseError
from medsci_forge.l1_ledger import ResourceFact, Source, digest


transport_errors = ("TimeoutError", "ConnectionError", "BrokenPipeError", "ConnectionAbortedError",
                    "ConnectionRefusedError", "ConnectionResetError", "OSError")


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
    adapter: str
    query: dict
    http_status: int


def parsed_outcome(rows):
    if not rows:
        return "zero"
    kind, fields = rows[0]
    return "zero" if kind == "literature_count" and fields["count"] == 0 else "ok"


def replay(provider, url, params, transport, parse, query, cache=None):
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
            rows = list(parse(query, response.body))
            facts = tuple(ResourceFact(id="FAC-" + uuid4().hex, source=sid, kind=kind, fields=fields)
                          for kind, fields in rows)
            outcome = parsed_outcome(rows)
    except (TimeoutError, OSError) as exc:
        outcome = next(cls.__name__ for cls in type(exc).__mro__ if cls.__name__ in transport_errors)
        rows = []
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
    return Result(source, facts, outcome, response.body, parse.__module__.split(".")[-1], dict(query), response.status)


def literature_filters(query):
    years = {"all_time": 0, "10y": 10, "5y": 5}[query["window"]]
    if query["category"] not in ("original", "review"):
        raise ValueError("invalid publication category")
    end = date.fromisoformat(query["end"])
    start = "1000-01-01"
    if years:
        try:
            start = end.replace(year=end.year-years).isoformat()
        except ValueError:  # Leap-day anniversary
            start = end.replace(year=end.year-years, day=28).isoformat()
    return query["term"], start, end.isoformat(), query["category"]


def literature(query, transport, cache, provider, request, parse):
    results = []
    for window in ("all_time", "10y", "5y"):
        for category in ("original", "review"):
            selection = dict(query, category=category, window=window)
            results.append(replay(provider, *request(selection), transport, parse, selection, cache))
    return results


def counts(query, provider, count, bibliography):
    if count < 0 or (not count and bibliography):
        raise ValueError("inconsistent literature count")
    return [("literature_count", dict(provider=provider, window=query["window"],
                                      category=query["category"], count=count, end=query["end"])),
            *(("bibliography", entry) for entry in bibliography)]


def derived_rows(result):
    from . import pubmedv1, europepmcv1, omnipathv1, targetsv1, atlasv1
    parsers = {"pubmedv1": ("PubMed", pubmedv1), "europepmcv1": ("Europe PMC", europepmcv1),
               "omnipathv1": ("OmniPath", omnipathv1), "targetsv1": ("Open Targets", targetsv1),
               "atlasv1": ("Human Protein Atlas", atlasv1)}
    if result.adapter not in parsers:
        raise ValueError("unknown adapter")
    provider, module = parsers[result.adapter]
    try:
        url, params = module.request(result.query)
    except (TypeError, ValueError, KeyError, OverflowError) as exc:
        raise ValueError("query does not match request") from exc
    if (url, params) != (result.source.request_url, result.source.parameters):
        raise ValueError("query does not match request")
    expected_identifier = provider
    if result.adapter == "europepmcv1" and "fulltext" in result.query and result.outcome == "ok":
        _, expected_identifier = europepmcv1.normalized_id(result.query["fulltext"])
    if result.source.identifier != expected_identifier or result.outcome != result.source.retrieval_outcome:
        raise ValueError("response metadata mismatch")
    if result.source.exists != ("resolved" if result.outcome == "ok" else "unverified"):
        raise ValueError("response metadata mismatch")
    if result.http_status == 0:
        if result.outcome not in transport_errors:
            raise ValueError("response metadata mismatch")
        return []
    if result.http_status != 200:
        if not 100 <= result.http_status <= 599 or result.outcome != f"http_{result.http_status}":
            raise ValueError("response metadata mismatch")
        return []
    if result.outcome not in ("ok", "zero", "malformed"):
        raise ValueError("response metadata mismatch")
    try:
        rows = module.parse(result.query, result.raw)
    except (KeyError, ValueError, TypeError, AttributeError, IndexError, ParseError) as exc:
        if result.outcome == "malformed":
            return []
        raise ValueError("facts not derivable from response") from exc
    if result.outcome != parsed_outcome(rows):
        raise ValueError("response metadata mismatch")
    return rows
