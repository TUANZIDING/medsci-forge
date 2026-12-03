"""Synthetic response shapes only. The donor PMID tests parsing, never a scientific claim."""
import json
from datetime import datetime, UTC
import pytest
from medsci_forge.l0_adapters import pubmedv1, europepmcv1, omnipathv1, targetsv1, atlasv1
from medsci_forge.l0_adapters.replayv1 import Response
from medsci_forge.l1_ledger import digest
from medsci_forge.l2_mechanism import MechanismEdge
from tests.l0_adapters.verificationv1 import PMID
from tests.supportv1 import CONTEXT, EDGE

STAMP = datetime(2025, 1, 1, tzinfo=UTC)
TERM = dict(term="fictional", end="2025-01-01")
HEADER = b"Gene\tTissue\tnTPM\n"
TABLE = HEADER + b"A\tfixture\t3.5\n"
INTERACTION = dict(source="A", target="M", is_directed=True, evidences={
    "positive":[dict(resource="Reactome",dataset="omnipath",references=[PMID])],"negative":[]})
TARGET = dict(id="A", approvedSymbol="A", homologues=[dict(targetGeneSymbol="X",
              speciesId="fixture", isHighConfidence=True, homologyType="ortholog_one2one")])
DISEASE = dict(id="D", name="fixture", associatedTargets={"rows":[dict(target={"id":"A"},score=0.3)]})
CASES = [
    (pubmedv1, TERM, {"esearchresult":{"count":"3","idlist":[PMID]}},{"esearchresult":{"count":"0","idlist":[]}}),
    (europepmcv1, TERM, {"hitCount":4,"resultList":{"result":[dict(id=PMID,title="Fictional")]}},
                        {"hitCount":0,"resultList":{"result":[]}}),
    (omnipathv1, dict(subject="A",resource="Reactome"), [INTERACTION], []),
    (targetsv1, dict(gene="A",disease="D"), {"data":{"target":TARGET,"disease":DISEASE}},
                     {"data":{"target":None,"disease":None}}),
    (atlasv1, dict(file="fixture.tsv",gene="A",level="tissue"), TABLE, HEADER),
]


def fixture(case, scenario="ok", cache=None):
    adapter, query, success, empty = case
    body = empty if scenario == "zero" else success
    if not isinstance(body,bytes):
        body = json.dumps(body).encode()
    if scenario == "malformed":
        body = b"?"
    def transport(url, params):
        if scenario == "timeout":
            raise TimeoutError()
        return Response({"limited":429,"unavailable":503}.get(scenario,200), body, STAMP,"fixture-v1")
    if adapter == atlasv1:
        query = query | {"sha256":digest(body)}
    return adapter.fetch(query,transport,cache)


@pytest.mark.parametrize("case", CASES, ids=["pubmed","epmc","omnipath","targets","atlas"])
@pytest.mark.parametrize("scenario", ["ok","zero","limited","malformed","unavailable","timeout"])
def test_replay(ledger, case, scenario):
    cache = {}
    results = fixture(case,scenario,cache)
    assert results
    for result in results:
        ledger.ingest(result)
        ledger.ingest(result)
        assert ledger.show(result.source.id)["record"]["content_hash"] == digest(result.raw)
        assert result.source.exists == ("resolved" if scenario == "ok" else "unverified")
        assert result.outcome == {"limited":"http_429","unavailable":"http_503","timeout":"TimeoutError"}.get(scenario,scenario)
        assert all(ledger.show(f.id)["record"]["source"] == result.source.id for f in result.facts)
    assert bool(cache) == (scenario == "ok")


def test_literature_counts_separate():
    counts = [f.fields for case in CASES[:2] for r in fixture(case) for f in r.facts if f.kind=="literature_count"]
    assert len(counts) == 12
    assert {(x["provider"],x["count"]) for x in counts} == {("PubMed",3),("Europe PMC",4)}
    assert len({(x["provider"],x["window"],x["category"]) for x in counts}) == 12


def test_database_grade(ledger):
    result, = fixture(CASES[2])
    ledger.ingest(result)
    obs = omnipathv1.curated_claim(result,result.facts[0],CONTEXT)
    ledger.append(obs)
    edge = MechanismEdge(**(EDGE | dict(subject="A",object="M",claims=[obs.id])))
    report = edge.assess(ledger).report()
    assert report["grade"] == "asserted_only"
    assert report["primary_extraction_queue"] == {"supporting": [PMID], "opposing": []}


def test_epmc_fulltext(ledger):
    # Identifier from donor pathway_activity.py. All article text is fictional.
    identifier = "PMC6885608"
    xml = f"<article><front><article-meta><article-id pub-id-type='pmc'>{identifier}</article-id></article-meta></front><body><sec><title>Results</title><p>Fictional fixture.</p></sec></body></article>".encode()
    result, = europepmcv1.fetch({"fulltext":identifier},lambda *_:Response(200,xml,STAMP))
    assert result.source.passages[0].origin == "extracted"
    ledger.ingest(result)


def test_atlas_cell_types_and_hash():
    body = b"Gene\tCell type\tnTPM\nA\tfixture\t0\n"
    query = dict(file="fixture.tsv",gene="A",level="cell_type",sha256=digest(body))
    transport = lambda *_: Response(200,body,STAMP)
    result, = atlasv1.fetch(query,transport)
    assert result.facts[0].fields["ntpm"] == 0
    cache = {}
    failed, = atlasv1.fetch(query | dict(sha256=digest(b"other")),transport,cache)
    assert failed.outcome == "malformed" and not cache


