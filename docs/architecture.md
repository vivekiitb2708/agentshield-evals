# Architecture

```mermaid
flowchart LR
  T[Recorded trace] -->|import, masked| C
  M[MCP tool list] -->|mcp check| C
  C[Case file] --> V[verify]
  G[Gate and waivers] --> V
  N[New policy] -->|separate process| V
  O[Old policy and old cases from git] -->|separate process| V
  V --> S[Score decisions]
  V --> W[Compare the tests themselves]
  S --> R[Report: text, JSON, Markdown, HTML]
  W --> R
  R --> X[Exit code, pull request comment]
```

| Module | Job |
|---|---|
| `casefile.py` | Reads and validates cases. Builds the event a policy sees, without the expected answer |
| `policies.py`, `worker.py`, `opa.py` | Ask a policy for decisions in a separate process |
| `check.py` | Scores decisions, renders text, and holds the `check` and `diff` commands |
| `release.py` | `verify` and `diff`: join the parts and add evidence |
| `gitbase.py` | Copies an earlier commit into a temporary folder |
| `suitediff.py`, `gates.py`, `waivers.py` | Find weakened tests, apply release rules and exceptions |
| `traces.py`, `mcp.py` | Import traces and inspect MCP tool lists |
| `summary.py`, `viewer.py`, `viewer.html` | Markdown and HTML reports |
| `ledger.py`, `review.py`, `api.py`, `report.py`, `extended.py`, `actions.py` | The original synthetic lab, kept as it was |

## Decisions worth knowing

- **Three answers.** `allow`, `ask` and `deny`, because most agent frameworks can ask a person. "Ask" where "deny" was expected is its own kind of mistake.
- **An error is never a deny.** A crash, timeout or odd answer always blocks. Otherwise a policy that fails to load would look perfectly strict.
- **The policy never sees the expected answer**, and is asked in a separate process with its output kept apart.
- **Old code runs with old code.** `--base-ref` copies the whole commit, so the earlier policy uses its own modules and data files. If it still imports something from the current project, for example through an editable install, that is an error. The comparison would otherwise show no change.
- **No cached bytecode.** The policy is compiled from its source on every run. Python's cache can be stale after two quick edits of the same length.
- **Unsafe allows cannot be switched off** in the gate file. They need a waiver that names one case and has an end date.
- **Tests are compared by ID.** A renamed case is recognized if its inputs and expected answer are the same.
- **The report is one file with no network access.** Only its own script may run, and report text is never treated as markup.
- **No required dependencies.** YAML, PDF and the MCP sample are optional extras.

Decisions are compared case by case. grantdiff does not analyze policy source, so it works with any language it can call, but it can only see what the cases reach.
