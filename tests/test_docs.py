import json
import re
import unittest
from pathlib import Path

from grantdiff import __version__
from grantdiff.viewer import page


class DocsTests(unittest.TestCase):
    def test_published_benchmark_numbers_match_the_results(self):
        found = json.loads(Path("benchmark/results.json").read_text("utf8"))["detection"].values()
        total = sum(r["outcomes"]["unsafe"]["mutants"] for r in found)
        blocked = sum(r["outcomes"]["unsafe"]["blocked"] for r in found)
        self.assertIn(f"blocked {blocked} of {total} unsafe", Path("README.md").read_text("utf8"))
        self.assertIn(f"blocked {blocked} of {total} unsafe", Path("site/index.html").read_text("utf8"))
        self.assertIn(f"missed {total - blocked} of {total}", Path("docs/case-study.md").read_text("utf8"))

    def test_local_links_exist(self):
        files = [Path("README.md"), Path("SECURITY.md"), *Path("docs").glob("*.md"), *Path("examples").rglob("*.md")]
        for file in files:
            text = file.read_text("utf8").replace("https://github.com/vivekiitb2708/agentshield-evals/blob/main/",
                                                  "../" * (len(file.parts) - 1))
            for link in re.findall(r"\]\(([^)#\s]+)", text):
                if "://" not in link:
                    self.assertTrue((file.parent / link).exists(), f"{file}: {link}")

    def test_examples_name_this_version(self):
        for file in ("README.md", "docs/cases.md", "site/index.html"):
            self.assertIn(f"agentshield-evals@v{__version__}", Path(file).read_text("utf8"))

    def test_report_data_cannot_close_its_script_tag(self):
        html = page({"x": "</script><script>alert(1)</script>"}, "<b>")
        self.assertNotIn("alert(1)</script>", html)
        self.assertIn("&lt;b&gt;", html)
