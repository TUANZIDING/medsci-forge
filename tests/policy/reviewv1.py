"""Regression probes from the phase-1 source review. All data are fictional."""
import json

import pytest
from pydantic import ValidationError

from tests.supportv1 import CLAIM, CONTEXT, SOURCE, EDGE, TIME
from medsci_forge.cli import main
from medsci_forge.l1_ledger import Claim, Context, Source
from medsci_forge.l2_mechanism import MechanismEdge
from medsci_forge.policy import ContextRules, assess_edge, mediation

REVIEW = dict(mode="human", assessor="fixture", at=TIME, reason="fixture")


def claim(a="A", b="M", kind="perturbation_gain", direction="increase", **fields):
    return Claim(**(CLAIM | dict(id="CLM-"+a+b, intervened_or_observed=a, readout=b,
               evidence_type=kind, direction=direction, status=dict(supports="supported"), review=REVIEW) | fields))


def rescue(outcome):
    return claim("M","Y","rescue_or_epistasis",id="CLM-rescue",upstream="A",rescue_outcome=outcome,
                 effect_comparison="upstream_effect_with_vs_without_mediator_intervention")


def assess(*rows):
    return mediation("A","M","Y",Context(**CONTEXT),rows,ContextRules())


def edge(*rows, **fields):
    model = MechanismEdge(**(EDGE | dict(subject="A",object="M",polarity="activation") | fields))
    return assess_edge(model,rows,ContextRules()).report()


def source(**fields):
    return Source(**(SOURCE | dict(passages=CLAIM["passages"]) | fields))


def test_b1_enhanced():
    result = assess(claim(),claim("M","Y"),rescue("enhanced"))
    assert result["grade"] == "contradicted"
    assert result["negative_evidence"][0]["id"] == "CLM-rescue"


def test_b2_direction():
    result = assess(claim(),claim("M","Y"),claim("A","Y","perturbation_loss"),rescue("attenuated"))
    assert result["grade"] == "direction_inconsistent"
    assert result["direction_check"]["A_to_Y"] == {"CLM-AY":-1}


def test_b3_trace():
    result = assess(claim(),claim("M","Y",direction="no_effect",null_class="informative_null"))
    assert result["grade"] == "contradicted"
    assert result["negative_evidence"][0]["null_class"] == "informative_null"
    assert edge(claim(kind="review_or_secondary"),claim(direction="decrease",id="CLM-opp"))["grade"] == "contested"
    assert edge(claim(a="a"))["excluded"]["CLM-aM"] == "entity_mismatch"


def test_b4_passages(ledger):
    ledger.append(source())
    with pytest.raises(ValueError,match="passage not registered on source"):
        ledger.append(claim(passages=[CLAIM["passages"][0] | dict(locator="false")]))
    ledger.append(claim())


def test_parallel_readouts_do_not_establish_mediation(ledger,tmp_path,capsys):
    ledger.append(source())
    for row in (claim(),claim("A","Y")):
        ledger.append(row)
    result = assess(*ledger.claims())
    assert result["grade"] == "parallel_readouts_only"
    assert result["grade"] != "mediation_supported"
    ctx = tmp_path/"ctx.json"
    ctx.write_text(json.dumps(CONTEXT))
    assert main(["--db",str(ledger.path),"mediation","assess","A","M","Y","--context",str(ctx)]) == 0
    assert json.loads(capsys.readouterr().out) == json.loads(json.dumps(result))


@pytest.mark.parametrize("required",[(),("tissue",)])
def test_b6_species(required):
    with pytest.raises(ValidationError):
        ContextRules(required=required)


def test_r1_source_status(ledger):
    ledger.append(source(exists="unresolved"))
    ledger.append(claim())
    assert edge(*ledger.claims())["excluded"]["CLM-AM"] == "source_unresolved"


