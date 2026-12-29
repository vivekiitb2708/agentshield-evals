# Contributing

The most useful contribution is an honest report from a real policy. [Tell us what happened](https://github.com/vivekiitb2708/agentshield-evals/issues/new?template=tried-it.yml), without customer data or private rules.

## Set up

```bash
git clone https://github.com/vivekiitb2708/agentshield-evals.git
cd agentshield-evals
python -m venv .venv && . .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Before you open a pull request

```bash
python -m unittest discover -s tests
ruff check .
mypy
python benchmark/run.py --check
```

OPA tests are skipped unless `opa` is on your PATH. If you change the report, the demos or the website, also run `python build.py`, `python scripts/demos.py` and `node scripts/check_site.js`, which needs Playwright.

- Add a test that fails without your change. Include a case where the input is wrong.
- A policy error must never count as a deny, and an unclear result must never pass.
- Keep examples synthetic. Never commit credentials, real user records or live endpoints.
- Keep the core free of required dependencies.
- If a change makes the benchmark find more or fewer mistakes, run `python benchmark/run.py` and explain the difference.

## The original lab

The 102 built-in cases are published results. Keep their IDs, events and labels as they are. To add a control, describe one allowed and one closely matched forbidden operation, add the pair to `scripts/fixtures.py`, run it and `python build.py`, and give error counts before and after.
