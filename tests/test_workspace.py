import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from agentshield.ledger import open_ledger, record, read_map, history, retrieve
from agentshield.workspace import project_path, snapshot


class ProjectTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = open_ledger(project_path(self.root, "alpha"))
        self.addCleanup(self.db.close)
        self.core = read_map(Path("examples/legacy.json"))

    def test_isolation(self):
        record(self.db, "first", "core", self.core)
        other = open_ledger(project_path(self.root, "beta"))
        self.addCleanup(other.close)
        self.assertEqual(history(other, "core"), [])
        with self.assertRaises(ValueError):
            snapshot(other, "beta", "core")
        for invalid in ("", "/root", "a/b", "..", "x"*41):
            with self.assertRaises(ValueError):
                project_path(self.root, invalid)

    def test_snapshot_versions(self):
        record(self.db, "prior", "core", self.core)
        self.db.execute("UPDATE runs SET version='0.3.0'")
        self.assertEqual(retrieve(self.db, "prior", "core"), self.core)
        record(self.db, "new", "core", self.core)
        record(self.db, "other", "extended", read_map(Path("examples/legacy.csv")))
        data = snapshot(self.db, "alpha", "core")
        self.assertEqual([r["name"] for r in data["runs"]], ["prior", "new"])
        self.assertEqual(data["runs"][0]["decisions"], self.core)
        self.db.execute("UPDATE runs SET version='0.2.0', labels=NULL")
        with self.assertRaises(ValueError):
            snapshot(self.db, "alpha", "core")

    def test_limit(self):
        for i in range(102):
            record(self.db, str(i), "core", self.core)
        runs = snapshot(self.db, "alpha", "core")["runs"]
        self.assertEqual((len(runs), runs[0]["name"], runs[-1]["name"]), (100,"2","101"))
