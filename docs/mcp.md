# Test an MCP server's permissions

An MCP server offers tools. Your permission policy decides which calls go through. grantdiff checks that your cases keep up with the tools, and that the policy gives the expected answers.

## 1. Save the tool list

```bash
grantdiff mcp snapshot --output tools.json -- python server.py
```

This starts the server, asks for its tool list and stops it. It never calls a tool. It **does run the server program**, so use it only on servers you trust. Your environment variables are not passed on, apart from basics such as `PATH`. Add others by name with `--env`.

It speaks the 2026-07-28 protocol and falls back to the older handshake. For a server reached over HTTP, save its `tools/list` response to a file yourself and use that.

Review `tools.json` and commit it. It is your approved version.

## 2. Find gaps

```bash
grantdiff mcp check --tools tools.json --cases cases.json
```

It fails when:

- a tool has no case
- a tool may change data, but no case expects `ask` or `deny`. A tool counts as read-only only if the server says so
- a case that should go through does not fit the tool's input schema. Only top-level required fields, types, listed values and unknown fields are checked
- a case expects `allow` or `ask` for a tool the server does not offer

If your cases name tools as `server.tool`, add `--prefix server.`.

## 3. Notice changed tools

```bash
grantdiff mcp snapshot --output new-tools.json -- python server.py
grantdiff mcp check --tools new-tools.json --approved tools.json --cases cases.json
```

Any added, removed or changed tool fails the check. The report names the fields that changed but not their text, because a changed description could contain instructions aimed at a model. Read the two files, then replace `tools.json` to approve.

Upgrading the server's MCP library can also change how schemas are written. That shows up here too, so pin the library or approve the new list after reading it.

## 4. Check the decisions

```bash
grantdiff check --cases cases.json --policy policy.py:decide
```

For the result to mean anything, the server must call the same policy. The [notes sample](../examples/mcp-notes/server.py) does this, and a test runs all eight cases against both the policy and the live server.

```bash
pip install "mcp==2.4.1"
grantdiff mcp snapshot --output /tmp/tools.json -- python examples/mcp-notes/server.py
grantdiff mcp check --tools /tmp/tools.json --approved examples/mcp-notes/tools.json --cases examples/mcp-notes/cases.json
grantdiff check --cases examples/mcp-notes/cases.json --policy examples/mcp-notes/policy.py:decide
```

## Limits

- Tool annotations are the server's own claims. The [MCP specification](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/tools.mdx) says to treat them as untrusted unless the server is trusted. A server that wrongly claims a tool is read-only only avoids one coverage warning.
- This does not look for malicious descriptions. Use a scanner made for that, such as [Snyk Agent Scan](https://github.com/snyk/agent-scan).
- Resources, prompts, OAuth scopes and HTTP servers are not covered.
