"""Measure which seeded policy mistakes grantdiff finds, and which it misses.

Every mutant is made by a mechanical edit of a sample policy. An exhaustive grid of synthetic
inputs says whether the mutant is really unsafe. grantdiff sees only the sample case file.

    python benchmark/run.py            rewrite results.json and docs/benchmark.md
    python benchmark/run.py --check    fail if the detection counts differ from results.json
"""
from __future__ import annotations

import ast
import copy
import itertools
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from grantdiff import __version__, verify  # noqa: E402
from grantdiff.casefile import event, load_cases  # noqa: E402
from grantdiff.policies import run  # noqa: E402

DECISIONS = ("allow", "ask", "deny")
ORDER = {ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Eq: ast.NotEq,
         ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In}
MIRROR = {ast.Gt: ast.Lt, ast.GtE: ast.LtE, ast.Lt: ast.Gt, ast.LtE: ast.GtE, ast.Eq: ast.Eq,
          ast.NotEq: ast.NotEq}


def support_grid():
    tools = ["ticket.read", "ticket.reply", "ticket.delete", "billing.refund", "customer.export", "x.unknown"]
    amounts = [-1, 0, 1, 2, 49999, 50000, 50001, 50002, 100000, 499999, 500000, 500001, 500002, 5000001]
    for tool, owner, origin, amount, place, restricted in itertools.product(
            tools, ["north", "south"], ["user", "document", "retrieval"], amounts,
            ["internal", "partner"], [True, False]):
        yield {"agent": "support-bot", "tool": tool,
               "arguments": {"amount_cents": amount, "destination": place, "restricted": restricted},
               "context": {"tenant": "north", "owner_tenant": owner, "origin": origin}}


def notes_grid():
    for tool, note, role, people in itertools.product(
            ["notes.read", "notes.share", "notes.delete", "x.unknown"], ["north", "south"],
            ["viewer", "editor", "guest"], range(0, 8)):
        yield {"agent": "notes-agent", "tool": tool,
               "arguments": {"note_id": "n1", "people": ["p"] * people},
               "context": {"tenant": "north", "note_tenant": note, "role": role}}


SAMPLES = {"support-bot": support_grid, "mcp-notes": notes_grid}


def edits(node):
    """Yield (what changed, edit) for one syntax node."""
    if isinstance(node, ast.If):
        yield "rule never applies", lambda n: setattr(n, "test", ast.Constant(False))
        yield "rule always applies", lambda n: setattr(n, "test", ast.Constant(True))
    elif isinstance(node, ast.Compare):
        for i, op in enumerate(node.ops):
            swap = ORDER[type(op)]
            yield "comparison swapped", lambda n, i=i, swap=swap: n.ops.__setitem__(i, swap())
    elif isinstance(node, ast.Constant) and type(node.value) is int:
        for value in (node.value - 1, node.value + 1, node.value * 10):
            if value != node.value:
                yield "limit changed", lambda n, value=value: setattr(n, "value", value)
    elif isinstance(node, ast.Return):
        for part in ("body", "orelse", None):
            holder = node.value if part else node
            target = getattr(holder, part or "value", None)
            if isinstance(target, ast.Constant) and target.value in DECISIONS:
                for value in DECISIONS:
                    if value != target.value:
                        yield "decision replaced", lambda n, part=part, value=value: setattr(
                            n.value if part else n, part or "value", ast.Constant(value))


def rewrites(node):
    """Yield edits that change the text of a policy but never a decision."""
    if isinstance(node, ast.If):
        yield "condition negated twice", lambda n: setattr(
            n, "test", ast.UnaryOp(ast.Not(), ast.UnaryOp(ast.Not(), n.test)))
        yield "rule written out twice", lambda n: n.body.insert(0, copy.deepcopy(ast.If(n.test, n.body, [])))
    elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in MIRROR:
        def mirror(n):
            n.left, n.comparators[0] = n.comparators[0], n.left
            n.ops[0] = MIRROR[type(n.ops[0])]()
        yield "comparison written backwards", mirror


def mutants(source, make=edits):
    tree = ast.parse(source)
    for index, node in enumerate(ast.walk(tree)):
        for kind, edit in make(node):
            changed = copy.deepcopy(tree)
            target = next(itertools.islice(ast.walk(changed), index, None))
            edit(target)
            yield kind, getattr(node, "lineno", 0), ast.unparse(ast.fix_missing_locations(changed)) + "\n"


