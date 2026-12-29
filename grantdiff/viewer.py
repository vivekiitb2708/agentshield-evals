"""Build a single-file HTML report. It works offline and loads nothing from the network."""
from __future__ import annotations

import base64
import hashlib
import html
import json
from importlib.resources import files
from typing import Any


def _between(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def page(report: dict[str, Any], notice: str = "") -> str:
    """Embed a report. `notice` is shown at the top, for example to mark synthetic data."""
    template = files(__package__).joinpath("viewer.html").read_text("utf8")
    # Only our own script may run, so text from a report cannot become code.
    script = _between(template, "<script id=\"app\">", "</script>")
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    data = json.dumps(report).replace("&", "\\u0026").replace("<", "\\u003c")
    data = data.replace(">", "\\u003e")
    return (template.replace("SCRIPT_HASH", f"'sha256-{digest}'", 1)
            .replace("NOTICE_TEXT", html.escape(notice), 1)
            .replace("REPORT_DATA", data, 1))
