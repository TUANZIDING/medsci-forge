from tests.supportv1 import *


@pytest.mark.parametrize("n,valid", [(2, False), (3, True), (5, True), (6, False)])
def test_card_count(n, valid):
    cards = [candidate(i) for i in range(n)]
    if valid:
        assert len(TopicRecommendation(candidates=cards).candidates) == n
    else:
        with pytest.raises(ValidationError):
            TopicRecommendation(candidates=cards)


def test_recommendation_closure_and_decision(ledger):
    for record in (Source(**SOURCE), Claim(**CLAIM), MechanismEdge(**EDGE)):
        ledger.append(record)
    candidates = [candidate(i) for i in range(3)]
    for item in candidates:
        ledger.append(item.card)
    recommendation = TopicRecommendation(candidates=candidates)
    ledger.validate_recommendation(recommendation)
    decision = HumanDecision(researcher="fixture", selected="HYP-1", reason="fixture rationale",
                             rejected=[dict(candidate=f"HYP-{i}", reason="fixture reason") for i in [0, 2]],
                             decided_at=TIME, recommendation_hash=digest(recommendation.canonical()))
    assert decision.matches(recommendation)
    candidates[0] = candidates[0].model_copy(update={"failure_reason": "PMID: 00000000"})
    revised = TopicRecommendation(candidates=candidates)
    assert not decision.matches(revised)
    with pytest.raises(ValueError, match="00000000"):
        ledger.validate_recommendation(revised)


def test_horizontal_context_and_score_contracts():
    from medsci_forge.l3_hypothesis import HypothesisCard, ScoreBreakdown
    item = candidate(1)
    with pytest.raises(ValidationError, match="two distinct contexts"):
        HypothesisCard(**(item.card.model_dump() | dict(mode="horizontal")))
    with pytest.raises(ValidationError, match="extra_forbidden"):
        ScoreBreakdown(**(item.scores.model_dump() | dict(total=5)))