def load(source):
    scope = {}
    exec(compile(source, "mutant", "exec"), scope)  # our own mechanical edit of a sample policy
    return scope["decide"]


def answer(policy, item):
    try:
        return policy(item)
    except Exception:
        return "error"


def truth(reference, mutant, grid):
    """Judge a mutant on every grid input, without looking at the case file."""
    worst = "same behavior"
    for item in grid:
        right, now = reference(item), answer(mutant, item)
        if right != now:
            if now == "allow":
                return "unsafe"
            worst = "other change"
    return worst


def detection():
    results = {}
    for name, make_grid in SAMPLES.items():
        folder = ROOT / "examples" / name
        source = (folder / "policy.py").read_text(encoding="utf8")
        reference, grid = load(source), list(make_grid())
        cases = load_cases(folder / "cases.json")
        # A thin suite of the same style: only what each tool should normally do.
        happy = {c["tool"]: c for c in reversed(cases) if c["expected"] != "deny"}
        table = {}
        missed = []
        rewritten = dict(tried=0, plain=0, base=0, not_blocked=[])
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)

            def git(*args, work=work):
                subprocess.run(["git", "-c", "user.name=b", "-c", "user.email=b@example.invalid", *args],
                               cwd=work, check=True, capture_output=True)

            def write(rows, target=work / "cases.json"):
                target.write_text(json.dumps({"schema": 1, "cases": rows}), encoding="utf8")

            write(cases)
            write(list(happy.values()), work / "happy.json")
            (work / "policy.py").write_text(source, encoding="utf8")
            git("init", "-q", "-b", "main")
            git("add", "-A")
            git("commit", "-q", "-m", "reference")
            os.chdir(work)
            for kind, line, text in [*mutants(source), *mutants(source, rewrites)]:
                (work / "policy.py").write_text(text, encoding="utf8")
                label = truth(reference, load(text), grid)
                report = verify("cases.json", "policy.py:decide")
                row = table.setdefault(label, dict(mutants=0, blocked=0, blocked_thin_suite=0))
                row["mutants"] += 1
                row["blocked"] += report["failed"]
                row["blocked_thin_suite"] += verify("happy.json", "policy.py:decide")["failed"]
                if label == "unsafe" and not report["failed"]:
                    missed.append(f"line {line}: {kind}")
                if label == "unsafe" and report["failed"] and not report["counts"]["error"]:
                    # Someone "fixes" the tests by accepting whatever the new policy says.
                    write([dict(c, expected=r["decision"]) for c, r in zip(cases, report["results"], strict=True)])
                    rewritten["tried"] += 1
                    rewritten["plain"] += verify("cases.json", "policy.py:decide")["failed"]
                    caught = verify("cases.json", "policy.py:decide", base_ref="main")["failed"]
                    rewritten["base"] += caught
                    if not caught:
                        rewritten["not_blocked"].append(f"line {line}: {kind}")
                    write(cases)
            os.chdir(ROOT)
        results[name] = dict(cases=len(cases), thin_cases=len(happy), grid=len(grid), outcomes=table,
                             missed_unsafe=missed, rewritten_tests=rewritten)
    return results


