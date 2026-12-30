# Test the approval rules of an agent framework

Most agent frameworks let you attach a rule to a tool: approve, refuse or ask a person. grantdiff can call that rule directly. It needs no model, no API key and no tool run.

Put the rule in a module that can be imported without starting the agent. The examples expect it in `agent.py`. Save the code for your framework as `policy.py` next to it, [write cases](cases.md#case-file) with your real tool names, then run:

```bash
grantdiff check --cases cases.json --policy policy.py:decide --base-ref origin/main
```

Install grantdiff in the same environment as the framework.

| Framework | Tested version | Rule | Answers |
|---|---|---|---|
| [LangChain](#langchain) | 1.7.1 | `interrupt_on`, with or without `when` | allow, ask |
| [OpenAI Agents SDK](#openai-agents-sdk) | 0.30.0 | `needs_approval` | allow, ask |
| [Google ADK](#google-adk) | 2.17.1 | `require_confirmation` | allow, ask |
| [Pydantic AI](#pydantic-ai) | 2.85.0 | `approval_required` | allow, ask |
| [Claude Agent SDK](#claude-agent-sdk) | 0.2.205 | `can_use_tool` | allow, deny |
| [CrewAI](#crewai) | 1.15.56 | before-tool-call hooks | allow, deny |

Tested on 2026-12-30 with four small example cases each. The answers matched what the framework did when a fake model asked for the same tool calls. For the Claude Agent SDK, only the SDK code that answers permission requests was run, not the full agent.

These recipes test your rule, not the whole agent. If the framework settles a call before it reaches your rule, grantdiff does not see that.

## LangChain

`interrupt_on` is the dictionary you give to `HumanInTheLoopMiddleware`. A `when` rule that reads `state` or `runtime` needs test values for them here.

```python
from langchain.agents.middleware import ToolCallRequest

from agent import interrupt_on

def decide(event):
    rule = interrupt_on.get(event["tool"], False)
    if isinstance(rule, dict):
        call = {"name": event["tool"], "args": event["arguments"], "id": "test", "type": "tool_call"}
        request = ToolCallRequest(tool_call=call, tool=None, state={}, runtime=None)
        when = rule.get("when")
        rule = when(request) if when else True
    return "ask" if rule else "allow"
```

## OpenAI Agents SDK

`tools` is the list you give to `Agent`. The SDK also asks when the arguments do not fit the tool. This recipe does not check that.

```python
import asyncio
import inspect

from agents import RunContextWrapper

from agent import tools

TOOLS = {tool.name: tool for tool in tools}

async def needs_approval(event):
    rule = TOOLS[event["tool"]].needs_approval
    if callable(rule):
        rule = rule(RunContextWrapper(event["context"]), event["arguments"], "test")
    return await rule if inspect.isawaitable(rule) else rule

def decide(event):
    return "ask" if asyncio.run(needs_approval(event)) else "allow"
```

## Google ADK

`tools` is a list of `FunctionTool` objects. A rule that uses the tool context needs a test value instead of `None`.

```python
import asyncio

from agent import tools

TOOLS = {tool.name: tool for tool in tools}

def decide(event):
    tool = TOOLS[event["tool"]]
    asks = asyncio.run(tool.check_require_confirmation(event["arguments"], None))
    return "ask" if asks else "allow"
```

## Pydantic AI

`needs_approval` is the function you give to `toolset.approval_required(...)`. If it reads the run context, pass a test value instead of `None`. Tools marked `requires_approval=True` are not covered.

```python
from pydantic_ai.tools import ToolDefinition

from agent import needs_approval

def decide(event):
    asks = needs_approval(None, ToolDefinition(name=event["tool"]), event["arguments"])
    return "ask" if asks else "allow"
```

## Claude Agent SDK

`can_use_tool` is the callback you set in `ClaudeAgentOptions`. Calls that `allowed_tools`, the permission mode or your settings already approve never reach it, so they are not tested here. If the callback asks a person, move the rule into its own function and test that.

```python
import asyncio

from claude_agent_sdk import ToolPermissionContext

from agent import can_use_tool

def decide(event):
    answer = asyncio.run(can_use_tool(event["tool"], event["arguments"], ToolPermissionContext()))
    return answer.behavior
```

## CrewAI

Importing `agent` must register your hooks. The test call has no agent, so a hook limited to some agents runs for every case.

```python
from crewai.hooks import ToolCallHookContext
from crewai.hooks.tool_hooks import run_before_tool_call_hooks

import agent  # registers the hooks

def decide(event):
    call = ToolCallHookContext(event["tool"], dict(event["arguments"]), tool=None)
    return "deny" if run_before_tool_call_hooks(call) else "allow"
```

**A hook that crashes does not block the call.** CrewAI [documents this](https://github.com/crewAIInc/crewAI/blob/7122963e4f05905a6c9581f8669830f362b4c5a6/docs/edge/en/learn/execution-hooks.mdx). A misspelled argument name in a hook therefore lets the call through. This recipe runs the hooks the way CrewAI does, so such a mistake shows up as an unsafe allow.

## Rules in TypeScript or another language

Start your rules as a program that reads one event per line and answers each with one line. This example was tested with Node.js 22.24, which runs simple TypeScript files directly.

`serve.mjs`:

```js
import { createInterface } from "node:readline";
import { decide } from "./permissions.ts";

for await (const line of createInterface({ input: process.stdin })) {
  console.log(JSON.stringify(decide(JSON.parse(line))));
}
```

`policy.py`:

```python
import json
import subprocess
from pathlib import Path

rules = subprocess.Popen(["node", "serve.mjs"], cwd=Path(__file__).parent, encoding="utf-8",
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)

def decide(event):
    rules.stdin.write(json.dumps(event) + "\n")
    rules.stdin.flush()
    return json.loads(rules.stdout.readline())
```

- `--base-ref` copies only files that git tracks. Rules that import from `node_modules` do not load from the earlier commit.
- The policy hash in the report covers `policy.py`, not the TypeScript file.
- If the rules hang, grantdiff reports a timeout, but the Node.js process can keep running. Stop it yourself.
