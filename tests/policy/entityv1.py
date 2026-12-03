"""Fictional mappings used to exercise within-species identity resolution."""
import ast
from pathlib import Path
from medsci_forge import policy
from medsci_forge.l1_ledger import Entity, Context
from medsci_forge.l2_mechanism import MechanismEdge
from tests.policy.reviewv1 import source, claim
from tests.supportv1 import CONTEXT, EDGE


def matching_example(ledger):
    for n, species in enumerate(("human","mouse"),1):
        ledger.append(Entity(id=f"ENT-{n}", species=species, standard_id=f"ENSG0000000000{n}",
                             symbol="STAT6" if n == 1 else "Stat6", synonyms=("alias",)))
    ledger.append(source())
    ctx = CONTEXT | dict(species="human", ontology_id="EFO:0000000")
    for sid, species in (("local","human"),("foreign","mouse")):
        ledger.append(claim("Stat6","Y",id="CLM-"+sid, context=ctx | dict(species=species,
                     disease_or_model="alternative label",ontology_id="EFO_0000000")))
    edge = MechanismEdge(**(EDGE | dict(subject="STAT6",object="Y",context=ctx,claims=["CLM-local","CLM-foreign"])))
    edge_report = edge.assess(ledger).report()
    mediation = policy.mediation("STAT6","M","Y",Context(**ctx),ledger.claims(),policy.ContextRules())
    return edge_report, mediation


def test_species_scoped_identity(ledger):
    report, mediation = matching_example(ledger)
    assert report["grade"] == "perturbation_supported"
    assert report["supporting"] == ["CLM-local"]
    assert mediation["claims"]["A_to_Y"] == ["CLM-local"]
    for assessment in (report,mediation):
        assert assessment["excluded"]["CLM-foreign"] == "context_mismatch:species"
        assert "Y" in assessment["unresolved_entity"]
        assert "STAT6" not in assessment["unresolved_entity"]


def test_policy_dependencies_exclude_homology():
    for path in Path(policy.__file__).parent.rglob("*.py"):
        for stmt in ast.walk(ast.parse(path.read_text())):
            if isinstance(stmt,(ast.Import,ast.ImportFrom)):
                modules = [alias.name for alias in stmt.names] + [getattr(stmt,"module","") or ""]
                assert not any(token in module.lower() for module in modules
                               for token in ("ortholog","homolog","l0_adapters","l3_hypothesis","targetsv1"))


def test_ambiguous_entity(ledger):
    for i in (1, 2):
        ledger.append(Entity(id=f"ENT-{i}", species=CONTEXT["species"], standard_id=f"ENSG0000000000{i}",
                             symbol=f"symbol{i}", synonyms=("shared",)))
    ledger.append(source())
    obs = claim("shared", "Y")
    ledger.append(obs)
    model = MechanismEdge(**(EDGE | dict(subject="shared", object="Y", claims=[obs.id])))
    for report in (model.assess(ledger).report(), policy.mediation("shared", "M", "Y", Context(**CONTEXT),
                                                                  ledger.claims(), policy.ContextRules())):
        assert report["excluded"].get(obs.id) == "ambiguous_entity"
        assert "shared (ambiguous)" in report["unresolved_entity"]