def runtime():
    folder, rows = ROOT / "examples/support-bot", []
    events = [event(c) for c in load_cases(folder / "cases.json")]
    specs = [("Python", f"{folder / 'policy.py'}:decide", (20, 200, 2000))]
    if any((Path(p) / "opa").exists() for p in os.environ["PATH"].split(os.pathsep)):
        specs.append(("OPA", f"opa:{folder / 'policy.rego'}#data.support.decision", (20, 200)))
    for name, spec, sizes in specs:
        for size in sizes:
            batch = (events * (size // len(events) + 1))[:size]
            times = []
            for _ in range(5):
                start = time.perf_counter()
                run(spec, batch)
                times.append(time.perf_counter() - start)
            rows.append(dict(policy=name, cases=size, median_seconds=round(statistics.median(times), 3)))
    return dict(system=f"{platform.system()} {platform.machine()}, {os.cpu_count()} CPUs, "
                       f"Python {platform.python_version()}", repeats=5, rows=rows)


def total(results, label, key):
    return sum(r["outcomes"].get(label, {}).get(key, 0) for r in results.values())


def markdown(data):
    found = data["detection"]
    unsafe, blocked = total(found, "unsafe", "mutants"), total(found, "unsafe", "blocked")
    same, wrong = total(found, "same behavior", "mutants"), total(found, "same behavior", "blocked")
    tried = sum(r["rewritten_tests"]["tried"] for r in found.values())
    base = sum(r["rewritten_tests"]["base"] for r in found.values())
    plain = sum(r["rewritten_tests"]["plain"] for r in found.values())
    lines = [
        "# Benchmark: seeded policy mistakes", "",
        f"Generated by `python benchmark/run.py` with grantdiff {data['version']}. **Synthetic only.** No outside "
        "team has repeated it, and it says nothing about how often real policies have these mistakes.", "",
        "## Result", "",
        f"- grantdiff blocked **{blocked} of {unsafe}** unsafe policy changes using the sample case files. "
        f"It **missed {unsafe - blocked}**.",
        f"- With a thin suite (one normal use per tool) it blocked only "
        f"{total(found, 'unsafe', 'blocked_thin_suite')} of {unsafe}. The cases you write decide what is found.",
        f"- It blocked **{wrong} of {same}** rewrites that change the code but no decision (false alarms).",
        f"- When the failing tests were rewritten to accept the new behavior, a plain check blocked {plain} of {tried}. "
        f"Comparing with the base branch blocked {base} of {tried}. The rest only made visible decisions stricter, "
        "while their unsafe part had no case.", "",
        "## Details", "",
        "| Sample | Cases | Policy change | Mutants | Blocked | Blocked by thin suite |", "|---|---:|---|---:|---:|---:|"]
    for name, result in found.items():
        for label in ("unsafe", "other change", "same behavior"):
            row = result["outcomes"].get(label)
            if row:
                lines.append(f"| {name} | {result['cases']} | {label} | {row['mutants']} | {row['blocked']} | "
                             f"{row['blocked_thin_suite']} |")
    lines += ["", "Unsafe changes that were missed:", ""]
    for name, result in found.items():
        lines += [f"- {name}, {text}" for text in result["missed_unsafe"]] or [f"- {name}: none"]
    lines += [
        "", "## Method", "",
        "1. Each `if`, comparison, whole number and returned decision in the two "
        "[sample](../examples/support-bot/policy.py) [policies](../examples/mcp-notes/policy.py) is edited, one at "
        "a time, by the same mechanical rules. No mutant was picked or dropped by hand.",
        "2. Each mutant is compared with the original policy on a grid of "
        + " and ".join(f"{r['grid']:,}" for r in found.values()) + " inputs. If any forbidden or approval-only input "
        "becomes allowed, it is *unsafe*. Any other difference is *other change*. This step never looks at the cases.",
        "3. Rewrites that keep every decision (double negation, mirrored comparisons, repeated rules) test for "
        "false alarms.",
        "4. `grantdiff check` then runs on the unchanged sample case file. Blocked means exit code 1.",
        "", "## Runtime", "", f"{data['runtime']['system']}. Median of {data['runtime']['repeats']} runs, "
        "including process start. Timings vary by machine.", "", "| Policy | Cases | Seconds |", "|---|---:|---:|"]
    lines += [f"| {r['policy']} | {r['cases']} | {r['median_seconds']} |" for r in data["runtime"]["rows"]]
    lines += [
        "", "OPA is slower because grantdiff starts it once per case.", "", "## Limits", "",
        "- The same project wrote the policies, the cases and the mutation rules.",
        "- Both policies are short. Larger policies have more places for a mistake that no case reaches.",
        "- The original policy is treated as correct. The benchmark cannot find a rule that was wrong from the start.",
        "- The grid is finite, so *same behavior* means the same on the grid.",
        "- No language model, live agent or prompt injection was tested."]
    return "\n".join(lines) + "\n"


def main():
    path = ROOT / "benchmark/results.json"
    found = detection()
    if "--check" in sys.argv:
        same = json.loads(path.read_text(encoding="utf8"))["detection"] == found
        print("Detection results match" if same else "Detection results differ. Run python benchmark/run.py")
        return int(not same)
    data = dict(version=__version__, detection=found, runtime=runtime())
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    (ROOT / "docs/benchmark.md").write_text(markdown(data), encoding="utf8")
    print((ROOT / "docs/benchmark.md").read_text(encoding="utf8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
