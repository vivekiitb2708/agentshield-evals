"""Run a Python policy in its own process. Started by policies.py, not by users."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import traceback
from pathlib import Path

ANSWERS = ("allow", "ask", "deny")


def failure(exc: BaseException, path: Path) -> str:
    """Name the error and line only. Messages can contain argument values."""
    lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__)
             if Path(f.filename).resolve() == path]
    return type(exc).__name__ + (f" at {path.name} line {lines[-1]}" if lines else "")


def leaked(root: Path, checked: set[str]) -> str | None:
    """Find a module loaded from the current project while replaying an earlier version."""
    for name, module in list(sys.modules.items()):
        if name in checked:
            continue
        checked.add(name)
        source = getattr(module, "__file__", None)
        if not source or name == "__main__":
            continue
        parts = Path(source).resolve()
        if parts.is_relative_to(root) and not {"site-packages", "dist-packages"} & set(parts.parts):
            return name
    return None


def main() -> None:
    path, name = Path(sys.argv[1]).resolve(), sys.argv[2]
    # Set only for an earlier version: the project folder it must not import from.
    current = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    checked = set(sys.modules)
    sys.dont_write_bytecode = True
    # Keep the protocol private: policy prints go to stderr and stdin is empty.
    replies = os.fdopen(os.dup(1), "w", encoding="utf8")
    events = os.fdopen(os.dup(0), "r", encoding="utf8")
    os.dup2(2, 1)
    null = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null, 0)
    sys.path[0] = str(path.parent)

    def reply(**value: object) -> None:
        replies.write(json.dumps(value) + "\n")
        replies.flush()

    try:
        spec = importlib.util.spec_from_file_location(path.stem, path)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[path.stem] = module
        # Compile the file itself. A cached copy can be stale if two edits share a second and a size.
        code = compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
        exec(code, module.__dict__)  # noqa: S102  (running the policy is the point)
        policy = getattr(module, name, None)
        if not callable(policy):
            return reply(fatal=f"{path.name} has no function '{name}'")
        found = leaked(current, checked) if current else None
        if found:
            return reply(fatal=f"the earlier policy imported '{found}' from the current project, "
                               "so the comparison would be wrong. Uninstall the editable copy or "
                               "use a relative PYTHONPATH")
    except BaseException as exc:
        return reply(fatal="cannot load policy: " + failure(exc, path))
    reply(ready=True)
    for line in events:
        try:
            decision = policy(json.loads(line))
            found = leaked(current, checked) if current else None
            if found:
                reply(error=f"the earlier policy imported '{found}' from the current project")
                continue
        except BaseException as exc:
            reply(error="policy raised " + failure(exc, path))
            continue
        if isinstance(decision, str) and decision in ANSWERS:
            # str() on a text enum gives its name, so send our own copy of the value.
            reply(decision=ANSWERS[ANSWERS.index(decision)])
        else:
            reply(error=f"policy returned {type(decision).__name__}, not allow, ask or deny")


if __name__ == "__main__":
    main()
