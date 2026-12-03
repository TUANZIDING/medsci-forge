from typing import Annotated, Literal
from pydantic import Field
from medsci_forge.l1_ledger import Context, ClaimID, Contract, EdgeID, Text


class MechanismEdge(Contract):
    id: EdgeID
    subject: Text
    object: Text
    relation: Literal["association", "regulation", "interaction"]
    polarity: Literal["activation", "inhibition", "unknown"]
    context: Context
    claims: Annotated[tuple[ClaimID, ...], Field(min_length=1)]
    curated_by: Text

    def assess(self, ledger, rules=None):
        from medsci_forge.policy import ContextRules, assess_edge
        return assess_edge(self, ledger.claims(self.claims), rules or ContextRules())
