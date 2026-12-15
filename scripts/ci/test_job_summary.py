import json
from pathlib import Path
import tempfile
import unittest

from job_summary import bundle_section, render, run_context, test_section


class JobSummaryTest(unittest.TestCase):
    def test_counts_junit_suites_without_double_counting_root(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "results.xml"
            cases = (
                '<testcase name="one"><failure type="AssertionError"/></testcase>'
                '<testcase name="two"><skipped/></testcase>'
                '<testcase name="three"/><testcase name="four"/>'
                '<testcase name="five"><error type="RuntimeError"/></testcase>'
                '<testcase name="six"/><testcase name="seven"/>'
                '<testcase name="eight"/><testcase name="nine"/>'
            )
            report.write_text(
                '<testsuites tests="9"><testsuite tests="4" failures="1" '
                'errors="0" skipped="1">' + cases[:cases.index('<testcase name="five"')] +
                '</testsuite><testsuite tests="5" failures="0" '
                'errors="1" skipped="0">' + cases[cases.index('<testcase name="five"'):] +
                '</testsuite></testsuites>',
                encoding="utf-8",
            )
            self.assertIn("6 passed, 1 failed, 1 errors, 1 skipped (9 total)",
                        test_section("failure", [report]))

    def test_success_without_report_fails_closed(self):
        errors = []
        section = test_section("success", [], errors)
        self.assertIn("report unavailable", section)
        self.assertNotIn("0 failed", section)
        self.assertEqual(len(errors), 1)

    def test_skipped_step_is_not_reported_as_zero_failures(self):
        self.assertIn("not run", test_section("skipped", []))

    def test_vitest_failure_lists_test_and_short_redacted_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "ci-vitest.xml"
            report.write_text(
                '<testsuites><testsuite tests="2" failures="1" errors="0" skipped="0">'
                '<testcase classname="src/shared/lib/test/ci-summary-failure-probe.test.ts" name="renders result">'
                '<failure type="AssertionError" '
                'message="expected &apos;private-value&apos; to be &apos;ok&apos;&#10;at source.ts:8">'
                'full stack trace with private-value</failure></testcase>'
                '<testcase classname="src/shared/lib/test/ci-summary-failure-probe.test.ts" name="other test"/>'
                '</testsuite></testsuites>',
                encoding="utf-8",
            )
            section = test_section("failure", [report])
            self.assertIn("1 passed, 1 failed, 0 errors, 0 skipped (2 total)", section)
            self.assertIn("`src/shared/lib/test/ci-summary-failure-probe.test.ts > renders result`", section)
            self.assertIn("`AssertionError: expected [value] to be [value]`", section)
            self.assertNotIn("private-value", section)
            self.assertNotIn("full stack trace", section)

    def test_surefire_failure_and_error_list_each_test_without_secret(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "TEST-ExampleTest.xml"
            report.write_text(
                '<testsuite tests="2" failures="1" errors="1" skipped="0">'
                '<testcase classname="com.example.ExampleTest" '
                'name="toPublicListResponse_shouldMapLanguagesAndOwner_whenProjectionIsValid">'
                '<failure type="java.lang.AssertionError" '
                'message="&#10;[Invalid input]&#10;Expecting actual: secret">stack</failure>'
                '</testcase>'
                '<testcase classname="com.example.ExampleTest" name="shouldHandleException">'
                '<error type="java.lang.IllegalStateException" '
                'message="token=abc123 password=hunter2">stack</error>'
                '</testcase></testsuite>',
                encoding="utf-8",
            )
            section = test_section("failure", [report])
            self.assertIn("0 passed, 1 failed, 1 errors, 0 skipped (2 total)", section)
            self.assertIn(
                "`com.example.ExampleTest > toPublicListResponse_shouldMapLanguagesAndOwner_whenProjectionIsValid`",
                section,
            )
            self.assertIn("Invalid input", section)
            self.assertIn("`com.example.ExampleTest > shouldHandleException`", section)
            self.assertIn("token=[redacted] password=[redacted]", section)
            self.assertNotIn("abc123", section)
            self.assertNotIn("hunter2", section)
            self.assertNotIn("Expecting actual", section)

    def test_report_without_testcases_keeps_totals_and_explains_missing_details(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "results.xml"
            report.write_text(
                '<testsuite tests="1" failures="1" errors="0" skipped="0"/>',
                encoding="utf-8",
            )
            section = test_section("failure", [report])
            self.assertIn("report unavailable", section)
            self.assertIn("counters disagree", section)

    def test_corrupt_report_is_unavailable_and_flags_success_as_error(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "broken.xml"
            report.write_text("<testsuite", encoding="utf-8")
            errors = []
            section = test_section("success", [report], errors)
            self.assertIn("report unavailable", section)
            self.assertIn("ParseError", section)
            self.assertEqual(len(errors), 1)

    def test_zero_tests_and_counter_mismatch_cannot_claim_success(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "results.xml"
            errors = []
            report.write_text('<testsuite tests="0" failures="0" errors="0" skipped="0"/>')
            self.assertIn("report unavailable", test_section("success", [report], errors))
            report.write_text(
                '<testsuite tests="2" failures="0" errors="0" skipped="0">'
                '<testcase name="only-one"/></testsuite>'
            )
            self.assertIn("counters disagree", test_section("success", [report], errors))
            report.write_text(
                '<testsuite tests="1" failures="1" errors="0" skipped="0">'
                '<testcase name="missing-failure-node"/></testsuite>'
            )
            self.assertIn("counters disagree", test_section("success", [report], errors))
            self.assertEqual(len(errors), 3)

    def test_failure_list_is_capped_and_names_are_markdown_data(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "results.xml"
            cases = "".join(
                f'<testcase classname="Example" name="case{i}`&lt;script&gt;">'
                '<failure type="AssertionError" message="expected &apos;secret&apos; to be &apos;value&apos;"/>'
                '</testcase>' for i in range(7)
            )
            report.write_text(
                f'<testsuite tests="7" failures="7" errors="0" skipped="0">{cases}</testsuite>',
                encoding="utf-8",
            )
            section = test_section("failure", [report])
            self.assertEqual(section.count("— `AssertionError"), 5)
            self.assertIn("and 2 more", section)
            self.assertNotIn("secret", section)
            self.assertNotIn("`<script>", section)

    def test_run_context_and_skipped_steps_name_blocker(self):
        with tempfile.TemporaryDirectory() as directory:
            env = {
                "GITHUB_SERVER_URL": "https://github.com",
                "GITHUB_REPOSITORY": "owner/repo",
                "GITHUB_RUN_ID": "123",
                "GITHUB_RUN_ATTEMPT": "2",
                "GITHUB_SHA": "a" * 40,
                "GITHUB_REF_NAME": "codex/summary",
                "INSTALL_OUTCOME": "success",
                "RENDERER_OUTCOME": "success",
                "FORMAT_OUTCOME": "success",
                "LINT_OUTCOME": "success",
                "TEST_OUTCOME": "failure",
                "BUNDLE_CHECK_OUTCOME": "skipped",
                "BUILD_OUTCOME": "skipped",
            }
            section = render("frontend", Path(directory), env)
            self.assertIn("/actions/runs/123?attempt=2", section)
            self.assertIn("/commit/" + "a" * 40, section)
            self.assertIn("Bundle checker tests: **not run** (after Frontend tests failed)", section)
            self.assertIn("Bundle budgets: **not run** (after Frontend tests failed)", section)
            self.assertIn("Tests: **report unavailable**", section)

    def test_job_links_identify_each_job_and_rerun(self):
        with tempfile.TemporaryDirectory() as directory:
            env = {
                "GITHUB_SERVER_URL": "https://github.com",
                "GITHUB_REPOSITORY": "owner/repo",
                "GITHUB_RUN_ID": "123",
                "GITHUB_RUN_ATTEMPT": "2",
                "GITHUB_SHA": "a" * 40,
            }
            for kind, job_id in (("frontend", "456"), ("backend", "789")):
                with self.subTest(kind=kind):
                    section = render(kind, Path(directory), {**env, "CI_CHECK_RUN_ID": job_id})
                    self.assertIn(f"[Job log](https://github.com/owner/repo/actions/runs/123/job/{job_id})", section)
                    self.assertIn("/actions/runs/123?attempt=2", section)
                    self.assertNotIn("source-job link", section)
                    self.assertNotIn("Direct job link unavailable", section)

    def test_missing_or_invalid_job_id_falls_back_without_a_broken_link(self):
        env = {
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_REPOSITORY": "owner/repo",
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": "a" * 40,
        }
        for job_id in ("", "0", "-1", "12/path", "12) [bad](https://example.com)", "１２"):
            with self.subTest(job_id=job_id):
                section = run_context({**env, "CI_CHECK_RUN_ID": job_id})
                self.assertIn("Direct job link unavailable; select the job", section)
                self.assertIn("/actions/runs/123?attempt=1", section)
                self.assertNotIn("[Job log]", section)
                self.assertNotIn("example.com", section)
        self.assertEqual(
            run_context({"CI_CHECK_RUN_ID": "456"}),
            "Evidence: local run; no GitHub run or commit link.",
        )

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
        errors = []
        section = bundle_section("success", Path("missing-metrics.json"), errors)
        self.assertIn("report unavailable", section[0])
        self.assertEqual(len(errors), 1)

    def test_invalid_bundle_metrics_are_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            metrics = Path(directory) / "metrics.json"
            errors = []
            metrics.write_text("{not json}", encoding="utf-8")
            self.assertIn("report unavailable", bundle_section("success", metrics, errors)[0])
            metrics.write_text('[{"label":"Entry + static dependencies", "bytes":"secret", "limit":140000, "passed":true}]', encoding="utf-8")
            self.assertIn("report unavailable", bundle_section("success", metrics, errors)[0])
            self.assertEqual(len(errors), 2)


if __name__ == "__main__":
    unittest.main()
