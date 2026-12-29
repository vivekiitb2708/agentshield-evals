"""Release verification for Python code and test suites. The command line uses the same function."""
from __future__ import annotations

import hashlib
import json
import os
import shlex
from collections.abc import Callable, Iterable
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .casefile import event, load_cases
from .check import add_inputs, check, compare_policies
from .gates import DEFAULT, load_gate, loosened
from .gitbase import Base, checkout
from .policies import digest, run, run_callable, split
from .suitediff import compare_suites
from .waivers import load_waivers

Policy = str | Callable[[dict[str, Any]], object]
PathLike = str | os.PathLike[str]


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run_at() -> str:
    """UTC time, or the fixed time that reproducible builds ask for."""
    fixed = os.environ.get("SOURCE_DATE_EPOCH")
    now = datetime.fromtimestamp(int(fixed), timezone.utc) if fixed else datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def _describe(policy: Policy) -> dict[str, Any]:
    if callable(policy):
        name = f"{getattr(policy, '__module__', '?')}.{getattr(policy, '__qualname__', '?')}"
        return dict(policy=f"in-process {name}", policy_sha256=None)
    return dict(policy=policy, policy_sha256=digest(split(policy)[1]))


def _earlier(policy: Policy) -> dict[str, Any]:
    found = _describe(policy)
    return dict(baseline=found["policy"], baseline_sha256=found["policy_sha256"])


def _evidence(cases: Path, policy: Policy, report: dict[str, Any]) -> dict[str, Any]:
    """What was tested. The same cases and decisions give the same results hash anywhere."""
    results = json.dumps(report["results"], sort_keys=True).encode()
    return dict(run_at=_run_at(), cases=str(cases), cases_sha256=_file_hash(cases),
                results_sha256=hashlib.sha256(results).hexdigest(), **_describe(policy))


def diff(cases: PathLike, old: Policy, new: Policy, *, timeout: float = 5.0,
         show_inputs: bool = False) -> dict[str, Any]:
    """List every decision that differs between two policies. No expected answers are needed."""
    rows = load_cases(Path(cases), labels=False)
    events = [event(c) for c in rows]
    report = compare_policies(rows, _ask(old, events, timeout), _ask(new, events, timeout))
    report["evidence"] = {**_evidence(Path(cases), new, report), **_earlier(old)}
    if show_inputs:
        add_inputs(report, rows)
    return report


def _ask(policy: Policy, events: list[dict[str, Any]], timeout: float) -> list[dict[str, Any]]:
    return run_callable(policy, events) if callable(policy) else run(policy, events, timeout)


def _base_policy(policy: Policy, base: Base) -> str | None:
    """The same policy at the earlier commit, or None if it did not exist yet."""
    if callable(policy):
        raise ValueError("base_ref needs a policy given as text, not a function")
    kind, path, name = split(policy)
    old = base.path(path)
    if not old.exists():
        return None
    return f"opa:{old}#{name}" if kind == "opa" else f"{old}:{name}"


def _suite(base: Base, cases: list[dict[str, Any]], policy: Policy, files: dict[str, Path | None],
           accepted: bool, timeout: float) -> dict[str, Any]:
    """Compare the tests themselves with the earlier commit."""
    result: dict[str, Any] = dict(base=base.name, commit=base.commit, accepted=accepted, note=None,
                                  weaker=[], tighter=[], renamed=[], added=[], rules=[])
    case_file = files["cases"]
    assert case_file
    old_cases = base.path(case_file)
    if not old_cases.is_file():
        result["note"] = (f"{case_file.name} does not exist at {base.name}, so the tests were "
                          "not compared")
        return result
    old = load_cases(old_cases)
    changes = compare_suites(old, cases)
    answers = _ask(policy, [event(w["case"]) for w in changes["weaker"]], timeout)
    for item, answer in zip(changes["weaker"], answers, strict=True):
        case = item["case"]
        result["weaker"].append(dict(
            id=case["id"], tool=case["tool"], change=item["change"], expected=case["expected"],
            new_expected=item["new_expected"], decision=answer.get("decision"),
            reason=case["reason"], owner=case["owner"]))
    result.update({k: changes[k] for k in ("tighter", "renamed", "added")})

    gate_file, waiver_file = files["gate"], files["waivers"]
    if gate_file and base.path(gate_file).is_file():
        result["rules"] += ["gate " + text for text in
                            loosened(load_gate(base.path(gate_file)), load_gate(gate_file))]
    if waiver_file:
        ids = {c["id"] for c in cases}
        old_file = base.path(waiver_file)
        # Earlier waivers may name cases that no longer exist.
        earlier = load_waivers(old_file, ids | {c["id"] for c in old}) if old_file.is_file() else {}
        for key, waiver in load_waivers(waiver_file, ids).items():
            if key not in earlier:
                result["rules"].append(f"new waiver for {key[0]} ({key[1]})")
            elif waiver["expires"] > earlier[key]["expires"]:
                result["rules"].append(f"waiver for {key[0]} ({key[1]}) extended to "
                                       f"{waiver['expires']}")
    return result


