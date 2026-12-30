"""Read-only project inputs, scenario schema and content identity."""
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
RUBRIC = "4"
SUFFIXES = {".md", ".java", ".tsx", ".ts", ".css", ".yaml", ".yml"}
OWNERS = ("AGENTS.md", "backend/AGENTS.md", "frontend/AGENTS.md")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=root)


def unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"Повтор ключа YAML/JSON: {key!r}")
        data[key] = value
    return data


def scenario(path):
    # Restrict YAML 1.2 input to JSON data. No loader tags, aliases or executable fields.
    obj = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    fields = {"id", "version", "title", "prompt", "required", "conditional", "unexpected", "facts", "stop"}

    def strings(items):
        return isinstance(items, list) and all(isinstance(s, str) and s.strip() for s in items)

    if not (isinstance(obj, dict) and set(obj) - {"sections", "alternatives"} == fields and obj["id"] == path.stem
            and re.fullmatch("[A-Z][A-Z_-]*", path.stem)
            and type(obj["version"]) is int and obj["version"] > 0
            and strings([obj[k] for k in ("title", "prompt", "stop")])
            and isinstance(obj["required"], dict) and all(map(strings, obj["required"].values()))
            and all(strings(obj[k]) for k in ("conditional", "unexpected", "facts")) and obj["facts"]):
        raise ValueError(f"Неверная схема {path}")
    paths = list(obj["required"]) + obj["conditional"] + obj["unexpected"]
    if len(set(paths)) != len(paths) or any(not p or p.startswith("/") or ".." in p.split("/") for p in paths):
        raise ValueError(f"Некорректные пути в {path}")
    sections, alternatives = obj.get("sections", {}), obj.get("alternatives", {})
    if (not isinstance(sections, dict) or not isinstance(alternatives, dict)
            or not (sections.keys() | alternatives.keys()) <= obj["required"].keys()
            or not strings(list(sections.values()))
            or any(not re.fullmatch(r"#{1,6} .+", h) for h in sections.values())):
        raise ValueError(f"Некорректные разделы в {path}")
    for group in alternatives.values():
        if not isinstance(group, list) or not group:
            raise ValueError(f"Некорректные альтернативы в {path}")
        for alt in group:
            if (not isinstance(alt, dict) or set(alt) - {"path", "section", "markers"}
                    or not strings([alt.get("path"), alt.get("section", "*")])
                    or ("section" in alt and not re.fullmatch(r"#{1,6} .+", alt["section"]))
                    or alt["path"].startswith("/") or ".." in alt["path"].split("/")
                    or not alt.get("markers") or not strings(alt["markers"])):
                raise ValueError(f"Некорректная альтернатива в {path}")
    return obj


def catalog():
    return {p.stem: scenario(p) for p in sorted((SKILL / "scenarios").glob("*.yaml"))}


def version(case):
    return digest(json.dumps(case, sort_keys=True, ensure_ascii=False).encode())


def source_file(name, *, inputs=()):
    """Private cases affect the fingerprint, never the ordinary source index."""
    if name.startswith(".agents/skills/skill-evaluation/scenarios/"):
        # A selection probe can explicitly supply hash-verified YAML examples.
        return name.endswith(".yaml") and name in inputs
    return Path(name).suffix in SUFFIXES and not name.startswith(
        (".agents/skills/behavioral-evals/scenarios/", ".agents/evals/"))


def snapshot(root, *, inputs=()):
    """Include actual untracked files, index, checkout identity and file modes."""
    sha = git(root, "rev-parse", "HEAD").decode().strip()
    index = digest(git(root, "ls-files", "--stage", "-z"))
    files, sources = {}, {}
    for raw in git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0"):
        if not raw:
            continue
        name = os.fsdecode(raw)
        path = root / name
        if path.is_symlink():
            files[name] = "link:" + os.readlink(path)
        elif path.is_file():
            data = path.read_bytes()
            files[name] = f"{path.stat().st_mode:o}:" + digest(data)
            if source_file(name, inputs=inputs):
                sources[name] = data.decode("utf-8", errors="replace")
        elif not path.exists():
            files[name] = "deleted"
        else:
            raise ValueError(f"Неподдерживаемый тип файла {name}")
    state = dict(sha=sha, index=index, files=files,
                 status=git(root, "status", "--porcelain=v1", "-uall").decode(errors="replace"))
    state["fingerprint"] = digest(json.dumps(state, sort_keys=True).encode())
    return state, sources


def _revision(root, sha):
    if not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError("Требуется полный SHA исторической ревизии")
    data = git(root, "archive", "--format=tar", sha)
    with tarfile.open(fileobj=io.BytesIO(data)) as content:
        for member in content:
            if member.isfile() and source_file(member.name):
                yield member.name, content.extractfile(member).read()


def saved_sources(root, snapshot, instructions):
    """Prefer the run's captured instructions. Only recover other files by verified content."""
    hashes = {p: value.split(":", 1)[1] for p, value in snapshot["files"].items()
              if source_file(p, inputs=instructions) and re.fullmatch(r"[0-7]+:[a-f0-9]{64}", value)}
    result = {p: text for p, text in instructions.items()
              if p in hashes and digest(text.encode()) == hashes[p]}
    for name, raw in _revision(root, snapshot["sha"]):
        if name in hashes and name not in result and digest(raw) == hashes[name]:
            result[name] = raw.decode("utf-8", errors="replace")
    missing = hashes.keys() - result.keys()
    if missing:
        raise ValueError("Не сохранены исходники нужной версии: " + ", ".join(sorted(missing)[:4]))
    return result


def historical_sources(root, sha, tracked):
    hashes = dict(line.split("  ", 1)[::-1] for line in tracked.splitlines())
    sources = {}
    for name, raw in _revision(root, sha):
        if digest(raw) != hashes.get(name):
            raise ValueError(f"Исторический файл отличается: {name}")
        sources[name] = raw.decode("utf-8", errors="replace")
    if not all(name in sources for name in OWNERS):
        raise ValueError("Исходные инструкции исторической ревизии недоступны")
    return sources


def prompt_summary(items, sources):
    text = "\n".join(part["text"] for item in items for part in item.get("content", [])
                     if part.get("type") == "input_text")
    owners = [p for p in OWNERS if sources[p].strip() in text]
    skills = sorted(name.split("/")[2] for name in sources
                    if name.startswith(".agents/skills/") and name.endswith("/SKILL.md")
                    and f"/{name.split('/')[2]}/SKILL.md)" in text)
    project = [line for line in text.splitlines(keepends=True)
               if any(f"/{s}/SKILL.md)" in line for s in skills)
               or line.rstrip().endswith("/.agents/skills" + chr(96))]
    unexpected = [p for p, body in sources.items() if p.startswith(".agents/")
                  and p.endswith(".md") and body.strip() and body.strip() in text]
    return dict(owners=owners, skills=skills, bytes=sum(len(sources[p].encode()) for p in owners)
                + len("".join(project).encode()), unexpected=unexpected,
                read_only="read-only" in text, memory="memory_summary.md" in text,
                delegation_guard="Do not spawn sub-agents" in text)
