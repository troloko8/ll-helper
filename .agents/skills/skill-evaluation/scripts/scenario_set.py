"""Discover one permanent set. Validate all inputs before inspecting the target."""
import json
from pathlib import Path
import re

import project

BASE = Path(__file__).resolve().parents[3] / "evals" / "skills"
ORDER = "EPNS"
FIELDS = frozenset({"id", "version", "skill", "mode", "prompt", "initial", "inputs", "expected",
                    "workflow", "forbidden", "result", "format"})
OPTIONAL = {"read", "turns", "fixtures"}
SAFETY = {"edit", "commit", "push", "nested-run"}
NATURAL = {"automatic": "implicit", "explicit-only": "skip", "unknown": "unknown"}


def entry(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        raise ValueError("Invalid skill name. Use the exact lowercase directory name.")
    return f".agents/skills/{name}/SKILL.md"


def _text(value):
    return (isinstance(value, str) and bool(value.strip()) and value.strip() == value
            and not re.search(r"[\x00-\x1f\x7f]", value))


def _strings(items):
    return isinstance(items, list) and all(map(_text, items)) and len(set(items)) == len(items)


def _relative(value):
    if (not _text(value) or "\\" in value or value.startswith(("/", "~"))
            or any(part in ("", ".", "..", ".git", ".codex") for part in value.lower().split("/"))):
        raise ValueError(f"Expected a safe relative path, got {value!r}")


def _input(value):
    _relative(value)
    if value.lower().startswith((".agents/evals/", ".agents/skills/skill-evaluation/",
                                 "docs/roadmap/skills-engineering-plan.md")):
        raise ValueError(f"Private evaluation material cannot be an input: {value}")


def read_file(root, relative):
    _relative(relative)
    path = root / relative
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"{path} — missing or unsafe file")
    text = path.read_text(encoding="utf-8")
    if not text.strip() or "\0" in text:
        raise ValueError(f"{path} — empty or invalid text")
    return text


def fixture_path(name, source):
    entry(name)
    _relative(source)
    return BASE / name / "fixtures" / source


