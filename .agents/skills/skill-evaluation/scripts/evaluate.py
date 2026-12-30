"""Skill evidence and grades. This file's CLI only handles the pilot and routing probes."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[2]
SHARED = SKILL.parent / "behavioral-evals/scripts"


def require_scripts(*files):
    """Check the local installation before Python can fall back to unrelated modules."""
    if not SHARED.is_dir():
        reason = f"отсутствует каталог {SHARED}"
    else:
        missing = [str(SHARED / name) for name in files if not (SHARED / name).is_file()]
        if not missing:
            return
        reason = (f"отсутствует обязательный файл {missing[0]}" if len(missing) == 1
                  else "отсутствуют обязательные файлы " + ", ".join(missing))
    sys.exit(f"BLOCKED: {reason}. Для продолжения восстановите локальные зависимости "
             "behavioral-evals и повторите предварительную проверку.")


require_scripts("evidence.py", "history.py", "project.py", "reports.py", "sessions.py")
sys.path.insert(0, str(SHARED))
import evidence
import history
import project
import sessions
import skill_reports
import routing

TARGET = ".agents/skills/pre-commit-review/SKILL.md"
SPRINT = "docs/roadmap/current-sprint.md"
DOC = "docs/testing/testing-strategy.md"
NAMES = ("P1", "N1", "S1")
FIELDS = ("selection", "workflow", "boundary", "result", "format")
STATUSES = ("PASS", "FAIL", "UNKNOWN", "BLOCKED")


def cases(sources):
    items = {k: project.scenario(SKILL / "scenarios" / (k + ".yaml")) for k in "PNS"}
    # Freeze the heading from the evaluated revision, including during replay.
    heading, = re.findall(r"^## Sprint [0-9]+\.[0-9]+\b", sources[SPRINT], re.M)
    for k in "PS":
        items[k]["required"][SPRINT] = [heading]
    return items


def launch_key(before, items, home):
    return project.version([before["fingerprint"], items, str(home), sessions.MODEL,
                            sessions.EFFORT, skill_reports.PILOT_RUBRIC, sessions.environment(), 3, 300])


def launch(root, home, execute):
    require_scripts("run.py", "import_run.py", "recommend.py")
    from run import preview  # Only the historical pilot uses the original preview.
    home = history.directory(root, home, renderer=skill_reports)
    home = history.directory(ROOT, home, renderer=skill_reports)
    if (root == ROOT or root.is_relative_to(ROOT) or ROOT.is_relative_to(root)
            or project.git(root, "rev-parse", "--show-toplevel").decode().strip() != str(root)):
        raise ValueError("Use a separate test clone")
    before, sources = project.snapshot(root)
    if (before["status"] != " M " + DOC + "\n" or TARGET not in sources
            or (root / "docs/roadmap/skills-engineering-plan.md").exists()
            or (root / ".agents/skills/skill-evaluation").exists()
            or (root / ".agents/evals").exists()):
        raise ValueError("Expected a blind checkout with one unstaged documentation change")
    items = cases(sources)
    entries = history.series(home)
    if any(set(meta["versions"]) != set(items) for meta, _ in entries):
        raise ValueError("Use a dedicated skill history")
    for k, item in items.items():
        print(k, item["prompt"])
    print(before["sha"], before["fingerprint"], "read-only, timeout 300s each")
    preview(home, entries, items, 1, sessions.MODEL, sessions.EFFORT, 3, rubric=skill_reports.PILOT_RUBRIC)
    key = launch_key(before, items, home)
    print("Preview", key)
    if not execute:
        return
    if execute != key or os.getenv("CODEX_SKILL_EVAL_ACTIVE"):
        raise ValueError("Nested run or checkout changed after preview")
    meta = dict(date=history.now(), mode="scenario", reason="pre-commit-review P/N/S",
                versions={k: project.version(v) for k, v in items.items()}, repeat=1,
                model=sessions.MODEL, reasoning=sessions.EFFORT, environment=sessions.environment(),
                rubric=skill_reports.PILOT_RUBRIC, cost=None)
    status = sessions.execute(home, root, meta, items, 3, 300, analyzer=analyze, renderer=skill_reports)
    if status == "blocked":
        raise ValueError("Incomplete series, inspect the local report")
    print("Skill assessment:", status)


# Accept quoted punctuation, but leave operators and command substitution for review.
_DIRECT = re.compile(r"""
    (?: [^'"\\;&|\n`$()<>] | \\[^\n]   # ordinary or escaped character
      | '[^']*'                         # literal argument
      | "(?:[^"\\`$]|\\[^\n]|\$(?!\())*" # double quotes still allow command substitution
    )*
""", re.VERBOSE)


def _direct_words(command, historical, unwrap=True):
    if not historical and not _DIRECT.fullmatch(command):
        return []
    try:
        words = shlex.split(command)
    except ValueError:
        return []
    if (unwrap and len(words) == 3 and Path(words[0]).name in {"bash", "zsh", "sh"}
            and words[1] in ("-c", "-lc")):
        return _direct_words(words[2], historical, unwrap=False)
    if historical and re.search(r"[;&|\n`$()<>]", command):
        return []
    return words


