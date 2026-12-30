# How grantdiff compares

Checked 2026-12-30. **Read** means the project's own documentation or source was read. **Search** means only a search summary was available, so check it yourself before relying on it. Products change quickly. Corrections are welcome.

## Short answer

| You want to | Use |
|---|---|
| See what a live agent did, and score its output | Langfuse, LangSmith, Braintrust, Phoenix or AgentOps |
| Attack an agent through its prompts | promptfoo or another red-team tool |
| Find malicious or changed MCP tools on a machine | Snyk Agent Scan |
| Prove a property of a Cedar policy for every request | Cedar's analysis tools |
| Find agent tools that no permission test covers, or tools that run after a deny | lockwalk |
| Block a pull request that loosens an agent's permissions, for policies in Python or Rego | grantdiff |

## Observability and evaluation platforms

| Product | Relevant features | Gap for permission changes | Source |
|---|---|---|---|
| Langfuse | Traces, experiments, and a GitHub Action that fails a build on a score threshold | Gates compare scores of experiment runs and need a Langfuse server, cloud or self-hosted. We found no built-in idea of allow, ask and deny | [Read](https://github.com/langfuse/langfuse-docs/blob/main/content/docs/evaluation/experiments/experiments-ci-cd.mdx) |
| LangSmith | Trajectory evaluators that match expected tool calls, and an example deployment pipeline with a quality threshold | Tests what the agent chose to do, not what a policy would permit | [Read](https://github.com/langchain-ai/docs/blob/main/src/langsmith/trajectory-evals.mdx), [read](https://github.com/langchain-ai/docs/blob/main/src/langsmith/cicd-pipeline-example.mdx) |
| Braintrust | An action that runs evaluations on a pull request and compares experiments | Needs a Braintrust API key. General scores, not decision direction | [Read](https://github.com/braintrustdata/eval-action) |
| Arize Phoenix | Open-source tracing, sessions, evaluators, datasets and annotations | Looks at agent runs. We found no policy comparison in its README | [Read](https://github.com/Arize-ai/phoenix) |
| AgentOps | Session replay, cost tracking and framework integrations | Its README lists CI checks and regression testing as not built yet | [Read](https://github.com/AgentOps-AI/agentops) |

You can build a permission check on most of these with a custom scorer. grantdiff saves that work and adds the policy-specific parts. It does not replace tracing, and it can [draft cases from OpenTelemetry traces](traces.md).

## Security testing tools

| Tool | Relevant features | Difference | Source |
|---|---|---|---|
| promptfoo | Runs locally and in CI. Assertions on tool use, tool arguments and tool order. Red-team plugins for role and object access | The closest general tool. It tests an agent's behavior, usually with a model in the loop. A custom provider could call a policy directly, but we found no comparison of two policy versions or of changed tests | [Read](https://github.com/promptfoo/promptfoo/blob/main/site/docs/configuration/expected-outputs/deterministic.md), plugins by [search](https://www.promptfoo.dev/docs/red-team/plugins/rbac/) |
| Snyk Agent Scan | Finds risky MCP servers and skills, with a CI mode | Judges the tools, not your authorization rules. Sends tool names and descriptions to Snyk for analysis. Much better than grantdiff at spotting malicious descriptions | [Read](https://github.com/snyk/agent-scan) |
| lockwalk | Tests an agent's permissions against a written spec, for any policy engine you connect. Finds tools without a test, tools that ran after a deny, and unplanned routes between agents | **The closest tool we found**, and broader than grantdiff. Its `diff` compares two reports but does not decide pass or fail, and its example pull request check does not ask the policy engine. grantdiff runs the old and new policy on each pull request and fails on tests loosened with it | [Read](https://github.com/AluminumShark/lockwalk) |
| Custos | Permission layer for agents. `custos audit replay` runs recorded calls against a new Custos policy and counts changed decisions | Only for Custos policies. The replay exits 0 however many decisions changed | [Read](https://github.com/Taki-chiasf/Custos) |
| agent-policy-pack | Small set of Cedar rules for agent tool calls, with tests | A policy to adopt, not a way to compare versions | [Read](https://github.com/bharat-mukheja/agent-policy-pack) |

## Policy engines

| Tool | Relevant features | Difference | Source |
|---|---|---|---|
| OPA | `opa test` runs unit tests for Rego, with coverage | Use it too. Its testing guide does not describe comparing two policy versions, separating unsafe allows from false refusals, or noticing loosened tests | [Read](https://github.com/open-policy-agent/opa/blob/main/docs/docs/policy-testing.md) |
| Cedar analysis | Decides whether one policy set is more or less permissive than another for every possible request | **Stronger than grantdiff** for Cedar, because it does not depend on examples. It cannot read rules written in Python or Rego | [Read](https://github.com/cedar-policy/cedar-spec/tree/main/cedar-lean-cli) |
| AWS PolicyLab | A design for checking Cedar changes before release, with regression checks and gates | Similar goal, for Cedar | [Search](https://builder.aws.com/content/3Jarm21NXl0AsHVg7PpHDLVTsM8/policylab-prove-authorization-changes-before-production) |

## What OWASP asks for

The [OWASP AI Agent Security Cheat Sheet](https://github.com/OWASP/CheatSheetSeries/blob/b6f92c7b16e6ed56c9ea3c337bd9e686e1161042/cheatsheets/AI_Agent_Security_Cheat_Sheet.md) (read at that commit) has a section on release gates. This is how far grantdiff goes. OWASP has not reviewed or endorsed it.

| Recommendation | grantdiff |
|---|---|
| Evaluate the previous and new policy on the same cases, and list every decision that changed and in which direction | Yes: `--base-ref`, `--baseline`, `diff` |
| Watch for tests that are weakened or removed in the same pull request | Yes: `--base-ref` |
| Review every decision that became less restrictive, and block unless it was approved | Partly. All are listed. It blocks when a case still expects the stricter answer or a test was loosened. A decision that was wrongly strict before is listed only |
| Keep expected denials under version control, without live customer data | Yes, as files. Leaving out customer data is up to you |
| Record the hash of the tested policy, and confirm that the running policy matches | First half only |
| Test with the policy file missing or malformed, and check that the agent denies | No. grantdiff never counts an error as a deny, but it does not test your agent's own fallback |
| Run adversarial tests for injection, memory poisoning and tool abuse | No |

## Are the claimed differences real?

| Claim | Holds? |
|---|---|
| Dedicated permission regression workflow | Yes. Decisions have a direction, and tests are compared as well as policies |
| Local first | Yes. No account and no network use by the tool |
| Deterministic | Only as far as your policy is. grantdiff adds no randomness, and a results hash lets you check |
| Independent of frameworks | Partly. Any policy callable from Python, or written in Rego. [Recipes](frameworks.md) cover six frameworks and TypeScript |
| Evidence-based gates | Yes, for the cases given. Hashes are not signatures |
| Quick to add | The sample takes minutes. We have no measurements from outside teams |

We did not find an established open-source tool with exactly this workflow. That is the result of a limited search, not proof that none exists.