def test_r2_event(ledger):
    from medsci_forge.l1_ledger import EvidenceStatusEvent
    ledger.append(source())
    ledger.append(claim())
    fingerprint = ledger.show("CLM-AM")["hash"]
    assert edge(*ledger.claims())["provisional"]
    ledger.append(EvidenceStatusEvent(id="EVT-one",claim="CLM-AM",layer="editorial",value="retracted",review=REVIEW,at=TIME))
    assert edge(*ledger.claims())["excluded"]["CLM-AM"] == "retracted"
    assert ledger.show("CLM-AM")["hash"] == fingerprint


def test_r3_partial_unsigned():
    assert assess(claim(),rescue("attenuated"))["grade"] == "partial_mediation_evidence"
    unsigned = claim(kind="direct_biochemical",direction="undetermined")
    assert edge(unsigned)["grade"] == "direct_unsigned"
    assert edge(unsigned,relation="interaction",polarity="unknown")["grade"] == "direct"


def test_foreign_chain_stays_outside_grade():
    ctx = Context(**(CONTEXT | dict(species="other")))
    result = mediation("A","M","Y",ctx,[claim(),claim("M","Y"),rescue("attenuated")],ContextRules(required=["species"]))
    assert result["grade"] == "context_mismatch"
    assert set(result["excluded"].values()) == {"context_mismatch:species"}


@pytest.mark.parametrize("field",["excerpt","locator"])
def test_exact_source_binding(ledger,field):
    ledger.append(source())
    with pytest.raises(ValueError,match="passage not registered on source"):
        ledger.append(claim(passages=[CLAIM["passages"][0] | {field:"unregistered"}]))
    ledger.append(claim())


def test_rescue_outcome_contract():
    with pytest.raises(ValidationError, match="rescue_outcome"):
        claim(rescue_outcome="abolished")
    with pytest.raises(ValidationError, match="rescue_outcome"):
        claim("M","Y","rescue_or_epistasis",upstream="A",
              effect_comparison="upstream_effect_with_vs_without_mediator_intervention")


def test_negative_rescue_and_exclusions():
    null = claim("M","Y","rescue_or_epistasis","no_effect",id="CLM-null",upstream="A",
                 effect_comparison="upstream_effect_with_vs_without_mediator_intervention",
                 rescue_outcome="unchanged",null_class="informative_null")
    assert assess(claim(),claim("M","Y"),null)["grade"] == "contradicted"
    assert assess(claim(),claim("M","Y"),null,rescue("abolished"))["grade"] == "contested"
    uninformative = claim(direction="no_effect",null_class="measurement_failure")
    assert edge(uninformative)["excluded"] == {"CLM-AM":"non_informative_null"}
    assert assess(uninformative)["excluded"] == {"CLM-AM":"non_informative_null"}


def test_event_timestamp_order(ledger):
    from medsci_forge.l1_ledger import EvidenceStatusEvent
    ledger.append(source(exists="resolved"))
    ledger.append(claim())
    for eid,value,at in [("new","retracted",TIME),("old","checked_clear","2020-01-01T00:00:00Z")]:
        ledger.append(EvidenceStatusEvent(id="EVT-"+eid,claim="CLM-AM",layer="editorial",
            value=value,review=REVIEW,at=at))
    assert edge(*ledger.claims())["excluded"] == {"CLM-AM":"retracted"}


def test_unsigned_direct_with_directional_intervention():
    unsigned = claim(kind="direct_biochemical", direction="undetermined", id="CLM-binding")
    assert edge(unsigned, claim())["grade"] == "direct"
    assert edge(unsigned, claim(), claim(direction="decrease", id="CLM-opposite"))["grade"] == "contested"


def test_mediation_includes_excluded_legacy_claim():
    from medsci_forge.l1_ledger.storagev1 import ClaimView

    view = ClaimView()
    view.excluded["CLM-legacy"] = "legacy_unclassified"
    view.append(claim("Q", "Z", id="CLM-other"))
    view.excluded["CLM-other"] = "source_unresolved"
    result = mediation("A", "M", "Y", Context(**CONTEXT), view, ContextRules())
    assert result["excluded"] == {"CLM-legacy": "legacy_unclassified"}
