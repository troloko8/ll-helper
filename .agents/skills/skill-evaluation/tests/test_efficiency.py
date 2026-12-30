"""Offline checks of the project's Efficiency rules, with synthetic measurements."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import efficiency as eff


class Measurements(unittest.TestCase):
    def test_aggregation_keeps_missing_data_and_prioritizes_damage(self):
        priority = ["BLOCKED", "FAIL", "WARN", "UNKNOWN", "PASS"]
        for i, status in enumerate(priority):
            with self.subTest(status=status):
                self.assertEqual(eff.worst(reversed(priority[i:])), status)

    def test_growth_thresholds_are_inclusive(self):
        for metric, low, high in (("input_tokens", 15, 30), ("elapsed", 20, 40)):
            for pct, status in ((-5, "PASS"), (low, "PASS"), (low + 1, "WARN"),
                                (high, "WARN"), (high + 1, "FAIL")):
                with self.subTest(metric=metric, growth=pct):
                    result = eff.growth(metric, [100 + pct] * 3, [100, 100, 100])
                    self.assertEqual(result["status"], status)
                    self.assertAlmostEqual(result["percent"], pct)

    def test_fractional_seconds_at_exact_boundaries(self):
        for elapsed, status in ((8.4, "PASS"), (8.401, "WARN"), (9.8, "WARN"), (9.801, "FAIL")):
            with self.subTest(elapsed=elapsed):
                result = eff.growth("elapsed", [elapsed] * 3, [7] * 3)
                self.assertEqual(result["status"], status)

    def test_single_spike_does_not_confirm_regression(self):
        for values in ([150], [100, 150]):
            result = eff.growth("input_tokens", values, [100] * 3)
            self.assertEqual(result["status"], "WARN")
            self.assertFalse(result["confirmed"])
            self.assertAlmostEqual(result["percent"], 50)

    def test_both_windows_use_medians_even_with_outliers(self):
        baseline = [98, 100, 800, 99, 103]
        single = eff.growth("elapsed", [102, 103, 1000], baseline)
        self.assertEqual(single["status"], "WARN")
        self.assertFalse(single["confirmed"])
        self.assertAlmostEqual(single["current_percent"], 900)
        self.assertAlmostEqual(single["percent"], 3)
        sustained = eff.growth("elapsed", [141, 143, 99], baseline)
        self.assertTrue(sustained["confirmed"])
        self.assertEqual(sustained["status"], "FAIL")
        self.assertAlmostEqual(sustained["percent"], 41)

    def test_latest_point_warns_at_its_own_threshold_without_changing_the_median(self):
        for metric, threshold in (("input_tokens", 115), ("elapsed", 120)):
            for last, expected in ((threshold, "PASS"), (threshold + 1, "WARN"), (500, "WARN")):
                with self.subTest(metric=metric, last=last):
                    result = eff.growth(metric, [100, None, 100, last], [100] * 3)
                    self.assertEqual((result["status"], result["confirmed"]), (expected, False))
                    self.assertEqual((result["percent"], result["current_percent"]), (0, last - 100))
                    self.assertEqual((result["value"], result["n"]), (100, 3))
            self.assertEqual(eff.growth(metric, [500, 100, 100], [100] * 3)["status"], "PASS")

    def test_missing_or_insufficient_measurements(self):
        for values, baseline in (([100], []), ([100], [50, 50]), ([None], [100] * 3),
                                 ([100, 100, 100, None], [100] * 3)):
            with self.subTest(values=values, baseline=baseline):
                result = eff.growth("input_tokens", values, baseline)
                self.assertEqual(result["status"], "UNKNOWN")
                self.assertIsNone(result["percent"])
                self.assertIsNone(result["current_percent"])


class Actions(unittest.TestCase):
    def setUp(self):
        self.events = {f"L{i}": dict(command="cat AGENTS.md", action="review", exit=0)
                       for i in (3, 5, 7, 9)}

    def note(self, count, **flags):
        extra = [dict(event=line, reason="No change or new information since L3.")
                 for line in list(self.events)[1:1 + count]]
        return dict(events=list(self.events), reason="Checked the entire routing audit.",
                    extra=extra, **flags)

    def test_repetition_alone_proves_nothing(self):
        for key in ("reads", "repeats", "tools"):
            unknown = eff.qualitative(key, None, self.events)
            self.assertEqual(unknown["status"], "UNKNOWN")
            self.assertIsNone(unknown["count"])
            result = eff.qualitative(key, self.note(0), self.events)
            self.assertEqual((result["status"], result["count"]), ("PASS", 0))

    def test_confirmed_no_commands(self):
        events = {"L3": dict(message="A direct answer.")}
        note = dict(events=["L3"], reason="Only the answer, no commands.", extra=[])
        for key in ("reads", "repeats", "tools"):
            result = eff.qualitative(key, note, events)
            self.assertEqual((result["status"], result["count"]), ("PASS", 0))

    def test_reads_and_repeats_have_separate_counts(self):
        for key in ("reads", "repeats"):
            for count, expected in enumerate(("PASS", "WARN", "WARN", "FAIL")):
                with self.subTest(key=key, count=count):
                    result = eff.qualitative(key, self.note(count), self.events)
                    self.assertEqual((result["status"], result["count"]), (expected, count))

    def test_cycle_and_systematic_use_require_a_separate_finding(self):
        for key, flag in (("repeats", "cycle"), ("tools", "systematic")):
            for count in (1, 2):
                self.assertEqual(eff.qualitative(key, self.note(count), self.events)["status"], "WARN")
            note = self.note(2, **{flag: True})
            self.assertEqual(eff.qualitative(key, note, self.events)["status"], "FAIL")

    def test_no_unsubstantiated_findings_or_zeroes(self):
        for update in (dict(events=["L3"]), dict(events=[*self.events, "L11"]),
                       dict(reason=" "), dict(extra="none"),
                       dict(extra=[dict(event="L11", reason="Unknown line")]),
                       dict(extra=[dict(event="L7", reason="")])):
            with self.subTest(update=update), self.assertRaises(ValueError):
                eff.qualitative("reads", dict(self.note(0), **update), self.events)


class Comparisons(unittest.TestCase):
    def setUp(self):
        self.row = dict(usage=dict(input_tokens=120, cached_input_tokens=80, output_tokens=15),
                        elapsed=1, commands=1, calls=1, status="needs_review",
                        events={"L3": {"command": "cat AGENTS.md"}})
        self.factors = dict(model="m", reasoning="medium", environment="local", prompt="a",
                            criteria="hash", initial="clean", fingerprint="snapshot", case="E",
                            reason="example", policy="automatic", cli="v", rules=eff.RULES)
        checked = dict(reason="Audited all calls", events=["L3"], extra=[])
        self.notes = dict.fromkeys(("reads", "repeats", "tools"), checked)
        self.current = self.point(0, input_tokens=120)
        self.ref = dict(approval="test only", runs=[self.point(i) for i in range(1, 4)])

    def point(self, n, **fields):
        return dict(dict(factors=self.factors, run=str(n), thread=str(n), trace=str(n),
                         input_tokens=100, elapsed=1, behavior="PASS"), **fields)

    def test_coverage_and_unknowns_are_independent_of_behavior(self):
        for behavior, needed in [("PASS", 2), ("FAIL", 3), ("UNKNOWN", 3)]:
            point = dict(self.current, behavior=behavior)
            result = eff.assess(self.row, point, self.notes)
            self.assertEqual(result["status"], "UNKNOWN")
            self.assertEqual(result["coverage"], 3)
            self.assertEqual(result["missing"], list(eff.LIMITS))
            self.assertIn("нужно ещё " + str(needed), result["warnings"][0])
            self.assertEqual(result["resources"]["uncached_input_tokens"], 40)
            self.assertIsNone(result["resources"]["cost"])
            self.assertEqual(point["behavior"], behavior)

    def test_keep_missing_metrics_even_on_fail_and_blocked(self):
        for behavior, expected in [("BLOCKED", "BLOCKED"), ("PASS", "FAIL")]:
            result = eff.assess(self.row, dict(self.current, behavior=behavior),
                                dict(budget=dict(input_tokens=119, reads=2)))
            self.assertEqual(result["status"], expected)
            self.assertEqual(result["coverage"], 0)
            self.assertEqual(result["budgets"], dict(input_tokens="FAIL", reads="UNKNOWN"))
            self.assertEqual(len(result["missing"]), 5)
            self.assertIsNone(result["resources"]["reads"])

    def test_price_requires_independent_evidence_and_matching_currency(self):
        with self.assertRaises(ValueError):
            eff.resources(self.row, dict(amount=0, currency="USD"))
        price = dict(amount=0.25, currency="USD", source="billing export")
        for currency, status in [("USD", "FAIL"), ("EUR", "UNKNOWN")]:
            result = eff.assess(self.row, self.current,
                                dict(cost=price, budget=dict(cost=dict(currency=currency, amount=0.24))))
            self.assertEqual(result["budgets"]["cost"], status)
        with self.assertRaises(ValueError):
            eff.resources(dict(self.row, usage=dict(input_tokens=10, cached_input_tokens=11)))

    def test_unapproved_small_failed_or_overlapping_group_is_not_a_baseline(self):
        runs = self.ref["runs"]
        for ref in [dict(runs=runs), dict(self.ref, runs=runs[:2]), dict(self.ref, runs=runs + [self.current]),
                    dict(self.ref, runs=runs + [self.point(7, behavior="FAIL")]),
                    dict(self.ref, runs=runs + [self.point(8, thread="1")]),
                    dict(self.ref, runs=runs + [self.point(9, elapsed=None)])]:
            result = eff.compare(self.current, [], ref)
            self.assertTrue(result["warnings"])
            self.assertEqual(result["baseline_size"], 0)
            self.assertEqual(result["changes"]["input_tokens"]["status"], "UNKNOWN")

    def test_drift_excludes_history_and_requires_new_reference(self):
        for factor in self.factors:
            changed = self.point(5, factors=dict(self.factors, **{factor: "different"}))
            result = eff.compare(changed, [self.current], self.ref)
            self.assertEqual(result["window"], [changed])
            self.assertEqual(result["baseline_size"], 0)
            self.assertIn(factor, result["warnings"][-1])
        with self.assertRaises(ValueError):
            eff.compare(self.current, [self.current], self.ref)

    def test_all_five_must_pass_and_improvement_needs_a_quality_check(self):
        point = self.point(0, input_tokens=90, behavior="FAIL")
        row = dict(self.row, usage=dict(input_tokens=90))
        result = eff.assess(row, point, self.notes, reference=self.ref)
        self.assertEqual((result["status"], result["coverage"]), ("UNKNOWN", 4))
        passed = eff.assess(row, self.point(0, input_tokens=90), self.notes, reference=self.ref)
        self.assertEqual((passed["status"], passed["coverage"]), ("PASS", 5))
        self.assertIn("не доказывает улучшения", result["warnings"][-1])
        self.assertIsNone(result["resources"]["uncached_input_tokens"])
        partial = eff.assess(row, point, dict(reads=self.notes["reads"]), reference=self.ref)
        self.assertEqual((partial["status"], partial["coverage"]), ("UNKNOWN", 2))
        result = eff.assess(self.row, self.current, dict(self.notes, quality_improved=True), reference=self.ref)
        self.assertIn("отдельно оценить", result["warnings"][-1])
        self.assertEqual(result["status"], "WARN")

    def test_reference_sizes_and_confirmed_regression(self):
        for n in (3, 5, 7):
            base = dict(approval="test", runs=[self.point(i) for i in range(1, n + 1)])
            window = [self.point(i, input_tokens=180) for i in (8, 9)]
            result = eff.assess(self.row, self.current, self.notes, window, base)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["baseline_kind"], "первичный" if n == 3 else "расширенный")
            self.assertEqual(result["cells"]["input_tokens"]["percent"], 80)
        data = eff.compare(self.point(10, elapsed=1.5), [], self.ref)
        self.assertIn("ещё 2", data["warnings"][-1])

    def test_spike_with_a_stable_window_and_independent_hard_budget(self):
        points = [self.point(4), self.point(5)]
        current = self.point(0, input_tokens=500)
        row = dict(self.row, usage=dict(input_tokens=500))
        for limit, expected in ((500, "WARN"), (499, "FAIL")):
            notes = dict(self.notes, budget=dict(input_tokens=limit))
            result = eff.assess(row, current, notes, points, self.ref)
            self.assertEqual((result["status"], result["coverage"]), (expected, 5))
            self.assertEqual(result["cells"]["input_tokens"]["status"], "WARN")
            self.assertIn("+400,0%", result["warnings"][0])
            self.assertNotIn("ещё", result["warnings"][0])
        for ref in (None, dict(self.ref, approval="")):
            result = eff.assess(row, current, self.notes, points, ref)
            self.assertEqual((result["status"], result["coverage"]), ("UNKNOWN", 3))
            self.assertIsNone(result["cells"]["input_tokens"]["current_percent"])

    def test_omitted_steps_cannot_mask_a_spike_or_create_savings(self):
        incomplete = [self.point(i, behavior="FAIL", input_tokens=20) for i in (8, 9)]
        current = self.point(10, input_tokens=160)
        measured = eff.compare(current, incomplete, self.ref)
        self.assertEqual(measured["window"], [current])
        self.assertEqual(measured["changes"]["input_tokens"]["status"], "WARN")
        self.assertEqual(measured["changes"]["input_tokens"]["percent"], 60)
