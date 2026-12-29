"""Generate the static viewer data, example decisions and comparison table."""
import json
from pathlib import Path

from grantdiff import PROFILES, RULES, __version__, cases, simulate
from grantdiff.extended import extended_cases

runs = {name: simulate(name) for name in PROFILES}
data = {"rules": RULES, "cases": [], "runs": {}}
table = ["| Policy | Correct / 78 | Unsafe allows / 42 | False refusals / 36 |",
         "|---|---:|---:|---:|"]
for name, run in runs.items():
    decisions = {c["id"]: c["actual"] for c in run["rows"]}
    data["runs"][name] = decisions
    table.append(f"| {name} | {run['passed']} | {run['unsafe']} | {run['refused']} |")
    if name == "legacy":
        Path("examples/legacy.json").write_text(json.dumps(decisions, indent=2)+"\n")
data["cases"] = cases()
data["version"] = __version__
data["extended"] = extended_cases()[len(data["cases"]):]
data["extraRuns"] = {}
table += ["", "## Extended suite", "",
          "| Policy | Correct / 102 | Unsafe allows / 54 | False refusals / 48 |",
          "|---|---:|---:|---:|"]
for name in PROFILES:
    run = simulate(name, extended_cases())
    data["extraRuns"][name] = {c["id"]: c["actual"] for c in run["rows"][78:]}
    table.append(f"| {name} | {run['passed']} | {run['unsafe']} | {run['refused']} |")
Path("examples/extended.json").write_text(json.dumps(data["extended"], indent=2)+"\n")
Path("site/data.js").write_text("const dataset = "+json.dumps(data)+";\n")
Path("docs/results.md").write_text(f"# Reference replay · v{__version__}\n\n"+"\n".join(table)+
    "\n\nSynthetic policy simulations only. Rebuild with `python build.py`. "
    "See [methodology](methodology.md) for denominators and limitations.\n", encoding="utf8")

# Package the lab for offline review without a server or a repository clone.
site = Path("site")
html = (site / "lab.html").read_text(encoding="utf8")
html = html.replace('<link rel="stylesheet" href="style.css">',
                    '<style>' + (site / "style.css").read_text(encoding="utf8") + '</style>')
for name in ("data.js", "app.js"):
    html = html.replace(f'<script src="{name}"></script>',
                        '<script>' + (site / name).read_text(encoding="utf8") + '</script>')
Path("docs/AgentShield.html").write_text(html, encoding="utf8")
