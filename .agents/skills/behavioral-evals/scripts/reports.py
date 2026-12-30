"""Render local Markdown and comparison data without running any tools."""

import html
import math
from collections import Counter
from statistics import median
from urllib.parse import quote


SUITE = "behavioral-evals"


def _cell(value):
    if value is None:
        return "unknown"
    if isinstance(value, float):
        return f"{value:.2f}".rstrip("0").rstrip(".")
    text = html.escape(" ".join(str(value).splitlines()), quote=False)
    for char in "\\|[]`*":
        text = text.replace(char, "\\" + char)
    return text


def _list(values):
    return ", ".join(map(_cell, values)) if values else "—"


def _link(value, prefix="", suffix=""):
    return f"[{_cell(value)}]({prefix}{quote(str(value), safe='')}{suffix})"


def _table(title, rows):
    return ["| " + " | ".join(row) + " |" for row in [title, ["---"] * len(title), *rows]] + [""]


def _number(value):
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


def _aggregate(values, op=sum):
    # Incomplete usage is not a smaller bill. Do not silently drop unknown samples.
    return op(values) if values and all(map(_number, values)) else None


def _quality(row):
    return (row.get("expert") or {}).get("quality")


def _summarize(rows):
    confirmed = [r for r in rows if r.get("status") in ("pass", "fail", "needs_review")]
    out = {"runs": len(rows), "pass": sum(r.get("status") == "pass" for r in rows),
           "blocked": len(rows) - len(confirmed),
           "needs_review": sum(r.get("status") == "needs_review" for r in rows),
           "fail": sum(r.get("status") == "fail" for r in rows)}
    for key in ("missing", "extra", "repeats", "required"):
        out[key] = _aggregate([len(r[key]) if isinstance(r.get(key), list) else None for r in confirmed])
    out["pass_rate"] = 100 * out["pass"] / len(confirmed) if confirmed else None
    out["details"] = {
        key: dict(Counter(path for r in confirmed for path in (r.get(key) or [])))
        for key in ("missing", "extra", "repeats")
    }
    out["coverage"] = None
    if out["required"] and out["missing"] is not None and not any(r.get("unavailable") for r in confirmed):
        out["coverage"] = 100 * (out["required"] - out["missing"]) / out["required"]
    for key in ("elapsed", "input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens"):
        values = [(r if key == "elapsed" else r.get("usage") or {}).get(key) for r in rows]
        out[key] = _aggregate(values)
        out["median_" + key] = _aggregate(values, median)
    out["median_quality"] = _aggregate([_quality(r) for r in rows], median)
    out["reviews"] = {r["name"]: {"status": r["expert"].get("status"), "quality": _quality(r)}
                      for r in rows if r.get("expert")}
    return out


def _groups(rows):
    return {"all": _summarize(rows), **{
        key: _summarize([r for r in rows if r["scenario"] == key])
        for key in sorted({r["scenario"] for r in rows})
    }}


def _scope(key):
    return "Вся серия" if key == "all" else _cell(key)


def _evidence(name, event, logs):
    line = event.get("line")
    label = _link(line, f"{logs}{quote(name, safe='')}.jsonl#L") if line else "?"
    length = f" ({event['chars']}/{event['total']} зн.)" if "chars" in event else ""
    return f"{label} {_cell(event.get('kind'))} {_cell(event.get('ranges', ''))}{length}"


