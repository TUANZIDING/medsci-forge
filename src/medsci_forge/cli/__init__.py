import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import sys

from medsci_forge.l1_ledger import Entity, Claim, Context, Source, EvidenceStatusEvent, SourceStatusEvent
from medsci_forge.l2_mechanism import MechanismEdge
from medsci_forge.policy import ContextRules, mediation
from medsci_forge.l0_adapters.transportv1 import ADAPTERS, MissingRecording, Recording, fetch_into
from medsci_forge.l0_adapters.literaturev1 import verify
from medsci_forge.l0_adapters.cachev1 import LiteratureCache
from xml.etree.ElementTree import ParseError
from medsci_forge.l1_ledger.storagev1 import Ledger


def main(argv=None):
    parser = argparse.ArgumentParser(prog="medsci-forge")
    parser.add_argument("--db", type=Path, default=Path("ledger.sqlite"))
    groups = parser.add_subparsers(dest="group", required=True)
    group = groups.add_parser("ledger")
    for name in ("claim", "edge", "source", "mediation"):
        subs = groups.add_parser(name).add_subparsers(dest="command", required=True)
        if name in ("claim", "source"):
            subs.add_parser("status-event").add_argument("file", type=Path)
        if name in ("claim", "edge"):
            subs.add_parser("add").add_argument("file", type=Path)
        if name == "edge":
            show = subs.add_parser("show")
            show.add_argument("id")
            show.add_argument("--rules", type=Path)
        if name == "mediation":
            assess = subs.add_parser("assess")
            for key in ("a", "m", "y"):
                assess.add_argument(key)
            assess.add_argument("--context", required=True, type=Path)
            assess.add_argument("--rules", type=Path)
        if name == "source":
            fetch = subs.add_parser("fetch")
            fetch.add_argument("adapter", choices=ADAPTERS)
            fetch.add_argument("query", type=Path)
            fetch.add_argument("--live", action="store_true")
            passages = subs.add_parser("verify-passages")
            passages.add_argument("id")
            passages.add_argument("file", type=Path)
            check = subs.add_parser("verify")
            check.add_argument("identifier")
            modes = check.add_mutually_exclusive_group()
            modes.add_argument("--offline", action="store_true")
            modes.add_argument("--live", action="store_true")
            read = subs.add_parser("read-jats")
            read.add_argument("file", type=Path)
            read.add_argument("identifiers", nargs="+")
    commands = group.add_subparsers(dest="command", required=True)
    for name in ("add-source", "add-entity", "add-claim", "check-text"):
        commands.add_parser(name).add_argument("file", type=Path)
    commands.add_parser("show").add_argument("id")
    args = parser.parse_args(argv)
    try:
        ledger = Ledger(args.db)
        rules = ContextRules.model_validate_json(args.rules.read_bytes()) if getattr(args, "rules", None) else ContextRules()
        if args.group == "mediation":
            context = Context.model_validate_json(args.context.read_bytes())
            result = mediation(args.a, args.m, args.y, context, ledger.claims(), rules)
        elif args.group == "edge" and args.command == "show":
            raw = ledger.show(args.id)["record"]
            raw.pop("confidence", None)  # phase-0 metadata cannot confer a grade
            result = MechanismEdge.model_validate(raw).assess(ledger, rules).report()
        elif args.command == "fetch":
            result = fetch_into(ledger, args.adapter, json.loads(args.query.read_bytes()),
                                Recording(args.adapter,args.live))
        elif args.command == "verify":
            result = verify(args.identifier, live=args.live, cache=LiteratureCache(str(args.db) + ".cache.sqlite"))
            if source := result["source"]:
                ledger.append(source)
                result["source"] = source.id
        elif args.command == "verify-passages":
            record = ledger.verify_passages(args.id, args.file.read_bytes())
            result = ledger.show(record.id)
        elif args.command == "read-jats":
            record = ledger.import_jats(args.file.read_bytes(), args.identifiers)
            result = ledger.show(record.id)
        elif args.command == "show":
            result = ledger.show(args.id)
        elif args.command == "check-text":
            check = ledger.check_text(args.file.read_text(encoding="utf-8"))
            print(json.dumps({"ok": check.ok, **asdict(check)}, ensure_ascii=False))
            return 0 if check.ok else 1
        else:
            model = MechanismEdge if args.group == "edge" else Source if args.command == "add-source" else Claim
            if args.command == "add-entity":
                model = Entity
            if args.command == "status-event":
                model = SourceStatusEvent if args.group == "source" else EvidenceStatusEvent
            record = model.model_validate_json(args.file.read_bytes())
            ledger.append(record)
            result = ledger.show(record.id)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (MissingRecording, ValueError, OSError, sqlite3.Error, ParseError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
