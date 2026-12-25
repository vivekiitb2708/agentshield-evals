"""Prepare a blind worksheet and score a returned copy."""
import argparse
import csv
import json
import random
from pathlib import Path

from . import __version__, evaluate, fingerprint
from .ledger import LEGACY_LABELS, LEGACY_VERSIONS, fixtures, read_map


def prepare(folder, suite):
    rows = fixtures(suite)
    random.SystemRandom().shuffle(rows)
    folder.mkdir(exist_ok=False)
    folder.joinpath("reviewer").mkdir()
    key = {}
    events = {}
    with (folder/"reviewer"/"labels.csv").open("w", newline="", encoding="utf8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "decision"])
        for i, case in enumerate(rows):
            token = f"R{i+1:03}"
            key[token] = case["id"]
            events[token] = case["event"]
            writer.writerow([token, ""])
    (folder/"reviewer"/"events.json").write_text(json.dumps(events, indent=2), encoding="utf8")
    (folder/"private.json").write_text(json.dumps(
        dict(version=__version__, suite=suite, labels=fingerprint(rows), key=key), indent=2), encoding="utf8")


def score(folder, path):
    meta = json.loads((folder/"private.json").read_text(encoding="utf8"))
    if meta["suite"] not in ("core", "extended"):
        raise ValueError("incompatible worksheet")
    labels = meta.get("labels")
    if labels is None and meta["version"] in LEGACY_VERSIONS:
        labels = LEGACY_LABELS[meta["suite"]]
    if labels != fingerprint(fixtures(meta["suite"])):
        raise ValueError("worksheet was prepared from different cases")
    key = meta["key"]
    answers = read_map(path)
    if not isinstance(answers, dict) or set(answers) != set(key):
        raise ValueError("return all and only assigned reviewer IDs")
    rows = fixtures(meta["suite"])
    if len(key) != len(rows):
        raise ValueError("invalid worksheet mapping")
    report = evaluate({key[t]: v for t, v in answers.items()}, rows)
    disagreements = [dict(id=r["id"], reviewer=r["actual"], reference=r["expected"])
                     for r in report["rows"] if r["status"] != "pass"]
    return dict(suite=meta["suite"], total=len(rows), agreed=report["passed"],
                agreement_percent=round(100*report["passed"]/len(rows), 2),
                disagreements=disagreements)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--suite", choices=["core", "extended"], default="extended")
    parser.add_argument("--score", type=Path)
    args = parser.parse_args()
    try:
        if args.score:
            print(json.dumps(score(args.folder, args.score), indent=2))
        else:
            prepare(args.folder, args.suite)
    except (OSError, ValueError, KeyError, csv.Error, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