def report(meta, rows):
    """Render runs/<id>/report.md. Keep expert judgements separate from trace evidence."""
    groups = _groups(rows)
    totals = groups["all"]
    lines = [f"# Проверка поведения Codex · {_cell(meta['id'])}", "",
             f"**{_cell(meta.get('status'))}** · {_cell(meta.get('date'))} · {_cell(meta.get('mode'))}",
             "", _cell(meta.get("reason")), "",
             f"Git `{_cell(meta.get('sha'))}` · Содержимое `{_cell(meta.get('fingerprint'))}`",
             "", f"Модель {_cell(meta.get('model'))} · Reasoning {_cell(meta.get('reasoning'))} · CLI {_cell(meta.get('cli'))}",
             "", f"Время серии {_cell(meta.get('wall_seconds'))} с. Сумма длительностей {_cell(totals['elapsed'])} с.",
             "", "[Параметры](metadata.json) · [Метрики](metrics.json) · [История](../../index.md)", ""]
    logs = "logs/"
    if meta.get("rescore"):
        run = "../../runs/" + quote(meta["id"], safe="") + "/"
        logs = run + "logs/"
        lines += [f"Пересчёт от {_cell(meta['rescored_at'])} по методике {_cell(meta['rubric'])}. "
                  f"[Первоначальный отчёт]({run}report.md) и исходные экспертные оценки сохранены. "
                  "Замечания эксперта относятся к первоначальной проверке.", ""]
    if meta.get("mode") == "historical" or meta.get("historical_review"):
        lines += ["Исторический импорт. [Исходные оценки](metadata.json) отделены от пересчёта журналов.", ""]
        original = meta.get("historical_review") or {}
        if isinstance(original, dict) and original:
            lines += [f"Первоначальный отчёт — оценка архитектуры {_cell(original.get('architecture'))}/10, "
                      f"полнота {_cell(original.get('coverage_percent'))}%, "
                      f"время серии {_cell(original.get('wall_seconds'))} с.", ""]
    lines.extend(f"- {_cell(issue)}" for issue in meta.get("issues", []))
    lines += ["", "## Автоматические проверки", "",
              "Статус отражает проверку журналов. Оценка ответа выполняется отдельно. Полнота учитывает обязательные документы в доступных для оценки запусках. "
              "При нулевом знаменателе и для неизвестных величин выводится unknown.", ""]
    lines += _table(["Сценарий", "Запуски", "pass", "fail", "blocked", "needs_review",
                     "Полнота, %", "Пропуски", "Лишние", "Повторы", "Медиана, с", "Медиана input", "Медиана output"],
                    [[_scope(k)] + [_cell(s[v]) for v in (
                        "runs", "pass", "fail", "blocked", "needs_review", "coverage", "missing",
                        "extra", "repeats", "median_elapsed", "median_input_tokens", "median_output_tokens")]
                     for k, s in groups.items()])
    lines += ["## Расход по журналам", "",
              "Cached входит в input. Токены отражают весь сеанс. Размер стартовых инструкций показан отдельно.", ""]
    usage_keys = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")
    usage_rows = [[_link(r["name"], logs, ".jsonl"),
                   *[_cell(r.get(k)) for k in ("status", "calls", "commands", "elapsed")],
                   *[_cell((r.get("usage") or {}).get(k)) for k in usage_keys]] for r in rows]
    usage_rows.append(["Всего", "—", *[_cell(_aggregate([r.get(k) for r in rows])) for k in ("calls", "commands")],
                       _cell(totals["elapsed"]), *[_cell(totals[k]) for k in usage_keys]])
    lines += _table(["Журнал", "Статус", "Вызовы", "Команды", "Секунды", "Input", "Cached", "Output", "Reasoning"], usage_rows)
    if totals["input_tokens"] is not None and totals["cached_input_tokens"] is not None:
        net = totals["input_tokens"] - totals["cached_input_tokens"]
        if net >= 0:
            lines += [f"Input без кеша — {net}.", ""]
    lines += [f"Стоимость серии — {_cell(meta.get('cost'))}.", "", "## Стартовый контекст", ""]
    auto = meta.get("automatic") or {}
    if auto:
        lines += _table(["Каталог", "Инструкции", "Навыки", "Байты", "Read-only", "Память",
                         "Запрет делегирования", "Лишние инструкции"],
                        [[_cell(k), _list(v.get("owners")), _list(v.get("skills")),
                          *[_cell(v.get(f)) for f in ("bytes", "read_only", "memory", "delegation_guard")],
                          _list(v.get("unexpected"))] for k, v in auto.items()])
    else:
        lines += ["Данные prompt-input отсутствуют.", ""]
    lines += ["## Экспертная проверка", ""]
    reviews = [[_cell(r["name"]), *[_cell(r["expert"].get(k)) for k in ("status", "quality", "evidence", "notes")]]
               for r in rows if r.get("expert")]
    lines += _table(["Запуск", "Статус", "Качество", "Доказательства", "Комментарий"], reviews) if reviews else [
        "Оценки отсутствуют. Применение правил и качество ответа проверяются отдельно по журналам.", ""]
    lines += ["## Доказательства по запускам", "",
              "Ссылки ведут на строки JSONL. Диапазоны указывают строки исходника. "
              "Частичное совпадение не доказывает получение полного текста.", ""]
    for r in rows:
        name = r["name"]
        lines += [f"### {_cell(name)} · {_cell(r.get('thread_id'))}", ""]
        if r.get("instruction_bytes") is not None:
            lines.append(f"- Подтверждённые строки AGENTS и .agents без повторов и переносов — {r['instruction_bytes']} Б")
        for field, title in (("required", "Обязательные"), ("missing", "Пропущены"),
                             ("conditional", "Условные источники"),
                             ("unavailable", "Неизвестные источники"), ("extra", "Лишние"),
                             ("repeats", "Повторы"), ("partial_repeats", "Пересечения"),
                             ("skills", "Навыки"), ("references", "Справочники")):
            if r.get(field):
                lines.append(f"- {title} — {_list(r[field])}")
        for target, alternatives in r.get("alternatives", {}).items():
            for source in alternatives:
                lines.append(f"- Факт для {_cell(target)} также подтверждён в "
                             f"{_cell(source['source'])} · {_cell(source['ranges'])}. "
                             "Учитывается отдельно от чтения обязательного правила.")
        for field in ("issues", "warnings"):
            lines.extend(f"- {_cell(issue)}" for issue in r.get(field, []))
        lines.append("")
        if r.get("reads"):
            lines += _table(["Файл", "Получено", "Журнал и строки исходника", "Недостающие фрагменты"],
                            [[_cell(path), _cell(read.get("kind")),
                              " · ".join(_evidence(name, e, logs) for e in read.get("evidence", [])), _list(read.get("absent"))]
                             for path, read in sorted(r["reads"].items())])
    return "\n".join(lines).strip() + "\n"


