from typing import Annotated, Literal
from pydantic import Field
from medsci_forge.l1_ledger import ClaimID, Contract, EdgeID, Text


class Context(Contract):
    species: Text
    tissue: Text
    cell_type: Text
    disease_or_model: Text


class MechanismEdge(Contract):
    id: EdgeID
    subject: Text
    object: Text
    relation: Text
    polarity: Literal["activation", "inhibition", "unknown"]
    context: Context
    claims: Annotated[tuple[ClaimID, ...], Field(min_length=1)]
    curated_by: Text
    confidence: Literal["low", "medium", "high"]