def verify(cases: PathLike, policy: Policy, *, baseline: Policy | None = None,
           base_ref: str | None = None, accept_weaker_tests: bool = False,
           waivers: PathLike | None = None, gate: PathLike | None = None,
           only: Iterable[str] | None = None, timeout: float = 5.0, show_inputs: bool = False,
           today: date | None = None) -> dict[str, Any]:
    """Replay the cases and return a report. `report["failed"]` is the release decision.

    `policy` and `baseline` are text such as "policy.py:decide" or a function. A function runs in
    this process without a timeout. Invalid input raises ValueError or OSError.
    """
    if baseline is not None and base_ref is not None:
        raise ValueError("use baseline or base_ref, not both")
    if accept_weaker_tests and base_ref is None:
        raise ValueError("accepting weaker tests only makes sense with a base ref")
    case_file = Path(cases)
    gate_file = Path(gate) if gate is not None else None
    waiver_file = Path(waivers) if waivers is not None else None
    selected = everything = load_cases(case_file)
    rules = load_gate(gate_file) if gate_file else DEFAULT
    accepted = load_waivers(waiver_file, {c["id"] for c in selected}) if waiver_file else {}
    wanted = set(only or ())
    if wanted:
        unknown = sorted(wanted - {c["id"] for c in everything})
        if unknown:
            raise ValueError(f"no case with the id '{unknown[0]}'")
        selected = [c for c in everything if c["id"] in wanted]
        accepted = {k: v for k, v in accepted.items() if k[0] in wanted}
        rules = {**rules, "min_cases": 1, "required": {}}
    events = [event(c) for c in selected]
    answers = _ask(policy, events, timeout)

    before, suite, old_policy = None, None, None
    if base_ref is not None:
        with checkout(base_ref) as base:
            old_policy = _base_policy(policy, base)
            suite = _suite(base, everything, policy,
                           dict(cases=case_file, gate=gate_file, waivers=waiver_file),
                           accept_weaker_tests, timeout)
            if old_policy is None:
                note = f"The policy does not exist at {base.name}, so every mistake counts as new"
                suite["note"] = f"{suite['note']}. {note}" if suite["note"] else note
            else:
                before = run(old_policy, events, timeout, base.cwd(), base.root)
                old_hash = digest(split(old_policy)[1])
    elif baseline is not None:
        before = _ask(baseline, events, timeout)

    report = check(selected, answers, before, accepted, today, rules)
    evidence = _evidence(case_file, policy, report)
    if old_policy is not None and suite:
        evidence.update(baseline=f"{policy} at {suite['base']}", baseline_sha256=old_hash)
    elif baseline is not None:
        evidence.update(_earlier(baseline))
    if not callable(policy):
        evidence["reproduce"] = shlex.join(
            ["grantdiff", "check", "--cases", str(case_file), "--policy", policy])
    report.update(evidence=evidence, suite=suite, partial=bool(wanted))
    if suite and not wanted and not suite["accepted"] and (suite["weaker"] or suite["rules"]):
        report["failed"] = True
    if show_inputs:
        add_inputs(report, selected)
    return report
