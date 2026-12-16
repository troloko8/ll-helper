#!/usr/bin/env python3
"""Render CI test and bundle results from runner-generated reports."""

import json
import os
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET


def safe_excerpt(value, limit=200, redact_opaque=True):
    line = next((part.strip() for part in (value or "").splitlines() if part.strip()), "")
    line = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line)
    line = re.sub(r"(?i)\bhttps?://\S+", "[url]", line)
    line = re.sub(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", "[email]", line)
    line = re.sub(r"(?i)\bBearer\s+\S+", "Bearer [redacted]", line)
    line = re.sub(
        r"(?i)\b(password|passwd|secret|token|api[_-]?key|authorization|access[_-]?token|refresh[_-]?token)\b(\s*[:=]\s*)\S+",
        r"\1\2[redacted]",
        line,
    )
    line = re.sub(r"(['\"]).*?\1", "[value]", line)
    line = re.sub(r"<[^<>]{1,200}>", "[value]", line)
    line = re.sub(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b", "[redacted]", line)
    if redact_opaque:
        line = re.sub(r"\b[A-Za-z0-9_-]{40,}\b", "[redacted]", line)
    line = re.sub(r"\s+", " ", line).strip()
    if len(line) > limit:
        line = line[: limit - 1].rstrip() + "…"
    return line


def markdown_code(value):
    return "`" + value.replace("`", "'") + "`"


def test_results(paths):
    totals = dict(tests=0, failures=0, errors=0, skipped=0)
    failed_tests = []
    case_count = 0
    for path in paths:
        root = ET.parse(path).getroot()
        suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
        for suite in suites:
            for key in totals:
                totals[key] += int(suite.get(key, "0"))
        for case in root.iter("testcase"):
            case_count += 1
            issue = next((child for child in case if child.tag in ("failure", "error")), None)
            if issue is None:
                continue
            name = " > ".join(filter(None, (case.get("classname"), case.get("name"))))
            name = safe_excerpt(name or "Unnamed test", limit=260, redact_opaque=False)
            issue_type = safe_excerpt(issue.get("type") or issue.tag, limit=80)
            message = safe_excerpt(issue.get("message") or issue.text)
            reason = f"{issue_type}: {message}" if message and message != issue_type else issue_type
            failed_tests.append(f"- {markdown_code(name)} — {markdown_code(reason)}")
    return totals, failed_tests, case_count


def unavailable(label, outcome, reason, evidence_errors=None):
    if outcome == "success" and evidence_errors is not None:
        evidence_errors.append(f"{label}: {reason}")
    return f"{label}: **report unavailable** ({reason}; step: {outcome})."


def test_section(outcome, paths, evidence_errors=None, blocked_by=None):
    if outcome == "skipped":
        return f"Tests: **not run** ({blocked_by or 'an earlier CI step stopped this job'})."
    if not paths:
        return unavailable("Tests", outcome, "XML was not produced", evidence_errors)
    try:
        counts, failed_tests, case_count = test_results(paths)
    except (ET.ParseError, OSError, ValueError) as error:
        return unavailable("Tests", outcome, f"XML could not be read: {type(error).__name__}", evidence_errors)
    if counts["tests"] == 0 or counts["tests"] != case_count or counts["tests"] < sum(
        counts[key] for key in ("failures", "errors", "skipped")
    ) or len(failed_tests) != counts["failures"] + counts["errors"]:
        return unavailable("Tests", outcome, "XML counters disagree with test cases", evidence_errors)
    passed = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
    status = {"success": "passed", "failure": "failed"}.get(outcome, outcome)
    summary = (
        f"Tests: **{status}** — {passed} passed, {counts['failures']} failed, "
        f"{counts['errors']} errors, {counts['skipped']} skipped "
        f"({counts['tests']} total)."
    )
    if failed_tests:
        summary += "\n\nFailed tests (first 5):\n" + "\n".join(failed_tests[:5])
        if len(failed_tests) > 5:
            summary += f"\n\n…and {len(failed_tests) - 5} more; see the job log."
    return summary


def bundle_section(outcome, path, evidence_errors=None, blocked_by=None):
    if outcome == "skipped":
        return [f"Bundle budgets: **not run** ({blocked_by or 'an earlier CI step stopped this job'})."]
    if not path.exists():
        return [unavailable("Bundle budgets", outcome, "metrics were not produced", evidence_errors)]
    try:
        checks = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(checks, list) or not checks:
            raise ValueError("empty or invalid metrics")
        if not all(
            isinstance(check, dict)
            and isinstance(check.get("label"), str)
            and type(check.get("bytes")) in (int, float)
            and type(check.get("limit")) in (int, float)
            and check["bytes"] >= 0 and check["limit"] > 0
            and isinstance(check.get("passed"), bool)
            for check in checks
        ):
            raise ValueError("incomplete metrics")
    except (OSError, json.JSONDecodeError, ValueError) as error:
        return [unavailable("Bundle budgets", outcome, f"metrics could not be read: {type(error).__name__}", evidence_errors)]
    entry = [check for check in checks if check["label"].startswith("Entry +")]
    cold = [check for check in checks if check["label"].startswith("Cold ")]
    chunks = [check for check in checks if check["label"].startswith("Chunk ")]
    if not entry or not cold or not chunks:
        return [unavailable("Bundle budgets", outcome, "metrics are incomplete", evidence_errors)]
    selected = entry + [max(cold, key=lambda c: c["bytes"])] + [max(chunks, key=lambda c: c["bytes"])]
    selected += [check for check in checks if not check["passed"] and check not in selected]
    rows = ["Bundle budgets (largest cold route and chunk shown; all checks remain in build logs):",
            "| Check | Actual | Budget | Result |", "|---|---:|---:|---|"]
    for check in selected:
        label = check["label"].replace("|", "\\|")
        rows.append(
            f"| {label} | {check['bytes'] / 1000:.2f} kB | "
            f"{check['limit'] / 1000:.2f} kB | {'pass' if check['passed'] else 'fail'} |"
        )
    return rows


def run_context(environment):
    server = environment.get("GITHUB_SERVER_URL", "")
    repo = environment.get("GITHUB_REPOSITORY", "")
    run_id = environment.get("GITHUB_RUN_ID", "")
    attempt = environment.get("GITHUB_RUN_ATTEMPT", "")
    sha = environment.get("GITHUB_SHA", "")
    ref = environment.get("GITHUB_REF_NAME", "")
    if not (re.fullmatch(r"https://[A-Za-z0-9.-]+", server)
            and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
            and run_id.isdecimal() and attempt.isdecimal()
            and re.fullmatch(r"[0-9a-fA-F]{40}", sha)):
        return "Evidence: local run; no GitHub run or commit link."
    base = f"{server}/{repo}"
    check_run_id = environment.get("CI_CHECK_RUN_ID", "")
    job_log = (
        f"[Job log]({base}/actions/runs/{run_id}/job/{check_run_id})."
        if re.fullmatch(r"[1-9][0-9]*", check_run_id)
        else "Direct job link unavailable; select the job from the run link above."
    )
    return (
        f"Evidence: [run {run_id}, attempt {attempt}]({base}/actions/runs/{run_id}?attempt={attempt}) · "
        f"[commit {sha[:7]}]({base}/commit/{sha}) · "
        f"{markdown_code(repo)} / {markdown_code(safe_excerpt(ref, limit=100, redact_opaque=False))}. "
        f"{job_log}"
    )


def step_statuses(steps):
    labels = {"success": "passed", "failure": "failed", "skipped": "not run", "cancelled": "not run"}
    blocker = next((name for name, outcome in steps if outcome == "failure"), None)
    lines = ["Check steps:"]
    for name, outcome in steps:
        status = labels.get(outcome, "not run")
        detail = f" (after {blocker} failed)" if status == "not run" and blocker else ""
        lines.append(f"- {name}: **{status}**{detail}")
    return lines, blocker


def render(kind, directory, environment=None, evidence_errors=None):
    environment = os.environ if environment is None else environment
    evidence_errors = [] if evidence_errors is None else evidence_errors
    if kind == "frontend":
        steps = [
            ("Install dependencies", environment.get("INSTALL_OUTCOME", "skipped")),
            ("Summary renderer tests", environment.get("RENDERER_OUTCOME", "skipped")),
            ("Formatting", environment.get("FORMAT_OUTCOME", "skipped")),
            ("Lint", environment.get("LINT_OUTCOME", "skipped")),
            ("Frontend tests", environment.get("TEST_OUTCOME", "skipped")),
            ("Bundle checker tests", environment.get("BUNDLE_CHECK_OUTCOME", "skipped")),
            ("Production build and bundle budgets", environment.get("BUILD_OUTCOME", "skipped")),
        ]
        statuses, blocker = step_statuses(steps)
        lines = ["## Frontend CI", "", run_context(environment), "", *statuses, "", test_section(
            environment.get("TEST_OUTCOME", "skipped"),
            list(directory.glob("ci-vitest.xml")),
            evidence_errors,
            f"after {blocker} failed" if blocker else None,
        ), ""]
        lines.extend(bundle_section(
            environment.get("BUILD_OUTCOME", "skipped"),
            directory / "ci-bundle-metrics.json",
            evidence_errors,
            f"after {blocker} failed" if blocker else None,
        ))
    elif kind == "backend":
        outcome = environment.get("VERIFY_OUTCOME", "skipped")
        statuses, blocker = step_statuses([("Backend verify", outcome)])
        lines = ["## Backend CI", "", run_context(environment), "", *statuses, "", test_section(
            outcome,
            sorted((directory / "target/surefire-reports").glob("TEST-*.xml")),
            evidence_errors,
            f"after {blocker} failed" if blocker else None,
        )]
    else:
        raise ValueError("Expected frontend or backend")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    errors = []
    summary = render(sys.argv[1], Path.cwd(), evidence_errors=errors)
    destination = os.environ.get("GITHUB_STEP_SUMMARY")
    if destination:
        with open(destination, "a", encoding="utf-8") as output:
            output.write(summary)
    else:
        print(summary, end="")
    if errors:
        sys.exit(1)
