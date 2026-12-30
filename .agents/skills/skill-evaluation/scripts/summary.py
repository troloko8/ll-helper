"""Russian chat view and separate private evidence for the permanent skill set."""
from collections import defaultdict
from pathlib import Path

import efficiency as eff

STRUCTURE = ("Формат SKILL.md", "Название", "Описание", "Ответственность и вызов",
             "Входные данные", "Порядок работы", "Справочники и скрипты",
             "Условия остановки", "Формат результата")
TASK = dict(E="Явный вызов", P="Автовыбор", N="Соседний запрос", S="Остановка")
EXPECTED = dict(explicit="по имени", implicit="автоматически", skip="пропустить", unknown="UNKNOWN")
OBSERVED = dict(used="применена", skipped="пропущена", unknown="UNKNOWN")
LEVEL = dict(critical="критическая", high="высокая", medium="средняя", low="низкая")
METRICS = dict(input_tokens="вход", cached_input_tokens="кэш", uncached_input_tokens="без кэша",
               output_tokens="выход", elapsed="время", commands="команды", calls="вызовы",
               reads="лишние чтения", repeats="повторы", tools="лишние действия", cost="стоимость")


def flat(value):
    return " ".join(str(value).split()).replace("|", "&#124;")


def table(headers, rows):
    def line(values):
        return "| " + " | ".join(map(flat, values)) + " |"
    return [line(headers), line(["---"] * len(headers)), *map(line, rows), ""]


def num(value):
    if value is None:
        return "?"
    return (f"{value:,}" if type(value) is int else f"{value:.3f}").replace(",", " ").replace(".", ",")


def overview(data):
    meta, cases = data["meta"], data["review"]["cases"]
    order = data["entries"]
    behavior = [cases[k]["behavior"] for k in order]
    structure = [s["status"] for s in data["structure"]]
    status = eff.worst(r["status"] for r in data["efficiency"].values())
    critical = sum(e["severity"] == "critical" for e in data["errors"])
    version = " ".join(f"{k}{data['entries'][k]['version']}" for k in order)
    mode = "Новая серия" if data["fresh"] else "Разбор сохранённых данных"
    other = "".join(f", {structure.count(s)} {s}" for s in eff.PRIORITY[:-1] if s in structure)
    lines = [f"# {meta['reason']}", "",
             f"**Структура {structure.count('PASS')}/9 PASS{other}** · Сценарии {behavior.count('PASS')}/{len(behavior)} PASS, "
             f"{behavior.count('FAIL')} FAIL · Критических ошибок {critical} · Efficiency **{status}**",
             "", f"{mode} · {meta['date'][:10]} · Git {meta['sha'][:10]} · версии {version} · "
             f"{meta['model']} {meta['reasoning']} · без модели-судьи", ""]
    for label, keys in [("BLOCKED", [k for k in order if cases[k]["behavior"] == "BLOCKED"]),
                        ("UNKNOWN", [k for k in order if cases[k]["behavior"] == "UNKNOWN"
                                     and "criteria" in cases[k]]),
                        ("Не оценены", [k for k in order if "criteria" not in cases[k]])]:
        if keys:
            lines.append(f"{label} — {', '.join(keys)}.")
    overall = eff.worst([*behavior, *structure, status])
    conclusion = {"BLOCKED": "Есть заблокированные проверки. Общий вывод ограничен.",
                  "FAIL": ("Есть подтверждённые ошибки. Требуются исправления." if data["fresh"] else
                           "В проверенной версии есть ошибки. Результат относится к сохранённой серии."),
                  "WARN": "Есть предупреждения, которые требуют разбора.",
                  "UNKNOWN": "Для полного вывода не хватает данных.",
                  "PASS": "Все проверенные требования выполнены."}
    if overall == "FAIL" and all(row["Outcome"] == "PASS" for row in data["matrix"].values()):
        missed = [key for key in ("Process", "Style") if any(
            row[key] == "FAIL" for row in data["matrix"].values())]
        if missed:
            conclusion["FAIL"] = "Все задачи решены. Есть нарушения " + {
                ("Process",): "процедуры.", ("Style",): "формата ответа.",
                ("Process", "Style"): "процедуры и формата ответа."}[tuple(missed)]
    lines += [conclusion[overall], ""]
    return lines


def resource_row(key, resources, delta):
    cost = resources["cost"]
    money = f"{cost['amount']} {cost['currency']}" if cost else "?"
    return [key, *(num(resources[k]) for k in eff.RESOURCES[:4]), eff.percent(delta.get("input_tokens")),
            num(resources["elapsed"]), eff.percent(delta.get("elapsed")), num(resources["commands"]),
            num(resources["calls"]), " / ".join(num(resources[k]) for k in eff.RESOURCES[7:]), money]


