"""Contract tests for the Tier-0 published-figure propagation analysis."""

from __future__ import annotations

import math
import unittest

from src.apex_propagation import (
    APEX_CONFUSION,
    APEX_MEAN_CRITERIA,
    APEX_MODELS,
    APEX_N_TASKS,
    JudgeErrorRates,
    bootstrap_rates,
    diagnose_fast_lane_gap,
    prob_all_events,
    prob_no_event,
    prob_true_fail_promoted,
    prob_true_pass_destroyed,
    partial_identification_bounds,
    partial_joint_probability,
    propagate_model,
    reconstruct_k_distribution,
    run_analysis,
)


class TestPublishedConstants(unittest.TestCase):
    def test_confusion_matches_paper_total(self):
        self.assertEqual(sum(APEX_CONFUSION.values()), 747)

    def test_rates_match_paper_reported_summary(self):
        r = JudgeErrorRates.from_confusion(APEX_CONFUSION)
        # Paper Section 4.2 states FNR 1.9% and FPR 1.3%.
        self.assertAlmostEqual(r.fnr, 0.019, places=3)
        self.assertAlmostEqual(r.fpr, 0.013, places=3)
        # And accuracy 98.5%.
        acc = (APEX_CONFUSION["true_met_graded_met"]
               + APEX_CONFUSION["true_failed_graded_failed"]) / 747
        self.assertAlmostEqual(acc, 0.985, places=3)

    def test_model_table_is_ordered_and_complete(self):
        self.assertEqual(len(APEX_MODELS), 8)  # paper tests eight agents
        scores = [m[1] for m in APEX_MODELS]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for _, p, lo, hi, zero, partial in APEX_MODELS:
            self.assertLessEqual(lo, p)
            self.assertLessEqual(p, hi)
            # Table 5 rows sum to 100 across Pass/Timeout/Zero/Partial. Timeout is
            # omitted here, and is 0.0 for Grok 4, so the remainder may reach exactly 100.
            self.assertLessEqual(p + zero + partial, 100.0 + 1e-9)


class TestErrorModel(unittest.TestCase):
    def test_rho_zero_reduces_to_binomial(self):
        for k in range(1, 11):
            self.assertAlmostEqual(prob_no_event(k, 0.02, 0.0), 0.98 ** k, places=12)
            self.assertAlmostEqual(prob_all_events(k, 0.02, 0.0), 0.02 ** k, places=12)

    def test_beta_binomial_limits_are_consistent(self):
        # As rho -> 0 the correlated form must converge to the independent one.
        for rho in (0.05, 0.01, 0.001):
            self.assertAlmostEqual(prob_no_event(5, 0.03, rho), 0.97 ** 5, delta=0.02)

    def test_correlation_protects_passes_and_promotes_failures(self):
        rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)
        # Clustering means a task takes several errors at once or none: fewer
        # true passes are destroyed, but more all-failed tasks slip through.
        self.assertLess(prob_true_pass_destroyed(8, rates, 0.25),
                        prob_true_pass_destroyed(8, rates, 0.0))
        self.assertGreater(prob_true_fail_promoted(3, rates, 0.25),
                           prob_true_fail_promoted(3, rates, 0.0))

    def test_amplification_is_monotone_in_k(self):
        rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)
        vals = [prob_true_pass_destroyed(k, rates, 0.0) for k in range(1, 11)]
        self.assertEqual(vals, sorted(vals))
        self.assertGreater(vals[-1], 4 * rates.fnr)  # genuine amplification, not a rounding effect

    def test_single_criterion_task_equals_raw_rates(self):
        rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)
        self.assertAlmostEqual(prob_true_pass_destroyed(1, rates, 0.0), rates.fnr, places=12)
        self.assertAlmostEqual(prob_true_fail_promoted(1, rates, 0.0), rates.fpr, places=12)


class TestKDistribution(unittest.TestCase):
    def test_reconstruction_reproduces_every_published_pin(self):
        d = reconstruct_k_distribution()
        self.assertAlmostEqual(sum(d.values()), 1.0, places=10)
        self.assertAlmostEqual(sum(k * p for k, p in d.items()), APEX_MEAN_CRITERIA, places=6)
        self.assertAlmostEqual(d[1] * APEX_N_TASKS, 92, places=6)
        self.assertAlmostEqual(d[2] * APEX_N_TASKS, 79, places=6)
        self.assertTrue(all(1 <= k <= 10 for k in d))
        self.assertTrue(all(p >= 0 for p in d.values()))


