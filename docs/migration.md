# Upgrading

## From 0.5 to 0.6

Existing commands, case files, waivers and action inputs keep working. Things to know:

- **Results can change after quick edits.** 0.5 could score a stale copy of a policy that was edited twice within a second without changing length. 0.6 always reads the source.
- **JSON reports have new fields** (`results`, `gate`, `gate_failures`, `suite`, `evidence`, `partial`). No field was removed, and `format` is unchanged. Update any code that rejects unknown fields.
- **More hidden characters are rejected** in reasons, owners and rules: zero-width spaces, line separators, direction marks and tag characters. Joiners used in Hindi, Persian and emoji are still allowed.
- **Case files may have a `trace` field.** 0.5 rejects files that use it.
- **The website's lab moved** from `site/index.html` to `site/lab.html`.
- **The action has a new `compare-base` input.** It is off by default. Turn it on to catch weakened tests.

To move from `--baseline` to `--base-ref`, delete the saved copy of your old policy and name a branch instead.

## From 0.4 or earlier

Change `import agentshield` to `import grantdiff`. The `agentshield-evals` and `agentshield-ledger` commands still work, and saved runs are upgraded when opened.
