"""Run the GitHub Action's own script with a local git remote and a stand-in for gh."""
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from tests.test_check import CASE
from tests.test_release import GitCase

ROOT = Path(__file__).resolve().parents[1]
GH = '#!/bin/sh\necho "$@" >> "$GH_LOG"\ncase "$*" in *--paginate*) echo "$OLD_COMMENT";; esac\n'


@unittest.skipUnless(shutil.which("bash") and os.name == "posix", "needs a POSIX shell")
class ActionTests(GitCase):
    def setUp(self):
        super().setUp()
        self.cases(CASE)
        self.policy("import os\ndef decide(e):\n    assert 'GH_TOKEN' not in os.environ\n    return 'deny'\n")
        self.commit()
        # A shallow copy without the base branch, like actions/checkout makes for a pull request.
        self.origin, self.base = self.base, self.base / "work"
        subprocess.run(["git", "clone", "-q", "--depth=1", self.origin.as_uri(), str(self.base)], check=True)
        self.git("checkout", "-q", "--detach")
        self.git("branch", "-D", "main")
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        os.chdir(self.base)
        self.temp = self.origin / "runner"
        (self.temp / "bin").mkdir(parents=True)
        for name, text in (("gh", GH), ("grantdiff", f'#!/bin/sh\nexec "{sys.executable}" -m grantdiff "$@"\n')):
            tool = self.temp / "bin" / name
            tool.write_text(text)
            tool.chmod(0o755)

    def action(self, **inputs):
        for name in ("out", "summary", "gh.log"):
            (self.temp / name).write_text("")
        env = {**os.environ, "PATH": f"{self.temp / 'bin'}{os.pathsep}{Path(sys.executable).parent}"
                                     f"{os.pathsep}{os.environ['PATH']}",
               "PYTHONPATH": str(ROOT), "RUNNER_TEMP": str(self.temp), "GITHUB_OUTPUT": str(self.temp / "out"),
               "GITHUB_STEP_SUMMARY": str(self.temp / "summary"), "GITHUB_REPOSITORY": "o/r",
               "GRANTDIFF_REMOTE": self.origin.as_uri(), "GH_TOKEN": "token-value", "CASES": "cases.json",
               "POLICY": "p.py:decide", "COMPARE_BASE": "true", "BASE_BRANCH": "main", "PR": "7",
               "GH_LOG": str(self.temp / "gh.log"), "OLD_COMMENT": "", **inputs}
        done = subprocess.run(["bash", str(ROOT / "scripts/action.sh")], env=env, capture_output=True, text=True)
        outputs = dict(line.split("=", 1) for line in (self.temp / "out").read_text().splitlines())
        self.assertNotIn("token-value", done.stdout + done.stderr)
        return done.returncode, outputs, (self.temp / "summary").read_text(), (self.temp / "gh.log").read_text()

    def test_safe_change_passes(self):
        code, outputs, summary, calls = self.action()
        self.assertEqual((code, outputs["result"], outputs["unsafe-allows"], calls), (0, "passed", "0", ""))
        self.assertIn("Policy check: passed", summary)
        self.assertTrue((Path(outputs["report"]) / "report.html").is_file())

    def test_unsafe_change_blocks_and_comments_once(self):
        self.policy("def decide(e): return 'allow'\n")
        code, outputs, summary, calls = self.action(COMMENT="true")
        self.assertEqual((code, outputs["result"], outputs["unsafe-allows"]), (1, "failed", "1"))
        self.assertIn("unsafe allow", summary)
        self.assertIn("issues/7/comments -F", calls)
        self.assertIn("PATCH repos/o/r/issues/comments/42", self.action(COMMENT="true", OLD_COMMENT="42")[3])

    def test_loosened_test_blocks_until_accepted(self):
        self.cases(dict(CASE, expected="allow"))
        self.policy("def decide(e): return 'allow'\n")
        code, _, summary, _ = self.action()
        self.assertEqual(code, 1)
        self.assertIn("makes the tests easier to pass (needs approval)", summary)
        self.assertEqual(self.action(ACCEPT_WEAKER="true")[0], 0)

    def test_failures_to_run_are_not_passes(self):
        for inputs in ({"BASE_BRANCH": "missing"}, {"CASES": "missing.json"}, {"POLICY": "p.py:nope"}):
            with self.subTest(inputs=inputs):
                code, outputs, _, _ = self.action(**inputs)
                self.assertEqual((code, outputs), (2, {"result": "error"}))

    def test_push_runs_without_a_base(self):
        self.assertEqual(self.action(BASE_BRANCH="")[1]["result"], "passed")
