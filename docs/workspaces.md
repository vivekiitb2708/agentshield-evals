# Compare releases across local projects

Use Python 3.10 or later from the repository root. Run this demo once with a fresh project name.

```bash
python -m agentshield.ledger --project support --suite extended add initial examples/legacy.csv
python -m agentshield.ledger --project support --suite extended add corrected examples/guarded.csv
python -m agentshield.ledger --project support --suite extended snapshot > support.json
```

On Windows PowerShell 5.1, replace the final redirection with `| Out-File -Encoding utf8 support.json`. Open [the offline dashboard](AgentShield.html) locally and choose **Open history**. Load support.json. The latest run should show 42 fixes and zero new errors. Select a previous run to inspect it against its predecessor. The first run has no baseline. Repeat with a different project name and switch between snapshots using the project selector.

The initial chart is an illustrative four-run scenario. The lab starts on the Core suite until you select a history bar. Red bars count forbidden approvals, purple bars count false refusals. The scale follows the largest error count in that project. The summary describes the selected history entry. Lab controls allow separate what-if comparisons.

Named projects use separate SQLite files under `~/.agentshield/`. The original default database and explicit `--db` remain supported. Project names accept lowercase letters, digits, underscores and dashes and must begin with a letter or digit. Names organize files within one OS account. They provide no access control. Each run stores a fingerprint of the cases and labels it was scored against, so runs stay available after an upgrade while those cases are unchanged. Runs saved by v0.3 and v0.4 are fingerprinted the first time the ledger is opened.

Each snapshot contains up to 100 most recent matching runs in insertion order, including plaintext run names, timestamps and decisions. Browser imports stay in memory until reload. Keep exports private, outside the public repo. The dashboard recalculates counts from the included decisions. Results depend on the supplied data.

## Independent labeling protocol

1. Agree on the contract, number of reviewers and handling of disputed cases before sharing materials. Generate a fresh folder with `python -m agentshield.review packet`. Add `--suite core` for 78 rows.
2. Provide each reviewer only the contents of `packet/reviewer/` and a copy of [these instructions](reviewer.md). Keep private.json local. Prepare a separate folder per reviewer. Opaque IDs and shuffled rows reduce ordering cues. Public reference labels are still accessible.
3. Save the completed worksheet as returned.csv. Run `python -m agentshield.review packet --score returned.csv > agreement.json`. Preserve each raw response with consent. Resolve ambiguous labels by documenting both interpretations.
4. Report raw agreement and disagreement counts by reviewer. Include dates, prior exposure, exclusions and any adjudications. This measures agreement with authored labels only. No independent study has been completed.
