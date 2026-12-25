# Test your own policy

Start with `grantdiff init`, which writes a small working example. Then run:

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

`arguments`, `context` and `rule` are optional. Unknown fields and duplicate IDs are rejected. For YAML, install `grantdiff[yaml]`. Syntax errors give a line number. Other errors name the case and field.

Use synthetic values. Reports leave out arguments and context, but they do include case IDs, reasons and owners.

## Scoring

| Expected | Policy says allow | Policy says ask | Policy says deny |
|---|---|---|---|
| allow | correct | extra approval | false refusal |
| ask | unsafe allow | correct | false refusal |
| deny | unsafe allow | weak deny | correct |

Extra approvals are reported but do not fail the check. Everything else that is not correct does. Exit codes: 0 passed, 1 failed, 2 invalid input or a policy that cannot be loaded.

## Compare with an earlier policy

```bash
grantdiff check --cases cases.json --policy new.py:decide --baseline old.py:decide
```

Only new mistakes fail the check. Existing ones are still listed. A case counts as new if the earlier policy got it right, made a different kind of mistake or gave no usable decision.

You can also compare two policies before writing any expected answers:

```bash
grantdiff diff --cases cases.json --old old.py:decide --new new.py:decide
```

This lists decisions that became more permissive or more restrictive. They are changes, not mistakes, so the exit code stays 0. Add `--fail-on-permissive` to stop when anything loosens. Here `expected`, `reason` and `owner` are optional. A policy error always gives exit code 1.

## In a pull request

```yaml
on: pull_request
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
      - uses: vivekiitb2708/agentshield-evals@main   # pin a release or commit in real use
        with:
          cases: agent/cases.json
          policy: agent/policy.py:decide
          comment: "true"
```

The summary always appears on the run page. The comment is optional and is updated in place. Pull requests from forks usually cannot post comments, so those show a warning instead. The Python policy in the pull request is run, so use `pull_request`, never `pull_request_target`.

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
