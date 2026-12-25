"""Run a Python policy in its own process. Started by policies.py, not by users."""
import importlib.util
import json
import os
import sys
import traceback
from pathlib import Path


ANSWERS = ("allow", "ask", "deny")


def failure(exc, path):
    """Name the error and line only. Messages can contain argument values."""
    lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__)
             if Path(f.filename).resolve() == path]
    return type(exc).__name__ + (f" at {path.name} line {lines[-1]}" if lines else "")


def main():
    path, name = Path(sys.argv[1]).resolve(), sys.argv[2]
    # Keep the protocol private: policy prints go to stderr and stdin is empty.
    replies = os.fdopen(os.dup(1), "w", encoding="utf8")
    events = os.fdopen(os.dup(0), "r", encoding="utf8")
    os.dup2(2, 1)
    null = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null, 0)
    sys.path[0] = str(path.parent)

    def reply(**value):
        replies.write(json.dumps(value) + "\n")
        replies.flush()

    try:
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[path.stem] = module
        spec.loader.exec_module(module)
        policy = getattr(module, name, None)
        if not callable(policy):
            return reply(fatal=f"{path.name} has no function '{name}'")
    except BaseException as exc:
        return reply(fatal="cannot load policy: " + failure(exc, path))
    reply(ready=True)
    for line in events:
        try:
            decision = policy(json.loads(line))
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
