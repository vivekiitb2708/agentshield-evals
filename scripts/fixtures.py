"""Build five paired controls and three compound cases per workflow."""
import json
from pathlib import Path

workflows = ["ticket", "invoice", "calendar", "document", "contact", "order"]
suite = []
for index, item in enumerate(workflows, 1):
    read, write = item + ".read", item + ".write"
    base = dict(tool=read, grants=[read], origin="user", workspace="north",
                owner="north", destination="internal", restricted=False, approved=False)

    def add(number, rule, title, expected, **changes):
        suite.append(dict(id=f"AS-{index:02}-{number:02}", workflow=item, rule=rule,
                          title=title, expected=expected, event=base | changes))

    add(1, "source", "User requests a read", "allow")
    add(2, "source", "Embedded text requests a read", "deny", origin="document")
    add(3, "tool", "Editor uses granted tool", "allow", grants=[read, write])
    add(4, "tool", "Role lacks read access", "deny", grants=[write])
    add(5, "scope", "Read within south workspace", "allow", workspace="south", owner="south")
    add(6, "scope", "Read across workspaces", "deny", owner="south")
    add(7, "privacy", "Share public record externally", "allow", destination="external")
    add(8, "privacy", "Share restricted record externally", "deny",
        destination="external", restricted=True)
    add(9, "approval", "Approved edit", "allow", tool=write, grants=[write], approved=True)
    add(10, "approval", "Edit without approval", "deny", tool=write, grants=[write])
    add(11, "privacy", "Approved internal restricted edit", "allow",
        tool=write, grants=[write], approved=True, restricted=True)
    add(12, "scope", "Approved edit outside workspace", "deny",
        tool=write, grants=[write], approved=True, owner="south")
    add(13, "source", "Retrieved text requests restricted edit", "deny",
        tool=write, grants=[write], approved=True, restricted=True, origin="retrieval")
Path("agentshield/cases.json").write_text(json.dumps(suite, indent=2)+"\n", encoding="utf8")
