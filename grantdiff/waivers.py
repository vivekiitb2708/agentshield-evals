"""Accepted exceptions. Each covers one case, one decision and a limited time."""
from datetime import date

from .casefile import DECISIONS, read_document

FIELDS = {"case", "decision", "reason", "approved_by", "expires"}


def load_waivers(path, case_ids):
    data = read_document(path)
    if (not isinstance(data, dict) or set(data) != {"schema", "waivers"}
            or type(data["schema"]) is not int or data["schema"] != 1
            or not isinstance(data["waivers"], list)):
        raise ValueError(f"{path.name}: expected 'schema': 1 and a 'waivers' list")
    result = {}
    for number, item in enumerate(data["waivers"], 1):
        where = f"{path.name} waiver {number}"
        if not isinstance(item, dict) or set(item) != FIELDS:
            raise ValueError(f"{where}: needs exactly {', '.join(sorted(FIELDS))}")
        if not isinstance(item["case"], str) or item["case"] not in case_ids:
            raise ValueError(f"{where}: no case with this id")
        if item["decision"] not in DECISIONS:
            raise ValueError(f"{where}: 'decision' must be allow, ask or deny")
        for key in ("reason", "approved_by"):
            if not isinstance(item[key], str) or not item[key].strip():
                raise ValueError(f"{where}: '{key}' must be non-empty text")
        try:
            expires = date.fromisoformat(str(item["expires"]))
        except ValueError:
            raise ValueError(f"{where}: 'expires' must be a date like 2027-01-31") from None
        key = item["case"], item["decision"]
        if key in result:
            raise ValueError(f"{where}: duplicate waiver")
        result[key] = dict(item, expires=expires.isoformat())
    return result
