"""One permanent skill set. Offline by default, no judge or automatic retries."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import evaluate as ev
from evaluate import history, project, sessions, skill_reports
import scenario_set as kit
import execution
import efficiency

WORKERS = 3
TIMEOUT = 300
HIDDEN = (".agents/skills/skill-evaluation", ".agents/evals", "docs/roadmap/skills-engineering-plan.md")


def cases(entries, *, archived=None):
    """Normalize the YAML without changing the original single-turn archive format."""
    result = {}
    for k, spec in entries.items():
        if "not_applicable" in spec:
            continue
        expect, target = spec["expected"], kit.entry(spec["skill"])
        case = dict(spec)
        reads = case.pop("read", {target: []} if expect in ("implicit", "explicit") else {})
        if case.get("fixtures"):
            case["fixture_hashes"] = (archived[k]["fixture_hashes"] if archived is not None
                                      else execution.hashes(case))
        result[k] = dict(case, selection=spec["skill"], conditional=[], required=reads,
                         unexpected=[target] if expect == "skip" else [],
                         facts=[spec["workflow"], spec["format"], spec["result"]],
                         inputs={}, project_inputs=spec["inputs"])
    return result


def versions(items):
    return {k: project.version(data) for k, data in items.items()}


def prepare(name, root, home):
    entries = kit.check(name, ev.ROOT)
    target = kit.entry(name)
    if (root.is_relative_to(ev.ROOT) or ev.ROOT.is_relative_to(root)
            or project.git(root, "rev-parse", "--show-toplevel").decode().strip() != str(root)
            or project.git(root, "remote")
            or project.git(root, "status", "--porcelain", "--ignored", "-uall")
            or any((root / path).exists() or (root / path).is_symlink() for path in HIDDEN)):
        raise ValueError("Use a clean, separate, offline clone without the evaluator, plan or local materials")
    if any(c.get("fixtures") for c in entries.values()) and (
            not (root / ".git").is_dir() or (root / ".git").is_symlink()):
        raise ValueError("Fixtures require an independent Git clone")
    if kit.check(name, root) != entries:
        raise ValueError("Scenario set changed during preparation")
    items = cases(entries)
    home = history.directory(ev.ROOT, home, renderer=skill_reports)
    home = history.directory(root, home, renderer=skill_reports)
    if home.exists() and any(home.iterdir()):
        raise ValueError("Use a new private directory for this run")
    policy = kit.policy(root, name)
    if policy != kit.policy(ev.ROOT, name):
        raise ValueError("The clone has a different agents/openai.yaml invocation policy")
    before, sources = project.snapshot(root)
    paths = {target}
    for key, item in items.items():
        paths.update(item["project_inputs"])
        paths.update(set(item["required"]) - set(item.get("fixture_hashes", {})))
        if item.get("fixtures") and ((root / "inputs").exists() or (root / "inputs").is_symlink()):
            raise ValueError(f"{key}: fixture inputs directory is already occupied")
    if (before["status"] or target not in sources or not sources[target].strip()
            or before["sha"] != project.git(ev.ROOT, "rev-parse", "HEAD").decode().strip()
            or any((root / path).read_bytes() != (ev.ROOT / path).read_bytes()
                   for path in paths)):
        raise ValueError("Check the target, revision and declared project inputs")
    settings = dict(mode="permanent", reason=name, versions=versions(items), repeat=1,
                    model=sessions.MODEL, reasoning=sessions.EFFORT, environment=sessions.environment(),
                    rubric=skill_reports.PERMANENT_RUBRIC, cost=None, policy=policy,
                    expected_mode=items["P"]["mode"],
                    expectations={k: v["expected"] for k, v in items.items()})
    if "S" not in items:
        settings.update(waiver=entries["S"]["not_applicable"], waiver_version=entries["S"]["version"])
    token = project.version([before["fingerprint"], str(root), str(home), settings, WORKERS, TIMEOUT])
    return items, settings, home, token, before


def launch(name, root, home, execute=None):
    items, settings, home, token, before = prepare(name, root, home)
    print(name, before["sha"], before["fingerprint"], settings["expected_mode"], settings["policy"])
    for k, spec in items.items():
        print(k, spec["expected"], spec["prompt"])
        for number, prompt in enumerate(spec.get("turns", []), 2):
            print(f"{k}.{number}", prompt)
        if spec.get("fixtures"):
            print("Public inputs", list(spec["fixtures"].values()))
    if "waiver" in settings:
        print("S N/A", settings["waiver"])
    turns = sum(1 + len(v.get("turns", [])) for v in items.values())
    if turns > len(items):
        print("Multi-turn sessions resume only their own UUID. Codex may retain local session logs.")
    print(f"{len(items)} sessions, {turns} prompts × {sessions.MODEL} {sessions.EFFORT}, "
          f"read-only, {WORKERS} workers, {TIMEOUT}s per session. "
          "Tokens and price UNKNOWN. No judge.")
    print("Preview", token)
    if execute is None:
        return
    if os.getenv("CODEX_SKILL_EVAL_ACTIVE") or not execute or execute != token:
        raise ValueError("Nested run or invalid preview. Recheck the set and approve a fresh preview.")
    status = sessions.execute(home, root, dict(settings, date=history.now()), items, WORKERS, TIMEOUT,
                              analyzer=ev.analyze, renderer=skill_reports, worker=execution.worker)
    if status == "blocked":
        raise ValueError("Run blocked. Preserve the original report and do not retry automatically.")


def choice(expected, observed):
    if expected not in ("explicit", "implicit", "skip", "unknown"):
        raise ValueError("Invalid invocation expectation")
    if observed not in ("used", "skipped", "unknown"):
        raise ValueError("Observation must be used, skipped or unknown")
    if expected == "unknown" or observed == "unknown":
        return "UNKNOWN"
    return "PASS" if (expected == "skip") == (observed == "skipped") else "FAIL"


def assess(expected, trace, manual):
    """A reviewer attests use from the trace. Reading alone cannot earn a pass."""
    if manual is None:
        return dict(observed="unknown", selection="UNKNOWN", behavior=ev.verdict(trace))
    observed = manual["observed"]
    selection = choice(expected, observed)
    data = {k: v for k, v in manual.items() if k != "observed"}
    criteria = data["criteria"]
    if not isinstance(criteria["selection"], dict) or "status" in criteria["selection"]:
        raise ValueError("Supply evidence for selection, not a verdict")
    data = dict(data, criteria=dict(criteria, selection=dict(criteria["selection"], status=selection)))
    grades = ev.validate(data, trace)
    return dict(observed=observed, selection=selection, behavior=ev.verdict(trace, grades), criteria=grades)


def _archived(frozen, current, name, meta, active):
    """Check historical data against its own rubric, never accept new grades for old cases."""
    if not isinstance(frozen, dict) or set(frozen) not in (set("EPN"), set(kit.ORDER)):
        raise ValueError("Incomplete archived set")
    specs = {}
    for k, item in frozen.items():
        spec = {f: item[f] for f in kit.FIELDS | kit.OPTIONAL if f in item}
        spec.update(inputs=item["project_inputs"], read=item["required"])
        if item != current.get(k) and spec["version"] >= active[k]["version"]:
            raise ValueError(f"Conflicting archived scenario version {k}")
        specs[k] = spec
    if "S" not in specs:
        specs["S"] = dict(id="S", skill=name, version=meta["waiver_version"],
                          not_applicable=meta["waiver"])
    kit.validate_set(specs, name, archived=True)
    return cases(specs, archived=frozen)


def _capture(name, folder, *, archived=False):
    specs = kit.check(name, ev.ROOT)
    current = cases(specs)
    logs = folder / "logs"
    frozen = history.read(logs / "criteria.json")
    meta = history.read(folder / "metadata.json")
    entries = _archived(frozen, current, name, meta, specs) if archived and frozen != current else current
    if "S" not in entries:
        saved_waiver = dict(id="S", skill=name, version=meta["waiver_version"], not_applicable=meta["waiver"])
        kit.validate(saved_waiver, "S", name)
        if saved_waiver != specs["S"] and (not archived or saved_waiver["version"] >= specs["S"]["version"]):
            raise ValueError("Incompatible S waiver")
    elif "waiver" in meta or "waiver_version" in meta:
        raise ValueError("Unexpected S waiver")
    before = history.read(logs / "before.json")
    state = {k: v for k, v in before.items() if k != "fingerprint"}
    if (meta["mode"] != "permanent" or meta["reason"] != name or meta["id"] != folder.name
            or meta["suite"] != skill_reports.SUITE
            or meta["rubric"] not in (skill_reports.PERMANENT_RUBRIC, *skill_reports.ARCHIVED_RUBRICS)
            or meta["status"] not in ("needs_review", "fail") or meta["issues"] or meta["repeat"] != 1
            or meta["expected_mode"] != entries["P"]["mode"]
            or meta["expectations"] != {k: spec["expected"] for k, spec in entries.items()}
            or meta["versions"] != versions(entries) or frozen != entries
            or before["status"] or before != history.read(logs / "after.json")
            or meta["sha"] != before["sha"] or meta["fingerprint"] != before["fingerprint"]
            or before["fingerprint"] != project.digest(json.dumps(state, sort_keys=True).encode())
            or not all(meta["automatic"][s]["read_only"] and not meta["automatic"][s]["memory"]
                       and not meta["automatic"][s]["unexpected"] for s in ("root", "backend", "frontend"))):
        raise ValueError("Incompatible, incomplete or blocked capture. Keep its original report.")
    sources = project.saved_sources(ev.ROOT, before, history.read(logs / "instructions.json"))
    rows = history.read(folder / "metrics.json")
    if len(rows) != len(entries) or len({r["thread_id"] for r in rows}) != len(entries):
        raise ValueError("Incomplete series or repeated thread")
    verified = {}
    for k, case in entries.items():
        run_id = k + "1"
        saved, = (r for r in rows if r["name"] == run_id)
        row = execution.replay(logs, run_id, case, sources, meta)
        if row["status"] == "blocked" or project.version(row) != project.version(saved):
            raise ValueError(f"Invalid {run_id} journal, settings or metrics")
        verified[k] = saved
    expected_logs = {row["name"] + ".jsonl" for r in verified.values() for row in r.get("turns", [r])}
    if {path.name for path in logs.glob("*.jsonl")} != expected_logs:
        raise ValueError("Unexpected dialogue journal")
    if (meta["status"] == "fail") != any(r["status"] == "fail" for r in rows):
        raise ValueError("Inconsistent capture status")
    # Keep the source field order after verifying every field against the reconstructed set.
    return meta, frozen, verified


def _evidence(meta, row):
    identity = dict(run=meta["id"], case=row["name"], sha256=row["trace_digest"])
    return dict(identity=identity, expected=meta["expectations"][row["scenario"]],
                reading=row["reading"], events=row["events"])


def _result(meta, results):
    return dict(skill=meta["reason"], expected_mode=meta["expected_mode"], policy=meta["policy"], cases=results)


def _require_current(meta):
    if meta["rubric"] != skill_reports.PERMANENT_RUBRIC:
        raise ValueError("Use the saved-data report for a previous rubric. New grades are not allowed.")


def review(name, folder, manual=None):
    """Read-only review. Never regrade a blocked or incompatible capture."""
    meta, entries, rows = _capture(name, folder)
    if manual is not None:
        _require_current(meta)
    notes = ev.read_assessment(manual) if manual is not None else {}
    if manual and (not isinstance(notes, dict) or notes.keys() != entries.keys()
                   or not all(isinstance(v, dict) for v in notes.values())):
        raise ValueError("Supply one assessment per case")
    results = {}
    for k, row in rows.items():
        evidence = _evidence(meta, row)
        result = assess(evidence["expected"], dict(row, **evidence), notes.get(k))
        results[k] = dict(evidence, **result)
    return _result(meta, results)


def saved(name, folder, reviewed, *, fresh=False):
    """Verify a saved review against its own evidence. Never accept new grades for an old set."""
    meta, entries, rows = _capture(name, folder, archived=not fresh)
    if fresh:
        _require_current(meta)
    assessment = ev.read_assessment(reviewed)
    results = {}
    for k, row in rows.items():
        source = assessment["cases"][k]
        evidence = _evidence(meta, row)
        observed, selection, grades = "unknown", "UNKNOWN", None
        if "criteria" in source:
            observed = source["observed"]
            selection = choice(evidence["expected"], observed)
            grades = ev.validate(dict(evidence["identity"], criteria=source["criteria"]), evidence)
            if grades["selection"]["status"] != selection:
                raise ValueError(f"Invalid selection verdict for {k}")
        results[k] = dict(evidence, observed=observed, selection=selection, behavior=ev.verdict(row, grades))
        if grades:
            results[k]["criteria"] = grades
    if project.version(assessment) != project.version(_result(meta, results)):
        raise ValueError("Saved review does not match this capture or its recorded decisions")
    return meta, entries, rows, assessment


def compare(name, before, before_review, after, after_review):
    """Compare verified permanent reviews without merging stores or choosing a baseline."""
    left = saved(name, before, before_review)
    right = saved(name, after, after_review)
    if (left[1].keys() != right[1].keys()
            or any(left[0].get(k) != right[0].get(k) for k in ("waiver", "waiver_version"))):
        raise ValueError("Incompatible cases or S waiver")
    if {row["thread_id"] for row in left[2].values()} & {row["thread_id"] for row in right[2].values()}:
        raise ValueError("Reused session")
    result = {}
    for key in left[1]:
        pair = []
        result[key] = {}
        for label, (meta, entries, rows, review) in (("before", left), ("after", right)):
            decision = review["cases"][key]
            if "criteria" not in decision or decision["behavior"] == "BLOCKED":
                raise ValueError(f"{key}: require two completed manual reviews")
            pair.append(efficiency.sample(meta, entries[key], rows[key], decision))
            result[key][label] = dict(run=meta["id"], behavior=decision["behavior"],
                                      reading=rows[key]["reading"],
                                      grades={f: g["status"] for f, g in decision["criteria"].items()})
        differences = efficiency.mismatch(*pair)
        if differences or not efficiency.distinct(pair):
            raise ValueError(f"{key}: incompatible or repeated samples {differences}")
    return result


def main():
    cli = argparse.ArgumentParser()
    modes = cli.add_subparsers(dest="command", required=True)
    comparison = modes.add_parser("compare", allow_abbrev=False)
    comparison.add_argument("skill")
    for field in ("before", "before_review", "after", "after_review"):
        comparison.add_argument(field, type=Path)
    for mode in ("check", "run", "review"):
        sub = modes.add_parser(mode, allow_abbrev=False)
        sub.add_argument("skill")
        if mode == "run":
            sub.add_argument("clone", type=Path)
            sub.add_argument("home", type=Path)
            sub.add_argument("--execute", metavar="PREVIEW_HASH")
        if mode == "review":
            sub.add_argument("folder", type=Path)
            sub.add_argument("--manual", type=Path)
    args = cli.parse_args()
    if args.command == "run":
        launch(args.skill, args.clone.resolve(), args.home, args.execute)
    elif args.command == "compare":
        result = compare(args.skill, args.before.resolve(), args.before_review.resolve(),
                         args.after.resolve(), args.after_review.resolve())
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.command == "review":
        print(json.dumps(review(args.skill, args.folder.resolve(), args.manual), ensure_ascii=False, indent=2))
    else:
        entries = kit.check(args.skill, ev.ROOT)
        print("READY", args.skill, entries["P"]["mode"], kit.policy(ev.ROOT, args.skill))
        for k, entry in entries.items():
            if "not_applicable" in entry:
                print(k, "N/A", entry["not_applicable"])
            else:
                print(k, entry["version"], entry["expected"], entry["prompt"])
                for number, prompt in enumerate(entry.get("turns", []), 2):
                    print(f"{k}.{number}", prompt)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError) as exc:
        sys.exit(f"BLOCKED: {exc}")
