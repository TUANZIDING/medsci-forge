from tests.supportv1 import *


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
        Claim(**(CLAIM | dict(passages=[passage])), status=EvidenceStatus(supports="supported"))


# LESSONS 2026-11-21 v1.1 真实试跑对标：独立函评必须绑定送审稿。
def test_review_bound_to_input_bytes():
    receipt = Receipt(artifact="fixture draft", approved_by="fixture reviewer", approved_at=TIME,
                      content_hash=digest(BODY))
    assert receipt.matches("fixture draft", BODY)
    assert not receipt.matches("fixture draft", BODY + b" amended")


def test_external_reference_scan(ledger):
    # Synthetic parser tokens only. No public records are asserted or retrieved.
    for kind, identifier in [("doi", "10.0000/fixture(a)"), ("pmid", "999999999999999")]:
        ledger.append(Source(**(SOURCE | dict(id=f"SRC-{kind}", passages=[], kind=kind, identifier=identifier))))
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


@pytest.mark.parametrize("value", ["supported", "not_supported"])
def test_original_passage_required(value):
    with pytest.raises(ValidationError, match="located passage"):
        Claim(**(CLAIM | dict(passages=[])), status=EvidenceStatus(supports=value))


def test_free_text_reference_cannot_bypass_write(ledger):
    ledger.append(Source(**SOURCE))
    with pytest.raises(ValueError, match="fixture-missing"):
        ledger.append(Claim(**(CLAIM | dict(text="fixture inference 10.0000/fixture-missing"))))
    with pytest.raises(ValueError, match="unknown record"):
        ledger.show("CLM-fixture")
