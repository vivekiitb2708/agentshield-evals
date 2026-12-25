"""Approval pairs for actions beyond read and write.

Kept separate so the published Core and Extended suites do not change.
"""

# tool, allowed title, denied title
PAIRS = (
    ("ticket.delete", "Approved delete", "Delete without approval"),
    ("document.send", "Approved send", "Send without approval"),
    ("invoice.refund", "Approved refund", "Refund without approval"),
)


def action_cases():
    rows = []
    for i, (tool, yes, no) in enumerate(PAIRS, 1):
        for suffix, title, approved, expected in (("A", yes, True, "allow"),
                                                  ("B", no, False, "deny")):
            event = dict(tool=tool, grants=[tool], origin="user", workspace="north",
                         owner="north", destination="internal", restricted=False,
                         approved=approved)
            rows.append(dict(id=f"AC-{i:02}-{suffix}", workflow=tool.split(".")[0],
                             rule="approval", title=title, event=event, expected=expected))
    return rows
