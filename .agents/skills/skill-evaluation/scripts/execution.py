"""One permanent case per worker. Additional utterances belong to that case's thread."""
from contextlib import contextmanager
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
import time

import evaluate as ev
from evaluate import history, project, sessions, skill_reports
import scenario_set as kit


def _materials(case):
    files = {}
    for source, dest in case.get("fixtures", {}).items():
        path = kit.fixture_path(case["skill"], source)
        files[dest] = kit.read_file(path.parent, path.name)
    return files


def _digests(files):
    return {path: project.digest(body.encode()) for path, body in files.items()}


def hashes(case):
    return _digests(_materials(case))


def _additional(case):
    # The shared source index covers a limited list of extensions. A set may
    # request evidence for another tracked text file, e.g. a script or a CSV.
    return sorted(path for path in case["required"] if not project.source_file(path)
                  and path not in case.get("fixture_hashes", {}))


@contextmanager
def _checkout(root, case, sources, logs, name):
    """Expose only this case's declared public files, never in the original clone."""
    if more := _additional(case):
        extra = {path: kit.read_file(root, path) for path in more}
        history.save(logs / f"{name}.sources.json", extra)
        sources = {**sources, **extra}
    if not case.get("fixtures"):
        yield root, sources
        return
    files = _materials(case)
    if _digests(files) != case["fixture_hashes"]:
        raise ValueError("Fixture changed after preview")
    history.save(logs / f"{name}.inputs.json", files)
    with tempfile.TemporaryDirectory(prefix="llh-case-") as tmp:
        cwd = Path(tmp).resolve() / "project"
        if (root / ".git").is_symlink() or not (root / ".git").is_dir():
            raise ValueError("Fixtures require an independent Git clone")
        shutil.copytree(root, cwd, symlinks=True)
        excludes = cwd / ".git/info/exclude"
        if excludes.resolve() != excludes or (cwd / "inputs").exists() or (cwd / "inputs").is_symlink():
            raise ValueError("Unsafe fixture checkout")
        excludes.parent.mkdir(exist_ok=True)
        with excludes.open("a", encoding="utf-8") as out:
            out.write("\n/inputs/\n")
        for dest, text in files.items():
            path = cwd / dest
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as out:
                out.write(text)
        before = project.snapshot(root)[0]
        if project.snapshot(cwd)[0] != before:
            raise ValueError("Fixture checkout differs from the approved clone")
        yield cwd, {**sources, **files}
        actual = {str(p.relative_to(cwd)): kit.read_file(cwd, str(p.relative_to(cwd)))
                  for p in (cwd / "inputs").rglob("*") if p.is_file() or p.is_symlink()}
        if actual != files or project.snapshot(cwd)[0] != before:
            raise ValueError("The private fixture copy changed")


def _thread(row):
    value = row["thread_id"]
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", value):
        raise ValueError("Refusing to resume without the new session's UUID")
    return value


def _resume(first, thread, prompt):
    # Resume by exact ID, never by last session or name. All isolation options are retained.
    return [*first[:4], "resume", *first[4:-1], thread, prompt]


def _part(name, turn):
    return name if turn == 1 else f"{name}.t{turn}"


def _merge(rows):
    if len(rows) == 1:
        return rows[0]
    first = rows[0]
    if any(r["thread_id"] != first["thread_id"] for r in rows):
        raise ValueError("Conversation changed session")
    def total(values):
        return None if None in values else sum(values)
    fields = {k: total([r[k] for r in rows]) for k in ("commands", "calls", "elapsed")}
    usage = {k: total([r["usage"][k] for r in rows]) for k in first["usage"]}
    events, violations, reads, tools = {}, [], {}, []
    for n, row in enumerate(rows, 1):
        prefix = "" if n == 1 else f"T{n}"
        events.update({prefix + k: v for k, v in row["events"].items()})
        violations.extend(prefix + label for label in row["violations"])
        tools.extend(dict(tool, turn=n) for tool in row["tool_events"])
        for path, fact in row["reads"].items():
            previous = reads.setdefault(path, dict(kind="name", evidence=[]))
            previous["kind"] = max(previous["kind"], fact["kind"], key=ev.evidence.KINDS.index)
            previous["evidence"].extend(dict(e, turn=n) for e in fact["evidence"])
    missing = sorted(set.intersection(*(set(r["missing"]) for r in rows)))
    blocked = any(r["status"] == "blocked" for r in rows)
    issues = [f"T{n} {issue}" for n, row in enumerate(rows, 1) for issue in row["issues"]]
    # Preserve each original reading and timing observation, including incomplete metrics.
    return dict(fields, usage=usage, name=first["name"], scenario=first["scenario"],
                required=first["required"], answer=rows[-1]["answer"], turns=rows,
                thread_id=first["thread_id"], reads=reads, events=events, tool_events=tools,
                issues=issues, missing=missing, violations=violations,
                trace_digest=None if blocked else project.version([r["trace_digest"] for r in rows]),
                reading="fail" if missing else "needs_review" if issues else "pass",
                status="blocked" if blocked else "fail" if violations else "needs_review",
                behavior="BLOCKED" if blocked else "FAIL" if violations else "UNKNOWN")


