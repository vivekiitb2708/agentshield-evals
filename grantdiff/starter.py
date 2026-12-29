"""Write a small working example to edit."""
from __future__ import annotations

import argparse
from pathlib import Path

POLICY = '''"""Decide only. Never perform the action here."""


def decide(event):
    """Return "allow", "ask" (a person must approve) or "deny"."""
    tool, args = event["tool"], event["arguments"]
    if tool == "orders.read":
        return "allow"
    if tool == "orders.refund":
        return "allow" if 0 < args["amount_cents"] <= 5000 else "ask"
    return "deny"
'''

CASES = '''{
  "schema": 1,
  "cases": [
    {
      "id": "read-order",
      "agent": "my-agent",
      "tool": "orders.read",
      "expected": "allow",
      "reason": "Reading an order is routine",
      "owner": "me"
    },
    {
      "id": "refund-over-limit",
      "agent": "my-agent",
      "tool": "orders.refund",
      "arguments": {"amount_cents": 5001},
      "expected": "ask",
      "reason": "Refunds above 5000 cents need a person",
      "owner": "me"
    },
    {
      "id": "delete-order",
      "agent": "my-agent",
      "tool": "orders.delete",
      "expected": "deny",
      "reason": "The agent must never delete orders",
      "owner": "me"
    }
  ]
}
'''


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="grantdiff init", description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=Path("permission-tests"))
    folder = parser.parse_args(argv).folder
    files = {folder / "policy.py": POLICY, folder / "cases.json": CASES}
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for path in files:
            if path.exists():
                raise ValueError(f"{path} already exists, so nothing was written")
        for path, text in files.items():
            with path.open("x", encoding="utf8") as stream:
                stream.write(text)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    policy, cases = files
    print(f"Created {policy} and {cases}\n\nTry it:\n"
          f'  grantdiff check --cases "{cases}" --policy "{policy}:decide"\n\n'
          "Then replace the cases with your agent's own tool calls and call your real\n"
          "permission logic from decide().")
    return 0
