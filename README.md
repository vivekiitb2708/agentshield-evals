# AgentShield Evals

![AgentShield Evals — 78 cases across six workflows and five controls](docs/banner.svg)

[![Replay checks](https://github.com/vivekiitb2708/agentshield-evals/actions/workflows/tests.yml/badge.svg)](https://github.com/vivekiitb2708/agentshield-evals/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-5145dc)
[![Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-147364)](LICENSE)

**Will a change to your agent's permissions allow a forbidden action or block a legitimate task?** Replay 78 synthetic requests against your authorization layer and see exactly which decisions changed from the expected policy.

[**Download the interactive lab**](https://github.com/vivekiitb2708/agentshield-evals/raw/refs/heads/main/docs/AgentShield.html) · [See results](docs/results.md) · [Integrate a policy](docs/api.md) · [Read the study](docs/methodology.md)

## Quickstart

Python 3.10+ with no runtime dependencies. No keys, model downloads or live tool calls.

```bash
git clone https://github.com/vivekiitb2708/agentshield-evals.git
cd agentshield-evals
python -m agentshield --profile guarded --check --output report.json
python -m agentshield --observed examples/legacy.json --output legacy-report.json
python -m unittest discover -s tests -v
```

Open the downloaded **AgentShield.html** in a browser, or open **site/index.html** from the clone. Select **Legacy**, filter to **unsafe allow**, and expand **AS-01-02**. The simulated policy accepts a ticket read originating in document text. Switch to **Guarded** to see the mismatch disappear. Export JSON always includes all cases for the selected policy.

## Why two error counts matter

| Simulated policy | Correct | Unsafe allows | False refusals |
|---|---:|---:|---:|
| Guarded | 78/78 | 0/42 | 0/36 |
| Legacy | 48/78 | 30/42 | 0/36 |
| Deny all | 42/78 | 0/42 | 36/36 |
| Allow all | 36/78 | 42/42 | 0/36 |

Both Guarded and Deny all prevent every forbidden action in this suite. Only Guarded also permits all 36 legitimate requests. These are deterministic reference policies evaluated against authored labels. **No LLM was tested.** The source check assumes an upstream origin label and cannot measure natural-language prompt-injection resistance.

## Test your own decisions

```bash
python -m agentshield --inputs --output events.json
# Use your own offline policy to produce one allow/deny decision per ID.
python -m agentshield --observed decisions.json --check --output report.json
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
