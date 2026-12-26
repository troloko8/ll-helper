"""Offline importer for the original A1..E3 CLI journal format."""
import json
import math
import re
import shutil
import tempfile
from pathlib import Path

import history
import reports
from project import RUBRIC, digest, historical_sources, prompt_summary, saved_sources, version
from evidence import analyze


def _setting(cmd, name):
    for part in cmd:
        if isinstance(part, str) and part.startswith(name + "="):
            return part.split("=", 1)[1].strip('"')
    return None


def _check_case(folder, key, spec, sources):
    prompt = history.read(folder / f"{key}0.json")
    if prompt[-1]["content"][0]["text"] != spec["prompt"]:
        raise ValueError(f"{key}0 — другое задание")
    return prompt_summary(prompt, sources)


def legacy(home, root, source, cases, date, cli=None, original=None):
    """Import only declared files. Never invoke commands stored in old metadata."""
    if not source.is_dir():
        raise ValueError("Каталог с журналами недоступен")
    names = [k + str(i) for k in "ABCDE" for i in range(1, 4)]
    allowed = {"head", "tracked", "tracked.after", "matrix.txt", "validator", "before", "after"}
    allowed.update(f"{k}0.json" for k in "ABCDE")
    allowed.update(f"{k}.{ext}" for k in names for ext in ("jsonl", "meta", "err"))
    allowed.update(f"{k}0.{ext}" for k in "ABCDE" for ext in ("meta", "err"))
    manifest = {p.name: digest(p.read_bytes()) for p in source.iterdir()
                if p.name in allowed and not p.is_symlink() and p.is_file()}
    if not {"head", "tracked"}.issubset(manifest) or not any(n.endswith(".jsonl") for n in manifest):
        raise ValueError("Нужны head, tracked и исходные JSONL")
    if (source / "sha256.json").is_file():
        checks = history.read(source / "sha256.json")
        if {k: v for k, v in checks.items() if k in allowed} != manifest:
            raise ValueError("Нарушена целостность архива")
    key = digest(json.dumps({k: v for k, v in manifest.items() if k.endswith(".jsonl")},
                            sort_keys=True).encode())
    for previous, _ in history.series(home):
        if previous.get("import_key") == key:
            return home / "runs" / previous["id"]
    sha = (source / "head").read_text().strip()
    meta = dict(date=date, reason="Импорт архивных журналов A1–E3", mode="historical",
                sha=sha, fingerprint=manifest["tracked"], repeat=3, versions={k: version(cases[k]) for k in "ABCDE"},
                model=None, reasoning=None, environment=None, rubric=RUBRIC, cli=cli,
                import_key=key, checksums=manifest, automatic={}, historical_review=original,
                wall_seconds=None, cost=None)
    folder = history.begin(home, meta)
    logs = folder / "logs"
    rows = []
    try:
        for name, checksum in manifest.items():
            shutil.copyfile(source / name, logs / name)
            if digest((logs / name).read_bytes()) != checksum:
                raise ValueError(f"Контрольная сумма {name} изменилась при импорте")
        if (manifest.get("tracked.after") != manifest["tracked"] or "before" not in manifest
                or manifest["before"] != manifest.get("after")):
            meta["issues"].append("Нет подтверждения неизменности рабочего дерева")
        sources = historical_sources(root, sha, (logs / "tracked").read_text())
        history.save(logs / "criteria.json", cases)
        common = None
        for k in "ABCDE":
            try:
                info = _check_case(logs, k, cases[k], sources)
                meta["automatic"][k] = info
                if (not info["read_only"] or info["memory"] or not info["delegation_guard"]
                        or info["owners"] != ["AGENTS.md"] or info["unexpected"]):
                    meta["issues"].append(f"{k}0 — нарушены условия начального контекста")
            except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
                meta["issues"].append(f"{k}0 — {exc}")
        for name in names:
            case = cases[name[0]]
            result = analyze(logs / (name + ".jsonl"), sources, case)
            result.update(name=name, scenario=name[0], required=list(case["required"]), elapsed=None)
            rows.append(result)
            try:
                old = history.read(logs / (name + ".meta"))
                cmd = old["cmd"]
                if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) for x in cmd):
                    raise ValueError("Неизвестная команда")
                if (cmd[:2] != ["codex", "exec"] or cmd[-1] != case["prompt"] or old.get("exit") != 0
                        or "--sandbox" not in cmd or cmd[cmd.index("--sandbox")+1:][:1] != ["read-only"]
                        or not {"--json", "--ephemeral"}.issubset(cmd)):
                    raise ValueError("Проверьте режим, задание и завершение")
                disabled = {arg for flag, arg in zip(cmd, cmd[1:]) if flag == "--disable"}
                if (not {"multi_agent", "multi_agent_v2", "memories", "apps", "plugins", "hooks"} <= disabled
                        or _setting(cmd, "web_search") != "disabled" or _setting(cmd, "approval_policy") != "never"
                        or _setting(cmd, "agents.max_threads") != "1"):
                    raise ValueError("Нет подтверждения изоляции сессии")
                if common is None:
                    common = (cmd[:-1], old["cwd"])
                    meta.update(model=_setting(cmd, "model"), reasoning=_setting(cmd, "model_reasoning_effort"))
                if (cmd[:-1], old["cwd"]) != common:
                    raise ValueError("Разные параметры запуска или каталог")
                t = old.get("elapsed")
                if type(t) in (int, float) and math.isfinite(t) and t >= 0:
                    result["elapsed"] = t
            except (KeyError, TypeError, ValueError, OSError) as exc:
                result["issues"].append(f"{name} — {exc}")
                result["status"] = "blocked"
    except (OSError, ValueError) as exc:
        meta["issues"].append(str(exc))
        raise
    finally:
        history.finish(folder, meta, rows)
    return folder


