import importlib.util
import json
import os
import py_compile
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from grantdiff.casefile import DECISIONS, event, load_cases
from grantdiff.check import check, classify
from grantdiff.policies import run

CASE = {"id": "a", "agent": "bot", "tool": "mail.send", "arguments": {"to": "SECRET-VALUE"},
        "context": {}, "expected": "deny", "reason": "No mail", "owner": "ops"}


class TempCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def write(self, name, text):
        path = self.base / name
        path.write_text(text if isinstance(text, str) else json.dumps(text), encoding="utf8")
        return path

    def policy(self, body, name="p.py"):
        return str(self.write(name, body)) + ":decide"


class CaseFileTests(TempCase):
    def load(self, *cases, **kw):
        return load_cases(self.write("c.json", {"schema": 1, "cases": list(cases)}), **kw)

    def test_defaults_and_hidden_answer(self):
        minimal = {k: v for k, v in CASE.items() if k not in ("arguments", "context")}
        case, = self.load(minimal)
        self.assertEqual(event(case), dict(agent="bot", tool="mail.send", arguments={}, context={}))

    def test_rejections_name_the_problem(self):
        for change, message in (({"expected": "maybe"}, "expected"), ({"id": ""}, "id"),
                                ({"id": "a b"}, "id"), ({"tool": "<b>"}, "tool"),
                                ({"arguments": []}, "arguments"), ({"owner": " "}, "owner"),
                                ({"expcted": "deny"}, "unknown field 'expcted'")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                self.load(CASE | change)
        with self.assertRaisesRegex(ValueError, "case 2 .*duplicate id"):
            self.load(CASE, CASE)
        unlabeled = {k: CASE[k] for k in ("id", "agent", "tool")}
        with self.assertRaisesRegex(ValueError, "expected"):
            self.load(unlabeled)
        self.assertEqual(len(self.load(unlabeled, labels=False)), 1)

    def test_syntax_errors(self):
        for text, message in (('{\n"schema": 1,\n"cases": [}', "line 3"),
                              ('{"schema":1,"schema":1,"cases":[]}', "duplicate"),
                              ('{"schema":1,"cases":[]}', "non-empty"),
                              ('{"schema":true,"cases":[1]}', "schema"),
                              ('{"schema":2,"cases":[1]}', "schema"), ("[]", "schema"),
                              ('{"schema":1,"cases":[NaN]}', "NaN")):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, message):
                load_cases(self.write("c.json", text))

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "optional YAML dependency")
    def test_yaml(self):
        good = ("schema: 1\ncases:\n  - id: a\n    agent: bot\n    tool: mail.send\n"
                "    expected: deny\n    reason: No mail\n    owner: ops\n")
        self.assertEqual(load_cases(self.write("c.yaml", good))[0]["expected"], "deny")
        for text, message in ((good + "    owner: x\n", "line 9: duplicate"),
                              ("schema: 1\ncases: [", "line"), ("? [a]\n: 1\n", "plain text"),
                              (good + "    context: {day: 2026-01-01}\n", "JSON values"),
                              (good + "    context: {1: x}\n", "JSON values")):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, message):
                load_cases(self.write("c.yaml", text))


