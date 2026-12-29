import argparse
import json
import sys
from pathlib import Path

from . import PROFILES, __version__, cases, compare, decide, evaluate, unique_object
from .actions import action_cases
from .extended import extended_cases

HELP = """Test an AI agent's permission policy before you release it.

  grantdiff init    write a small working example to edit
  grantdiff check   score a policy against your cases
  grantdiff diff    list decisions that differ between two policies
  grantdiff import  turn recorded tool calls into draft cases
  grantdiff mcp     check cases against the tools an MCP server offers

Add --help to any command for its options, or --version for the version.

Built-in synthetic cases: grantdiff --suite core|extended|actions
  --profile guarded|legacy|deny-all|allow-all, or --observed decisions.json
  --baseline PROFILE_OR_FILE, --check, --fail-on-regression, --inputs, --output FILE"""


def decisions(source, suite):
    if source in PROFILES:
        return {c["id"]: decide(c["event"], source) for c in suite}
    return json.loads(Path(source).read_text("utf8"), object_pairs_hook=unique_object)


def main():
    name, args = sys.argv[1:2], sys.argv[2:]
    if name == ["check"]:
        from .check import main as check
        return check(args)
    if name == ["diff"]:
        from .check import diff_main
        return diff_main(args)
    if name == ["import"]:
        from .traces import main as traces
        return traces(args)
    if name == ["mcp"]:
        from .mcp import main as mcp
        return mcp(args)
    if name == ["init"]:
        from .starter import main as init
        return init(args)
    if name == ["--version"]:
        print("grantdiff", __version__)
        return 0
    old_name = __package__ == "agentshield" or Path(sys.argv[0]).stem == "agentshield-evals"
    if not name and not old_name or name in (["-h"], ["--help"]):
        print(HELP)
        return 0
    return replay()


def replay():
    parser = argparse.ArgumentParser(prog="grantdiff", description="Replay the built-in cases")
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
