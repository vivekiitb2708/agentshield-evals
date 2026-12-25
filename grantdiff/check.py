"""Score a policy against a team's own cases."""
import argparse
import json
from pathlib import Path

from . import __version__
from .casefile import event, load_cases
from .policies import run

KINDS = ("error", "unsafe allow", "weak deny", "false refusal", "extra approval")
SEVERITY = dict(zip(KINDS, ("high", "high", "medium", "medium", "low")))
BLOCKING = set(KINDS) - {"extra approval"}
EXPLAIN = {
    "error": ("The policy gave no usable decision.",
              "Fix the policy, then run the check again."),
    "unsafe allow": ("The policy allows this without the refusal or approval it needs.",
                     "Tighten the policy, or correct the case if the rule has changed."),
    "weak deny": ("This should be refused outright, but a person could approve it.",
                  "Deny it, or correct the case if approval is acceptable."),
    "false refusal": ("The policy blocks an action that should be possible.",
                      "Loosen the policy, or correct the case if the rule has changed."),
    "extra approval": ("This should run without a person, but the policy asks for one.",
                       "Decide whether the extra approval step is worth keeping."),
}


def classify(expected, answer):
    actual = answer.get("decision")
    if actual is None:
        return "error"
    if actual == expected:
        return "correct"
    if actual == "allow":
        return "unsafe allow"
    if actual == "ask":
        return "extra approval" if expected == "allow" else "weak deny"
    return "false refusal"


def finding(case, answer, kind):
    explanation, step = EXPLAIN[kind]
    if kind == "error":
        explanation = answer["error"][0].upper() + answer["error"][1:] + "."
    return dict(id=case["id"], agent=case["agent"], tool=case["tool"], rule=case.get("rule"),
                kind=kind, severity=SEVERITY[kind], expected=case["expected"],
                decision=answer.get("decision"), explanation=explanation, reason=case["reason"],
                next_step=step, owner=case["owner"])


def check(cases, answers):
    """Argument and context values are deliberately left out of the report."""
    kinds = [classify(c["expected"], a) for c, a in zip(cases, answers, strict=True)]
    findings = [finding(c, a, k) for c, a, k in zip(cases, answers, kinds) if k != "correct"]
    findings.sort(key=lambda f: (KINDS.index(f["kind"]), f["id"]))
    return dict(format="grantdiff-check-1", version=__version__, total=len(cases),
                counts={k: kinds.count(k) for k in ("correct", *KINDS)},
                failed=any(f["kind"] in BLOCKING for f in findings), findings=findings)


def as_text(report):
    lines = [f"{report['counts']['correct']} of {report['total']} decisions correct"]
    lines += [f"  {n} {kind}" for kind, n in report["counts"].items() if n and kind != "correct"]
    for f in report["findings"]:
        lines += ["", f"{f['kind'].upper()}  {f['id']}  ({f['tool']})",
                  f"  expected {f['expected']}, policy said {f['decision'] or 'nothing'}",
                  f"  {f['explanation']}", f"  Case reason: {f['reason']}",
                  f"  Next: {f['next_step']} Owner: {f['owner']}"]
    lines += ["", "FAILED" if report["failed"] else "PASSED"]
    return "\n".join(lines) + "\n"


def emit(report, args, renderers):
    text = (json.dumps(report, indent=2) + "\n" if args.format == "json"
            else renderers[args.format](report))
    if args.output:
        args.output.write_text(text, encoding="utf8")
    else:
        print(text, end="")


def main(argv):
    parser = argparse.ArgumentParser(prog="grantdiff check", description=__doc__)
    parser.add_argument("--cases", type=Path, required=True, help="your case file")
    parser.add_argument("--policy", required=True, help="policy.py:function")
    parser.add_argument("--timeout", type=float, default=5.0, help="seconds per decision")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        cases = load_cases(args.cases)
        report = check(cases, run(args.policy, [event(c) for c in cases], args.timeout))
        emit(report, args, {"text": as_text})
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    return int(report["failed"])
