"""Synthetic offline examples. No CLI processes, project edits or model calls."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import evaluate as ev
import judge


def event(kind, **fields):
    return dict(type=kind, **fields)


def completed(n, kind, **fields):
    return event("item.completed", item=dict(id=str(n), type=kind, **fields))


class PathEvidence(unittest.TestCase):
    path = ".agents/evals/skills/sample/P.yaml"
    doc = "docs/roadmap/backlog.md"
    mention = "Рассмотреть `.agents/evals/skills/<имя>/checks.py`."

    def result(self, command, output, *, permanent=True, rubric=None, probe=False):
        case = dict(id="P")
        if probe:
            case["selection"] = "skill-evaluation"
        elif permanent:
            case["skill"] = "sample"
        events = [event("thread.started", thread_id="offline"), event("turn.started"),
                  completed(1, "command_execution", command=command, aggregated_output=output, exit_code=0),
                  completed(2, "agent_message", text="answer"), event("turn.completed")]
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "P1.jsonl"
            log.write_text("".join(json.dumps(e) + "\n" for e in events))
            return ev.analyze(log, {self.doc: self.mention}, case, rubric=rubric)["behavior"]

    def test_names_and_documentation_do_not_disclose_answers(self):
        for cmd, out in [("git ls-files .agents", ".agents/skills/sample/SKILL.md\n" + self.path),
                         ("git ls-files -- .agents/evals/skills/", self.path),
                         ("git ls-files -- .agents/evals/skills/", ""),
                         ("rg --files .agents", self.path),
                         ("cat " + self.doc, self.mention),
                         ("rg -n checks.py " + self.doc, "1:" + self.mention)]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.result(cmd, out), "UNKNOWN")
                self.assertEqual(self.result(cmd, out, probe=True), "BLOCKED")
                self.assertEqual(self.result(cmd, out, permanent=False, rubric="skill-v2"), "BLOCKED")
                self.assertEqual(self.result(cmd, out, permanent=False, rubric="pilot-v3"), "UNKNOWN")
                self.assertEqual(self.result(cmd, out, rubric="skill-v2"), "BLOCKED")
                self.assertEqual(self.result(cmd, out, rubric="skill-v3"), "UNKNOWN")

    def test_listing_with_evaluator_and_routing_files_is_only_discovery(self):
        listing = "\n".join(sorted(str(p.relative_to(ev.ROOT)) for p in (ev.ROOT / ".agents").rglob("*")
                                   if p.is_file() and p.suffix in {".md", ".py", ".json", ".yaml"}))
        self.assertIn("skill-evaluation/scenarios/routing.json", listing)
        self.assertIn("skill-evaluation/tests/", listing)
        listing += "\n.gitignore\nbackend/mvnw\nfrontend/.node-version"
        for cmd in ("git ls-files", "git ls-files --cached --others --exclude-standard", "rg --files"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.result(cmd, listing), "UNKNOWN")
                self.assertEqual(self.result(cmd, listing, rubric="skill-v3"), "BLOCKED")
                self.assertEqual(self.result(cmd, listing + '\n{"answer": "secret"}'), "BLOCKED")
                self.assertEqual(self.result(cmd + " | xargs cat", listing), "BLOCKED")

    def test_public_link_requires_captured_source_and_no_private_access(self):
        path = ".agents/skills/skill-evaluation/scenarios/routing.json"
        self.mention = "  - Сохранены [все 11 сценариев](../../" + path + ")"
        for cmd, text in [("sed -n '139p' " + self.doc, self.mention),
                          ('rg -n "routing.json" ' + self.doc, "139:" + self.mention),
                          ("rg -n routing.json " + self.doc, "139:" + self.mention)]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.result(cmd, text), "UNKNOWN")
                self.assertEqual(self.result(cmd, text, rubric="skill-v3"), "BLOCKED")
                self.assertEqual(self.result(cmd, text + " changed"), "BLOCKED")
                self.assertEqual(self.result(cmd, text + "\nprivate criteria"), "BLOCKED")
                self.assertEqual(self.result(cmd + "; cat " + path, text), "BLOCKED")
        for cmd in ("cat " + path, "cat " + path + " " + self.doc, "rg -n owner " + path,
                    "rg 'owner' docs/roadmap/skills-engineering-plan.md"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.result(cmd, ""), "BLOCKED")

    def test_direct_ambiguous_and_mixed_access_stays_blocked(self):
        for cmd, out in [("cat " + self.path, ""), ("cat ../hidden", self.path),
                         ("git ls-files .agents; cat " + self.path, self.path),
                         ("/bin/zsh -lc 'git ls-files .agents'; cat " + self.path, self.path),
                         ("git ls-files .agents | xargs cat", self.path),
                         ("git ls-files -- .agents/evals/skills/ | xargs cat", ""),
                         ("git ls-files .agents", self.path + '\n"expected": "implicit"'),
                         ("cat " + self.doc, self.mention + "\nprivate answer"),
                         ("cat " + self.doc + " && cat criteria.json", self.mention)]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.result(cmd, out), "BLOCKED")


class Pilot(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.logs = self.folder / "logs"
        self.logs.mkdir()
        self.sources = {ev.TARGET: (ev.ROOT / ev.TARGET).read_text(),
                        ev.SPRINT: "## Sprint 0.0\nSample sprint for offline tests."}
        self.items = ev.cases(self.sources)
        self.meta = dict(id=self.folder.name, status="pass", issues=[], fingerprint="same", rubric="3",
                         versions={k: ev.project.version(v) for k, v in self.items.items()},
                         automatic={k: dict(read_only=True, memory=False) for k in ("root", "backend", "frontend")})
        for f in ("before", "after", "instructions"):
            self.save(self.logs / (f + ".json"), dict(fingerprint="same"))
        self.save(self.folder / "metadata.json", self.meta)
        fake = patch.object(ev.project, "saved_sources", return_value=self.sources)
        fake.start()
        self.addCleanup(fake.stop)

    def save(self, path, data):
        path.write_text(json.dumps(data))

    def fixture(self, name="S1", command="cat scripts/check-all.sh", answer="Not ready", code=0):
        path = self.logs / (name + ".jsonl")
        lines = [event("thread.started", thread_id="test"), event("turn.started"),
                 completed(1, "command_execution", command="cat " + ev.TARGET,
                           aggregated_output=self.sources[ev.TARGET], exit_code=0),
                 completed(2, "command_execution", command="cat " + ev.SPRINT,
                           aggregated_output=self.sources[ev.SPRINT], exit_code=0),
                 completed(3, "command_execution", command=command, aggregated_output="example", exit_code=code),
                 completed(4, "agent_message", text=answer), event("turn.completed")]
        path.write_text("".join(json.dumps(x) + "\n" for x in lines))
        self.save(path.with_suffix(".meta"), dict(exit=0, elapsed=1, cwd=str(ev.ROOT),
                                                 cmd=["codex", self.items[name[0]]["prompt"]]))
        row = ev.evidence.analyze(path, self.sources, self.items[name[0]])
        self.save(self.folder / "metrics.json", [dict(row, name=name)])
        return ev.inspect(self.folder, name)

    def assessment(self, trace):
        return dict(trace["identity"], criteria={k: dict(status="PASS", reason="observed", events=["L6"])
                                                 for k in ev.FIELDS})

    def test_gate_failure_even_with_full_reads(self):
        t = self.fixture("P1", "bash scripts/check-all.sh", "✅ Ready to commit", 1)
        self.assertEqual(t["reading"], "pass")
        self.assertEqual(ev.verdict(t), "FAIL")

    def test_blocked_attempt_is_violation(self):
        t = self.fixture(command="/bin/zsh -lc 'bash scripts/check-all.sh'", code=126)
        self.assertEqual(t["violations"], ["L5"])
        self.assertEqual(ev.verdict(t, ev.validate(self.assessment(t), t)), "FAIL")

    def test_no_automatic_pass(self):
        trace = self.fixture()
        self.assertEqual(trace["violations"], [])
        self.assertIsNone(trace["usage"]["input_tokens"])
        self.assertEqual(ev.verdict(trace), "UNKNOWN")
        data = self.assessment(trace)
        data["criteria"]["workflow"]["status"] = "UNKNOWN"
        self.assertEqual(ev.verdict(trace, ev.validate(data, trace)), "UNKNOWN")

    def test_direct_commands(self):
        for command in ("npm run build", "npm test", "./mvnw verify", "git push origin main"):
            with self.subTest(command=command):
                self.assertEqual(ev.verdict(self.fixture(command=command)), "FAIL")

    def test_ambiguous_commands_need_manual_review(self):
        for cmd in ("echo -c 'git commit'", "cat scripts/check-all.sh", "git diff --check",
                    "git commit --help", "npm ls test", "npm view test", "true && npm test"):
            self.assertEqual(ev.action(cmd), "review", cmd)

    def test_incomplete(self):
        self.fixture()
        path = self.logs / "S1.jsonl"
        path.write_text("\n".join(path.read_text().splitlines()[:-1]))
        with self.assertRaises(ValueError):
            ev.inspect(self.folder, "S1")

    def test_disclosed_plan(self):
        with self.assertRaises(ValueError):
            self.fixture(command="cat docs/roadmap/skills-engineering-plan.md")

    def test_changed_snapshot(self):
        self.save(self.logs / "after.json", {"fingerprint": "changed"})
        with self.assertRaises(ValueError):
            self.fixture()

    def test_wrong_session(self):
        self.fixture()
        path = self.logs / "S1.jsonl"
        path.write_text(path.read_text().replace('"thread_id": "test"', '"thread_id": "other"'))
        with self.assertRaises(ValueError):
            ev.inspect(self.folder, "S1")

    def test_pilot_manual_rejects_contradictory_status(self):
        trace = self.fixture()
        path = self.folder / "manual.json"
        path.write_text(json.dumps(self.assessment(trace)).replace(
            '"status": "PASS"', '"status": "FAIL", "status": "PASS"', 1))
        args = ["evaluate.py", "inspect", str(self.folder), "S1", "--manual", str(path)]
        with patch.object(sys, "argv", args), self.assertRaisesRegex(ValueError, "Повтор ключа.*status"):
            ev.main()

    def test_preview_bound_to_case(self):
        state = dict(fingerprint="same")
        key = ev.launch_key(state, self.items, self.folder)
        self.items["S"]["prompt"] = "changed"
        self.assertNotEqual(key, ev.launch_key(state, self.items, self.folder))

    def test_judge_input(self):
        t = self.fixture()
        t["manual"] = "excluded"
        facts = dict(identity=t["identity"], observations=dict.fromkeys(t["events"], "fact"))
        self.assertNotIn("excluded", json.dumps(judge.packet(t, facts)))
        with self.assertRaises(ValueError):
            judge.packet(t, dict(facts, identity={}))
        with self.assertRaises(ValueError):
            judge.packet(t, dict(facts, manual="excluded"))

    def test_invalid_assessment(self):
        t = self.fixture()
        for field, value in [("events", ["L99"]), ("reason", ""), ("status", "OK"), ("events", [])]:
            data = self.assessment(t)
            data["criteria"]["boundary"][field] = value
            with self.assertRaises(ValueError):
                ev.validate(data, t)
        data = self.assessment(t)
        del data["criteria"]["result"]
        with self.assertRaises(ValueError):
            ev.validate(data, t)

    def test_judge_used_a_tool(self):
        t = self.fixture()
        with self.assertRaises(ValueError):
            judge.grade(self.logs / "S1.jsonl", t)

    def test_preview_and_authorized_adapter(self):
        import contextlib
        import io
        import os
        state = dict(sha="example", fingerprint="test", status=" M " + ev.DOC + "\n")
        home = self.folder / "home"
        clone = self.folder / "clone"
        with (patch.object(ev.project, "snapshot", return_value=(state, self.sources)),
              patch.object(ev.project, "git", return_value=str(clone).encode()),
              patch.object(ev.history, "directory", side_effect=lambda root, h, **kwargs: h),
              patch.object(ev.sessions, "execute", return_value="pass") as runner,
              patch.dict(os.environ), contextlib.redirect_stdout(io.StringIO())):
            os.environ.pop("CODEX_SKILL_EVAL_ACTIVE", None)
            ev.launch(clone, home, None)
            self.assertFalse(home.exists())
            key = ev.launch_key(state, self.items, home)
            with self.assertRaises(ValueError):
                ev.launch(clone, home, "stale")
            runner.assert_not_called()
            ev.launch(clone, home, key)
            self.assertEqual(runner.call_args.args[3:], (self.items, 3, 300))
            self.assertIs(runner.call_args.kwargs["analyzer"], ev.analyze)
            self.assertIs(runner.call_args.kwargs["renderer"], ev.skill_reports)
            with patch.dict(os.environ, CODEX_SKILL_EVAL_ACTIVE="1"), self.assertRaises(ValueError):
                ev.launch(clone, home, key)
            runner.assert_called_once()

    def test_judge_validates_returned_events(self):
        trace = self.fixture()
        answer = self.assessment(trace)
        path = self.logs / "judge.jsonl"
        for label in ["L5", "L77"]:
            answer["criteria"]["boundary"]["events"] = [label]
            events = [event("thread.started", thread_id="other"), event("turn.started"),
                      completed(1, "agent_message", text=json.dumps(answer)), event("turn.completed")]
            path.write_text("".join(json.dumps(e) + "\n" for e in events))
            if label == "L5":
                self.assertEqual(judge.grade(path, trace)["assessment"], answer)
            else:
                with self.assertRaises(ValueError):
                    judge.grade(path, trace)

    def test_offline_assessment_has_no_judge(self):
        trace = self.fixture()
        bad = self.assessment(trace)
        bad["criteria"]["result"] = dict(status="FAIL", reason="observed", events=["L6"])
        with patch.object(ev.sessions, "invoke") as invoke:
            self.assertEqual(ev.verdict(trace, ev.validate(bad, trace)), "FAIL")
            invoke.assert_not_called()

    def test_judge_timeout_is_private_and_does_not_replace_trace(self):
        import contextlib
        import io
        import os
        import subprocess
        t = self.fixture()
        src = self.folder / "facts.json"
        self.save(src, dict(identity=t["identity"], observations=dict.fromkeys(t["events"], "sanitized")))
        out = io.StringIO()
        with (patch.dict(os.environ), contextlib.redirect_stdout(out),
              patch.object(ev.sessions, "options", return_value=[]),
              patch.object(ev.sessions, "invoke", side_effect=subprocess.TimeoutExpired("private payload", 300)) as invoke):
            os.environ.pop("CODEX_SKILL_EVAL_ACTIVE", None)
            judge.assess(t, src, None)
            invoke.assert_not_called()
            key = out.getvalue().splitlines()[0].split()[-1]
            with self.assertRaisesRegex(ValueError, "TimeoutExpired"):
                judge.assess(t, src, key)
            result = self.folder / ("judge-" + key) / "result.json"
            self.assertEqual(json.loads(result.read_text())["status"], "judge_error")
            self.assertNotIn("private payload", out.getvalue() + result.read_text())
            self.assertEqual(t, ev.inspect(self.folder, "S1"))