def _target(home, meta, versions):
    key = digest(json.dumps(versions, sort_keys=True).encode())[:12]
    return home / "rescores" / f"{meta['id']}-v{RUBRIC}-{key}"


def current_view(home, entry, cases):
    """For comparison, prefer a completed, explicitly prepared view of this same run."""
    meta, original = entry
    if not meta["versions"].keys() <= cases.keys():
        return entry
    versions = {k: version(cases[k]) for k in meta["versions"]}
    folder = _target(home, meta, versions)
    if not folder.exists():
        return entry
    if folder.is_symlink():
        raise ValueError("Неверный путь пересчёта")
    view = history.read(folder / "metadata.json")
    if (view["id"] != meta["id"] or view["rescore"] != folder.name or view["versions"] != versions
            or view["mode"] != meta["mode"] or view["rubric"] != RUBRIC
            or view["fingerprint"] != meta["fingerprint"]):
        raise ValueError("Параметры пересчёта не совпадают с исходной серией")
    rows = history.read(folder / "metrics.json")
    if (digest((folder / "metrics.json").read_bytes()) != view.get("metrics_digest")
            or view.get("status") == "blocked" or meta["status"] == "blocked"):
        raise ValueError("Пересчёт повреждён или серия заблокирована")
    # Only automatic evidence is frozen. Keep later reviews tied to the same session.
    by_name = {r["name"]: r for r in original}
    if (len(by_name) != len(original) or len(rows) != len(original)
            or {r["name"] for r in rows} != by_name.keys()):
        raise ValueError("Набор запусков не совпадает с исходной серией")
    for row in rows:
        source = by_name[row["name"]]
        if any(row[k] != source[k] for k in ("scenario", "thread_id")):
            raise ValueError("Пересчёт относится к другой сессии")
        if "expert" in row and row["expert"] != source.get("expert"):
            raise ValueError(f"Исходная оценка {row['name']} изменилась или отсутствует")
        if "expert" in source:
            row["expert"] = source["expert"]
    return view, rows


