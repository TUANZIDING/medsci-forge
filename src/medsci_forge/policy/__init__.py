"""Grade attributed, located observations, never counts of agreeing papers."""
from typing import Literal
from pydantic import field_validator
from medsci_forge.l1_ledger import Claim, Context, Contract, Text

ContextField = Literal["species", "tissue", "cell_type", "disease_or_model"]
PERTURBATIONS = {"perturbation_loss", "perturbation_gain"}


class ContextRules(Contract):
    required: tuple[ContextField, ...] = ("species", "tissue", "cell_type", "disease_or_model")

    @field_validator("required")
    @classmethod
    def require_species(cls, fields):
        if "species" not in fields:
            raise ValueError("species is mandatory")
        return fields

    def differences(self, left, right):
        delta = []
        for key in self.required:
            a, b = getattr(left, key), getattr(right, key)
            if key == "disease_or_model" and left.ontology_id and right.ontology_id:
                a, b = left.ontology_id.replace("_", ":"), right.ontology_id.replace("_", ":")
            if a.casefold() != b.casefold():
                delta.append(key)
        return delta


def entity_keys(names, species, claims, unresolved):
    aliases = getattr(claims, "aliases", {})
    values = []
    for name in names:
        if name is None:
            values.append(None)
            continue
        key = (species.casefold(), name.casefold())
        standard = aliases.get(key)
        if standard is None:
            unresolved.add(name + " (ambiguous)" if key in aliases else name)
        values.append(standard or name)
    return tuple(values)


def ambiguous(names, species, claims):
    aliases = getattr(claims, "aliases", {})
    return any(aliases.get((species.casefold(), name.casefold()), False) is None
               for name in names if name)


def exclusion(c, claims):
    prior = getattr(c, "exclusion_reason", None) or getattr(claims, "excluded", {}).get(c.id)
    if prior:
        return prior
    if c.status.editorial == "retracted":
        return "retracted"
    if c.status.exists == "unresolved":
        return "source_unresolved"
    if not c.review:
        return "no_review"
    if c.status.supports != "supported":
        return "supports_not_supported"
    if not c.passages:
        return "no_locator"
    return None


def provisional_sources(claims, included):
    pending = {c.id: getattr(c, "unverified_sources", ()) for c in claims}
    return sorted({sid for cid in included for sid in pending.get(cid, [])})


def sign(c):
    """Normalize measured output to the effect of increasing the subject."""
    measured = {"increase": 1, "decrease": -1}.get(c.direction, 0)
    return -measured if c.evidence_type == "perturbation_loss" else measured


class EdgeAssessment(Contract):
    supporting: tuple[Claim, ...]
    opposing: tuple[Claim, ...]

    excluded: dict[str, str]
    unverified_sources: tuple[str, ...]
    unsigned: tuple[Claim, ...]
    ignored_events: dict[str, str]
    provisional_reasons: dict[str, tuple[str, ...]]

    unresolved_entity: tuple[str, ...] = ()

    @property
    def grade(self):
        kinds = {c.evidence_type for c in self.supporting}
        primary = kinds - {"review_or_secondary", "curated_database"}
        if self.opposing:
            return "contested" if kinds else "contradicted"
        if "direct_biochemical" in kinds or (self.unsigned and PERTURBATIONS & kinds):
            return "direct"
        if self.unsigned:
            return "direct_unsigned"
        if PERTURBATIONS <= kinds:
            return "bidirectionally_supported"
        if PERTURBATIONS & kinds:
            return "perturbation_supported"
        if primary:
            return "associated"
        return "asserted_only" if kinds else "insufficient_evidence"

    def report(self):
        queue = {side: sorted({pmid for claim in group if claim.evidence_type == "curated_database"
                               for pmid in claim.primary_pmids})
                 for side, group in (("supporting", self.supporting), ("opposing", self.opposing))}
        return dict(grade=self.grade, unresolved_entity=list(self.unresolved_entity),
                    primary_extraction_queue=queue,
                    unsigned_secondary=[c.id for c in self.supporting
                                        if c.evidence_type in ("review_or_secondary", "curated_database") and not sign(c)],
                    supporting=[c.id for c in self.supporting],
                    opposing=[c.id for c in self.opposing],
                    excluded=self.excluded, ignored_events=self.ignored_events,
                    provisional_reasons={k: list(v) for k,v in self.provisional_reasons.items()},
                    provisional=bool(self.unverified_sources or self.provisional_reasons),
                    unverified_sources=list(self.unverified_sources), unsigned=[c.id for c in self.unsigned],
                    reason={c.id: [c.evidence_type, c.direction, c.null_class]
                            for c in (*self.supporting, *self.opposing, *self.unsigned)})


