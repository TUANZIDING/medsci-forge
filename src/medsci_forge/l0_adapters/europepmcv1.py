"""Europe PMC search and OA full text. Adapted endpoint from VeriBench 75b16df src/workers/fulltext_reader.py."""
import json
from .replayv1 import counts, literature, literature_filters, replay
from dataclasses import replace
from .literaturev1 import normalized_id, read_jats

ROOT = "https://www.ebi.ac.uk/europepmc/webservices/rest"


def parse(query, raw):
    if "fulltext" in query:
        _, identifier = normalized_id(query["fulltext"])
        read_jats(raw, [identifier])
        return [("bibliography", dict(identifier=identifier))]
    row = json.loads(raw)
    bibliography = [dict(identifier=item["id"], title=item.get("title", ""))
                    for item in row["resultList"]["result"]]
    return counts(query, "Europe PMC", int(row["hitCount"]), bibliography)


def request(query):
    if "fulltext" in query:
        kind, identifier = normalized_id(query["fulltext"])
        if kind != "pmcid":
            raise ValueError("OA full text requires a PMCID")
        return ROOT + "/" + identifier + "/fullTextXML", {}
    term, start, end, category = literature_filters(query)
    design = 'PUB_TYPE:review' if category == "review" else '(PUB_TYPE:"journal article" NOT (PUB_TYPE:review OR PUB_TYPE:editorial OR PUB_TYPE:comment OR PUB_TYPE:letter))'
    return ROOT + "/search", dict(query=f"({term}) AND {design} AND FIRST_PDATE:[{start} TO {end}]", format="json")


def fetch(query, transport, cache=None):
    if "fulltext" in query:
        result = replay("Europe PMC", *request(query), transport, parse, query, cache)
        if result.outcome != "ok":
            return [result]
        source = read_jats(result.raw, [query["fulltext"]]).model_copy(update=dict(request_url=result.source.request_url,
            retrieval_outcome=result.outcome, exists=result.source.exists, acquired_at=result.source.acquired_at, data_version=result.source.data_version))
        facts = tuple(f.model_copy(update={"source":source.id}) for f in result.facts)
        return [replace(result, source=source, facts=facts)]
    return literature(query, transport, cache, "Europe PMC", request, parse)