def index(series):
    lines = ["# История проверок Codex", ""]
    entries = []
    for meta, rows in sorted(series, key=lambda pair: pair[0]["date"], reverse=True):
        totals = _summarize(rows)
        entries.append([_cell(meta["date"]), _link(meta["id"], "runs/", "/report.md"),
                        _cell(meta.get("reason")), _cell((meta.get("sha") or "")[:9] or None),
                        _cell(meta.get("model")), _cell(meta.get("mode")), _list(sorted(meta.get("versions") or {})),
                        _cell(meta.get("status")), f"{totals['pass']}/{len(rows)}" if rows else "unknown",
                        _cell(totals["input_tokens"]), _cell(totals["output_tokens"]), _cell(meta.get("wall_seconds"))])
    lines += _table(["Дата UTC", "Серия", "Причина", "Git", "Модель", "Режим", "Набор", "Статус",
                     "pass / всего", "Input", "Output", "Секунды"], entries)
    return "\n".join(lines)


def limitations(left_meta, right_meta, *, suite=SUITE):
    """A changed Git SHA or content fingerprint is expected in a before/after test."""
    issues = []
    if any(m.get("suite", SUITE) != suite for m in (left_meta, right_meta)):
        raise ValueError("Incompatible evaluation suite")
    for key, title in (("model", "Модель"), ("reasoning", "Reasoning"), ("cli", "CLI"),
                       ("environment", "Среда"), ("versions", "Сценарии и версии"),
                       ("rubric", "Методика"), ("repeat", "Число повторов")):
        a, b = left_meta.get(key), right_meta.get(key)
        missing_version = key == "versions" and any(
            not isinstance(v, dict) or any(not ver or ver == "unknown" for ver in v.values()) for v in (a, b)
        )
        if not a or not b or "unknown" in (a, b) or missing_version:
            issues.append(f"{title} — недостаточно данных")
        elif a != b:
            issues.append(f"{title} — различия между сериями")
    for meta in (left_meta, right_meta):
        if meta.get("mode") == "historical":
            issues.append(f"{meta['id']} — исторический импорт")
        if meta.get("status") not in ("pass", "fail", "needs_review"):
            issues.append(f"{meta['id']} — серия недостоверна или не завершена")
    return issues


