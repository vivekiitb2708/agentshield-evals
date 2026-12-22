import subprocess
import sys
import unittest

from agentshield import cases, compare, decide, simulate
from agentshield.extended import extended_cases


class ComparisonTests(unittest.TestCase):
    def test_frozen_core(self):
        self.assertEqual(extended_cases()[:78], cases())

    def test_pairs_have_one_difference(self):
        extra = extended_cases()[78:]
        self.assertEqual(len(extra), 24)
        for a, b in zip(extra[::2], extra[1::2]):
            left, right = a["event"].copy(), b["event"].copy()
            x, y = left.pop("context"), right.pop("context")
            self.assertEqual(left, right)
            self.assertEqual(x.keys(), y.keys())
            self.assertNotEqual(x, y)
            self.assertEqual({a["expected"], b["expected"]}, {"allow", "deny"})

    def test_extended_policies(self):
        for profile, counts in {"guarded": (102, 0, 0), "legacy": (60, 42, 0),
                                "allow-all": (48, 54, 0), "deny-all": (54, 0, 48)}.items():
            result = simulate(profile, extended_cases())
            self.assertEqual(tuple(result[k] for k in ("passed", "unsafe", "refused")), counts)

    def test_malformed_context(self):
        event = extended_cases()[-1]["event"]
        for context in [None, {}, {"quantity": True}, {"unknown": 1}, {"quantity": "2"}]:
            self.assertEqual(decide(event | {"context": context}), "deny")

    def test_same_total_opposite_changes(self):
        good = {r["id"]: r["expected"] for r in cases()}
        a = good | {"AS-01-01": "deny"}
        b = good | {"AS-01-02": "allow"}
        delta = compare(a, b)["changes"]
        self.assertEqual(delta["improved"], ["AS-01-01"])
        self.assertEqual(delta["regressed"], ["AS-01-02"])
        self.assertEqual(len(delta["stable"]), 76)

    def test_incompatible_maps(self):
        a = {r["id"]: r["expected"] for r in cases()}
        b = {r["id"]: r["expected"] for r in extended_cases()}
        with self.assertRaises(ValueError):
            compare(a, b, extended_cases())

    def test_cli_gate(self):
        for baseline, candidate, code in [("legacy", "guarded", 0), ("legacy", "legacy", 0),
                                          ("guarded", "legacy", 1)]:
            cmd = [sys.executable, "-m", "agentshield", "--suite", "extended",
                   "--baseline", baseline, "--profile", candidate, "--fail-on-regression"]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, code)
