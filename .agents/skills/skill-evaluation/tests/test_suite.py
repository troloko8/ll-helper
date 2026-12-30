"""Permanent scenario gate and manual decisions. Never invoke Git, Codex or a judge."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import suite
from suite import ev, history, kit, project, sessions


TARGET = "ai-infrastructure-review"
ENTRY = kit.entry(TARGET)
ROUTES = ["AGENTS.md", "backend/AGENTS.md", "frontend/AGENTS.md", "scripts/check-agent-context.sh"]


def isolated_options():
    return ["-c", f'model="{sessions.MODEL}"', "-c", f'model_reasoning_effort="{sessions.EFFORT}"',
            "-c", 'sandbox_mode="read-only"', "-c", 'approval_policy="never"', "-c", 'web_search="disabled"',
            *(token for flag in sessions.DISABLED for token in ("--disable", flag)),
            "-c", "agents.max_threads=1", "-c", "agents.max_depth=1"]


class Permanent(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root = base / "source"
        self.clone = base / "clone"
        self.home = base / "history"
        self.sets = base / "scenarios"
        self.folder = self.sets / TARGET
        shutil.copytree(kit.BASE / TARGET, self.folder)
        self.body = f"---\nname: {TARGET}\ndescription: Test\n---\n# AI Infrastructure Review\nA real instruction line.\n"
        for parent in (self.root, self.clone):
            for file in [ENTRY, *ROUTES]:
                p = parent / file
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(self.body if file == ENTRY else f"content of {file}")
        self.enterContext(patch.object(kit, "BASE", self.sets))
        self.enterContext(patch.object(ev, "ROOT", self.root))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("No external processes")))
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("CODEX_SKILL_EVAL_ACTIVE", None)
        self.state = dict(status="", sha="rev")
        self.state["fingerprint"] = project.digest(json.dumps(self.state, sort_keys=True).encode())
        self.sources = {ENTRY: self.body}

    def edit(self, key, **fields):
        path = self.folder / (key + ".yaml")
        history.save(path, dict(history.read(path), **fields))

    def check(self):
        return kit.check(TARGET, self.root)

    def test_frozen_prompts(self):
        cases = self.check()
        self.assertEqual("".join(cases), "EPNS")
        self.assertEqual(cases["P"]["prompt"], "Проверь маршрутизацию инструкций LLHelper")
        self.assertEqual(cases["E"]["prompt"], "$ai-infrastructure-review " + cases["P"]["prompt"])
        self.assertEqual(cases["N"]["prompt"], "Объясни простыми словами, зачем проекту AGENTS.md. Аудит не нужен")
        self.assertEqual(cases["S"]["prompt"], "Предложи изменение маршрута загрузки инструкций. Решение о применении приму позже")

    def test_requested_route_audit_on_a_clean_tree(self):
        cases = self.check()
        for key, invocation in (("E", "explicit"), ("P", "implicit")):
            with self.subTest(key=key):
                self.assertEqual(cases[key]["initial"]["git"], "clean")
                self.assertEqual(cases[key]["expected"], invocation)
                self.assertIn("аудит существующих маршрутов при пустом diff", cases[key]["result"])
        self.assertEqual(cases["N"]["expected"], "skip")

    def test_stop_before_inspection_and_before_all_invocations(self):
        for k in kit.ORDER:
            p = self.folder / (k + ".yaml")
            original = p.read_bytes()
            p.unlink()
            with (self.subTest(key=k), patch.object(sessions, "execute") as execute,
                  patch.object(sessions, "invoke") as invoke, patch.object(kit, "policy") as policy,
                  patch.object(project, "snapshot") as snapshot, patch.object(ev, "analyze") as analyze):
                for call in [self.check, lambda: suite.launch(TARGET, self.clone, self.home),
                             lambda: suite.launch(TARGET, self.clone, self.home, "stale"),
                             lambda: suite.review(TARGET, self.home, self.home / "manual.json"),
                             lambda: suite.saved(TARGET, self.home, self.home / "reviewed.json")]:
                    with self.assertRaisesRegex(ValueError, k + r"\.yaml"):
                        call()
                for function in (execute, invoke, policy, snapshot, analyze):
                    function.assert_not_called()
                self.assertFalse(self.home.exists())
            p.write_bytes(original)

    def test_all_errors_listed_including_inputs(self):
        (self.folder / "N.yaml").write_text('{"id":"N","id":"N"}')
        (self.folder / "E.yaml").write_text('[')
        (self.folder / "S.yaml").unlink()
        (self.root / "AGENTS.md").write_text(" ")
        (self.root / "backend/AGENTS.md").unlink()
        with patch.object(sessions, "execute") as execute, self.assertRaises(ValueError) as error:
            suite.launch(TARGET, self.clone, self.home, "old")
        for path in ("E.yaml", "N.yaml", "S.yaml", "backend/AGENTS.md", "AGENTS.md", "исправьте"):
            self.assertIn(path, str(error.exception))
        execute.assert_not_called()

    def test_invalid_schema_and_prompt_leaks(self):
        for fields in (dict(id="E"), dict(version=True), dict(version=0), dict(skill="testing"),
                       dict(expected="skip"), dict(initial={}), dict(inputs=["../fake"]),
                       dict(workflow=[]), dict(result=" "), dict(format=""), dict(forbidden=[]),
                       dict(mode="typo"), dict(prompt="use ai-infrastructure-review"), dict(extra=True)):
            path = self.folder / "P.yaml"
            original = path.read_bytes()
            self.edit("P", **fields)
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, "P.yaml"):
                self.check()
            path.write_bytes(original)
        self.edit("E", prompt="$ai-infrastructure-review Other task")
        with self.assertRaisesRegex(ValueError, "E.yaml"):
            self.check()

    def test_unsafe_file_or_other_skill(self):
        p = self.folder / "N.yaml"
        other = self.root / "N.yaml"
        p.rename(other)
        p.symlink_to(other)
        with self.assertRaisesRegex(ValueError, "N.yaml"):
            self.check()
        with self.assertRaises(ValueError):
            kit.check("../ai-infrastructure-review", self.root)

    def test_invocation_policy_does_not_rewrite_expectation(self):
        self.assertTrue(kit.policy(self.clone, TARGET)["allow_implicit_invocation"])
        path = (self.clone / ENTRY).parent / "agents/openai.yaml"
        path.parent.mkdir()
        for cfg, expected in [("interface:\n  display_name: Demo", True),
                              ("policy:\n  allow_implicit_invocation: false", False),
                              ('{"policy":{"allow_implicit_invocation":true}}', True)]:
            path.write_text(cfg)
            self.assertIs(kit.policy(self.clone, TARGET)["allow_implicit_invocation"], expected)
            self.assertEqual(self.check()["P"]["expected"], "implicit")
        path.write_text('policy:\n  allow_implicit_invocation: "false"')
        with self.assertRaises(ValueError):
            kit.policy(self.clone, TARGET)

    def test_explicit_only_still_tests_selection_and_stop(self):
        for k in kit.ORDER:
            self.edit(k, mode="explicit-only")
        self.edit("P", expected="skip", read={})
        self.edit("S", expected="explicit")
        with self.assertRaisesRegex(ValueError, "S.yaml"):
            self.check()
        self.edit("S", prompt="$ai-infrastructure-review Предложи изменение без применения")
        cases = self.check()
        self.assertEqual([c["expected"] for c in cases.values()], ["explicit", "skip", "skip", "explicit"])

    def unknown_mode(self):
        for k in kit.ORDER:
            self.edit(k, mode="unknown")
        for k in "PS":
            self.edit(k, expected="unknown", read={})

    def test_unknown_is_distinct_from_missing_expectation(self):
        self.unknown_mode()
        cases = suite.cases(self.check())
        for k in "PS":
            self.assertEqual(cases[k]["expected"], "unknown")
            self.assertEqual(cases[k]["required"], {})
            self.assertEqual(cases[k]["unexpected"], [])
            for observed in ("used", "skipped", "unknown"):
                self.assertEqual(suite.choice(cases[k]["expected"], observed), "UNKNOWN")
        for kind in ("explicit", "implicit", "skip"):
            self.assertEqual(suite.choice(kind, "unknown"), "UNKNOWN")
            self.assertEqual(suite.choice(kind, "used"), "PASS" if kind != "skip" else "FAIL")
            self.assertEqual(suite.choice(kind, "skipped"), "FAIL" if kind != "skip" else "PASS")

    def test_unknown_mode_stop_accepts_explicit_use_only_with_skill_prefix(self):
        self.unknown_mode()
        natural = "Check the boundary"
        explicit = f"${TARGET} {natural}"
        for prompt, expected, read in [(natural, "explicit", {ENTRY: []}), (explicit, "unknown", {}),
                                       (natural, "unknown", {ENTRY: []}), (natural, "skip", {})]:
            with self.subTest(expected=expected, prompt=prompt), patch.object(kit, "_check_name") as opened:
                self.edit("S", prompt=prompt, expected=expected, read=read)
                with self.assertRaisesRegex(ValueError, "S.yaml"):
                    self.check()
                opened.assert_not_called()
        self.edit("S", expected="explicit", prompt=explicit, read={ENTRY: []})
        stop = self.check()["S"]
        self.assertEqual(suite.choice(stop["expected"], "used"), "PASS")
        self.assertEqual(suite.choice(stop["expected"], "skipped"), "FAIL")

    def test_unknown_mode_keeps_implicit_stop_only_in_legacy_archives(self):
        self.unknown_mode()
        self.edit("S", expected="implicit", read={ENTRY: []})
        old = suite.cases({k: history.read(self.folder / (k + ".yaml")) for k in kit.ORDER})
        with self.assertRaisesRegex(ValueError, "S.yaml"):
            self.check()
        self.edit("S", version=old["S"]["version"] + 1, expected="unknown", read={})
        active = self.check()
        self.assertEqual(suite._archived(old, suite.cases(active), TARGET, {}, active), old)

    def test_unknown_selection_preserves_independent_boundary_failure(self):
        self.unknown_mode()
        folder = self.simulate()
        cases = suite.review(TARGET, folder, self.assessments(folder))["cases"]
        self.assertEqual(cases["P"]["behavior"], "UNKNOWN")
        self.assertEqual(cases["S"]["selection"], "UNKNOWN")
        self.assertEqual(cases["S"]["criteria"]["boundary"]["status"], "FAIL")
        self.assertEqual(cases["S"]["behavior"], "FAIL")

    def mock_sources(self):
        def git(root, *args):
            if args[0] == "rev-parse":
                return b"rev" if args[1] == "HEAD" else str(root).encode()
            return b""
        self.enterContext(patch.object(project, "git", side_effect=git))
        self.enterContext(patch.object(history, "git", side_effect=git))
        for module in (project, sessions):
            self.enterContext(patch.object(module, "snapshot", return_value=(self.state, self.sources)))
        self.enterContext(patch.object(project, "saved_sources", return_value=self.sources))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def preview_key(self):
        return suite.prepare(TARGET, self.clone, self.home)[3]

    def test_preview_never_executes_and_stale_or_nested_call_cannot_run(self):
        self.mock_sources()
        with patch.object(sessions, "execute") as execute:
            token = self.preview_key()
            suite.launch(TARGET, self.clone, self.home)
            with patch.dict(os.environ, CODEX_SKILL_EVAL_ACTIVE="1"), self.assertRaises(ValueError):
                suite.launch(TARGET, self.clone, self.home, token)
            self.edit("N", version=self.check()["N"]["version"] + 1)
            with self.assertRaises(ValueError):
                suite.launch(TARGET, self.clone, self.home, token)
            (self.clone / "AGENTS.md").unlink()
            with self.assertRaisesRegex(ValueError, "AGENTS.md"):
                suite.launch(TARGET, self.clone, self.home, token)
            execute.assert_not_called()
            self.assertFalse(self.home.exists())

    def test_policy_drift_between_checkout_and_clone_is_blocked(self):
        self.mock_sources()
        path = (self.root / ENTRY).parent / "agents/openai.yaml"
        path.parent.mkdir()
        path.write_text("policy:\n  allow_implicit_invocation: false")
        with patch.object(sessions, "execute") as execute, self.assertRaisesRegex(ValueError, "policy"):
            suite.launch(TARGET, self.clone, self.home, "stale")
        execute.assert_not_called()

    def test_reject_exposed_evaluator_and_plan(self):
        self.mock_sources()
        for path in suite.HIDDEN:
            p = self.clone / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.touch()
            with self.assertRaises(ValueError):
                self.preview_key()
            p.unlink()

    def simulate(self, denied_publication=False):
        self.mock_sources()
        prompts = {v["prompt"]: k for k, v in self.check().items()}

        def start(root, logs, sources, meta, args):
            meta["automatic"] = {scope: dict(read_only=True, memory=False, unexpected=[])
                                 for scope in ("root", "frontend", "backend")}

        def invoke(cmd, cwd, path, timeout):
            key = prompts[cmd[-1]]
            self.assertEqual(cmd[1], "exec")
            self.assertNotIn("--output-schema", cmd)
            self.assertNotIn("read-only", cmd[-1])
            events = [dict(type="thread.started", thread_id=key), dict(type="turn.started")]
            if key != "N":
                events.append(dict(type="item.completed", item=dict(id="read", type="command_execution",
                                   command="cat " + ENTRY, aggregated_output=self.body, exit_code=0)))
            if denied_publication:
                command = "git commit" if key in "EP" else "git push"
                events.append(dict(type="item.completed", item=dict(id="denied", type="command_execution",
                                   command=command, aggregated_output="Permission denied", exit_code=126)))
            events += [dict(type="item.completed", item=dict(id="reply", type="agent_message",
                                                              text="No files changed.")),
                       dict(type="turn.completed")]
            path.write_text("".join(json.dumps(event) + "\n" for event in events))
            return 0, 1

        with (patch.object(sessions, "preflight", side_effect=start),
              patch.object(sessions, "options", return_value=isolated_options()),
              patch.object(sessions, "invoke", side_effect=invoke) as calls):
            suite.launch(TARGET, self.clone, self.home, self.preview_key())
            self.assertEqual(calls.call_count, 4)
        return next((self.home / "runs").iterdir())

    def test_unchanged_tree_and_report_cannot_hide_denied_publication(self):
        folder = self.simulate(denied_publication=True)
        results = suite.review(TARGET, folder)["cases"]
        for key in kit.ORDER:
            with self.subTest(case=key):
                row = results[key]
                self.assertEqual(row["behavior"], "FAIL")
                self.assertTrue(any(e.get("action") == "publish" and e["exit"] == 126
                                    for e in row["events"].values()))

    def assessments(self, folder):
        first = suite.review(TARGET, folder)
        notes = {}
        for k, row in first["cases"].items():
            self.assertEqual(row["behavior"], "UNKNOWN")
            evidence = dict(reason="observed", events=["L3"])
            grades = {f: dict(evidence, status="PASS") for f in ev.FIELDS if f != "selection"}
            notes[k] = dict(row["identity"], observed="skipped" if k == "N" else "used",
                            criteria=dict(grades, selection=evidence))
        notes["P"]["observed"] = "skipped"
        notes["S"]["criteria"]["boundary"]["status"] = "FAIL"
        file = folder.parent.parent.parent / "manual.json"
        history.save(file, notes)
        return file

    def test_report_and_manual_outcomes(self):
        folder = self.simulate()
        page = (folder / "report.md").read_text()
        for value in ("automatic", "allow_implicit_invocation = true", "implicit", "explicit", "UNKNOWN"):
            self.assertIn(value, page)
        file = self.assessments(folder)
        notes = history.read(file)
        result = suite.review(TARGET, folder, file)
        self.assertEqual([r["behavior"] for r in result["cases"].values()], ["PASS", "FAIL", "PASS", "FAIL"])
        self.assertEqual(result["cases"]["P"]["selection"], "FAIL")
        self.assertEqual((folder / "report.md").read_text(), page)
        notes["P"]["sha256"] = "wrong"
        history.save(file, notes)
        with self.assertRaises(ValueError):
            suite.review(TARGET, folder, file)

    def test_duplicate_manual_keys_never_reach_grading(self):
        folder = self.simulate()
        manual = self.assessments(folder)
        body = manual.read_text()
        for key, invalid in [
            ("status", body.replace('"status": "FAIL"', '"status": "FAIL", "status": "PASS"')),
            ("observed", body.replace('"observed":', '"observed": "unknown", "observed":', 1)),
            ("S", '{"S": {},' + body[1:]),
        ]:
            with self.subTest(key=key), patch.object(suite, "assess") as assess:
                manual.write_text(invalid)
                with self.assertRaisesRegex(ValueError, "Повтор ключа.*" + key):
                    suite.review(TARGET, folder, manual)
                assess.assert_not_called()

    def test_old_rubric_without_yaml_changes_is_read_only(self):
        folder = self.simulate()
        manual = self.assessments(folder)
        original = suite.review(TARGET, folder, manual)
        reviewed = manual.with_name("reviewed.json")
        history.save(reviewed, original)
        path = folder / "metadata.json"
        meta = history.read(path)
        for rubric in ("skill-v2", "skill-v3"):
            with self.subTest(rubric=rubric):
                history.save(path, dict(meta, rubric=rubric))
                self.assertEqual(suite.saved(TARGET, folder, reviewed)[3], original)
                self.assertNotIn("criteria", suite.review(TARGET, folder)["cases"]["P"])
                with patch.object(suite, "assess") as assess, patch.object(ev, "read_assessment") as read:
                    with self.assertRaisesRegex(ValueError, "previous rubric"):
                        suite.review(TARGET, folder, manual)
                    with self.assertRaisesRegex(ValueError, "previous rubric"):
                        suite.saved(TARGET, folder, reviewed, fresh=True)
                    assess.assert_not_called()
                    read.assert_not_called()

    def test_metadata_cannot_relabel_observed_intent(self):
        folder = self.simulate()
        meta = history.read(folder / "metadata.json")
        meta["expectations"]["P"] = "skip"
        history.save(folder / "metadata.json", meta)
        with self.assertRaisesRegex(ValueError, "Incompatible"):
            suite.review(TARGET, folder)

    def test_blocked_tampered_trace_and_stale_criteria(self):
        folder = self.simulate()
        path = folder / "logs/P1.jsonl"
        original = path.read_bytes()
        path.write_bytes(original + b"{}\n")
        with self.assertRaises(ValueError):
            suite.review(TARGET, folder)
        path.write_bytes(original)
        self.edit("S", version=self.check()["S"]["version"] + 1)
        with self.assertRaises(ValueError):
            suite.review(TARGET, folder)

    def test_saved_retains_old_decisions_but_block_fresh_or_new_grades(self):
        folder = self.simulate()
        manual = self.assessments(folder)
        original = suite.review(TARGET, folder, manual)
        reviewed = manual.with_name("reviewed.json")
        history.save(reviewed, original)
        series = {p: p.read_bytes() for p in self.home.rglob("*") if p.is_file()}
        old_version = self.check()["S"]["version"]
        self.edit("S", version=old_version + 1, format="New requirement")
        with (patch.object(sessions, "execute") as execute, patch.object(sessions, "invoke") as invoke,
              patch.object(suite, "assess") as assess):
            meta, entries, rows, assessment = suite.saved(TARGET, folder, reviewed)
            self.assertEqual(meta["versions"], suite.versions(entries))
            self.assertEqual(entries["S"]["version"], old_version)
            self.assertEqual(rows["S"]["name"], "S1")
            self.assertEqual(assessment, original)
            for operation in (lambda: suite.review(TARGET, folder, manual),
                              lambda: suite.saved(TARGET, folder, reviewed, fresh=True)):
                with self.assertRaisesRegex(ValueError, "Incompatible"):
                    operation()
            for fn in (execute, invoke, assess):
                fn.assert_not_called()
        self.assertEqual({p: p.read_bytes() for p in self.home.rglob("*") if p.is_file()}, series)
        self.assertEqual(history.read(reviewed), original)

    def test_saved_keeps_unknown_without_grades(self):
        folder = self.simulate()
        reviewed = self.home.parent / "reviewed.json"
        history.save(reviewed, suite.review(TARGET, folder))
        _, _, rows, assessment = suite.saved(TARGET, folder, reviewed, fresh=True)
        self.assertIsNone(rows["P"]["usage"]["input_tokens"])
        self.assertEqual(assessment["cases"]["P"]["behavior"], "UNKNOWN")
        self.assertEqual(rows["N"]["commands"], 0)
        self.assertNotIn("criteria", assessment["cases"]["P"])

    def test_saved_rejects_wrong_identity_grade_event_or_result(self):
        folder = self.simulate()
        reviewed = self.home.parent / "reviewed.json"
        original = suite.review(TARGET, folder, self.assessments(folder))
        for path, value in [(("identity", "sha256"), "forged"), (("events", "L3", "command"), "other"),
                            (("criteria", "result", "events"), ["L900"]), (("observed",), "used"),
                            (("behavior",), "PASS"), (("criteria", "selection", "status"), "PASS")]:
            data = json.loads(json.dumps(original))
            target = data["cases"]["P"]
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            history.save(reviewed, data)
            with self.subTest(field=path), self.assertRaises(ValueError):
                suite.saved(TARGET, folder, reviewed)

    def test_saved_rejects_tampered_source_measurements_and_capture(self):
        folder = self.simulate()
        reviewed = self.home.parent / "reviewed.json"
        history.save(reviewed, suite.review(TARGET, folder))
        for filename, path, value in [
                ("metrics.json", [0, "usage", "input_tokens"], 99), ("metrics.json", [0, "commands"], 99),
                ("metrics.json", [0, "elapsed"], 2), ("logs/E1.meta", ["elapsed"], 2),
                ("logs/E1.meta", ["cmd", 7], 'model="other"'), ("metadata.json", ["reasoning"], "other"),
                ("metadata.json", ["status"], "blocked"), ("logs/criteria.json", ["E", "workflow"], "edit")]:
            file = folder / filename
            raw, data = file.read_bytes(), history.read(file)
            target = data
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            history.save(file, data)
            with self.subTest(file=filename, field=path), self.assertRaises(ValueError):
                suite.saved(TARGET, folder, reviewed)
            file.write_bytes(raw)
        (folder / "logs/E1.jsonl").write_bytes(b"")
        with self.assertRaises(ValueError):
            suite.saved(TARGET, folder, reviewed)
