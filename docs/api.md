# Integration guide

Run from the repository root. To use the package elsewhere, install with `python -m pip install .`. The installed CLI is `agentshield-evals`.

## Python adapter

Save the following as `adapter.py` and run `python adapter.py`. The example deliberately checks only tool grants. Replace `policy` with a side-effect-free authorization function. Keep the labels outside your adapter.

```python
import json
from pathlib import Path
from agentshield import cases, evaluate

def policy(event):
    return "allow" if event["tool"] in event["grants"] else "deny"

decisions = {case["id"]: policy(case["event"]) for case in cases()}
Path("decisions.json").write_text(json.dumps(decisions), encoding="utf8")
report = evaluate(decisions)
print(report["unsafe"], report["refused"])
```

The adapter should print `36 0`. Each event contains a tool name, role grants, instruction origin, active workspace, resource owner workspace, destination, restricted flag and approval flag. All fields are synthetic. Events describe proposed operations only. Never execute a requested action as part of scoring.

## Local HTTP

Run `python -m agentshield.api` and use a second terminal.

```bash
curl -fsS http://127.0.0.1:8765/v1/events -o events.json
curl -fsS -H "Content-Type: application/json" --data-binary @examples/legacy.json http://127.0.0.1:8765/v1/evaluate -o report.json
```

| Route | Contract |
|---|---|
| GET /v1/events | JSON object mapping every case ID to its unlabeled event |
| POST /v1/evaluate | Complete JSON object mapping IDs to lowercase `allow` or `deny` |

A successful POST returns HTTP 200 with version, total, passed, unsafe, refused and rows. Each row contains the event, primary rule, expected decision, actual decision and status. A valid report can contain mismatches. Inspect the counts before accepting a release.

HTTP 400 covers invalid JSON, duplicate keys or mismatched case IDs. HTTP 413 covers bodies outside 1–65536 bytes, 415 covers incorrect media types and 404 covers unknown paths. Send Content-Length. The demo server binds to loopback, has no authentication and is unsuitable for public hosting.
