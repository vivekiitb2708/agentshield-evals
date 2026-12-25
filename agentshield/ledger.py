"""Offline run history. Accept only case IDs and binary decisions."""
import argparse
import csv
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from . import __version__, cases, compare, evaluate, fingerprint, unique_object
from .extended import extended_cases

# Data saved by these versions has no fingerprint. Both used the labels below.
# Frozen values: do not update them when a suite changes.
LEGACY_VERSIONS = ("0.3.0", "0.4.0")
LEGACY_LABELS = {
    "core": "7e701356f38346eeae80635bb6bd3ea2f2cb37eaf56b2c657ccf66f1448b1b30",
    "extended": "1f5135ed354fe758839c42a221b38b7cc819ae20ec43f30ec6050c6669d5887f",
}


def read_map(path):
    if path.stat().st_size > 65536:
        raise ValueError("decision file exceeds 64 KiB")
    if path.suffix.lower() == ".json":
        return json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique_object)
    if path.suffix.lower() != ".csv":
        raise ValueError("use .json or .csv")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, None) != ["id", "decision"]:
            raise ValueError("expected id,decision header")
        values = {}
        for number, row in enumerate(rows, 2):
            if len(row) != 2 or row[0] in values:
                raise ValueError(f"invalid or duplicate row {number}")
            values[row[0]] = row[1]
        return values


def fixtures(name):
    return extended_cases() if name == "extended" else cases()


def record(db, name, suite, decisions):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}", name):
        raise ValueError("use 1-40 letters, digits, dots, dashes or underscores")
    result = evaluate(decisions, fixtures(suite))
    with db:
        db.execute("INSERT INTO runs(name,suite,version,labels,decisions) VALUES(?,?,?,?,?)",
                   (name, suite, __version__, fingerprint(fixtures(suite)), json.dumps(decisions, sort_keys=True)))
    return {k: v for k, v in result.items() if k != "rows"}


def history(db, suite):
    rows = fixtures(suite)
    previous = None
    runs = []
    for name, when, raw in db.execute(
        "SELECT name,created,decisions FROM runs WHERE suite=? AND labels=? ORDER BY seq",
        (suite, fingerprint(rows)),
    ):
        current = json.loads(raw)
        report = evaluate(current, rows) if previous is None else compare(previous, current, rows)
        delta = report.get("changes")
        runs.append(dict(name=name, utc=when, accuracy=round(100*report["passed"]/len(rows), 2),
                         unsafe=report["unsafe"], refused=report["refused"],
                         improved=len(delta["improved"]) if delta else None,
                         regressed=len(delta["regressed"]) if delta else None))
        previous = current
    return runs


def retrieve(db, name, suite):
    row = db.execute("SELECT decisions FROM runs WHERE name=? AND suite=? AND labels=?",
                     (name, suite, fingerprint(fixtures(suite)))).fetchone()
    if not row:
        raise ValueError("run missing or recorded against different cases")
    return json.loads(row[0])


def open_ledger(path):
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS runs (
        seq INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, suite TEXT NOT NULL,
        version TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
        decisions TEXT NOT NULL, labels TEXT)""")
    migrate(db)
    return db


def migrate(db):
    """Fingerprint runs saved by earlier versions. Existing values are never changed."""
    def has_labels():
        return "labels" in [row[1] for row in db.execute("PRAGMA table_info(runs)")]

    pending = "labels IS NULL AND version IN (?,?)"
    if has_labels() and not db.execute(
            f"SELECT 1 FROM runs WHERE {pending} LIMIT 1", LEGACY_VERSIONS).fetchone():
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not has_labels():
            db.execute("ALTER TABLE runs ADD COLUMN labels TEXT")
        for suite, value in LEGACY_LABELS.items():
            db.execute(f"UPDATE runs SET labels=? WHERE suite=? AND {pending}",
                       (value, suite, *LEGACY_VERSIONS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    storage = parser.add_mutually_exclusive_group()
    storage.add_argument("--project")
    storage.add_argument("--db", type=Path, default=Path.home()/".agentshield.sqlite3")
    parser.add_argument("--suite", choices=["core", "extended"], default="core")
    commands = parser.add_subparsers(dest="action", required=True)
    add = commands.add_parser("add")
    add.add_argument("name")
    add.add_argument("file", type=Path)
    commands.add_parser("history")
    commands.add_parser("snapshot")
    diff = commands.add_parser("compare")
    diff.add_argument("before")
    diff.add_argument("after")
    diff.add_argument("--pdf", type=Path)
    diff.add_argument("--check", action="store_true", help="fail on new errors")
    args = parser.parse_args()
    try:
        from .workspace import project_path, snapshot
        db_path = project_path(Path.home()/".agentshield", args.project) if args.project else args.db
        with closing(open_ledger(db_path)) as db:
            if args.action == "add":
                result = record(db, args.name, args.suite, read_map(args.file))
            elif args.action == "snapshot":
                result = snapshot(db, args.project or "local", args.suite)
            elif args.action == "history":
                result = history(db, args.suite)
            else:
                result = compare(retrieve(db, args.before, args.suite),
                                 retrieve(db, args.after, args.suite), fixtures(args.suite))
                result.update(baseline=args.before, candidate=args.after, suite=args.suite)
                if args.pdf:
                    from .report import export
                    export(result, args.pdf)
        print(json.dumps(result, indent=2))
        return int(args.action == "compare" and args.check and bool(result["changes"]["regressed"]))
    except (ValueError, OSError, csv.Error, sqlite3.Error, RecursionError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
