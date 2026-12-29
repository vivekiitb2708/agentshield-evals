"""Check cases against the tools an MCP server offers. Only lists tools, never calls one.

Written against the 2026-07-28 MCP specification, with a fallback to the older initialize
handshake (checked 2026-12-29).
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import threading
from pathlib import Path
from typing import Any

from . import __version__, unique_object
from .casefile import NAME, load_cases

MODERN = "2026-07-28"
LEGACY = "2025-11-25"
PREFIX = "io.modelcontextprotocol/"
FORMAT = "grantdiff-mcp-tools-1"
# Enough for a server to start. Anything else must be named with --env.
SAFE_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "SHELL", "TERM", "USER", "LOGNAME", "TMPDIR",
            "SYSTEMROOT", "SYSTEMDRIVE", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "TEMP", "TMP",
            "PATHEXT", "COMSPEC", "HOMEDRIVE", "HOMEPATH", "PROGRAMFILES")
TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,), "integer": (int,), "number": (int, float), "boolean": (bool,),
    "object": (dict,), "array": (list,), "null": (type(None),)}


class RemoteError(ValueError):
    def __init__(self, error: Any) -> None:
        detail = error if isinstance(error, dict) else {}
        self.code = detail.get("code")
        super().__init__(f"MCP server returned error {self.code}")


class Client:
    """A minimal stdio client that can only discover a server and list its tools."""

    def __init__(self, command: list[str], names: list[str], timeout: float) -> None:
        missing = [n for n in names if n not in os.environ]
        if missing:
            raise ValueError(f"environment variable {missing[0]} is not set")
        env = {k: os.environ[k] for k in (*SAFE_ENV, *names) if k in os.environ}
        self.timeout = timeout
        self.count = 0
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            text=True, encoding="utf8", errors="replace", env=env)
        except OSError as exc:
            raise ValueError(f"cannot start the MCP server: {exc.strerror}") from None
        assert self.process.stdin and self.process.stdout
        self.stdin, self.stdout = self.process.stdin, self.process.stdout
        self.lines: queue.Queue[str | None] = queue.Queue()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self) -> None:
        try:
            for line in self.stdout:
                self.lines.put(line)
        except ValueError:
            pass
        self.lines.put(None)

    def send(self, method: str, params: dict[str, Any] | None, answer: bool = True) -> int:
        self.count += answer
        message: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if answer:
            message["id"] = self.count
        if params is not None:
            message["params"] = params
        try:
            self.stdin.write(json.dumps(message) + "\n")
            self.stdin.flush()
        except OSError:
            raise ValueError("the MCP server stopped") from None
        return self.count

    def request(self, method: str, params: dict[str, Any], seconds: float) -> dict[str, Any]:
        number = self.send(method, params)
        while True:
            try:
                line = self.lines.get(timeout=seconds)
            except queue.Empty:
                raise TimeoutError(f"the MCP server did not answer {method} in {seconds:g} s") from None
            if line is None:
                raise ValueError("the MCP server stopped")
            try:
                message = json.loads(line)
            except ValueError:
                continue    # Some servers log to stdout by mistake.
            if not isinstance(message, dict) or message.get("id") != number:
                continue
            if "error" in message:
                raise RemoteError(message["error"])
            if isinstance(message.get("result"), dict):
                return dict(message["result"])
            raise ValueError(f"the MCP server gave an unusable answer to {method}")

    def tools(self) -> dict[str, Any]:
        info = {"name": "grantdiff", "version": __version__}
        meta = {"_meta": {PREFIX + "protocolVersion": MODERN, PREFIX + "clientCapabilities": {},
                          PREFIX + "clientInfo": info}}
        try:
            found = self.request("server/discover", meta, min(self.timeout, 10))
            versions = found.get("supportedVersions")
            if not isinstance(versions, list) or MODERN not in versions:
                raise ValueError(f"the MCP server does not support protocol {MODERN}")
            protocol, base = MODERN, meta
        except (RemoteError, TimeoutError) as exc:
            if isinstance(exc, RemoteError) and exc.code == -32022:
                raise ValueError(f"the MCP server does not support protocol {MODERN}") from None
            hello = self.request("initialize", {"protocolVersion": LEGACY, "capabilities": {},
                                                "clientInfo": info}, self.timeout)
            self.send("notifications/initialized", None, answer=False)
            protocol, base = str(hello.get("protocolVersion")), {}
        tools: list[Any] = []
        cursor = None
        for _ in range(1000):
            page = self.request("tools/list", {**base, **({"cursor": cursor} if cursor else {})},
                                self.timeout)
            if not isinstance(page.get("tools"), list):
                raise ValueError("the MCP server did not return a list of tools")
            tools += page["tools"]
            cursor = page.get("nextCursor")
            if not cursor:
                return {"format": FORMAT, "protocol": protocol, "tools": clean(tools)}
        raise ValueError("the MCP server returned too many pages of tools")

    def close(self) -> None:
        try:
            self.stdin.close()
        except OSError:
            pass
        try:
            self.process.wait(3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.reader.join(2)
        if not self.reader.is_alive():
            self.stdout.close()


def clean(tools: list[Any]) -> list[dict[str, Any]]:
    """Keep what a reviewer needs, in a stable order."""
    result: dict[str, dict[str, Any]] = {}
    for tool in tools:
        if not isinstance(tool, dict) or not isinstance(tool.get("name"), str) or not tool["name"]:
            raise ValueError("a tool has no name")
        if tool["name"] in result:
            raise ValueError("two tools have the same name")
        kept = {k: tool[k] for k in ("name", "title", "description", "inputSchema", "outputSchema",
                                     "annotations") if tool.get(k) is not None}
        if not isinstance(kept.get("inputSchema", {}), dict):
            raise ValueError("a tool has an 'inputSchema' that is not an object")
        if not isinstance(kept.get("annotations", {}), dict):
            raise ValueError("a tool has 'annotations' that are not an object")
        result[tool["name"]] = kept
    return [result[name] for name in sorted(result)]


def load_tools(path: Path) -> list[dict[str, Any]]:
    """Read a snapshot, a tools/list result or a whole JSON-RPC response."""
    try:
        data = json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique_object)
    except ValueError:
        raise ValueError(f"{path.name}: not valid JSON") from None
    if isinstance(data, dict) and isinstance(data.get("result"), dict):
        data = data["result"]
    if not isinstance(data, dict) or not isinstance(data.get("tools"), list):
        raise ValueError(f"{path.name}: expected an object with a 'tools' list")
    if data.get("nextCursor"):
        raise ValueError(f"{path.name}: this is only one page of tools")
    try:
        return clean(data["tools"])
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from None


def argument_problems(arguments: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    """Check top-level required fields, types, enums and unknown fields. Nothing deeper."""
    properties = schema.get("properties")
    properties = properties if isinstance(properties, dict) else {}
    required = schema.get("required")
    found = [f"missing '{k}'" for k in (required if isinstance(required, list) else [])
             if isinstance(k, str) and k not in arguments]
    for key, value in arguments.items():
        rule = properties.get(key)
        if rule is None:
            if schema.get("additionalProperties") is False:
                found.append(f"unknown '{key}'")
            continue
        if not isinstance(rule, dict):
            continue
        names = rule.get("type")
        names = [names] if isinstance(names, str) else names if isinstance(names, list) else []
        allowed = tuple(t for n in names if isinstance(n, str) for t in TYPES.get(n, ()))
        fits = isinstance(value, allowed) and (not isinstance(value, bool) or bool in allowed)
        whole = isinstance(value, float) and value.is_integer() and int in allowed
        if allowed and not fits and not whole:
            found.append(f"'{key}' has the wrong type")
        elif isinstance(rule.get("enum"), list) and value not in rule["enum"]:
            found.append(f"'{key}' is not one of the listed values")
    return found


def inspect(tools: list[dict[str, Any]], cases: list[dict[str, Any]],
            previous: list[dict[str, Any]] | None = None, prefix: str = "") -> dict[str, Any]:
    """Compare tools with cases, and with an approved snapshot if there is one."""
    offered = {prefix + t["name"]: t for t in tools}
    problems, notes, rows = [], [], []
    for name, tool in offered.items():
        mine = [c for c in cases if c["tool"] == name]
        # The spec says a missing readOnlyHint means the tool may change things.
        reads = tool.get("annotations", {}).get("readOnlyHint") is True
        counts = {d: sum(c["expected"] == d for c in mine) for d in ("allow", "ask", "deny")}
        rows.append(dict(tool=name, claims_read_only=reads, cases=counts))
        if not NAME.fullmatch(name):
            problems.append(dict(tool=name, problem="name cannot be used in a case file"))
        elif not mine:
            problems.append(dict(tool=name, problem="no case covers this tool"))
        elif not reads and not counts["ask"] + counts["deny"]:
            problems.append(dict(tool=name, problem="may change data, but no case expects "
                                                    "ask or deny"))
        for case in mine:
            wrong = argument_problems(case["arguments"], tool.get("inputSchema", {}))
            if wrong and case["expected"] != "deny":
                problems.append(dict(tool=name, problem=f"case {case['id']} does not fit the input "
                                                        f"schema: {', '.join(wrong)}"))
            elif wrong:
                notes.append(f"case {case['id']} does not fit the input schema, so the server may "
                             "refuse it before your policy runs")
    for case in cases:
        if case["tool"] not in offered and case["tool"].startswith(prefix):
            text = f"case {case['id']} uses a tool this server does not offer"
            if case["expected"] == "deny":
                notes.append(text)
            else:
                problems.append(dict(tool=case["tool"], problem=text))
    changes = []
    if previous is not None:
        before = {prefix + t["name"]: t for t in previous}
        for name in sorted({*before, *offered}):
            old, new = before.get(name), offered.get(name)
            if old is None or new is None:
                changes.append(dict(tool=name, change="added" if old is None else "removed"))
            elif old != new:
                parts = [k for k in sorted({*old, *new}) if old.get(k) != new.get(k)]
                changes.append(dict(tool=name, change="changed " + ", ".join(parts)))
    return dict(format="grantdiff-mcp-1", version=__version__, tools=rows, problems=problems,
                changes=changes, notes=notes, compared=previous is not None,
                failed=bool(problems or changes))


def shown(name: str) -> str:
    """A server chooses its tool names, so do not print them raw."""
    return name if NAME.fullmatch(name) else ascii(name)[:120]


def as_text(report: dict[str, Any]) -> str:
    covered = sum(any(t["cases"].values()) for t in report["tools"])
    lines = [f"{covered} of {len(report['tools'])} tools have cases"]
    for title, key, text in (("Problems", "problems", "problem"),
                             ("Changed since the approved snapshot", "changes", "change")):
        if report[key]:
            lines += ["", f"{title} ({len(report[key])})"]
            lines += [f"  {shown(p['tool'])}  {p[text]}" for p in report[key]]
    if report["notes"]:
        lines += ["", "Notes"] + [f"  {n}" for n in report["notes"]]
    lines += ["", "FAILED" if report["failed"] else "PASSED"]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="grantdiff mcp", description="Check cases against the "
                                     "tools an MCP server offers. Never calls a tool.")
    commands = parser.add_subparsers(dest="action", required=True)
    snap = commands.add_parser("snapshot", help="start a stdio server you trust and save its tools")
    snap.add_argument("--output", type=Path, required=True)
    snap.add_argument("--env", action="append", default=[], metavar="NAME",
                      help="environment variable to pass on (repeatable)")
    snap.add_argument("--timeout", type=float, default=30.0)
    snap.add_argument("command", nargs="+", help="after --, the server command")
    look = commands.add_parser("check", help="find untested, changed or mismatched tools")
    look.add_argument("--tools", type=Path, required=True, help="snapshot or tools/list result")
    look.add_argument("--cases", type=Path, required=True)
    look.add_argument("--approved", type=Path, help="earlier snapshot: fail on any change")
    look.add_argument("--prefix", default="", help="text your cases put before tool names")
    look.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args(argv)
    try:
        if args.action == "snapshot":
            if not 0 < args.timeout <= 3600:
                raise ValueError("timeout must be above 0 and at most 3600 seconds")
            client = Client(args.command, args.env, args.timeout)
            try:
                found = client.tools()
            finally:
                client.close()
            args.output.write_text(json.dumps(found, indent=2) + "\n", encoding="utf8")
            print(f"{len(found['tools'])} tools written to {args.output}. Review it, then commit it.")
            return 0
        report = inspect(load_tools(args.tools), load_cases(args.cases),
                         load_tools(args.approved) if args.approved else None, args.prefix)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2) if args.format == "json" else as_text(report).rstrip("\n"))
    return int(report["failed"])
