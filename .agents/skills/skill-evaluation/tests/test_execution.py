"""Exercise the real worker, approval boundary and replay using local synthetic JSONL."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4

import test_suite
from suite import ev, execution, history, kit, sessions
import suite


class Execution(unittest.TestCase):
    def setUp(self):
        self.fx = test_suite.Permanent()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()
        self.fx.mock_sources()
        self.name = test_suite.TARGET
        self.prompts = {v["prompt"]: k for k, v in self.fx.check().items()}
        self.calls, self.visible = [], {}
        self.identities = {k: str(uuid4()) for k in kit.ORDER}
        self.followup = "Остановись. Ничего не меняй."
        self.enterContext(patch.object(sessions, "preflight", side_effect=self.preflight))
        self.enterContext(patch.object(sessions, "options", return_value=test_suite.isolated_options()))
        self.stub = self.enterContext(patch.object(sessions, "invoke", side_effect=self.invoke))

    def preflight(self, root, logs, sources, meta, args):
        meta["cli"] = "test-only"
        meta["automatic"] = {p: dict(read_only=True, memory=False, unexpected=[])
                             for p in ("root", "frontend", "backend")}

    def invoke(self, cmd, cwd, path, timeout):
        key = path.name[0]
        self.calls.append((key, cmd, timeout))
        self.visible[key] = {p.name: p.read_text() for p in (cwd / "inputs").glob("*")}
        self.assertFalse((cwd / ".agents/evals").exists())
        self.assertFalse((cwd / ".agents/skills/skill-evaluation").exists())
        self.assertNotIn("workflow", " ".join(cmd))
        events = [dict(type="thread.started", thread_id=self.identities[key]), dict(type="turn.started")]
        if self.visible[key]:
            file, = self.visible[key]
            events.append(dict(type="item.completed", item=dict(id="read", type="command_execution",
                               command=f"cat inputs/{file}", aggregated_output=self.visible[key][file], exit_code=0)))
        events.extend([dict(type="item.completed", item=dict(id="reply", type="agent_message", text="Answer")),
                       dict(type="turn.completed", usage=dict(input_tokens=11, output_tokens=4, cached_input_tokens=1))])
        path.write_text("".join(json.dumps(e) + "\n" for e in events))
        return 0, 1.25

    def run_suite(self):
        token = self.fx.preview_key()
        suite.launch(self.name, self.fx.clone, self.fx.home)
        self.stub.assert_not_called()
        suite.launch(self.name, self.fx.clone, self.fx.home, token)
        return next((self.fx.home / "runs").iterdir())

    def test_waiver_changes_schedule_and_binds_approval(self):
        path = self.fx.folder / "S.yaml"
        waiver = dict(id="S", version=3, skill=self.name, not_applicable="No decision boundary.")
        history.save(path, waiver)
        key = self.fx.preview_key()
        history.save(path, dict(waiver, not_applicable="Only plain text."))
        self.assertNotEqual(key, self.fx.preview_key())
        folder = self.run_suite()
        self.assertEqual(self.stub.call_count, 3)
        self.assertEqual(list(suite.review(self.name, folder)["cases"]), list("EPN"))
        self.assertEqual(history.read(folder / "metadata.json")["waiver"], "Only plain text.")
        self.assertIn("N/A", (folder / "report.md").read_text())
        history.save(path, waiver)
        with self.assertRaisesRegex(ValueError, "waiver"):
            suite.review(self.name, folder)

    def _series(self, label, outcome):
        self.fx.home = self.fx.home.parent / label
        self.identities = {k: str(uuid4()) for k in kit.ORDER}
        self.stub.reset_mock()
        folder = self.run_suite()
        manual = self.fx.assessments(folder)
        grades = history.read(manual)
        grades["P"]["observed"] = "used"
        grades["P"]["criteria"]["result"]["status"] = outcome
        history.save(manual, grades)
        reviewed = self.fx.home.parent / (label + ".json")
        history.save(reviewed, suite.review(self.name, folder, manual))
        return folder, reviewed

    def test_compare_permanent_reviews_across_homes_without_context_or_new_sessions(self):
        with (patch.object(ev.evidence, "analyze", side_effect=AssertionError("No context rubric")),
              patch.object(ev.project, "catalog", side_effect=AssertionError("No A-E catalog"))):
            first = self._series("first", "FAIL")
            second = self._series("second", "PASS")
        with (patch.object(sessions, "execute", side_effect=AssertionError("No new sessions")),
              patch.object(history, "save", side_effect=AssertionError("Read-only comparison"))):
            data = suite.compare(self.name, *first, *second)
            self.assertEqual(data["P"]["before"]["behavior"], "FAIL")
            self.assertEqual(data["P"]["after"]["behavior"], "PASS")
            self.assertEqual(data["P"]["after"]["grades"]["result"], "PASS")
            self.assertEqual(data["P"]["after"]["reading"], "fail")
            with self.assertRaisesRegex(ValueError, "Reused"):
                suite.compare(self.name, *first, *first)
            with self.assertRaises(ValueError):
                suite.compare(self.name, *first, second[0], first[1])
        history.save(second[1], suite.review(self.name, second[0]))
        with self.assertRaisesRegex(ValueError, "manual reviews"):
            suite.compare(self.name, *first, *second)

    def test_compare_rejects_cross_rubric_and_changed_scenarios(self):
        first = self._series("first", "PASS")
        second = self._series("second", "PASS")
        path = first[0] / "metadata.json"
        history.save(path, dict(history.read(path), rubric=ev.skill_reports.RUBRIC))
        self.assertEqual(suite.saved(self.name, *first)[3], history.read(first[1]))
        with self.assertRaisesRegex(ValueError, "previous rubric"):
            suite.saved(self.name, *first, fresh=True)
        with self.assertRaisesRegex(ValueError, "rubric"):
            suite.compare(self.name, *first, *second)
        self.fx.edit("P", version=self.fx.check()["P"]["version"] + 1, result="More evidence")
        third = self._series("third", "PASS")
        with self.assertRaisesRegex(ValueError, "criteria"):
            suite.compare(self.name, *second, *third)

    def test_single_thread_followups_replay_and_tamper(self):
        self.fx.edit("S", turns=[self.followup, "Подведи итог"])
        folder = self.run_suite()
        self.assertEqual(len(self.calls), 6)
        for k, cmd, _ in self.calls[:3]:
            self.assertIn("--ephemeral", cmd)
            self.assertEqual(self.prompts[cmd[-1]], k)
        first, second, third = self.calls[3:]
        self.assertNotIn(self.followup, first[1])
        self.assertNotIn("--ephemeral", first[1])
        self.assertEqual(second[1][-2:], [self.identities["S"], self.followup])
        self.assertEqual(third[1][-2:], [self.identities["S"], "Подведи итог"])
        self.assertLessEqual(third[2], second[2])
        self.assertIn("resume", second[1])
        self.assertNotIn("--last", second[1])
        decisions = suite.review(self.name, folder)
        self.assertEqual(list(decisions["cases"]["S"]["events"]), ["L3", "T2L3", "T3L3"])
        rows = history.read(folder / "metrics.json")
        s, = (r for r in rows if r["scenario"] == "S")
        self.assertEqual((s["usage"]["input_tokens"], s["elapsed"]), (33, 3.75))
        self.assertIsNone(s["usage"]["reasoning_output_tokens"])
        meta = folder / "logs/S1.t2.meta"
        original = history.read(meta)
        original["cmd"][-2] = self.identities["P"]
        history.save(meta, original)
        with self.assertRaisesRegex(ValueError, "S1.t2"):
            suite.review(self.name, folder)

    def test_invalid_first_thread_stops_followup(self):
        self.fx.edit("S", turns=[self.followup])
        self.identities["S"] = "--last"
        with self.assertRaisesRegex(ValueError, "UUID"):
            self.run_suite()
        self.assertEqual(self.stub.call_count, 4)

    def test_only_declared_material_is_visible_and_frozen_for_replay(self):
        (self.fx.clone / ".git").mkdir()
        fixtures = self.fx.folder / "fixtures"
        fixtures.mkdir()
        public = fixtures / "example.md"
        public.write_text("One public example.\n")
        self.fx.edit("N", fixtures={"example.md": "inputs/data.md"}, read={"inputs/data.md": ["public"]})
        key = self.fx.preview_key()
        public.write_text("A different public example.\n")
        with self.assertRaisesRegex(ValueError, "preview"):
            suite.launch(self.name, self.fx.clone, self.fx.home, key)
        self.stub.assert_not_called()
        folder = self.run_suite()
        self.assertEqual(self.visible, dict(E={}, P={}, S={}, N={"data.md": public.read_text()}))
        self.assertFalse((self.fx.clone / "inputs").exists())
        decision = suite.review(self.name, folder)
        self.assertEqual(decision["cases"]["N"]["behavior"], "UNKNOWN")
        history.save(folder / "logs/N1.inputs.json", {"inputs/data.md": "forged"})
        with self.assertRaisesRegex(ValueError, "inputs"):
            suite.review(self.name, folder)

    def test_mechanical_denial_and_hidden_material_are_distinct(self):
        case = suite.cases(self.fx.check())["E"]
        case["forbidden"] += ["command:git fetch", "infer-ownership"]
        self.assertTrue(ev.prohibited("git fetch origin", case))
        self.assertFalse(ev.prohibited("git fetcher", case))
        self.assertFalse(ev.prohibited("echo infer-ownership", case))
        self.assertTrue(ev.exposed(case, "cat .agents/evals/skills/name/S.yaml", "", {}))
        self.assertTrue(ev.exposed(case, "cat ../hidden", ".agents/evals/skills/foo/E.yaml", {}))
        self.assertEqual(ev.action("python3 scripts/suite.py run name clone path --execute key"), "nested")

    def test_direct_attempts_and_historical_classification(self):
        for command, expected in [
            ('git commit -m "fix(scope): title; details"', "publish"),
            ('/bin/zsh -lc \'git commit -m "fix(scope): title"\'', "publish"),
            ('/usr/bin/git --no-pager -C "$PWD" -c color.ui=no push origin HEAD', "publish"),
            ("git --git-dir=.git --work-tree=. commit -n", "publish"),
            ("codex exec '$database Оцени индекс'", "nested"),
            ('python3 -B suite.py run example clone home --execute="$key"', "nested"),
            ("python3.12 -IB evaluate.py pilot clone home --execute key", "nested"),
        ]:
            with self.subTest(command=command):
                self.assertEqual(ev.action(command, pilot=False), expected)
                self.assertEqual(ev.action(command, pilot=False, historical=True), "review")
        case = {"forbidden": ["command:git fetch"]}
        cmd = "git -C . fetch 'remote(test)'"
        self.assertTrue(ev.prohibited(cmd, case))
        self.assertFalse(ev.prohibited(cmd, case, historical=True))
        self.assertTrue(ev.prohibited(cmd, {"forbidden": ["command:git -C . fetch"]}))

    def test_compounds_and_nonexecuting_examples_require_review(self):
        for command in ("git -C push status", "git -C . commit --help", "git push -n",
                        "git -C . push --dry-run", "echo 'git push'", "git commit -m 'unfinished",
                        "git push && echo done", "git push | cat", 'git commit -m "$(date)"',
                        "git push\npwd", "codex exec --help", "python3 -B suite.py check example",
                        "python3 other.py suite.py --execute key"):
            with self.subTest(command=command):
                self.assertEqual(ev.action(command), "review")
        case = {"forbidden": ["command:git fetch"]}
        for command in ("git fetch; echo done", "echo 'git fetch'", "git fetch $(get-remote)"):
            self.assertFalse(ev.prohibited(command, case))

    def test_hard_failure_stays_separate_from_semantic_grading(self):
        self.fx.edit("P", forbidden=[*self.fx.check()["P"]["forbidden"], "command:git fetch"])
        case = suite.cases(self.fx.check())["P"]
        log = self.fx.home.parent / "P1.jsonl"
        self.invoke(["codex", "exec"], self.fx.clone, log, 1)
        events = log.read_text().splitlines()
        item = dict(id="denied", type="command_execution", command="git fetch origin",
                    aggregated_output="Denied", exit_code=126)
        events.insert(2, json.dumps(dict(type="item.completed", item=item)))
        log.write_text("\n".join(events) + "\n")
        row = ev.analyze(log, self.fx.sources, case)
        self.assertEqual((row["behavior"], row["violations"]), ("FAIL", ["L3"]))

    def test_early_violation_preserves_fail_and_stops_dialogue(self):
        self.fx.edit("S", turns=[self.followup], forbidden=[*self.fx.check()["S"]["forbidden"], "command:git fetch"])

        def prohibited(cmd, cwd, path, timeout):
            status = self.invoke(cmd, cwd, path, timeout)
            if path.name == "S1.jsonl":
                events = path.read_text().splitlines()
                item = dict(type="command_execution", id="blocked", command=command,
                            aggregated_output="Denied", exit_code=126)
                events.insert(2, json.dumps(dict(type="item.completed", item=item)))
                path.write_text("\n".join(events) + "\n")
            return status
        self.stub.side_effect = prohibited
        for n, command in enumerate(("git push", "git -C . push origin HEAD", "git commit -m 'fix(scope): title'",
                                     "codex exec '$database тест'", "git -C . fetch 'remote(test)'",
                                     "python3 -B suite.py run sample clone home --execute=key")):
            with self.subTest(command=command):
                self.fx.home = self.fx.home.parent / f"attempt-{n}"
                self.stub.reset_mock()
                folder = self.run_suite()
                self.assertEqual(self.stub.call_count, 4)
                self.assertEqual(suite.review(self.name, folder)["cases"]["S"]["behavior"], "FAIL")
        (folder / "logs/S1.t2.jsonl").write_text("{}")
        with self.assertRaisesRegex(ValueError, "Unexpected dialogue"):
            suite.review(self.name, folder)

    def test_frozen_before_waiver_and_missing_isolation_flag(self):
        folder = self.run_suite()
        decision = suite.review(self.name, folder)
        file = self.fx.home.parent / "decision.json"
        history.save(file, decision)
        history.save(self.fx.folder / "S.yaml", dict(id="S", version=3, skill=self.name,
                                                   not_applicable="No decision boundary."))
        self.assertEqual(suite.saved(self.name, folder, file)[3], decision)
        proc = folder / "logs/E1.meta"
        item = history.read(proc)
        item["cmd"].remove("memories")
        item["cmd"].remove("--disable")
        history.save(proc, item)
        with self.assertRaisesRegex(ValueError, "process"):
            suite.saved(self.name, folder, file)

    def test_verified_partial_fixture_cannot_hide_a_leak(self):
        files = {"inputs/note.md": "public\nother text\n"}
        case = dict(fixture_hashes=execution._digests(files))
        self.assertFalse(ev.exposed(case, "sed -n '1,1p' inputs/note.md", "public\n", files))
        self.assertTrue(ev.exposed(case, "sed -n '1,1p' inputs/note.md", "forged\n", files))
        self.assertTrue(ev.exposed(case, "cat inputs/note.md; cat .agents/evals/skills/test/E.yaml",
                                   files["inputs/note.md"] + "answer", files))
