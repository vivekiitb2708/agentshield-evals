"""Short Markdown summary for pull requests."""
from __future__ import annotations

import html
from typing import Any

LIMIT = 25


def safe(text: object) -> str:
    """Keep case text from adding links, mentions or table cells."""
    result = html.escape(" ".join(str(text).split())[:300])
    for char in "|@`*_[]~\\:":
        result = result.replace(char, f"&#{ord(char)};")
    return result


def table(header: str, rows: list[tuple[Any, ...]]) -> list[str]:
    """Build a table of escaped cells, cut to a readable length."""
    lines = ["", header, "|" + "---|" * header.count("|", 1)]
    lines += ["| " + " | ".join(safe(c) for c in row) + " |" for row in rows[:LIMIT]]
    if len(rows) > LIMIT:
        lines += ["", f"{len(rows) - LIMIT} more are in the full report."]
    return lines


def as_markdown(report: dict[str, Any]) -> str:
    from .check import status, suite_line
    counts = report["counts"]
    lines = [f"## Policy check: {'failed' if report['failed'] else 'passed'}", "",
             f"{counts['correct']} of {report['total']} decisions correct. "
             f"Unsafe allows: {counts['unsafe allow']}. False refusals: {counts['false refusal']}. "
             f"Weak denies: {counts['weak deny']}. Extra approvals: {counts['extra approval']}. "
             f"Errors: {counts['error']}."]
    shown = report["findings"][:LIMIT]
    if shown:
        lines += ["", "| Case | Problem | Expected | Policy said | Status | Why it matters | Owner |",
                  "|---|---|---|---|---|---|---|"]
        for f in shown:
            why = f["explanation"] if f["kind"] == "error" else f["reason"]
            cells = (f["id"], f["kind"], f["expected"], f["new_decision"] or "nothing",
                     status(f), why, f["owner"])
            lines.append("| " + " | ".join(safe(c) for c in cells) + " |")
    if len(report["findings"]) > LIMIT:
        lines += ["", f"{len(report['findings']) - LIMIT} more findings are in the full report."]
    looser = [r for r in report["results"]
              if r["change"] == "more permissive" and r["kind"] == "correct"]
    if looser:
        lines += ["", f"### Less restrictive than before, as the cases expect ({len(looser)})"]
        lines += table("| Case | Tool | Before | Now |", [
            (r["id"], r["tool"], r["old_decision"], r["decision"]) for r in looser])
    suite = report.get("suite")
    if suite and suite["note"]:
        lines += ["", safe(suite["note"]) + "."]
    if suite and (suite["weaker"] or suite["rules"]):
        mark = "accepted by a reviewer" if suite["accepted"] else "needs approval"
        lines += ["", f"### This change also makes the tests easier to pass ({mark})"]
        if suite["weaker"]:
            lines += table("| Case | Tool | What changed | Owner |", [
                (w["id"], w["tool"], suite_line(w), w["owner"]) for w in suite["weaker"]])
        if suite["rules"]:
            lines += [""] + ["- " + safe(text) for text in suite["rules"][:LIMIT]]
    if report["gate_failures"]:
        lines += ["", "### Gate not met", ""]
        lines += ["- " + safe(text) for text in report["gate_failures"][:LIMIT]]
    if report["baseline_errors"]:
        lines += ["", f"The earlier policy gave no decision for {len(report['baseline_errors'])} cases."]
    lines += ["", "This covers only the listed cases. It does not show that an agent is secure."]
    return "\n".join(lines) + "\n"
