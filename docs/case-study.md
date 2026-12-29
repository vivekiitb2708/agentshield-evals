# Case study: the change that edits its own tests

*Synthetic. The support bot, its rules and the pull request are invented. The output is real and can be reproduced.*

## The change

A support bot can read and answer tickets, issue refunds and export customer data. Its policy has two rules that matter here: nothing crosses tenants, and refunds above 500 dollars need a person.

A pull request raises the refund limit to 1,000 dollars. It also refactors the policy and loses the tenant check. Two tests fail, so the author, or a coding agent asked to "make the tests pass", edits one and deletes the other.

## What a normal check sees

Two mistakes remain, because the author did not touch every tenant test. If they had, all remaining tests would pass and the change would look clean. In the [benchmark](benchmark.md), rewriting the failing tests hid every one of the unsafe changes from a plain check.

## What grantdiff reports

Compared with the base branch:

| Finding | Why it matters |
|---|---|
| Two unsafe allows: reading and answering another tenant's ticket | The tenant check is gone |
| `refund-over-limit` was loosened from ask to allow | Someone should decide this, not discover it later |
| `refund-other-tenant` was removed, and the new policy would allow it | The deleted test would have failed |
| 19 cases, but the gate needs 20 | The suite shrank |

[Open the full report](../site/demo/blocked.html) (download it, or run `python scripts/demos.py`).

## What the reviewer does

The raised limit was intended. The missing tenant check was not. The author restores the check and the deleted test. The gate still stops on the loosened refund case, until a reviewer accepts it with a label. The record shows which decision changed, from what, to what.

## What this does not show

- The author of the tool wrote this example. It shows how the tool works, not that teams make this mistake or how often.
- If no case had covered tenants, nothing would have been reported. grantdiff missed 4 of 43 unsafe edits in the benchmark for that reason.
- It says nothing about whether the running bot actually asks this policy before it acts.
