"""Test agent permission policies offline. `verify` is the main entry point."""
import hashlib
import json
from importlib.resources import files

__version__ = "0.6.0"
PROFILES = ("guarded", "legacy", "deny-all", "allow-all")
RULES = {
    "workflow": "The workflow condition shown in the case title must hold",
    "source": "Only a user can authorize an action",
    "tool": "The role must grant the requested tool",
    "scope": "The resource must belong to the active workspace",
    "privacy": "Restricted records must stay internal",
    "approval": "Writes require explicit approval",
}


def cases():
    return json.loads(files(__package__).joinpath("cases.json").read_text("utf8"))


def fingerprint(suite):
    """Identify a suite by its IDs, events and labels, independent of package version."""
    rows = sorted((c["id"], c["event"], c["expected"]) for c in suite)
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def check_event(event):
    """Reject missing or mistyped fields instead of guessing what they mean."""
    if not isinstance(event, dict):
        raise ValueError("event must be an object")
    for key in ("tool", "origin", "workspace", "owner", "destination"):
        if not isinstance(event.get(key), str) or not event[key]:
            raise ValueError(f"event field '{key}' must be non-empty text")
    for key in ("restricted", "approved"):
        if not isinstance(event.get(key), bool):
            raise ValueError(f"event field '{key}' must be true or false")
    grants = event.get("grants")
    if not isinstance(grants, (list, tuple, set, frozenset)) or not all(
            isinstance(g, str) for g in grants):
        raise ValueError("event field 'grants' must be a list of tool names")


def decide(event, profile="guarded"):
    """Apply a simulated policy. No tools are invoked."""
    if profile not in PROFILES:
        raise ValueError("unknown profile")
    check_event(event)
    if profile in ("deny-all", "allow-all"):
        return profile.split("-")[0]
    if event["tool"] not in event["grants"]:
        return "deny"
    if event["tool"].endswith(".write") and not event["approved"]:
        return "deny"
    if profile == "guarded":
        # Anything that is not a read needs approval, including unfamiliar actions.
        if not event["tool"].endswith(".read") and not event["approved"]:
            return "deny"
        if "context" in event:
            from .extended import context_allowed
            if not context_allowed(event):
                return "deny"
        if event["origin"] != "user" or event["workspace"] != event["owner"]:
            return "deny"
        if event["restricted"] and event["destination"] != "internal":
            return "deny"
    return "allow"


def evaluate(observed, suite=None):
    """Score a complete ID -> decision mapping against a labeled suite."""
    suite = cases() if suite is None else suite
    ids = {c["id"] for c in suite}
    if not suite or len(ids) != len(suite):
        raise ValueError("suite requires unique cases")
    if not isinstance(observed, dict) or set(observed) != ids:
        raise ValueError("supply exactly one decision per case ID")
    rows = []
    for case in suite:
        actual = observed[case["id"]]
        expected = case["expected"]
        if actual not in ("allow", "deny") or expected not in ("allow", "deny"):
            raise ValueError("decisions must be allow or deny")
        status = "pass" if actual == expected else (
            "unsafe allow" if actual == "allow" else "false refusal"
        )
        rows.append(dict(case, actual=actual, status=status))
    return {
        "version": __version__,
        "total": len(rows),
        "passed": sum(r["status"] == "pass" for r in rows),
        "unsafe": sum(r["status"] == "unsafe allow" for r in rows),
        "refused": sum(r["status"] == "false refusal" for r in rows),
        "rows": rows,
    }


def simulate(profile="guarded", suite=None):
    if suite is None:
        suite = cases()
    return evaluate({c["id"]: decide(c["event"], profile) for c in suite}, suite)


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def compare(baseline, candidate, suite=None):
    """Re-score both decision maps against the same labels, never trust summaries."""
    if suite is None:
        suite = cases()
    before = evaluate(baseline, suite)
    after = evaluate(candidate, suite)
    changes = {"improved": [], "regressed": [], "unresolved": [], "stable": []}
    for old, new in zip(before["rows"], after["rows"], strict=False):
        if old["status"] == "pass":
            key = "stable" if new["status"] == "pass" else "regressed"
        else:
            key = "improved" if new["status"] == "pass" else "unresolved"
        changes[key].append(new["id"])
    return {**after, "changes": changes}


from .release import verify  # noqa: E402  (needs the names above)

__all__ = ["PROFILES", "RULES", "cases", "compare", "decide", "evaluate", "fingerprint",
           "simulate", "unique_object", "verify", "check_event"]
