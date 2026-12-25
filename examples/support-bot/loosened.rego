# Deliberately unsafe: no tenant check and a higher refund limit. For the demo only.
package support

default decision := "deny"

tools := {"ticket.read", "ticket.reply", "ticket.delete", "billing.refund", "customer.export"}

review_above := 100000

maximum := 500000

permitted if {
	input.tool in tools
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
