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
    adapter: str
    query: dict
    http_status: int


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
    return Result(source, facts, outcome, response.body, parse.__module__.split(".")[-1], dict(query), response.status)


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
            selection = dict(query, category=category, window=window)
            results.append(replay(provider, url, params, transport, parse, selection, cache))
    return results


def counts(query, provider, count, bibliography):
    if count < 0 or (not count and bibliography):
        raise ValueError("inconsistent literature count")
    return [("literature_count", dict(provider=provider, window=query["window"],
                                      category=query["category"], count=count, end=query["end"])),
            *(("bibliography", entry) for entry in bibliography)]


def derived_rows(result):
    from . import pubmedv1, europepmcv1, omnipathv1, targetsv1, atlasv1
    parsers = {"pubmedv1": ("PubMed", pubmedv1.parse), "europepmcv1": ("Europe PMC", europepmcv1.parse),
               "omnipathv1": ("OmniPath", omnipathv1.parse), "targetsv1": ("Open Targets", targetsv1.parse),
               "atlasv1": ("Human Protein Atlas", atlasv1.parse)}
    if result.adapter not in parsers:
        raise ValueError("unknown adapter")
    provider, parse = parsers[result.adapter]
    expected_identifier = provider
    if result.adapter == "europepmcv1" and "fulltext" in result.query and result.outcome == "ok":
        _, expected_identifier = europepmcv1.normalized_id(result.query["fulltext"])
    if result.source.identifier != expected_identifier or result.outcome != result.source.retrieval_outcome:
        raise ValueError("response metadata mismatch")
    if result.http_status != 200:
        if result.outcome in {"ok", "zero", "malformed"}:
            raise ValueError("response status mismatch")
        return []
    try:
        return parse(result.query, result.raw)
    except (KeyError, ValueError, TypeError, AttributeError, IndexError, ParseError) as exc:
        if result.outcome == "malformed":
            return []
        raise ValueError("facts not derivable from response") from exc
