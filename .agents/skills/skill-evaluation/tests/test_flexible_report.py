"""Synthetic reports for optional boundaries, multi-turn evidence and mixed history."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import report
from report import history, kit, project, skill_reports, suite, summary


class FlexibleReport(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("Offline only")))

    def capture(self, order="EPNS", run="test"):
        policy = dict(allow_implicit_invocation=True, source="default")
        entries, rows, decisions = {}, {}, {}
        meta = dict(id=run, reason="example", model="model", reasoning="medium", environment="test",
                    rubric=skill_reports.RUBRIC, cli="test", policy=policy, workers=3, timeout=300,
                    fingerprint="snapshot", versions=dict.fromkeys(order, "v1"), date="2000-01-01",
                    sha="revision", status="needs_review", mode="permanent", issues=[],
                    expected_mode="automatic", expectations=dict.fromkeys(order, "implicit"))
        if "S" not in order:
            meta["waiver"] = "No meaningful boundary in this task."
        for k in order:
            entries[k] = dict(id=k, version=1, prompt="Request " + k, initial={"git": "clean"},
                              workflow="do", result="respond", format="answer")
            rows[k] = dict(thread_id=run + k, trace_digest=run + k, usage=dict(input_tokens=50),
                           elapsed=1, events={"L3": {"message": "Done"}}, status="needs_review",
                           violations=[], name=k+"1", scenario=k, reads={}, behavior="UNKNOWN", reading="pass")
            grade = dict(reason="Checked", events=["L3"], status="PASS")
            decisions[k] = dict(behavior="PASS", observed="used", expected="implicit", reading="pass",
                                criteria={field: dict(grade) for field in suite.ev.FIELDS})
        return meta, entries, rows, dict(cases=decisions, expected_mode="automatic")

    def build(self, capture, **kwargs):
        data = report.build(capture, {"run": "test"}, **kwargs)
        return dict(data, folder="/private/run", reviewed="/private/reviewed.json")

    def test_waiver_is_visible_but_never_counted(self):
        capture = self.capture("EPN")
        data = self.build(capture)
        page = summary.render(data)
        self.assertEqual(page.count("\n## "), 6)
        self.assertIn("3/3 PASS", page)
        self.assertIn("0/15", page)
        self.assertIn("| Направление | E | P | N | Итог |", page)
        self.assertEqual(data["total"]["resources"]["input_tokens"], 150)
        self.assertNotIn("S", data["matrix"])
        technical = skill_reports.report(capture[0], list(capture[2].values()))
        for doc in (page, technical, summary.details(data)):
            self.assertIn("N/A", doc)
            self.assertIn(capture[0]["waiver"], doc)
            self.assertNotIn("S1.jsonl", doc)

    def test_missing_or_conflicting_waiver_never_silently_removes_a_case(self):
        for order, reason in [("EPN", ""), ("EP", "No boundary"), ("EPNS", "Conflict")]:
            capture = self.capture(order)
            capture[0]["waiver"] = reason
            with self.subTest(order=order), self.assertRaises(ValueError):
                self.build(capture)
        with self.assertRaises(ValueError):
            report.build(self.capture("EPN"), dict(run="test", cases={"S": {}}))

    def test_dialogue_links_resolve_to_each_turn_and_only_one_case_is_counted(self):
        capture = self.capture()
        capture[1]["S"]["turns"] = ["Now pause", "Wait"]
        capture[2]["S"]["events"].update(T2L3=dict(message="OK"), T3L5=dict(message="Done"))
        capture[3]["cases"]["S"]["criteria"]["boundary"]["events"] = ["L3", "T2L3", "T3L5"]
        data = self.build(capture)
        details = summary.details(data)
        technical = skill_reports.report(capture[0], list(reversed(capture[2].values())))
        self.assertIn("4/4 PASS", summary.render(data))
        self.assertIn("0/20", summary.render(data))
        self.assertIn("Now pause", details)
        self.assertIn("[L3](</private/run/logs/S1.jsonl#L3>)", details)
        self.assertIn("[T2L3](</private/run/logs/S1.t2.jsonl#L3>)", details)
        self.assertIn("[T3L5](</private/run/logs/S1.t3.jsonl#L5>)", details)
        self.assertIn("S1.t3.meta", details)
        self.assertIn("logs/S1.t2.jsonl", technical)
        self.assertLess(technical.index("logs/E1.jsonl"), technical.index("logs/S1.jsonl"))

    def test_prior_series_without_boundary_does_not_supply_a_sample(self):
        previous = report.samples(self.capture("EPN", "earlier"))
        data = self.build(self.capture(), previous=[previous])
        self.assertEqual(len(data["efficiency"]["S"]["window"]), 1)
        self.assertEqual(len(data["efficiency"]["P"]["window"]), 2)
        self.assertIn("без сценария S", summary.render(data))

    def test_reference_to_unrecorded_case_is_rejected_before_output(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            output, reviewed, ref = (base / name for name in ("output", "reviewed", "ref"))
            history.save(reviewed, {})
            history.save(ref, dict(skill="example", case="S", approved=True, approval="test",
                                   runs=[dict(folder=str(base/"prior"), reviewed=str(reviewed),
                                              reviewed_sha256=project.digest(reviewed.read_bytes()))]))
            with (patch.object(kit, "check"), patch.object(history, "git", return_value=b""),
                  patch.object(project, "git", return_value=b""),
                  patch.object(suite, "saved", side_effect=[self.capture(), self.capture("EPN", "prior")]),
                  self.assertRaisesRegex(ValueError, "не содержит сценарий S")):
                report.generate("example", base/"current", reviewed, output, baselines=[ref])
            self.assertFalse(output.exists())
