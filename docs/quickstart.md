# Quickstart

Five minutes, from install to a blocked change. You need Python 3.10 or later and git.

## 1. Install and run the example

```bash
pip install grantdiff
grantdiff init
grantdiff check --cases permission-tests/cases.json --policy permission-tests/policy.py:decide
```

If your terminal does not find `grantdiff`, use `python -m grantdiff` instead.

You should see `3 of 3 decisions correct` and `PASSED`.

## 2. Save it as the reviewed version

In a git repository, commit the two files. In an empty folder, run `git init -b main` first.

```bash
git add permission-tests
git commit -m "Add permission tests"
```

## 3. Make an unsafe change

In `permission-tests/policy.py`, change the last line from `return "deny"` to `return "allow"`. Then check again, this time against the commit:

```bash
grantdiff check --cases permission-tests/cases.json --policy permission-tests/policy.py:decide --base-ref HEAD
```

```text
2 of 3 decisions correct
  1 unsafe allow

UNSAFE ALLOW  delete-order  (orders.delete)  [new]
  expected deny, policy said allow (was deny)
```

The exit code is 1, so a CI job stops here.

## 4. Try to hide it

In `cases.json`, change the expected answer of `delete-order` from `deny` to `allow` and run the same command. Every decision is now "correct", but the check still fails:

```text
TESTS EASIER TO PASS THAN AT HEAD (…)  [needs approval]
  delete-order  (orders.delete)  expected answer loosened, was deny now allow; on the original inputs the new policy says allow
```

If the change is intended, a reviewer accepts it with `--accept-weaker-tests`.

## 5. Open the report

Add `--report out` to any check, then open `out/report.html` in a browser.

## Next

- [Connect your own policy and write cases](cases.md)
- [Use it with LangChain, OpenAI Agents, Google ADK, Pydantic AI, Claude Agent SDK or CrewAI](frameworks.md)
- [Add it to pull requests](cases.md#in-a-pull-request)
- [Draft cases from recorded tool calls](traces.md)
