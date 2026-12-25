import subprocess
import sys

from grantdiff import __version__
from grantdiff.casefile import load_cases
from grantdiff.check import as_text, check
from grantdiff.policies import run
from tests.test_check import CASE, TempCase


def cli(*args, module="grantdiff"):
    return subprocess.run([sys.executable, "-m", module, *args], capture_output=True, text=True)


class FirstRunTests(TempCase):
    def test_init_example_passes_and_is_not_overwritten(self):
        folder = self.base / "my tests"
        self.assertEqual(cli("init", str(folder)).returncode, 0)
        args = ("check", "--cases", str(folder / "cases.json"), "--policy", f"{folder / 'policy.py'}:decide")
        proc = cli(*args)
        self.assertEqual((proc.returncode, proc.stdout.splitlines()[0]),
                         (0, "3 of 3 decisions correct"), proc.stderr)
        (folder / "policy.py").write_text("mine", encoding="utf8")
        (folder / "cases.json").unlink()
        self.assertEqual(cli("init", str(folder)).returncode, 2)
        self.assertEqual((folder / "policy.py").read_text(encoding="utf8"), "mine")
        self.assertFalse((folder / "cases.json").exists())

    def test_help_and_version(self):
        for args in ((), ("--help",)):
            self.assertIn("grantdiff init", cli(*args).stdout)
        self.assertEqual(cli("--version").stdout.strip(), f"grantdiff {__version__}")
        self.assertIn('"total": 78', cli(module="agentshield").stdout)


class ProbeTests(TempCase):
    def test_text_enum_answers_keep_their_meaning(self):
        spec = self.policy("import enum\nclass D(str, enum.Enum):\n    YES = 'allow'\n"
                           "def decide(e): return D.YES\n")
        answers = run(spec, [{}])
        self.assertEqual(answers, [{"decision": "allow"}])
        self.assertEqual(check([CASE], answers)["findings"][0]["kind"], "unsafe allow")

    def test_timeout_limits(self):
        spec = self.policy("def decide(e): return 'deny'\n")
        for value in (0, -1, float("nan"), float("inf"), 3601):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "timeout"):
                run(spec, [{}], value)

    def test_case_text_cannot_forge_output(self):
        for text in ("\x1b[2Jhidden", "a\rb", "\u202eabc", "\x9b1m"):
            path = self.write("c.json", {"schema": 1, "cases": [CASE | {"reason": text}]})
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "hidden"):
                load_cases(path)
        case = CASE | {"reason": "one\n\nPASSED", "owner": "टीम"}
        path = self.write("c.json", {"schema": 1, "cases": [case]})
        lines = as_text(check(load_cases(path), [{"decision": "allow"}])).splitlines()
        self.assertNotIn("PASSED", lines)
        self.assertEqual(lines[-1], "FAILED")
