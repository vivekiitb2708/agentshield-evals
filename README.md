# grantdiff

**Test your AI agent's permissions before you ship.** grantdiff replays your agent's tool calls against its old and new permission policy. It fails the build when something forbidden becomes allowed, or when a test was made easier in the same change.

[![Replay checks](https://github.com/vivekiitb2708/agentshield-evals/actions/workflows/tests.yml/badge.svg)](https://github.com/vivekiitb2708/agentshield-evals/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-5145dc)
[![Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-147364)](https://github.com/vivekiitb2708/agentshield-evals/blob/main/LICENSE)

![A grantdiff report that says Do not release, with two unsafe allows and two weakened tests](https://raw.githubusercontent.com/vivekiitb2708/agentshield-evals/main/docs/images/report.png)

## Try it

```bash
pip install grantdiff
grantdiff init
grantdiff check --cases permission-tests/cases.json --policy permission-tests/policy.py:decide
```

`init` writes a three-case example that passes. Replace its cases with your agent's tool calls, and call your real permission logic from `decide`. The [quickstart](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/quickstart.md) goes from there to a blocked pull request.

## What it finds

| Result | Meaning | Blocks by default |
|---|---|---|
| Unsafe allow | The action runs without the refusal or approval it needs | Yes, always |
| Weak deny | It should be refused, but a person could approve it | Yes |
| False refusal | Legitimate work is blocked | Yes |
| Extra approval | A person is asked for no reason | No |
| Policy error | A crash, a timeout or an odd answer. Never counted as a deny | Yes, always |
| Weakened test | A case was removed, its inputs changed or its expected answer loosened | Yes, with `--base-ref` |

The last one matters because a pull request can change the policy and its tests together. A normal test run then passes. Compare with the base branch to see it:

```bash
grantdiff check --cases cases.json --policy policy.py:decide --base-ref origin/main
```

## In a pull request

```yaml
- uses: actions/checkout@v5
- uses: actions/setup-python@v6
  with:
    python-version: "3.12"
- uses: vivekiitb2708/agentshield-evals@v0.6.0
  with:
    cases: agent/cases.json
    policy: agent/policy.py:decide
    compare-base: "true"
```

See the [full workflow](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/cases.md#in-a-pull-request), with a report file, a comment and approval by label.

## Works with

- **Policies** in Python or [OPA](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/cases.md#opa-policy). Any framework can use it if you can call its permission check from a function. There are [recipes](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/frameworks.md) for LangChain, OpenAI Agents SDK, Google ADK, Pydantic AI, Claude Agent SDK, CrewAI and rules written in TypeScript.
- **[MCP servers](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/mcp.md)**: find tools with no test, and tool definitions that changed since you approved them.
- **[Recorded traces](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/traces.md)**: turn OpenTelemetry, chat-message or MCP tool calls into draft cases. Values are masked by default and no tool is run.
- **[Python](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/python.md)**: call `verify()` from your own tests.

grantdiff runs on your machine, sends nothing over the network and has no required dependencies.

## Limits

- It checks only the cases you give it. In a [synthetic benchmark](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/benchmark.md) it blocked 39 of 43 unsafe policy edits and missed 4 that no case reached.
- It does not enforce permissions, stop prompt injection, test a live model or certify compliance.
- It runs your policy file with your permissions and no sandbox. See [security boundaries](https://github.com/vivekiitb2708/agentshield-evals/blob/main/SECURITY.md).
- No outside team has validated it yet.

If all your rules are in Cedar, its own [analysis tools](https://github.com/cedar-policy/cedar-spec/tree/main/cedar-lean-cli) can compare every possible request, which is stronger than testing examples. See [how grantdiff compares](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/comparison.md).

## More

[Guide to cases, gates and waivers](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/cases.md) · [Architecture](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/architecture.md) · [Troubleshooting](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/troubleshooting.md) · [Upgrading](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/migration.md) · [Roadmap](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/roadmap.md) · [Contributing](https://github.com/vivekiitb2708/agentshield-evals/blob/main/CONTRIBUTING.md) · [Changelog](https://github.com/vivekiitb2708/agentshield-evals/blob/main/CHANGELOG.md) · [Original synthetic lab](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/lab.md)

**Tried it on a real policy?** [Tell us what happened](https://github.com/vivekiitb2708/agentshield-evals/issues/new?template=tried-it.yml), especially if it was confusing or wrong. Leave out customer data and private rules.

*Formerly AgentShield Evals. The repository address has not changed.* Built by [Vivek Kumar Verma](https://github.com/vivekiitb2708) as an independent AI-assisted engineering project.
