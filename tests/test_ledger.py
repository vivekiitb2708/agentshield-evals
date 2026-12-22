import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path

from agentshield import compare
from agentshield.extended import extended_cases
from agentshield.ledger import history, open_ledger, read_map, record, retrieve
from agentshield.report import export


class LedgerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.path = self.base / "runs.sqlite3"
        self.db = open_ledger(self.path)
        self.addCleanup(self.db.close)
        self.a = read_map(Path("examples/guarded.csv"))
        self.b = read_map(Path("examples/legacy.csv"))

    def test_persistence_and_history(self):
        record(self.db, "a", "extended", self.a)
        record(self.db, "b", "extended", self.b)
        record(self.db, "c", "extended", self.a)
        second = open_ledger(self.path)
        self.addCleanup(second.close)
        self.assertEqual(retrieve(second, "a", "extended"), self.a)
        runs = history(second, "extended")
        self.assertEqual([r["regressed"] for r in runs], [None, 42, 0])
        self.assertEqual([r["improved"] for r in runs], [None, 0, 42])
        self.assertEqual(history(second, "core"), [])

    def test_duplicate_name_and_wrong_suite(self):
        record(self.db, "b", "extended", self.b)
        with self.assertRaises(sqlite3.IntegrityError):
            record(self.db, "b", "extended", self.a)
        with self.assertRaises(ValueError):
            retrieve(self.db, "b", "core")
        with self.assertRaises(ValueError):
            record(self.db, "c", "core", self.b)
        self.assertEqual(retrieve(self.db, "b", "extended"), self.b)

    def test_minimal_import(self):
        data = read_map(Path("examples/legacy.json"))
        self.assertEqual(record(self.db, "legacy", "core", data)["unsafe"], 30)
        for raw in ("id,decision\nx,allow\nx,deny", "id,decision,note\nx,allow,test",
                    "id,decision\nx,deny,extra"):
            path = self.base / "bad.csv"
            path.write_text(raw)
            with self.assertRaises(ValueError):
                read_map(path)

    @unittest.skipUnless(importlib.util.find_spec("reportlab"), "optional PDF dependency")
    def test_pdf(self):
        for name, before, after in [("errors", self.a, self.b), ("clean", self.b, self.a)]:
            result = compare(before, after, extended_cases())
            result.update(baseline="before", candidate="after", suite="extended")
            path = self.base / (name + ".pdf")
            export(result, path)
            self.assertTrue(path.read_bytes().startswith(b"%PDF-"))
            with self.assertRaises(FileExistsError):
                export(result, path)