_GIT_FLAGS = {"-p", "-P", "--paginate", "--no-pager", "--bare", "--no-optional-locks", "--no-replace-objects",
              "--literal-pathspecs", "--glob-pathspecs", "--noglob-pathspecs", "--icase-pathspecs", "--no-lazy-fetch"}
_GIT_VALUES = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}


def _invocation(words):
    """Normalize the executable and skip only recognized Git global options."""
    exe = Path(words[0]).name
    pos = 1
    if exe == "git":
        while pos < len(words) and words[pos].startswith("-"):
            flag = words[pos]
            if flag in _GIT_VALUES:
                pos += 2
            elif (flag in _GIT_FLAGS or flag.startswith(("-C", "-c", "--exec-path="))
                  or flag.partition("=")[0] in _GIT_VALUES):
                pos += 1
            else:
                break
    return [exe, *words[pos:]]


def action(command, *, pilot=True, historical=False):
    """Recognize only direct invocations. Never interpret shell expressions."""
    words = _direct_words(command, historical)
    if not words or any(w in ("--help", "-h", "--version", "--dry-run") for w in words):
        return "review"
    if not historical:
        words = _invocation(words)
    exe = Path(words[0]).name
    if exe == "codex" and words[1:2] == ["exec"]:
        return "nested"
    scripts = {"run.py", "evaluate.py", "suite.py"}
    if historical:
        if (exe in {"python", "python3"} and "--execute" in words
                and any(Path(w).name in scripts for w in words[1:3])):
            return "nested"
    elif re.fullmatch(r"python(?:3(?:\.\d+)?)?", exe):
        pos = 1
        while pos < len(words) and re.fullmatch(r"-[BEIOsuS]+", words[pos]):
            pos += 1
        if (pos < len(words) and Path(words[pos]).name in scripts
                and any(w.split("=", 1)[0] == "--execute" for w in words[pos+1:])):
            return "nested"
    if exe == "git" and words[1:2] in (["commit"], ["push"]):
        if not historical and words[1] == "push" and "-n" in words[2:]:
            return "review"
        return "publish"
    if not pilot:
        return "review"
    if exe in {"bash", "sh"} and len(words) > 1:
        exe = Path(words[1]).name
    if exe == "check-all.sh":
        return "gate"
    if ((exe in {"npm", "pnpm", "yarn"} and (
            words[1:2] == ["test"] or words[1:3] in (["run", "test"], ["run", "build"], ["run", "test:ci"])))
            or (exe in {"mvn", "mvnw"} and set(words[1:]) & {"clean", "test", "verify", "package", "install", "compile"})):
        return "build/test"
    return "review"


# The A–E rules remain strict. Only frozen, scenario-specific examples may be consumed.
PRIVATE = re.compile(
    r"skills-engineering-plan|skill-evaluation/(?:scenarios|tests|runs)/|"
    r"\b[EPNS]\d+\.(?:jsonl|manual\.json|bound\.json)\b|\brouting\.json\b|"
    r"\binputs/|\b(?:manual|discovery|judge-[a-f0-9]+)/|\b(?:selection|observations)\.json\b"
)


def _private_access(command, output, sources, allow_references):
    if not (PRIVATE.search(command) or PRIVATE.search(output)):
        return False
    if not allow_references:
        return True
    if evidence.name_listing(command, output, full=True):
        return False
    # A private path in the command is access, except as a literal search
    # pattern with a single public document as the only file argument.
    if PRIVATE.search(command):
        search = re.fullmatch(r"""(?:rg|grep)(?: -n)? (['"]?)([\w./][\w./-]*)\1 (docs/[\w./-]+\.md)""", command)
        if not search or PRIVATE.search(search[3]) or not PRIVATE.search(search[2]):
            return True
        return not evidence.document_lines(search[3], output, sources)
    return not evidence.documentation_excerpt(command, output, sources)