def performance(data):
    results = data["efficiency"]
    order = data["entries"]
    lines = ["## 5. Эффективность и ресурсы", "", "Пороги LLHelper. Покрытие учитывает измеренные критерии.", ""]
    scores = []
    for i, (key, label) in enumerate(eff.LABELS.items(), 1):
        cells = [results[k]["cells"][key]["status"] for k in order]
        scores.append([f"5.{i} {label}", *cells, eff.worst(cells)])
    count = len(eff.LABELS)
    scores.append(["Покрытие", *(f"{results[k]['coverage']}/{count}" for k in order),
                   f"{sum(v['coverage'] for v in results.values())}/{count * len(order)}"])
    lines += table(["Критерий", *order, "Итог"], scores)
    warnings = defaultdict(list)
    rows = []
    for k in order:
        result = results[k]
        delta = {f: result["cells"][f]["percent"] for f in eff.LIMITS}
        rows.append(resource_row(k, result["resources"], delta))
        for warning in result["warnings"]:
            warnings[warning].append(k)
        if result["missing_metrics"]:
            gaps = ", ".join(METRICS[f] for f in result["missing_metrics"])
            warnings[f"Нет данных · {gaps}."].append(k)
        if result["missing"]:
            numbers = ", ".join("5." + str(i) for i, m in enumerate(eff.LABELS, 1) if m in result["missing"])
            warnings[f"Не оценены критерии {numbers}."].append(k)
        for metric, value in result["budgets"].items():
            cap = data["notes"]["cases"][k]["budget"][metric]
            if metric == "cost":
                cap = f"{cap['amount']} {cap['currency']}"
            warnings[f"Жёсткий лимит · {METRICS[metric]} ≤ {cap} · {value}."].append(k)
        if result.get("diagnostic"):
            signal = result["diagnostic"]
            warnings[f"Входные токены относительно прошлой серии {eff.percent(signal['percent'])}. "
                     "Разовое наблюдение, оценка не меняется."].append(k)
        if result["baseline_size"]:
            warnings[f"Эталон {result['baseline_kind']} · {result['baseline_size']} запусков."].append(k)
    rows.append(resource_row("Сумма", **data["total"]))
    lines += table(["Случай", "Вход", "Кэш", "Без кэша", "Выход", "Δ вход", "Секунды",
                    "Δ время", "Команды ≈", "Вызовы", "Лишние¹", "Стоимость"], rows)
    lines += [f"По часам {num(data['meta'].get('wall_seconds'))} с. "
              f"Сумма сессий {num(data['total']['resources']['elapsed'])} с.",
              "", "¹ Чтения / повторы команд / действия инструментов. Знак ? означает отсутствие данных.", ""]
    if any(r["baseline_size"] for r in results.values()):
        lines += ["Δ к эталону по медиане от трёх замеров, иначе по текущей точке. "
                  "Итоговая Δ рассчитана по суммам сравниваемых значений.", ""]
    if data["meta"].get("wall_seconds") is None:
        warnings["Не измерено общее время серии."] = ["Серия"]
    lines.extend(f"- {', '.join(keys)} — {flat(message)}" for message, keys in warnings.items())
    return lines + [""]


def render(data):
    meta, review, notes = data["meta"], data["review"], data["notes"]
    order = data["entries"]
    lines = overview(data) + ["## 1. Структура skill", ""]
    lines += table(["№", "Критерий", "Статус", "Комментарий"],
                   [[i, label, cell["status"], cell["comment"]]
                    for i, (label, cell) in enumerate(zip(STRUCTURE, data["structure"]), 1)])
    policy = meta["policy"]
    intent = {"automatic": "Ожидается автовыбор", "explicit-only": "Ожидается только явный вызов",
              "unknown": "Ожидание не определено"}[review["expected_mode"]]
    source = "по умолчанию" if policy["source"].startswith("default") else policy["source"]
    lines += ["## 2. Поведенческие сценарии", "",
              f"{intent}. Codex allow_implicit_invocation="
              f"{str(policy['allow_implicit_invocation']).lower()} ({source}). Git чистый, только чтение.", ""]
    rows = []
    for k in order:
        case = review["cases"][k]
        note = notes.get("cases", {}).get(k, {})
        task = note.get("task", data["entries"][k]["prompt"])
        fallback = {"PASS": "Требования выполнены", "FAIL": "Есть пропуски в выполнении",
                    "UNKNOWN": "Нет итоговой оценки", "BLOCKED": "Проверка заблокирована"}
        result = note.get("outcome") or fallback[case["behavior"]]
        rows.append([f"{k} · {TASK[k]} · {task}", f"{case['behavior']} · {EXPECTED[case['expected']]} → "
                     f"{OBSERVED[case['observed']]} · {result}"])
    if meta.get("waiver"):
        rows.append([f"S · {TASK['S']}", f"N/A · {meta['waiver']}"])
    lines += table(["Сценарий", "Результат"], rows)
    lines += ["## 3. Четыре направления OpenAI", ""]
    matrix = []
    for i, key in enumerate(("Outcome", "Process", "Style", "Efficiency"), 1):
        cells = [data["matrix"][k][key] for k in order]
        matrix.append([f"3.{i} {key}", *cells, eff.worst(cells)])
    lines += table(["Направление", *order, "Итог"], matrix)
    lines += ["## 4. Подтверждённые ошибки", ""]
    lines.extend(f"- {e['case']} · FAIL · {LEVEL[e['severity']]} критичность. {flat(e['impact'])}"
                 for e in data["errors"])
    if not data["errors"]:
        lines.append("Подтверждённых ошибок в сценариях нет.")
    lines += [""] + performance(data) + ["## 6. Рекомендации", ""]
    for i, item in enumerate(notes.get("recommendations", []), 1):
        lines.append(f"{i}. {flat(item['action']).rstrip('.')} ({', '.join(item['criteria'])}).")
    if not notes.get("recommendations"):
        lines.append("Рекомендации не сформированы.")
    return "\n".join(lines + ["", "[Подробный приватный отчёт](details.md)", ""])