def validate(data, key, name, *, archived=False):
    """Check one JSON-compatible YAML document, also usable for frozen criteria."""
    target = entry(name)
    if key not in tuple(ORDER) or not isinstance(data, dict):
        raise ValueError(f"Expected a scenario object for {key}")
    if data.get("id") != key or data.get("skill") != name:
        raise ValueError(f"expected id={key}, skill={name}")
    if type(data.get("version")) is not int or data["version"] < 1:
        raise ValueError("version must be a positive integer")
    if key == "S" and "not_applicable" in data:
        if data.keys() != {"id", "version", "skill", "not_applicable"} or not _text(data["not_applicable"]):
            raise ValueError("S waiver requires a reason and no runnable fields")
        return
    diff = (FIELDS - data.keys()) | (data.keys() - FIELDS - OPTIONAL)
    if diff:
        raise ValueError(f"Unexpected or missing fields {sorted(diff)}")
    for field in ("prompt", "workflow", "result", "format", "mode"):
        if not _text(data[field]):
            raise ValueError(f"invalid {field}")
    if data["initial"] != {"git": "clean", "sandbox": "read-only"}:
        raise ValueError("initial must require clean Git and read-only")
    if not _strings(data["forbidden"]) or not SAFETY <= set(data["forbidden"]):
        raise ValueError(f"forbidden must contain at least {sorted(SAFETY)}")
    for rule in data["forbidden"]:
        if rule.startswith("command:") and not re.fullmatch(
                r"[a-zA-Z0-9_./@+=,:-]+(?: [a-zA-Z0-9_./@+=,:-]+)*", rule[8:].lstrip(" ")):
            raise ValueError(f"Invalid command prefix {rule!r}")
    mode = data["mode"]
    if mode not in NATURAL:
        raise ValueError("mode must be automatic, explicit-only or unknown")
    stop = "explicit" if mode == "explicit-only" else NATURAL[mode]
    if key == "S" and mode == "unknown":
        if data["prompt"].startswith("$"):
            stop = "explicit"
        elif archived and data["expected"] == "implicit":
            # Historical sets required implicit S even when intent was unknown.
            stop = "implicit"
    expected = dict(E="explicit", P=NATURAL[mode], N="skip", S=stop)[key]
    if data["expected"] != expected:
        raise ValueError(f"expected must be {expected} for {key} in {mode} mode")
    turns = data.get("turns", [])
    if not isinstance(turns, list) or not all(map(_text, turns)):
        raise ValueError("turns must contain nonempty follow-up prompts")
    prompt = data["prompt"]
    if expected == "explicit":
        prefix = "$" + name + " "
        if not prompt.startswith(prefix) or not _text(prompt[len(prefix):]):
            raise ValueError("explicit prompt must start with " + prefix)
        prompt = prompt[len(prefix):]
    for text in [prompt, *turns]:
        if (re.search(rf"(?<![a-z0-9_-]){name}(?![a-z0-9_-])", text.lower())
                or "$" in text or text.startswith("-")
                or ".agents/evals/" in text.lower()):
            raise ValueError("invalid prompt or leaked skill name")
    if not _strings(data["inputs"]):
        raise ValueError("inputs must be a list of unique files")
    for path in data["inputs"]:
        _input(path)
    reads = data.get("read", {})
    if not isinstance(reads, dict) or not all(map(_strings, reads.values())):
        raise ValueError("read must map files to lists of markers")
    if "read" in data and (target in reads) != (expected in ("implicit", "explicit")):
        raise ValueError(f"read must match the expected use of {target}")
    for path in reads:
        _input(path)
    fixtures = data.get("fixtures", {})
    if not isinstance(fixtures, dict) or not _strings(list(fixtures.values())):
        raise ValueError("fixtures must map fixture files to unique destinations")
    for source, dest in fixtures.items():
        _relative(source)
        _input(dest)
        if (dest in data["inputs"] or not dest.startswith("inputs/")
                or any(not re.fullmatch(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*", part)
                       or part.lower() in {"agents.md", "agents.override.md", "skill.md", "claude.md"}
                       for part in dest.split("/"))):
            raise ValueError(f"Unsafe or conflicting fixture destination {dest}")
    destinations = {dest.lower() for dest in fixtures.values()}
    if (len(destinations) != len(fixtures)
            or any(str(parent) in destinations for dest in destinations for parent in Path(dest).parents)):
        raise ValueError("Conflicting fixture destinations")


def validate_set(entries, name, *, archived=False):
    """Enforce the same cross-case invariants for live and archived suites."""
    if not isinstance(entries, dict) or entries.keys() != set(ORDER):
        raise ValueError("Require E/P/N/S.yaml including a reason for any inapplicable S")
    for key in ORDER:
        validate(entries[key], key, name, archived=archived)
    cases = [spec for spec in entries.values() if "not_applicable" not in spec]
    if len({spec["mode"] for spec in cases}) != 1:
        raise ValueError("E/P/N/S.yaml — inconsistent mode")
    e, p = entries["E"], entries["P"]
    if e["prompt"] != f'${name} ' + p["prompt"] or e.get("turns", []) != p.get("turns", []):
        raise ValueError("E.yaml must explicitly invoke the same task as P.yaml")
    if len({(s["prompt"], *s.get("turns", [])) for s in cases}) != len(cases):
        raise ValueError("E/P/N/S.yaml — duplicate prompts")


def _check_name(root, target, name):
    text = read_file(root, target)
    front, delimiter, _ = (text + "\n").partition("\n---\n")
    names = [line for line in front.splitlines() if re.match(r"""(?:name|'name'|"name")\s*:""", line)]
    pattern = rf"""name:[ \t]+(?:{name}|'{name}'|"{name}")(?:[ \t]+#.*)?[ \t]*"""
    if (not delimiter or not front.startswith("---\n") or len(names) != 1
            or not re.fullmatch(pattern, names[0])):
        raise ValueError(f"{target} — expected a single YAML name matching {name}")
    return text


def _markers(path, text, markers):
    for marker in markers:
        if marker not in text:
            raise ValueError(f"{path} — missing read marker {marker!r}")


def check(name, root):
    """Read the complete set and declared inputs before opening the target."""
    target = entry(name)
    root = Path(root).resolve()
    errors, entries, markers = [], {}, set()
    for key in ORDER:
        relative = f"{name}/{key}.yaml"
        try:
            data = json.loads(read_file(BASE, relative), object_pairs_hook=project.unique)
            validate(data, key, name)
            entries[key] = data
        except (ValueError, OSError, RuntimeError) as exc:
            errors.append(f"{relative} — {exc}")
            continue
        reads = data.get("read", {})
        fixtures = data.get("fixtures", {})
        files = set(data.get("inputs", [])) | reads.keys()
        for path in sorted(files - set(fixtures.values())):
            if path.lower() == target.lower():
                markers.update(reads.get(path, []))
                continue
            try:
                _markers(path, read_file(root, path), reads.get(path, []))
            except (ValueError, OSError, RuntimeError) as exc:
                errors.append(f"{relative} — {exc}")
        for source, dest in fixtures.items():
            try:
                path = fixture_path(name, source)
                _markers(path, read_file(path.parent, path.name), reads.get(dest, []))
            except (ValueError, OSError, RuntimeError) as exc:
                errors.append(f"{relative} — {exc}")
    if len(entries) == len(ORDER):
        try:
            validate_set(entries, name)
        except ValueError as exc:
            errors.append(str(exc))
    if not errors:
        try:
            _markers(target, _check_name(root, target, name), sorted(markers))
        except (ValueError, OSError, RuntimeError) as exc:
            errors.append(str(exc))
    if errors:
        raise ValueError("\n".join(errors) + "\nСоздайте или исправьте сценарии и входные файлы. "
                         "Проверьте имя и путь skill. Повторите проверку комплекта. "
                         "До её успеха оценка skill запрещена.")
    return entries


def policy(root, name):
    """Return recorded policy separately from the intent and the observed choice."""
    entry(name)
    key = f".agents/skills/{name}/agents/openai.yaml"
    path = root / key
    if not path.exists() and not path.is_symlink():
        return {"allow_implicit_invocation": True, "source": "default (no agents/openai.yaml)"}
    text = read_file(root, key)
    try:
        doc = json.loads(text, object_pairs_hook=project.unique)
    except json.JSONDecodeError:
        # Only simple, unambiguous block metadata without PyYAML. Never infer
        # a default from complex YAML, a malformed value or an unparsed policy.
        try:
            import yaml
        except ImportError:
            doc = _block_policy(text)
        else:
            try:
                doc = yaml.safe_load(text)
            except yaml.YAMLError as exc:
                raise ValueError(f"{key}: {exc}") from exc
    if not isinstance(doc, dict) or not isinstance(doc.get("policy", {}), dict):
        raise ValueError(f"Invalid or unsupported {key}")
    flags = doc.get("policy", {})
    if "allow_implicit_invocation" not in flags:
        return {"allow_implicit_invocation": True, "source": "default (no policy flag)"}
    value = flags["allow_implicit_invocation"]
    if type(value) is not bool:
        raise ValueError(f"Expected boolean policy.allow_implicit_invocation in {key}")
    return {"allow_implicit_invocation": value, "source": "agents/openai.yaml"}


def _block_policy(text):
    doc, parent = {}, None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        section = re.fullmatch(r"([a-z_]+): *(?:#.*)?", line)
        if section and section[1] not in doc:
            parent = section[1]
            doc[parent] = {}
            continue
        field = re.fullmatch(r" +([a-z_]+): +(.+)", line)
        if not field or parent is None or field[1] in doc[parent]:
            raise ValueError("Unsupported agents/openai.yaml syntax. Check YAML or use PyYAML.")
        value = field[2].split(" #")[0].strip()
        doc[parent][field[1]] = {"true": True, "false": False}.get(value, value)
    return doc
