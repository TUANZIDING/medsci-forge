"""All identifiers, content, excerpts and decisions here are fictional fixtures."""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from medsci_forge.cli import main
from medsci_forge.l1_ledger import Claim, EvidenceStatus, Receipt, Source, digest
from medsci_forge.l1_ledger.storagev1 import Ledger
from medsci_forge.l2_mechanism import MechanismEdge
from medsci_forge.l3_hypothesis import Candidate, HumanDecision, TopicRecommendation

TIME = "2026-01-01T00:00:00Z"
BODY = b"fictional fixture"
SOURCE = dict(id="SRC-fixture", kind="file", identifier="fixture.txt",
              acquired_at=TIME, acquisition_method="fictional fixture", content_hash=digest(BODY))
CLAIM = dict(id="CLM-fixture", text="fixture observation", level="association", sources=["SRC-fixture"])
CONTEXT = dict(species="fixture", tissue="fixture", cell_type="fixture", disease_or_model="fixture")
EDGE = dict(id="EDGE-fixture", subject="fixture A", object="fixture B", relation="association",
            polarity="unknown", context=CONTEXT, claims=["CLM-fixture"], curated_by="fixture", confidence="low")


def candidate(i):
    card = dict(id=f"HYP-{i}", mode="vertical", hypothesis="fixture question", mechanism_chain=["EDGE-fixture"],
                target="fixture A", positive_regulation="fixture up", negative_regulation="fixture down",
                rescue="fixture recovery")
    score = dict(value=1, rationale="fixture rationale", evidence=["CLM-fixture"], confidence="low")
    return Candidate(card=card, scores={name: score for name in
                     ("novelty", "evidence_strength", "transferability", "wetlab_tractability", "reviewer_appeal")},
                     failure_reason="fixture alternative", closest_work="fixture work", closest_evidence=["CLM-fixture"])


@pytest.fixture
def ledger(tmp_path):
    return Ledger(tmp_path / "fixture.sqlite")


# LESSONS 2026-11-22 新课题入口分流：另一项目的来源编号不能充当本项目锚点。
def test_foreign_anchor(ledger, tmp_path):
    other = Ledger(tmp_path / "other.sqlite")
    other.append(Source(**SOURCE))
    with pytest.raises(ValueError, match="SRC-fixture"):
        ledger.append(Claim(**CLAIM))
    with pytest.raises(ValueError, match="unknown record"):
        ledger.show("CLM-fixture")


# LESSONS 2026-11-22 机制选题：关联的来源状态不能自动升级为直接机制证据。
def test_resolved_association(ledger):
    ledger.append(Source(**SOURCE))
    ledger.append(Claim(**CLAIM, status=EvidenceStatus(exists="resolved")))
    claim = ledger.show("CLM-fixture")["record"]
    assert claim["level"] == "association"
    assert claim["status"] == dict(exists="resolved", supports="unverified",
                                   method_checked="unverified", editorial="unverified")


# LESSONS 2026-11-23 修复机制文献归因：定位到另一来源的片段不能支撑当前归因。
def test_wrong_source_excerpt():
    passage = dict(source="SRC-other", locator="fixture fig 1", excerpt="fixture", access="fulltext")
    with pytest.raises(ValidationError, match="outside cited sources"):
        Claim(**CLAIM, passages=[passage], status=EvidenceStatus(supports="supported"))


# LESSONS 2026-11-21 v1.1 真实试跑对标：独立函评必须绑定送审稿。
def test_review_bound_to_input_bytes():
    receipt = Receipt(artifact="fixture draft", approved_by="fixture reviewer", approved_at=TIME,
                      content_hash=digest(BODY))
    assert receipt.matches("fixture draft", BODY)
    assert not receipt.matches("fixture draft", BODY + b" amended")


