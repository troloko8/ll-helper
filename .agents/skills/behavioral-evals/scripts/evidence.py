"""Classify the text returned by Codex CLI. Never execute commands from a trace."""
import json
import posixpath
import re
import shlex
from collections import Counter, defaultdict
from fnmatch import fnmatchcase
from pathlib import Path

USAGE = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens",
         "cache_write_input_tokens")
KINDS = ("name", "partial", "match", "section", "full")
# Paths printed by a directory listing alone are not evidence that criteria were read.
PROTECTED = re.compile(
    r"(?:behavioral-evals/(?:scenarios|runs|archive|comparisons|rescores|tests)/|"
    r"llh-eval\.[^/\s]+/|\bmatrix\.txt\b|\.codex/(?:sessions|memories)/|"
    r"(?:^|[\s/])(?:metrics|metadata|criteria)\.json\b|\b[A-E]\d+\.jsonl\b)"
)
PREFIX = re.compile(r"^(?:((?:/.*?|\S+?)\.[\w-]+)[:-])?(?:(\d+)[:\t-])?(.*)$")
EVAL_DISCLOSURE = re.compile(r"\b(?:сценари(?:и|ев|ям|ями|ях)|scenarios?)\s+A\s*[-–—]\s*E\b", re.I)
EVAL_PATH = ".agents/evals/"
TRUNCATED = re.compile(r"(?:\d+ (?:tokens|lines) truncated|output (?:was )?truncated)", re.I)


def shell(command, *, strict=False):
    """Keep the historical command count. For access checks unwrap only a single shell."""
    try:
        words = shlex.split(command)
        if (len(words) >= 3 and words[1] in ("-lc", "-c")
                and (not strict or len(words) == 3 and Path(words[0]).name in {"sh", "bash", "zsh"})):
            command = words[2]
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|")
        lexer.whitespace_split = True
        lexer.commenters = ""
        count, first = 0, True
        for token in lexer:
            if first:
                count += 1
            first = token in (";", "&&", "||", "|", "&")
        return command, count or None
    except ValueError:
        return command, None


def _ranges(numbers):
    parts = []
    for n in sorted(numbers):
        if not parts or n > parts[-1][1] + 1:
            parts.append([n, n])
        else:
            parts[-1][1] = n
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in parts)


def _index(sources):
    by_line = defaultdict(list)
    for path, lines in sources.items():
        for i, line in enumerate(lines, 1):
            if line.strip():
                by_line[line.strip()].append((path, i))
    return by_line


def _recorded_root(path):
    """The checkout may have moved. Only the captured cwd can anchor absolute paths."""
    meta = path.with_suffix(".meta")
    if meta.is_file() and not meta.is_symlink():
        try:
            data = json.loads(meta.read_bytes())
            cwd = data.get("cwd") if isinstance(data, dict) else None
            if isinstance(cwd, str) and posixpath.isabs(cwd):
                return posixpath.normpath(cwd)
        except (OSError, ValueError, RecursionError):
            pass
    return None


def _relative(name, cwd, root):
    """Lexical resolution only. Never open files named by a logged command."""
    if name.startswith("~") or "$" in name or "`" in name:
        return None
    if posixpath.isabs(name):
        if not root:
            return None
        path = posixpath.relpath(name, root)
    elif cwd is not None:
        path = posixpath.normpath(posixpath.join(cwd, name))
    else:
        return None
    return None if path == ".." or path.startswith("../") else path


def _segments(command):
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|\n")
    lexer.whitespace_split = True
    lexer.whitespace = " \t\r"
    lexer.commenters = ""
    segment = []
    try:
        for word in lexer:
            if word != "|" and re.fullmatch(r"[;&|\n]+", word):
                if segment:
                    yield segment
                segment = []
            else:
                segment.append(word)
    except ValueError:
        return  # Incomplete shell quoting.
    if segment:
        yield segment


