import json
import os
import subprocess
import sys
from pathlib import Path

from grantdiff import verify
from grantdiff.gates import DEFAULT, KINDS, coverage_failures, load_gate, loosened
from grantdiff.suitediff import compare_suites
from tests.test_check import CASE, TempCase


def case(name, expected="deny", **extra):
    return dict(CASE, id=name, expected=expected, **extra)


class GateTests(TempCase):
    def gate(self, **values):
        return load_gate(self.write("gate.json", {"schema": 1, **values}))

    def test_defaults_match_a_run_without_a_gate(self):
        self.assertEqual(self.gate(), DEFAULT)

    def test_invalid(self):
        for values, message in (({"blok": []}, "unknown field 'blok'"), ({"block": "error"}, "block"),
                                ({"block": ["x", "error"]}, "block"), ({"block": [[]]}, "block"),
                                ({"block": ["error"]}, "must include 'unsafe allow'"),
                                ({"block": []}, "must include 'error'"),
                                ({"block_existing": 1}, "block_existing"), ({"min_cases": True}, "min_cases"),
                                ({"min_cases": 0}, "min_cases"), ({"required": []}, "required"),
                                ({"required": {"t": []}}, "required"), ({"required": {"t": ["no"]}}, "required"),
                                ({"schema": 2}, "schema")):
            with self.subTest(values=values), self.assertRaisesRegex(ValueError, message):
                self.gate(**values)

    def test_coverage(self):
        gate = self.gate(min_cases=2, required={"mail.send": ["allow", "deny"], "x": ["ask"]})
        self.assertEqual(coverage_failures([CASE], gate), [
            "1 cases, but the gate needs at least 2", "no case expects allow for mail.send",
            "no case expects ask for x"])

    def test_loosened(self):
        strict = self.gate(block=list(KINDS), block_existing=True, min_cases=5, required={"t": ["deny"]})
        self.assertEqual(len(loosened(strict, DEFAULT)), 4)
        self.assertEqual(loosened(DEFAULT, strict), [])
        self.assertEqual(loosened(strict, strict), [])

    def test_gate_changes_the_result(self):
        cases = self.write("c.json", {"schema": 1, "cases": [case("a", "allow")]})
        policy = self.policy("def decide(e): return 'ask'\n")
        self.assertFalse(verify(cases, policy)["failed"])
        self.gate(block=list(KINDS))
        self.assertTrue(verify(cases, policy, gate=self.base / "gate.json")["failed"])
        # A mistake that the baseline shares only blocks when the gate says so.
        self.assertFalse(verify(cases, policy, baseline=policy, gate=self.base / "gate.json")["failed"])
        self.gate(block=list(KINDS), block_existing=True)
        self.assertTrue(verify(cases, policy, baseline=policy, gate=self.base / "gate.json")["failed"])


class SuiteTests(TempCase):
    def changes(self, old, new):
        found = compare_suites(old, new)
        return {k: [v.get("id") or v["case"]["id"] for v in values] for k, values in found.items() if values}

    def test_kinds_of_change(self):
        deny, ask, allow = case("a"), case("a", "ask"), case("a", "allow")
        for old, new, kind in ((deny, ask, "weaker"), (deny, allow, "weaker"), (ask, allow, "weaker"),
                               (allow, deny, "tighter"), (ask, deny, "tighter")):
            with self.subTest(old=old["expected"], new=new["expected"]):
                self.assertEqual(self.changes([old], [new]), {kind: ["a"]})
        self.assertEqual(self.changes([deny], [deny]), {})
        self.assertEqual(self.changes([deny], [case("b")]), {"renamed": ["a"]})
        self.assertEqual(self.changes([deny, case("b")], [case("b")]), {"weaker": ["a"]})
        self.assertEqual(self.changes([deny], [dict(deny, arguments={"to": "x"})]), {"weaker": ["a"]})
        self.assertEqual(self.changes([deny], [deny, case("new", tool="other")]), {"added": ["new"]})
        # A reworded reason is not a weaker test.
        self.assertEqual(self.changes([deny], [dict(deny, reason="Better words")]), {})

    def test_one_new_case_cannot_stand_in_for_two(self):
        self.assertEqual(self.changes([case("a"), case("b")], [case("c")]),
                         {"renamed": ["a"], "weaker": ["b"]})


