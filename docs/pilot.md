# Two-build policy review

> This pilot uses the built-in synthetic events of the original lab. To test **your own policy** in CI, start with the [quickstart](quickstart.md) instead.

A small pilot for a product team changing an agent's authorization logic. Choose one policy owner and a reviewer who did not implement the change. Agree on the business rules before reviewing results.

**Deliverables** include a [sample decision review](sample.pdf), machine-readable evidence, a change list and a follow-up replay. The sample deliberately switches from Guarded to Legacy to show 42 new errors. All examples use synthetic decisions.

## Run the sample

From the repository root, install optional PDF support in a virtual environment. Use a fresh private working directory for output and choose unique names per run. The default ledger is a local SQLite file at `~/.agentshield.sqlite3`.

```bash
python -m pip install ".[reports]"
python -m grantdiff.ledger --suite extended add demo-before examples/guarded.csv
python -m grantdiff.ledger --suite extended add demo-after examples/legacy.csv
python -m grantdiff.ledger --suite extended history
python -m grantdiff.ledger --suite extended compare demo-before demo-after --pdf review.pdf > evidence.json
```

History lists UTC times, accuracy percentages, unsafe allows, false refusals and counts of fixes and new errors versus the preceding compatible run. Runs are ordered by insertion. The first entry has null change counts. Runs must share the same suite, cases and labels. The package version can differ. Names are unique across the database. To isolate customers, pass `--db PATH` before the subcommand on every command. Use a new PDF filename for each export. Add `--check` to compare to return exit code 1 for any new error. Invalid input returns 2.

## Use an authorized application

1. Obtain approval for an offline replay and agree on a retention period. Select Core for the original 78 events or Extended for all 102. Review the [rule assumptions](methodology.md) before proceeding. Record any differences and exclude unsuitable pilots from performance claims.
2. Run `python -m grantdiff --suite extended --inputs --output events.json`. Feed only the synthetic event values to each build's side-effect-free authorization function. Never execute the proposed tools. See the [adapter example](api.md).
3. Export the same full set of IDs from each build. The CLI accepts raw JSON decision maps or UTF-8 CSV files up to 64 KiB. The browser accepts simple unquoted CSV with header `id,decision` and lowercase `allow` or `deny`. It clears imports on reload or suite change. Never send prompts, private customer records, credentials or raw logs.
4. Replace the sample names and files above with build IDs and decision files. For Core set `--suite core`. The ledger stores full decision maps and names in plaintext locally. Keep it and all exports outside the public repository. Remove them according to the agreed retention period.
5. Inspect each new unsafe allow and refusal. For unresolved errors, assign an owner and due date. Re-run the fixed build against the original baseline. Have the independent reviewer record disagreements before providing any sign-off.

## Review record

| Item | Fill in during the pilot |
|---|---|
| Product and reviewer | Team, policy owner and independent reviewer |
| Scope | Suite, tool boundaries and applicable rules |
| Reproducibility | Package version, baseline and candidate revisions |
| Acceptance | Agreed thresholds for new errors and remaining errors |
| Findings | Case ID, expected behavior, observed decision, owner and due date |
| Follow-up | Retest revision, remaining disagreements and review date |

This is a proposed service. No customer trial, independent validation or certification is claimed. For a public enquiry, [open a discussion request as a GitHub issue](https://github.com/vivekiitb2708/agentshield-evals/issues/new?title=Offline%20pilot%20enquiry) with only a general use case. Keep all customer evidence private.
