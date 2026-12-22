"""Generate the static viewer data, example decisions and comparison table."""
import json
from pathlib import Path
from agentshield import PROFILES, RULES, simulate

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
from agentshield import cases
data["cases"] = cases()
Path("site/data.js").write_text("const dataset = "+json.dumps(data)+";\n")
Path("docs/results.md").write_text("# Reference replay · v0.1.0\n\n"+"\n".join(table)+
    "\n\nSynthetic policy simulations only. Rebuild with `python build.py`. "
    "See [methodology](methodology.md) for denominators and limitations.\n", encoding="utf8")
