# Draft cases from recorded tool calls

```bash
grantdiff import trace.json --from otel --output draft.json --keep amount_cents
```

This reads a file, writes a new case file and prints what it left out. It never runs a tool and never opens a connection.

| `--from` | Reads | Not supported |
|---|---|---|
| `otel` | OTLP JSON or JSON Lines, spans with `gen_ai.operation.name` set to `execute_tool` | Vendor-specific attributes, protobuf files |
| `messages` | OpenAI and Anthropic style message lists, one conversation per file | Hosted tools and custom tool types |
| `mcp` | JSON-RPC messages with `tools/call`, in a list or one per line | Server-side context |

Recording tool arguments is opt-in in the [OpenTelemetry conventions](https://github.com/open-telemetry/semantic-conventions/blob/v1.38.0/docs/gen-ai/gen-ai-spans.md#execute-tool-span). Calls without them are skipped and counted, because a guess could hide a real difference.

## Only use traces you are allowed to use

- Every argument value becomes `REDACTED` unless you name it with `--keep`. Patterns such as `customer.*` match nested fields.
- Results, prompts, times of day, and conversation and trace IDs are never copied. Steps are numbered, with time since the first call.
- Tool, agent and field names are kept. Read the file before you commit or share it.

If your policy reads a field that was masked, it may raise an error or decide differently. Keep that field, or replace it with a synthetic value.

## What a trace cannot tell you

- **Who was allowed to do what.** Traces rarely hold the tenant, role or origin your policy needs. Add it to each case, or give one JSON object for all with `--context context.json`.
- **What the right answer was.** Drafts have no `expected` value, and `grantdiff check` refuses them. A call that happened is not proof that it should have.

You can still compare two policies at once:

```bash
grantdiff diff --cases draft.json --old old.py:decide --new new.py:decide --format html --output diff.html
```

The HTML report shows the calls of each run in order. When you add `expected`, `reason` and `owner`, the drafts become normal cases.

Try it with the [synthetic trace](../examples/traces/otel.json):

```bash
grantdiff import examples/traces/otel.json --from otel --keep amount_cents --context examples/traces/context.json --output draft.json
```

It writes three drafts and reports one call that had no recorded arguments.
