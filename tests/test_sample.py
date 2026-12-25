import json
import os
import shutil
import unittest
from pathlib import Path

from grantdiff.casefile import event, load_cases
from grantdiff.check import check, compare_policies
from grantdiff.policies import run
from tests.test_check import TempCase

SAMPLE = Path("examples/support-bot")
HAS_OPA = bool(os.environ.get("OPA") or shutil.which("opa"))


class SampleTests(TempCase):
    def setUp(self):
        super().setUp()
        self.cases = load_cases(SAMPLE / "cases.json")
        self.events = [event(c) for c in self.cases]

    def verify(self, good, loose):
        before, after = (run(spec, self.events, 30) for spec in (good, loose))
        report = check(self.cases, before)
        self.assertEqual((report["counts"]["correct"], report["failed"]), (20, False))
        report = check(self.cases, after, before)
        self.assertTrue(report["failed"])
        self.assertEqual({f["id"] for f in report["findings"] if f["kind"] == "unsafe allow"},
                         {"ticket-read-other-tenant", "ticket-reply-other-tenant",
                          "refund-other-tenant", "refund-over-limit"})
        self.assertEqual({c["change"] for c in compare_policies(self.cases, before, after)["changes"]},
                         {"more permissive"})

    def test_python(self):
        self.verify(f"{SAMPLE}/policy.py:decide", f"{SAMPLE}/loosened.py:decide")

    @unittest.skipUnless(HAS_OPA, "OPA not installed")
    def test_opa(self):
        self.verify(f"opa:{SAMPLE}/policy.rego#data.support.decision",
                    f"opa:{SAMPLE}/loosened.rego#data.support.decision")


class OpaTests(TempCase):
    def opa(self, body, *events):
        path = self.write("p.rego", "package p\n" + body)
        return run(f"opa:{path}#data.p.d", list(events) or [{}], 30)

    @unittest.skipUnless(HAS_OPA, "OPA not installed")
    def test_failures_are_errors(self):
        for body, message in (('d := "allow" if input.x', "undefined"), ("d := true", "bool"),
                              ('d := "DENY"', "str"),
                              ('d := x if { x := to_number(input.s) }', "failed"),
                              ('d := "allow" if input.s\nd := "deny" if input.s', "failed")):
            with self.subTest(body=body):
                answer, = self.opa(body, {"s": "SECRET-VALUE"})
                self.assertRegex(answer["error"], message)
                self.assertNotIn("SECRET", json.dumps(answer))

    @unittest.skipUnless(HAS_OPA, "OPA not installed")
    def test_network_and_syntax_rejected(self):
        for body in ('d := http.send({"method": "get", "url": "http://localhost"}).body', "d :="):
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, "rejected"):
                self.opa(body)

    def test_bad_specs(self):
        path = self.write("p.rego", "package p\n")
        for spec in (f"opa:{path}", f"opa:{path}#p.d", f"opa:{path}#data.p; true",
                     "opa:missing.rego#data.p.d"):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                run(spec, [{}])
