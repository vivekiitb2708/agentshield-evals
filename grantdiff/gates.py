"""Release rules: which mistakes block, and what the cases must cover."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .casefile import DECISIONS, read_document

KINDS: tuple[str, ...] = ("error", "unsafe allow", "weak deny", "false refusal", "extra approval")
# A gate that lets these through without a named waiver would not be a gate.
ALWAYS = {"error", "unsafe allow"}
DEFAULT: dict[str, Any] = {
    "block": [k for k in KINDS if k != "extra approval"],
    "block_existing": False,
    "min_cases": 1,
    "required": {},
}


def load_gate(path: Path) -> dict[str, Any]:
    """Read a gate file. Anything left out keeps its default."""
    data = read_document(path)
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1:
        raise ValueError(f"{path.name}: expected an object with 'schema': 1")
    unknown = sorted(str(k) for k in set(data) - {"schema", *DEFAULT})
    if unknown:
        raise ValueError(f"{path.name}: unknown field '{unknown[0]}'")
    gate = {**DEFAULT, **{k: v for k, v in data.items() if k != "schema"}}
    block = gate["block"]
    if not isinstance(block, list) or not all(isinstance(k, str) and k in KINDS for k in block):
        raise ValueError(f"{path.name}: 'block' must list only: {', '.join(KINDS)}")
    missing = [k for k in KINDS if k in ALWAYS and k not in block]
    if missing:
        raise ValueError(f"{path.name}: 'block' must include '{missing[0]}'. "
                         "Use a waiver to accept one named case")
    gate["block"] = [k for k in KINDS if k in block]
    if not isinstance(gate["block_existing"], bool):
        raise ValueError(f"{path.name}: 'block_existing' must be true or false")
    if type(gate["min_cases"]) is not int or gate["min_cases"] < 1:
        raise ValueError(f"{path.name}: 'min_cases' must be a whole number above 0")
    required = gate["required"]
    if not isinstance(required, dict) or not all(
            isinstance(tool, str) and isinstance(wanted, list) and wanted
            and all(isinstance(d, str) and d in DECISIONS for d in wanted)
            for tool, wanted in required.items()):
        raise ValueError(f"{path.name}: 'required' must map a tool name to a list of "
                         "allow, ask or deny")
    return gate


def coverage_failures(cases: list[dict[str, Any]], gate: dict[str, Any]) -> list[str]:
    """Say what the case file is missing, so that a thin suite cannot pass quietly."""
    failures = []
    if len(cases) < gate["min_cases"]:
        failures.append(f"{len(cases)} cases, but the gate needs at least {gate['min_cases']}")
    for tool, wanted in sorted(gate["required"].items()):
        have = {c["expected"] for c in cases if c["tool"] == tool}
        failures += [f"no case expects {d} for {tool}" for d in wanted if d not in have]
    return failures


def loosened(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    """List the ways in which a gate became easier to pass."""
    found = [f"no longer blocks {k}" for k in old["block"] if k not in new["block"]]
    if old["block_existing"] and not new["block_existing"]:
        found.append("no longer blocks existing mistakes")
    if new["min_cases"] < old["min_cases"]:
        found.append(f"min_cases lowered from {old['min_cases']} to {new['min_cases']}")
    for tool, wanted in sorted(old["required"].items()):
        found += [f"no longer requires a case expecting {d} for {tool}"
                  for d in wanted if d not in new["required"].get(tool, [])]
    return found