def test_targets_identifier_lookup():
    data = {"data":{"search":{"hits":[{"object":{"id":"A","approvedSymbol":"A"}},
                                    {"object":{"id":"D","name":"fixture"}}]}}}
    result, = targetsv1.fetch({"term":"fixture"},lambda *_:Response(200,json.dumps(data).encode(),STAMP))
    assert [f.kind for f in result.facts] == ["target","disease"]


def test_signed_references_belong_to_requested_resource():
    wrong = INTERACTION | {"evidences":{"positive":[dict(resource="other",dataset="omnipath",references=[PMID])],"negative":[]}}
    case = (omnipathv1, CASES[2][1], [INTERACTION | {"is_directed":False},wrong,INTERACTION], [])
    result, = fixture(case)
    assert len(result.facts) == 1
    assert result.facts[0].fields["locator"].startswith("$[2]")


def test_cache_replays_only_success():
    cache = {}
    case = CASES[0]
    fixture(case, cache=cache)
    def no_transport(*_):
        pytest.fail("cached request unexpectedly called transport")
    assert len(pubmedv1.fetch(TERM,no_transport,cache)) == 6


def test_pubmed_bibliography(ledger):
    from tests.l0_adapters.verificationv1 import SUCCESS
    result, = pubmedv1.fetch({"ids":[PMID]},lambda *_:Response(200,json.dumps(SUCCESS).encode(),STAMP))
    ledger.ingest(result)
    assert result.facts[0].fields["title"] == SUCCESS["result"][PMID]["title"]


def test_secondary_direction():
    from tests.policy.reviewv1 import claim, edge
    negative = INTERACTION | {"evidences": {"positive": [], "negative": INTERACTION["evidences"]["positive"]}}
    adapter, query, _, empty = CASES[2]
    result, = fixture((adapter, query, [negative], empty))
    curated = adapter.curated_claim(result, result.facts[0], CONTEXT)
    report = edge(curated)
    assert report["grade"] == "contradicted"
    assert report["opposing"] == [curated.id]
    assert report["primary_extraction_queue"] == {"supporting": [], "opposing": [PMID]}
    assert edge(curated, claim())["grade"] == "contested"
    positive, = fixture(CASES[2])
    assert edge(adapter.curated_claim(positive, positive.facts[0], CONTEXT), claim())["grade"] == "perturbation_supported"
    for kind in ("review_or_secondary", "curated_database"):
        unsigned = claim(kind=kind, direction="undetermined")
        assert edge(unsigned)["unsigned_secondary"] == [unsigned.id]
        assert edge(claim(kind=kind, direction="decrease"))["grade"] == "contradicted"


@pytest.mark.parametrize("change", ["fabricated", "missing", "unknown_adapter"])
def test_ingest_rederives_facts(ledger, change):
    from dataclasses import replace
    result, = fixture(CASES[2])
    fact, = result.facts
    if change == "fabricated":
        result = replace(result, facts=(fact.model_copy(update={"fields": fact.fields | {"object": "Q"}}),))
    elif change == "missing":
        result = replace(result, facts=())
    else:
        result = replace(result, adapter="outside")
    with pytest.raises(ValueError, match="unknown adapter" if change == "unknown_adapter" else "facts not derivable from response"):
        ledger.ingest(result)
    with ledger.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0


@pytest.mark.parametrize("kind", ["curated_database", "review_or_secondary"])
def test_unknown_polarity_secondary(kind):
    from tests.policy.reviewv1 import claim, edge
    negative = claim(kind=kind, direction="decrease", id="CLM-negative")
    positive = claim(kind=kind, id="CLM-positive")
    report = edge(negative, polarity="unknown")
    assert report["grade"] == "asserted_only"
    assert report["supporting"] == [negative.id]
    for other in (positive, claim()):
        conflict = edge(negative, other, polarity="unknown")
        assert conflict["grade"] == "contested"
        assert conflict["opposing"] == [negative.id]


@pytest.mark.parametrize("scenario,exists,status,outcome", [
    ("unavailable", "resolved", 503, "http_503"), ("ok", "unverified", 200, "ok"),
    ("unavailable", "unverified", 503, "http_429"), ("timeout", "unverified", 503, "TimeoutError"),
    ("unavailable", "unverified", 0, "http_503"), ("zero", "resolved", 200, "ok"),
])
def test_response_metadata_consistency(ledger, scenario, exists, status, outcome):
    from dataclasses import replace
    result = fixture(CASES[0], scenario)[0]
    source = result.source.model_copy(update=dict(exists=exists, retrieval_outcome=outcome))
    with pytest.raises(ValueError, match="^response metadata mismatch$"):
        ledger.ingest(replace(result, source=source, http_status=status, outcome=outcome))
    with ledger.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0


@pytest.mark.parametrize("index,key,value", [(0,"window","5y"), (1,"window","5y"),
                                             (0,"category","review"), (1,"category","review"),
                                             (2,"subject","different")])
def test_query_matches_recorded_request(ledger, index, key, value):
    from dataclasses import replace
    result = fixture(CASES[index])[0]
    facts = tuple(f.model_copy(update={"fields": f.fields | {key: value}})
                  if f.kind == "literature_count" else f for f in result.facts)
    with pytest.raises(ValueError, match="^query does not match request$"):
        ledger.ingest(replace(result, query=result.query | {key: value}, facts=facts))
    with ledger.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0
