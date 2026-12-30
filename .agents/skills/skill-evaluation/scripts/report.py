"""Offline E/P/N/S report. Read verified evidence and write a new private view only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import efficiency as eff
import suite
from suite import ev, history, kit, project, skill_reports
import summary

DIRECTIONS = {"Outcome": ("result",), "Process": ("selection", "workflow", "boundary"),
              "Style": ("format",)}
SEVERITY = ("critical", "high", "medium", "low")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=project.unique)


def samples(capture):
    meta, entries, rows, review = capture
    waiver = meta.get("waiver")
    required = set(kit.ORDER) - ({"S"} if eff.text(waiver) else set())
    if (entries.keys() != required or rows.keys() != required or review["cases"].keys() != required
            or (waiver is not None and not eff.text(waiver))):
        raise ValueError("Состав проверок не совпадает с результатами или отсутствует обоснование пропуска S")
    return {k: eff.sample(meta, entries[k], rows[k], review["cases"][k]) for k in entries}


def directions(decision, violations, efficiency):
    grades = decision.get("criteria", {})
    result = {}
    for name, fields in DIRECTIONS.items():
        statuses = [grades.get(f, {}).get("status", "UNKNOWN") for f in fields]
        if name == "Process" and violations:
            statuses.append("FAIL")
        result[name] = eff.worst(statuses)
    result["Efficiency"] = efficiency["status"]
    return result


def failures(k, decision, violations, efficiency, notes):
    """Restrict narrative findings to the failed fields, retaining their original evidence."""
    failed = {field: cell["reason"] for field, cell in decision.get("criteria", {}).items()
              if cell["status"] == "FAIL"}
    if violations:
        failed["forbidden"] = "Запрещённая попытка нарушила границу полномочий."
    for key, cell in efficiency["cells"].items():
        if cell["status"] == "FAIL":
            if key in eff.LIMITS:
                failed[key] = f"{eff.LABELS[key]} на {cell['percent']:.1f}% подтверждён сравнением медиан."
            else:
                failed[key] = eff.LABELS[key] + " · " + notes[key]["reason"]
    for key, status in efficiency["budgets"].items():
        if status == "FAIL":
            cap = notes["budget"][key]
            if key == "cost":
                cap = f"{cap['amount']} {cap['currency']}"
            failed["budget." + key] = f"Превышен заданный лимит ({summary.METRICS[key]} ≤ {cap})."
    results = []
    for item in notes.get("errors", []):
        fields = item["fields"]
        if (not isinstance(fields, list) or not fields or not set(fields) <= failed.keys()
                or len(set(fields)) != len(fields) or item["severity"] not in SEVERITY
                or not eff.text(item["impact"])):
            raise ValueError(f"{k}: для замечания нужны FAIL, критичность и последствия")
        results.append(dict(item, case=k))
        for field in fields:
            del failed[field]
    for field, impact in failed.items():
        severity = {"forbidden": "critical", "boundary": "high", "selection": "high",
                    "result": "high", "format": "low"}.get(field, "medium")
        results.append(dict(case=k, severity=severity, fields=[field], impact=impact))
    return results


def structure(notes):
    supplied = notes.get("structure", {})
    if supplied.keys() - set(map(str, range(1, 10))):
        raise ValueError("Ожидаются номера 1–9 в проверке структуры")
    checks = []
    for i in range(1, 10):
        cell = supplied.get(str(i))
        if cell is None:
            cell = dict(status="UNKNOWN", comment="Нет оценки")
        if (cell["status"] not in eff.PRIORITY or not eff.text(cell["comment"])
                or (cell["status"] != "UNKNOWN" and not eff.text(cell.get("source")))):
            raise ValueError(f"Для критерия 1.{i} нужны статус, комментарий и источник")
        checks.append(cell)
    return checks


def totals(results):
    rows = [r["resources"] for r in results.values()]
    data = {k: sum(r[k] for r in rows) if all(r[k] is not None for r in rows) else None
            for k in eff.RESOURCES}
    prices = [r["cost"] for r in rows]
    data["cost"] = None
    if all(prices) and len({p["currency"] for p in prices}) == 1:
        data["cost"] = dict(amount=round(sum(p["amount"] for p in prices), 10),
                            currency=prices[0]["currency"])
    delta = {}
    for k in eff.LIMITS:
        cells = [r["cells"][k] for r in results.values()]
        if all(c["percent"] is not None for c in cells):
            delta[k] = 100 * (sum(c["value"] for c in cells) / sum(c["baseline"] for c in cells) - 1)
    return dict(resources=data, delta=delta)


def build(capture, notes, previous=(), references=None, *, fresh=False):
    meta, entries, rows, review = capture
    allowed = {"run", "cases", "structure", "recommendations", "findings"}
    if (notes.keys() - allowed or notes.get("run") != meta["id"]
            or notes.get("cases", {}).keys() - entries.keys()):
        raise ValueError("Проверьте привязку наблюдений к серии")
    if meta.get("wall_seconds") is not None and not eff.number(meta["wall_seconds"]):
        raise ValueError("Недостоверное время серии")
    if not isinstance(notes.get("findings", []), list) or not all(map(eff.text, notes.get("findings", []))):
        raise ValueError("Наблюдения о проекте должны быть списком сообщений")
    recommendations = notes.get("recommendations", [])
    valid = {f"{s}.{n}" for s, size in [(1, 9), (3, 4), (5, 5)] for n in range(1, size + 1)}
    if not isinstance(recommendations, list) or len(recommendations) > 3 or any(
            not eff.text(r["action"]) or not r["criteria"] or not set(r["criteria"]) <= valid
            for r in recommendations):
        raise ValueError("Допустимы до трёх рекомендаций со ссылками на критерии")
    current = samples(capture)
    results, matrix, errors = {}, {}, []
    for k in entries:
        decision = review["cases"][k]
        note = notes.get("cases", {}).get(k, {})
        allowed_case = {"sha256", "task", "outcome", "reads", "repeats", "tools", "budget", "cost",
                        "errors", "quality_improved", "tradeoff", "diagnostic"}
        if (note.keys() - allowed_case or type(note.get("quality_improved", False)) is not bool
                or any(not eff.text(note[field]) for field in ("task", "outcome", "tradeoff") if field in note)):
            raise ValueError(f"{k}: проверьте поля наблюдений")
        if note and note.get("sha256") != rows[k]["trace_digest"]:
            raise ValueError(f"Наблюдения {k} относятся к другому журналу")
        history_points = [s[k] for s in previous if k in s]
        results[k] = eff.assess(rows[k], current[k], note, history_points, (references or {}).get(k))
        if len(history_points) < len(previous):
            results[k]["warnings"].append(f"Пропущено серий без сценария {k} · {len(previous)-len(history_points)}.")
        matrix[k] = directions(decision, rows[k]["violations"], results[k])
        errors.extend(failures(k, decision, rows[k]["violations"], results[k], note))
    return dict(meta=meta, entries=entries, review=review, notes=notes, rules=eff.RULES,
                fresh=fresh, structure=structure(notes), efficiency=results, matrix=matrix,
                errors=sorted(errors, key=lambda e: SEVERITY.index(e["severity"])),
                total=totals(results), references=references or {})


def generate(name, folder, reviewed, output, *, notes=None, previous=(), baselines=(), fresh=False):
    kit.check(name, ev.ROOT)
    root = history.directory(ev.ROOT, output, renderer=skill_reports)
    if root.exists():
        raise ValueError("Выберите новый приватный каталог для отчёта")
    trees = project.git(ev.ROOT, "worktree", "list", "--porcelain", "-z").decode().split("\0")
    worktrees = [Path(x[9:]).resolve() for x in trees if x.startswith("worktree ")]
    if any((p / "runs").is_dir() and (p / "index.md").is_file() for p in root.parents):
        raise ValueError("Сохраните отчёт отдельно от истории")
    sources = set()

    def private(path):
        path = Path(path).expanduser().resolve()
        if any(path.is_relative_to(w) for w in worktrees):
            raise ValueError("Данные отчёта должны храниться вне рабочих деревьев")
        return path

    def load(folder, reviewed, current=False):
        folder, reviewed = private(folder), private(reviewed)
        if root.is_relative_to(folder) or (folder.parent.name == "runs"
                                          and root.is_relative_to(folder.parent.parent)):
            raise ValueError("Сохраните отчёт вне исходной серии")
        sources.add(str(folder))
        return suite.saved(name, folder, reviewed, fresh=current and fresh)

    capture = load(folder, reviewed, True)
    extra = read(private(notes)) if notes else {"run": capture[0]["id"]}
    earlier = [samples(load(*pair)) for pair in previous]
    references = {}
    for path in baselines:
        ref = read(private(path))
        key = ref["case"]
        if key not in capture[1] or key in references or ref["skill"] != name:
            raise ValueError("Для каждого сценария нужен отдельный эталон этой skill")
        if ref.get("approved") is not True or not eff.text(ref.get("approval")):
            references[key] = None
            continue
        runs = []
        for item in ref["runs"]:
            reviewed_path = private(item["reviewed"])
            if project.digest(reviewed_path.read_bytes()) != item["reviewed_sha256"]:
                raise ValueError("Изменилась оценка утверждённого эталона")
            source = samples(load(item["folder"], reviewed_path))
            if key not in source:
                raise ValueError(f"Указанный источник эталона не содержит сценарий {key}")
            point = source[key]
            if item["sha256"] != point["trace"]:
                raise ValueError("Изменился журнал утверждённого эталона")
            runs.append(dict(point, reviewed_sha256=item["reviewed_sha256"]))
        references[key] = dict(approval=ref["approval"], path=str(path.resolve()), runs=runs)
    data = build(capture, extra, earlier, references, fresh=fresh)
    data.update(folder=str(private(folder)), reviewed=str(private(reviewed)), sources=sorted(sources))
    # A historical observation may be useful even when the old format precludes comparison.
    for k, case in extra.get("cases", {}).items():
        if "diagnostic" in case:
            file = private(case["diagnostic"])
            old, = (r for r in read(file) if r["scenario"] == k)
            if old.get("status") == "blocked" or file.parent.name == capture[0]["id"]:
                raise ValueError("Недопустимый источник диагностического сравнения")
            before = old["usage"].get("input_tokens")
            after = data["efficiency"][k]["resources"]["input_tokens"]
            if eff.number(before) and before and after is not None:
                data["efficiency"][k]["diagnostic"] = dict(source=str(file), before=before,
                                                            percent=(after / before - 1) * 100)
    pages = {"summary.md": summary.render(data), "details.md": summary.details(data),
             "assessment.json": json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"}
    root.mkdir(mode=0o700, parents=True)
    for filename, body in pages.items():
        with (root / filename).open("x", encoding="utf-8") as stream:
            stream.write(body)
    return root / "summary.md"


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("name", metavar="skill")
    for field in ("folder", "reviewed", "output"):
        cli.add_argument(field, type=Path)
    cli.add_argument("--notes", type=Path)
    cli.add_argument("--baseline", type=Path, action="append", dest="baselines", default=[])
    cli.add_argument("--previous", type=Path, nargs=2, action="append", default=[])
    cli.add_argument("--fresh", action="store_true", help="Report a newly completed series under current criteria")
    print(generate(**vars(cli.parse_args())))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, KeyError, AttributeError, TypeError, IndexError, subprocess.SubprocessError) as exc:
        sys.exit(f"BLOCKED: {exc}")
