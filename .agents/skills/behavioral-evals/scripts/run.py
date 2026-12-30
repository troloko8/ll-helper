#!/usr/bin/env python3
"""Project-local behavioral evaluation CLI. A launch without --execute is a preview."""
import argparse
import os
from pathlib import Path
import shlex
from statistics import median
import subprocess
import sys

sys.dont_write_bytecode = True

import history
from import_run import current_view, legacy, rescore
from project import RUBRIC, catalog, git, snapshot, version
import recommend
import sessions
from sessions import MODEL, EFFORT

DEFAULT_HOME = "~/Library/Application Support/LLHelper/behavioral-evals"
ENTRY = ".agents/skills/behavioral-evals/scripts/run.py"


def parser():
    app = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    app.add_argument("--home", default=os.getenv("LLHELPER_EVAL_HOME", DEFAULT_HOME))
    sub = app.add_subparsers(dest="mode", required=True)
    for mode in ("quick", "full", "scenario"):
        p = sub.add_parser(mode, allow_abbrev=False)
        if mode == "scenario":
            p.add_argument("keys", nargs="+")
            p.add_argument("--repeat", type=int, default=1)
        else:
            p.set_defaults(keys=list("BDE" if mode == "quick" else "ABCDE"),
                           repeat=1 if mode == "quick" else 3)
        p.add_argument("--execute", action="store_true", help="Start authorized model sessions")
        p.add_argument("--model", default=MODEL)
        p.add_argument("--reasoning", default=EFFORT, choices=("low", "medium", "high", "xhigh"))
        p.add_argument("--workers", type=int, choices=(1, 2, 3), default=3)
        p.add_argument("--timeout", type=int, default=300)
        p.add_argument("--reason")
    sub.add_parser("history")
    sub.add_parser("rescore").add_argument("id")
    sub.add_parser("recommend")
    sub.add_parser("baseline").add_argument("id", nargs="?")
    sub.add_parser("compare").add_argument("ids", nargs="*")
    p = sub.add_parser("import")
    p.add_argument("source", type=Path)
    p.add_argument("--date", required=True, help="UTC YYYY-MM-DDTHH:MM:SSZ")
    p.add_argument("--cli-version")
    p.add_argument("--original-review", type=Path)
    p = sub.add_parser("review")
    p.add_argument("id")
    p.add_argument("name")
    p.add_argument("file", type=Path)
    return app


def coverage(entries, state, cases):
    result, seen = set(), set()
    for meta, rows in reversed(entries):
        if (meta.get("fingerprint") != state["fingerprint"] or meta["mode"] == "historical"
                or meta["rubric"] != RUBRIC
                or meta["model"] != MODEL or meta["reasoning"] != EFFORT
                or meta["environment"] != sessions.environment()):
            continue
        for key, case in cases.items():
            if key in seen or meta["versions"].get(key) != version(case):
                continue
            group = [r for r in rows if r["scenario"] == key]
            good = (meta["status"] != "blocked" and len(group) == meta["repeat"]
                    and all(r["status"] == "pass" and (r.get("expert") or {}).get("status", "pass") == "pass"
                            for r in group))
            # A short green check can supplement older coverage. A new failure invalidates it.
            if not good or meta["repeat"] >= 3:
                seen.add(key)
                if good:
                    result.add(key)
    return result


def preview(home, entries, cases, repeat, model, effort, workers, *, rubric=RUBRIC):
    count = len(cases) * repeat
    unit = "сессий" if 11 <= count <= 14 else {1: "сессия", 2: "сессии", 3: "сессии", 4: "сессии"}.get(count % 10, "сессий")
    print(f"Сценарии {', '.join(cases)} × {repeat} = {count} {unit}. "
          f"{model}, {effort}, параллельно до {workers}.\nИстория — {home}")
    versions = {k: version(v) for k, v in cases.items()}
    samples = {}
    eligible = []
    for meta, rows in reversed(entries):
        if (meta.get("model"), meta.get("reasoning")) != (model, effort) or meta["status"] == "blocked":
            continue
        if (meta["mode"] != "historical" and meta.get("versions") == versions
                and meta["repeat"] == repeat and meta["rubric"] == rubric):
            eligible.append(meta["id"])
        for k, v in versions.items():
            if k in samples or meta.get("versions", {}).get(k) != v:
                continue
            sample = [r for r in rows if r["scenario"] == k and r["status"] != "blocked"]
            if sample:
                samples[k] = (meta["id"], sample)
    baseline = history.reference(home)
    target = baseline if baseline in eligible else next(iter(eligible), None)
    print("Кандидат для сравнения (проверить CLI и среду) —", target or "нет совместимого эталона")
    if samples.keys() != versions.keys():
        print("Для оценки времени и токенов недостаточно данных.")
        return
    estimates = {}
    for field in ("input_tokens", "output_tokens", "elapsed"):
        values = []
        for k in cases:
            group = [r.get(field) if field == "elapsed" else (r.get("usage") or {}).get(field)
                     for r in samples[k][1]]
            if any(x is None for x in group):
                break
            values.append(median(group))
        else:
            if field == "elapsed":
                estimates[field] = round(sum(max((values * repeat)[i:i+workers])
                                             for i in range(0, len(values)*repeat, workers)))
            else:
                estimates[field] = round(sum(values) * repeat)
    print("Ориентир по медианам без накладных расходов —", ", ".join(
        f"{key} {estimates.get(key, 'unknown')}" for key in ("input_tokens", "output_tokens", "elapsed")),
          "(время в секундах). Источники", ", ".join(sorted({s[0] for s in samples.values()})))


