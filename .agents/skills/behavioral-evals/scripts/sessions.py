"""Process boundary. Only execute() starts model sessions."""
import concurrent.futures
import json
import os
import platform
import re
import signal
import subprocess
import tempfile
import time
import tomllib
from pathlib import Path

import history
import evidence
import reports
from project import OWNERS, digest, prompt_summary, snapshot


MODEL = "gpt-6.3-astra"
EFFORT = "medium"
DISABLED = ("memories", "multi_agent", "multi_agent_v2", "apps", "plugins", "hooks")


def options(root, model, effort, temp):
    settings = dict(model=model, model_reasoning_effort=effort, approval_policy="never",
                    sandbox_mode="read-only", web_search="disabled",
                    log_dir=str(temp), sqlite_home=str(temp))
    # prompt-input has no --ignore-user-config. Use the same overrides on both surfaces.
    home = Path(os.getenv("CODEX_HOME", Path.home() / ".codex"))
    for config in [home / "config.toml", root / ".codex/config.toml", root.parent / ".codex/config.toml"]:
        if config.is_file():
            data = tomllib.loads(config.read_text())
            for name in data.get("mcp_servers", {}):
                if not re.fullmatch(r"[\w-]+", name):
                    raise ValueError("Невозможно изолировать MCP")
                settings[f"mcp_servers.{name}.enabled"] = False
            if data.get("notify"):
                settings["notify"] = []
    args = [token for k, v in settings.items() for token in ("-c", f"{k}={json.dumps(v)}")]
    for flag in DISABLED:
        args.extend(["--disable", flag])
    return args + ["-c", "agents.max_threads=1", "-c", "agents.max_depth=1"]


def environment():
    return f"{platform.system()} {platform.release()} {platform.machine()} / read-only / local-v1"


def invoke(cmd, cwd, path, timeout):
    """No shell, inherited prompt, thread or pipe. Stop the entire local process group on timeout."""
    env = {k: v for k, v in os.environ.items() if k not in
           ("CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_TURN_ID", "LLHELPER_EVAL_HOME")}
    if cmd[:2] == ["codex", "exec"]:
        env["CODEX_SKILL_EVAL_ACTIVE"] = "1"
    start = time.monotonic()
    with path.open("xb") as out, path.with_suffix(".err").open("xb") as err:
        process = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out,
                                   stderr=err, env=env, start_new_session=True)
        try:
            code = process.wait(timeout)
        finally:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
    return code, round(time.monotonic() - start, 3)


def inspect_start(root, folder, sources, args):
    """Local rendering only. No codex exec invocation."""
    summary = {}
    expected_skills = sorted(k.split("/")[2] for k in sources
                             if k.startswith(".agents/skills/") and k.endswith("/SKILL.md"))
    for scope, owners in [("root", OWNERS[:1]), ("backend", OWNERS[:2]), ("frontend", OWNERS[::2])]:
        path = folder / f"prompt-{scope}.json"
        cwd = root if scope == "root" else root / scope
        code, _ = invoke(["codex", "debug", "prompt-input", *args], cwd, path, 60)
        if code:
            raise ValueError(f"prompt-input {scope} завершился с кодом {code}")
        items = history.read(path)
        info = prompt_summary(items, sources)
        tools = {t.get("name") for item in items for t in item.get("tools", [])}
        if (info["owners"] != list(owners) or info["skills"] != expected_skills or info["unexpected"]
                or not info["read_only"] or info["memory"]
                or ("collaboration" in tools and not info["delegation_guard"])
                or tools - {"functions", "clock", "collaboration"}):
            raise ValueError(f"Неподтверждённая изоляция или стартовый контекст {scope}: {info}, {tools}")
        summary[scope] = info
    return summary


def preflight(root, logs, sources, meta, args):
    code, _ = invoke(["bash", "scripts/check-agent-context.sh"], root, logs / "validator.txt", 90)
    if code:
        raise ValueError(f"Статический валидатор завершился с кодом {code}")
    meta["cli"] = subprocess.check_output(["codex", "--version"], cwd=root, text=True, timeout=20).strip()
    meta["automatic"] = inspect_start(root, logs, sources, args)


