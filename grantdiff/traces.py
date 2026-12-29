"""Turn recorded tool calls into draft cases. Reads a file and never runs a tool.

Supported shapes (checked 2026-12-29):
- otel: OTLP JSON or JSON Lines, using execute_tool spans from the OpenTelemetry GenAI
  conventions. Recording arguments is opt-in there, so many traces do not have them.
- messages: OpenAI or Anthropic style message lists, one conversation per file.
- mcp: JSON-RPC messages, one per line or in a list, using tools/call requests.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from . import unique_object
from .casefile import NAME, load_cases

MASK = "REDACTED"
LIMIT = 100 * 1024 * 1024


@dataclass
class Call:
    tool: object
    arguments: object      # an object, JSON text, or None when it was not recorded
    agent: object = None
    run: str = ""          # only used to group calls, never written out
    time_ns: int | None = None


@dataclass
class Draft:
    cases: list[dict[str, Any]] = field(default_factory=list)
    skipped: Counter[str] = field(default_factory=Counter)
    notes: Counter[str] = field(default_factory=Counter)
    masked: set[str] = field(default_factory=set)


def read(path: Path) -> list[Any]:
    """Read one JSON document or JSON Lines."""
    if path.stat().st_size > LIMIT:
        raise ValueError(f"{path.name} is over {LIMIT // 1024 // 1024} MiB, so split it first")
    text = path.read_text("utf-8-sig")
    try:
        return [json.loads(text, object_pairs_hook=unique_object)]
    except json.JSONDecodeError:
        pass
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from None
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line, object_pairs_hook=unique_object))
            except ValueError:
                raise ValueError(f"{path.name} line {number}: not valid JSON") from None
    if not rows:
        raise ValueError(f"{path.name} is empty")
    return rows


def _items(value: object, key: str) -> list[dict[str, Any]]:
    found = value.get(key) if isinstance(value, dict) else None
    return [v for v in found if isinstance(v, dict)] if isinstance(found, list) else []


def _otel_value(value: object) -> Any:
    """Unpack an OTLP value such as {"stringValue": "x"}."""
    if not isinstance(value, dict):
        return None
    if "arrayValue" in value:
        return [_otel_value(v) for v in _items(value["arrayValue"], "values")]
    if "kvlistValue" in value:
        return {str(v.get("key")): _otel_value(v.get("value"))
                for v in _items(value["kvlistValue"], "values")}
    if "intValue" in value:
        try:
            return int(value["intValue"])
        except (TypeError, ValueError):
            return None
    return next((value[k] for k in ("stringValue", "boolValue", "doubleValue") if k in value), None)


def otel(documents: list[Any], draft: Draft) -> Iterator[Call]:
    spans = [span for doc in documents for resource in _items(doc, "resourceSpans")
             for scope in _items(resource, "scopeSpans") for span in _items(scope, "spans")]
    if not spans:
        raise ValueError("no OTLP spans found. Expected resourceSpans, scopeSpans and spans")
    calls = []
    for span in spans:
        values = {a.get("key"): _otel_value(a.get("value")) for a in _items(span, "attributes")}
        if values.get("gen_ai.operation.name") != "execute_tool":
            draft.notes["spans that are not tool calls"] += 1
            continue
        try:
            started = int(span["startTimeUnixNano"])
        except (KeyError, TypeError, ValueError):
            started = None
        run = values.get("gen_ai.conversation.id") or span.get("traceId") or ""
        calls.append(Call(values.get("gen_ai.tool.name"),
                          values.get("gen_ai.tool.call.arguments"),
                          values.get("gen_ai.agent.name"), str(run), started))
    # Exporters write spans as they end, so order them by when they started.
    yield from sorted(calls, key=lambda c: (c.time_ns is None, c.time_ns or 0))


def messages(documents: list[Any], draft: Draft) -> Iterator[Call]:
    if len(documents) == 1:
        first = documents[0]
        rows = first.get("messages") if isinstance(first, dict) and "messages" in first else first
        rows = rows if isinstance(rows, list) else [rows]
    else:
        rows = documents
    if not any(isinstance(r, dict) and ("role" in r or "type" in r) for r in rows):
        raise ValueError("no messages found. Expected a list of messages with a 'role'")
    for row in rows:
        if not isinstance(row, dict):
            draft.skipped["message is not an object"] += 1
            continue
        for call in _items(row, "tool_calls"):
            function = call.get("function")
            if isinstance(function, dict):
                yield Call(function.get("name"), function.get("arguments"))
            else:
                draft.skipped["tool call type is not supported"] += 1
        for block in _items(row, "content"):
            if block.get("type") == "tool_use":
                yield Call(block.get("name"), block.get("input"))
        if row.get("type") == "function_call":
            yield Call(row.get("name"), row.get("arguments"))


def mcp(documents: list[Any], draft: Draft) -> Iterator[Call]:
    rows = documents[0] if len(documents) == 1 and isinstance(documents[0], list) else documents
    if not any(isinstance(r, dict) and r.get("jsonrpc") == "2.0" for r in rows):
        raise ValueError("no JSON-RPC messages found. Expected objects with 'jsonrpc': '2.0'")
    for row in rows:
        if not isinstance(row, dict) or row.get("method") != "tools/call":
            draft.notes["messages that are not tool calls"] += 1
            continue
        params = row.get("params")
        if not isinstance(params, dict):
            draft.skipped["tools/call without params"] += 1
            continue
        yield Call(params.get("name"), params.get("arguments", {}))


FORMATS = {"otel": otel, "messages": messages, "mcp": mcp}


def mask(value: Any, keep: list[str], path: str, masked: set[str]) -> Any:
    """Replace every value unless its path was named. Field names are kept."""
    if path and any(fnmatchcase(path, pattern) for pattern in keep):
        return value
    if isinstance(value, dict):
        return {k: mask(v, keep, f"{path}.{k}" if path else k, masked) for k, v in value.items()}
    if isinstance(value, list):
        return [mask(v, keep, f"{path}.{i}", masked) for i, v in enumerate(value)]
    masked.add(path)
    return MASK


def convert(documents: list[Any], source: str, keep: list[str] | None = None,
            context: dict[str, Any] | None = None, agent: str = "imported-agent",
            unique: bool = False) -> Draft:
    """Build draft cases without expected answers. Nothing here can say what was right."""
    draft = Draft()
    runs: dict[str, tuple[str, int | None]] = {}
    steps: Counter[str] = Counter()
    seen = set()
    for call in FORMATS[source](documents, draft):
        if not isinstance(call.tool, str) or not NAME.fullmatch(call.tool):
            draft.skipped["tool name is missing or has unsupported characters"] += 1
            continue
        arguments = call.arguments
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments or "{}", object_pairs_hook=unique_object)
            except ValueError:
                draft.skipped["arguments are not valid JSON"] += 1
                continue
        if arguments is None:
            draft.skipped["arguments were not recorded"] += 1
            continue
        if not isinstance(arguments, dict):
            draft.skipped["arguments are not an object"] += 1
            continue
        clean = mask(arguments, keep or [], "", draft.masked)
        key = json.dumps([call.tool, clean], sort_keys=True)
        if unique and key in seen:
            draft.notes["repeated calls left out"] += 1
            continue
        seen.add(key)
        if call.run not in runs:
            runs[call.run] = f"run-{len(runs) + 1}", call.time_ns
        run, start = runs[call.run]
        steps[run] += 1
        trace: dict[str, Any] = {"id": run, "step": steps[run]}
        if call.time_ns is not None and start is not None:
            trace["at_ms"] = max(0, call.time_ns - start) // 1_000_000
        name = call.agent if isinstance(call.agent, str) and NAME.fullmatch(call.agent) else agent
        draft.cases.append(dict(
            id=f"{run}-step-{steps[run]:03}", agent=name, tool=call.tool, arguments=clean,
            context=dict(context or {}), trace=trace))
    return draft


def summary(draft: Draft, output: Path) -> str:
    lines = [f"{len(draft.cases)} draft cases written to {output}"]
    lines += [f"  skipped {n}: {why}" for why, n in sorted(draft.skipped.items())]
    lines += [f"  ignored {n} {what}" for what, n in sorted(draft.notes.items())]
    if draft.masked:
        names = sorted(draft.masked)
        more = f" and {len(names) - 8} more" if len(names) > 8 else ""
        lines += ["", f"Values replaced with {MASK}: {', '.join(names[:8])}{more}",
                  "  Keep the ones your policy reads with --keep NAME."]
    if not any(c["context"] for c in draft.cases):
        lines += ["", "No context: these traces do not say who asked, or which tenant or role "
                      "applied.", "  Add it to each case, or give one for all with --context."]
    lines += ["", "Read the file before you share or commit it: tool, agent and field names are kept.",
              "Next: compare two policies with grantdiff diff, or add expected, reason and owner",
              "to each case and run grantdiff check."]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="grantdiff import", description="Turn recorded tool calls into draft cases. "
        "No tool is run, and argument values are replaced unless you keep them by name.")
    parser.add_argument("trace", type=Path)
    parser.add_argument("--from", dest="source", required=True, choices=list(FORMATS))
    parser.add_argument("--output", type=Path, required=True, help="new case file (.json)")
    parser.add_argument("--keep", action="append", default=[], metavar="NAME",
                        help="argument to keep, such as amount_cents or customer.* (repeatable)")
    parser.add_argument("--context", type=Path, help="JSON object added to every case")
    parser.add_argument("--agent", default="imported-agent", help="name when the trace has none")
    parser.add_argument("--unique", action="store_true", help="leave out repeated calls")
    args = parser.parse_args(argv)
    try:
        if args.output.suffix.lower() != ".json":
            raise ValueError("--output must end in .json")
        if not NAME.fullmatch(args.agent):
            raise ValueError("--agent must use letters, digits or _ . : / -")
        context = None
        if args.context:
            context = json.loads(args.context.read_text("utf-8-sig"),
                                 object_pairs_hook=unique_object)
            if not isinstance(context, dict):
                raise ValueError(f"{args.context.name}: must hold one JSON object")
        draft = convert(read(args.trace), args.source, args.keep, context, args.agent, args.unique)
        if not draft.cases:
            why = "; ".join(sorted(draft.skipped)) or "it has no tool calls"
            raise ValueError(f"nothing to import from {args.trace.name}: {why}")
        with args.output.open("x", encoding="utf8") as stream:
            json.dump({"schema": 1, "cases": draft.cases}, stream, indent=2)
            stream.write("\n")
        load_cases(args.output, labels=False)
    except FileExistsError:
        parser.error(f"{args.output} already exists, so nothing was written")
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(summary(draft, args.output), end="")
    return 0
