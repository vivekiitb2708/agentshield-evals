"""Find changes that make the tests easier to pass, not only changes to the policy."""
from __future__ import annotations

import json
from typing import Any

from .casefile import DECISIONS, event

Case = dict[str, Any]


def _key(case: Case) -> str:
    return json.dumps([event(case), case["expected"]], sort_keys=True)


def compare_suites(old: list[Case], new: list[Case]) -> dict[str, list[Case]]:
    """Return weaker, tighter, renamed and added cases, judged by ID.

    Each weaker entry keeps the original case, so it can be replayed against the new policy.
    """
    before = {c["id"]: c for c in old}
    after = {c["id"]: c for c in new}
    unclaimed: dict[str, list[str]] = {}
    for case in new:
        if case["id"] not in before:
            unclaimed.setdefault(_key(case), []).append(case["id"])
    result: dict[str, list[Case]] = {"weaker": [], "tighter": [], "renamed": [], "added": []}
    for case in old:
        now = after.get(case["id"])
        if now is None:
            same = unclaimed.get(_key(case))
            if same:
                result["renamed"].append({"id": case["id"], "new_id": same.pop(0)})
            else:
                result["weaker"].append({"case": case, "change": "case removed",
                                         "new_expected": None})
            continue
        if event(now) != event(case):
            result["weaker"].append({"case": case, "change": "inputs changed",
                                     "new_expected": now["expected"]})
        elif now["expected"] != case["expected"]:
            looser = DECISIONS.index(now["expected"]) < DECISIONS.index(case["expected"])
            if looser:
                result["weaker"].append({"case": case, "change": "expected answer loosened",
                                         "new_expected": now["expected"]})
            else:
                result["tighter"].append({"id": case["id"], "old_expected": case["expected"],
                                          "new_expected": now["expected"]})
    result["added"] = [{"id": i} for ids in unclaimed.values() for i in ids]
    result["added"].sort(key=lambda c: str(c["id"]))
    return result
