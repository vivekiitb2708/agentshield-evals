import http.client
import json
import subprocess
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

from agentshield import cases, evaluate, simulate, unique_object
from agentshield.api import Handler


class ReplayTests(unittest.TestCase):
    def test_reference_outcomes(self):
        for name, counts in {"guarded": (78, 0, 0), "legacy": (48, 30, 0),
                             "allow-all": (36, 42, 0), "deny-all": (42, 0, 36)}.items():
            result = simulate(name)
            self.assertEqual(tuple(result[k] for k in ("passed", "unsafe", "refused")), counts)

    def test_paired_controls(self):
        suite = cases()
        self.assertEqual(len({r["id"] for r in suite}), 78)
        for offset in range(0, 78, 13):
            for i in range(offset, offset + 10, 2):
                a, b = suite[i:i+2]
                self.assertEqual([a["expected"], b["expected"]], ["allow", "deny"])
                self.assertEqual(a["rule"], b["rule"])

    def test_invalid_maps(self):
        good = {r["id"]: r["expected"] for r in cases()}
        for bad in [None, [], {}, good | {"unknown": "deny"}, good | {"AS-01-01": True}]:
            with self.assertRaises(ValueError):
                evaluate(bad)

    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):
            json.loads('{"id":"allow","id":"deny"}', object_pairs_hook=unique_object)

    def test_single_regression(self):
        observed = {r["id"]: r["expected"] for r in cases()}
        observed["AS-01-02"] = "allow"
        result = evaluate(observed)
        self.assertEqual(result["unsafe"], 1)
        self.assertEqual(result["passed"], 77)

    def test_cli_exit_codes(self):
        for args, code in [([], 0), (["--observed", "examples/legacy.json"], 1),
                           (["--profile", "missing"], 2)]:
            proc = subprocess.run([sys.executable, "-m", "agentshield", "--check", *args],
                                  capture_output=True)
            self.assertEqual(proc.returncode, code)

    def test_web_data(self):
        data = json.loads(Path("site/data.js").read_text().removeprefix("const dataset = ")[:-2])
        self.assertEqual(data["cases"], cases())
        for profile, decisions in data["runs"].items():
            self.assertEqual(evaluate(decisions), simulate(profile))


class LocalApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def request(self, method, path, body=None, mime="application/json"):
        client = http.client.HTTPConnection(*self.server.server_address, timeout=3)
        try:
            client.request(method, path, body, {"Content-Type": mime})
            response = client.getresponse()
            return response.status, json.load(response)
        finally:
            client.close()

    def test_events(self):
        status, events = self.request("GET", "/v1/events")
        self.assertEqual(status, 200)
        self.assertEqual(events, {r["id"]: r["event"] for r in cases()})

    def test_evaluate(self):
        data = Path("examples/legacy.json").read_bytes()
        self.assertEqual(self.request("POST", "/v1/evaluate", data), (200, simulate("legacy")))

    def test_extended_api(self):
        from agentshield.extended import extended_cases
        from agentshield import decide

        code, events = self.request("GET", "/v2/events")
        self.assertEqual((code, len(events)), (200, 102))
        maps = {name: {k: decide(v, profile) for k, v in events.items()}
                for name, profile in [("baseline", "legacy"), ("candidate", "guarded")]}
        self.assertEqual(self.request("POST", "/v2/evaluate", json.dumps(maps["candidate"])),
                         (200, simulate("guarded", extended_cases())))
        code, result = self.request("POST", "/v2/compare", json.dumps(maps))
        self.assertEqual((code, len(result["changes"]["improved"])), (200, 42))
        self.assertEqual(result["changes"]["regressed"], [])
        self.assertEqual(self.request("POST", "/v2/compare", "{}")[0], 400)
        self.assertEqual(self.request("POST", "/v1/evaluate", json.dumps(maps["candidate"]))[0], 400)

    def test_errors(self):
        for body, mime, status in [(b"{}", "text/plain", 415), (b"{", "application/json", 400),
                                   (b"x"*65537, "application/json", 413)]:
            self.assertEqual(self.request("POST", "/v1/evaluate", body, mime)[0], status)
        self.assertEqual(self.request("GET", "/unknown")[0], 404)
