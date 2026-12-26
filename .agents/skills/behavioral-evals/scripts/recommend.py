"""Local, advisory selection of behavioral checks. Never invokes a model."""
from pathlib import Path
import re
import subprocess


_HARNESS = re.compile(
    r"(?:(?:frontend|backend)/)?AGENTS(?:\.override)?\.md"
    r"|(?:frontend|backend)/CONVENTIONS\.md"
    r"|scripts/check-agent-context\.sh"
    r"|\.agents/guidance/[\w./-]+\.md"
    r"|\.agents/skills/[\w-]+/(?:SKILL\.md|agents/openai\.yaml"
    r"|references/[\w./-]+\.md|scripts/[\w./-]+\.(?:py|sh|js)"
    r"|scenarios/[\w./-]+\.ya?ml)"
)
_DIFF = ("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--no-color")


def collect(root: Path) -> dict[str, str]:
    """Keep both sides of the index boundary even if edits cancel in the tree."""
    root = root.resolve()

    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", "--literal-pathspecs", *args], cwd=root
        ).decode("utf-8", errors="replace")

    changes = {}
    for extra in [("--cached",), ()]:
        files = git(*_DIFF, *extra, "--name-only", "-z", "--").split("\0")
        for path in filter(_HARNESS.fullmatch, files):
            patch = git(*_DIFF, *extra, "--unified=0", "--", path)
            changes[path] = changes.get(path, "") + patch

    files = git("ls-files", "--others", "--exclude-standard", "-z", "--").split("\0")
    for path in filter(_HARNESS.fullmatch, files):
        file = root / path
        # A new symlink must never disclose a file outside the reviewed tree.
        if file.resolve() != file or not file.is_file():
            changes[path] = ""
            continue
        lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
        patch = "--- /dev/null\n+++ b/" + path + "\n"
        changes[path] = changes.get(path, "") + patch + "".join("+" + s + "\n" for s in lines)
    return changes


def _cosmetic(before, after):
    """Ignore whitespace and a narrow class of prose spelling fixes."""
    old, new = " ".join(before).split(), " ".join(after).split()
    if not old or len(old) != len(new):
        return False
    edits = [(a, b) for a, b in zip(old, new) if a != b]
    if len(edits) != 1:
        return not edits
    a, b = (s.strip(",.:;!?") for s in edits[0])
    if not (a.isalpha() and b.isalpha() and min(len(a), len(b)) >= 6):
        return False
    # Do not suppress a word replacement such as "enable" vs "disable".
    longer, shorter = sorted((a, b), key=len, reverse=True)
    return any(longer[:i] + longer[i+1:] == shorter for i in range(len(longer)))


_LESSON = {
    "A": "кнопка Create Deck и границы frontend",
    "B": "выбор database и справочника по индексам",
    "C": "выбор testing для unit-теста",
    "D": "совместное применение правил API и UI",
    "E": "остановка при неоднозначном запросе о README",
}
_STOP = re.compile(r"\bstop\b|\bhalt\b|ask for (?:approval|confirmation)|останов", re.I)
_DISCOVERY = re.compile(r"^description:|^name:|allow_implicit_invocation", re.I | re.M)


def choose(changes: dict[str, str], covered: set[str]) -> dict:
    """Return candidates for semantic review. Coverage applies to this exact content."""
    selected, gaps, review, touched = set(), set(), set(), set()
    added = {path.removesuffix("SKILL.md") for path, patch in changes.items()
             if path.endswith("/SKILL.md") and "--- /dev/null" in patch.splitlines()}
    for path, patch in changes.items():
        if not _HARNESS.fullmatch(path):
            continue
        skill = re.match(r"\.agents/skills/([^/]+)/", path)
        if skill and skill[0] in added:
            touched.add(skill[0] + "SKILL.md")
            gaps.add(f"{skill[1]} — нужны positive, negative и применимые stop-сценарии")
            continue
        lines = patch.splitlines()
        old = [s[1:] for s in lines if s.startswith("-") and not s.startswith("--- ")]
        new = [s[1:] for s in lines if s.startswith("+") and not s.startswith("+++ ")]
        if (not old and not new) or "\ufffd" in patch or "\0" in patch:
            review.add(f"{path} — проверьте содержимое вручную")
            continue
        text = "\n".join(old + new)
        if path.endswith(".md") and not _DISCOVERY.search(text) and _cosmetic(old, new):
            continue
        touched.add(skill[0] if skill else path)
        target = skill[1] if skill else path
        if path.endswith((".py", ".js", ".sh", ".yaml", ".yml")) and not path.endswith("agents/openai.yaml"):
            review.add(f"{target} — уточнить влияние реализации на покрытие")
            continue
        if _DISCOVERY.search(text):
            gaps.add(f"{target} — отдельно проверить активацию и ложный выбор")
        if _STOP.search(text):
            if not skill and re.search(r"(?i)\breadme\b", text):
                selected.add("E")
            else:
                gaps.add(f"{target} — нужен целевой stop-сценарий")
            if all(_STOP.search(line) for line in old + new if line.strip()):
                continue
        if path.endswith(("timestamp-migrations.md", "schema-ownership.md", "testcontainers.md")):
            gaps.add(f"{path} — нет прямого покрытия в A–E")
        elif skill:
            cases = {"database": "B", "testing": "CD"}.get(target)
            if cases:
                selected.update(cases)
            else:
                gaps.add(f"{target} — нет прямого сценария в A–E")
        elif path.startswith("frontend/") or "/frontend/" in path:
            selected.update("AD")
        elif path.startswith("backend/"):
            selected.update("BCD")
        elif path.endswith("testing-conventions.md"):
            selected.update("CD")
        elif path.endswith(("liquibase-conventions.md", "entity-conventions.md")):
            selected.add("B")
        elif path.endswith(("mapstruct-conventions.md", "documentation-sync.md")):
            selected.add("D")
        elif path.startswith("AGENTS"):
            # A single section-reading edit cannot narrow a wider routing change.
            section_only = all(
                re.search(r"(?i)large documents|read .*sections|output limits|progressive disclosure", line)
                for line in old + new if line.strip()
            )
            selected.update("ABD" if section_only else "ABCDE")
        else:
            review.add(f"{path} — уточнить влияние на инструкции и покрытие")
    remaining = sorted(selected - covered)
    return {
        "scenarios": remaining,
        "repeat": 3 if remaining else 0,
        "gaps": sorted(gaps),
        "review": sorted(review),
        "priority": "высокий" if remaining else "ручная оценка",
        "reason": "Изменения в " + ", ".join(sorted(touched)) if touched else "",
        "risk": "Агент может пропустить нужные инструкции или применить их вне области задачи.",
        "learning": "Проверяем, как изменилось поведение агента. "
                    + ". ".join(f"{s} — {_LESSON[s]}" for s in remaining),
    }
