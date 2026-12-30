"""Project-specific resource criteria for one permanent scenario. No storage or launches."""
from decimal import Decimal
from math import isfinite
from statistics import median

PRIORITY = ("BLOCKED", "FAIL", "WARN", "UNKNOWN", "PASS")
LIMITS = {"input_tokens": (15, 30), "elapsed": (20, 40)}
LABELS = {"reads": "Лишние чтения", "repeats": "Бессмысленные повторы команд",
          "tools": "Использование инструментов", "input_tokens": "Рост входных токенов",
          "elapsed": "Рост времени"}
RESOURCES = ("input_tokens", "cached_input_tokens", "uncached_input_tokens", "output_tokens",
             "elapsed", "commands", "calls", "reads", "repeats", "tools")
RULES = "efficiency-v2"


def worst(statuses):
    return min(statuses, key=PRIORITY.index, default="UNKNOWN")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def number(value):
    return type(value) in (float, int) and isfinite(value) and value >= 0


def percent(value):
    return "?" if value is None else f"{value:+.1f}%".replace(".", ",")


def qualitative(key, note, events):
    """An explicit review of the entire action list is needed even to record zero."""
    if note is None:
        return dict(status="UNKNOWN", count=None)
    commands = {k for k, e in events.items() if "command" in e}
    flag = {"repeats": "cycle", "tools": "systematic"}.get(key)
    required = {"events", "reason", "extra"}
    if (not isinstance(note, dict) or not required <= note.keys()
            or note.keys() - required - {flag} or not text(note["reason"])
            or not isinstance(note["events"], list) or not note["events"]
            or not all(text(e) and e in events for e in note["events"])
            or not commands <= set(note["events"]) or not isinstance(note["extra"], list)
            or type(note.get(flag, False)) is not bool):
        raise ValueError(f"{key}: нужны обоснование и ссылки на все действия в журнале")
    extra = note["extra"]
    seen = set()
    for item in extra:
        if (not isinstance(item, dict) or item.keys() != {"event", "reason"}
                or not text(item["event"]) or item["event"] not in commands
                or not text(item["reason"]) or (item["event"], item["reason"]) in seen):
            raise ValueError(f"{key}: идентифицируйте каждое лишнее действие и объясните причину")
        seen.add((item["event"], item["reason"]))
    count = len(extra)
    pattern = note.get(flag, False)
    if pattern and (count == 0 or (key == "tools" and count < 2)):
        raise ValueError(f"{key}: недостаточно свидетельств для {flag}")
    fail = pattern or (key != "tools" and count >= 3)
    return dict(status="FAIL" if fail else "WARN" if count else "PASS", count=count)


def growth(metric, values, reference):
    """The latest point can warn even when the window median is stable."""
    low, high = LIMITS[metric]
    missing = dict(status="UNKNOWN", percent=None, current_percent=None, confirmed=False)
    if not values or not number(values[-1]) or len(reference) < 3 or not all(map(number, reference)):
        return missing
    base = median([Decimal(str(x)) for x in reference])
    if base <= 0:
        return missing
    measured = [Decimal(str(x)) for x in values if number(x)]
    window = len(measured) >= 3
    value = median(measured) if window else measured[-1]
    delta = (value - base) * 100
    latest = (measured[-1] - base) * 100
    confirmed = window and delta > high * base
    status = "FAIL" if confirmed else "WARN" if max(delta, latest) > low * base else "PASS"
    return dict(status=status, percent=float(delta / base), current_percent=float(latest / base),
                confirmed=confirmed, baseline=float(base), value=float(value), n=len(measured) if window else 1)


def sample(meta, entry, row, decision):
    """Bind a measurement to the frozen request, rubric, inputs and execution environment."""
    key = entry["id"]
    factors = {k: meta[k] for k in ("reason", "model", "reasoning", "environment", "rubric",
                                   "cli", "policy", "workers", "timeout", "fingerprint")}
    factors.update(case=key, criteria=meta["versions"][key], prompt=entry["prompt"],
                   initial=entry["initial"], rules=RULES)
    if any(value is None or value == "" for value in factors.values()):
        raise ValueError("Неполные условия сравнения")
    return dict(run=meta["id"], thread=row["thread_id"], trace=row["trace_digest"],
                factors=factors, behavior=decision["behavior"],
                input_tokens=row["usage"].get("input_tokens"), elapsed=row.get("elapsed"))


def mismatch(a, b):
    return [k for k, v in a["factors"].items() if b["factors"].get(k) != v]


def distinct(samples):
    return all(len({s[k] for s in samples}) == len(samples) for k in ("run", "thread", "trace"))


def complete(sample):
    return sample["behavior"] == "PASS" and all(number(sample[k]) for k in LIMITS)