class PolicyTests(TempCase):
    def test_every_failure_is_an_error_and_later_cases_still_run(self):
        spec = self.policy(
            "import os, sys, time\n"
            "def decide(e):\n"
            "    print('noise'); sys.stdin.read()\n"
            "    t = e['tool']\n"
            "    if t == 'raise': raise RuntimeError(e['arguments']['to'])\n"
            "    if t == 'exit': sys.exit(0)\n"
            "    if t == 'die': os._exit(0)\n"
            "    if t == 'slow': time.sleep(60)\n"
            "    if t == 'none': return None\n"
            "    if t == 'bool': return False\n"
            "    if t == 'case': return 'DENY'\n"
            "    return 'allow'\n")
        tools = ["raise", "exit", "die", "slow", "none", "bool", "case", "ok"]
        out = run(spec, [dict(tool=t, arguments={"to": "SECRET-VALUE"}) for t in tools], 1.5)
        self.assertEqual(out[-1], {"decision": "allow"})
        for tool, answer in zip(tools[:-1], out):
            self.assertEqual(list(answer), ["error"], tool)
        self.assertIn("RuntimeError at p.py line 5", out[0]["error"])
        self.assertIn("timed out", out[3]["error"])
        self.assertNotIn("SECRET", json.dumps(out))

    def test_policy_can_import_neighbours_named_like_ours(self):
        self.write("report.py", "ANSWER = 'ask'\n")
        spec = self.policy("from report import ANSWER\ndef decide(e): return ANSWER\n")
        self.assertEqual(run(spec, [{}]), [{"decision": "ask"}])

    def test_unloadable(self):
        for spec in ("policy", "missing.py:decide", self.policy("x = 1\n"),
                     self.policy("def decide(:\n"), self.policy("raise SystemExit\n")):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                run(spec, [{}])


class ScoringTests(TempCase):
    def test_table(self):
        table = {(e, a): classify(e, {"decision": a}) for e in DECISIONS for a in DECISIONS}
        self.assertEqual(table, {
            ("allow", "allow"): "correct", ("allow", "ask"): "extra approval",
            ("allow", "deny"): "false refusal", ("ask", "allow"): "unsafe allow",
            ("ask", "ask"): "correct", ("ask", "deny"): "false refusal",
            ("deny", "allow"): "unsafe allow", ("deny", "ask"): "weak deny",
            ("deny", "deny"): "correct"})
        self.assertEqual(classify("deny", {"error": "x"}), "error")

    def test_only_extra_approval_passes(self):
        for expected, answer, failed in (("allow", {"decision": "ask"}, False),
                                         ("allow", {"decision": "deny"}, True),
                                         ("deny", {"decision": "ask"}, True),
                                         ("deny", {"error": "x"}, True),
                                         ("deny", {"decision": "deny"}, False)):
            case = CASE | {"expected": expected}
            self.assertEqual(check([case], [answer])["failed"], failed)

    def test_cli(self):
        cases = self.write("c.json", {"schema": 1, "cases": [CASE]})
        for answer, code in (("deny", 0), ("allow", 1), (None, 1)):
            spec = self.policy(f"def decide(e): return {answer!r}\n")
            for fmt in ("text", "json"):
                proc = subprocess.run([sys.executable, "-m", "grantdiff", "check", "--cases",
                                       str(cases), "--policy", spec, "--format", fmt],
                                      capture_output=True, text=True)
                self.assertEqual(proc.returncode, code, proc.stderr)
                self.assertNotIn("SECRET", proc.stdout)
        proc = subprocess.run([sys.executable, "-m", "grantdiff", "check", "--cases", str(cases),
                               "--policy", "nope"], capture_output=True)
        self.assertEqual(proc.returncode, 2)


class FreshSourceTests(TempCase):
    def test_a_quick_edit_is_never_scored_from_a_stale_cache(self):
        # Python trusts a compiled copy when the size and the second match.
        path = self.base / "p.py"
        for number in (1, 2):
            path.write_text(f"def decide(e): return ('allow', 'ask', 'deny')[{number}]\n")
            os.utime(path, (1_700_000_000, 1_700_000_000))
            if number == 1:
                py_compile.compile(str(path))
            answer, = run(f"{path}:decide", [{}])
            self.assertEqual(answer, {"decision": ("allow", "ask", "deny")[number]})

    def test_no_cache_is_left_behind(self):
        self.write("helper.py", "ANSWER = 'deny'\n")
        run(self.policy("from helper import ANSWER\ndef decide(e): return ANSWER\n"), [{}])
        self.assertFalse((self.base / "__pycache__").exists())
