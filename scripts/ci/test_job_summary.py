import json
from pathlib import Path
import tempfile
import unittest

from job_summary import bundle_section, test_section


class JobSummaryTest(unittest.TestCase):
    def test_counts_junit_suites_without_double_counting_root(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "results.xml"
            report.write_text(
                '<testsuites tests="9"><testsuite tests="4" failures="1" '
                'errors="0" skipped="1"/><testsuite tests="5" failures="0" '
                'errors="1" skipped="0"/></testsuites>',
                encoding="utf-8",
            )
            self.assertIn("6 passed, 1 failed, 1 errors, 1 skipped (9 total)",
                        test_section("failure", [report]))

    def test_success_without_report_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "no test report"):
            test_section("success", [])

    def test_skipped_step_is_not_reported_as_zero_failures(self):
        self.assertIn("not run", test_section("skipped", []))

    def test_bundle_uses_actual_values_and_shows_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            metrics = Path(directory) / "metrics.json"
            metrics.write_text(json.dumps([
                {"label": "Entry + static dependencies (gzip)", "bytes": 120000, "limit": 140000, "passed": True},
                {"label": "Cold route (gzip)", "bytes": 180000, "limit": 175000, "passed": False},
                {"label": "Chunk main (raw)", "bytes": 190000, "limit": 230000, "passed": True},
            ]), encoding="utf-8")
            section = "\n".join(bundle_section("failure", metrics))
            self.assertIn("180.00 kB | 175.00 kB | fail", section)

    def test_success_without_bundle_metrics_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "no bundle metrics"):
            bundle_section("success", Path("missing-metrics.json"))


if __name__ == "__main__":
    unittest.main()
