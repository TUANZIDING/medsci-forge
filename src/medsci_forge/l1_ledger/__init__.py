"""Immutable record contracts and canonical content hashing."""
import hashlib
import json
import re
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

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


class Source(Contract):
    id: SourceID
    kind: Literal["pmid", "doi", "pmcid", "dataset", "file"]
    identifier: Text
    acquired_at: AwareDatetime
    acquisition_method: Text
    content_hash: Hash

    @model_validator(mode="after")
    def valid_identifier(self) -> Self:
        patterns = {"pmid": r"[1-9][0-9]*", "doi": r"10\.[0-9]{4,9}/[!-~]+",
                    "pmcid": r"PMC[1-9][0-9]*"}
        if self.kind in patterns and not re.fullmatch(patterns[self.kind], self.identifier, re.I):
            raise ValueError("invalid source identifier")
        return self


class EvidenceStatus(Contract):
    exists: Literal["unverified", "resolved", "unresolved"] = "unverified"
    supports: Literal["unverified", "supported", "not_supported", "partial"] = "unverified"
    method_checked: Literal["unverified", "checked", "concerns"] = "unverified"
    editorial: Literal["unverified", "checked_clear", "retracted", "corrected", "concern"] = "unverified"


class Passage(Contract):
    source: SourceID
    locator: Text
    excerpt: Text
    access: Literal["fulltext", "supplement", "figure_legend"]


class Claim(Contract):
    id: ClaimID
    text: Text
    level: Literal["fact", "association", "speculation"]
    sources: Annotated[tuple[SourceID, ...], Field(min_length=1)]
    passages: tuple[Passage, ...] = ()
    status: EvidenceStatus = EvidenceStatus()

    @model_validator(mode="after")
    def check_passages(self) -> Self:
        if any(p.source not in self.sources for p in self.passages):
            raise ValueError("passage outside cited sources")
        if self.status.supports != "unverified" and not self.passages:
            raise ValueError("support assessment requires a located passage")
        return self


class Receipt(Contract):
    artifact: Text
    approved_by: Text
    approved_at: AwareDatetime
    content_hash: Hash

    def matches(self, artifact: str, content: bytes) -> bool:
        return self.artifact == artifact and digest(content) == self.content_hash