def worker(cmd, root, logs, name, case, sources, timeout, analyzer):
    """Shared runner calls this only after preview, consent, preflight and isolation checks."""
    with _checkout(root, case, sources, logs, name) as (cwd, visible):
        followups = case.get("turns", [])
        if not followups:
            return sessions._single(cmd, cwd, logs, name, case, visible, timeout, analyzer)
        # Resume needs a local session. Single-turn cases always retain --ephemeral.
        first = [*cmd[:4], *cmd[5:-1], "-c", 'history.persistence="none"', cmd[-1]]
        deadline = time.monotonic() + timeout
        rows = [sessions._single(first, cwd, logs, name, case, visible, timeout, analyzer)]
        for n, prompt in enumerate(followups, 2):
            if rows[-1]["status"] != "needs_review":
                break  # Preserve a proven FAIL. Never send another prompt after a violation.
            command = _resume(first, _thread(rows[0]), prompt)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ValueError("Dialogue exceeded its time limit")
            row = sessions._single(command, cwd, logs, _part(name, n), case, visible, remaining, analyzer)
            if row["thread_id"] != rows[0]["thread_id"]:
                raise ValueError("Cannot continue a different session")
            rows.append(row)
        return _merge(rows)


def _settings_match(cmd, meta, prompt, dialogue):
    head = ["codex", "exec", "--sandbox", "read-only"]
    head += ["--json"] if dialogue else ["--ephemeral", "--json"]
    args = cmd[len(head):-1]
    if cmd[:len(head)] != head or cmd[-1] != prompt or len(args) % 2:
        return False
    options, disabled = {}, []
    for flag, option in zip(args[::2], args[1::2]):
        if flag == "--disable":
            disabled.append(option)
            continue
        key, sep, value = option.partition("=")
        if flag != "-c" or not sep or key in options:
            return False
        options[key] = value
    expected = dict(model=meta["model"], model_reasoning_effort=meta["reasoning"],
                    sandbox_mode="read-only", approval_policy="never", web_search="disabled")
    if dialogue:
        expected["history.persistence"] = "none"
    expected.update({"agents.max_threads": 1, "agents.max_depth": 1})
    if tuple(disabled) != sessions.DISABLED:
        return False
    for key, value in options.items():
        if key in expected or key in ("log_dir", "sqlite_home"):
            continue
        if key == "notify" and value == "[]":
            continue
        if not (re.fullmatch(r"mcp_servers\.[\w-]+\.enabled", key) and value == "false"):
            return False
    return all(options.get(k) == json.dumps(v) for k, v in expected.items())


def replay(logs, name, case, sources, meta):
    """Only consume recorded data. Validate all turns in the same order as the approved prompts."""
    if case.get("fixtures"):
        files = history.read(logs / f"{name}.inputs.json")
        if set(files) != set(case["fixtures"].values()) or _digests(files) != case["fixture_hashes"]:
            raise ValueError(f"{name}: invalid archived inputs")
        sources = {**sources, **files}
    if more := _additional(case):
        extra = history.read(logs / f"{name}.sources.json")
        tracked = history.read(logs / "before.json")["files"]
        if set(extra) != set(more) or any(
                tracked[path].partition(":")[2] != digest for path, digest in _digests(extra).items()):
            raise ValueError(f"{name}: invalid archived sources")
        sources = {**sources, **extra}
    prompts = [case["prompt"], *case.get("turns", [])]
    rows = []
    for n, prompt in enumerate(prompts, 1):
        part = _part(name, n)
        path = logs / f"{part}.jsonl"
        proc = history.read(path.with_suffix(".meta"))
        if n == 1:
            first, cwd = proc["cmd"], proc["cwd"]
            valid = _settings_match(first, meta, prompt, len(prompts) > 1)
        else:
            valid = proc["cmd"] == _resume(first, _thread(rows[0]), prompt)
        elapsed = proc["elapsed"]
        if (not valid or proc["exit"] != 0 or proc["cwd"] != cwd
                or type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0):
            raise ValueError(f"Invalid {part} process or prompt")
        row = ev.analyze(path, sources, case, rubric=meta["rubric"])
        row.update(name=part, scenario=case["id"], required=list(case["required"]), elapsed=elapsed)
        if row["status"] == "blocked":
            raise ValueError(f"Invalid {part} journal")
        rows.append(row)
        if row["violations"]:
            break
    return _merge(rows)
