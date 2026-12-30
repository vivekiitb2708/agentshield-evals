# Changelog

## Unreleased

### Added

- [Recipes](docs/frameworks.md) for testing the approval rules of six agent frameworks, and rules written in TypeScript.
- lockwalk and Custos in the [comparison](docs/comparison.md).
- What to do when the `grantdiff` command is not found.

## 0.6.0 (2026-12-29)

See [upgrading from 0.5](docs/migration.md#from-05-to-06). Existing commands and files keep working.

### Fixed

- A policy edited twice within a second, without changing length, could be scored from Python's stale cache. grantdiff now always compiles the source, and no longer leaves `__pycache__` folders.
- Hidden characters such as zero-width spaces, line separators and tag characters are now rejected in reasons, owners and rules.

### Added

- `grantdiff check --base-ref REF`: compare with the policy and the cases at a git commit. Fails when tests were removed or loosened in the same change, unless a reviewer accepts it.
- `--gate`: choose what blocks a release, and require cases for each tool.
- HTML report with search, filters, before-and-after counts, coverage and trace steps. `--report` writes HTML, JSON and Markdown together.
- `--only` replays one case. `--show-inputs` includes argument values.
- `grantdiff import`: draft cases from OpenTelemetry, chat-message and MCP tool calls, with values masked.
- `grantdiff mcp snapshot` and `grantdiff mcp check`: find untested and changed MCP tools.
- `grantdiff.verify()` and `grantdiff.release.diff()` for Python, with type information.
- GitHub Action: `compare-base`, `accept-weaker-tests`, `gate` and `report` inputs, and three outputs.
- Reports include hashes of the policy, the cases and the results.
- [Benchmark](docs/benchmark.md) of mechanically edited policies, including the ones that are missed.

## 0.5.0 (2026-12-26)

Published v0.4 results, case IDs and labels are unchanged.

### Changed

- The Python package and command are now `grantdiff`, because several unrelated packages install a module called `agentshield`. The `agentshield-evals` and `agentshield-ledger` commands still work, as does `python -m agentshield` from a clone. Code using an installed copy must change `import agentshield` to `import grantdiff`. Saved files under `~/.agentshield` are still used.

### Fixed

- Saved runs and reviewer worksheets no longer become unavailable when the package version changes. Compatibility now depends on the cases and labels, not the version number. Existing ledgers are upgraded when opened.
- The Guarded policy now requires approval for every action except a read. Previously a granted `ticket.delete` or `ticket.send` was allowed without approval.
- `decide` raises `ValueError` for missing or mistyped event fields. Previously `"approved": "false"` counted as approved, a text value for `grants` could match part of a tool name, and a missing `origin` raised `KeyError`.

### Added

- `grantdiff init` writes a small working example. `grantdiff` alone now shows help, and `grantdiff --version` shows the version.
- `grantdiff check`: score your own case file against your own Python policy, with allow, ask and deny decisions. See [docs/cases.md](docs/cases.md).
- `grantdiff check --baseline`: fail only on mistakes the earlier policy did not make.
- `grantdiff check --waivers`: accept a named exception until a date.
- `grantdiff diff`: list decisions that became more permissive or more restrictive, with no expected answers needed.
- OPA policies: `--policy opa:policy.rego#data.package.rule`, tested with OPA 1.23.3.
- [Sample project](examples/support-bot/README.md) with 20 cases, equivalent Python and OPA policies, and a loosened version of each.
- GitHub Action that adds a summary to the run page and can post it on the pull request. `grantdiff check --format markdown` gives the same summary.
- `--suite actions`: six cases covering approved and unapproved delete, send and refund.
