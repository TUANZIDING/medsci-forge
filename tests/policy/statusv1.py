"""Fictional records for the status-history and provenance regressions."""
import json
import pytest
from medsci_forge.cli import main
from medsci_forge.l1_ledger import EvidenceStatusEvent, digest
from tests.policy.reviewv1 import source, claim, edge, REVIEW, TIME
from tests.supportv1 import CLAIM


def editorial(ledger, name, value, mode="human", **kwargs):
    ledger.append(EvidenceStatusEvent(id="EVT-"+name, claim="CLM-AM", layer="editorial",
                  value=value, at=TIME, review=REVIEW | {"mode": mode}, **kwargs))


def test_retraction_reversal(ledger):
    ledger.append(source())
    ledger.append(claim())
    editorial(ledger, "withdraw", "retracted")
    editorial(ledger, "auto", "checked_clear", "rule")
    report = edge(*ledger.claims())
    assert report["excluded"] == {"CLM-AM": "retracted"}
    assert report["ignored_events"] == {"EVT-auto": "retraction_reversal_unreviewed"}
    editorial(ledger, "human", "checked_clear", supersedes="EVT-withdraw")
    assert edge(*ledger.claims())["grade"] == "perturbation_supported"
    with pytest.raises(ValueError):
        editorial(ledger, "bad", "checked_clear", supersedes="EVT-absent")


def test_source_events_and_reference_check(ledger,tmp_path):
    ledger.append(source())
    ledger.append(claim())
    fingerprint = ledger.show("SRC-fixture")["hash"]
    assert ledger.check_text("SEV-missing EVT-missing").missing_ids == ["EVT-missing","SEV-missing"]
    for value in ("resolved","unresolved"):
        data = tmp_path / "event.json"
        data.write_text(json.dumps(dict(id="SEV-"+value,source="SRC-fixture",layer="exists",
                                       value=value,review=REVIEW,at=TIME)))
        assert main(["--db",str(ledger.path),"source","status-event",str(data)]) == 0
        report = edge(*ledger.claims())
        assert not report["unverified_sources"]
    assert report["excluded"]["CLM-AM"] == "source_unresolved"
    assert ledger.show("SRC-fixture")["hash"] == fingerprint


@pytest.mark.parametrize("matches",[True,False])
def test_declared_passages(ledger,tmp_path,matches):
    data = b"fictional fixture observation" if matches else b"fictional different result"
    ledger.append(source(exists="resolved",content_hash=digest(data)))
    ledger.append(claim())
    report = edge(*ledger.claims())
    assert report["provisional"]
    assert report["provisional_reasons"]["CLM-AM"] == ["declared_passage", "SRC-fixture fixture para 1"]
    f = tmp_path/"paper.txt"
    args = ["--db",str(ledger.path),"source","verify-passages","SRC-fixture",str(f)]
    f.write_bytes(b"wrong")
    assert main(args) == 2
    with ledger.connect() as db:
        assert db.execute("select count(*) from records").fetchone() == (2,)
    f.write_bytes(data)
    assert main(args) == 0
    report = edge(*ledger.claims())
    if matches:
        assert not report["provisional"]
        assert report["supporting"] == ["CLM-AM"]
    else:
        assert report["excluded"]["CLM-AM"] == "passage_unverifiable"


def test_hand_entered_extracted_rejected(ledger):
    with pytest.raises(ValueError):
        ledger.append(source(passages=[CLAIM["passages"][0] | {"origin":"extracted"}]))


def test_source_and_passage_verdicts_independent(ledger):
    data = b"fictional fixture observation"
    ledger.append(source(content_hash=digest(data)))
    ledger.append(claim())
    ledger.verify_passages("SRC-fixture", data)
    assert edge(*ledger.claims())["provisional"]
    from medsci_forge.l1_ledger import SourceStatusEvent
    ledger.append(SourceStatusEvent(id="SEV-ok",source="SRC-fixture",layer="exists",
                                   value="resolved",review=REVIEW,at=TIME))
    assert not edge(*ledger.claims())["provisional"]


def test_reversal_checks_active_target_and_reason(ledger):
    ledger.append(source())
    ledger.append(claim())
    editorial(ledger,"one","retracted")
    editorial(ledger,"two","retracted")
    editorial(ledger,"stale","checked_clear",supersedes="EVT-one")
    ledger.append(EvidenceStatusEvent(id="EVT-empty",claim="CLM-AM",layer="editorial",at=TIME,
                  value="checked_clear",review=REVIEW | {"reason":" "},supersedes="EVT-two"))
    report = edge(*ledger.claims())
    assert set(report["ignored_events"]) == {"EVT-empty","EVT-stale"}
    assert report["excluded"]["CLM-AM"] == "retracted"
    ledger.append(claim(id="CLM-other"))
    ledger.append(EvidenceStatusEvent(id="EVT-other",claim="CLM-other",layer="editorial",at=TIME,
                                      value="retracted",review=REVIEW))
    ledger.append(EvidenceStatusEvent(id="EVT-status",claim="CLM-AM",layer="exists",at=TIME,
                                      value="resolved",review=REVIEW))
    for wrong in ("EVT-other","EVT-status"):
        with pytest.raises(ValueError,match="same claim"):
            editorial(ledger,"invalid","checked_clear",supersedes=wrong)


def test_all_cited_passages_need_verification(ledger):
    body = b"fictional fixture observation"
    passages = []
    for sid in ("SRC-u", "SRC-v"):
        passage = CLAIM["passages"][0] | {"source": sid}
        ledger.append(source(id=sid, exists="resolved", passages=[passage], content_hash=digest(body)))
        passages.append(passage)
    ledger.append(claim(sources=["SRC-u", "SRC-v"], passages=passages))
    ledger.verify_passages("SRC-u", body)
    report = edge(*ledger.claims())
    assert report["provisional"]
    assert report["provisional_reasons"]["CLM-AM"] == ["declared_passage", "SRC-v fixture para 1"]
    ledger.verify_passages("SRC-v", body)
    assert not edge(*ledger.claims())["provisional"]
