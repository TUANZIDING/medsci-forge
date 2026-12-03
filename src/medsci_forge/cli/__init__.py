import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import sys

from medsci_forge.l1_ledger import Claim, Source
from medsci_forge.l1_ledger.storagev1 import Ledger


def main(argv=None):
    parser = argparse.ArgumentParser(prog="medsci-forge")
    parser.add_argument("--db", type=Path, default=Path("ledger.sqlite"))
    group = parser.add_subparsers(dest="group", required=True).add_parser("ledger")
    commands = group.add_subparsers(dest="command", required=True)
    for name in ("add-source", "add-claim", "check-text"):
        commands.add_parser(name).add_argument("file", type=Path)
    commands.add_parser("show").add_argument("id")
    args = parser.parse_args(argv)
    try:
        ledger = Ledger(args.db)
        if args.command == "show":
            result = ledger.show(args.id)
        elif args.command == "check-text":
            check = ledger.check_text(args.file.read_text(encoding="utf-8"))
            print(json.dumps({"ok": check.ok, **asdict(check)}, ensure_ascii=False))
            return 0 if check.ok else 1
        else:
            model = Source if args.command == "add-source" else Claim
            record = model.model_validate_json(args.file.read_bytes())
            ledger.append(record)
            result = ledger.show(record.id)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(str(exc), file=sys.stderr)
        return 2
