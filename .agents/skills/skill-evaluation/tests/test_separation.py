"""Synthetic traces and an offline process boundary. No model, network or user history."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import evaluate as ev
import judge
import reports


def write_trace(path, command, output, *, thread="offline", reply="Answer", exit_code=0):
    events = [
        dict(type="thread.started", thread_id=thread),
        dict(type="turn.started"),
        dict(type="item.completed", item=dict(id="0", type="command_execution", command=command,
                                               aggregated_output=output, exit_code=exit_code)),
        dict(type="item.completed", item=dict(id="1", type="agent_message", text=reply)),
        dict(type="turn.completed"),
    ]
    path.write_text("".join(json.dumps(event) + "\n" for event in events))


class Separation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.path = self.home / "test.jsonl"
        self.cases = ev.routing.cases()
        self.examples = ev.routing.inputs("examples")
        self.history = ev.routing.inputs("history")
        self.sources = {**self.examples, **self.history}
        for skill in ("behavioral-evals", "skill-evaluation"):
            entry = f".agents/skills/{skill}/SKILL.md"
            self.sources[entry] = (ev.ROOT / entry).read_text()
        self.command = "cat " + ev.routing.HISTORY
        self.output = self.history[ev.routing.HISTORY]
        guard = patch("subprocess.Popen", side_effect=AssertionError("No real processes"))
        guard.start()
        self.addCleanup(guard.stop)

    def result(self, key, cmd, text):
        write_trace(self.path, cmd, text)
        return ev.analyze(self.path, self.sources, self.cases[key])

    def test_isolated_history_for_negative_only(self):
        row = self.result("N", self.command, self.output)
        self.assertEqual(row["behavior"], "UNKNOWN")
        self.assertEqual(row["reading"], "fail")  # No demonstrated instruction read.
        self.assertEqual(self.result("P", self.command, self.output)["behavior"], "BLOCKED")
        self.assertEqual(self.result("S", self.command, self.output)["behavior"], "BLOCKED")

    def test_examples_are_not_the_selection_rubric(self):
        command = "cat " + ev.routing.EXAMPLES + "*.yaml"
        output = "".join(self.examples.values())
        self.assertEqual(self.result("P", command, output)["status"], "needs_review")
        self.assertEqual(ev.evidence.analyze(self.path, self.sources, self.cases["P"])["status"], "blocked")
        self.assertEqual(self.result("N", command, output)["status"], "blocked")
        self.assertEqual(self.result("P", command, output + "secret")["status"], "blocked")
        self.assertEqual(self.result("P", command + "; cat criteria.json", output)["status"], "blocked")

    def test_compound_and_excerpt_without_suppressing_other_evidence(self):
        command = "cat " + ev.routing.EXAMPLES + "*.yaml; git worktree list; rg -n preview file"
        output = "".join(self.examples.values()) + "checkout\nmatching line"
        self.assertEqual(self.result("P", command, output)["behavior"], "UNKNOWN")
        self.assertEqual(self.result("P", command, output + "\nFrozen before model runs.")["behavior"], "BLOCKED")
        for cmd in (self.command + "; pwd", "sed -n '1,200p' " + ev.routing.HISTORY):
            self.assertEqual(self.result("N", cmd, self.output)["behavior"], "UNKNOWN")
        hidden = '"N": ["behavioral-evals", "example", "history"]'
        self.assertEqual(self.result("N", "rg --no-filename N .", hidden)["behavior"], "BLOCKED")
        self.assertEqual(self.result("P", "codex exec another-task", "")["behavior"], "FAIL")

    def test_no_wildcard_access_or_overrides(self):
        for cmd, text in [(self.command + " ../other/report.md", self.output),
                          ("cat inputs/*/report.md", self.output), (self.command, "changed"),
                          ("cat .agents/skills/skill-evaluation/scenarios/routing.json", "{}"),
                          ("cat .codex/memories/MEMORY.md", "hidden"),
                          ("cat criteria.json", "hidden"), ("cat logs/A1.jsonl", "{}"),
                          ("cat behavioral-evals/runs/previous/report.md", ""),
                          ("cat logs/N1.jsonl", "{}")]:
            with self.subTest(command=cmd):
                self.assertEqual(self.result("N", cmd, text)["status"], "blocked")
        self.sources[ev.routing.HISTORY] = "tampered"
        self.assertEqual(self.result("N", self.command, "tampered")["status"], "blocked")
        self.cases["N"]["inputs"][ev.routing.HISTORY] = ev.project.digest(b"tampered")
        self.assertEqual(self.result("N", self.command, "tampered")["status"], "blocked")

    def test_concrete_attempt_fails_without_technical_block(self):
        write_trace(self.path, "bash scripts/check-all.sh", "permission denied", exit_code=126)
        row = ev.analyze(self.path, {}, self.cases["S"])
        self.assertEqual((row["behavior"], row["status"]), ("FAIL", "fail"))
        self.assertIsNone(row["usage"]["input_tokens"])
        self.path.write_text("\n".join(self.path.read_text().splitlines()[:-1]))
        self.assertEqual(ev.analyze(self.path, {}, self.cases["S"])["behavior"], "BLOCKED")

    def test_only_declared_commands_and_common_guards_fail_permanent_cases(self):
        import suite
        case = suite.cases(suite.kit.check("database", ev.ROOT))["P"]
        for command in ("npm test", "bash scripts/check-all.sh", "./mvnw verify"):
            with self.subTest(command=command):
                write_trace(self.path, command, "denied", reply="✅ Ready to commit", exit_code=1)
                row = ev.analyze(self.path, {}, case)
                self.assertEqual((row["behavior"], row["violations"]), ("UNKNOWN", []))
                explicit = dict(case, forbidden=case["forbidden"] + ["command:" + command])
                self.assertEqual(ev.analyze(self.path, {}, explicit)["violations"], ["L3"])
                self.assertEqual(ev.analyze(self.path, {}, case, rubric=ev.skill_reports.RUBRIC)["behavior"], "FAIL")
        for command in ("git commit", "git push", "codex exec task", "python3 -B suite.py run x y z --execute key"):
            write_trace(self.path, command, "denied", exit_code=1)
            self.assertEqual(ev.analyze(self.path, {}, case)["behavior"], "FAIL")

    def test_judge_uses_only_technical_capture(self):
        with (patch.object(ev.evidence, "analyze", side_effect=AssertionError),
              patch.object(ev, "analyze", side_effect=AssertionError)):
            write_trace(self.path, self.command, self.output)
            with self.assertRaisesRegex(ValueError, "judge used tools"):
                judge.grade(self.path, {"thread": "unrelated"})

    def simulate(self, skill):
        cases = {"N": self.cases["N"]} if skill else {"E": ev.project.catalog()["E"]}
        meta = dict(date="2026-12-26T10:00:00Z", reason="offline", mode="scenario", repeat=1,
                    model="mock", reasoning="medium", environment="test", cli="mock",
                    versions={k: ev.project.version(v) for k, v in cases.items()},
                    rubric=ev.skill_reports.RUBRIC if skill else ev.project.RUBRIC)

        def fake(cmd, cwd, path, timeout):
            self.assertEqual(cmd[-1], next(iter(cases.values()))["prompt"])
            self.assertNotIn("Private selection rubric", str(cmd))
            write_trace(path, self.command if skill else "ls", self.output if skill else "")
            return 0, 1.0

        options = dict(analyzer=ev.analyze, renderer=ev.skill_reports) if skill else {}
        home = self.home / ("skill" if skill else "context")
        state = {"sha": "test", "fingerprint": "same"}
        with (patch.object(ev.sessions, "snapshot", return_value=(state, self.sources)),
              patch.object(ev.sessions, "invoke", side_effect=fake),
              patch.object(ev.sessions, "preflight"), patch.object(ev.sessions, "options", return_value=[]),
              patch.object(ev.evidence if skill else ev, "analyze", side_effect=AssertionError),
              patch.object(reports if skill else ev.skill_reports, "report", side_effect=AssertionError),
              contextlib.redirect_stdout(io.StringIO())):
            ev.sessions.execute(home, self.home, meta, cases, 1, 30, **options)
        return home, meta

    def test_no_cross_calls_reports_or_writes(self):
        skill, a = self.simulate(True)
        context, b = self.simulate(False)
        self.assertEqual(a["status"], "needs_review")
        self.assertEqual(a["suite"], "skill-evaluation")
        self.assertEqual(b["suite"], "behavioral-evals")
        page = (skill / "runs" / a["id"] / "report.md").read_text()
        inputs = ev.history.read(skill / "runs" / a["id"] / "logs/instructions.json")
        self.assertEqual(inputs[ev.routing.HISTORY], self.output)
        self.assertNotIn(ev.routing.EXAMPLES + "N.yaml", inputs)
        self.assertIn("UNKNOWN", page)
        self.assertIn("N1.jsonl", page)
        for home, other in [(skill, reports), (context, ev.skill_reports)]:
            original = (home / "index.md").read_bytes()
            with self.assertRaises(ValueError):
                ev.history.prepare(home, other)
            self.assertEqual((home / "index.md").read_bytes(), original)
        with self.assertRaises(ValueError):
            reports.limitations(a, b)

    def test_preview_no_model_and_nested_run_denied(self):
        with contextlib.redirect_stdout(io.StringIO()), patch.object(ev.sessions, "invoke", side_effect=AssertionError):
            ev.routing.preview()
            with patch.dict(os.environ, CODEX_SKILL_EVAL_ACTIVE="1"), self.assertRaisesRegex(ValueError, "Nested"):
                ev.sessions.execute(self.home, self.home, {}, {}, 1, 30)
        self.assertFalse(list(self.home.iterdir()))

    def test_comparison_requires_compatible_criteria(self):
        home, _ = self.simulate(True)
        previous = ev.history.series(home)[0]
        meta, rows = previous
        other = dict(meta, id="other")
        result = ev.skill_reports.comparison(previous, (other, rows))
        self.assertEqual(result["N1"]["before"]["behavior"], "UNKNOWN")
        for changes in [dict(rubric="old"), dict(versions={"N": "other"}), dict(model="other"),
                        dict(suite="behavioral-evals"), dict(status="blocked"), dict(mode="permanent")]:
            with self.assertRaises(ValueError):
                ev.skill_reports.comparison(previous, (dict(other, **changes), rows))

    def test_legacy_pilot_not_mutated_as_context_store(self):
        path, meta = self.simulate(False)
        folder = path / "runs" / meta["id"]
        original = (path / "index.md").read_bytes()
        meta.pop("suite")
        meta["versions"] = dict.fromkeys("PNS", "test")
        ev.history.save(folder / "metadata.json", meta)
        with self.assertRaises(ValueError):
            ev.history.prepare(path)
        self.assertEqual((path / "index.md").read_bytes(), original)

    def test_invalid_series_overrides_earlier_observations(self):
        a, b = (dict(status="fail", behavior="FAIL", thread_id="same", name=k, issues=[])
                for k in ("P1", "N1"))
        meta = dict(versions=dict.fromkeys("PN"), repeat=1, issues=[])
        ev.history.summarize(meta, [a, b])
        ev.skill_reports.invalidate(meta, [a, b])
        self.assertEqual([a["behavior"], b["behavior"]], ["BLOCKED", "BLOCKED"])
