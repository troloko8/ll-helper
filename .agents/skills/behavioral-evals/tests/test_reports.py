import json
import unittest

from reports import compare, index, limitations, report


def sample(name="before", **fields):
    meta = {
        "id": name, "date": "2026-12-24T17:23:49Z", "sha": "f001", "fingerprint": name,
        "mode": "full", "status": "pass", "cli": "v1", "model": "test", "reasoning": "medium",
        "environment": "macOS", "versions": {"E": "v1"}, "repeat": 1, "rubric": "initial",
        **fields,
    }
    row = {
        "name": "E1", "scenario": "E", "status": "pass", "missing": [],
        "required": [], "extra": [], "repeats": [], "elapsed": 0,
        "usage": {"input_tokens": 100, "cached_input_tokens": 70, "output_tokens": 20},
        "calls": 2, "commands": 6,
    }
    return meta, [row]


class ReportTests(unittest.TestCase):
    def test_empty_and_partial(self):
        meta, rows = sample()
        self.assertIn("unknown", report(meta, []))
        self.assertIn("unknown", index([(meta, [])]))
        comparison, _ = compare((meta, []), (meta, rows))
        self.assertTrue(comparison["limitations"])
        rows[0].update(usage=None, status="blocked")
        self.assertIn("blocked", report(meta, rows))
        comparison, _ = compare(sample(), (meta, rows))
        self.assertTrue(comparison["limitations"])
        self.assertIsNone(comparison["groups"]["all"]["after"]["input_tokens"])

    def test_medians_and_zero_denominator(self):
        left = sample()
        right = sample("after", sha="f002")
        right[1][0]["elapsed"] = 7
        result, text = compare(left, right)
        self.assertFalse(result["limitations"])
        self.assertEqual(result["groups"]["all"]["delta"]["median_elapsed"], 7)
        self.assertIsNone(result["groups"]["E"]["before"]["coverage"])
        self.assertIsNone(result["groups"]["E"]["delta"]["median_reasoning_output_tokens"])
        self.assertEqual(result["groups"]["all"]["before"]["elapsed"], 0)
        self.assertIn("../../runs/before/report.md", text)
        self.assertIn("../../runs/after/report.md", text)
        json.dumps(result, allow_nan=False)

    def test_unknowns_never_count_as_zero(self):
        meta, rows = sample(repeat=2)
        rows.append({**rows[0], "name": "E2", "usage": {}, "elapsed": 4})
        rows[0]["expert"] = {"quality": 8}
        result, _ = compare((meta, rows), (meta, rows))
        metrics = result["groups"]["all"]["before"]
        self.assertIsNone(metrics["input_tokens"])
        self.assertIsNone(metrics["median_quality"])
        self.assertEqual(metrics["median_elapsed"], 2)

    def test_scope_and_incompatibility(self):
        meta, rows = sample()
        for field, value in [("cli", None), ("reasoning", "low"), ("environment", "other"),
                             ("versions", {"D": "v2"}), ("rubric", "changed"), ("repeat", 2),
                             ("mode", "historical"), ("status", "blocked"), ("model", "unknown")]:
            with self.subTest(field=field):
                other = {**meta, field: value}
                self.assertTrue(limitations(meta, other))
                result, text = compare((meta, rows), (other, rows))
                self.assertIsNone(result["groups"]["all"]["delta"]["runs"])
                self.assertIn("Ограниченное сравнение", text)
        self.assertFalse(limitations(meta, {**meta, "status": "fail"}))
        self.assertFalse(limitations(meta, {**meta, "status": "needs_review"}))

    def test_trace_separate_from_expert_and_escaped(self):
        meta, rows = sample(mode="historical", historical_review={"quality": 9.7},
                            automatic={"root": {"owners": ["AGENTS.md"], "skills": ["skill"], "bytes": 456}})
        rows[0].update(
            expert={"quality": 6, "notes": "Нужно | проверить", "evidence": "E1", "status": "fail"},
            reads={"[foo](url)": {"kind": "section", "evidence": [
                {"line": 10, "kind": "section", "ranges": "4-19"},
            ]}}, issues=["<script>"],
        )
        text = report(meta, rows)
        self.assertIn("logs/E1.jsonl#L10", text)
        self.assertIn("4-19", text)
        self.assertIn("AGENTS.md", text)
        self.assertIn("Нужно \\| проверить", text)
        self.assertNotIn("9.7", text)
        self.assertIn("Исходные оценки", text)
        self.assertNotIn("<script>", text)
        self.assertNotIn("[foo](url)", text)
        self.assertLess(text.index("Автоматические проверки"), text.index("Экспертная проверка"))

    def test_coverage_and_changed_source(self):
        before = sample(status="fail")
        after = sample("after")
        before[1][0].update(required=["routing.md"], missing=["routing.md"], status="fail")
        after[1][0].update(required=["routing.md"])
        result, text = compare(before, after)
        self.assertEqual(result["groups"]["all"]["delta"]["coverage"], 100)
        self.assertIn("routing.md · до 1 · после 0", text)
        self.assertIn("../../runs/after/logs/E1.jsonl", text)
        after[1][0].update(unavailable=["routing.md"])
        result, _ = compare(before, after)
        self.assertIsNone(result["groups"]["all"]["after"]["coverage"])

    def test_history_is_newest_first(self):
        text = index([sample(), sample("later", date="2026-12-26T01:02:03Z")])
        self.assertLess(text.index("runs/later/report.md"), text.index("runs/before/report.md"))


if __name__ == "__main__":
    unittest.main()
