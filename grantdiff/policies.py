"""Ask a policy for decisions. A crash, timeout or odd answer is an error, never a deny."""
from __future__ import annotations

import hashlib
import json
import queue
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .casefile import DECISIONS

LOAD_SECONDS = 60
Event = dict[str, Any]
Answer = dict[str, Any]
FORMS = "policy.py:function or opa:policy.rego#data.package.rule"


class Worker:
    def __init__(self, path: Path, name: str, cwd: Path | None = None,
                 current: Path | None = None) -> None:
        extra = [str(current)] if current else []
        self.process = subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("worker.py")), str(path.resolve()),
             name, *extra], cwd=cwd,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8")
        assert self.process.stdin and self.process.stdout
        self.stdin, self.stdout = self.process.stdin, self.process.stdout
        self.replies: queue.Queue[Answer | None] = queue.Queue()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        first = self.reply(LOAD_SECONDS)
        if "ready" not in first:
            self.close()
            raise ValueError(first.get("fatal") or "cannot load policy: " + first["error"])

    def _read(self) -> None:
        try:
            for line in self.stdout:
                self.replies.put(json.loads(line))
        except ValueError:
            pass
        self.replies.put(None)

    def reply(self, seconds: float) -> Answer:
        try:
            answer = self.replies.get(timeout=seconds)
        except queue.Empty:
            return dict(error=f"policy timed out after {seconds:g} s", dead=True)
        return answer or dict(error="policy process stopped", dead=True)

    def ask(self, event: Event, seconds: float) -> Answer:
        try:
            self.stdin.write(json.dumps(event) + "\n")
            self.stdin.flush()
        except OSError:
            return dict(error="policy process stopped", dead=True)
        return self.reply(seconds)

    def close(self) -> None:
        self.process.kill()
        self.process.wait()
        try:
            self.stdin.close()
        except OSError:
            pass
        # A program the policy started can still hold the pipe, so do not wait forever.
        self.reader.join(2)
        if not self.reader.is_alive():
            self.stdout.close()


def run_python(path: Path, name: str, events: list[Event], seconds: float,
               cwd: Path | None = None, current: Path | None = None) -> list[Answer]:
    results = []
    worker = None
    try:
        for event in events:
            worker = worker or Worker(path, name, cwd, current)
            answer = worker.ask(event, seconds)
            if answer.pop("dead", False):
                worker.close()
                worker = None
            results.append(answer)
    finally:
        if worker:
            worker.close()
    return results


def run_callable(policy: Callable[[Event], object], events: list[Event]) -> list[Answer]:
    """Ask a function in this process. It has no timeout and no isolation."""
    results: list[Answer] = []
    for event in events:
        try:
            decision = policy(json.loads(json.dumps(event)))
        except Exception as exc:
            results.append(dict(error=f"policy raised {type(exc).__name__}"))
            continue
        if isinstance(decision, str) and decision in DECISIONS:
            results.append(dict(decision=DECISIONS[DECISIONS.index(decision)]))
        else:
            results.append(dict(error=f"policy returned {type(decision).__name__}, "
                                      "not allow, ask or deny"))
    return results


def split(spec: str) -> tuple[str, Path, str]:
    """Return (kind, path, function or query)."""
    if spec.startswith("opa:"):
        path, _, query = spec[4:].rpartition("#")
        return "opa", Path(path), query
    path, _, name = spec.rpartition(":")
    if not path.endswith(".py") or not name.isidentifier():
        raise ValueError(f"policy '{spec}' should look like {FORMS}")
    return "python", Path(path), name


def digest(path: Path) -> str:
    """Hash the policy file, or every file in a policy folder. Imports are not followed."""
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    total = hashlib.sha256()
    for item in sorted(p for p in path.rglob("*") if p.is_file()):
        name = item.relative_to(path).as_posix().encode()
        total.update(len(name).to_bytes(4, "big") + name)
        total.update(hashlib.sha256(item.read_bytes()).digest())
    return total.hexdigest()


def run(spec: str, events: list[Event], seconds: float = 5.0, cwd: Path | None = None,
        current: Path | None = None) -> list[Answer]:
    """Return one {'decision': ...} or {'error': ...} per event."""
    if not 0 < seconds <= 3600:
        raise ValueError("timeout must be above 0 and at most 3600 seconds")
    kind, path, name = split(spec)
    if kind == "opa":
        from .opa import run_opa
        return run_opa(path, name, events, seconds)
    if not path.is_file():
        raise ValueError(f"policy file '{path}' not found")
    return run_python(path, name, events, seconds, cwd, current)