def assess_edge(edge, claims, rules):
    unresolved = set()
    target = entity_keys((edge.subject, edge.object), edge.context.species, claims, unresolved)
    observations = []
    excluded = dict(getattr(claims, "excluded", {}))
    for c in claims:
        reason = exclusion(c, claims)
        if not reason:
            pair = entity_keys((c.intervened_or_observed, c.readout), c.context.species, claims, unresolved)
            if c.context.species.casefold() != edge.context.species.casefold():
                reason = "context_mismatch:" + ",".join(rules.differences(c.context, edge.context))
            elif (ambiguous((edge.subject, edge.object), edge.context.species, claims)
                  or ambiguous((c.intervened_or_observed, c.readout), c.context.species, claims)):
                reason = "ambiguous_entity"
            elif pair != target:
                reason = "entity_mismatch"
            elif c.evidence_type == "rescue_or_epistasis":
                reason = "rescue_not_edge_evidence"
            elif delta := rules.differences(c.context, edge.context):
                reason = "context_mismatch:" + ",".join(delta)
        if reason:
            excluded[c.id] = reason
        else:
            observations.append(c)
    expected = {"activation": 1, "inhibition": -1, "unknown": 0}[edge.polarity]
    secondary = ("review_or_secondary", "curated_database")
    if not expected:
        signs = {sign(c) for c in observations if c.evidence_type not in secondary} - {0}
        if signs:
            expected = -1 if signs == {-1} else 1
        elif {sign(c) for c in observations if c.evidence_type in secondary} >= {-1, 1}:
            # Use increase as the reporting reference only when both directions occur.
            expected = 1
    supporting, opposing, unsigned = [], [], []
    for c in observations:
        if c.evidence_type in secondary and (not expected or not sign(c)):
            supporting.append(c)
        elif c.evidence_type == "direct_biochemical" and c.direction == "undetermined":
            if edge.relation == "interaction" and edge.polarity == "unknown":
                supporting.append(c)
            else:
                unsigned.append(c)
        elif expected and sign(c) == expected:
            supporting.append(c)
        elif (expected and sign(c) == -expected) or c.null_class == "informative_null":
            opposing.append(c)
        else:
            excluded[c.id] = "non_informative_null" if c.null_class else "undetermined_direction"
    ids = [c.id for c in (*supporting, *opposing, *unsigned)]
    ignored = {eid: reason for c in claims for eid, reason in getattr(c, "ignored_events", {}).items()}
    reasons = {c.id: c.provisional_reasons for c in claims if c.id in ids and getattr(c, "provisional_reasons", ())}
    return EdgeAssessment(unresolved_entity=sorted(unresolved), ignored_events=ignored, provisional_reasons=reasons, supporting=supporting, opposing=opposing, unsigned=unsigned, excluded=excluded,
                          unverified_sources=provisional_sources(claims, ids))