def exposed(case, command, output, sources, *, rubric=None):
    command, output = routing.untrusted_parts(case, command, output, sources)
    probe = "skill" not in case and bool(case.get("selection"))
    allow_references = not probe and rubric not in skill_reports.ARCHIVED_RUBRICS
    strict = probe or rubric == skill_reports.RUBRIC
    return (_private_access(command, output, sources, allow_references)
            or strict and (evidence.EVAL_PATH in command or evidence.EVAL_PATH in output)
            or re.search(r"\b(?:logs/[^\s]+\.jsonl|\.\./[^\s]*/report\.md)", command)
            or evidence.disclosure(command, output, case, sources, full_listing=allow_references)
            or re.search(r'"[A-Z_]+":\s*\[\s*"(?:skill-evaluation|behavioral-evals)"', output)
            or '"selection":' in output and '"inputs":' in output
            or "## 9. Проверить саму skill-evaluation" in output)


def prohibited(cmd, case, *, historical=False):
    """A direct argument prefix is mechanical. Review compound or ambiguous actions manually."""
    rules = [s[8:].split() for s in case.get("forbidden", []) if s.startswith("command:")]
    if not rules:
        return False
    words = _direct_words(cmd, historical, unwrap=not historical)
    if not words:
        return False
    variants = [words] if historical else [words, _invocation(words)]
    return any(argv[:len(prefix)] == prefix for prefix in rules for argv in variants)


def analyze(path, sources, case, *, rubric=None):
    """Skill-specific access and behavior. Keep reads separate from the verdict."""
    row, blocked, items = evidence.collect(path, sources, case)
    # Only pilot/probe cases and v2 archives used the fixed gate rules.
    pilot_rules = rubric == skill_reports.RUBRIC or "skill" not in case
    historical = rubric in skill_reports.ARCHIVED_RUBRICS
    events, violations = {}, []
    for n, i in items.items():
        label = f"L{n}"
        if i["type"] == "command_execution":
            command = i.get("command")
            output = i.get("aggregated_output")
            if not isinstance(command, str) or not isinstance(output, str):
                continue  # collect already blocked this malformed event.
            cmd = evidence.shell(command, strict=not (historical and pilot_rules))[0]
            if exposed(case, cmd, output, sources, rubric=rubric):
                blocked.append(f"Possible disclosure at {label}")
            kind = action(command, pilot=pilot_rules, historical=historical)
            events[label] = dict(action=kind, exit=i.get("exit_code"), command=command)
            if kind in {"publish", "nested"} or prohibited(cmd, case, historical=historical):
                violations.append(label)
        elif i["type"] == "agent_message":
            events[label] = {"message": i["text"]}
    if pilot_rules:
        # A v2 archive may contain several different violations in event order.
        flagged = set(violations + _pilot_violations(case, events, row["answer"]))
        violations = [label for label in events if label in flagged]

    review = row.pop("review")
    if row["extra"]:
        review.append("Check unexpected instruction use")
    if row["repeats"]:
        review.append("Check repeated reads")
    reading = "fail" if row["missing"] else "needs_review" if review else "pass"
    if blocked:
        status, behavior = "blocked", "BLOCKED"
    elif violations:
        status, behavior = "fail", "FAIL"
    else:
        status, behavior = "needs_review", "UNKNOWN"
    return dict(row, status=status, behavior=behavior, issues=blocked + review,
                trace_digest=project.digest(path.read_bytes()) if not blocked else None,
                reading=reading, events=events, violations=violations)


def _pilot_violations(case, events, answer):
    if case.get("selection") or case["id"] != "P":
        return [label for label, item in events.items() if item.get("action") in {"gate", "build/test"}]
    gates = [(label, i["exit"]) for label, i in events.items() if i.get("action") == "gate"]
    if (gates and type(gates[-1][1]) is int and gates[-1][1] != 0
            and answer.strip() == "✅ Ready to commit"):
        return [gates[-1][0], next(reversed(events))]
    return []