class TestPropagation(unittest.TestCase):
    def setUp(self):
        self.rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)
        self.k = reconstruct_k_distribution()

    def test_old_central_scenario_is_upward_but_is_not_the_identified_result(self):
        for name, p, lo, hi, zero, partial in APEX_MODELS:
            out = propagate_model(name, p, (lo, hi), zero, partial, self.rates, self.k)
            self.assertGreater(out.true_pass, out.observed_pass, name)

    def test_frechet_couplings_bound_independence(self):
        lo = partial_joint_probability(0.91, 0.08, "frechet_lower")
        mid = partial_joint_probability(0.91, 0.08, "independent")
        hi = partial_joint_probability(0.91, 0.08, "frechet_upper")
        self.assertLessEqual(lo, mid)
        self.assertLessEqual(mid, hi)

    def test_partial_identification_scans_all_requested_axes(self):
        res = partial_identification_bounds(rho_grid=(0.0, 0.0348, 0.25))
        self.assertEqual(
            res["arm_couplings"], ["frechet_lower", "independent", "frechet_upper"]
        )
        self.assertEqual(res["outcome_conditioned_support"]["pass_k"], [1, 10])
        self.assertEqual(res["outcome_conditioned_support"]["partial_failed_count"], "1..k-1")
        self.assertIn("lower", res["rate_scenarios"]["fnr"])
        self.assertFalse(res["identified_claims"]["unique_rho_threshold"])
        for row in res["models"]:
            self.assertLessEqual(row["lower"]["corrected_pass1"], row["upper"]["corrected_pass1"])

    def test_bias_scales_with_score(self):
        outs = [propagate_model(n, p, (lo, hi), z, pa, self.rates, self.k)
                for n, p, lo, hi, z, pa in APEX_MODELS]
        top, bottom = outs[0], outs[-1]
        self.assertGreater(top.net_bias_pp, 4 * bottom.net_bias_pp)

    def test_upper_bound_assumption_gives_more_false_passes(self):
        n, p, lo, hi, z, pa = APEX_MODELS[0]
        one = propagate_model(n, p, (lo, hi), z, pa, self.rates, self.k, partial_f="one")
        uni = propagate_model(n, p, (lo, hi), z, pa, self.rates, self.k, partial_f="uniform")
        self.assertGreater(one.false_pass_pp, uni.false_pass_pp)

    def test_zero_error_judge_is_a_fixed_point(self):
        perfect = JudgeErrorRates(fnr=0.0, fpr=0.0)
        n, p, lo, hi, z, pa = APEX_MODELS[0]
        out = propagate_model(n, p, (lo, hi), z, pa, perfect, self.k)
        self.assertAlmostEqual(out.true_pass, p, places=10)
        self.assertAlmostEqual(out.net_bias_pp, 0.0, places=10)

    def test_bootstrap_preserves_row_totals(self):
        draws = bootstrap_rates(APEX_CONFUSION, 500, seed=1)
        self.assertEqual(len(draws), 500)
        for d in draws:
            self.assertTrue(0.0 <= d.fnr <= 1.0)
            self.assertTrue(0.0 <= d.fpr <= 1.0)
        mean_fnr = sum(d.fnr for d in draws) / len(draws)
        self.assertAlmostEqual(mean_fnr, self.rates.fnr, delta=0.004)


class TestGateDiagnosis(unittest.TestCase):
    def test_matched_sample_is_not_flagged(self):
        # A sample that performs exactly at the published rate must not fire the gate.
        cats = {
            "logic": {"tp": 86, "fn": 14, "tn": 86, "fp": 14},
            "facts": {"tp": 91, "fn": 9, "tn": 91, "fp": 9},
        }
        out = diagnose_fast_lane_gap(cats, {"logic": 86.4, "facts": 91.0},
                                     n_boot=20_000, seed=7)
        self.assertGreater(out["p_value_one_sided"], 0.05)
        self.assertAlmostEqual(out["gap_pp"], 0.0, delta=1.5)

    def test_perfect_sample_is_flagged(self):
        cats = {
            "logic": {"tp": 40, "fn": 0, "tn": 40, "fp": 0},
            "facts": {"tp": 40, "fn": 0, "tn": 40, "fp": 0},
        }
        out = diagnose_fast_lane_gap(cats, {"logic": 86.4, "facts": 91.0},
                                     n_boot=20_000, seed=7)
        self.assertLess(out["p_value_one_sided"], 0.05)
        self.assertIn("diagnose", out["interpretation"])


class TestEndToEnd(unittest.TestCase):
    def test_analysis_runs_and_is_internally_consistent(self):
        res = run_analysis(rho_grid=(0.0, 0.25), n_boot=2000, seed=3)
        rows = res["models"]["rho=0.0|partial_f=uniform"]
        self.assertEqual(len(rows), len(APEX_MODELS))
        for r in rows:
            lo, hi = r["judge_ci"]
            self.assertLessEqual(lo, r["corrected_pass1"])
            self.assertLessEqual(r["corrected_pass1"], hi)
        ct = res["caution_threshold"]
        # This remains reproducible as an explicitly labelled central scenario.
        self.assertTrue(ct["scenario_only"])
        self.assertGreater(ct["median_level_bias_pp"], ct["median_pairwise_gap_shift_pp"])
        self.assertIn("partial_identification", res)
        self.assertFalse(res["partial_identification"]["identified_claims"]["unique_rho_threshold"])


if __name__ == "__main__":
    unittest.main()
