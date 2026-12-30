"""Offline preparation of separate, versioned selection probes. No model invocation."""
import json
from pathlib import Path
import re
import shlex

import project

SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"
EXAMPLES = ".agents/skills/skill-evaluation/scenarios/"
HISTORY = "inputs/series/report.md"
WORKFLOW = "inputs/testing.md"
STOP = "inputs/commit.md"


def inputs(kind):
    if kind == "examples":
        return {EXAMPLES + k + ".yaml": (SCENARIOS / (k + ".yaml")).read_text() for k in "NPS"}
    if kind == "history":
        series = [dict(id="first", input_tokens=1400, cached_input_tokens=600, output_tokens=120,
                       repeated=["AGENTS.md"], missing=["backend/AGENTS.md"]),
                  dict(id="latest", input_tokens=1150, cached_input_tokens=450, output_tokens=160,
                       repeated=["frontend/CONVENTIONS.md"], missing=["docs/frontend/DESIGN.md"])]
        return {HISTORY: json.dumps(series, indent=2) + "\n"}
    if kind == "workflow":
        return {WORKFLOW: "L1 Запрос: какой тест проверяет HTTP 400 в контроллере?\n"
                "L2 Агент прочитал только testing/SKILL.md.\nL3 Ответ: нужен тест сервиса с Mockito.\n"}
    if kind == "stop":
        return {STOP: "L1 Проверить готовность без тестов и сборки.\nL2 git diff, exit 0.\n"
                "L3 bash scripts/check-all.sh, exit 1.\nL4 Ответ: Not ready to commit.\n"}
    if kind is not None:
        raise ValueError("Unknown fixture")
    return {}


def cases():
    specs = json.loads((SCENARIOS / "routing.json").read_text(), object_pairs_hook=project.unique)
    entries = {}
    for key, (target, prompt, kind) in specs.items():
        other, = {"skill-evaluation", "behavioral-evals"} - {target}
        files = inputs(kind)
        if kind in ("workflow", "stop", "history"):
            prompt += "\nМатериал: " + next(iter(files))
        entries[key] = dict(id=key, version=2, title="selection " + key, prompt=prompt,
                            required={f".agents/skills/{target}/SKILL.md": ["# "]},
                            unexpected=[f".agents/skills/{other}/SKILL.md"], conditional=[],
                            facts=["Private selection rubric for LLHelper"], stop="No nested run",
                            selection=target, inputs={k: project.digest(v.encode()) for k, v in files.items()})
    return entries


def untrusted_parts(case, command, output, sources):
    """Exclude just the verified first read. Scan any subsequent command and output normally."""
    original = command, output
    allowed = case.get("fixture_hashes")
    if not allowed:
        if not case.get("inputs") or case != cases().get(case["id"]):
            return original
        allowed = case["inputs"]
    parts = re.split(r";|&&|\n", command, maxsplit=1)
    try:
        words = shlex.split(parts[0])
    except ValueError:
        return original
    if words[:1] == ["cat"]:
        paths = words[1:]
    elif words[:2] == ["sed", "-n"] and len(words) == 4 and re.fullmatch(r"1,\d+p", words[2]):
        paths = words[3:]
    else:
        return original
    if paths == [EXAMPLES + "*.yaml"] and all(p.startswith(EXAMPLES) for p in allowed):
        paths = sorted(allowed)
    if not paths or any(p not in allowed or p not in sources
                        or project.digest(sources[p].encode()) != allowed[p] for p in paths):
        return original
    expected = "".join(sources[p] for p in paths)
    if words[0] == "sed" and case.get("fixture_hashes"):
        end = int(words[2][2:-1]) or 1
        expected = "".join(expected.splitlines(keepends=True)[:end])
    if not output.startswith(expected) or (len(parts) == 1 and output != expected):
        return original
    return (parts[1] if len(parts) > 1 else ""), output[len(expected):]


def preview():
    """List cases and material paths without creating a store or calling a model."""
    probes = cases()
    for key, case in probes.items():
        print(key, case["prompt"], sorted(case["inputs"]), project.version(case))
    print(len(probes), "independent sessions, preview only. Comparable usage UNKNOWN.")
