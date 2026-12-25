"""Ask a policy for decisions. A crash, timeout or odd answer is an error, never a deny."""
import json
import queue
import subprocess
import sys
import threading
from pathlib import Path

LOAD_SECONDS = 60


class Worker:
    def __init__(self, path, name):
        self.process = subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("worker.py")), str(path), name],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8")
        self.replies = queue.Queue()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        first = self.reply(LOAD_SECONDS)
        if "ready" not in first:
            self.close()
            raise ValueError(first.get("fatal") or "cannot load policy: " + first["error"])

    def _read(self):
        try:
            for line in self.process.stdout:
                self.replies.put(json.loads(line))
        except ValueError:
            pass
        self.replies.put(None)

    def reply(self, seconds):
        try:
            answer = self.replies.get(timeout=seconds)
        except queue.Empty:
            return dict(error=f"policy timed out after {seconds:g} s", dead=True)
        return answer or dict(error="policy process stopped", dead=True)

    def ask(self, event, seconds):
        try:
            self.process.stdin.write(json.dumps(event) + "\n")
            self.process.stdin.flush()
        except OSError:
            return dict(error="policy process stopped", dead=True)
        return self.reply(seconds)

    def close(self):
        self.process.kill()
        self.process.wait()
        try:
            self.process.stdin.close()
        except OSError:
            pass
        # A program the policy started can still hold the pipe, so do not wait forever.
        self.reader.join(2)
        if not self.reader.is_alive():
            self.process.stdout.close()


def run_python(path, name, events, seconds):
    results = []
    worker = None
    try:
        for event in events:
            worker = worker or Worker(path, name)
            answer = worker.ask(event, seconds)
            if answer.pop("dead", False):
                worker.close()
                worker = None
            results.append(answer)
    finally:
        if worker:
            worker.close()
    return results


def run(spec, events, seconds=5.0):
    """Return one {'decision': ...} or {'error': ...} per event."""
    if not 0 < seconds <= 3600:
        raise ValueError("timeout must be above 0 and at most 3600 seconds")
    if spec.startswith("opa:"):
        from .opa import run_opa
        path, _, query = spec[4:].rpartition("#")
        return run_opa(path, query, events, seconds)
    path, _, name = spec.rpartition(":")
    if not path.endswith(".py") or not name.isidentifier():
        raise ValueError(f"policy '{spec}' should look like policy.py:function "
                         "or opa:policy.rego#data.package.rule")
    if not Path(path).is_file():
        raise ValueError(f"policy file '{path}' not found")
    return run_python(Path(path), name, events, seconds)
