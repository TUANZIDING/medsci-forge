"""Local, hash-pinned HPA RNA expression tables."""
import csv
import io
import math
from .replayv1 import replay
from medsci_forge.l1_ledger import digest


def rows(query, body):
    column = {"tissue":"Tissue", "cell_type":"Cell type"}[query["level"]]
    if digest(body) != query["sha256"]:
        raise ValueError("expression table hash mismatch")
    table = csv.DictReader(io.StringIO(body.decode("utf-8-sig")), delimiter="\t")
    unit = query.get("unit","nTPM")
    if unit != "nTPM" and (unit != "nCPM" or query["level"] != "cell_type"):
        raise ValueError("invalid expression unit")
    if not {"Gene", column, unit} <= set(table.fieldnames or []):
        raise ValueError("invalid expression table")
    for row in table:
        if row["Gene"] == query["gene"]:
            value = float(row[unit])
            if not math.isfinite(value) or value < 0:
                raise ValueError("invalid expression")
            yield "expression", dict(subject=row["Gene"], level=query["level"], context=row[column], **{unit.lower():value})


def parse(query, raw):
    return list(rows(query, raw))


def request(query):
    params = {k: query[k] for k in ("sha256", "gene", "level")}
    if "source_url" in query or "download_date" in query:
        params.update(source_url=query["source_url"], download_date=query["download_date"])
    for key in ("unit","hpa_version","archive_sha256"):
        if key in query:
            params[key] = query[key]
    return query["file"], params


def fetch(query, transport, cache=None):
    return [replay("Human Protein Atlas", *request(query), transport, parse, query, cache)]
