import json
import subprocess
import sys
from pathlib import Path

from grantdiff.casefile import load_cases
from grantdiff.traces import MASK, convert, read
from tests.test_check import TempCase

OTEL = Path("examples/traces/otel.json")


class TraceTests(TempCase):
    def one(self, document, source, **kw):
        return convert([document], source, **kw)

    def test_otel_order_masking_and_gaps(self):
        draft = convert(read(OTEL), "otel", keep=["amount_cents"])
        self.assertEqual([c["tool"] for c in draft.cases], ["ticket.read", "billing.refund", "ticket.reply"])
        self.assertEqual(draft.cases[1]["arguments"], {"amount_cents": 75000, "note": MASK})
        self.assertEqual(draft.cases[1]["trace"], {"id": "run-1", "step": 2, "at_ms": 1700})
        self.assertEqual(dict(draft.skipped), {"arguments were not recorded": 1})
        text = json.dumps(draft.cases)
        self.assertNotIn("synthetic", text)     # conversation ID and values
        self.assertNotIn("expected", text)

    def test_otlp_typed_arguments(self):
        value = {"kvlistValue": {"values": [{"key": "n", "value": {"intValue": "5"}},
                                            {"key": "l", "value": {"arrayValue": {"values": [{"boolValue": True}]}}}]}}
        attributes = [{"key": "gen_ai.operation.name", "value": {"stringValue": "execute_tool"}},
                      {"key": "gen_ai.tool.name", "value": {"stringValue": "t"}},
                      {"key": "gen_ai.tool.call.arguments", "value": value}]
        doc = {"resourceSpans": [{"scopeSpans": [{"spans": [{"attributes": attributes}]}]}]}
        self.assertEqual(self.one(doc, "otel", keep=["*"]).cases[0]["arguments"], {"n": 5, "l": [True]})

    def test_messages(self):
        rows = [{"role": "user", "content": "hi"},
                {"role": "assistant", "tool_calls": [{"function": {"name": "a", "arguments": '{"x": 1}'}},
                                                     {"function": {"name": "b", "arguments": "{bad"}},
                                                     {"type": "custom"}]},
                {"role": "assistant", "content": [{"type": "text", "text": "s"},
                                                  {"type": "tool_use", "name": "c", "input": {"y": {"z": "s"}}}]},
                {"type": "function_call", "name": "d", "arguments": "{}"}]
        for document in (rows, {"messages": rows}):
            draft = self.one(document, "messages")
            self.assertEqual([c["tool"] for c in draft.cases], ["a", "c", "d"])
            self.assertEqual(draft.cases[1]["arguments"], {"y": {"z": MASK}})
            self.assertEqual(sum(draft.skipped.values()), 2)

    def test_mcp_lines_and_unique(self):
        call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "t", "arguments": {"a": 1}}}
        path = self.write("log.jsonl", "\n".join(json.dumps(m) for m in (
            {"jsonrpc": "2.0", "id": 0, "method": "tools/list"}, call, call,
            {"jsonrpc": "2.0", "method": "tools/call"},
            {**call, "params": {"name": "bad name\x1b[0m", "arguments": {}}})))
        draft = convert(read(path), "mcp", unique=True)
        self.assertEqual(len(draft.cases), 1)
        self.assertEqual(sum(draft.skipped.values()), 2)
        self.assertEqual(draft.notes["repeated calls left out"], 1)

    def test_keep_is_exact(self):
        rows = [{"role": "a", "content": [{"type": "tool_use", "name": "t",
                                           "input": {"id": "s1", "user": {"id": "s2", "n": 1}, "l": ["s3"]}}]}]
        self.assertEqual(self.one(rows, "messages", keep=["user.n", "l.0"]).cases[0]["arguments"],
                         {"id": MASK, "user": {"id": MASK, "n": 1}, "l": ["s3"]})

    def test_wrong_shapes(self):
        for source in ("otel", "messages", "mcp"):
            for document in ({}, [], [1], {"resourceSpans": 1}, "x", None):
                with self.subTest(source=source, document=document), self.assertRaises(ValueError):
                    self.one(document, source)
        for text in ("", "{\n", '{"a":1,"a":2}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                read(self.write("t.json", text))

    def test_cli_drafts_cannot_pass_a_check(self):
        out = self.base / "draft.json"
        command = [sys.executable, "-m", "grantdiff", "import", str(OTEL), "--from", "otel", "--output", str(out)]
        done = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("No context", done.stdout)
        self.assertEqual(len(load_cases(out, labels=False)), 3)
        with self.assertRaisesRegex(ValueError, "'expected' is required"):
            load_cases(out)
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)    # no overwrite
