import argparse
import json
import sys
from pathlib import Path

from . import PROFILES, cases, compare, decide, evaluate, unique_object
from .actions import action_cases
from .extended import extended_cases


def decisions(source, suite):
    if source in PROFILES:
        return {c["id"]: decide(c["event"], source) for c in suite}
    return json.loads(Path(source).read_text("utf8"), object_pairs_hook=unique_object)


def main():
    if sys.argv[1:2] == ["check"]:
        from .check import main as check
        return check(sys.argv[2:])
    if sys.argv[1:2] == ["diff"]:
        from .check import diff_main
        return diff_main(sys.argv[2:])
    parser = argparse.ArgumentParser(prog="grantdiff", description="Replay the built-in cases",
                                     epilog="Use your own cases: grantdiff check --help, grantdiff diff --help")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--profile", choices=PROFILES, default="guarded")
    source.add_argument("--observed", type=Path, help="JSON map of case IDs to decisions")
    source.add_argument("--inputs", action="store_true", help="export unlabeled events")
    parser.add_argument("--suite", choices=["core", "extended", "actions"], default="core")
    parser.add_argument("--baseline", help="reference profile or JSON decision map")
    parser.add_argument("--output", type=Path)
    gates = parser.add_mutually_exclusive_group()
    gates.add_argument("--check", action="store_true", help="fail on any mismatch")
    gates.add_argument("--fail-on-regression", action="store_true", help="fail on new errors")
    args = parser.parse_args()
    if args.fail_on_regression and not args.baseline:
        parser.error("--fail-on-regression requires --baseline")
    if args.inputs and (args.baseline or args.check):
        parser.error("input export cannot score or compare")
    suite = {"core": cases, "extended": extended_cases, "actions": action_cases}[args.suite]()
    try:
        if args.inputs:
            result = {c["id"]: c["event"] for c in suite}
        else:
            candidate = decisions(args.observed or args.profile, suite)
            if args.baseline:
                result = compare(decisions(args.baseline, suite), candidate, suite)
            else:
                result = evaluate(candidate, suite)
        data = json.dumps(result, indent=2) + "\n"
        if args.output:
            args.output.write_text(data, encoding="utf8")
        else:
            print(data, end="")
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    if args.fail_on_regression:
        return int(bool(result["changes"]["regressed"]))
    return int(args.check and result["passed"] != result["total"])


if __name__ == "__main__":
    raise SystemExit(main())
