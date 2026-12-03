from typing import Annotated, Literal, Self
from pydantic import AwareDatetime, Field, model_validator
from medsci_forge.l1_ledger import CardID, ClaimID, Contract, EdgeID, Hash, Text, digest
from medsci_forge.l2_mechanism import Context


class HypothesisCard(Contract):
    id: CardID
    mode: Literal["vertical", "horizontal", "other"]
    hypothesis: Text
    mechanism_chain: Annotated[tuple[EdgeID, ...], Field(min_length=1)]
    source_context: Context | None = None
    target_context: Context | None = None
    target: Text
    positive_regulation: Text
    negative_regulation: Text
    rescue: Text

    @model_validator(mode="after")
    def transfer_contexts(self) -> Self:
        if self.mode == "horizontal" and (not self.source_context or not self.target_context
                                          or self.source_context == self.target_context):
            raise ValueError("horizontal transfer requires two distinct contexts")
        return self


class Score(Contract):
    value: Annotated[int, Field(strict=True, ge=0, le=5)]
    rationale: Text
    evidence: Annotated[tuple[ClaimID, ...], Field(min_length=1)]
    confidence: Literal["low", "medium", "high"]


class ScoreBreakdown(Contract):
    novelty: Score
    evidence_strength: Score
    transferability: Score
    wetlab_tractability: Score
    reviewer_appeal: Score


class Candidate(Contract):
    card: HypothesisCard
    scores: ScoreBreakdown
    failure_reason: Text
    closest_work: Text
    closest_evidence: tuple[ClaimID, ...]
    label: Literal["AI 建议，非作者裁决"] = "AI 建议，非作者裁决"


class TopicRecommendation(Contract):
    candidates: Annotated[tuple[Candidate, ...], Field(min_length=3, max_length=5)]

    @model_validator(mode="after")
    def unique_cards(self) -> Self:
        if len({c.card.id for c in self.candidates}) != len(self.candidates):
            raise ValueError("duplicate candidate")
        return self


class Rejection(Contract):
    candidate: CardID
    reason: Text


class HumanDecision(Contract):
    researcher: Text
    selected: CardID
    reason: Text
    rejected: tuple[Rejection, ...]
    decided_at: AwareDatetime
    recommendation_hash: Hash

    def matches(self, recommendation: TopicRecommendation) -> bool:
        ids = [self.selected, *(r.candidate for r in self.rejected)]
        return (self.recommendation_hash == digest(recommendation.canonical())
                and len(set(ids)) == len(ids)
                and set(ids) == {c.card.id for c in recommendation.candidates})