def advisory(root, home, entries, cases):
    changes = recommend.collect(root)
    if not changes:
        return
    advice = recommend.choose(changes, coverage(entries, snapshot(root)[0], cases))
    keys = advice["scenarios"]
    if not (keys or advice["gaps"] or advice["review"]):
        return
    print("🟠 AI HARNESS — РЕКОМЕНДУЕТСЯ ПРОВЕРКА ДО КОММИТА")
    print(advice["reason"], advice["risk"], "Приоритет — " + advice["priority"], sep="\n")
    for item in advice["gaps"] + advice["review"]:
        print("•", item)
    if keys:
        print(advice["learning"])
        repeat = advice["repeat"]
        preview(home, entries, {k: cases[k] for k in keys}, repeat, MODEL, EFFORT, 3)
        mode = ["full"] if keys == list("ABCDE") and repeat == 3 else ["scenario", *keys, "--repeat", str(repeat)]
        cmd = ["python3", "-B", ENTRY]
        if home != Path(DEFAULT_HOME).expanduser().resolve():
            cmd += ["--home", str(home)]
        print(shlex.join(cmd + mode + ["--execute"]))
    print("Проверка ещё не запускалась. Решение о запуске за тобой.")


def main(argv=None):
    args = parser().parse_args(argv)
    root = Path.cwd().resolve()
    if Path(git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve() != root:
        raise ValueError("Запустите из корня LLHelper")
    home = history.directory(root, args.home)
    entries = history.series(home)
    if args.mode in {"compare", "quick", "full", "scenario", "recommend"}:
        cases = catalog()
        entries = [current_view(home, entry, cases) for entry in entries]
    if args.mode == "rescore":
        print(rescore(home, root, history.find(entries, args.id), catalog()) / "report.md")
    elif args.mode == "history":
        print(home / "index.md")
        for meta, _ in entries:
            print(meta["id"], meta["mode"], meta["status"], meta.get("reason"))
        print("Baseline —", history.reference(home) or "не выбран")
    elif args.mode == "baseline":
        if args.id:
            history.set_baseline(home, history.find(entries, args.id))
        print(history.reference(home) or "не выбран")
    elif args.mode == "compare":
        if len(args.ids) > 2:
            raise ValueError("Укажите не более двух ID")
        print(history.comparison(home, entries, args.ids))
    elif args.mode == "review":
        history.annotate(home, history.find(entries, args.id), args.name, history.read(args.file))
        print(home / "runs" / args.id / "report.md")
    elif args.mode == "import":
        original = history.read(args.original_review) if args.original_review else None
        path = legacy(home, root, args.source, catalog(), args.date, args.cli_version, original)
        print(path / "report.md")
        return int(history.read(path / "metadata.json")["status"] == "blocked")
    elif args.mode == "recommend":
        advisory(root, home, entries, cases)
    else:
        all_cases = cases
        if len(set(args.keys)) != len(args.keys) or not set(args.keys) <= all_cases.keys():
            raise ValueError("Выберите уникальные ID из " + ", ".join(all_cases))
        if not 1 <= args.repeat * len(args.keys) <= 30 or not 1 <= args.timeout <= 900:
            raise ValueError("Допустимо 1–30 сессий, тайм-аут 1–900 секунд")
        cases = {k: all_cases[k] for k in args.keys}
        preview(home, entries, cases, args.repeat, args.model, args.reasoning, args.workers)
        if not args.execute:
            print("Предпросмотр. Модель не запускалась. После согласования добавьте --execute.")
            return 0
        meta = dict(date=history.now(), mode=args.mode, reason=args.reason or args.mode,
                    versions={k: version(v) for k, v in cases.items()}, repeat=args.repeat,
                    model=args.model, reasoning=args.reasoning, environment=sessions.environment(),
                    rubric=RUBRIC, cost=None)
        status = sessions.execute(home, root, meta, cases, args.workers, args.timeout)
        return {"blocked": 2, "fail": 1, "needs_review": 3, "pass": 0}[status]
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError, KeyError) as error:
        print(f"Ошибка — {error}", file=sys.stderr)
        sys.exit(2)