# LESSONS 2026-11-23 反证、机制链与前期材料：平行读数不能单独确立中介。
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="尚无实验设计与中介判定策略，本阶段仅追踪关联证据")
def test_parallel_readouts_do_not_establish_mediation(ledger):
    ledger.append(Source(**SOURCE))
    ledger.append(Claim(**(CLAIM | dict(text="fixture parallel readouts without mediation experiment"))))
    try:
        ledger.append(MechanismEdge(**(EDGE | dict(relation="established mediation"))))
    except ValueError as error:
        assert "mediation" in str(error)
        return
    raise AssertionError("accepted established mediation based only on parallel readouts")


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


def test_external_reference_scan(ledger):
    # Synthetic parser tokens only. No public records are asserted or retrieved.
    for kind, identifier in [("doi", "10.0000/fixture(a)"), ("pmid", "999999999999999")]:
        ledger.append(Source(**(SOURCE | dict(id=f"SRC-{kind}", kind=kind, identifier=identifier))))
    check = ledger.check_text("PMID: 999999999999999；(10.0000/FIXTURE(a)). SRC-pmid")
    assert check.ok
    check = ledger.check_text("未知CLM-other，PMID：00000000，doi:10.0000/fixture-missing。")
    assert (check.missing_ids, check.unknown_pmids, check.unknown_dois) == (
        ["CLM-other"], ["PMID：00000000"], ["10.0000/fixture-missing"])


def test_immutable(ledger):
    ledger.append(Source(**SOURCE))
    with pytest.raises(sqlite3.IntegrityError):
        ledger.append(Source(**SOURCE))
    with ledger.connect() as db, pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM records")
    assert ledger.show("SRC-fixture")["hash"] == digest(Source(**SOURCE).canonical())


def test_cli(tmp_path, capsys):
    args = ["--db", str(tmp_path / "demo.sqlite"), "ledger"]
    file = tmp_path / "fixture.json"
    for command, obj in [("add-source", SOURCE), ("add-claim", CLAIM)]:
        file.write_text(json.dumps(obj))
        assert main([*args, command, str(file)]) == 0
    assert main([*args, "show", "CLM-fixture"]) == 0
    for text, code in [("CLM-fixture", 0), ("CLM-missing", 1)]:
        file.write_text(text)
        assert main([*args, "check-text", str(file)]) == code
    assert "CLM-missing" in capsys.readouterr().out


def test_mcp_stdio():
    messages = [dict(jsonrpc="2.0", id=i, method=m) for i, m in enumerate(["initialize", "tools/list"])]
    response = subprocess.run([Path(sys.executable).with_name("medsci-forge-mcp")],
                              input="".join(json.dumps(m) + "\n" for m in messages),
                              text=True, capture_output=True, check=True, timeout=5)
    handshake, listing = map(json.loads, response.stdout.splitlines())
    assert handshake["result"]["capabilities"] == {"tools": {}}
    assert listing["result"] == {"tools": []}


def test_horizontal_context_and_score_contracts():
    from medsci_forge.l3_hypothesis import HypothesisCard, ScoreBreakdown
    item = candidate(1)
    with pytest.raises(ValidationError, match="two distinct contexts"):
        HypothesisCard(**(item.card.model_dump() | dict(mode="horizontal")))
    with pytest.raises(ValidationError, match="extra_forbidden"):
        ScoreBreakdown(**(item.scores.model_dump() | dict(total=5)))


@pytest.mark.parametrize("value", ["supported", "not_supported"])
def test_original_passage_required(value):
    with pytest.raises(ValidationError, match="located passage"):
        Claim(**CLAIM, status=EvidenceStatus(supports=value))


def test_free_text_reference_cannot_bypass_write(ledger):
    ledger.append(Source(**SOURCE))
    with pytest.raises(ValueError, match="fixture-missing"):
        ledger.append(Claim(**(CLAIM | dict(text="fixture inference 10.0000/fixture-missing"))))
    with pytest.raises(ValueError, match="unknown record"):
        ledger.show("CLM-fixture")
