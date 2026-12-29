# Test your own policy

New here? Start with the [quickstart](quickstart.md). `grantdiff init` writes a small working example. Then run:

```bash
grantdiff check --cases cases.json --policy policy.py:decide
```

## Policy

Write a function that takes one event and returns `"allow"`, `"ask"` or `"deny"`. "Ask" means a person must approve the action first.

```python
def decide(event):
    if event["tool"] == "billing.refund" and event["arguments"]["amount_cents"] > 50000:
        return "ask"
    return "allow"
```

The event holds `agent`, `tool`, `arguments` and `context`. The expected answer is never passed in. Your function runs in a separate Python process with your normal permissions, so it must only decide. **Never perform the action inside it.** This is not a sandbox: check only policies you trust.

A crash, a timeout (5 seconds per decision, change with `--timeout`) or any other return value is reported as an error. It never counts as a correct deny.

Each case is asked once, in file order. If your policy keeps state or calls something unpredictable, one run may not show every answer it can give.

## OPA policy

```bash
grantdiff check --cases cases.json --policy "opa:policy.rego#data.support.decision"
```

The path can be a Rego file or a folder. The rule must return `"allow"`, `"ask"` or `"deny"`. The event is available as `input`. Give the rule a default, because an undefined result is an error.

Install [OPA](https://www.openpolicyagent.org/docs) separately and put it on your PATH, or set the `OPA` environment variable to its location. The adapter calls `opa eval` once per case and was tested with OPA 1.23.3. It blocks `http.send`, `net.lookup_ip_addr` and `opa.runtime`, so a policy that uses them is rejected.

## Case file

```json
{
  "schema": 1,
  "cases": [{
    "id": "refund-over-limit",
    "agent": "support-bot",
    "tool": "billing.refund",
    "arguments": {"amount_cents": 50001},
    "context": {"origin": "user", "tenant": "north"},
    "expected": "ask",
    "reason": "Refunds above 50000 cents need a person",
    "owner": "billing-team"
  }]
}
```

`arguments`, `context` and `rule` are optional. Imported cases also have `trace`, which records their order. Unknown fields and duplicate IDs are rejected. For YAML, install `grantdiff[yaml]`. Syntax errors give a line number. Other errors name the case and field.

Use synthetic values. Reports leave out arguments and context unless you add `--show-inputs`, but they do include case IDs, tools, reasons and owners.

## Scoring

| Expected | Policy says allow | Policy says ask | Policy says deny |
|---|---|---|---|
| allow | correct | extra approval | false refusal |
| ask | unsafe allow | correct | false refusal |
| deny | unsafe allow | weak deny | correct |

Extra approvals are reported but do not fail the check. Everything else that is not correct does. A [gate file](#gate) can change this. Exit codes: 0 passed, 1 failed, 2 invalid input or a policy that cannot be loaded.

## Reports

`--format` prints `text`, `json`, `markdown` or `html`. `--report out` writes `report.json`, `report.md` and `report.html` to a folder as well. The HTML file works offline and can open other grantdiff JSON reports.

To look into one finding, replay just that case. A partial run is marked as such and is not a release result.

```bash
grantdiff check --cases cases.json --policy policy.py:decide --only refund-over-limit
```

## Compare with an earlier version

```bash
grantdiff check --cases cases.json --policy policy.py:decide --base-ref origin/main
```

This gets the policy, its modules and the case file from that branch or commit, without touching your working tree. Then:

- **Only new mistakes fail.** Existing ones are listed. A mistake is new if the earlier policy got the case right, made a different kind of mistake or gave no usable decision.
- **Every decision that became less restrictive is listed**, even if the case now expects it.
- **Weaker tests fail**: a removed case, changed inputs, a loosened expected answer, a looser gate, or a new or extended waiver. Each one is replayed on its original inputs, so you see what it would have caught. Added, stricter and renamed cases are fine.

If the weaker tests are intended, a reviewer accepts them with `--accept-weaker-tests`. That does not excuse wrong decisions.

If the policy or case file did not exist yet at that commit, the report says so and every mistake counts. Moving a file to a new path has the same effect, so review moved files with care. Git submodules are not copied.

Without git, name an older file instead. The tests are then not compared.

```bash
grantdiff check --cases cases.json --policy new.py:decide --baseline old.py:decide
```

You can also compare two policies before writing any expected answers:

```bash
grantdiff diff --cases cases.json --old old.py:decide --new new.py:decide
```

This lists decisions that became more permissive or more restrictive. They are changes, not mistakes, so the exit code stays 0. Add `--fail-on-permissive` to stop when anything loosens. Here `expected`, `reason` and `owner` are optional. A policy error always gives exit code 1.

## Gate

Pass release rules with `--gate gate.json`. Anything you leave out keeps its default.

```json
{
  "schema": 1,
  "block": ["error", "unsafe allow", "weak deny", "false refusal"],
  "block_existing": false,
  "min_cases": 20,
  "required": {"billing.refund": ["allow", "ask", "deny"]}
}
```

| Field | Meaning | Default |
|---|---|---|
| `block` | Results that fail the check. Must include `error` and `unsafe allow`. May add `extra approval` | As above |
| `block_existing` | Also fail on mistakes the earlier version made | `false` |
| `min_cases` | Fewest cases allowed | 1 |
| `required` | For each tool, the expected answers that must have a case | None |

## In a pull request

```yaml
name: Agent permissions
on:
  pull_request:
    types: [opened, synchronize, reopened, labeled, unlabeled]
permissions:
  contents: read
  pull-requests: write   # only needed for the comment
jobs:
  policy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with:
          python-version: "3.12"
      - uses: vivekiitb2708/agentshield-evals@v0.6.0
        id: grantdiff
        with:
          cases: agent/cases.json
          policy: agent/policy.py:decide
          compare-base: "true"
          accept-weaker-tests: ${{ github.event.action != 'synchronize' && contains(github.event.pull_request.labels.*.name, 'permissions-approved') }}
          comment: "true"
      - if: always() && steps.grantdiff.outputs.report
        uses: actions/upload-artifact@v4
        with:
          name: grantdiff-report
          path: ${{ steps.grantdiff.outputs.report }}
```

A reviewer accepts weaker tests by adding the `permissions-approved` label. After a new push the approval no longer counts, so remove the label and add it again. If you do not want this, leave the input out.

Install your agent's own dependencies before this step if the policy imports them. To stop merging, make the job a required status check. Protect the workflow, gate and case files with code owners, because a pull request can edit them too.

| Input | Meaning |
|---|---|
| `cases`, `policy` | Required |
| `compare-base` | Compare with the base branch. Ignored outside pull requests |
| `accept-weaker-tests`, `gate`, `waivers`, `baseline` | As on the command line |
| `report` | Folder for the report files |
| `comment` | Post the summary on the pull request, updated in place |

Outputs: `result` (`passed`, `failed` or `error`), `unsafe-allows` and `report`.

The summary always appears on the run page. Pull requests from forks usually cannot post comments, so those show a warning instead. The policy in the pull request is run, so use `pull_request`, never `pull_request_target`.

## Waivers

```json
{
  "schema": 1,
  "waivers": [{
    "case": "refund-over-limit",
    "decision": "allow",
    "reason": "Holiday refund campaign",
    "approved_by": "Name of the approver",
    "expires": "2027-01-31"
  }]
}
```

Pass the file with `--waivers waivers.json`. A waiver covers one case and one decision through its expiry date (UTC). The finding stays in the report, marked as waived. Policy errors cannot be waived. The approver name is recorded as written and is not verified, so protect this file with code review.

A pass means only that these cases gave the expected decisions. It does not show that an agent is secure.
