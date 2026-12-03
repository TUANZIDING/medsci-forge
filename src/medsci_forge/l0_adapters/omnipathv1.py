"""Signed curated interactions; field mapping adapted from VeriBench 75b16df src/workers/pathway_translation.py."""
import json
from dataclasses import replace
import re
from uuid import uuid4
from .replayv1 import replay
from medsci_forge.l1_ledger import Claim, Passage

URL = "https://omnipathdb.org/interactions"


def interactions(query, body):
    text = body.decode()
    items = json.loads(text)
    if not isinstance(items, list):
        raise ValueError("expected interaction array")
    position = text.index("[") + 1
    for index, item in enumerate(items):
        position = text.index("{", position)
        _, end = json.JSONDecoder().raw_decode(text, position)
        excerpt = text[position:end]
        position = end
        if item["source"] != query["subject"] or item["is_directed"] is not True:
            continue
        for polarity, direction in (("positive","increase"), ("negative","decrease")):
            for n, evidence in enumerate(item["evidences"][polarity]):
                if evidence["resource"] != query["resource"] or evidence["dataset"] not in {"omnipath","ligrecextra"}:
                    continue
                pmids = sorted({str(ref) for ref in evidence["references"] if re.fullmatch(r"[1-9][0-9]*",str(ref))})
                if pmids:
                    locator = f"$[{index}].evidences.{polarity}[{n}]"
                    yield excerpt, dict(locator=locator, subject=item["source"],
                        object=item["target"], direction=direction, pmids=pmids)


def parse(query, raw):
    return [("curated_interaction", fields) for _, fields in interactions(query, raw)]


def request(query):
    if query["resource"] not in {"Reactome", "SIGNOR"}:
        raise ValueError("unsupported curated resource")
    params = dict(sources=query["subject"], resources=query["resource"], license="commercial",
                  fields="sources,references,evidences", format="json")
    return URL, params


def fetch(query, transport, cache=None):
    result = replay("OmniPath", *request(query), transport, parse, query, cache)
    excerpts = {fields["locator"]: text for text, fields in interactions(query, result.raw)} if result.facts else {}
    passages = tuple(Passage(source=result.source.id, locator=f.fields["locator"],
                             excerpt=excerpts[f.fields["locator"]], access="fulltext") for f in result.facts)
    return [replace(result, source=result.source.model_copy(update={"passages":passages}))]


def curated_claim(result, fact, context):
    if fact not in result.facts:
        raise ValueError("fact not in response")
    passage = next(p for p in result.source.passages if p.locator == fact.fields["locator"])
    return Claim(id="CLM-"+uuid4().hex, evidence_type="curated_database", text="Curated database assertion",
                 intervened_or_observed=fact.fields["subject"], readout=fact.fields["object"],
                 direction=fact.fields["direction"], context=context, level="association",
                 primary_pmids=fact.fields["pmids"], sources=[result.source.id], passages=[passage],
                 status=dict(supports="supported"), review=dict(mode="rule", assessor="curated row parser",
                 at=result.source.acquired_at, reason="Signed interaction and references retained"))
