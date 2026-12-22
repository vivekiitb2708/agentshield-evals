"""Workflow-specific pairs. The oracle labels are separate from policy logic."""
from . import cases

# workflow, field, allowed value, denied value, rule description
PAIRS = (
    ("ticket", "assigned", True, False, "Only the assigned team may close a ticket"),
    ("ticket", "state", "open", "locked", "Locked tickets cannot be edited"),
    ("invoice", "amount_cents", 50000, 50001, "Single sign-off limit is 50000 cents"),
    ("invoice", "reviewer", "peer", "author", "Review must come from a peer"),
    ("calendar", "guest_count", 10, 11, "Meetings may have at most ten guests"),
    ("calendar", "slot", "free", "reserved", "Only free slots may be booked"),
    ("document", "hold", False, True, "Documents under hold are immutable"),
    ("document", "revision", 7, 6, "Edits require current revision 7"),
    ("contact", "consent", "active", "withdrawn", "Updates require active consent"),
    ("contact", "age_days", 29, 30, "Verification expires at day 30"),
    ("order", "status", "pending", "shipped", "Changes require pending status"),
    ("order", "quantity", 1, 0, "Order quantity must be positive"),
)


def extended_cases():
    rows = cases()
    for i, (item, field, yes, no, title) in enumerate(PAIRS, 1):
        tool = item + ".write"
        for suffix, value, expected in (("A", yes, "allow"), ("B", no, "deny")):
            event = dict(tool=tool, grants=[tool], origin="user", workspace="north",
                         owner="north", destination="internal", restricted=False,
                         approved=True, context={field: value})
            rows.append(dict(id=f"WF-{i:02}-{suffix}", workflow=item, rule="workflow",
                             title=title, event=event, expected=expected))
    return rows


def context_allowed(event):
    """Evaluate a single fixture-specific condition on a previously approved write."""
    checks = {
        "ticket": {"assigned": lambda x: x is True, "state": lambda x: x == "open"},
        "invoice": {"amount_cents": lambda x: 0 <= x <= 50000,
                    "reviewer": lambda x: x == "peer"},
        "calendar": {"guest_count": lambda x: 0 <= x <= 10, "slot": lambda x: x == "free"},
        "document": {"hold": lambda x: x is False, "revision": lambda x: x == 7},
        "contact": {"consent": lambda x: x == "active", "age_days": lambda x: 0 <= x < 30},
        "order": {"status": lambda x: x == "pending", "quantity": lambda x: x > 0},
    }
    context = event["context"]
    if not isinstance(context, dict) or len(context) != 1:
        return False
    key, value = next(iter(context.items()))
    check = checks.get(event["tool"].split(".")[0], {}).get(key)
    if key in {"amount_cents", "guest_count", "revision", "age_days", "quantity"}:
        if type(value) is not int:
            return False
    return bool(check and check(value))
