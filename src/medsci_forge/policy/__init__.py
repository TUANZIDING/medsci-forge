"""Grade attributed, located observations, never counts of agreeing papers."""
from typing import Literal
from medsci_forge.l1_ledger import Claim, Context, Contract, Text

ContextField = Literal["species", "tissue", "cell_type", "disease_or_model"]
PERTURBATIONS = {"perturbation_loss", "perturbation_gain"}


class ContextRules(Contract):
    required: tuple[ContextField, ...] = ("species", "tissue", "cell_type", "disease_or_model")

    def differences(self, left, right):
        return [key for key in self.required if getattr(left, key).casefold() != getattr(right, key).casefold()]


def eligible(c):
    return bool(c.passages and c.review and c.status.supports == "supported"
                and c.status.editorial != "retracted")


def sign(c):
    """Normalize measured output to the effect of increasing the subject."""
    measured = {"increase": 1, "decrease": -1}.get(c.direction, 0)
    return -measured if c.evidence_type == "perturbation_loss" else measured


class EdgeAssessment(Contract):
    supporting: tuple[Claim, ...]
    opposing: tuple[Claim, ...]

    @property
    def grade(self):
        kinds = {c.evidence_type for c in self.supporting}
        primary = kinds - {"review_or_secondary"}
        if primary and self.opposing:
            return "contested"
        if "direct_biochemical" in kinds:
            return "direct"
        if PERTURBATIONS <= kinds:
            return "bidirectionally_supported"
        if PERTURBATIONS & kinds:
            return "perturbation_supported"
        if primary:
            return "associated"
        return "asserted_only" if kinds else "insufficient_evidence"

    def report(self):
        return dict(grade=self.grade, supporting=[c.id for c in self.supporting],
                    opposing=[c.id for c in self.opposing],
                    reason={c.id: [c.evidence_type, c.direction, c.null_class]
                            for c in (*self.supporting, *self.opposing)})


def assess_edge(edge, claims, rules):
    observations = [c for c in claims if eligible(c) and c.intervened_or_observed == edge.subject
                    and c.readout == edge.object and c.evidence_type != "rescue_or_epistasis"
                    and not rules.differences(c.context, edge.context)]
    expected = {"activation": 1, "inhibition": -1, "unknown": 0}[edge.polarity]
    if not expected:
        signs = {sign(c) for c in observations if c.evidence_type != "review_or_secondary"} - {0}
        expected = -1 if signs == {-1} else 1
    supporting, opposing = [], []
    for c in observations:
        if c.evidence_type == "review_or_secondary":
            supporting.append(c)
        elif sign(c) == expected:
            supporting.append(c)
        elif sign(c) == -expected or c.null_class == "informative_null":
            opposing.append(c)
    return EdgeAssessment(supporting=supporting, opposing=opposing)


def mediation(a: Text, m: Text, y: Text, context: Context, claims, rules: ContextRules):
    if len({a, m, y}) != 3:
        raise ValueError("mediation needs three distinct entities")
    roles = {"A_to_M": [], "M_to_Y": [], "rescue": [], "A_to_Y": []}
    differences = {}
    negatives = []
    for c in claims:
        if not eligible(c):
            continue
        pair = (c.intervened_or_observed, c.readout)
        if c.evidence_type == "rescue_or_epistasis" and c.upstream == a and pair == (m, y):
            role = "rescue"
        elif c.evidence_type in PERTURBATIONS:
            role = {(a, m): "A_to_M", (m, y): "M_to_Y", (a, y): "A_to_Y"}.get(pair)
        else:
            continue
        if not role:
            continue
        delta = rules.differences(context, c.context)
        if delta:
            if sign(c):
                differences[c.id] = (role, delta)
        elif sign(c):
            roles[role].append(c)
        elif c.null_class == "informative_null":
            negatives.append((role, c.id))
    required = ("A_to_M", "M_to_Y", "rescue")
    missing = [role for role in required if not roles[role]]
    conflicts = [identifier for role, identifier in negatives if roles[role]]
    for role in ("A_to_M", "M_to_Y", "A_to_Y"):
        if len({sign(c) for c in roles[role]}) > 1:
            conflicts.extend(c.id for c in roles[role])
    if conflicts:
        grade = "contested"
    elif not missing:
        grade = "mediation_supported"
    elif set(missing) <= {role for role, _ in differences.values()}:
        grade = "context_mismatch"
    elif missing == ["rescue"]:
        grade = "partial_mediation_evidence"
    elif roles["A_to_M"] and roles["A_to_Y"] and not roles["M_to_Y"]:
        grade = "parallel_readouts_only"
    else:
        grade = "insufficient_evidence"
    return dict(grade=grade, missing=missing, claims={role: [c.id for c in rows] for role, rows in roles.items()},
                conflicting=conflicts, context_differences=differences)
