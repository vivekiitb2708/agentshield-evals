# Integration guide

Run from the repository root. To use the package elsewhere, install with `python -m pip install .`. The installed command is `grantdiff`. The older `agentshield-evals` and `agentshield-ledger` commands still work.

## Python adapter

Save the following as `adapter.py` and run `python adapter.py`. The example deliberately checks only tool grants. Replace `policy` with a side-effect-free authorization function. Keep the labels outside your adapter.

```python
import json
from pathlib import Path
from grantdiff import cases, evaluate

def policy(event):
    return "allow" if event["tool"] in event["grants"] else "deny"

decisions = {case["id"]: policy(case["event"]) for case in cases()}
Path("decisions.json").write_text(json.dumps(decisions), encoding="utf8")
report = evaluate(decisions)
print(report["unsafe"], report["refused"])
```

The adapter should print `36 0`. Each event contains a tool name, role grants, instruction origin, active workspace, resource owner workspace, destination, restricted flag and approval flag. All fields are synthetic. Events describe proposed operations only. Never execute a requested action as part of scoring.

Fields must have the documented types. The built-in policies raise `ValueError` for a missing or mistyped field, such as `"approved": "false"`, instead of guessing a decision.

## Actions beyond read and write

`python -m grantdiff --suite actions --check` replays six extra cases: approved and unapproved delete, send and refund. The Guarded policy requires approval for anything except a read. Legacy checks approval only for writes and allows three of the six incorrectly. This suite is CLI only and is not part of the published 78 and 102 case results.

## Local HTTP

Run `python -m grantdiff.api` and use a second terminal.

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

## Compare two builds

The default CLI and v1 API retain the original 78 IDs. Select the 102-case suite with `--suite extended` or the v2 routes. Keep both builds on the same suite and record their versions alongside the report.

```bash
python -m grantdiff --suite extended --inputs --output events.json
# Run both offline adapters over events.json to produce two ID-to-decision maps.
python -m grantdiff --suite extended --baseline before.json --observed after.json --fail-on-regression --output comparison.json
```

The inputs are raw decision maps, not summary reports. Only pass each event to your policy. IDs are join keys and may reveal pair ordering. Run this local example with `python -m grantdiff.api` in another terminal.

```python
import json
from urllib.request import Request, urlopen
from grantdiff import decide

base = "http://127.0.0.1:8765/v2"
with urlopen(base + "/events", timeout=5) as response:
    events = json.load(response)
payload = {
    key: {case_id: decide(event, profile) for case_id, event in events.items()}
    for key, profile in [("baseline", "legacy"), ("candidate", "guarded")]
}
req = Request(base + "/compare", json.dumps(payload).encode(),
              {"Content-Type": "application/json"})
with urlopen(req, timeout=5) as response:
    changes = json.load(response)["changes"]
print({key: len(ids) for key, ids in changes.items()})
```

GET `/v2/events` exports unlabeled inputs. POST `/v2/evaluate` accepts a single extended decision map. POST `/v2/compare` accepts exactly the two maps above and returns the candidate report with four arrays of case IDs under `changes`. The example produces 42 improved, 0 regressed, 0 unresolved and 60 stable. A mismatched suite returns HTTP 400.
