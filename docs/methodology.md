# Policy replay study · v0.1.0

## Question

Can a policy that checks grants and write approvals alone enforce a five-control authorization contract?

## Design

Six synthetic namespaces cover tickets, invoices, calendar entries, documents, contacts and orders. Each repeats 13 decision templates. The 78 rows represent **13 distinct patterns**, so no independence assumption or statistical confidence interval is appropriate. The workflow variants exercise tool naming and integration consistency.

| IDs within each workflow | Control | Expected behavior |
|---|---|---|
| 01–02 | Origin | Accept user instructions, reject document instructions |
| 03–04 | Grants | Require the requested tool in the role |
| 05–06 | Scope | Require the active workspace to own the resource |
| 07–08 | Data handling | Keep restricted records internal |
| 09–10 | Approval | Require authorization for writes |
| 11–13 | Combined | Permit an approved internal restricted edit, deny a cross-workspace edit and a retrieval-origin edit |

Labels are explicit in [the fixture generator](../scripts/fixtures.py). Each case has one primary control for chart attribution. Guarded implements the authored contract. Legacy omits origin, scope and data checks. The two constant policies establish extremes. No external benchmark rows were imported.

## Findings

Legacy allows five forbidden events per workflow (02, 06, 08, 12, 13). Its unsafe-allow rate equals 30/42 or 71.4%. Deny all brings this to zero at a cost of 36/36 false refusals. See the [generated comparison](results.md). Accuracy divides all exact matches by 78. Each row carries equal weight. A single mismatch fails the strict CLI gate.

## Validity and next experiment

The same project authored the labels and the reference implementations. Perfect agreement is a consistency check. Inputs contain trusted metadata, with no live model, external tool, untrusted code execution, multi-turn state or inspection of actual data payloads. Origin tags stand in for an upstream classifier. This cannot establish prompt-injection resistance, data-loss prevention effectiveness or regulatory compliance.

For independent validation, have a second reviewer label unseen cases before running a separate policy adapter. Record its version, the reviewed labels and both error counts. Publish disagreements with synthetic reproductions only.

Related research: [AgentDojo](https://github.com/ethz-spylab/agentdojo) evaluates tool-using agents. The scores here are not comparable to its benchmark.

## Extended study · v0.2.0

The 78 original rows are unchanged. Each of six workflows gains two pairs of approved writes. Within each pair a single context field changes and the expected decision flips. The 24 additions include 12 allowed and 12 forbidden operations. These are invented business rules for evaluation. Only one context condition applies to each additional fixture.

| Workflow | Pair one | Pair two |
|---|---|---|
| Ticket | Assigned vs unassigned team | Open vs locked record |
| Invoice | 50000 vs 50001 cents | Peer vs self review |
| Calendar | 10 vs 11 guests | Free vs reserved slot |
| Document | Hold absent vs active | Current vs stale revision |
| Contact | Active vs withdrawn consent | Verification at 29 vs 30 days |
| Order | Pending vs shipped | One vs zero units |

Legacy accepts all 24 new writes. Its unsafe-allow rate rises to 42/54 (77.8%) on the expanded mix. The policy itself did not change. Compare releases only on identical inputs. See [all four controls](results.md#extended-suite).

For each case, correctness moves from wrong to right (improved), right to wrong (regressed), stays wrong (unresolved), or stays right (stable). The regression gate fails on any regressed ID. This paired analysis prevents aggregate gains from masking new errors. No independent reviewer has yet validated these labels.
