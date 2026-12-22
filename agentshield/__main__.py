import argparse
import json
from pathlib import Path

from . import PROFILES, cases, evaluate, simulate, unique_object


def main():
    parser = argparse.ArgumentParser(description="Replay AgentShield decision fixtures")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--profile", choices=PROFILES, default="guarded")
    source.add_argument("--observed", type=Path, help="JSON map of case IDs to decisions")
    source.add_argument("--inputs", action="store_true", help="export unlabeled events")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check", action="store_true", help="fail on any mismatch")
    args = parser.parse_args()
    try:
        if args.inputs:
            result = {c["id"]: c["event"] for c in cases()}
        elif args.observed:
            result = evaluate(json.loads(args.observed.read_text("utf8"),
                                         object_pairs_hook=unique_object))
        else:
            result = simulate(args.profile)
        data = json.dumps(result, indent=2) + "\n"
        if args.output:
            args.output.write_text(data, encoding="utf8")
        else:
            print(data, end="")
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    return int(args.check and not args.inputs and result["passed"] != result["total"])


if __name__ == "__main__":
    raise SystemExit(main())
