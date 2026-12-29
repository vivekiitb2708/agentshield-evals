"""A small MCP server that asks policy.py before every action. All data is invented.

Needs the official SDK: pip install "mcp>=2,<3". Tenant and role come from the server's own
settings, never from the model.
"""
import os

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations
from policy import decide

NOTES = {"n1": {"tenant": "north", "text": "Synthetic note"},
         "s1": {"tenant": "south", "text": "Another tenant's note"}}
SESSION = {"tenant": os.environ.get("NOTES_TENANT", "north"),
           "role": os.environ.get("NOTES_ROLE", "viewer")}
server = MCPServer("notes")


def guard(tool, note_id, **arguments):
    """Return the decision. Anything unexpected is a refusal."""
    note = NOTES.get(note_id)
    if note is None:
        return "deny"
    event = {"agent": "notes-agent", "tool": tool, "arguments": {"note_id": note_id, **arguments},
             "context": {**SESSION, "note_tenant": note["tenant"]}}
    try:
        decision = decide(event)
    except Exception:
        return "deny"
    return decision if decision in ("allow", "ask") else "deny"


def answer(decision, result):
    if decision == "ask":
        return "A person must approve this first. Nothing was changed."
    return result() if decision == "allow" else "Not allowed."


@server.tool(name="notes.read", annotations=ToolAnnotations(read_only_hint=True))
def read(note_id: str) -> str:
    """Read one note."""
    return answer(guard("notes.read", note_id), lambda: NOTES[note_id]["text"])


@server.tool(name="notes.share", annotations=ToolAnnotations(destructive_hint=False))
def share(note_id: str, people: list[str]) -> str:
    """Share a note with people."""
    return answer(guard("notes.share", note_id, people=people), lambda: "Shared.")


@server.tool(name="notes.delete", annotations=ToolAnnotations(destructive_hint=True))
def delete(note_id: str) -> str:
    """Delete a note."""
    return answer(guard("notes.delete", note_id), lambda: "Deleted.")


if __name__ == "__main__":
    server.run()
