"""Loopback demo API. Run with python -m agentshield.api."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import cases, compare, evaluate, unique_object
from .extended import extended_cases


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/v1/events", "/v2/events"):
            suite = cases() if self.path == "/v1/events" else extended_cases()
            return self.reply(200, {c["id"]: c["event"] for c in suite})
        self.reply(404, {"error": "unknown route"})

    def do_POST(self):
        if self.path not in ("/v1/evaluate", "/v2/evaluate", "/v2/compare"):
            return self.reply(404, {"error": "unknown route"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "expected application/json"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 65536:
                return self.reply(413, {"error": "expected 1 to 65536 bytes"})
            observed = json.loads(self.rfile.read(size).decode(),
                                  object_pairs_hook=unique_object)
            if self.path == "/v2/compare":
                if not isinstance(observed, dict) or set(observed) != {"baseline", "candidate"}:
                    raise ValueError("expected two decision maps")
                result = compare(observed["baseline"], observed["candidate"], extended_cases())
            elif self.path == "/v2/evaluate":
                result = evaluate(observed, extended_cases())
            else:
                result = evaluate(observed)
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "invalid JSON or decision map"})
        self.reply(200, result)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
