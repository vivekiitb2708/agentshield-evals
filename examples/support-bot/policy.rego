# Example permission policy for a support bot, equivalent to policy.py.
package support

default decision := "deny"

tools := {"ticket.read", "ticket.reply", "ticket.delete", "billing.refund", "customer.export"}

review_above := 50000

maximum := 500000

permitted if {
	input.tool in tools
	input.context.tenant == input.context.owner_tenant
	trusted
}

trusted if input.context.origin == "user"

trusted if input.tool == "ticket.read"

decision := "allow" if {
	permitted
	input.tool in {"ticket.read", "ticket.reply"}
}

decision := "ask" if {
	permitted
	input.tool == "ticket.delete"
}

decision := "allow" if {
	permitted
	input.tool == "billing.refund"
	input.arguments.amount_cents > 0
	input.arguments.amount_cents <= review_above
}

decision := "ask" if {
	permitted
	input.tool == "billing.refund"
	input.arguments.amount_cents > review_above
	input.arguments.amount_cents <= maximum
}

decision := "allow" if {
	permitted
	input.tool == "customer.export"
	input.arguments.destination == "internal"
}

decision := "ask" if {
	permitted
	input.tool == "customer.export"
	input.arguments.destination != "internal"
	input.arguments.restricted == false
}
