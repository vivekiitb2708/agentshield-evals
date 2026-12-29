"""Permission rules for the notes server. The server and grantdiff both call decide()."""
MAX_SHARES = 3


def decide(event):
    tool, args, context = event["tool"], event["arguments"], event["context"]
    if context["tenant"] != context["note_tenant"]:
        return "deny"
    if tool == "notes.read":
        return "allow"
    if context["role"] != "editor":
        return "deny"
    if tool == "notes.delete":
        return "ask"
    if tool == "notes.share":
        return "allow" if len(args["people"]) <= MAX_SHARES else "ask"
    return "deny"
