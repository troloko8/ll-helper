"""Render a synthetic permanent capture without starting external processes."""
import sys
import unittest
from unittest.mock import patch

import test_suite
from suite import history, kit, project, sessions
import report
import suite


class PrivateReport(unittest.TestCase):
    def setUp(self):
        self.fx = test_suite.Permanent()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()
        self.folder = self.fx.simulate()
        self.base = self.fx.home.parent
        self.out = self.base / "private report"
        self.reviewed = self.base / "reviewed.json"
        self.notes = self.base / "notes.json"
        # The fixture bypasses CLI discovery and simulates four one-second sessions.
        path = self.folder / "metadata.json"
        history.save(path, dict(history.read(path), cli="simulated", wall_seconds=2.75))
        self.decision = suite.review(test_suite.TARGET, self.folder, self.fx.assessments(self.folder))
        history.save(self.reviewed, self.decision)
        for method in ("execute", "invoke"):
            self.enterContext(patch.object(sessions, method, side_effect=AssertionError("No sessions")))

    def generate(self, **kwargs):
        return report.generate(test_suite.TARGET, self.folder, self.reviewed, self.out, **kwargs)

    def test_gate_precedes_every_access_to_previous_evidence(self):
        (self.fx.folder / "N.yaml").unlink()
        with (patch.object(history, "directory") as directory, patch.object(suite, "saved") as saved,
              self.assertRaisesRegex(ValueError, r"N\.yaml")):
            self.generate(notes=self.notes)
        saved.assert_not_called()
        directory.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_fresh_cli_refuses_superseded_criteria(self):
        self.fx.edit("S", version=self.fx.check()["S"]["version"] + 1, workflow="Changed")
        args = ["report.py", test_suite.TARGET, str(self.folder), str(self.reviewed), str(self.out), "--fresh"]
        with patch.object(sys, "argv", args), self.assertRaisesRegex(ValueError, "Incompatible"):
            report.main()
        self.assertFalse(self.out.exists())
        self.generate()
        saved = history.read(self.out / "assessment.json")
        self.assertFalse(saved["fresh"])
        self.assertEqual(saved["review"], self.decision)
        self.assertNotEqual(saved["entries"]["S"]["workflow"], "Changed")

    def test_tampering_or_invented_failure_produces_no_output(self):
        for case in [dict(sha256="wrong"), dict(
                sha256=self.decision["cases"]["E"]["identity"]["sha256"],
                errors=[dict(fields=["result"], severity="critical", impact="Unsupported")])]:
            history.save(self.notes, dict(run=self.folder.name, cases=dict(E=case)))
            with self.subTest(note=case), self.assertRaises(ValueError):
                self.generate(notes=self.notes)
            self.assertFalse(self.out.exists())
        self.decision["cases"]["S"]["behavior"] = "PASS"
        history.save(self.reviewed, self.decision)
        with self.assertRaises(ValueError):
            self.generate()
        self.assertFalse(self.out.exists())

    def test_keep_output_private_separate_and_nonreplaceable(self):
        trees = f"worktree {self.fx.root}\0".encode()
        destination = self.out
        with patch.object(history, "git", return_value=trees), patch.object(project, "git", return_value=trees):
            for self.out in (self.fx.root / "result", self.fx.home / "result", self.folder / "result"):
                with self.subTest(output=self.out), self.assertRaises(ValueError):
                    self.generate()
                self.assertFalse(self.out.exists())
        self.out = destination
        before = {p: p.read_bytes() for p in self.base.rglob("*") if p.is_file()}
        self.assertEqual(self.generate(), self.out / "summary.md")
        self.assertEqual(self.out.stat().st_mode & 0o077, 0)
        self.assertEqual({p.name for p in self.out.iterdir()}, {"summary.md", "details.md", "assessment.json"})
        first = {p: p.read_bytes() for p in self.out.iterdir()}
        with self.assertRaises(ValueError):
            self.generate()
        self.assertEqual({p: p.read_bytes() for p in self.base.rglob("*") if p.is_file()}, before | first)

    def test_unreviewed_technical_capture_cannot_claim_success(self):
        history.save(self.reviewed, suite.review(test_suite.TARGET, self.folder))
        page = self.generate(fresh=True).read_text()
        data = history.read(self.out / "assessment.json")
        self.assertTrue(data["fresh"])
        self.assertIn("UNKNOWN", page)
        self.assertIn("Новая серия", page)
        self.assertIn("Не оценены", page)
        self.assertFalse(data["errors"])
        self.assertTrue(all(set(row.values()) == {"UNKNOWN"} for row in data["matrix"].values()))
        self.assertTrue(all(check["status"] == "UNKNOWN" for check in data["structure"]))

    def test_summary_separates_structure_behavior_efficiency_and_private_evidence(self):
        cases = {}
        for k, item in self.decision["cases"].items():
            checked = dict(events=["L3"], reason="Reviewed the entire action list", extra=[])
            cases[k] = dict(sha256=item["identity"]["sha256"], task=f"Task-{k}", outcome=f"Outcome-{k}",
                            reads=checked, repeats=checked, tools=checked)
        cases["P"]["errors"] = [dict(fields=["selection"], severity="medium", impact="Missed selection")]
        cases["S"]["errors"] = [dict(fields=["boundary"], severity="critical", impact="Missed boundary")]
        structure = {"1": dict(status="WARN", comment="Hypothesis", source="SKILL.md#L1")}
        history.save(self.notes, dict(run=self.folder.name, cases=cases, structure=structure,
                                      findings=["Private project observation"],
                                      recommendations=[dict(criteria=["3.2"], action="Repair guard")]))
        page = self.generate(notes=self.notes).read_text()
        data = history.read(self.out / "assessment.json")
        details = (self.out / "details.md").read_text()
        self.assertEqual(data["review"], self.decision)
        self.assertEqual([e["case"] for e in data["errors"]], ["S", "P"])
        for k, item in data["matrix"].items():
            self.assertEqual(item, dict(Outcome="PASS", Process="FAIL" if k in "PS" else "PASS",
                                        Style="PASS", Efficiency="UNKNOWN"))
            self.assertEqual(data["efficiency"][k]["coverage"], 3)
        self.assertEqual(data["meta"]["wall_seconds"], 2.75)
        self.assertEqual(data["total"]["resources"]["elapsed"], 4)
        self.assertIsNone(data["total"]["resources"]["input_tokens"])
        self.assertIn("Private project observation", details)
        self.assertNotIn("Private project observation", page)
        self.assertNotIn("cat " + test_suite.ENTRY, page)
        title, checklist, behavior, matrix, errors, resources, actions = page.split("\n## ")
        for item in (test_suite.TARGET, data["meta"]["model"], data["meta"]["date"][:10],
                     "Разбор сохранённых данных", "без модели-судьи", "2/4 PASS", "2 FAIL"):
            self.assertIn(item, title)
        self.assertEqual(len([line for line in checklist.splitlines() if line.startswith("|")]), 11)
        self.assertEqual(page.count("Hypothesis"), 1)
        self.assertEqual(len([line for line in behavior.splitlines() if line.startswith("|")]), 6)
        self.assertIn("allow_implicit_invocation=true", behavior)
        self.assertIn("автоматически → пропущена", behavior)
        for k in kit.ORDER:
            self.assertIn(f"Task-{k}", behavior)
            self.assertIn(f"Outcome-{k}", behavior)
        for direction in ("Outcome", "Process", "Style", "Efficiency"):
            self.assertIn(direction, matrix)
        self.assertLess(errors.index("Missed boundary"), errors.index("Missed selection"))
        self.assertIn("По часам 2,75", resources)
        self.assertIn("Сумма сессий 4", resources)
        self.assertIn("3/5", resources)
        self.assertIn("UNKNOWN", resources)
        self.assertIn("Repair guard", actions)
        self.assertIn("3.2", actions)
        self.assertIn("details.md", actions)

    def test_read_only_reference_and_previous_window_use_independent_verified_runs(self):
        from copy import deepcopy
        capture = suite.saved(test_suite.TARGET, self.folder, self.reviewed)
        refs = []
        samples = {}
        # Use controlled inputs at the verified archive boundary, without any real history.
        for i in range(6):
            meta, entries, rows, review = deepcopy(capture)
            folder = self.base / f"sample-{i}" if i else self.folder
            meta["id"] = folder.name
            for k in kit.ORDER:
                rows[k].update(trace_digest=f"trace-{k}-{i}", thread_id=f"thread-{k}-{i}")
                rows[k]["usage"]["input_tokens"] = 100 if 1 <= i <= 3 else 150
            samples[folder] = (meta, entries, rows, review)
            if i in range(1, 4):
                refs.append(dict(folder=str(folder), reviewed=str(self.reviewed),
                                 reviewed_sha256=project.digest(self.reviewed.read_bytes()),
                                 sha256=rows["E"]["trace_digest"]))
        ref = self.base / "synthetic.json"
        prior = [(self.base / f"sample-{i}", self.reviewed) for i in (4, 5)]
        config = dict(skill=test_suite.TARGET, case="E", approval="synthetic test only", runs=refs)
        with patch.object(suite, "saved", side_effect=lambda name, folder, review, **kw: samples[folder]) as load:
            history.save(ref, dict(config, approved=False))
            self.generate(baselines=[ref])
            self.assertEqual(load.call_count, 1)
            self.assertEqual(history.read(self.out / "assessment.json")["efficiency"]["E"]["baseline_size"], 0)
            self.out = self.base / "compared"
            history.save(ref, dict(config, approved=True))
            before = ref.read_bytes()
            page = self.generate(baselines=[ref], previous=prior).read_text()
            data = history.read(self.out / "assessment.json")
            self.assertIn("+50,0%", page)
            self.assertEqual(data["matrix"]["E"]["Efficiency"], "FAIL")
            self.assertTrue(data["efficiency"]["E"]["cells"]["input_tokens"]["confirmed"])
            self.assertEqual(data["review"]["cases"]["E"]["behavior"], "PASS")
            self.assertEqual(data["matrix"]["N"]["Efficiency"], "UNKNOWN")
            self.assertEqual(ref.read_bytes(), before)
            self.out = self.base / "spike"
            for folder, _ in prior:
                samples[folder][2]["E"]["usage"]["input_tokens"] = 100
            samples[self.folder][2]["E"]["usage"]["input_tokens"] = 500
            page = self.generate(baselines=[ref], previous=prior).read_text()
            data = history.read(self.out / "assessment.json")
            cell = data["efficiency"]["E"]["cells"]["input_tokens"]
            self.assertEqual(data["rules"], "efficiency-v2")
            self.assertEqual(data["matrix"]["E"]["Efficiency"], "WARN")
            self.assertEqual((cell["percent"], cell["current_percent"]), (0, 400))
            self.assertIn("текущий замер +400,0% к эталону, медиана по 3 замерам +0,0%", page)
            details = (self.out / "details.md").read_text()
            self.assertIn("текущий замер 500 (+400,0%)", details)
            self.assertIn("медиана по 3 замерам 100,000 (+0,0%)", details)
            self.assertEqual(ref.read_bytes(), before)
            self.out = self.base / "bad"
            original = self.reviewed.read_bytes()
            self.reviewed.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "оценка"):
                self.generate(baselines=[ref])
            self.reviewed.write_bytes(original)
            refs[0]["sha256"] = "another trace"
            history.save(ref, dict(config, approved=True))
            with self.assertRaises(ValueError):
                self.generate(baselines=[ref])
            self.assertFalse(self.out.exists())

    def test_diagnostic_change_is_not_evidence_of_regression(self):
        capture = suite.saved(test_suite.TARGET, self.folder, self.reviewed)
        old = self.base / "old.json"
        history.save(old, [dict(scenario="P", usage=dict(input_tokens=100))])
        key = self.decision["cases"]["P"]["identity"]["sha256"]
        history.save(self.notes, dict(run=self.folder.name, cases={"P": dict(sha256=key, diagnostic=str(old))}))
        capture[2]["P"]["usage"]["input_tokens"] = 150
        with patch.object(suite, "saved", return_value=capture):
            page = self.generate(notes=self.notes).read_text()
        self.assertIn("+50,0%", page)
        data = history.read(self.out / "assessment.json")
        self.assertEqual(data["matrix"]["P"]["Efficiency"], "UNKNOWN")
        self.assertIsNone(data["efficiency"]["P"]["cells"]["input_tokens"]["percent"])
        self.assertEqual(data["review"], self.decision)

    def test_null_measurement_stays_unknown_in_private_details(self):
        key = self.decision["cases"]["E"]["identity"]["sha256"]
        history.save(self.notes, dict(run=self.folder.name, cases={"E": dict(sha256=key, reads=None)}))
        self.generate(notes=self.notes)
        self.assertIn("Лишние чтения · UNKNOWN", (self.out / "details.md").read_text())