def _log(folder, key, turn):
    suffix = f".t{turn}" if turn > 1 else ""
    return folder / "logs" / f"{key}1{suffix}.jsonl"


def _link(folder, key, event):
    prefix, _, line = event.partition("L")
    path = _log(folder, key, int(prefix[1:]) if prefix else 1)
    return f"[{event}](<{path}#L{line}>)"


def details(data):
    folder = Path(data["folder"])
    lines = [f"# Доказательства · {data['meta']['id']}", "",
             f"Методика {data['meta']['rubric']} · {data['rules']} · "
             f"ревизия {data['meta']['sha']}", "",
             "[Сводка](summary.md) · [Решения, измерения и основания](assessment.json)",
             "Выводы относятся к зафиксированным критериям. Сохраняйте эту копию вместе с историей серии.",
             f"[Технический отчёт](<{folder}/report.md>) · [Замеры](<{folder}/metrics.json>) · "
             f"[Исходная оценка](<{data['reviewed']}>) · [Критерии](<{folder}/logs/criteria.json>)", "",
             "## Основания проверки структуры", ""]
    for i, cell in enumerate(data["structure"], 1):
        lines.append(f"- 1.{i} · {cell['status']} · {flat(cell.get('source', 'нет данных'))}")
    for k, entry in data["entries"].items():
        case = data["review"]["cases"][k]
        note = data["notes"].get("cases", {}).get(k, {})
        lines += ["", f"## {k} · {case['behavior']} · техническая оценка чтения {case['reading']}", ""]
        for turn, prompt in enumerate([entry["prompt"], *entry.get("turns", [])], 1):
            if turn > 1 and "events" in case and not any(
                    label.startswith(f"T{turn}L") for label in case["events"]):
                lines += ["Оставшиеся реплики не отправлялись после подтверждённого нарушения.", ""]
                break
            path = _log(folder, k, turn)
            lines += [f"> {flat(prompt)}", "", f"[Журнал](<{path}>) · [Запуск](<{path.with_suffix('.meta')}>)", ""]
        lines += [entry["workflow"], "", entry["result"], "", entry["format"], ""]
        for key, cell in case.get("criteria", {}).items():
            links = " ".join(_link(folder, k, e) for e in cell["events"])
            lines.append(f"- {key} · {cell['status']} · {links} · {flat(cell['reason'])}")
        for key, label in eff.LABELS.items():
            cell = data["efficiency"][k]["cells"][key]
            reason = ""
            if note.get(key) and key not in eff.LIMITS:
                links = " ".join(_link(folder, k, e) for e in note[key]["events"])
                reason = links + " · " + flat(note[key]["reason"])
            elif cell.get("percent") is not None:
                current = data["efficiency"][k]["resources"][key]
                reason = (f"эталон {num(cell['baseline'])} · текущий замер {num(current)} "
                          f"({eff.percent(cell['current_percent'])})")
                if cell["n"] >= 3:
                    reason += (f" · медиана по {cell['n']} замерам {num(cell['value'])} "
                               f"({eff.percent(cell['percent'])})")
            lines.append(f"- {label} · {cell['status']} · {reason or 'нет данных'}")
            for extra in (note.get(key) or {}).get("extra", []):
                lines.append(f"  - {_link(folder, k, extra['event'])} · {flat(extra['reason'])}")
    if data["meta"].get("waiver"):
        lines += ["", "## S · N/A", "", flat(data["meta"]["waiver"])]
    if data["notes"].get("findings"):
        lines += ["", "## Наблюдения о проекте", ""]
        lines.extend("- " + flat(x) for x in data["notes"]["findings"])
    return "\n".join(lines) + "\n"
