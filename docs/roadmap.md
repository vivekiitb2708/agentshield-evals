# Roadmap

Order depends on what people report after trying it. Nothing here is promised.

**Next, if testers ask for it**

- Cedar policies, for teams that mix Cedar with application code
- Rules from agent framework settings, such as allow, ask and deny lists
- TypeScript and JavaScript policies
- Let a policy return the rule that decided, so a finding can point to it
- One OPA process for the whole run, to make large suites faster

**Later**

- Suggest missing boundary cases from past mistakes
- MCP servers over HTTP
- Signed evidence files
- A shared history of releases for teams

**Not planned**

- Enforcing permissions at run time. Policy engines and gateways do that
- Collecting traces or monitoring live agents. Observability tools do that
- Scanning for prompt injection
- Compliance certificates

The best way to influence this is to [report what happened](https://github.com/vivekiitb2708/agentshield-evals/issues/new?template=tried-it.yml) when you tried it on a real policy.
