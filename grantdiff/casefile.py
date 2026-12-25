"""Load and validate a team's own case file."""
import json
import re

from . import unique_object

DECISIONS = ("allow", "ask", "deny")
CASE_FIELDS = {"id", "agent", "tool", "arguments", "context", "expected", "reason", "owner", "rule"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,199}")

# Control codes except tab and newline, and characters that reorder displayed text.
HIDDEN = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def read_document(path):
    """Read JSON, or YAML when the optional dependency is installed."""
    text = path.read_text("utf-8-sig")
    if path.suffix.lower() == ".json":
        try:
            return json.loads(text, object_pairs_hook=unique_object, parse_constant=_constant)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path.name} line {exc.lineno}: {exc.msg}") from None
        except ValueError as exc:
            raise ValueError(f"{path.name}: {exc}") from None
    if path.suffix.lower() not in (".yaml", ".yml"):
        raise ValueError(f"{path.name}: use .json, .yaml or .yml")
    try:
        import yaml
    except ImportError:
        raise ValueError("YAML files need the optional extra: pip install 'grantdiff[yaml]'") from None

    class Loader(yaml.SafeLoader):
        pass

    def mapping(loader, node):
        seen = set()
        for key, _ in node.value:
            if not isinstance(key, yaml.ScalarNode):
                raise ValueError(f"{path.name} line {key.start_mark.line + 1}: "
                                 "keys must be plain text")
            if key.value in seen:
                raise ValueError(f"{path.name} line {key.start_mark.line + 1}: "
                                 f"duplicate key '{key.value}'")
            seen.add(key.value)
        return yaml.SafeLoader.construct_mapping(loader, node, deep=True)

    Loader.add_constructor("tag:yaml.org,2002:map", mapping)
    try:
        return yaml.load(text, Loader)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" line {mark.line + 1}" if mark else ""
        raise ValueError(f"{path.name}{where}: invalid YAML") from None



def check_text(value, where, key):
    """Require readable text. Hidden control codes could forge or hide report lines."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: '{key}' must be non-empty text")
    if HIDDEN.search(value):
        raise ValueError(f"{where}: '{key}' contains hidden control characters")


def _constant(value):
    raise ValueError(f"{value} is not valid JSON")


def load_cases(path, labels=True):
    """Return validated cases. With labels=False, 'expected' may be missing."""
    data = read_document(path)
    if not isinstance(data, dict) or set(data) != {"schema", "cases"}:
        raise ValueError(f"{path.name}: expected exactly 'schema' and 'cases'")
    if type(data["schema"]) is not int or data["schema"] != 1:
        raise ValueError(f"{path.name}: unsupported schema, expected 1")
    if not isinstance(data["cases"], list) or not data["cases"]:
        raise ValueError(f"{path.name}: 'cases' must be a non-empty list")
    seen = set()
    result = []
    for number, case in enumerate(data["cases"], 1):
        where = f"{path.name} case {number}"
        if not isinstance(case, dict):
            raise ValueError(f"{where}: must be an object")
        if isinstance(case.get("id"), str):
            where += f" ({case['id'][:60]!r})"
        unknown = sorted(str(k) for k in set(case) - CASE_FIELDS)
        if unknown:
            raise ValueError(f"{where}: unknown field '{unknown[0]}'")
        for key in ("id", "agent", "tool"):
            if not isinstance(case.get(key), str) or not NAME.fullmatch(case[key]):
                raise ValueError(f"{where}: '{key}' must be a name using letters, digits "
                                 "or _ . : / -")
        if case["id"] in seen:
            raise ValueError(f"{where}: duplicate id")
        seen.add(case["id"])
        for key in ("arguments", "context"):
            value = case.get(key, {})
            if not isinstance(value, dict):
                raise ValueError(f"{where}: '{key}' must be an object")
            try:
                if json.loads(json.dumps(value, allow_nan=False)) != value:
                    raise TypeError
            except (TypeError, ValueError):
                raise ValueError(f"{where}: '{key}' must contain only JSON values "
                                 "(quote dates in YAML)") from None
        if "expected" in case:
            if case["expected"] not in DECISIONS:
                raise ValueError(f"{where}: 'expected' must be allow, ask or deny")
            required = ("reason", "owner")
        elif labels:
            raise ValueError(f"{where}: 'expected' is required")
        else:
            required = ()
        for key in ("reason", "owner", "rule"):
            if key in required or key in case:
                check_text(case.get(key), where, key)
        result.append(dict(case, arguments=case.get("arguments", {}),
                           context=case.get("context", {})))
    return result


def event(case):
    """The policy's view of a case. The expected answer is never included."""
    return {key: case[key] for key in ("agent", "tool", "arguments", "context")}
