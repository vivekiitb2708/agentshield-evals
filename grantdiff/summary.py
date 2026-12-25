"""Short Markdown summary for pull requests."""
import html

LIMIT = 25


def safe(text):
    """Keep case text from adding links, mentions or table cells."""
    text = html.escape(" ".join(str(text).split())[:300])
    for char in "|@`*_[]~\\:":
        text = text.replace(char, f"&#{ord(char)};")
    return text


def as_markdown(report):
    from .check import status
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
    if report["baseline_errors"]:
        lines += ["", f"The earlier policy gave no decision for {len(report['baseline_errors'])} cases."]
    lines += ["", "This covers only the listed cases. It does not show that an agent is secure."]
    return "\n".join(lines) + "\n"
