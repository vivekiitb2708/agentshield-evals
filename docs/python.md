# Use it from Python

`verify` does what `grantdiff check` does and returns the report as a dictionary.

```python
from grantdiff import verify

def test_agent_permissions():
    report = verify("agent/cases.json", "agent/policy.py:decide")
    assert not report["failed"], report["findings"]
```

| Argument | Meaning |
|---|---|
| `cases` | Path to the case file |
| `policy` | `"policy.py:function"`, `"opa:policy.rego#data.package.rule"` or a Python function |
| `baseline` | Earlier policy, in the same forms. Only new mistakes fail |
| `base_ref` | Git branch or commit to compare the policy and the tests with. Needs a text policy |
| `accept_weaker_tests` | Allow removed or loosened cases after review |
| `gate`, `waivers` | Paths to the [gate](cases.md#gate) and [waiver](cases.md#waivers) files |
| `only` | List of case IDs, for looking into a finding |
| `timeout` | Seconds per decision, 5 by default |
| `show_inputs` | Include argument and context values in the report |

A policy given as a function runs inside your process: it has no timeout, and a crash that kills Python also ends your test run. Use the text form for release decisions.

Invalid input raises `ValueError` or `OSError`. A policy that crashes on a case does not raise. It is reported as an `error` finding.

To compare two policies without expected answers:

```python
from grantdiff.release import diff

report = diff("agent/cases.json", old="old.py:decide", new="new.py:decide")
looser = [c["id"] for c in report["changes"] if c["change"] == "more permissive"]
```

## Report fields

| Field | Content |
|---|---|
| `format` | `grantdiff-check-1` or `grantdiff-diff-1`. Fields may be added within a format, but not removed or changed |
| `failed` | The release decision |
| `counts` | Number of cases per result |
| `findings` | Every incorrect decision, with severity, explanation, owner and waiver |
| `results` | Every case, with the expected, old and new decision |
| `suite` | How the tests changed since `base_ref`, or `null` |
| `gate`, `gate_failures` | The rules in force, and coverage rules that were not met |
| `evidence` | SHA-256 hashes of the case file and policy, the time, and a hash of the results |

`evidence.results_sha256` is the same on any machine that gets the same decisions for the same cases. It shows that results match. It does not prove who ran them. The policy hash covers the named file or folder, not other modules it imports.