def _sources(root, logs, original, old_rows):
    if original["mode"] == "historical":
        manifest = original["checksums"]
        required = {"head", "tracked", "tracked.after", "before", "after"}
        required.update(f"{r['name']}.{ext}" for r in old_rows for ext in ("meta", "jsonl"))
        required.update(f"{k}0.json" for k in original["versions"])
        if (not required <= manifest.keys() or manifest["tracked"] != original["fingerprint"]
                or manifest["tracked"] != manifest["tracked.after"] or manifest["before"] != manifest["after"]):
            raise ValueError("Не подтверждён исторический снимок")
        for name, checksum in manifest.items():
            file = logs / name
            if (Path(name).name != name or file.is_symlink() or not file.is_file()
                    or digest(file.read_bytes()) != checksum):
                raise ValueError(f"Нарушена целостность архива — {name}")
        if (logs / "head").read_text().strip() != original["sha"]:
            raise ValueError("Изменилась историческая ревизия")
        return historical_sources(root, original["sha"], (logs / "tracked").read_text())

    before = history.read(logs / "before.json")
    state = {k: v for k, v in before.items() if k != "fingerprint"}
    if (before != history.read(logs / "after.json") or before["sha"] != original["sha"]
            or before["fingerprint"] != original["fingerprint"]
            or digest(json.dumps(state, sort_keys=True).encode()) != original["fingerprint"]):
        raise ValueError("Снимки рабочего дерева расходятся")
    return saved_sources(root, before, history.read(logs / "instructions.json"))


def rescore(home, root, entry, cases):
    original, old_rows = entry
    if original["status"] == "blocked" or original["issues"]:
        raise ValueError("Для пересчёта нужна завершённая серия с исходным снимком")
    logs = home / "runs" / original["id"] / "logs"
    prior = history.read(logs / "criteria.json")
    if ({k: version(spec) for k, spec in prior.items()} != original["versions"]
            or any(k not in cases or spec["prompt"] != cases[k]["prompt"] for k, spec in prior.items())):
        raise ValueError("Задания или исходная матрица изменены")
    specs = {k: cases[k] for k in prior}
    versions = {k: version(v) for k, v in specs.items()}
    target = _target(home, original, versions)
    if target.exists():
        current_view(home, entry, cases)
        return target
    sources = _sources(root, logs, original, old_rows)
    rows, checksums = [], {}
    for old in old_rows:
        name, key = old["name"], old["scenario"]
        if key not in specs or not re.fullmatch(re.escape(key) + r"[1-9][0-9]*", name):
            raise ValueError("Неверный идентификатор запуска")
        path = logs / (name + ".jsonl")
        params = history.read(path.with_suffix(".meta"))
        if params["exit"] != 0 or params["cmd"][-1] != specs[key]["prompt"]:
            raise ValueError(f"Нельзя подтвердить задание {name}")
        row = analyze(path, sources, specs[key])
        if row["status"] == "blocked" or any(row[k] != old[k] for k in ("thread_id", "usage", "answer")):
            raise ValueError(f"Не удалось подтвердить журнал {name}")
        checksums[name] = digest(path.read_bytes())
        row.update(name=name, scenario=key, elapsed=old["elapsed"], required=list(specs[key]["required"]))
        if "expert" in old:
            row["expert"] = old["expert"]
        rows.append(row)
    meta = dict(original, rubric=RUBRIC, versions=versions, issues=[], rescore=target.name,
                rescored_at=history.now(), original_rubric=original["rubric"], journals=checksums)
    history.summarize(meta, rows)
    if meta["status"] == "blocked":
        raise ValueError("Неполная или недостоверная серия")
    history.prepare(home)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".tmp-") as tmp:
        stage = Path(tmp)
        history.save(stage / "criteria.json", specs)
        history.save(stage / "metrics.json", rows)
        meta["metrics_digest"] = digest((stage / "metrics.json").read_bytes())
        history.save(stage / "metadata.json", meta)
        history.save(stage / "report.md", reports.report(meta, rows))
        stage.rename(target)
    history.refresh(home)
    return target
