"""Single-writer transactions with immutable records and validated references."""
import json
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from . import Claim, Contract, Source, EvidenceStatusEvent, digest

INTERNAL = re.compile(r"(?<![A-Za-z0-9])(?:SRC|CLM|EDGE|HYP)-[A-Za-z0-9]+")
PMID = re.compile(r"(?:PMID\s*[:：#]?\s*|pubmed\.ncbi\.nlm\.nih\.gov/)([0-9]+)", re.I)
DOI = re.compile(r"10\.[0-9]{4,9}/[A-Za-z0-9!#$%&'*+./:;=?@_~()<>-]+", re.I)


@dataclass(frozen=True)
class ReferenceCheck:
    missing_ids: list[str]
    unknown_pmids: list[str]
    unknown_dois: list[str]

    @property
    def ok(self) -> bool:
        return not (self.missing_ids or self.unknown_pmids or self.unknown_dois)


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)


class ProjectedClaim(Claim):
    exclusion_reason: str | None = None
    unverified_sources: tuple[str, ...] = ()


class ClaimView(list):
    """Evaluation snapshot; facts and original hashes remain immutable."""
    def __init__(self):
        super().__init__()
        self.excluded = {}
        self.unverified = {}


class Ledger:
    def __init__(self, path: Path):
        self.path = path
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS records(
                    id TEXT PRIMARY KEY, body BLOB NOT NULL, hash TEXT NOT NULL,
                    kind TEXT, identifier TEXT COLLATE NOCASE);
                CREATE TRIGGER IF NOT EXISTS immutable_update BEFORE UPDATE ON records
                    BEGIN SELECT RAISE(ABORT,'append only'); END;
                CREATE TRIGGER IF NOT EXISTS immutable_delete BEFORE DELETE ON records
                    BEGIN SELECT RAISE(ABORT,'append only'); END;
            """)

    def connect(self):
        return sqlite3.connect(self.path)

    @staticmethod
    def _check(text, db):
        def registered(kind, key):
            return db.execute("SELECT 1 FROM records WHERE kind=? AND identifier=?",
                              (kind, key)).fetchone() is not None

        missing = {i for i in INTERNAL.findall(text)
                   if not db.execute("SELECT 1 FROM records WHERE id=?", (i,)).fetchone()}
        pmids = {m.group() for m in PMID.finditer(text) if not registered("pmid", m[1])}
        dois = set()
        for raw in DOI.findall(text):
            if registered("doi", raw):
                continue
            key = raw.rstrip(".,;:")
            while key.endswith(")") and key.count(")") > key.count("("):
                key = key[:-1]
            if not registered("doi", key):
                dois.add(key)
        return ReferenceCheck(sorted(missing), sorted(pmids), sorted(dois))

    def check_text(self, text: str) -> ReferenceCheck:
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            return self._check(text, db)

    def append(self, record: Contract):
        from medsci_forge.l2_mechanism import MechanismEdge
        from medsci_forge.l3_hypothesis import HypothesisCard

        if type(record) not in (Source, Claim, MechanismEdge, HypothesisCard, EvidenceStatusEvent):
            raise ValueError("unsupported record type")
        record = type(record).model_validate_json(record.canonical())
        source = isinstance(record, Source)
        fields = record.model_dump(mode="json", exclude={"id"})
        if source:
            fields.pop("identifier")
            for passage in fields["passages"]:
                passage.pop("source")
        body = record.canonical()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            result = self._check("\x00".join(strings(fields)), db)
            if not result.ok:
                raise ValueError(f"unregistered references: {result}")
            if isinstance(record, Claim):
                for passage in record.passages:
                    src = self._show(db, passage.source)["record"]
                    if passage.model_dump() not in src.get("passages", []):
                        raise ValueError("passage not registered on source")
            db.execute("INSERT INTO records VALUES (?,?,?,?,?)",
                       (record.id, body, digest(body), record.kind if source else None,
                        record.identifier if source else None))

    def show(self, record_id: str):
        with closing(self.connect()) as db:
            return self._show(db, record_id)

    @staticmethod
    def _show(db, record_id):
        row = db.execute("SELECT body, hash FROM records WHERE id=?", (record_id,)).fetchone()
        if row is None:
            raise ValueError(f"unknown record {record_id}")
        if digest(row[0]) != row[1]:
            raise ValueError("record hash mismatch")
        return {"record": json.loads(row[0]), "hash": row[1]}

    def validate_recommendation(self, recommendation):
        from medsci_forge.l3_hypothesis import TopicRecommendation

        recommendation = TopicRecommendation.model_validate_json(recommendation.canonical())
        for candidate in recommendation.candidates:
            if self.show(candidate.card.id)["record"] != candidate.card.model_dump(mode="json"):
                raise ValueError("candidate differs from ledger")
        result = self.check_text("\x00".join(strings(recommendation.model_dump(mode="json"))))
        if not result.ok:
            raise ValueError(f"unregistered references: {result}")

    def claims(self, ids=None):
        view = ClaimView()
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            events = {}
            for eid, in db.execute("SELECT id FROM records WHERE id GLOB 'EVT-*' ORDER BY rowid"):
                event = EvidenceStatusEvent.model_validate(self._show(db, eid)["record"])
                key = event.claim, event.layer
                if key not in events or event.at >= events[key].at:
                    events[key] = event
            if ids is None:
                ids = [r[0] for r in db.execute("SELECT id FROM records WHERE id GLOB 'CLM-*' ORDER BY id")]
            for cid in dict.fromkeys(ids):
                row = self._show(db, cid)["record"]
                if "evidence_type" not in row:
                    view.excluded[cid] = "legacy_unclassified"
                    continue
                for layer in ("exists", "supports", "method_checked", "editorial"):
                    if event := events.get((cid, layer)):
                        row["status"][layer] = event.value
                        if layer == "supports":
                            row["review"] = event.review.model_dump()
                claim = Claim.model_validate(row, context={"legacy": True})
                sources = {sid: self._show(db, sid)["record"] for sid in claim.sources}
                view.unverified[cid] = [sid for sid, src in sources.items() if src.get("exists","unverified") == "unverified"]
                if any(src.get("exists") == "unresolved" for src in sources.values()):
                    view.excluded[cid] = "source_unresolved"
                elif any(p.model_dump() not in sources[p.source].get("passages", []) for p in claim.passages):
                    view.excluded[cid] = "passage_not_registered"
                view.append(ProjectedClaim.model_validate(
                    row | dict(exclusion_reason=view.excluded.get(cid), unverified_sources=view.unverified[cid]),
                    context={"legacy": True}))
        return view