def _single(cmd, root, logs, name, case, sources, timeout, analyzer):
    path = logs / (name + ".jsonl")
    started = time.monotonic()
    try:
        code, elapsed = invoke(cmd, root, path, timeout)
        error = None if code == 0 else f"Код завершения CLI {code}"
    except (OSError, subprocess.TimeoutExpired) as exc:
        elapsed = round(time.monotonic() - started, 3)
        code, error = None, type(exc).__name__
    history.save(path.with_suffix(".meta"), dict(cwd=str(root), cmd=cmd, exit=code, elapsed=elapsed))
    row = analyzer(path, sources, case)
    row.update(name=name, scenario=case["id"], required=list(case["required"]), elapsed=elapsed)
    if error:
        row["issues"].append(error)
        row["status"] = "blocked"
    return row


def execute(home, root, meta, cases, workers, timeout, *, analyzer=None, renderer=reports, worker=None):
    if os.getenv("CODEX_SKILL_EVAL_ACTIVE"):
        raise ValueError("Nested evaluation is not permitted")
    if (analyzer is None) != (renderer is reports):
        raise ValueError("Select analyzer and report format together")
    if analyzer is None:
        if worker is not None:
            raise ValueError("A custom worker requires its own analyzer and renderer")
        analyzer = evidence.analyze
    dispatch = worker or _single
    if not 1 <= workers <= 3 or not 1 <= timeout <= 900 or not 1 <= meta["repeat"] * len(cases) <= 30:
        raise ValueError("Допустимо 1–30 сессий, до трёх параллельно и до 900 секунд на сессию")
    inputs = {name for case in cases.values() for name in case.get("inputs", {})}
    before, sources = snapshot(root, inputs=inputs)
    meta.update(sha=before["sha"], fingerprint=before["fingerprint"], workers=workers, timeout=timeout)
    folder = history.begin(home, meta, renderer)
    logs = folder / "logs"
    rows = []
    started = time.monotonic()
    try:
        # Persist preflight data as soon as available, even when a later worker is interrupted.
        history.save(logs / "before.json", before)
        history.save(logs / "criteria.json", cases)
        # Only normative text and declared, hash-verified fixtures from a trusted case.
        instructions = {k: v for k, v in sources.items()
                        if k.endswith(".md") and (k.startswith((".agents/", "docs/")) or k in OWNERS
                                                   or k in ("frontend/CONVENTIONS.md", "backend/CONVENTIONS.md"))}
        for case in cases.values():
            for name, expected in case.get("inputs", {}).items():
                if name not in sources or digest(sources[name].encode()) != expected:
                    raise ValueError(f"Missing or changed scenario input: {name}")
                instructions[name] = sources[name]
        history.save(logs / "instructions.json", instructions)
        with tempfile.TemporaryDirectory(prefix="llhelper-cli-") as temp:
            args = options(root, meta["model"], meta["reasoning"], temp)
            preflight(root, logs, sources, meta, args)
            history.save(folder / "metadata.json", dict(meta, issues=["Серия ещё не завершена"]))
            if snapshot(root)[0] != before:
                raise ValueError("Проект изменился во время предварительной проверки")
            command = ["codex", "exec", "--sandbox", "read-only", "--ephemeral", "--json", *args]
            todo = [(f"{k}{i+1}", case) for i in range(meta["repeat"]) for k, case in cases.items()]
            with concurrent.futures.ThreadPoolExecutor(workers) as pool:
                for offset in range(0, len(todo), workers):
                    futures = [pool.submit(dispatch, command + [case["prompt"]], root, logs, name,
                                           case, sources, timeout, analyzer) for name, case in todo[offset:offset+workers]]
                    for future in concurrent.futures.as_completed(futures):
                        rows.append(future.result())
                        history.save(folder / "metrics.json", rows)
                    if snapshot(root)[0] != before or any(r["status"] == "blocked" for r in rows):
                        meta["issues"].append("Остановлено после сбоя или изменения дерева")
                        break
    except (Exception, KeyboardInterrupt) as exc:
        meta["issues"].append(f"{type(exc).__name__}: {exc}")
        raise
    finally:
        meta["wall_seconds"] = round(time.monotonic() - started, 3)
        try:
            after, _ = snapshot(root)
            history.save(logs / "after.json", after)
            if before != after:
                meta["issues"].append("Git или содержимое файлов изменились")
        except Exception as error:
            meta["issues"].append(f"Не удалось проверить Git после серии: {error}")
        history.finish(folder, meta, sorted(rows, key=lambda r: r["name"]), renderer)
        print(folder / "report.md")
    return meta["status"]
