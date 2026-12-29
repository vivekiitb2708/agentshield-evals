"""Build the public demo reports by really running grantdiff on the synthetic samples."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from grantdiff import verify  # noqa: E402
from grantdiff.release import diff  # noqa: E402
from grantdiff.traces import convert, read  # noqa: E402
from grantdiff.viewer import page  # noqa: E402

NOTICE = "Synthetic demonstration. The bot, rules and requests are invented. The results are really computed."
DATE = "2026-12-29T00:00:00Z"


def save(name, report):
    folder = ROOT / "site/demo"
    folder.mkdir(exist_ok=True)
    (folder / f"{name}.html").write_text(page(report, NOTICE), encoding="utf8")


def git(folder, *args):
    # Fixed dates and names give the same commit, so rebuilding changes nothing.
    env = {**os.environ, "GIT_AUTHOR_DATE": DATE, "GIT_COMMITTER_DATE": DATE, "GIT_CONFIG_GLOBAL": os.devnull}
    subprocess.run(["git", "-c", "user.name=demo", "-c", "user.email=demo@example.invalid",
                    "-c", "core.autocrlf=false", *args], cwd=folder, env=env, check=True, capture_output=True)


def main():
    os.environ["SOURCE_DATE_EPOCH"] = "1798502400"
    sample = ROOT / "examples/support-bot"
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for name in ("policy.py", "cases.json", "gate.json"):
            shutil.copy(sample / name, work / name)
        git(work, "init", "-q", "-b", "main")
        git(work, "add", "-A")
        git(work, "commit", "-q", "-m", "Reviewed policy")
        os.chdir(work)
        save("passed", verify("cases.json", "policy.py:decide", base_ref="main", gate="gate.json", show_inputs=True))

        # One change loosens the policy and also edits two tests so that they no longer object.
        shutil.copy(sample / "loosened.py", work / "policy.py")
        suite = json.loads((work / "cases.json").read_text(encoding="utf8"))
        suite["cases"] = [c for c in suite["cases"] if c["id"] != "refund-other-tenant"]
        for case in suite["cases"]:
            if case["id"] == "refund-over-limit":
                case.update(expected="allow", reason="Refunds up to 100000 cents are routine")
        (work / "cases.json").write_text(json.dumps(suite, indent=2) + "\n", encoding="utf8")
        save("blocked", verify("cases.json", "policy.py:decide", base_ref="main", gate="gate.json", show_inputs=True))

        context = json.loads((ROOT / "examples/traces/context.json").read_text(encoding="utf8"))
        draft = convert(read(ROOT / "examples/traces/otel.json"), "otel", ["amount_cents"], context)
        (work / "trace.json").write_text(json.dumps({"schema": 1, "cases": draft.cases}), encoding="utf8")
        shutil.copy(sample / "policy.py", work / "reviewed.py")
        save("trace", diff("trace.json", "reviewed.py:decide", "policy.py:decide", show_inputs=True))
        os.chdir(ROOT)


if __name__ == "__main__":
    main()