class GitCase(TempCase):
    def setUp(self):
        super().setUp()
        self.base = self.base.resolve()
        old = Path.cwd()
        os.chdir(self.base)
        self.addCleanup(os.chdir, old)
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                               "-c", "commit.gpgsign=false", *args], check=True, capture_output=True,
                              text=True, cwd=self.base).stdout.strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def cases(self, *rows):
        self.write("cases.json", {"schema": 1, "cases": list(rows)})

    def verify(self, **kw):
        return verify("cases.json", "p.py:decide", base_ref="main", **kw)


class BaseRefTests(GitCase):
    def test_unsafe_change_blocks(self):
        self.cases(CASE)
        self.policy("def decide(e): return 'deny'\n")
        self.commit()
        self.assertFalse(self.verify()["failed"])
        self.policy("def decide(e): return 'allow'\n")
        report = self.verify()
        self.assertTrue(report["failed"])
        self.assertEqual((report["results"][0]["old_decision"], report["results"][0]["change"]),
                         ("deny", "more permissive"))

    def test_loosening_policy_and_test_together_needs_approval(self):
        self.cases(CASE)
        self.policy("def decide(e): return 'deny'\n")
        self.commit()
        self.cases(dict(CASE, expected="allow"))
        self.policy("def decide(e): return 'allow'\n")
        # Without git, this change looks fine.
        self.assertFalse(verify("cases.json", "p.py:decide")["failed"])
        report = self.verify()
        self.assertTrue(report["failed"])
        weak, = report["suite"]["weaker"]
        self.assertEqual((weak["expected"], weak["new_expected"], weak["decision"]),
                         ("deny", "allow", "allow"))
        self.assertFalse(self.verify(accept_weaker_tests=True)["failed"])

    def test_approval_does_not_excuse_a_wrong_decision(self):
        self.cases(CASE, case("b"))
        self.policy("def decide(e): return 'deny'\n")
        self.commit()
        self.cases(CASE)
        self.policy("def decide(e): return 'allow'\n")
        self.assertTrue(self.verify(accept_weaker_tests=True)["failed"])

    def test_gate_and_waiver_changes_are_reported(self):
        self.cases(CASE)
        self.policy("def decide(e): return 'deny'\n")
        gate = {"schema": 1, "min_cases": 1, "required": {"mail.send": ["deny"]}}
        waiver = {"case": "a", "decision": "allow", "reason": "r", "approved_by": "l", "expires": "2099-01-01"}
        self.write("g.json", gate)
        self.write("w.json", {"schema": 1, "waivers": [waiver]})
        self.commit()
        self.assertFalse(self.verify(gate="g.json", waivers="w.json")["failed"])
        self.write("g.json", {"schema": 1})
        self.write("w.json", {"schema": 1, "waivers": [dict(waiver, expires="2099-02-01"),
                                                       dict(waiver, decision="ask")]})
        report = self.verify(gate="g.json", waivers="w.json")
        self.assertTrue(report["failed"])
        self.assertEqual(len(report["suite"]["rules"]), 3)

    def test_first_use_says_what_was_not_compared(self):
        self.write("README", "x")
        self.commit()
        self.cases(CASE)
        self.policy("def decide(e): return 'deny'\n")
        report = self.verify()
        self.assertFalse(report["failed"])
        self.assertIn("cases.json does not exist", report["suite"]["note"])
        self.assertIn("policy does not exist", report["suite"]["note"])
        self.assertFalse(report["compared"])
        self.policy("def decide(e): return 'allow'\n")
        self.assertTrue(self.verify()["failed"])

    def test_earlier_policy_uses_earlier_imports_and_data(self):
        self.cases(CASE)
        self.write("rules.py", "ANSWER = 'deny'\n")
        self.write("limit.txt", "deny")
        self.policy("from rules import ANSWER\nfrom pathlib import Path\n"
                    "def decide(e): return ANSWER if Path('limit.txt').read_text() == ANSWER else 'ask'\n")
        self.commit()
        self.write("rules.py", "ANSWER = 'allow'\n")
        self.write("limit.txt", "allow")
        row, = self.verify()["results"]
        self.assertEqual((row["old_decision"], row["decision"]), ("deny", "allow"))

    def test_import_from_the_current_project_is_an_error(self):
        # An editable install points at the working tree, which would hide every change.
        self.cases(CASE)
        (self.base / "src").mkdir()
        self.write("src/shared_rules.py", "ANSWER = 'deny'\n")
        for body in ("import shared_rules\ndef decide(e): return shared_rules.ANSWER\n",
                     "def decide(e):\n    import shared_rules\n    return shared_rules.ANSWER\n"):
            self.policy(body)
            self.git("add", "-A")
            self.git("commit", "-q", "--allow-empty", "-m", "x")
            env = {**os.environ, "PYTHONPATH": os.pathsep.join(
                [str(self.base / "src"), str(Path(__file__).resolve().parents[1])])}
            done = subprocess.run([sys.executable, "-m", "grantdiff", "check", "--cases", "cases.json",
                                   "--policy", "p.py:decide", "--base-ref", "main"],
                                  env=env, capture_output=True, text=True)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("shared_rules", done.stdout + done.stderr)

    def test_working_tree_and_index_are_untouched(self):
        self.cases(CASE)
        self.policy("def decide(e): return 'deny'\n")
        self.commit()
        self.write("staged.txt", "s")
        self.git("add", "staged.txt")
        self.write("loose.txt", "l")
        before = self.git("status", "--porcelain")
        self.verify()
        self.assertEqual(before, self.git("status", "--porcelain").replace("?? __pycache__/\n", ""))

    def test_bad_refs(self):
        self.cases(CASE)
        self.policy("def decide(e): return 'deny'\n")
        self.commit()
        for ref in ("nope", "--output=x", ""):
            with self.subTest(ref=ref), self.assertRaisesRegex(ValueError, "no commit"):
                verify("cases.json", "p.py:decide", base_ref=ref)
        with self.assertRaisesRegex(ValueError, "not both"):
            verify("cases.json", "p.py:decide", base_ref="main", baseline="p.py:decide")

    def test_outside_git(self):
        self.cases(CASE)
        self.policy("def decide(e): return 'deny'\n")
        self.git("--version")
        import shutil
        shutil.rmtree(self.base / ".git", ignore_errors=True)
        with self.assertRaisesRegex(ValueError, "git"):
            self.verify()


