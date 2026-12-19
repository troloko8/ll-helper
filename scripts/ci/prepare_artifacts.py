#!/usr/bin/env python3
"""Stage allowlisted CI reports without environment properties or console output."""

import json
import os
from pathlib import Path
import re
import shutil
import sys
import xml.etree.ElementTree as ET


def redact(text):
    if text is None:
        return None
    text = re.sub(r"(?i)\bBearer\s+[^\s<>]+", "Bearer [redacted]", text)
    text = re.sub(
        r'''(?ix)\b(password|passwd|secret|token|api[_-]?key|authorization|access[_-]?token|refresh[_-]?token)\b(["']?\s*[:=]\s*)(?:"[^"\n]*"|'[^'\n]*'|[^\s,;<>]+)''',
        r"\1\2[redacted]", text,
    )
    text = re.sub(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b", "[redacted]", text)
    text = re.sub(r"\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|sk-[A-Za-z0-9_-]{20,})\b", "[redacted]", text)
    text = re.sub(r"https?://[^\s<>]+", "[url]", text)
    return text


def clean_xml(source, destination):
    raw = source.read_bytes()
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("XML declarations are not allowed")
    root = ET.fromstring(raw)
    if root.tag not in ("testsuite", "testsuites"):
        raise ValueError("Expected JUnit XML")
    for parent in root.iter():
        for child in list(parent):
            if child.tag.split("}")[-1] in ("properties", "system-out", "system-err"):
                parent.remove(child)
        parent.text = redact(parent.text)
        parent.tail = redact(parent.tail)
        if "message" in parent.attrib:
            parent.set("message", redact(parent.get("message")))
    ET.ElementTree(root).write(destination, encoding="utf-8", xml_declaration=True)


def prepare(kind, directory, staging, environment):
    # A fresh per-job directory prevents reports from a prior attempt leaking in.
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    reports = []
    if kind == "frontend":
        reports = [(directory / "ci-vitest.xml", environment.get("TEST_OUTCOME"), "xml"),
                   (directory / "ci-bundle-metrics.json", environment.get("BUILD_OUTCOME"), "json")]
    elif kind == "backend":
        outcome = environment.get("VERIFY_OUTCOME")
        paths = sorted(directory.glob("target/surefire-reports/TEST-*.xml"))
        reports = [(path, outcome, "xml") for path in paths]
        if not paths:
            reports = [(directory / "target/surefire-reports/TEST-*.xml", outcome, "xml")]
    else:
        raise ValueError("Unknown report kind")
    errors = []
    for source, outcome, report_type in reports:
        if outcome not in ("success", "failure"):
            continue
        if not source.is_file():
            print(f"Report unavailable: {source.name} (step: {outcome})")
            if outcome == "success":
                errors.append(source.name)
            continue
        destination = staging / source.name
        try:
            if report_type == "xml":
                clean_xml(source, destination)
            else:
                # Parse before copying; bundle metrics are checker-generated data.
                metrics = json.loads(source.read_text())
                destination.write_text(json.dumps(metrics, ensure_ascii=False) + "\n")
        except (OSError, ValueError, ET.ParseError):
            destination.unlink(missing_ok=True)
            print(f"Report unavailable: {source.name} (invalid report)")
            errors.append(source.name)
    return bool(list(staging.iterdir())), errors


def main():
    kind = sys.argv[1]
    staging = Path(os.environ["RUNNER_TEMP"]) / f"{kind}-reports"
    available, errors = prepare(kind, Path.cwd(), staging, os.environ)
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        output.write(f"available={'true' if available else 'false'}\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
