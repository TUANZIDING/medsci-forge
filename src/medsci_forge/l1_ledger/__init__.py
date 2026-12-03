"""Immutable record contracts and canonical content hashing."""
import hashlib
import json
import re
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator, ValidationInfo

Text = Annotated[str, Field(min_length=1)]
Hash = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
SourceID = Annotated[str, Field(pattern=r"^SRC-[A-Za-z0-9]+$")]
ClaimID = Annotated[str, Field(pattern=r"^CLM-[A-Za-z0-9]+$")]
EdgeID = Annotated[str, Field(pattern=r"^EDGE-[A-Za-z0-9]+$")]
CardID = Annotated[str, Field(pattern=r"^HYP-[A-Za-z0-9]+$")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    def canonical(self) -> bytes:
        return json.dumps(self.model_dump(mode="json"), ensure_ascii=False,
                          sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class EvidenceStatus(Contract):
    exists: Literal["unverified", "resolved", "unresolved"] = "unverified"
    supports: Literal["unverified", "supported", "not_supported", "partial"] = "unverified"
    method_checked: Literal["unverified", "checked", "concerns"] = "unverified"
    editorial: Literal["unverified", "checked_clear", "retracted", "corrected", "concern"] = "unverified"


class Passage(Contract):
    origin: Literal["extracted", "declared"] = "declared"
    source: SourceID
    locator: Text
    excerpt: Text
    access: Literal["fulltext", "supplement", "figure_legend"]


class Source(Contract):
    id: SourceID
    kind: Literal["pmid", "doi", "pmcid", "dataset", "file"]
    identifier: Text
    request_url: str | None = None
    parameters: dict[str, str] = {}
    data_version: str | None = None
    retrieval_outcome: str | None = None
    acquired_at: AwareDatetime
    acquisition_method: Text
    content_hash: Hash
    exists: Literal["unverified", "resolved", "unresolved"] = "unverified"
    passages: tuple[Passage, ...] = ()

    @model_validator(mode="after")
    def valid_identifier(self) -> Self:
        if any(p.source != self.id for p in self.passages):
            raise ValueError("source passage ID mismatch")
        patterns = {"pmid": r"[1-9][0-9]*", "doi": r"10\.[0-9]{4,9}/[!-~]+",
                    "pmcid": r"PMC[1-9][0-9]*"}
        if self.kind in patterns and not re.fullmatch(patterns[self.kind], self.identifier, re.I):
            raise ValueError("invalid source identifier")
        return self


class Context(Contract):
    ontology_id: Annotated[str, Field(pattern=r"^(?:EFO|MONDO)[:_][0-9]+$")] | None = None
    species: Text
    tissue: Text
    cell_type: Text
    disease_or_model: Text


class SupportReview(Contract):
    mode: Literal["human", "rule"]
    assessor: Text
    reason: Text
    at: AwareDatetime


class Claim(Contract):
    evidence_type: Literal["observational_correlation", "genetic_association", "perturbation_loss",
                           "perturbation_gain", "rescue_or_epistasis", "direct_biochemical",
                           "review_or_secondary", "curated_database"]
    primary_pmids: tuple[Annotated[str, Field(pattern=r"^[1-9][0-9]*$")], ...] = ()
    intervened_or_observed: Text
    readout: Text
    direction: Literal["increase", "decrease", "no_effect", "undetermined"]
    context: Context
    rescue_outcome: Literal["attenuated", "abolished", "unchanged", "enhanced"] | None = None
    upstream: Text | None = None
    effect_comparison: Literal["upstream_effect_with_vs_without_mediator_intervention"] | None = None
    null_class: Literal["measurement_failure", "uninterpretable", "imprecise", "informative_null"] | None = None
    review: SupportReview | None = None
    id: ClaimID
    text: Text
    level: Literal["fact", "association", "speculation"]
    sources: Annotated[tuple[SourceID, ...], Field(min_length=1)]
    passages: tuple[Passage, ...] = ()
    status: EvidenceStatus = EvidenceStatus()

    @model_validator(mode="after")
    def check_passages(self, info: ValidationInfo) -> Self:
        legacy = bool(info.context and info.context.get("legacy"))
        if (self.evidence_type == "rescue_or_epistasis") != (self.rescue_outcome is not None) and not legacy:
            raise ValueError("rescue_outcome is required exclusively for rescue evidence")
        if self.rescue_outcome and (self.rescue_outcome == "unchanged") != (self.direction == "no_effect"):
            raise ValueError("unchanged rescue must be classified as a no-effect observation")
        if any(p.source not in self.sources for p in self.passages):
            raise ValueError("passage outside cited sources")
        if not self.passages:
            raise ValueError("support assessment requires a located passage")
        if self.status.supports != "unverified" and self.review is None:
            raise ValueError("support assessment requires an attributed review")
        if (self.direction == "no_effect") != (self.null_class is not None):
            raise ValueError("classify each no-effect outcome")
        if (self.evidence_type == "rescue_or_epistasis") != (self.upstream is not None):
            raise ValueError("rescue requires the upstream exposure")
        if (self.upstream is not None) != (self.effect_comparison is not None):
            raise ValueError("rescue requires a comparison of the upstream effect")
        return self


class Receipt(Contract):
    artifact: Text
    approved_by: Text
    approved_at: AwareDatetime
    content_hash: Hash

    def matches(self, artifact: str, content: bytes) -> bool:
        return self.artifact == artifact and digest(content) == self.content_hash

class EventReview(SupportReview):
    # Incomplete reversal attempts are retained for audit.
    reason: str


class EvidenceStatusEvent(Contract):
    supersedes: Annotated[str, Field(pattern=r"^EVT-[A-Za-z0-9]+$")] | None = None
    id: Annotated[str, Field(pattern=r"^EVT-[A-Za-z0-9]+$")]
    claim: ClaimID
    layer: Literal["exists", "supports", "method_checked", "editorial"]
    value: Text
    review: EventReview
    at: AwareDatetime

    @model_validator(mode="after")
    def check_value(self) -> Self:
        if not self.review.reason and not (self.layer == "editorial" and self.value != "retracted"):
            raise ValueError("status review requires a reason")
        EvidenceStatus.model_validate({self.layer: self.value})
        return self


class SourceStatusEvent(Contract):
    id: Annotated[str, Field(pattern=r"^SEV-[A-Za-z0-9]+$")]
    source: SourceID
    layer: Literal["exists", "passages_verified"]
    value: Literal["unverified", "resolved", "unresolved", "verified", "failed"]
    review: SupportReview
    at: AwareDatetime
    missing_passages: tuple[Passage, ...] = ()

    @model_validator(mode="after")
    def validate_layer(self) -> Self:
        allowed = {"exists": {"unverified", "resolved", "unresolved"},
                   "passages_verified": {"verified", "failed"}}
        if self.value not in allowed[self.layer] or bool(self.missing_passages) != (self.value == "failed"):
            raise ValueError("invalid source status for layer")
        return self


class Entity(Contract):
    id: Annotated[str, Field(pattern=r"^ENT-[A-Za-z0-9]+$")]
    species: Text
    standard_id: Annotated[str, Field(pattern=r"^(?:ENS[A-Z]*G[0-9]+|HGNC:[0-9]+)$")]
    symbol: Text
    synonyms: tuple[Text, ...] = ()


class ResourceFact(Contract):
    id: Annotated[str, Field(pattern=r"^FAC-[A-Za-z0-9]+$")]
    source: SourceID
    kind: Literal["literature_count", "bibliography", "curated_interaction",
                  "target", "disease", "target_disease_association", "expression", "orthology"]
    fields: dict[str, str | int | float | bool | list[str]]
