import subprocess
import sys

from grantdiff import __version__
from grantdiff.check import check
from grantdiff.summary import LIMIT, as_markdown
from tests.test_check import CASE, TempCase


class SummaryTests(TempCase):
    def test_case_text_cannot_add_markup(self):
        case = CASE | {"reason": "x | y\n@team [a](http://b) <img src=c> `d`"}
        row = as_markdown(check([case], [{"decision": "allow"}])).split("|---|\n")[1].split("\n")[0]
        self.assertEqual(row.count("|"), 8)
        for text in ("@", "](", "<", "`", "http:", "SECRET"):
            self.assertNotIn(text, row)

    def test_long_reports_are_cut(self):
        cases = [CASE | {"id": f"c{i}"} for i in range(LIMIT + 5)]
        text = as_markdown(check(cases, [{"decision": "allow"}] * len(cases)))
        self.assertIn("5 more findings", text)

    def test_installed_version(self):
        proc = subprocess.run([sys.executable, "-c", "import agentshield; print(agentshield.__version__)"],
                              capture_output=True, text=True)
        self.assertEqual(proc.stdout.strip(), __version__)