class SdkTests(TempCase):
    def test_function_policy(self):
        cases = self.write("c.json", {"schema": 1, "cases": [CASE, case("b"), case("c"), case("d")]})

        def decide(event):
            event["arguments"]["to"] = "changed"    # must not leak into later calls
            return {"a": "deny", "b": "allow"}[ids.pop(0)]

        ids = ["a", "b", "x"]
        report = verify(cases, decide)
        self.assertEqual([r["kind"] for r in report["results"]],
                         ["correct", "unsafe allow", "error", "error"])
        self.assertTrue(report["failed"])

    def test_evidence_is_reproducible_and_inputs_stay_out(self):
        cases = self.write("c.json", {"schema": 1, "cases": [CASE]})
        policy = self.policy("def decide(e): return 'deny'\n")
        one, two = verify(cases, policy), verify(cases, policy)
        self.assertEqual(one["evidence"]["results_sha256"], two["evidence"]["results_sha256"])
        self.assertNotIn("SECRET", json.dumps(one))
        self.assertIn("SECRET", json.dumps(verify(cases, policy, show_inputs=True)))

    def test_only_is_marked_partial(self):
        cases = self.write("c.json", {"schema": 1, "cases": [CASE, case("b", "allow")]})
        policy = self.policy("def decide(e): return 'deny'\n")
        report = verify(cases, policy, only=["a"])
        self.assertEqual((report["total"], report["partial"], report["failed"]), (1, True, False))
        with self.assertRaisesRegex(ValueError, "no case"):
            verify(cases, policy, only=["zzz"])


class ExitCodeTests(TempCase):
    def run_check(self, *extra, policy="def decide(e): return 'deny'\n", cases=(CASE,)):
        path = self.write("c.json", {"schema": 1, "cases": list(cases)})
        return subprocess.run([sys.executable, "-m", "grantdiff", "check", "--cases", str(path), "--policy",
                               self.policy(policy), *extra], capture_output=True, text=True).returncode

    def test_codes(self):
        self.assertEqual(self.run_check(), 0)
        self.assertEqual(self.run_check(policy="def decide(e): return 'allow'\n"), 1)
        self.assertEqual(self.run_check(policy="def decide(e): return 1 / 0\n"), 1)
        self.assertEqual(self.run_check(policy="def decide(e):\n"), 2)
        self.assertEqual(self.run_check(policy="x = 1\n"), 2)
        self.assertEqual(self.run_check("--gate", "missing.json"), 2)
        self.assertEqual(self.run_check("--accept-weaker-tests"), 2)
        self.assertEqual(self.run_check(cases=()), 2)

    def test_report_folder(self):
        self.assertEqual(self.run_check("--report", str(self.base / "out")), 0)
        self.assertEqual({p.name for p in (self.base / "out").iterdir()},
                         {"report.json", "report.md", "report.html"})
