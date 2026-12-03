"""GraphQL field selection adapted from VeriBench 75b16df src/workers/pathway_translation.py."""
import json
from .replayv1 import replay

URL = "https://api.platform.opentargets.org/api/v4/graphql"
DOCUMENT = """query Lookup($gene:String!, $disease:String!) {
  target(ensemblId:$gene) { id approvedSymbol homologues {
    targetGeneSymbol speciesId isHighConfidence homologyType } }
  disease(efoId:$disease) { id name associatedTargets(ensemblIds:[$gene]) {
    rows { target { id } score } } }
}"""


def fetch(query, transport, cache=None):
    if "term" in query:
        document = """query Search($term:String!) {search(queryString:$term,entityNames:["target","disease"],
          page:{index:0,size:25}) {hits {object {... on Target {id approvedSymbol}
                                               ... on Disease {id name}}}}}"""
        def parse_hits(body):
            payload = json.loads(body)
            if payload.get("errors"):
                raise ValueError("GraphQL search failed")
            for hit in payload["data"]["search"]["hits"]:
                row = hit["object"]
                if "approvedSymbol" in row:
                    yield "target", dict(identifier=row["id"], symbol=row["approvedSymbol"])
                else:
                    yield "disease", dict(identifier=row["id"], name=row["name"])
        params = dict(query=document, variables=json.dumps({"term":query["term"]}))
        return [replay("Open Targets", URL, params, transport, parse_hits, cache)]
    params = dict(query=DOCUMENT, variables=json.dumps({"gene":query["gene"], "disease":query["disease"]}, sort_keys=True))
    def parse(body):
        payload = json.loads(body)
        if payload.get("errors"):
            raise ValueError("GraphQL error")
        target = payload["data"]["target"]
        disease = payload["data"]["disease"]
        if target:
            if target["id"] != query["gene"]:
                raise ValueError("unexpected target")
            yield "target", dict(identifier=target["id"], symbol=target["approvedSymbol"])
            for row in target["homologues"] or []:
                if row["homologyType"].startswith("ortholog"):
                    flag = row["isHighConfidence"]
                    if str(flag).lower() not in {"0","1","false","true"}:
                        raise ValueError("missing confidence")
                    yield "orthology", dict(subject=target["id"], symbol=row["targetGeneSymbol"],
                        species=str(row["speciesId"]), high_confidence=str(flag).lower() in {"true","1"})
        if disease:
            if disease["id"] != query["disease"]:
                raise ValueError("unexpected disease")
            yield "disease", dict(identifier=disease["id"], name=disease["name"])
            for row in disease["associatedTargets"]["rows"]:
                if row["target"]["id"] == query["gene"]:
                    score = float(row["score"])
                    if not 0 <= score <= 1:
                        raise ValueError("invalid association score")
                    yield "target_disease_association", dict(subject=query["gene"], disease=disease["id"], score=score)
    return [replay("Open Targets", URL, params, transport, parse, cache)]
