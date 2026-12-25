"""Score a policy against a team's own cases."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .casefile import DECISIONS, event, load_cases
from .policies import run
from .summary import as_markdown
from .waivers import load_waivers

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


def sentence(text):
    return text[0].upper() + text[1:] + "."


def finding(case, answer, kind, before):
    explanation, step = EXPLAIN[kind]
    if kind == "error":
        explanation = sentence(answer["error"])
    new = None
    if before is not None:
        # An unusable baseline cannot excuse a mistake.
        new = "error" in before or classify(case["expected"], before) != kind
    return dict(id=case["id"], agent=case["agent"], tool=case["tool"], rule=case.get("rule"),
                kind=kind, severity=SEVERITY[kind], expected=case["expected"],
                old_decision=before.get("decision") if before else None,
                new_decision=answer.get("decision"), new=new, explanation=explanation,
                reason=case["reason"], next_step=step, owner=case["owner"], waiver=None)


def blocks(item):
    if item["kind"] == "error":
        return True
    waived = item["waiver"] and not item["waiver"]["expired"]
    return item["kind"] in BLOCKING and item["new"] is not False and not waived


def check(cases, answers, baseline=None, waivers=None, today=None):
    """Argument and context values are deliberately left out of the report."""
    today = (today or datetime.now(timezone.utc).date()).isoformat()
    waivers = waivers or {}
    before = baseline if baseline is not None else [None] * len(cases)
    kinds = [classify(c["expected"], a) for c, a in zip(cases, answers, strict=True)]
    findings = [finding(c, a, k, b)
                for c, a, k, b in zip(cases, answers, kinds, before, strict=True)
                if k != "correct"]
    used = set()
    for item in findings:
        key = item["id"], item["new_decision"]
        if key in waivers:
            used.add(key)
            item["waiver"] = dict(waivers[key], expired=waivers[key]["expires"] < today)
        item["blocks"] = blocks(item)
    findings.sort(key=lambda f: (not f["blocks"], KINDS.index(f["kind"]), f["id"]))
    broken = [c["id"] for c, b in zip(cases, before) if b and "error" in b]
    return dict(format="grantdiff-check-1", version=__version__, total=len(cases),
                compared=baseline is not None,
                counts={k: kinds.count(k) for k in ("correct", *KINDS)},
                failed=bool(broken) or any(f["blocks"] for f in findings),
                baseline_errors=broken, findings=findings,
                unused_waivers=[w for k, w in waivers.items() if k not in used])


def status(item):
    if item["waiver"]:
        state = "waiver expired" if item["waiver"]["expired"] else "waived"
        return f"{state} {item['waiver']['expires']}"
    return {None: "", True: "new", False: "existing"}[item["new"]]


def one_line(text):
    return " ".join(text.split())


def as_text(report):
    lines = [f"{report['counts']['correct']} of {report['total']} decisions correct"]
    lines += [f"  {n} {kind}" for kind, n in report["counts"].items() if n and kind != "correct"]
    for f in report["findings"]:
        old = f" (was {f['old_decision'] or 'an error'})" if report["compared"] else ""
        mark = f"  [{status(f)}]" if status(f) else ""
        lines += ["", f"{f['kind'].upper()}  {f['id']}  ({f['tool']}){mark}",
                  f"  expected {f['expected']}, policy said {f['new_decision'] or 'nothing'}{old}",
                  f"  {f['explanation']}", f"  Case reason: {one_line(f['reason'])}"]
        if f["waiver"]:
            lines.append(f"  Waiver by {one_line(f['waiver']['approved_by'])}: "
                         f"{one_line(f['waiver']['reason'])}")
        lines.append(f"  Next: {f['next_step']} Owner: {one_line(f['owner'])}")
    if report["baseline_errors"]:
        lines += ["", "Baseline gave no decision for: " + ", ".join(report["baseline_errors"])]
    if report["unused_waivers"]:
        lines += ["", "Waivers no longer needed: "
                  + ", ".join(w["case"] for w in report["unused_waivers"])]
    lines += ["", "FAILED" if report["failed"] else "PASSED"]
    return "\n".join(lines) + "\n"


def compare_policies(cases, old, new):
    """List changed decisions. No expected answer is needed, so none is called wrong."""
    changes, errors = [], []
    for case, a, b in zip(cases, old, new, strict=True):
        where = dict(id=case["id"], agent=case["agent"], tool=case["tool"])
        for side, answer in (("old", a), ("new", b)):
            if "error" in answer:
                errors.append(dict(where, policy=side, explanation=sentence(answer["error"])))
        if "error" in a or "error" in b or a["decision"] == b["decision"]:
            continue
        looser = DECISIONS.index(b["decision"]) < DECISIONS.index(a["decision"])
        changes.append(dict(where, old_decision=a["decision"], new_decision=b["decision"],
                            change="more permissive" if looser else "more restrictive"))
    changes.sort(key=lambda c: (c["change"] != "more permissive", c["id"]))
    return dict(format="grantdiff-diff-1", version=__version__, total=len(cases),
                changes=changes, errors=errors)


def diff_text(report):
    lines = [f"{len(report['changes'])} of {report['total']} decisions changed"]
    for name in ("more permissive", "more restrictive"):
        rows = [c for c in report["changes"] if c["change"] == name]
        if rows:
            lines += ["", f"{name.capitalize()} ({len(rows)})"]
            lines += [f"  {c['id']}  ({c['tool']})  {c['old_decision']} -> {c['new_decision']}"
                      for c in rows]
    if report["errors"]:
        lines += ["", f"Not compared ({len(report['errors'])})"]
        lines += [f"  {e['id']}  {e['policy']} policy: {e['explanation']}"
                  for e in report["errors"]]
    return "\n".join(lines) + "\n"


def emit(report, args, renderers):
    text = (json.dumps(report, indent=2) + "\n" if args.format == "json"
            else renderers[args.format](report))
    if args.output:
        args.output.write_text(text, encoding="utf8")
    else:
        print(text, end="")


def options(name, description):
    parser = argparse.ArgumentParser(prog="grantdiff " + name, description=description)
    parser.add_argument("--cases", type=Path, required=True, help="your case file")
    parser.add_argument("--timeout", type=float, default=5.0, help="seconds per decision")
    parser.add_argument("--output", type=Path)
    return parser


def main(argv):
    parser = options("check", __doc__)
    parser.add_argument("--policy", required=True, help="policy.py:function or opa:policy.rego#data.package.rule")
    parser.add_argument("--baseline", help="earlier policy: fail only on new mistakes")
    parser.add_argument("--waivers", type=Path, help="accepted exceptions")
    parser.add_argument("--format", choices=["text", "json", "markdown"], default="text")
    args = parser.parse_args(argv)
    try:
        cases = load_cases(args.cases)
        waivers = load_waivers(args.waivers, {c["id"] for c in cases}) if args.waivers else {}
        events = [event(c) for c in cases]
        answers = run(args.policy, events, args.timeout)
        baseline = run(args.baseline, events, args.timeout) if args.baseline else None
        report = check(cases, answers, baseline, waivers)
        emit(report, args, {"text": as_text, "markdown": as_markdown})
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    return int(report["failed"])


def diff_main(argv):
    parser = options("diff", "List every decision that differs between two policies.")
    parser.add_argument("--old", required=True, help="policy.py:function or opa:policy.rego#data.package.rule")
    parser.add_argument("--new", required=True, help="policy.py:function or opa:policy.rego#data.package.rule")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--fail-on-permissive", action="store_true",
                        help="exit 1 if any decision became more permissive")
    args = parser.parse_args(argv)
    try:
        cases = load_cases(args.cases, labels=False)
        events = [event(c) for c in cases]
        report = compare_policies(cases, run(args.old, events, args.timeout),
                                  run(args.new, events, args.timeout))
        emit(report, args, {"text": diff_text})
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    looser = any(c["change"] == "more permissive" for c in report["changes"])
    return int(bool(report["errors"]) or (args.fail_on_permissive and looser))
