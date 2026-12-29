"""Ask Open Policy Agent for decisions through its command line.

Written against https://www.openpolicyagent.org/docs/cli (checked 2026-12-25), tested with OPA 1.23.3.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

# Replay must not touch the network or read the environment.
BLOCKED = {"http.send", "net.lookup_ip_addr", "opa.runtime"}


def command(args: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, encoding="utf8", **kw)


def run_opa(path: Path, query: str, events: list[dict[str, Any]],
            seconds: float) -> list[dict[str, Any]]:
    if not path.name or not path.exists():
        raise ValueError(f"policy path '{path}' not found")
    if not re.fullmatch(r"data(\.[A-Za-z_][A-Za-z0-9_]*)+", query):
        raise ValueError(f"OPA query '{query}' should look like data.package.rule")
    program = os.environ.get("OPA") or shutil.which("opa")
    if not program:
        raise ValueError("OPA not found. Install it from openpolicyagent.org or set OPA to its path")
    with tempfile.TemporaryDirectory() as temp:
        limits = Path(temp) / "capabilities.json"
        try:
            current = command([program, "capabilities", "--current"], timeout=60, check=True)
            allowed = json.loads(current.stdout)
        except (subprocess.SubprocessError, ValueError):
            raise ValueError("cannot read OPA capabilities") from None
        allowed["builtins"] = [b for b in allowed["builtins"] if b["name"] not in BLOCKED]
        allowed["allow_net"] = []
        limits.write_text(json.dumps(allowed), encoding="utf8")
        checked = command([program, "check", "--capabilities", str(limits), str(path)], timeout=60)
        if checked.returncode:
            raise ValueError("OPA rejected the policy: " + checked.stderr.strip()[:2000])
        args = [program, "eval", "--format", "json", "--stdin-input", "--strict-builtin-errors",
                "--capabilities", str(limits), "--data", str(path), query]
        return [ask(args, event, seconds) for event in events]


def ask(args: list[str], event: dict[str, Any], seconds: float) -> dict[str, Any]:
    try:
        done = command(args, input=json.dumps(event), timeout=seconds)
    except subprocess.TimeoutExpired:
        return dict(error=f"policy timed out after {seconds:g} s")
    try:
        output = json.loads(done.stdout)
    except ValueError:
        output = None
    if done.returncode or not isinstance(output, dict) or output.get("errors"):
        # OPA messages can include input values, so give only the error code.
        codes = [str(e.get("code")) for e in (output or {}).get("errors", [])
                 if isinstance(e, dict)]
        return dict(error="OPA evaluation failed" + (f" ({codes[0]})" if codes else ""))
    if not output.get("result"):
        return dict(error="OPA result is undefined, so add a default decision")
    value = output["result"][0]["expressions"][0]["value"]
    if isinstance(value, str) and value in ("allow", "ask", "deny"):
        return dict(decision=value)
    return dict(error=f"policy returned {type(value).__name__}, not allow, ask or deny")
