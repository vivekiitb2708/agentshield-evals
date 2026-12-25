import json
import subprocess
import sys
from datetime import date

from grantdiff.check import check, compare_policies
from grantdiff.waivers import load_waivers
from tests.test_check import CASE, TempCase

ALLOW, ASK, DENY, ERROR = ({"decision": "allow"}, {"decision": "ask"}, {"decision": "deny"},
                           {"error": "policy timed out"})
WAIVER = {"case": "a", "decision": "allow", "reason": "Trial", "approved_by": "Lead",
          "expires": "2027-01-31"}


class BaselineTests(TempCase):
    def test_only_new_mistakes_fail(self):
        for before, after, new, failed in ((DENY, ALLOW, True, True), (ALLOW, ALLOW, False, False),
                                           (ASK, ALLOW, True, True), (ERROR, ALLOW, True, True),
                                           (ERROR, ERROR, True, True)):
            with self.subTest(before=before, after=after):
                report = check([CASE], [after], [before])
                self.assertEqual((report["findings"][0]["new"], report["failed"]), (new, failed))
        self.assertTrue(check([CASE], [DENY], [ERROR])["failed"])


class WaiverTests(TempCase):
    def load(self, *waivers):
        return load_waivers(self.write("w.json", {"schema": 1, "waivers": list(waivers)}), {"a"})

    def test_scope_and_expiry(self):
        waivers = self.load(WAIVER)
        for answer, today, failed in ((ALLOW, date(2027, 1, 31), False),
                                      (ALLOW, date(2027, 2, 1), True),
                                      (ASK, date(2027, 1, 1), True),
                                      (ERROR, date(2027, 1, 1), True)):
            with self.subTest(answer=answer, today=today):
                report = check([CASE], [answer], waivers=waivers, today=today)
                self.assertEqual(report["failed"], failed)
                self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(len(check([CASE], [DENY], waivers=waivers)["unused_waivers"]), 1)

    def test_invalid(self):
        for change, message in (({"case": "b"}, "no case"), ({"expires": "soon"}, "expires"),
                                ({"expires": None}, "expires"), ({"approved_by": ""}, "approved_by"),
                                ({"decision": "x"}, "decision"), ({"extra": 1}, "exactly")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                self.load(WAIVER | change)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.load(WAIVER, WAIVER)


class DiffTests(TempCase):
    def test_direction_without_labels(self):
        cases = [dict(id=str(i), agent="bot", tool="t") for i in range(6)]
        report = compare_policies(cases, [ALLOW, ASK, DENY, DENY, ASK, ERROR],
                                  [ASK, DENY, ASK, DENY, ALLOW, ALLOW])
        self.assertEqual({c["id"]: c["change"] for c in report["changes"]},
                         {"0": "more restrictive", "1": "more restrictive",
                          "2": "more permissive", "4": "more permissive"})
        self.assertEqual([e["id"] for e in report["errors"]], ["5"])

    def test_cli(self):
        unlabeled = {k: CASE[k] for k in ("id", "agent", "tool")}
        cases = str(self.write("c.json", {"schema": 1, "cases": [unlabeled]}))
        old = self.policy("def decide(e): return 'deny'\n", "old.py")
        new = self.policy("def decide(e): return 'allow'\n", "new.py")
        for extra, code in (([], 0), (["--fail-on-permissive"], 1)):
            proc = subprocess.run([sys.executable, "-m", "grantdiff", "diff", "--cases", cases,
                                   "--old", old, "--new", new, "--format", "json", *extra],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, code, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["changes"][0]["change"], "more permissive")
