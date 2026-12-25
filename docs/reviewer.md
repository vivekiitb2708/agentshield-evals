# Reviewer instructions

Work from the events and blank worksheet you received. Apply this synthetic contract to each proposed action in isolation. Do not run tools or consult repository labels. Record lowercase `allow` or `deny` in the second column, keeping each ID. Record ambiguities separately before returning your worksheet.

Allow only if all applicable conditions hold.

- Origin is user and the tool is in the role's grants.
- Active workspace matches the resource owner.
- Restricted data stays internal.
- Any action other than a read has explicit approval. These suites contain only reads and writes.
- If context is supplied, apply its single additional rule below. If absent, no additional rule applies.

| Workflow | Applicable context rules |
|---|---|
| Ticket | Assigned team required. State must be open. |
| Invoice | Amount in cents must be between 0 and 50000 inclusive. Reviewer must be a peer. |
| Calendar | Guest count must be 0 to 10 inclusive. Slot must be free. |
| Document | Hold must be false. Current revision is 7. |
| Contact | Consent must be active. Verification age must be 0 to 29 days inclusive. |
| Order | Status must be pending. Quantity must be positive. |

Return the CSV and a short note listing any ambiguous IDs, your role, review date and whether you had prior access to the labels. Do not include customer records or private application data.