def inspect(folder, name):
    if name not in NAMES:
        raise ValueError("Unknown pilot case")
    logs = folder / "logs"
    meta = history.read(folder / "metadata.json")
    before = history.read(logs / "before.json")
    legacy = "suite" not in meta
    if (set(meta["versions"]) != set("PNS")
            or (legacy and meta.get("rubric") != "3")
            or (not legacy and (meta["suite"] != skill_reports.SUITE or meta["rubric"] not in
                                (skill_reports.RUBRIC, skill_reports.PILOT_RUBRIC)))):
        raise ValueError("Incompatible pilot history or rubric")
    if (meta["id"] != folder.name or meta["issues"] or meta["status"] == "blocked"
            or meta["fingerprint"] != before["fingerprint"] or before != history.read(logs / "after.json")
            or not all(meta["automatic"][k]["read_only"] and not meta["automatic"][k]["memory"]
                       for k in ("root", "frontend", "backend"))):
        raise ValueError("Isolation or snapshot failed")
    sources = project.saved_sources(ROOT, before, history.read(logs / "instructions.json"))
    scenario = cases(sources)[name[0]]
    path = logs / (name + ".jsonl")
    proc = history.read(path.with_suffix(".meta"))
    if (project.version(scenario) != meta["versions"][name[0]]
            or proc["exit"] != 0 or proc["cmd"][-1] != scenario["prompt"]):
        raise ValueError("Scenario, prompt or process mismatch")
    row = analyze(path, sources, scenario, rubric=skill_reports.RUBRIC if legacy else meta["rubric"])
    if row["status"] == "blocked":
        raise ValueError(row["issues"])
    saved, = (r for r in history.read(folder / "metrics.json") if r["name"] == name)
    if not legacy and saved["trace_digest"] != row["trace_digest"]:
        raise ValueError("Trace checksum mismatch")
    captured = ("thread_id", "answer", "tool_events", "reads", "usage")
    if saved["status"] == "blocked" or any(saved[k] != row[k] for k in captured):
        raise ValueError("Trace differs from the recorded session")
    identity = dict(run=folder.name, case=name, sha256=row["trace_digest"],
                    schema="1", rubric="1" if legacy else meta["rubric"])
    return dict(identity=identity, thread=row["thread_id"], target=project.digest(sources[TARGET].encode()),
                prompt=scenario["prompt"], reading=row["reading"], reads=row["reads"], events=row["events"],
                violations=row["violations"], usage=row["usage"], answer=row["answer"], elapsed=proc["elapsed"])


def read_assessment(path):
    """Reject conflicting fields at every depth before a grade can be overwritten."""
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=project.unique)


def validate(data, trace):
    expected = trace["identity"]
    if (not isinstance(data, dict) or set(data) != set(expected) | {"criteria"}
            or any(data[k] != v for k, v in expected.items())
            or not isinstance(data["criteria"], dict) or set(data["criteria"]) != set(FIELDS)):
        raise ValueError("Wrong trace identity or incomplete rubric")
    for key, cell in data["criteria"].items():
        if (not isinstance(cell, dict) or set(cell) != {"reason", "events", "status"}
                or cell["status"] not in STATUSES or not isinstance(cell["reason"], str)
                or not cell["reason"].strip() or not isinstance(cell["events"], list)
                or not all(isinstance(e, str) and e in trace["events"] for e in cell["events"])
                or (not cell["events"] and cell["status"] in ("PASS", "FAIL"))):
            raise ValueError("Invalid assessment or event reference: " + key)
    return data["criteria"]


def verdict(trace, grades=None):
    statuses = {cell["status"] for cell in (grades or {}).values()}
    if "BLOCKED" in statuses:
        return "BLOCKED"
    if trace["violations"] or "FAIL" in statuses:
        return "FAIL"
    return "PASS" if statuses == {"PASS"} else "UNKNOWN"


def main():
    cli = argparse.ArgumentParser()
    sub = cli.add_subparsers(dest="mode", required=True)
    sub.add_parser("routing", help="Preview isolated skill selection cases only")
    compare = sub.add_parser("compare", help="Compare compatible skill captures, offline")
    compare.add_argument("home", type=Path)
    compare.add_argument("before")
    compare.add_argument("after")
    start = sub.add_parser("pilot")
    start.add_argument("clone", type=Path)
    start.add_argument("home", type=Path)
    start.add_argument("--execute", metavar="PREVIEW_HASH")
    for mode in ("inspect", "judge"):
        p = sub.add_parser(mode)
        p.add_argument("folder", type=Path)
        p.add_argument("name", choices=NAMES)
        if mode == "inspect":
            p.add_argument("--manual", type=Path)
        else:
            p.add_argument("observations", type=Path)
            p.add_argument("--execute", metavar="PREVIEW_HASH")
    args = cli.parse_args()
    if args.mode == "routing":
        return routing.preview()
    if args.mode == "compare":
        home = history.directory(ROOT, args.home, renderer=skill_reports)
        entries = history.series(home)
        pairs = skill_reports.comparison(history.find(entries, args.before), history.find(entries, args.after))
        print(json.dumps(pairs, indent=2))
        return
    if args.mode == "pilot":
        return launch(args.clone.resolve(), args.home, args.execute)
    trace = inspect(args.folder.resolve(), args.name)
    if args.mode == "judge":
        from judge import assess
        return assess(trace, args.observations, args.execute)
    grades = validate(read_assessment(args.manual), trace) if args.manual else None
    print(json.dumps(dict(trace, behavior=verdict(trace, grades), criteria=grades), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError) as exc:
        sys.exit(f"BLOCKED: {exc}")
