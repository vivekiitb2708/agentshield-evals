import csv
import json
import tempfile
import unittest
from pathlib import Path

from agentshield.review import prepare, score
from agentshield.ledger import fixtures


class ReviewTests(unittest.TestCase):
    def test_worksheet_and_disagreement(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"packet"
            prepare(folder, "extended")
            blank = folder/"reviewer"/"labels.csv"
            events = json.loads((folder/"reviewer"/"events.json").read_text())
            self.assertEqual(len(events), 102)
            self.assertTrue(all("expected" not in e and "id" not in e for e in events.values()))
            with self.assertRaises(ValueError):
                score(folder, blank)
            key = json.loads((folder/"private.json").read_text())["key"]
            expected = {r["id"]:r["expected"] for r in fixtures("extended")}
            answers = {token:expected[case] for token,case in key.items()}
            answers["R001"] = "deny" if answers["R001"] == "allow" else "allow"
            with blank.open("w", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["id","decision"])
                writer.writerows(answers.items())
            result = score(folder, blank)
            self.assertEqual(result["agreed"], 101)
            self.assertEqual(result["disagreements"][0]["id"], key["R001"])
            with self.assertRaises(FileExistsError):
                prepare(folder, "extended")
