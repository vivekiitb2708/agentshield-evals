# Troubleshooting

| Message or symptom | What to do |
|---|---|
| `grantdiff` is not recognized, or command not found | The install folder is not on your PATH. Use `python -m grantdiff` instead of `grantdiff`, with the same `python` that ran pip |
| `cannot load policy: ModuleNotFoundError` | grantdiff uses the Python it was installed with. Install it in the same environment as your agent |
| `policy raised KeyError at policy.py line 7` | The case lacks a field your policy reads. Error text is left out because it can hold argument values |
| `policy timed out after 5 s` | Raise `--timeout`. A policy that calls a network service will make results change from run to run |
| `git has no commit 'origin/main'` | Fetch it: `git fetch origin main`. In GitHub Actions, use `compare-base` instead, which fetches it for you |
| `the earlier policy imported '…' from the current project` | The project is installed in editable mode, so the old policy would run new code. Install only grantdiff and your dependencies in that job, or put the package next to the policy |
| The earlier policy cannot be loaded | It may need packages that the new version dropped. Compare with a file instead: `--baseline old_policy.py:decide` |
| `tests easier to pass … [needs approval]` | Restore the cases, or have a reviewer accept the change with `--accept-weaker-tests` |
| `'expected' is required` | Imported drafts have no expected answers. Add `expected`, `reason` and `owner`, or use `grantdiff diff` |
| `OPA not found` | Install OPA and put it on your PATH, or set the `OPA` environment variable to its location |
| `OPA result is undefined` | Give the rule a default, such as `default decision := "deny"` |
| YAML dates are rejected | Quote them: `"2027-01-31"` |
| The check fails but the pull request can still be merged | Make the job a required status check in the repository's branch rules |

Exit codes: 0 passed, 1 failed, 2 could not run. Treat 2 as a failure too.

If a message here is wrong or missing, [open an issue](https://github.com/vivekiitb2708/agentshield-evals/issues/new?template=tried-it.yml) without real customer data.
