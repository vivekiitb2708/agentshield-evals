# Security boundaries

## What grantdiff runs

| Command | Runs |
|---|---|
| `check`, `diff` | The policy files you name, with your permissions and **no sandbox** |
| `check --base-ref` | Also the policy from that commit, and git |
| `mcp snapshot` | The MCP server command you give it. It lists tools and never calls one |
| `import`, `mcp check` | Nothing. They only read files |

Use them only on code you trust. A malicious policy could do anything you can, including faking its own results. The OPA adapter blocks network and environment built-ins.

## In pull requests

- Run the check with `pull_request`, never `pull_request_target`, because it runs code from the pull request.
- The action removes the GitHub token from the environment before the policy runs. This prevents accidents, not attacks: hostile code on the same runner could still find it. Give the job only the permissions in the guide, and no other secrets.
- A pull request can also edit the workflow, the gate or the case path. Protect those files with code owners, and make the check required.
- `--accept-weaker-tests`, waivers and the approver's name are not verified. Use a label or review rule that only trusted people can set.

## Sensitive data

- Reports leave out argument and context values unless you use `--show-inputs`. They include case IDs, tools, reasons and owners.
- Policy error messages are reduced to the error type and line number, because they can hold values.
- `import` masks argument values, but keeps tool, agent and field names.
- grantdiff has no telemetry and makes no network requests. The GitHub Action uses the network to install itself, fetch the base branch and post a comment.

## What a pass does not mean

A pass says that these cases got the expected decisions from this policy. It does not show that the agent enforces the policy, that the cases are complete, or that the agent resists attacks. It is not a compliance certificate.

## Report a vulnerability

Use GitHub private vulnerability reporting if it is enabled. Otherwise open a minimal issue asking for a private contact, without technical details.

The demonstration HTTP server in the synthetic lab has no authentication. Keep it on loopback.
