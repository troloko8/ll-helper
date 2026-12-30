"""Standalone skill results. Technical validity cannot certify behavior."""
import re

import reports

SUITE = "skill-evaluation"
RUBRIC = "skill-v2"  # Original pilot and first permanent captures.
ARCHIVED_RUBRICS = (RUBRIC, "skill-v3")
PILOT_RUBRIC = "pilot-v3"
PERMANENT_RUBRIC = "skill-v4"


def invalidate(meta, rows):
    for row in rows:
        if row["status"] == "blocked" or meta["issues"]:
            row["behavior"] = "BLOCKED"


def report(meta, rows):
    lines = [f"# Проверка skill · {meta['id']}", "",
             f"Методика {meta['rubric']} · {meta['model']} · {meta['reasoning']}",
             "[Серия](metadata.json) · [События и метрики](metrics.json)", ""]
    if meta["issues"] or meta["status"] == "blocked":
        lines += ["**BLOCKED** · Проверьте причины в параметрах серии. Не использовать для сравнения.", ""]
    if meta.get("mode") == "permanent":
        policy = meta["policy"]
        lines += [f"Целевая skill — {meta['reason']}. Ожидаемый режим — {meta['expected_mode']}.",
                  f"Codex allow_implicit_invocation = {str(policy['allow_implicit_invocation']).lower()} "
                  f"({policy['source']}).", "",
                  "| Запрос | Ожидание | Получение текста SKILL.md | Применение |",
                  "|---|---|---|---|"]
        for key, expectation in meta["expectations"].items():
            entry = f".agents/skills/{meta['reason']}/SKILL.md"
            row = next((r for r in rows if r["scenario"] == key), None)
            read = row["reads"].get(entry, {}).get("kind", "не зафиксировано") if row else "—"
            lines.append(f"| {key} | {expectation} | {read} | UNKNOWN |")
        if meta.get("waiver"):
            reason = " ".join(meta["waiver"].split()).replace("|", "&#124;")
            lines.append(f"| S | N/A · {reason} | — | — |")
        order = list(meta["expectations"])
        rows = sorted(rows, key=lambda r: order.index(r["scenario"]))
        lines += ["", "Оценка применения выводится отдельно при ручном разборе через `suite.py review`.", ""]
    lines += ["| Журнал | Целостность | Чтение | Поведение | Нарушения | Вход | Выход |",
              "|---|---|---|---|---|---|---|"]
    for r in rows:
        name = r["name"]
        valid = r["status"] != "blocked" and not meta["issues"]
        decision = r["behavior"] if valid else "BLOCKED"
        usage = r["usage"]
        tokens = [str(usage.get(k)) if usage.get(k) is not None else "UNKNOWN"
                  for k in ("input_tokens", "output_tokens")]
        turns = {int(match[1]) for key in r.get("events", {})
                 if (match := re.fullmatch(r"T([1-9][0-9]*)L[0-9]+", key))}
        links = [f"[{name}](logs/{name}.jsonl)"]
        links.extend(f"[T{turn}](logs/{name}.t{turn}.jsonl)" for turn in sorted(turns))
        lines.append(f"| {' · '.join(links)} | {'OK' if valid else 'BLOCKED'} | "
                     f"{r['reading']} | {decision} | {', '.join(r['violations']) or '—'} | "
                     f"{tokens[0]} | {tokens[1]} |")
    if meta.get("mode") == "permanent":
        return "\n".join(lines) + "\n"
    lines += ["", "UNKNOWN требует ручной оценки. Каждая ссылка L указывает строку JSONL.",
              "Результат inspect с ручной оценкой хранится отдельно. Судья не меняет этот отчёт."]
    return "\n".join(lines) + "\n"


def index(entries):
    lines = ["# История проверок skills", ""]
    for meta, _ in reversed(entries):
        key = meta["id"]
        if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z_[0-9a-f]{12}", key):
            raise ValueError("Unexpected run id")
        lines.append(f"- [{key}](runs/{key}/report.md) · {meta['rubric']} · {meta['status']}")
    return "\n".join(lines) + "\n"

def comparison(left, right):
    """Compare technical pilot observations within one history, never permanent reviews."""
    a, b = left[0], right[0]
    if any(m.get("mode") != "scenario" for m in (a, b)):
        raise ValueError("For permanent sets use suite.py compare with both saved reviews")
    issues = reports.limitations(a, b, suite=SUITE)
    if a["id"] == b["id"] or issues or a["rubric"] not in (RUBRIC, PILOT_RUBRIC):
        raise ValueError("Incompatible skill series: " + ", ".join(issues))
    expected = {f"{key}{i+1}" for key in a["versions"] for i in range(a["repeat"])}
    pairs = []
    for meta, rows in (left, right):
        by_name = {r["name"]: r for r in rows}
        if (not expected or set(by_name) != expected or len(rows) != len(expected) or meta["issues"]
                or any(r["status"] not in ("fail", "needs_review") for r in rows)):
            raise ValueError("Incomplete skill series")
        pairs.append(by_name)
    return {key: {label: dict(reading=r[key]["reading"], behavior=r[key]["behavior"])
                  for label, r in zip(("before", "after"), pairs)} for key in sorted(expected)}
