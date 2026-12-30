"""Offline integration tests. No Codex process is needed or allowed."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import history
import import_run
import project
import run
import sessions


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.cases = project.catalog()
        self.meta = dict(date="2026-12-24T17:23:49Z", reason="offline", mode="scenario",
                         sha="1"*40, model=run.MODEL, reasoning=run.EFFORT,
                         environment=sessions.environment(), cli="mock", rubric=project.RUBRIC,
                         versions={"E": project.version(self.cases["E"])}, repeat=1)
        self.no_start = patch("subprocess.Popen", side_effect=AssertionError("No real processes"))
        self.no_start.start()
        self.addCleanup(self.no_start.stop)

    def trace(self, path, thread):
        payload = [{"type": "thread.started", "thread_id": thread}, {"type": "turn.started"},
                   {"type": "item.completed", "item": {"type": "agent_message", "id": "x", "text": "answer"}},
                   {"type": "turn.completed", "usage": {"input_tokens": 10, "cached_input_tokens": 3,
                                                       "output_tokens": 2, "reasoning_output_tokens": 0}}]
        path.write_text("\n".join(map(json.dumps, payload)))

    def invoke(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch("run.git", return_value=str(Path.cwd()).encode()), \
                patch("history.directory", return_value=self.home):
            self.assertEqual(run.main(list(args)), 0)
        return out.getvalue()

    def test_preview_never_invokes_worker(self):
        with patch("sessions.execute", side_effect=AssertionError):
            for args, count in [(("quick",), 3), (("full",), 15), (("scenario", "A", "D", "--repeat", "3"), 6)]:
                self.assertIn(f"= {count} ", self.invoke(*args))
            for args in [("quick", "--ex"), ("scenario", "Z"), ("scenario", "A", "--repeat", "31")]:
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises((ValueError, SystemExit)):
                    self.invoke(*args)
        self.assertFalse(list(self.home.iterdir()))

    def test_yaml_validation_and_scenario_versions(self):
        self.assertTrue(set("ABCDE") <= self.cases.keys())
        f = self.home / "E.yaml"
        for invalid in ("!!python/object:unsafe", '{"id":"E","id":"E"}',
                        json.dumps(dict(self.cases["E"], unexpected=["../leak"])),
                        json.dumps(dict(self.cases["D"], id="E", sections={"frontend/CONVENTIONS.md": "bad"})),
                        json.dumps(dict(self.cases["D"], id="E", alternatives={"frontend/CONVENTIONS.md": [
                            {"path": "../other.md", "markers": ["a"]}]}))):
            f.write_text(invalid)
            with self.assertRaises(ValueError):
                project.scenario(f)
        self.assertNotEqual(project.version(self.cases["E"]), project.version(dict(self.cases["E"], version=2)))

    def test_content_identity_includes_untracked_and_index(self):
        target = self.home / "AGENTS.md"
        target.write_text("changed")
        def get(index):
            with patch("project.git", side_effect=[b"abc", index, b"AGENTS.md\0", b"?? AGENTS.md"]):
                return project.snapshot(self.home)[0]["fingerprint"]
        initial = get(b"1")
        target.write_text("changed again")
        self.assertNotEqual(initial, get(b"1"))
        self.assertNotEqual(get(b"1"), get(b"2"))

    def test_untracked_scenarios_affect_identity_but_do_not_prevent_rescore(self):
        root = self.home / "checkout"
        self.home = self.home / "history"
        files = {"AGENTS.md": "working instructions",
                 ".agents/evals/skills/sample/P.yaml": "private criteria",
                 ".agents/evals/skills/sample/fixtures/sample.md": "private fixture",
                 ".agents/skills/skill-evaluation/scenarios/N.yaml": "example",
                 ".agents/skills/behavioral-evals/scenarios/A.yaml": "context criteria"}
        for path, text in files.items():
            file = root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)

        def git(_, command, *args):
            if command == "ls-files":
                return b"index" if "--stage" in args else "\0".join(files).encode()
            return {"rev-parse": b"a"*40, "status": b"?? new cases"}[command]

        def fake(cmd, cwd, path, timeout):
            self.trace(path, "offline")
            return 0, 1.0

        with patch("project.git", side_effect=git), patch("project._revision", return_value=[]), \
                patch("sessions.preflight"), patch("sessions.options", return_value=[]), \
                patch("sessions.invoke", side_effect=fake), contextlib.redirect_stdout(io.StringIO()):
            sessions.execute(self.home, root, self.meta, {"E": self.cases["E"]}, 1, 30)
            key = self.meta["id"]
            logs = self.home / "runs" / key / "logs"
            before = history.read(logs / "before.json")
            self.assertEqual(before["files"].keys(), files.keys())
            self.assertEqual(history.read(logs / "instructions.json"), {"AGENTS.md": files["AGENTS.md"]})
            (root / ".agents/evals/skills/sample/P.yaml").write_text("updated criteria")
            self.assertNotEqual(project.snapshot(root)[0]["fingerprint"], before["fingerprint"])
            self.assertTrue(Path(self.invoke("rescore", key).strip()).is_file())

    def test_only_explicit_public_examples_join_the_source_index(self):
        example = ".agents/skills/skill-evaluation/scenarios/P.yaml"
        private = ".agents/evals/skills/sample/S.yaml"
        for path in (example, private):
            file = self.home / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("example")
        git = [b"a"*40, b"index", f"{example}\0{private}".encode(), b""]
        with patch("project.git", side_effect=git), patch("project._revision", return_value=[]):
            before, sources = project.snapshot(self.home, inputs={example, private})
            self.assertEqual(sources, {example: "example"})
            self.assertEqual(project.saved_sources(self.home, before, sources), sources)
            with self.assertRaises(ValueError):
                project.saved_sources(self.home, before, {example: "changed"})
            with self.assertRaises(ValueError):
                project.saved_sources(self.home, dict(before, files={"app.yaml": before["files"][example]}), {})

    def simulate(self, repeat=1, duplicate=False, drift=False):
        cases = {"E": self.cases["E"]}
        meta = dict(self.meta, repeat=repeat)
        state = {"sha": "abc", "fingerprint": "actual"}
        seen = []
        def fake(cmd, cwd, path, timeout):
            self.assertEqual(cmd[:6], ["codex", "exec", "--sandbox", "read-only", "--ephemeral", "--json"])
            self.assertEqual(cmd[-1], cases["E"]["prompt"])
            self.assertNotIn("expected", " ".join(cmd))
            seen.append(path)
            self.trace(path, "same" if duplicate else path.name)
            return 0, 1.0
        def snap(root, *, inputs=()):
            return ({} if drift and seen else state, {})
        with patch("sessions.snapshot", side_effect=snap), patch("sessions.preflight"), \
                patch("sessions.options", return_value=[]), patch("sessions.invoke", side_effect=fake), \
                contextlib.redirect_stdout(io.StringIO()):
            sessions.execute(self.home, Path.cwd(), meta, cases, 1, 30)
        return history.find(history.series(self.home), meta["id"])

    def test_mock_run_coverage_and_comparison(self):
        left = self.simulate(3)
        self.assertEqual(left[0]["status"], "pass")
        self.assertEqual(run.coverage([left], {"fingerprint": "actual"}, self.cases), {"E"})
        self.assertFalse(run.coverage([left], {"fingerprint": "changed"}, self.cases))
        self.invoke("baseline", left[0]["id"])
        right = self.simulate(3)
        self.assertIn(right[0]["id"], self.invoke("history"))
        page = Path(self.invoke("compare", left[0]["id"], right[0]["id"]).strip())
        self.assertTrue(page.exists())
        self.assertEqual(history.reference(self.home), left[0]["id"])
        report = self.home / "runs" / left[0]["id"] / "metrics.json"
        original = report.read_bytes()
        review = dict(status="pass", quality=9, notes="verified", evidence="E1 L3")
        history.annotate(self.home, left, "E1", review)
        self.assertEqual(original, report.read_bytes())
        with self.assertRaises(ValueError):
            history.annotate(self.home, left, "E1", review)

    def test_compare_reports_actual_file_changes_with_same_sha(self):
        left = self.simulate()
        right = self.simulate()
        a, b = left[0]["id"], right[0]["id"]
        for key, files in [(a, {"old": "x", "AGENTS.md": "a"}), (b, {"new": "y", "AGENTS.md": "b"})]:
            history.save(self.home / "runs" / key / "logs/before.json", {"files": files})
        page = Path(self.invoke("compare", a, b).strip())
        self.assertIn("AGENTS.md, new, old", page.read_text())
        self.assertEqual(history.read(page.with_name("comparison.json"))["changed_files"], ["AGENTS.md", "new", "old"])

    def test_new_failure_overrides_previous_coverage(self):
        previous = self.simulate(3)
        short = self.simulate(1)
        state = {"fingerprint": "actual"}
        self.assertEqual(run.coverage([previous, short], state, self.cases), {"E"})
        short[1][0]["status"] = "fail"
        self.assertFalse(run.coverage([previous, short], state, self.cases))
        blocked = self.simulate(3, duplicate=True)
        self.assertFalse(run.coverage([previous, blocked], state, self.cases))

    def test_duplicate_ids_and_tree_drift_prevent_promotion(self):
        for run_data in (self.simulate(2, duplicate=True), self.simulate(2, drift=True)):
            self.assertEqual(run_data[0]["status"], "blocked")
            with self.assertRaises(ValueError):
                history.set_baseline(self.home, run_data)
        self.assertEqual(len(run_data[1]), 1)

    def test_no_overwrite_on_collision(self):
        with patch("history.uuid.uuid4") as uid:
            uid.return_value.hex = "a"*32
            history.allocate(self.home, "runs", self.meta["date"])
            with self.assertRaises(FileExistsError):
                history.allocate(self.home, "runs", self.meta["date"])

    @patch("history.git", return_value=b"worktree /some/project\0")
    def test_unrelated_home_rejected_before_any_write(self, _):
        for name in ("index.md", "baseline.json", "notes.txt"):
            with self.subTest(name=name):
                folder = self.home / name.split(".")[0]
                folder.mkdir()
                file = folder / name
                file.write_bytes(b"private data")
                with self.assertRaises(ValueError):
                    history.directory(Path.cwd(), folder)
                with self.assertRaises(ValueError):
                    history.begin(folder, self.meta.copy())
                with self.assertRaises(ValueError):
                    history.refresh(folder)
                self.assertEqual(list(folder.iterdir()), [file])
                self.assertEqual(file.read_bytes(), b"private data")

    @patch("history.git", return_value=b"")
    def test_legacy_index_is_verified_and_upgraded_only_on_write(self, _):
        series = self.simulate()
        index = self.home / "index.md"
        legacy = index.read_bytes().split(b"\n<!--")[0]
        index.write_bytes(legacy + b"personal note")
        with self.assertRaises(ValueError):
            history.set_baseline(self.home, series)
        self.assertFalse((self.home / "baseline.json").exists())
        self.assertEqual(index.read_bytes(), legacy + b"personal note")
        index.write_bytes(legacy)
        history.directory(Path.cwd(), self.home)
        self.assertEqual(index.read_bytes(), legacy)
        history.set_baseline(self.home, series)
        self.assertIn(b"<!-- LLHelper", index.read_bytes())
        changed = b"personal note\n" + index.read_bytes()
        index.write_bytes(changed)
        with self.assertRaises(ValueError):
            history.refresh(self.home)
        self.assertEqual(index.read_bytes(), changed)

    @patch("history.git", return_value=b"")
    def test_home_preview_symlinks_and_unrelated_baseline(self, _):
        folder = self.home / "new"
        history.directory(Path.cwd(), folder)
        self.assertFalse(folder.exists())
        folder.mkdir()
        (folder / "index.md").symlink_to(self.home / "missing")
        with self.assertRaises(ValueError):
            history.directory(Path.cwd(), folder)
        self.home = self.home / "owned"
        series = self.simulate()
        pointer = self.home / "baseline.json"
        pointer.write_bytes(b'{"unrelated":true}')
        with self.assertRaises(ValueError):
            history.set_baseline(self.home, series)
        self.assertEqual(pointer.read_bytes(), b'{"unrelated":true}')

    def test_offline_import_idempotent_and_incomplete(self):
        source = self.home / "archive"
        self.home = self.home / "history"
        source.mkdir()
        for key in ("tracked", "head", "before", "after", "tracked.after"):
            (source / key).write_text("record")
        self.trace(source / "A1.jsonl", "one")
        with patch("import_run.historical_sources", return_value={}):
            args = [self.home, Path.cwd(), source, self.cases, self.meta["date"]]
            first = import_run.legacy(*args)
            self.assertEqual(import_run.legacy(*args), first)
        self.assertEqual(len(history.series(self.home)), 1)
        self.assertEqual(history.read(first / "metadata.json")["status"], "blocked")
        self.assertEqual((source / "A1.jsonl").read_bytes(), (first / "logs/A1.jsonl").read_bytes())

    def replayable(self, repeat=1):
        original = self.simulate(repeat)
        key = original[0]["id"]
        folder = self.home / "runs" / key
        state = {"sha": "a"*40, "files": {}}
        state["fingerprint"] = project.digest(json.dumps(state, sort_keys=True).encode())
        for name in ("before", "after"):
            history.save(folder / "logs" / (name + ".json"), state)
        original[0].update(sha=state["sha"], fingerprint=state["fingerprint"], rubric="old")
        history.save(folder / "metadata.json", original[0])
        return original

    def test_offline_rescore_preserves_original_and_supplies_comparison(self):
        original = self.replayable()
        key = original[0]["id"]
        folder = self.home / "runs" / key
        self.invoke("baseline", key)
        before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        with patch("project._revision", return_value=[]):
            report = Path(self.invoke("rescore", key).strip())
            self.assertEqual(str(report), self.invoke("rescore", key).strip())
        self.assertNotEqual(folder, report.parent)
        self.assertEqual(before, {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()})
        self.assertEqual(history.reference(self.home), key)
        self.assertIn("../../runs/" + key + "/logs/E1.jsonl", report.read_text())
        post = self.simulate()
        result = Path(self.invoke("compare", post[0]["id"]).strip())
        comparison = history.read(result.with_name("comparison.json"))
        self.assertEqual(comparison["limitations"], [])
        self.assertEqual(comparison["rescores"], [report.parent.name, None])
        changed = {"E": dict(self.cases["E"], prompt="other prompt")}
        with self.assertRaises(ValueError):
            import_run.rescore(self.home, Path.cwd(), original, changed)
        history.save(report.parent / "metrics.json", [])
        with self.assertRaises(ValueError):
            self.invoke("compare", key, post[0]["id"])

    @patch("project._revision", return_value=[])
    def test_late_review_reaches_coverage_recommend_and_comparison(self, _):
        original = self.replayable(3)
        key = original[0]["id"]
        state = {"fingerprint": original[0]["fingerprint"]}
        view = Path(self.invoke("rescore", key).strip()).parent
        other = self.simulate(3)
        ids = [key, other[0]["id"]]
        first = Path(self.invoke("compare", *ids).strip()).parent
        def frozen():
            return {f: f.read_bytes() for p in (view, first) for f in p.iterdir()}
        snapshot = frozen()
        changes = {"AGENTS.md": "+Stop on ambiguous README."}
        with patch("run.snapshot", return_value=(state, {})), patch("recommend.collect", return_value=changes):
            self.assertEqual(self.invoke("recommend"), "")
            for num, status in enumerate(("pass", "fail", "pass"), 1):
                file = self.home / f"review{num}.json"
                history.save(file, dict(status=status, quality=5+num, notes="verified", evidence="L3"))
                self.invoke("review", key, f"E{num}", str(file))
            self.assertIn("scenario E --repeat 3", self.invoke("recommend"))
        entry = history.find(history.series(self.home), key)
        entry[1].reverse()
        fresh = import_run.current_view(self.home, entry, self.cases)
        self.assertEqual(fresh[1][0]["expert"]["quality"], 6)
        self.assertFalse(run.coverage([fresh], state, self.cases))
        page = Path(self.invoke("compare", *ids).strip())
        metrics = history.read(page.with_name("comparison.json"))["groups"]["E"]["before"]
        self.assertEqual(metrics["reviews"]["E2"]["status"], "fail")
        self.assertEqual(metrics["median_quality"], 7)
        self.assertEqual(metrics["pass"], 3)
        self.assertIn(f"../../runs/{key}/reviews/E2.json", page.read_text())
        self.assertEqual(snapshot, frozen())
        entry[1][0]["thread_id"] = "another"
        with self.assertRaises(ValueError):
            import_run.current_view(self.home, entry, self.cases)

    @patch("import_run.historical_sources", return_value={})
    def test_historical_rescore_requires_intact_archive_and_keeps_provenance(self, _):
        meta, rows = self.simulate()
        logs = self.home / "runs" / meta["id"] / "logs"
        files = {"tracked": "hash", "tracked.after": "hash", "before": "tree", "after": "tree",
                 "head": meta["sha"], "E0.json": "[]"}
        for name, content in files.items():
            (logs / name).write_text(content)
        hashes = {n: project.digest((logs / n).read_bytes()) for n in [*files, "E1.jsonl", "E1.meta"]}
        meta.update(mode="historical", checksums=hashes, fingerprint=hashes["tracked"],
                    historical_review={"architecture": 9}, environment=None, rubric="old")
        history.save(logs.parent / "metadata.json", meta)
        (logs / "before").write_text("other")
        with self.assertRaises(ValueError):
            self.invoke("rescore", meta["id"])
        self.assertFalse((self.home / "rescores").exists())
        (logs / "before").write_text("tree")
        report = Path(self.invoke("rescore", meta["id"]).strip())
        view = import_run.current_view(self.home, (meta, rows), self.cases)
        self.assertEqual(view[0]["rescore"], report.parent.name)
        self.assertEqual(view[0]["mode"], "historical")
        self.assertEqual(view[0]["historical_review"], meta["historical_review"])
        with self.assertRaises(ValueError):
            history.set_baseline(self.home, view)

    @patch("project._revision", return_value=[])
    def test_missing_or_changed_frozen_review_does_not_silently_pass(self, _):
        original = self.replayable()
        key = original[0]["id"]
        review = dict(status="pass", quality=9, evidence="L3", notes="verified")
        history.annotate(self.home, original, "E1", review)
        self.invoke("rescore", key)
        file = self.home / "runs" / key / "reviews/E1.json"
        history.save(file, dict(review, status="fail"))
        with self.assertRaisesRegex(ValueError, "оценка E1"):
            self.invoke("recommend")
        file.unlink()
        with self.assertRaisesRegex(ValueError, "оценка E1"):
            self.invoke("compare", key)

    def test_snapshot_recovery_refuses_unverified_sources(self):
        hashes = {"AGENTS.md": "100644:" + project.digest(b"dirty"),
                  "file.ts": "100644:" + project.digest(b"original")}
        state = {"sha": "a"*40, "files": hashes}
        with patch("project._revision", return_value=[("file.ts", b"original"), ("AGENTS.md", b"clean")]):
            saved = project.saved_sources(self.home, state, {"AGENTS.md": "dirty"})
            self.assertEqual(saved, {"AGENTS.md": "dirty", "file.ts": "original"})
            with self.assertRaises(ValueError):
                project.saved_sources(self.home, state, {"AGENTS.md": "wrong"})

    def test_preflight_failure_does_not_start_agents(self):
        state = {"sha": "abc", "fingerprint": "actual"}
        with patch("sessions.snapshot", return_value=(state, {})), patch("sessions.options", return_value=[]), \
                patch("sessions.preflight", side_effect=ValueError("discovery")), \
                patch("sessions.invoke", side_effect=AssertionError), self.assertRaises(ValueError), \
                contextlib.redirect_stdout(io.StringIO()):
            sessions.execute(self.home, Path.cwd(), self.meta, {"E": self.cases["E"]}, 1, 30)
        self.assertEqual(history.series(self.home)[0][0]["status"], "blocked")
