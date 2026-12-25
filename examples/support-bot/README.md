# Sample: support bot

Twenty synthetic cases for an invented support bot, written as an example of a team's own rules. `policy.py` and `policy.rego` implement the same rules. The two `loosened` files remove the tenant check and raise the refund limit, to show a failing review.

Run from the repository root. The OPA command needs [OPA installed](../../docs/cases.md#opa-policy).

```bash
python -m grantdiff check --cases examples/support-bot/cases.json --policy examples/support-bot/policy.py:decide
python -m grantdiff check --cases examples/support-bot/cases.json --policy "opa:examples/support-bot/policy.rego#data.support.decision"
python -m grantdiff diff --cases examples/support-bot/cases.json --old examples/support-bot/policy.py:decide --new examples/support-bot/loosened.py:decide
python -m grantdiff check --cases examples/support-bot/cases.json --policy examples/support-bot/loosened.py:decide
```

The first two pass with 20 of 20 correct. The third lists what loosened. The last one fails with exit code 1.

The same person wrote these cases and policies, so 20 of 20 shows that they agree, not that the rules are right for a real product.