def compare(left, right, changes=None):
    """Return comparison data and comparisons/<id>/report.md, with no history mutation."""
    a, b = left[0], right[0]
    notes = limitations(a, b)
    for meta, rows in (left, right):
        expected = {k: meta.get("repeat") for k in meta.get("versions") or {}}
        observed = Counter(r["scenario"] for r in rows)
        if expected != observed or not rows or any(
                r.get("status") not in ("pass", "needs_review", "fail") or r.get("leakage") for r in rows):
            notes.append(f"{meta['id']} — неполный набор запусков")
    before, after = _groups(left[1]), _groups(right[1])
    lines = ["# Сравнение проверок Codex", ""]
    reviews = []
    for label, meta, groups in (("До", a, before), ("После", b, after)):
        link = (_link(meta["rescore"], "../../rescores/", "/report.md") if meta.get("rescore")
                else _link(meta["id"], "../../runs/", "/report.md"))
        lines += [f"{label} — {link} · методика {_cell(meta.get('rubric'))} · "
                  f"Git `{_cell(meta.get('sha'))}` · Содержимое `{_cell(meta.get('fingerprint'))}`", ""]
        directory = quote(meta["id"], safe="")
        for name, review in groups["all"]["reviews"].items():
            reviews.append([label, _link(name, f"../../runs/{directory}/reviews/", ".json"),
                            _cell(review["status"]), _cell(review["quality"])])
    lines += ["Изменения файлов между снимками — " + (_list(changes) if changes is not None else "unknown"), ""]
    if notes:
        lines += ["**Ограниченное сравнение. Разницы не рассчитываются.**", "",
                  *[f"- {_cell(issue)}" for issue in notes], ""]
    elif any(meta.get("status") == "needs_review" for meta in (a, b)):
        lines += ["Предварительное сравнение технических метрик. Требуется экспертная проверка.", ""]
    if reviews:
        lines += ["## Экспертные оценки на момент сравнения", "",
                  "Оценки могут быть добавлены после пересчёта. Технические статусы приведены отдельно.", ""]
        lines += _table(["Серия", "Запуск", "Статус", "Качество"], reviews)
    results = {}
    for key in dict.fromkeys([*before, *after]):
        previous, current = before.get(key, {}), after.get(key, {})
        delta = {}
        table = []
        for metric, title in (("runs", "Запуски"), ("pass", "pass"),
                              ("pass_rate", "Технические pass среди незаблокированных, %"), ("fail", "fail"),
                              ("blocked", "blocked"), ("needs_review", "needs_review"), ("coverage", "Полнота, %"),
                              ("missing", "Пропуски"), ("extra", "Лишние"), ("repeats", "Повторы"),
                              ("median_elapsed", "Медиана времени, с"), ("median_input_tokens", "Медиана input"),
                              ("median_cached_input_tokens", "Медиана cached"), ("median_output_tokens", "Медиана output"),
                              ("median_reasoning_output_tokens", "Медиана reasoning"),
                              ("median_quality", "Экспертное качество, медиана")):
            old, new = previous.get(metric), current.get(metric)
            change = new - old if not notes and _number(new) and _number(old) else None
            delta[metric] = change
            table.append([title, _cell(old), _cell(new), _cell(change)])
        results[key] = {"before": previous, "after": current, "delta": delta}
        lines += [f"## {_scope(key)}", ""]
        if key != "all":
            for label, (meta, rows) in (("До", left), ("После", right)):
                directory = quote(meta["id"], safe="")
                evidence = [_link(r["name"], f"../../runs/{directory}/logs/", ".jsonl")
                            for r in rows if r["scenario"] == key]
                if evidence:
                    lines += [f"{label} — " + " · ".join(evidence), ""]
        lines += _table(["Показатель", "До", "После", "Разница"], table)
        if key != "all":
            for category, label in (("missing", "Пропуски"), ("extra", "Лишние"), ("repeats", "Повторы")):
                old = previous.get("details", {}).get(category, {})
                new = current.get("details", {}).get(category, {})
                for path in sorted(old.keys() | new.keys()):
                    a_count = old.get(path, 0) if previous.get(category) is not None else None
                    b_count = new.get(path, 0) if current.get(category) is not None else None
                    lines.append(f"- {label} · {_cell(path)} · до {_cell(a_count)} · после {_cell(b_count)}")
            lines.append("")
    return ({"left": a["id"], "right": b["id"], "changed_files": changes, "rescores": [a.get("rescore"), b.get("rescore")],
             "limitations": notes, "groups": results},
            "\n".join(lines))