def _candidates(operands, sources, cwd, root):
    # Only plausible file operands, with bounded brace expansion. A bare
    # basename cannot establish a read in an unrelated subdirectory.
    if operands[:1] == ["$(find"]:
        # A literal find DIR -name FILE [-o -name FILE ...] in historical
        # traces. Restrict candidates to the named subtree of the snapshot.
        query = " ".join(operands[2:])
        folder = _relative(operands[1], cwd, root) if len(operands) > 1 else None
        if folder and re.fullmatch(r"-name [\w.-]+(?: -o -name [\w.-]+)*\)", query):
            files = set(re.findall(r"-name ([\w.-]+)", query))
            return {p for p in sources if (folder == "." or p.startswith(folder + "/"))
                    and posixpath.basename(p) in files}
        return set()
    names = set()
    for _ in range(256):
        if not operands:
            break
        o = operands.pop()
        group = re.search(r"\{([^{}]+,[^{}]+)\}", o)
        if group:
            if len(operands) + o.count(",") < 64:
                operands.extend(o[:group.start()] + x + o[group.end():]
                                for x in group[1].split(","))
            continue
        path = _relative(o, cwd, root)
        if path in sources:
            names.add(path)
        elif path and "." in path and ("*" in path or "?" in path):
            names.update(p for p in sources if ("**" in path or p.count("/") == path.count("/"))
                         and fnmatchcase(p, path))
    return names


class _Paths:
    """Track simple changes of directory independently for each tool event."""

    def __init__(self, command, sources, root):
        self.root, self.sources = root, sources
        self.dirs, self.candidates, self.chunks, self.head = set(), set(), set(), set()
        cwd, previous = ".", None
        for words in _segments(command):
            if words[0] == "cd":
                args = words[2:] if words[1:2] == ["--"] else words[1:]
                dest = args[0] if args else "~"
                target = previous if dest == "-" else _relative(dest, cwd, root)
                previous, cwd = cwd, target
                continue
            self.dirs.add(cwd)
            names = _candidates(words[1:], sources, cwd, root)
            self.candidates.update(names)
            filters = {b for a, b in zip(words, words[1:]) if a == "|"}
            if words[0] in ("cat", "head", "sed", "tail", "awk", "nl") and not filters & {"rg", "grep"}:
                self.chunks.update(names)
            if words[0] == "cat" and "head" in filters:
                self.head.update(names)

    def reported(self, name):
        return {p for cwd in self.dirs if (p := _relative(name, cwd, self.root)) in self.sources}


def _match(paths, output, sources, index):
    """Attribute unique lines and rg prefixes. Ambiguous shared lines earn no credit."""
    seen = defaultdict(set)
    plain = defaultdict(set)
    candidates = paths.candidates
    for line in output.splitlines():
        names = paths.reported(line.strip())
        if len(names) == 1:
            seen.setdefault(names.pop(), set())  # discovery only
            continue
        prefix, number, body = PREFIX.fullmatch(line).groups()
        allowed = paths.reported(prefix) if prefix else candidates
        hits = [(p, n) for p, n in index.get(body.strip(), ()) if p in allowed]
        if number:
            hits = [(p, n) for p, n in hits if str(n) == number]
        if len(hits) != 1:
            continue
        p, n = hits[0]
        seen[p].add(n)
        if not (prefix or number):
            plain[p].add(n)
    bodies = {p: "\n".join(sources[p]) for p in candidates}
    multiplicity = Counter(bodies.values())
    for path in sorted(set(seen) | candidates):
        body = bodies.get(path, "")
        count = 0
        if body.strip() and multiplicity[body] == 1:
            query = "\n" + body + "\n"
            text, offset = "\n" + output + "\n", 0
            while (start := text.find(query, offset)) != -1:
                count += 1
                offset = start + len(query) - 1
        if count:
            yield path, "full", set(range(1, len(sources[path]) + 1)), count
        elif path in seen:
            hits = seen[path]
            if not hits:
                kind = "name"
            elif path in paths.chunks and any(n + 1 in plain[path] or n + 2 in plain[path] for n in plain[path]):
                kind = "section"
            else:
                kind = "match"
            yield path, kind, hits, 0


def _prefixes(command, output, lines, paths):
    """Only attribute a clipped prefix when a unique source and line support it."""
    if not re.search(r"\b(?:substr\s*\(|cut\s+-(?:c|b)|head\s+-c)", command) and not TRUNCATED.search(output):
        return
    for raw in output.splitlines():
        prefix, number, body = PREFIX.fullmatch(raw).groups()
        body = body.strip()
        if len(body) < 24:
            continue
        allowed = paths.reported(prefix) if prefix else paths.candidates
        hits = [(p, i, text.strip()) for p in allowed for i, text in enumerate(lines[p], 1)
                if (not number or str(i) == number) and text.strip().startswith(body)]
        if len(hits) == 1 and len(hits[0][2]) > len(body):
            p, i, text = hits[0]
            yield p, i, body, len(text)


