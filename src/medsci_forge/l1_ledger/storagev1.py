"""Single-writer transactions with immutable records and validated references."""
import json
import re
import sqlite3
from datetime import UTC, datetime
from uuid import uuid4
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from . import Claim, Contract, Source, EvidenceStatusEvent, SourceStatusEvent, Passage, digest, Entity, ResourceFact

INTERNAL = re.compile(r"(?<![A-Za-z0-9])(?:SRC|CLM|EDGE|HYP|EVT|SEV|ENT|FAC)-[A-Za-z0-9]+")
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
    ignored_events: dict[str, str] = {}
    provisional_reasons: tuple[str, ...] = ()
    exclusion_reason: str | None = None
    unverified_sources: tuple[str, ...] = ()


class ClaimView(list):
    """Evaluation snapshot; facts and original hashes remain immutable."""
    def __init__(self):
        super().__init__()
        self.excluded = {}
        self.unverified = {}
        self.aliases = {}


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
        if isinstance(record, Source) and any(p.origin == "extracted" for p in record.passages):
            raise ValueError("extracted passages require original article bytes")
        if isinstance(record, SourceStatusEvent) and record.layer == "passages_verified":
            raise ValueError("passage verification requires original bytes")
        self._append(record)

    def import_jats(self, data, identifiers):
        from medsci_forge.l0_adapters.literaturev1 import read_jats
        source = read_jats(data, identifiers)
        self._append(source)
        return source

    def verify_passages(self, sid, data):
        src = Source.model_validate(self.show(sid)["record"])
        if digest(data) != src.content_hash:
            raise ValueError("content hash mismatch")
        original = " ".join(data.decode("utf-8-sig").split())
        missing = tuple(p for p in src.passages if p.origin == "declared"
                        and " ".join(p.excerpt.split()) not in original)
        at = datetime.now(UTC)
        event = SourceStatusEvent(id="SEV-" + uuid4().hex, source=sid, layer="passages_verified",
            at=at, value="failed" if missing else "verified", missing_passages=missing,
            review=dict(mode="rule", assessor="verify-passages", at=at,
                        reason="Missing: " + ", ".join(p.locator for p in missing) if missing
                        else "Located all declared excerpts in hash-matched content"))
        self._append(event)
        return event

    def ingest(self, result):
        """Atomically register a replay and all derived facts; safe to retry."""
        src = result.source
        if type(src) is not Source:
            raise ValueError("replay requires a source record")
        if digest(result.raw) != src.content_hash:
            raise ValueError("response hash mismatch")
        from medsci_forge.l0_adapters.replayv1 import derived_rows

        def canonical_rows(rows):
            return sorted(json.dumps([kind, fields], sort_keys=True, allow_nan=False)
                          for kind, fields in rows)

        expected_rows = derived_rows(result)
        if canonical_rows(expected_rows) != canonical_rows((f.kind, f.fields) for f in result.facts):
            raise ValueError("facts not derivable from response")
        if any(p.origin == "extracted" for p in src.passages):
            from medsci_forge.l0_adapters.literaturev1 import read_jats
            rebuilt = read_jats(result.raw, [src.identifier])
            expected = tuple(p.model_copy(update={"source":src.id}) for p in rebuilt.passages)
            if expected != src.passages:
                raise ValueError("article passages differ")
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for record in (src, *result.facts):
                if record is not src and (type(record) is not ResourceFact or record.source != src.id):
                    raise ValueError("fact source mismatch")
                if db.execute("SELECT 1 FROM records WHERE id=?", (record.id,)).fetchone():
                    if self._show(db, record.id)["hash"] != digest(record.canonical()):
                        raise ValueError("record id collision")
                else:
                    self._insert(record, db)

    def _append(self, record):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._insert(record, db)

    def _insert(self, record: Contract, db):
        from medsci_forge.l2_mechanism import MechanismEdge
        from medsci_forge.l3_hypothesis import HypothesisCard

        if type(record) not in (Source, Claim, MechanismEdge, HypothesisCard, EvidenceStatusEvent, SourceStatusEvent, Entity, ResourceFact):
            raise ValueError("unsupported record type")
        record = type(record).model_validate_json(record.canonical())
        source = isinstance(record, Source)
        fields = record.model_dump(mode="json", exclude={"id"})
        if source:
            fields.pop("identifier")
            for passage in fields["passages"]:
                passage.pop("source")
        body = record.canonical()
        result = self._check("\x00".join(strings(fields)), db)
        if not result.ok:
            raise ValueError(f"unregistered references: {result}")
        if isinstance(record, EvidenceStatusEvent) and record.supersedes:
            previous = self._show(db, record.supersedes)["record"]
            if previous.get("claim") != record.claim or previous.get("layer") != "editorial" or record.layer != "editorial":
                raise ValueError("supersedes must reference an editorial event on the same claim")
        if isinstance(record, Claim):
            for passage in record.passages:
                src = self._show(db, passage.source)["record"]
                if passage not in Source.model_validate(src).passages:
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
            for eid, in db.execute("SELECT id FROM records WHERE id GLOB 'ENT-*'"):
                entity = Entity.model_validate(self._show(db, eid)["record"])
                for name in (entity.standard_id, entity.symbol, *entity.synonyms):
                    key = entity.species.casefold(), name.casefold()
                    if key in view.aliases and view.aliases[key] != entity.standard_id:
                        view.aliases[key] = None  # ambiguous aliases cannot resolve an identity
                    else:
                        view.aliases[key] = entity.standard_id
            history = {}
            source_events = {}
            for eid, in db.execute("SELECT id FROM records WHERE id GLOB 'EVT-*' OR id GLOB 'SEV-*' ORDER BY rowid"):
                raw = self._show(db, eid)["record"]
                if eid.startswith("EVT-"):
                    event = EvidenceStatusEvent.model_validate(raw)
                    history.setdefault(event.claim, []).append(event)
                else:
                    event = SourceStatusEvent.model_validate(raw)
                    key = event.source, event.layer
                    if key not in source_events or event.at >= source_events[key].at:
                        source_events[key] = event
            if ids is None:
                ids = [r[0] for r in db.execute("SELECT id FROM records WHERE id GLOB 'CLM-*' ORDER BY id")]
            for cid in dict.fromkeys(ids):
                row = self._show(db, cid)["record"]
                if "evidence_type" not in row:
                    view.excluded[cid] = "legacy_unclassified"
                    continue
                ignored = {}
                initially_retracted = row["status"].get("editorial") == "retracted"
                withdrawal = None
                for event in sorted(history.get(cid, []), key=lambda e: e.at):
                    layer = event.layer
                    if layer == "editorial":
                        if row["status"].get(layer) == "retracted" and event.value != "retracted":
                            if not (event.review.mode == "human" and event.review.reason and withdrawal and not initially_retracted
                                    and event.supersedes == withdrawal):
                                ignored[event.id] = "retraction_reversal_unreviewed"
                                continue
                        withdrawal = event.id if event.value == "retracted" else None
                    row["status"][layer] = event.value
                    if layer == "supports":
                        row["review"] = event.review.model_dump()
                claim = Claim.model_validate(row, context={"legacy": True})
                sources = {sid: Source.model_validate(self._show(db, sid)["record"]) for sid in claim.sources}
                existence = {sid: event.value if (event := source_events.get((sid, "exists"))) else src.exists
                             for sid, src in sources.items()}
                view.unverified[cid] = [sid for sid, state in existence.items() if state == "unverified"]
                pending = []
                missing = False
                for passage in claim.passages:
                    check = source_events.get((passage.source, "passages_verified"))
                    if check and passage in check.missing_passages:
                        missing = True
                    elif passage.origin == "declared" and (not check or check.value != "verified"):
                        pending.append(f"{passage.source} {passage.locator}")
                if "unresolved" in existence.values():
                    view.excluded[cid] = "source_unresolved"
                elif any(p not in sources[p.source].passages for p in claim.passages):
                    view.excluded[cid] = "passage_not_registered"
                elif missing:
                    view.excluded[cid] = "passage_unverifiable"
                view.append(ProjectedClaim.model_validate(
                    row | dict(ignored_events=ignored, provisional_reasons=["declared_passage", *pending] if pending else [],
                               exclusion_reason=view.excluded.get(cid), unverified_sources=view.unverified[cid]),
                    context={"legacy": True}))
        return view
