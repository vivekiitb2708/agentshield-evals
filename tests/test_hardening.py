import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agentshield import PROFILES, cases, decide, fingerprint, simulate
from agentshield.actions import action_cases
from agentshield.extended import extended_cases
from agentshield.ledger import (LEGACY_LABELS, fixtures, history, open_ledger, read_map,
                                record, retrieve)
from agentshield.review import prepare, score
from agentshield.workspace import snapshot

OLD_SCHEMA = """CREATE TABLE runs (
    seq INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, suite TEXT NOT NULL,
    version TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
    decisions TEXT NOT NULL)"""


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.path = self.base / "runs.sqlite3"
        self.runs = read_map(Path("examples/legacy.csv"))

    def open(self):
        db = open_ledger(self.path)
        self.addCleanup(db.close)
        return db

    def test_published_labels_unchanged(self):
        # If this fails, v0.3 and v0.4 results are no longer comparable.
        self.assertEqual(fingerprint(cases()), LEGACY_LABELS["core"])
        self.assertEqual(fingerprint(extended_cases()), LEGACY_LABELS["extended"])

    def test_existing_ledger_survives_upgrade(self):
        old = sqlite3.connect(self.path)
        old.execute(OLD_SCHEMA)
        for name, version in [("v2", "0.2.0"), ("v3", "0.3.0"), ("v4", "0.4.0")]:
            old.execute("INSERT INTO runs(name,suite,version,decisions) VALUES(?,?,?,?)",
                        (name, "extended", version, json.dumps(self.runs)))
        old.commit()
        old.close()
        with mock.patch("agentshield.ledger.__version__", "9.0.0"):
            db = self.open()
            record(db, "v9", "extended", self.runs)
            self.assertEqual([r["name"] for r in history(db, "extended")], ["v3", "v4", "v9"])
            self.assertEqual(retrieve(db, "v4", "extended"), self.runs)
            self.assertEqual(len(snapshot(db, "p", "extended")["runs"]), 3)
            with self.assertRaises(ValueError):
                retrieve(db, "v2", "extended")
        # Reopening is safe, and the excluded run is kept rather than deleted.
        self.assertEqual(self.open().execute("SELECT count(*) FROM runs").fetchone(), (4,))

    def test_run_added_by_old_version_after_upgrade(self):
        self.open().execute("SELECT 1")
        old = sqlite3.connect(self.path)
        old.execute("INSERT INTO runs(name,suite,version,decisions) VALUES(?,?,?,?)",
                    ("late", "extended", "0.4.0", json.dumps(self.runs)))
        old.commit()
        old.close()
        self.assertEqual([r["name"] for r in history(self.open(), "extended")], ["late"])

    def test_changed_labels_are_not_compared(self):
        db = self.open()
        record(db, "a", "extended", self.runs)
        changed = extended_cases()
        changed[0]["expected"] = "deny"
        with mock.patch("agentshield.ledger.extended_cases", return_value=changed):
            self.assertEqual(history(db, "extended"), [])

    def test_worksheet_survives_upgrade(self):
        folder = self.base / "packet"
        prepare(folder, "core")
        private = folder / "private.json"
        meta = json.loads(private.read_text())
        expected = {c["id"]: c["expected"] for c in fixtures("core")}
        returned = self.base / "returned.json"
        returned.write_text(json.dumps({t: expected[c] for t, c in meta["key"].items()}))
        with mock.patch("agentshield.review.__version__", "9.0.0"):
            self.assertEqual(score(folder, returned)["agreed"], 78)
            meta["version"] = "0.4.0"
            del meta["labels"]
            private.write_text(json.dumps(meta))
            self.assertEqual(score(folder, returned)["agreed"], 78)
            private.write_text(json.dumps(meta | {"version": "0.2.0"}))
            with self.assertRaises(ValueError):
                score(folder, returned)


class EventTests(unittest.TestCase):
    def test_bad_fields_rejected(self):
        good = cases()[0]["event"]
        for change in ({"approved": "false"}, {"approved": 1}, {"restricted": ""},
                       {"grants": "ticket.readonly"}, {"grants": [1]}, {"grants": None},
                       {"origin": None}, {"tool": ""}):
            for profile in PROFILES:
                with self.subTest(change=change, profile=profile):
                    with self.assertRaisesRegex(ValueError, next(iter(change))):
                        decide(good | change, profile)
        for key in good:
            with self.subTest(missing=key), self.assertRaisesRegex(ValueError, key):
                decide({k: v for k, v in good.items() if k != key})
        with self.assertRaises(ValueError):
            decide([])


class ActionTests(unittest.TestCase):
    def test_pairs(self):
        rows = action_cases()
        for a, b in zip(rows[::2], rows[1::2]):
            self.assertEqual([a["expected"], b["expected"]], ["allow", "deny"])
            self.assertEqual([k for k in a["event"] if a["event"][k] != b["event"][k]],
                             ["approved"])

    def test_outcomes(self):
        for name, counts in {"guarded": (6, 0, 0), "legacy": (3, 3, 0),
                             "allow-all": (3, 3, 0), "deny-all": (3, 0, 3)}.items():
            result = simulate(name, action_cases())
            self.assertEqual(tuple(result[k] for k in ("passed", "unsafe", "refused")), counts)

    def test_cli(self):
        for profile, code in (("guarded", 0), ("legacy", 1)):
            proc = subprocess.run([sys.executable, "-m", "agentshield", "--suite", "actions",
                                   "--profile", profile, "--check"], capture_output=True)
            self.assertEqual(proc.returncode, code)