def mediation(a: Text, m: Text, y: Text, context: Context, claims, rules: ContextRules):
    unresolved = set()
    requested = (a,m,y)
    a,m,y = entity_keys(requested, context.species, claims, unresolved)
    if len({a, m, y}) != 3:
        raise ValueError("mediation needs three distinct entities")
    roles = {"A_to_M": [], "M_to_Y": [], "rescue": [], "A_to_Y": []}
    differences = {}
    negatives = []
    ignored = {}
    excluded = {cid: reason for cid, reason in getattr(claims, "excluded", {}).items()
                if reason == "legacy_unclassified"}
    for c in claims:
        local = set()
        subject, readout, upstream = entity_keys((c.intervened_or_observed, c.readout, c.upstream),
                                                 c.context.species, claims, local)
        pair = subject, readout
        if c.context.species.casefold() != context.species.casefold() and not ({*pair, upstream} & {a,m,y}):
            names = {x.casefold() for x in (c.intervened_or_observed, c.readout, c.upstream) if x}
            if names.intersection(x.casefold() for x in requested):
                excluded[c.id] = "context_mismatch:" + ",".join(rules.differences(context, c.context))
            continue
        if not ({*pair, upstream} & {a, m, y}):
            continue
        unresolved.update(local)
        ignored.update(getattr(c, "ignored_events", {}))
        if reason := exclusion(c, claims):
            excluded[c.id] = reason
            continue
        if c.context.species.casefold() == context.species.casefold() and (
            ambiguous(requested, context.species, claims)
            or ambiguous((c.intervened_or_observed, c.readout, c.upstream), c.context.species, claims)
        ):
            excluded[c.id] = "ambiguous_entity"
            continue
        if c.evidence_type == "rescue_or_epistasis" and upstream == a and pair == (m, y):
            role = "rescue"
        elif c.evidence_type in PERTURBATIONS:
            role = {(a, m): "A_to_M", (m, y): "M_to_Y", (a, y): "A_to_Y"}.get(pair)
        else:
            role = None
        if not role:
            if c.context.species.casefold() != context.species.casefold():
                excluded[c.id] = "context_mismatch:" + ",".join(rules.differences(context, c.context))
            else:
                excluded[c.id] = "entity_mismatch" if pair not in ((a,m),(m,y),(a,y)) else "inapplicable_design"
            continue
        delta = rules.differences(context, c.context)
        is_negative = c.null_class == "informative_null" or c.rescue_outcome == "enhanced"
        positive = (c.rescue_outcome in ("attenuated", "abolished") if role == "rescue" else bool(sign(c)))
        if delta:
            excluded[c.id] = "context_mismatch:" + ",".join(delta)
            if positive:
                differences[c.id] = (role, delta)
        elif is_negative:
            negatives.append(dict(role=role, id=c.id, null_class=c.null_class, rescue_outcome=c.rescue_outcome))
        elif positive:
            roles[role].append(c)
        else:
            excluded[c.id] = "non_informative_null" if c.null_class else "undetermined_outcome"
    required = ("A_to_M", "M_to_Y", "rescue")
    missing = [role for role in required if not roles[role]]
    conflicts = [row["id"] for row in negatives if roles[row["role"]]]
    direction_check = {role: {c.id: sign(c) for c in roles[role]} for role in ("A_to_M", "M_to_Y", "A_to_Y")}
    signs = [set(entries.values()) for entries in direction_check.values()]
    for role in ("A_to_M", "M_to_Y", "A_to_Y"):
        if len({sign(c) for c in roles[role]}) > 1:
            conflicts.extend(c.id for c in roles[role])
    if conflicts:
        grade = "contested"
    elif any(row["role"] in missing for row in negatives):
        grade = "contradicted"
    elif all(len(group) == 1 for group in signs) and next(iter(signs[0])) * next(iter(signs[1])) != next(iter(signs[2])):
        grade = "direction_inconsistent"
    elif not missing:
        grade = "mediation_supported"
    elif set(missing) <= {role for role, _ in differences.values()}:
        grade = "context_mismatch"
    elif len(missing) == 1:
        grade = "partial_mediation_evidence"
    elif roles["A_to_M"] and roles["A_to_Y"] and not roles["M_to_Y"]:
        grade = "parallel_readouts_only"
    else:
        grade = "insufficient_evidence"
    included = [c.id for group in roles.values() for c in group] + [row["id"] for row in negatives]
    pending = provisional_sources(claims, included)
    reasons = {c.id: list(c.provisional_reasons) for c in claims
               if c.id in included and getattr(c, "provisional_reasons", ())}
    return dict(grade=grade, unresolved_entity=sorted(unresolved), ignored_events=ignored, provisional_reasons=reasons, missing=missing, excluded=excluded, negative_evidence=negatives,
                direction_check=direction_check, provisional=bool(pending or reasons), unverified_sources=pending, claims={role: [c.id for c in rows] for role, rows in roles.items()},
                conflicting=conflicts, context_differences=differences)
