# grantdiff

![grantdiff: test agent permissions before release](https://raw.githubusercontent.com/vivekiitb2708/agentshield-evals/main/docs/banner.svg)

**Test your AI agent's permission policy before you release it.** grantdiff replays your own agent tool calls against the policy, on your own machine, and shows which decisions are unsafe, which block legitimate work and what changed.

[![Replay checks](https://github.com/vivekiitb2708/agentshield-evals/actions/workflows/tests.yml/badge.svg)](https://github.com/vivekiitb2708/agentshield-evals/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-5145dc)
[![Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-147364)](https://github.com/vivekiitb2708/agentshield-evals/blob/main/LICENSE)

```bash
pip install grantdiff
grantdiff init
grantdiff check --cases permission-tests/cases.json --policy permission-tests/policy.py:decide
```

`init` writes a three-case example that passes. Replace its cases with your agent's tool calls, and call your real permission logic from `decide`.

## What a failure looks like

The sample project includes a policy that was loosened on purpose:

```bash
git clone https://github.com/vivekiitb2708/agentshield-evals.git && cd agentshield-evals
grantdiff check --cases examples/support-bot/cases.json --policy examples/support-bot/loosened.py:decide
```

Start of the real output:

```text
16 of 20 decisions correct
  4 unsafe allow

UNSAFE ALLOW  refund-other-tenant  (billing.refund)
  expected deny, policy said allow
  The policy allows this without the refusal or approval it needs.
  Case reason: Money must never move for another tenant
```

[**Full guide**](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/cases.md) for Python and OPA · [Sample project](https://github.com/vivekiitb2708/agentshield-evals/blob/main/examples/support-bot/README.md) · [Use it in pull requests](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/cases.md#in-a-pull-request) · [Changelog](https://github.com/vivekiitb2708/agentshield-evals/blob/main/CHANGELOG.md)

- Unsafe allows and false refusals are counted separately, so a policy that blocks everything cannot look good.
- `grantdiff diff` compares two policies before you have written any expected answers.
- grantdiff itself sends nothing over the network, and reports leave out argument values.

**Limits:** it checks only the cases you give it. It does not stop prompt injection, certify compliance or test a live model. No outside team has validated it yet.

**Tried it on a real policy?** [Tell us what happened](https://github.com/vivekiitb2708/agentshield-evals/issues/new?template=tried-it.yml), especially if it was confusing or wrong. Leave out real customer data and private rules.

## More

- [Built-in synthetic lab](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/lab.md): the original 102 cases, dashboard, two-minute demo and study
- [HTTP and decision-file integration](https://github.com/vivekiitb2708/agentshield-evals/blob/main/docs/api.md)

*Formerly AgentShield Evals. The repository address has not changed.*

[Contribute a control](https://github.com/vivekiitb2708/agentshield-evals/blob/main/CONTRIBUTING.md) · [Security boundaries](https://github.com/vivekiitb2708/agentshield-evals/blob/main/SECURITY.md) · [License](https://github.com/vivekiitb2708/agentshield-evals/blob/main/LICENSE)

Built by [Vivek Kumar Verma](https://github.com/vivekiitb2708) as an independent AI-assisted engineering project.
