"""Europe PMC search and OA full text. Adapted endpoint from VeriBench 75b16df src/workers/fulltext_reader.py."""
import json
from .replayv1 import literature, replay, Result
from .literaturev1 import normalized_id, read_jats

ROOT = "https://www.ebi.ac.uk/europepmc/webservices/rest"


def fetch(query, transport, cache=None):
    if "fulltext" in query:
        kind, identifier = normalized_id(query["fulltext"])
        if kind != "pmcid":
            raise ValueError("OA full text requires a PMCID")
        parsed = []
        def article(body):
            source = read_jats(body, [identifier])
            parsed.append(source)
            yield "bibliography", dict(identifier=identifier)
        result = replay("Europe PMC", ROOT + "/" + identifier + "/fullTextXML", {}, transport, article, cache)
        if not parsed:
            return [result]
        source = parsed[0].model_copy(update=dict(request_url=result.source.request_url,
            retrieval_outcome=result.outcome, acquired_at=result.source.acquired_at, data_version=result.source.data_version))
        facts = tuple(f.model_copy(update={"source":source.id}) for f in result.facts)
        return [Result(source, facts, result.outcome, result.raw)]
    def parameters(term, start, end, category):
        design = 'PUB_TYPE:review' if category == "review" else '(PUB_TYPE:"journal article" NOT (PUB_TYPE:review OR PUB_TYPE:editorial OR PUB_TYPE:comment OR PUB_TYPE:letter))'
        return dict(query=f"({term}) AND {design} AND FIRST_PDATE:[{start or '1000-01-01'} TO {end}]", format="json")
    def parse(body):
        row = json.loads(body)
        return int(row["hitCount"]), [dict(identifier=item["id"], title=item.get("title",""))
                                     for item in row["resultList"]["result"]]
    return literature(query, transport, cache, "Europe PMC", ROOT + "/search", parameters, parse)