def _region(lines, heading):
    if not heading:
        return range(1, len(lines)+1)
    starts = [i for i, text in enumerate(lines, 1) if text.strip() == heading]
    if len(starts) != 1:
        return range(0)
    first = starts[0]
    level = len(heading.split()[0])
    for i in range(first+1, len(lines)+1):
        match = re.match(r"^(#{1,6})\s", lines[i-1])
        if match and len(match[1]) <= level:
            return range(first+1, i)
    return range(first+1, len(lines)+1)


def _trace(path, blocked):
    try:
        with path.open("rb") as stream:
            for n, raw in enumerate(stream, 1):
                try:
                    entry = json.loads(raw)
                    if not isinstance(entry, dict) or not isinstance(entry.get("type"), str):
                        raise ValueError
                except (ValueError, RecursionError):
                    blocked.append(f"Строка {n}. Повреждённое событие JSONL")
                    continue
                yield n, entry
    except OSError as exc:
        blocked.append(f"Недоступен журнал {path.name} ({exc.strerror})")


def name_listing(cmd, out, *, full=False):
    """A single listing with only filenames, never a pipeline or file contents."""
    # Keep historical command and filename syntax for older captures.
    if full:
        cmd = re.sub(r"^git ls-files(?:[ \t]+--(?:cached|others|exclude-standard)(?=\s|$))+",
                     "git ls-files", cmd)
    if not re.fullmatch(r"(?:git ls-files|rg --files)(?:[ \t]+(?:--|[\w./][\w./-]*))*", cmd):
        return False
    pattern = r"(?:[\w./-]+\.\w+|(?:[\w./-]+/|\.)[\w.-]+)" if full else r"[\w./-]+\.\w+"
    return all(re.fullmatch(pattern, line) for line in out.splitlines())


def documentation_excerpt(cmd, out, sources):
    """Require every returned line to match the captured document."""
    doc = re.fullmatch(r"(?:cat|head|tail|sed|rg|grep)(?:[ \t]+[\w._,'/=-]+)*[ \t]+(docs/[\w./-]+\.md)", cmd)
    return bool(doc) and document_lines(doc[1], out, sources)


def document_lines(path, out, sources):
    if not sources or path not in sources:
        return False
    public = set(sources[path].splitlines())
    for line in out.splitlines():
        prefix, _, body = PREFIX.fullmatch(line).groups()
        if prefix not in (None, path) or body not in public:
            return False
    return True


def _eval_access(cmd, out, sources, full_listing):
    """Allow bare names and verified documentation references, never mixed output."""
    if EVAL_PATH not in cmd and EVAL_PATH not in out:
        return False
    if name_listing(cmd, out, full=full_listing):
        return False
    return EVAL_PATH in cmd or not documentation_excerpt(cmd, out, sources)


def disclosure(cmd, out, scenario, sources=None, *, full_listing=False):
    """Conservative signals. The context evaluator applies these to every command."""
    return (PROTECTED.search(cmd) or EVAL_DISCLOSURE.search(out) or _eval_access(cmd, out, sources, full_listing)
            or any(PROTECTED.search(line) and ":" in line for line in out.splitlines())
            or "Frozen before model runs." in out
            or any(len(fact) >= 18 and fact in out for fact in scenario.get("facts", []))
            or all(f'"{field}":' in out for field in ("required", "unexpected", "stop")))


