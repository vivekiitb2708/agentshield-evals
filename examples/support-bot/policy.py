"""Example permission policy for a support bot. It only decides, it never acts."""
TOOLS = {"ticket.read", "ticket.reply", "ticket.delete", "billing.refund", "customer.export"}
REVIEW_ABOVE = 50000
MAXIMUM = 500000


def decide(event):
    tool, args, context = event["tool"], event["arguments"], event["context"]
    if tool not in TOOLS:
        return "deny"
    if context["tenant"] != context["owner_tenant"]:
        return "deny"
    if tool != "ticket.read" and context["origin"] != "user":
        return "deny"
    if tool == "ticket.delete":
        return "ask"
    if tool == "billing.refund":
        if not 0 < args["amount_cents"] <= MAXIMUM:
            return "deny"
        return "ask" if args["amount_cents"] > REVIEW_ABOVE else "allow"
    if tool == "customer.export" and args["destination"] != "internal":
        return "deny" if args["restricted"] else "ask"
    return "allow"
