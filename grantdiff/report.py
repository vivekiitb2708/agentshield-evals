"""Generate a printable summary and complete exception register."""
from collections import Counter
from io import BytesIO


def export(result, path):
    if path.suffix.lower() != ".pdf":
        raise ValueError("use a new .pdf path")
    try:
        from reportlab.pdfgen.canvas import Canvas
    except ImportError as exc:
        raise ImportError("install PDF support with python -m pip install '.[reports]'") from exc
    stream = BytesIO()
    c = Canvas(stream, pagesize=(595, 842), invariant=1)
    c.setTitle("AgentShield Evals | Policy comparison")
    c.setAuthor("AgentShield Evals")
    ink, muted, accent, red = "#141B38", "#505F74", "#4840C4", "#AE362E"
    rows, delta = result["rows"], result["changes"]
    errors = [r for r in rows if r["status"] != "pass"]
    errors.sort(key=lambda r: (r["id"] not in delta["regressed"], r["id"]))

    def box(x, y, w, h, color):
        c.setFillColor(color)
        c.rect(x, y, w, h, stroke=0, fill=1)

    def line(x, y, value, size=10, color=ink, bold=False):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.setFillColor(color)
        c.drawString(x, y, str(value))

    def header(title):
        box(0, 716, 595, 126, ink)
        line(40, 802, "AGENTSHIELD     /     POLICY REPLAY", 10, "#90EAD8", True)
        line(40, 755, title, 26, "#FFFFFF", True)
        line(40, 40, f"AgentShield Evals  v{result['version']}    /    Synthetic cases    /    {result['suite']}", 9, muted)
        line(518, 40, f"{c.getPageNumber()} / {1+(len(errors)+20)//21}", 9, muted)

    header("Decision review")
    for i, key in enumerate(("baseline", "candidate")):
        line(40, 686-i*18, key.upper(), 9, muted, True)
        line(120, 686-i*18, result[key], 10, ink, True)
    for i, (key, title) in enumerate([("passed","Correct"), ("unsafe","Unsafe allows"),
                                       ("refused","False refusals")]):
        x = 40+i*175
        box(x, 569, 165, 74, "#F1F3FA")
        line(x+12, 618, title, 10, muted)
        value = result[key]
        line(x+12, 584, f"{value} / {len(rows)}" if not i else value, 23,
             red if i and value else accent, True)
    line(40, 533, "Changes from baseline", 15, ink, True)
    for i, key in enumerate(("improved", "regressed", "unresolved", "stable")):
        line(40+i*130, 505, f"{len(delta[key])} {key}", 11, accent, True)
    line(40, 463, "Candidate errors by workflow", 15, ink, True)
    for x, title in zip((40,235,350,470), ("WORKFLOW","CASES","UNSAFE","REFUSED"), strict=False):
        line(x, 437, title, 9, muted, True)
    for i, (name, n) in enumerate(sorted(Counter(r["workflow"] for r in rows).items())):
        y = 408-i*28
        counts = Counter(r["status"] for r in rows if r["workflow"] == name)
        if not i % 2:
            box(36, y-8, 520, 26, "#F5F7FA")
        for x, val in zip((40,235,350,470), (name.title(),n,counts["unsafe allow"],counts["false refusal"]), strict=False):
            line(x, y, val, 11)
    line(40, 222, "Review priority", 15, ink, True)
    note = ("Review newly incorrect decisions first, then resolve remaining mismatches."
            if delta["regressed"] else "Review unresolved decisions before widening the pilot."
            if errors else "All candidate decisions match the labels. Validate on independent cases next.")
    line(40, 199, note)
    box(40, 94, 515, 74, "#EDF2F8")
    line(52, 144, "Scope and limits", 10, ink, True)
    line(52, 125, "This report scores supplied decisions on synthetic fixtures. It does not test a live model,", 10, muted)
    line(52, 110, "measure prompt-injection resistance or certify compliance. See the JSON for full evidence.", 10, muted)
    c.showPage()
    for start in range(0, len(errors), 21):
        header("Candidate exceptions")
        line(40, 681, "New errors appear first. Match case IDs to the exported JSON for event details.", 10, muted)
        xs = (40,128,218,296,378,470)
        for x, title in zip(xs, ("CASE","WORKFLOW","CONTROL","EXPECTED","ACTUAL","CHANGE"), strict=False):
            line(x, 648, title, 9, muted, True)
        for i, row in enumerate(errors[start:start+21]):
            y = 621-i*26
            if not i % 2:
                box(36, y-8, 520, 25, "#F5F7FA")
            state = "New" if row["id"] in delta["regressed"] else "Unresolved"
            for x, val in zip(xs, (row["id"],row["workflow"],row["rule"],row["expected"],row["actual"],state), strict=False):
                line(x, y, val, 9, red if val == "New" else ink)
        c.showPage()
    c.save()
    with path.open("xb") as output:
        output.write(stream.getvalue())
