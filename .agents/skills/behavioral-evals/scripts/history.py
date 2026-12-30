"""Local run store. Only derived views and the explicit baseline pointer are replaceable."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import uuid

from project import digest, git
import reports


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read(file):
    return json.loads(file.read_text(encoding="utf-8"))


def save(file, data):
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    temp = file.with_name(f".{file.name}-{uuid.uuid4().hex}")
    temp.write_text(text, encoding="utf-8")
    temp.replace(file)


def directory(root, target, *, renderer=reports):
    home = Path(target).expanduser().resolve()
    worktrees = git(root, "worktree", "list", "--porcelain", "-z").decode().split("\0")
    if any(home.is_relative_to(Path(x[9:]).resolve()) for x in worktrees if x.startswith("worktree ")):
        raise ValueError("Храните историю вне всех рабочих деревьев LLHelper")
    _check_store(home, renderer=renderer)
    return home


def _marked(page, renderer=reports):
    return page + f"\n<!-- LLHelper {renderer.SUITE} {digest(page.encode())} -->\n"


def _check_store(home, *, prepare=False, renderer=reports):
    """Allow an empty destination or a verified index. Previews never claim a directory."""
    index = home / "index.md"
    folders = {"runs", "comparisons", "rescores", "archive"}
    for name in folders | {"baseline.json", "index.md"}:
        path = home / name
        valid = path.is_dir() if name in folders else path.is_file()
        if path.is_symlink() or (path.exists() and not valid):
            raise ValueError(f"Небезопасный путь хранилища — {path}")
    if not home.exists() or not any(home.iterdir()):
        if prepare:
            home.mkdir(mode=0o700, parents=True, exist_ok=True)
            with index.open("x", encoding="utf-8") as out:
                out.write(_marked(_page(home, renderer), renderer))
        return

    if index.is_file():
        # Old pilot stores used a behavioral marker too. Never claim those on a write.
        for _, meta in _metadata(home):
            legacy = meta.get("versions") and set(meta["versions"]) <= set("ABCDE")
            if meta.get("suite", reports.SUITE if legacy else None) != renderer.SUITE:
                raise ValueError("Несовместимая история. Используйте отдельный каталог.")
        raw = index.read_bytes()
        body, marker, _ = raw.rpartition(f"\n<!-- LLHelper {renderer.SUITE} ".encode())
        if marker and raw == _marked(body.decode("utf-8"), renderer).encode():
            return
        # Pre-marker histories must match a fresh render byte for byte, including run IDs.
        allowed = folders | {"index.md", "baseline.json", ".DS_Store"}
        if (renderer is reports and not marker and all(p.name in allowed for p in home.iterdir())
                and any((home / "runs").glob("*/metadata.json")) and raw == _page(home).encode()):
            if prepare:
                save(index, _marked(raw.decode("utf-8")))
            return
    raise ValueError(f"Каталог занят или index.md изменён. Выберите пустой каталог для истории — {home}")


def prepare(home, renderer=reports):
    _check_store(home, prepare=True, renderer=renderer)


def allocate(home, kind, date, renderer=reports):
    stamp = datetime.strptime(date, "%Y-%m-%dT%H:%M:%SZ").strftime("%Y%m%dT%H%M%SZ")
    prepare(home, renderer)
    base = home / kind
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = base / (stamp + "_" + uuid.uuid4().hex[:12])
    path.mkdir(mode=0o700)
    return path


def _metadata(home):
    for path in sorted((home / "runs").glob("*/metadata.json")):
        if path.parent.is_symlink() or path.is_symlink():
            raise ValueError("Небезопасный путь к серии")
        meta = read(path)
        if meta["id"] != path.parent.name:
            raise ValueError("Идентификатор не соответствует каталогу")
        yield path, meta


def series(home):
    result = []
    for path, meta in _metadata(home):
        metrics = path.with_name("metrics.json")
        rows = read(metrics) if metrics.exists() else []
        for row in rows:
            if not re.fullmatch(r"[A-Z][A-Z_-]*[1-9][0-9]*", row["name"]):
                raise ValueError("Неверный идентификатор запуска")
            review = path.parent / "reviews" / (row["name"] + ".json")
            if review.parent.is_symlink() or review.is_symlink():
                raise ValueError("Небезопасный путь к оценкам")
            if review.exists():
                row["expert"] = read(review)
        result.append((meta, rows))
    return result


def find(entries, key):
    for entry in reversed(entries):
        if entry[0]["id"] == key:
            return entry
    raise ValueError(f"Серия {key} не найдена")


def reference(home):
    file = home / "baseline.json"
    return read(file)["id"] if file.is_file() else None


def _page(home, renderer=reports):
    data = series(home)
    if renderer is not reports:
        return renderer.index(data)
    links = [f"- [{f.parent.name}]({f.relative_to(home).as_posix()})"
             for f in sorted((home / "comparisons").glob("*/report.md"), reverse=True)]
    page = reports.index(data) + "\n\nBaseline — " + (reference(home) or "не выбран") + "\n"
    if links:
        page += "\n## Сравнения\n\n" + "\n".join(links) + "\n"
    rescored = [f"- [{f.parent.name}]({f.relative_to(home).as_posix()})"
                for f in sorted((home / "rescores").glob("*/report.md"), reverse=True)
                if not f.parent.name.startswith(".")]
    if rescored:
        page += "\n## Пересчёты исходных серий\n\n" + "\n".join(rescored) + "\n"
    return page


def refresh(home, renderer=reports):
    prepare(home, renderer)
    save(home / "index.md", _marked(_page(home, renderer), renderer))


def begin(home, meta, renderer=reports):
    folder = allocate(home, "runs", meta["date"], renderer)
    meta["suite"] = renderer.SUITE
    (folder / "logs").mkdir()
    meta.update(id=folder.name, status="blocked", issues=["Серия ещё не завершена"])
    save(folder / "metadata.json", meta)
    save(folder / "report.md", renderer.report(meta, []))
    refresh(home, renderer)
    meta["issues"] = []
    return folder


def summarize(meta, rows):
    ids = [r["thread_id"] for r in rows if r.get("thread_id")]
    for row in rows:
        if row.get("thread_id") and ids.count(row["thread_id"]) != 1:
            row["issues"].append("Повтор идентификатора сессии")
            row["status"] = "blocked"
    expected = {f"{key}{i+1}" for key in meta["versions"] for i in range(meta["repeat"])}
    if {row["name"] for row in rows} != expected or len(rows) != len(expected):
        meta["issues"].append("Неполная серия")
    statuses = {row["status"] for row in rows}
    if meta["issues"] or "blocked" in statuses:
        meta["status"] = "blocked"
    elif "fail" in statuses:
        meta["status"] = "fail"
    elif "needs_review" in statuses:
        meta["status"] = "needs_review"
    else:
        meta["status"] = "pass"


def finish(folder, meta, rows, renderer=reports):
    summarize(meta, rows)
    if meta["status"] == "blocked" and renderer is not reports:
        renderer.invalidate(meta, rows)
    save(folder / "metrics.json", rows)
    save(folder / "report.md", renderer.report(meta, rows))
    save(folder / "metadata.json", meta)
    refresh(folder.parents[1], renderer)


def annotate(home, entry, name, review):
    meta, rows = entry
    row = next((r for r in rows if r["name"] == name), None)
    if not row or row.get("expert") or row["status"] == "blocked":
        raise ValueError("Запуск отсутствует, заблокирован или уже оценён")
    if (not isinstance(review, dict) or set(review) != {"status", "quality", "evidence", "notes"}
            or review["status"] not in ("pass", "fail", "needs_review")
            or type(review["quality"]) not in (int, float) or not 1 <= review["quality"] <= 10
            or not all(isinstance(review[k], str) and review[k].strip() for k in ("evidence", "notes"))):
        raise ValueError("Нужны status, quality (1–10), evidence и notes")
    folder = home / "runs" / meta["id"]
    prepare(home)
    if (folder / "reviews").is_symlink():
        raise ValueError("Небезопасный путь к оценкам")
    (folder / "reviews").mkdir(exist_ok=True)
    with (folder / "reviews" / f"{name}.json").open("x", encoding="utf-8") as out:
        json.dump(review, out, ensure_ascii=False, indent=2)
    row["expert"] = review
    save(folder / "report.md", reports.report(meta, rows))
    refresh(home)


def set_baseline(home, entry):
    meta, rows = entry
    if meta["mode"] == "historical" or meta["status"] == "blocked" or not rows:
        raise ValueError("Нужна завершённая серия текущей методики")
    prepare(home)
    file = home / "baseline.json"
    if file.exists():
        previous = read(file)
        if not isinstance(previous, dict) or set(previous) != {"id", "selected"}:
            raise ValueError("Неизвестный формат baseline.json")
        find(series(home), previous["id"])
    save(file, {"id": meta["id"], "selected": now()})
    refresh(home)


def comparison(home, entries, ids):
    if not entries:
        raise ValueError("Нет сохранённых серий")
    right = find(entries, ids[-1]) if ids else entries[-1]
    if len(ids) == 2:
        left = find(entries, ids[0])
    elif reference(home) and reference(home) != right[0]["id"]:
        left = find(entries, reference(home))
    else:
        left = next((e for e in reversed(entries[:entries.index(right)])
                     if not reports.limitations(e[0], right[0])), None)
        if left is None:
            raise ValueError("Нет предыдущей совместимой серии. Для ограниченного сравнения задайте оба ID")
    if left[0]["id"] == right[0]["id"]:
        raise ValueError("Нужны разные серии")
    # Derive the file list from the captured states. The present checkout may have moved on.
    snapshots = [home / "runs" / e[0]["id"] / "logs" / "before.json" for e in (left, right)]
    changes = None
    if all(file.is_file() for file in snapshots):
        old, new = (read(file).get("files") for file in snapshots)
        if isinstance(old, dict) and isinstance(new, dict):
            changes = sorted(p for p in old.keys() | new.keys() if old.get(p) != new.get(p))
    summary, page = reports.compare(left, right, changes)
    folder = allocate(home, "comparisons", now())
    save(folder / "comparison.json", summary)
    save(folder / "report.md", page)
    refresh(home)
    return folder / "report.md"
