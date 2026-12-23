"""Build a portable, single-project snapshot from a local decision ledger."""
import json
import re
from pathlib import Path

from . import __version__, evaluate
from .ledger import fixtures


def project_path(root, name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", name):
        raise ValueError("project must use 1-40 lowercase letters, digits, hyphens or underscores")
    root = Path(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root / (name + ".sqlite3")


def snapshot(db, name, suite):
    rows = fixtures(suite)
    runs = []
    for label, created, raw in db.execute(
        "SELECT name, created, decisions FROM runs WHERE suite=? AND version IN (?,?) "
        "ORDER BY seq DESC LIMIT 100", (suite, __version__, "0.3.0")
    ):
        decisions = json.loads(raw)
        evaluate(decisions, rows)
        runs.append(dict(name=label, utc=created, decisions=decisions))
    if not runs:
        raise ValueError("no compatible runs in this suite")
    return dict(format="agentshield-history-1", project=name, suite=suite, runs=runs[::-1])
