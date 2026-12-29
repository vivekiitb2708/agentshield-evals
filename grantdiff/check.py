"""Score a policy against a team's own cases."""
from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .casefile import DECISIONS
from .gates import DEFAULT, KINDS, coverage_failures
from .policies import FORMS
from .summary import as_markdown

Report = dict[str, Any]
Rows = list[dict[str, Any]]

SEVERITY = dict(zip(KINDS, ("high", "high", "medium", "medium", "low"), strict=False))
EXPLAIN: dict[str, tuple[str, str]] = {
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


def classify(expected: str, answer: dict[str, Any]) -> str:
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


def sentence(text: str) -> str:
    return text[0].upper() + text[1:] + "."


def finding(case: dict[str, Any], answer: dict[str, Any], kind: str,
            before: dict[str, Any] | None) -> dict[str, Any]:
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


def blocks(item: dict[str, Any], gate: dict[str, Any]) -> bool:
    if item["kind"] == "error":
        return True
    waived = item["waiver"] and not item["waiver"]["expired"]
    old = item["new"] is False and not gate["block_existing"]
    return item["kind"] in gate["block"] and not old and not waived


def direction(before: dict[str, Any] | None, answer: dict[str, Any]) -> str | None:
    """Say how a decision moved. None when there is nothing to compare."""
    if not before or "error" in before or "error" in answer:
        return None
    old, new = DECISIONS.index(before["decision"]), DECISIONS.index(answer["decision"])
    return "unchanged" if old == new else "more permissive" if new < old else "more restrictive"


def check(cases: Rows, answers: Rows, baseline: Rows | None = None,
          waivers: dict[tuple[str, str], dict[str, Any]] | None = None,
          today: date | None = None, gate: dict[str, Any] | None = None) -> Report:
    """Argument and context values are deliberately left out of the report."""
    now = (today or datetime.now(timezone.utc).date()).isoformat()
    waivers = waivers or {}
    gate = gate or DEFAULT
    before: list[dict[str, Any] | None] = list(baseline) if baseline is not None \
        else [None] * len(cases)
    kinds = [classify(c["expected"], a) for c, a in zip(cases, answers, strict=True)]
    findings, results = [], []
    used = set()
    for case, answer, kind, old in zip(cases, answers, kinds, before, strict=True):
        blocked = False
        if kind != "correct":
            item = finding(case, answer, kind, old)
            key = item["id"], item["new_decision"]
            if key in waivers:
                used.add(key)
                item["waiver"] = dict(waivers[key], expired=waivers[key]["expires"] < now)
            blocked = item["blocks"] = blocks(item, gate)
            findings.append(item)
        results.append(dict(
            id=case["id"], agent=case["agent"], tool=case["tool"], rule=case.get("rule"),
            expected=case["expected"], decision=answer.get("decision"), kind=kind, blocks=blocked,
            old_decision=old.get("decision") if old else None, change=direction(old, answer),
            reason=case["reason"], owner=case["owner"], trace=case.get("trace"),
            old_error=old.get("error") if old else None))
    findings.sort(key=lambda f: (not f["blocks"], KINDS.index(f["kind"]), f["id"]))
    broken = [c["id"] for c, b in zip(cases, before, strict=False) if b and "error" in b]
    missing = coverage_failures(cases, gate)
    return dict(format="grantdiff-check-1", version=__version__, total=len(cases),
                compared=baseline is not None,
                counts={k: kinds.count(k) for k in ("correct", *KINDS)},
                failed=bool(broken or missing) or any(f["blocks"] for f in findings),
                baseline_errors=broken, findings=findings,
                unused_waivers=[w for k, w in waivers.items() if k not in used],
                gate=gate, gate_failures=missing, results=results)


def status(item: dict[str, Any]) -> str:
    if item["waiver"]:
        state = "waiver expired" if item["waiver"]["expired"] else "waived"
        return f"{state} {item['waiver']['expires']}"
    names = {None: "", True: "new", False: "existing"}
    return names[item["new"]]


def one_line(text: str) -> str:
    return " ".join(text.split())


def suite_line(item: dict[str, Any]) -> str:
    """Describe one weakened case and what the new policy does with the original."""
    text = f"{item['change']}, was {item['expected']}"
    if item["new_expected"] and item["new_expected"] != item["expected"]:
        text += f" now {item['new_expected']}"
    return text + f"; on the original inputs the new policy says {item['decision'] or 'nothing'}"


def suite_text(suite: dict[str, Any] | None) -> list[str]:
    if not suite:
        return []
    lines = []
    if suite["note"]:
        lines += ["", f"Note: {suite['note']}"]
    if suite["weaker"] or suite["rules"]:
        mark = "accepted" if suite["accepted"] else "needs approval"
        lines += ["", f"TESTS EASIER TO PASS THAN AT {suite['base']}  [{mark}]"]
        lines += [f"  {w['id']}  ({w['tool']})  {suite_line(w)}" for w in suite["weaker"]]
        lines += [f"  {one_line(rule)}" for rule in suite["rules"]]
        if not suite["accepted"]:
            lines.append("  Next: restore them, or have a reviewer accept the change with "
                         "--accept-weaker-tests.")
    return lines


def as_text(report: Report) -> str:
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
    looser = [r for r in report["results"]
              if r["change"] == "more permissive" and r["kind"] == "correct"]
    if looser:
        lines += ["", f"Less restrictive than before, as the cases expect ({len(looser)})"]
        lines += [f"  {r['id']}  ({r['tool']})  {r['old_decision']} -> {r['decision']}"
                  for r in looser]
    lines += suite_text(report.get("suite"))
    if report["gate_failures"]:
        lines += ["", "GATE NOT MET"] + [f"  {text}" for text in report["gate_failures"]]
    if report["baseline_errors"]:
        lines += ["", "Baseline gave no decision for: " + ", ".join(report["baseline_errors"])]
        lines += [f"  {sentence(why)}" for why in
                  sorted({r["old_error"] for r in report["results"] if r["old_error"]})]
    if report["unused_waivers"]:
        lines += ["", "Waivers no longer needed: "
                  + ", ".join(w["case"] for w in report["unused_waivers"])]
    if report.get("partial"):
        lines += ["", "Partial run: only the cases you named. Not a release result."]
    lines += ["", "FAILED" if report["failed"] else "PASSED"]
    return "\n".join(lines) + "\n"


def compare_policies(cases: Rows, old: Rows, new: Rows) -> Report:
    """List changed decisions. No expected answer is needed, so none is called wrong."""
    changes, errors, results = [], [], []
    for case, a, b in zip(cases, old, new, strict=True):
        where = dict(id=case["id"], agent=case["agent"], tool=case["tool"])
        for side, answer in (("old", a), ("new", b)):
            if "error" in answer:
                errors.append(dict(where, policy=side, explanation=sentence(answer["error"])))
        moved = direction(a, b)
        results.append(dict(where, rule=case.get("rule"), old_decision=a.get("decision"),
                            decision=b.get("decision"), change=moved, trace=case.get("trace")))
        if moved in ("more permissive", "more restrictive"):
            changes.append(dict(where, old_decision=a["decision"], new_decision=b["decision"],
                                change=moved))
    changes.sort(key=lambda c: (c["change"] != "more permissive", c["id"]))
    return dict(format="grantdiff-diff-1", version=__version__, total=len(cases),
                changes=changes, errors=errors, results=results)


def diff_text(report: Report) -> str:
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


def emit(report: Report, args: argparse.Namespace,
         renderers: dict[str, Callable[[Report], str]]) -> None:
    text = renderers[args.format](report)
    if args.output:
        args.output.write_text(text, encoding="utf8")
    else:
        print(text, end="")


def as_json(report: Report) -> str:
    return json.dumps(report, indent=2) + "\n"


def as_html(report: Report) -> str:
    from .viewer import page
    return page(report)


RENDERERS: dict[str, Callable[[Report], str]] = {
    "text": as_text, "json": as_json, "markdown": as_markdown, "html": as_html}


def options(name: str, description: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="grantdiff " + name, description=description)
    parser.add_argument("--cases", type=Path, required=True, help="your case file")
    parser.add_argument("--timeout", type=float, default=5.0, help="seconds per decision")
    parser.add_argument("--output", type=Path, help="write to a file instead of the screen")
    parser.add_argument("--show-inputs", action="store_true",
                        help="include argument and context values in json and html reports")
    return parser


def main(argv: list[str]) -> int:
    from .release import verify
    parser = options("check", "Score a policy against your cases and decide if it can ship.")
    parser.add_argument("--policy", required=True, help=FORMS)
    before = parser.add_mutually_exclusive_group()
    before.add_argument("--baseline", help="earlier policy file: fail only on new mistakes")
    before.add_argument("--base-ref", metavar="REF",
                        help="git branch or commit: compare with the policy and the cases there")
    parser.add_argument("--accept-weaker-tests", action="store_true",
                        help="with --base-ref: allow removed or loosened cases, after review")
    parser.add_argument("--waivers", type=Path, help="accepted exceptions")
    parser.add_argument("--gate", type=Path, help="release rules file")
    parser.add_argument("--only", action="append", metavar="ID",
                        help="replay just this case, to look into a finding (repeatable)")
    parser.add_argument("--format", choices=list(RENDERERS), default="text")
    parser.add_argument("--report", type=Path, metavar="FOLDER",
                        help="also write report.json, report.md and report.html here")
    args = parser.parse_args(argv)
    try:
        report = verify(args.cases, args.policy, baseline=args.baseline, base_ref=args.base_ref,
                        accept_weaker_tests=args.accept_weaker_tests, waivers=args.waivers,
                        gate=args.gate, only=args.only, timeout=args.timeout,
                        show_inputs=args.show_inputs)
        if args.report:
            args.report.mkdir(parents=True, exist_ok=True)
            for name, kind in (("json", "json"), ("md", "markdown"), ("html", "html")):
                (args.report / f"report.{name}").write_text(RENDERERS[kind](report),
                                                            encoding="utf8")
        emit(report, args, RENDERERS)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    return int(report["failed"])


def diff_main(argv: list[str]) -> int:
    parser = options("diff", "List every decision that differs between two policies.")
    parser.add_argument("--old", required=True, help=FORMS)
    parser.add_argument("--new", required=True, help=FORMS)
    parser.add_argument("--format", choices=["text", "json", "html"], default="text")
    parser.add_argument("--fail-on-permissive", action="store_true",
                        help="exit 1 if any decision became more permissive")
    args = parser.parse_args(argv)
    from .release import diff
    try:
        report = diff(args.cases, args.old, args.new, timeout=args.timeout,
                      show_inputs=args.show_inputs)
        emit(report, args, {"text": diff_text, "json": as_json, "html": as_html})
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    looser = any(c["change"] == "more permissive" for c in report["changes"])
    return int(bool(report["errors"]) or (args.fail_on_permissive and looser))


def add_inputs(report: Report, cases: Rows) -> None:
    for row, case in zip(report["results"], cases, strict=True):
        row["inputs"] = dict(arguments=case["arguments"], context=case["context"])
