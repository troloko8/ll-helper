#!/usr/bin/env python3
"""Render CI test and bundle results from runner-generated reports."""

import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


def test_totals(paths):
    totals = dict(tests=0, failures=0, errors=0, skipped=0)
    for path in paths:
        root = ET.parse(path).getroot()
        suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
        for suite in suites:
            for key in totals:
                totals[key] += int(suite.get(key, "0"))
    return totals


def test_section(outcome, paths):
    if outcome == "skipped":
        return "Tests: not run (an earlier CI step stopped this job)."
    if not paths:
        if outcome == "success":
            raise ValueError("Test step succeeded but no test report was produced")
        return "Tests: report unavailable; inspect the failed CI step."
    counts = test_totals(paths)
    passed = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
    return (
        f"Tests: **{outcome}** — {passed} passed, {counts['failures']} failed, "
        f"{counts['errors']} errors, {counts['skipped']} skipped "
        f"({counts['tests']} total)."
    )


def bundle_section(outcome, path):
    if not path.exists():
        if outcome == "success":
            raise ValueError("Build succeeded but no bundle metrics were produced")
        if outcome == "skipped":
            return ["Bundle budgets: not run (an earlier CI step stopped this job)."]
        return ["Bundle budgets: report unavailable; inspect the failed build step."]
    checks = json.loads(path.read_text(encoding="utf-8"))
    if not checks:
        raise ValueError("Bundle metrics are empty")
    entry = [check for check in checks if check["label"].startswith("Entry +")]
    cold = [check for check in checks if check["label"].startswith("Cold ")]
    chunks = [check for check in checks if check["label"].startswith("Chunk ")]
    selected = entry + [max(cold, key=lambda c: c["bytes"])] + [
        max(chunks, key=lambda c: c["bytes"])
    ]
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


def render(kind, directory):
    if kind == "frontend":
        lines = ["## Frontend CI", "", test_section(
            os.environ.get("TEST_OUTCOME", "skipped"),
            list(directory.glob("ci-vitest.xml")),
        ), ""]
        lines.extend(bundle_section(
            os.environ.get("BUILD_OUTCOME", "skipped"),
            directory / "ci-bundle-metrics.json",
        ))
    elif kind == "backend":
        lines = ["## Backend CI", "", test_section(
            os.environ.get("VERIFY_OUTCOME", "skipped"),
            sorted((directory / "target/surefire-reports").glob("TEST-*.xml")),
        )]
    else:
        raise ValueError("Expected frontend or backend")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    summary = render(sys.argv[1], Path.cwd())
    destination = os.environ.get("GITHUB_STEP_SUMMARY")
    if destination:
        with open(destination, "a", encoding="utf-8") as output:
            output.write(summary)
    else:
        print(summary, end="")