def compare(current, previous, reference):
    """Only a separately approved, fully compatible group may supply a median."""
    warnings = []
    window = []
    for prior in previous:
        differences = mismatch(current, prior)
        if differences or prior["behavior"] != "PASS":
            warnings.append(f"{prior['run']} исключён из сравнения · " +
                            (", ".join(differences) or prior["behavior"]))
        else:
            window.append(prior)
    window.append(current)
    if not distinct(window):
        raise ValueError("Повторный учёт одной сессии")
    base = reference.get("runs", []) if reference else []
    reason = None
    if not reference or not text(reference.get("approval")):
        reason = "Нет утверждённого эталона"
    elif any(mismatch(current, s) for s in base):
        fields = sorted({f for s in base for f in mismatch(current, s)})
        reason = "Требуется новый эталон. Различаются " + ", ".join(fields)
    elif not distinct(base + window):
        reason = "Повтор сессии или пересечение эталона с текущим окном"
    elif len(base) < 3 or not all(map(complete, base)):
        reason = "Эталон требует не менее трёх успешных запусков с полными измерениями"
    elif any(median([s[k] for s in base]) == 0 for k in LIMITS):
        reason = "Нулевое значение медианы в эталоне"
    if reason:
        candidates = [s for s in window + base if complete(s) and not mismatch(current, s)]
        unique = []
        for s in candidates:
            if distinct(unique + [s]):
                unique.append(s)
        needed = max(0, 3 - len(unique))
        warnings.append(f"{reason}. Сопоставимых успехов с замерами входа и времени "
                        f"{len(unique)}, нужно ещё {needed} для этих условий. Эталон утверждается отдельно.")
        base = []
    changes = {}
    # A shortened or unfinished run cannot establish savings or confirm a regression.
    measured = window if current["behavior"] == "PASS" else [current]
    for metric, (_, high) in LIMITS.items():
        cell = growth(metric, [s[metric] for s in measured], [s[metric] for s in base])
        if current["behavior"] != "PASS" and (cell["percent"] or 0) < 0:
            cell["status"] = "UNKNOWN"
            warnings.append(f"{LABELS[metric]} · без успешного выполнения снижение не доказывает улучшения.")
        changes[metric] = cell
        if cell["status"] == "WARN" and cell["n"] >= 3:
            warnings.append(f"{LABELS[metric]} · текущий замер {percent(cell['current_percent'])} к эталону, "
                            f"медиана по {cell['n']} замерам {percent(cell['percent'])}.")
        elif cell["status"] == "WARN" and cell["current_percent"] > high:
            n = sum(number(s[metric]) and s["behavior"] == "PASS" for s in window)
            warnings.append(f"{LABELS[metric]} · текущий замер {percent(cell['current_percent'])} к эталону. "
                            f"Для подтверждения медианой нужно ещё "
                            f"{max(1, 3-n)} успешных замеров.")
    return dict(changes=changes, warnings=warnings, baseline_size=len(base),
                baseline_kind=("расширенный" if len(base) >= 5 else "первичный") if base else None,
                window=window, reference=base)


def resources(row, price=None):
    usage = row["usage"]
    r = {k: usage.get(k) for k in ("input_tokens", "cached_input_tokens", "output_tokens")}
    r.update({k: row.get(k) for k in ("elapsed", "commands", "calls")})
    for key, value in r.items():
        if value is not None and (not number(value) or (key != "elapsed" and type(value) is not int)):
            raise ValueError(f"Недостоверная метрика {key}")
    total, cached = r["input_tokens"], r["cached_input_tokens"]
    r["uncached_input_tokens"] = None
    if cached is not None and total is not None:
        if cached > total:
            raise ValueError("Кэш превышает вход")
        r["uncached_input_tokens"] = total - cached
    if price is not None and (not isinstance(price, dict) or not number(price.get("amount"))
                              or not text(price.get("currency")) or not text(price.get("source"))):
        raise ValueError("Для стоимости нужны сумма, валюта и подтверждающий источник")
    r["cost"] = price
    return r


def assess(row, current, notes, previous=(), reference=None):
    """Leave the original behavior and all source measurements intact."""
    report = compare(current, previous, reference)
    cells = report.pop("changes")
    warnings = report["warnings"]
    usage = resources(row, notes.get("cost"))
    for key in ("reads", "repeats", "tools"):
        cells[key] = qualitative(key, notes.get(key), row["events"])
        usage[key] = cells[key]["count"]
    budgets = {}
    for key, cap in notes.get("budget", {}).items():
        if key == "cost" and isinstance(cap, dict) and text(cap.get("currency")):
            cost = usage["cost"]
            actual = cost["amount"] if cost and cap["currency"] == cost["currency"] else None
            cap = cap.get("amount")
        elif key in RESOURCES:
            actual = usage[key]
        else:
            raise ValueError(f"Неизвестный лимит {key}")
        if not number(cap):
            raise ValueError(f"Недопустимый лимит {key}")
        budgets[key] = "UNKNOWN" if actual is None else "FAIL" if actual > cap else "PASS"
    missing = [k for k in LABELS if cells[k]["status"] == "UNKNOWN"]
    missing_metrics = [k for k, v in usage.items() if v is None]
    if notes.get("quality_improved"):
        reason = notes.get("tradeoff")
        warnings.append("Оценка затрат при улучшении качества · " +
                        (reason if text(reason) else "нужно отдельно оценить обоснованность затрат"))
    statuses = [c["status"] for c in cells.values()] + list(budgets.values())
    if current["behavior"] == "BLOCKED" or row["status"] == "blocked":
        statuses.append("BLOCKED")
    return dict(report, cells=cells, status=worst(statuses), resources=usage, budgets=budgets,
                coverage=len(LABELS) - len(missing), missing=missing, missing_metrics=missing_metrics)
