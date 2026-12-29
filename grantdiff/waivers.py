"""Accepted exceptions. Each covers one case, one decision and a limited time."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from .casefile import DECISIONS, check_text, read_document

FIELDS = {"case", "decision", "reason", "approved_by", "expires"}


def load_waivers(path: Path, case_ids: set[str]) -> dict[tuple[str, str], dict[str, Any]]:
    data = read_document(path)
    if (not isinstance(data, dict) or set(data) != {"schema", "waivers"}
            or type(data["schema"]) is not int or data["schema"] != 1
            or not isinstance(data["waivers"], list)):
        raise ValueError(f"{path.name}: expected 'schema': 1 and a 'waivers' list")
    result: dict[tuple[str, str], dict[str, Any]] = {}
    for number, item in enumerate(data["waivers"], 1):
        where = f"{path.name} waiver {number}"
        if not isinstance(item, dict) or set(item) != FIELDS:
            raise ValueError(f"{where}: needs exactly {', '.join(sorted(FIELDS))}")
        if not isinstance(item["case"], str) or item["case"] not in case_ids:
            raise ValueError(f"{where}: no case with this id")
        if item["decision"] not in DECISIONS:
            raise ValueError(f"{where}: 'decision' must be allow, ask or deny")
        for key in ("reason", "approved_by"):
            check_text(item[key], where, key)
        try:
            expires = date.fromisoformat(str(item["expires"]))
        except ValueError:
            raise ValueError(f"{where}: 'expires' must be a date like 2027-01-31") from None
        pair = item["case"], item["decision"]
        if pair in result:
            raise ValueError(f"{where}: duplicate waiver")
        result[pair] = dict(item, expires=expires.isoformat())
    return result
