from tests.supportv1 import *


# LESSONS 2026-11-23 反证、机制链与前期材料：平行读数不能单独确立中介。
def test_parallel_readouts_do_not_establish_mediation(ledger):
    ledger.append(Source(**SOURCE))
    ledger.append(Claim(**(CLAIM | dict(text="fixture parallel readouts without mediation experiment"))))
    try:
        ledger.append(MechanismEdge(**(EDGE | dict(relation="established mediation"))))
    except ValueError as error:
        assert "mediation" in str(error)
        return
    raise AssertionError("accepted established mediation based only on parallel readouts")


@pytest.mark.parametrize("injected", [{"grade":"direct"}, {"established":True}, {"mediation_supported":True}])
def test_no_grade_input(injected):
    with pytest.raises(ValidationError, match="extra_forbidden"):
        MechanismEdge(**EDGE, **injected)


def observed(kind, direction="increase", **extra):
    fields = CLAIM | dict(evidence_type=kind, direction=direction, review=dict(mode="human",
            assessor="fixture", at=TIME, reason="fixture"), status=dict(supports="supported")) | extra
    return Claim(**fields)


@pytest.mark.parametrize("pairs,grade", [
    ([("review_or_secondary","increase")], "asserted_only"),
    ([("genetic_association","increase")], "associated"),
    ([("perturbation_loss","decrease")], "perturbation_supported"),
    ([("perturbation_gain","increase"),("perturbation_loss","decrease")], "bidirectionally_supported"),
    ([("direct_biochemical","increase")], "direct"),
    ([("perturbation_gain","increase"),("perturbation_loss","increase")], "contested")])
def test_computed_levels(pairs, grade):
    from medsci_forge.policy import assess_edge, ContextRules
    claims = [observed(kind, direction, id=f"CLM-{i}") for i,(kind,direction) in enumerate(pairs)]
    result = assess_edge(MechanismEdge(**EDGE), claims, ContextRules())
    assert result.grade == grade


@pytest.mark.parametrize("label,expected", [("informative_null","contested"),("measurement_failure","perturbation_supported"),
    ("uninterpretable","perturbation_supported"),("imprecise","perturbation_supported")])
def test_null_class(label, expected):
    from medsci_forge.policy import assess_edge, ContextRules
    result = assess_edge(MechanismEdge(**EDGE), [observed("perturbation_gain"),
        observed("perturbation_gain","no_effect", null_class=label,id="CLM-null")], ContextRules())
    assert result.grade == expected


def test_pack_override_cannot_waive_review_or_locator():
    from medsci_forge.policy import ContextRules, assess_edge
    rules = ContextRules(required=["species"])
    edge = MechanismEdge(**EDGE)
    changed = dict(context=CONTEXT | dict(cell_type="another fixture"))
    result = assess_edge(edge, [observed("perturbation_gain", **changed)], rules)
    assert result.grade == "perturbation_supported"
    assert assess_edge(edge, [Claim(**(CLAIM | changed))], rules).grade == "insufficient_evidence"
    with pytest.raises(ValidationError, match="located passage"):
        observed("perturbation_gain", passages=[])


def test_unattributed_support_is_rejected():
    with pytest.raises(ValidationError, match="attributed review"):
        Claim(**CLAIM, status=EvidenceStatus(supports="supported"))
