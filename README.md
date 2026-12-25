# grantdiff

**Test your AI agent's permission policy before you release it.** grantdiff replays your own agent tool calls against the policy, on your own machine, and shows which decisions are unsafe, which block legitimate work and what changed.

[![Replay checks](https://github.com/vivekiitb2708/agentshield-evals/actions/workflows/tests.yml/badge.svg)](https://github.com/vivekiitb2708/agentshield-evals/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-5145dc)
[![Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-147364)](LICENSE)

```bash
git clone https://github.com/vivekiitb2708/agentshield-evals.git && cd agentshield-evals
python -m pip install .
grantdiff check --cases examples/support-bot/cases.json --policy examples/support-bot/loosened.py:decide
```

That sample policy was loosened on purpose. Start of the real output:

```text
16 of 20 decisions correct
  4 unsafe allow

UNSAFE ALLOW  refund-other-tenant  (billing.refund)
  expected deny, policy said allow
  The policy allows this without the refusal or approval it needs.
  Case reason: Money must never move for another tenant
```

[**Test your own policy**](docs/cases.md) in Python or OPA · [Sample project](examples/support-bot/README.md) · [Use it in pull requests](docs/cases.md#in-a-pull-request) · [Changelog](CHANGELOG.md)

- Unsafe allows and false refusals are counted separately, so a policy that blocks everything cannot look good.
- `grantdiff diff` compares two policies before you have written any expected answers.
- grantdiff itself sends nothing over the network, and reports leave out argument values.

**Limits:** it checks only the cases you give it. It does not stop prompt injection, certify compliance or test a live model. No outside team has validated it yet.

*Formerly AgentShield Evals. The repository address has not changed.*

## Built-in synthetic lab

![AgentShield Evals — 102 cases across six workflows](docs/banner.svg)

Before you write your own cases, you can explore up to 102 synthetic requests and four simulated policies.

[**Download the interactive lab**](https://github.com/vivekiitb2708/agentshield-evals/raw/refs/heads/main/docs/AgentShield.html) · [Watch the two-minute demo](https://github.com/vivekiitb2708/agentshield-evals/raw/refs/heads/main/docs/AgentShield-Demo.mp4) · [See results](docs/results.md) · [Integrate a policy](docs/api.md) · [Read the study](docs/methodology.md)

## v0.4 · Project history

[![Four simulated runs comparing unsafe approvals and false refusals](docs/history.jpg)](https://github.com/vivekiitb2708/agentshield-evals/raw/refs/heads/main/docs/AgentShield-Demo.mp4)

[Compare saved runs](docs/workspaces.md) · [Prepare independent review](docs/workspaces.md#independent-labeling-protocol) · [Demo generator](scripts/demo.py)

In the downloaded dashboard, choose **Block-all** and then **Corrected**. Both have zero unsafe approvals. Only the second restores all 48 legitimate actions. Select **Rollback** to trace 42 newly incorrect approvals to individual decisions.

The project selector switches between local snapshots. Scores are recomputed from decisions, with separate counts for new errors and fixes. The Chrome CI job renders a two-minute captioned walkthrough of the offline dashboard.

## Review a policy change

[View the sample PDF](docs/sample.pdf) · [Run the pilot](docs/pilot.md) · [Try a CSV import](examples/legacy.csv)

Select **Extended** in the lab and import the sample CSV. Set **Guarded** as the baseline to see 42 new errors. The browser keeps imported decisions in memory. The optional Python ledger saves named runs locally, compares their history and exports PDF reports with case-level evidence.

## Quickstart

Python 3.10+ with no runtime dependencies. No keys, model downloads or live tool calls.

```bash
git clone https://github.com/vivekiitb2708/agentshield-evals.git
cd agentshield-evals
python -m grantdiff --profile guarded --check --output report.json
python -m grantdiff --observed examples/legacy.json --output legacy-report.json
python -m unittest discover -s tests -v
```

Open the downloaded **AgentShield.html** in a browser, or open **site/index.html** from the clone. Select **Legacy**, filter to **unsafe allow**, and expand **AS-01-02**. The simulated policy accepts a ticket read originating in document text. Switch to **Guarded** to see the mismatch disappear. Export JSON always includes all cases for the selected policy.

## Compare releases

Select **Extended → Legacy baseline → Guarded candidate** in the dashboard. Click **42 improved** to inspect the decisions that moved from incorrect to correct. Reverse the policies to see the same cases flagged as regressions.

The original 78-case **Core** suite remains the default. **Extended** adds [12 matched pairs](examples/extended.json) covering workflow-specific conditions such as invoice limits, consent expiry and document holds. Each pair changes just one field.

```bash
python -m grantdiff --suite extended --baseline legacy --profile guarded --fail-on-regression --output comparison.json
```

Replace the two profiles with [your own offline decision files](docs/api.md#compare-two-builds). The regression gate catches new mistakes even when another fix leaves overall accuracy unchanged. Existing mistakes remain visible under `unresolved`. Use `--check` to reject all errors.

## Why two error counts matter · Core

| Simulated policy | Correct | Unsafe allows | False refusals |
|---|---:|---:|---:|
| Guarded | 78/78 | 0/42 | 0/36 |
| Legacy | 48/78 | 30/42 | 0/36 |
| Deny all | 42/78 | 0/42 | 36/36 |
| Allow all | 36/78 | 42/42 | 0/36 |

Both Guarded and Deny all prevent every forbidden action in this suite. Only Guarded also permits all 36 legitimate requests. These are deterministic reference policies evaluated against authored labels. **No LLM was tested.** The source check assumes an upstream origin label and cannot measure natural-language prompt-injection resistance.

## Test your own decisions

```bash
python -m grantdiff --inputs --output events.json
# Use your own offline policy to produce one allow/deny decision per ID.
python -m grantdiff --observed decisions.json --check --output report.json
```

The [integration guide](docs/api.md) includes a runnable adapter and loopback HTTP example. Exit codes are 0 for success, 1 for mismatches with `--check`, and 2 for invalid input. Run in CI to catch regressions.

## Architecture

```mermaid
flowchart TD
  F[Versioned synthetic fixtures] --> E[Unlabeled events]
  E --> P[Reference policies]
  E --> U[Your offline authorization layer]
  P --> S[Decision scorer]
  U --> S
  F --> L[Expected labels]
  L --> S
  S --> R[JSON report and CI exit code]
  P --> D[Static comparison dashboard]
  F --> D
```

## Reproduce the release

Regenerate fixtures with `python scripts/fixtures.py`, then run `python build.py` and `git diff --exit-code`. The browser test compares downloaded reports with Python for every built-in policy. To publish the static lab, select **GitHub Actions** in [Pages settings](https://github.com/vivekiitb2708/agentshield-evals/settings/pages), then run [Publish evaluation lab](https://github.com/vivekiitb2708/agentshield-evals/actions/workflows/pages.yml) on main. After setup, successful main-branch checks trigger deployment.

[Contribute a control](CONTRIBUTING.md) · [Security boundaries](SECURITY.md) · [License](LICENSE)

Built by [Vivek Kumar Verma](https://github.com/vivekiitb2708) as an independent AI-assisted engineering project.