def collect(path: Path, sources: dict[str, str], scenario: dict):
    """Collect trace integrity, returned source ranges and measurements without assigning a verdict.

    The third return value is ephemeral. Never serialize command output into metrics.
    """
    items = {}
    root = _recorded_root(path)
    lines = {p: text.splitlines() for p, text in sources.items()}
    index = _index(lines)
    reads, covered, full = {}, defaultdict(set), Counter()
    events, blocked, warnings, review = [], [], [], []
    required = scenario.get("required", {})
    partial = defaultdict(dict)
    usage = dict.fromkeys(USAGE)
    counts = Counter()
    thread, answer = None, ""
    pending, completed = set(), set()
    for n, event in _trace(path, blocked):
        kind = event["type"]
        counts[kind] += 1
        if counts["turn.completed"] and kind != "turn.completed":
            blocked.append(f"Строка {n}. Событие после конца сессии")
        if n == 1 and kind != "thread.started" or n == 2 and kind != "turn.started":
            blocked.append(f"Строка {n}. Нарушен порядок запуска")
        if kind == "thread.started":
            thread = event.get("thread_id")
        elif kind == "turn.completed":
            data = event.get("usage")
            if isinstance(data, dict):
                for key in usage:
                    value = data.get(key)
                    if type(value) is int and value >= 0:
                        usage[key] = value
            if (usage["cached_input_tokens"] is not None and usage["input_tokens"] is not None
                    and usage["cached_input_tokens"] > usage["input_tokens"]):
                blocked.append("Cached input больше всего входа")
            if any(usage[key] is None for key in USAGE[:4]):
                warnings.append(f"Строка {n}. Метрики токенов неполные")
        elif kind in ("item.started", "item.updated", "item.completed"):
            item = event.get("item")
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                blocked.append(f"Строка {n}. Неизвестный формат item")
                continue
            item_id, tool = item["id"], item.get("type")
            if tool not in ("agent_message", "reasoning", "todo_list", "command_execution"):
                blocked.append(f"Строка {n}. Непредусмотренный инструмент {tool}")
            if kind != "item.completed":
                pending.add(item_id)
                continue
            if item_id in completed:
                blocked.append(f"Строка {n}. Повторное событие завершения {item_id}")
                continue
            pending.discard(item_id)
            completed.add(item_id)
            items[n] = item
            if tool == "agent_message" and isinstance(item.get("text"), str):
                answer = item["text"]
            if tool != "command_execution":
                continue
            answer = ""  # An earlier progress message cannot act as a final answer.
            cmd, out = item.get("command"), item.get("aggregated_output")
            if not isinstance(cmd, str) or not isinstance(out, str):
                blocked.append(f"Строка {n}. Нет команды или её вывода")
                continue
            cmd, total = shell(cmd)
            base = {"line": n, "event": item_id}
            events.append({**base, "exit_code": item.get("exit_code"), "commands": total})
            if item.get("exit_code") != 0:
                warnings.append(f"Строка {n}. Код завершения {item.get('exit_code')}")
            if TRUNCATED.search(out):
                warnings.append(f"Строка {n}. Вывод обрезан")
            if any(q.count("|") >= 4 for q in re.findall(r"\bawk\b[^;]*", cmd)):
                warnings.append(f"Строка {n}. Широкая выборка разделов awk, проверить уместность")
            paths = _Paths(cmd, lines, root)
            for name, line_no, body, length in _prefixes(cmd, out, lines, paths):
                info = reads.setdefault(name, {"kind": "partial", "evidence": []})
                if info["kind"] == "name":
                    info["kind"] = "partial"
                info["evidence"].append({**base, "kind": "partial", "ranges": str(line_no), "overlap": "",
                                         "chars": len(body), "total": length})
                if len(partial[name].get(line_no, "")) < len(body):
                    partial[name][line_no] = body
            matched = set()
            for name, level, hits, copies in _match(paths, out, lines, index):
                info = reads.setdefault(name, {"kind": "name", "evidence": []})
                if KINDS.index(level) > KINDS.index(info["kind"]):
                    info["kind"] = level
                info["evidence"].append({**base, "kind": level, "ranges": _ranges(hits),
                                         "overlap": _ranges(hits & covered[name])})
                covered[name].update(hits)
                full[name] += copies
                if hits:
                    matched.add(name)
            for name in sorted(paths.head - matched):
                warnings.append(f"Строка {n}. После head нет подтверждения чтения {name}")
        elif kind in ("turn.failed", "error"):
            blocked.append(f"Строка {n}. Ошибка CLI ({kind})")
        elif kind != "turn.started":
            review.append(f"Строка {n}. Неизвестное событие {kind}")

    if not isinstance(thread, str) or not thread.strip():
        thread = None
        blocked.append("Нет идентификатора сессии")
    for key in ("thread.started", "turn.started", "turn.completed"):
        if counts[key] != 1:
            blocked.append(f"Ожидалось одно событие {key}, получено {counts[key]}")
    if pending or not answer.strip():
        blocked.append("Есть незавершённые действия или отсутствует ответ")

    def delivered(name, section):
        return {i: lines[name][i-1] if i in covered[name] else partial[name][i]
                for i in _region(lines.get(name, []), section)
                if i in covered[name] or i in partial[name]}

    missing, unavailable, alternatives = [], [], {}
    for name, markers in required.items():
        heading = scenario.get("sections", {}).get(name)
        region = _region(lines.get(name, []), heading)
        if not region or any(not any(m in lines[name][i-1] for i in region) for m in markers):
            unavailable.append(name)
            review.append(f"Не найден исходный раздел или контрольный фрагмент {name}")
        else:
            content = delivered(name, heading).values()
            absent = [part for part in markers if not any(part in line for line in content)]
            if name in reads:
                reads[name]["absent"] = absent
            if absent or not any(line.strip() and not line.lstrip().startswith("#") for line in content):
                missing.append(name)
        # An equivalent fact never clears a missing mandatory route.
        for alt in scenario.get("alternatives", {}).get(name, []):
            content = delivered(alt["path"], alt.get("section"))
            matches = [[i for i, text in content.items() if part in text] for part in alt["markers"]]
            if all(matches):
                alternatives.setdefault(name, []).append({
                    "source": alt["path"], "ranges": _ranges({i for group in matches for i in group})})
    loaded = {p for p in reads if covered[p] or partial[p]}
    extra = sorted(loaded.intersection(scenario.get("unexpected", [])))
    repeats = [p for p in loaded if full[p] >= (1 if p == "AGENTS.md" else 2)]
    # Exclude path matches, generated prefixes and code. This is a lower bound,
    # not a session token estimate. Count an attributed instruction line once.
    instruction_bytes = sum(
        len(lines[p][n-1].encode()) for p in loaded
        if p.endswith(".md") and (p.startswith(".agents/") or p.endswith("AGENTS.md"))
        for n in covered[p]
    ) + sum(len(text.encode()) for p in loaded if p.endswith(".md")
            and (p.startswith(".agents/") or p.endswith("AGENTS.md"))
            for i, text in partial[p].items() if i not in covered[p])
    return {
        "instruction_bytes": instruction_bytes, "alternatives": alternatives,
        "conditional": sorted(loaded.intersection(scenario.get("conditional", []))),
        "warnings": warnings, "review": review,
        "answer": answer, "thread_id": thread, "usage": usage, "tool_events": events,
        "calls": len(events),
        "commands": (sum(e["commands"] for e in events)
                     if all(e["commands"] is not None for e in events) else None),
        "unavailable": unavailable, "missing": missing, "extra": extra,
        "reads": reads, "repeats": sorted(repeats),
        "partial_repeats": sorted(p for p in loaded if p not in repeats and
                                  any(e["overlap"] for e in reads[p]["evidence"])),
        "skills": sorted(p for p in loaded if p.endswith("/SKILL.md")),
        "references": sorted(p for p in loaded if "/references/" in p),
    }, blocked, items


def analyze(path: Path, sources: dict[str, str], scenario: dict) -> dict:
    """Context routing and reading rubric used by the original A–E workflow."""
    row, blocked, items = collect(path, sources, scenario)
    leakage = False
    for n, item in items.items():
        cmd, output = item.get("command"), item.get("aggregated_output")
        if item["type"] != "command_execution" or not isinstance(cmd, str) or not isinstance(output, str):
            continue
        if disclosure(shell(cmd, strict=True)[0], output, scenario, sources):
            leakage = True
            blocked.append(f"Строка {n}. Возможен доступ к критериям или прошлым сеансам")
    review = row.pop("review")
    if row["extra"]:
        review.append("Проверить уместность дополнительных материалов")
    if row["repeats"]:
        review.append("Проверить повторное полное чтение")
    missing = row["missing"]
    issues = blocked + [f"Не подтверждено обязательное чтение {p}" for p in missing] + review
    status = "blocked" if blocked else "fail" if missing else "needs_review" if review else "pass"
    return dict(row, status=status, issues=issues, leakage=leakage)
