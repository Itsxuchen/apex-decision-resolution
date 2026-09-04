"""Contract tests for the criterion-to-task predict-then-check."""

from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from src.predict_then_check import (
    ErrorModel,
    TaskStructure,
    _prob_all,
    _prob_none,
    fit_error_model,
    load_deepresearch,
    observe_task_level,
    predict_task_level,
    run_check,
    simulate_judge,
    split_half_check,
)

RAW = Path("data/raw/ruverbench")


def toy(n_met, n_failed) -> TaskStructure:
    n_met, n_failed = np.array(n_met), np.array(n_failed)
    return TaskStructure(
        task_ids=[f"t{i}" for i in range(len(n_met))],
        n_met=n_met, n_failed=n_failed,
        categories=[["facts"] * (m + f) for m, f in zip(n_met, n_failed)],
    )


class TestProbabilities(unittest.TestCase):
    def test_independent_branch_is_exact(self):
        for k in range(1, 11):
            self.assertAlmostEqual(_prob_none(k, 0.09, 0.0), 0.91 ** k, places=12)
            self.assertAlmostEqual(_prob_all(k, 0.09, 0.0), 0.09 ** k, places=12)

    def test_correlated_branch_converges_to_independent(self):
        for rho in (1e-3, 1e-4, 1e-5):
            self.assertAlmostEqual(_prob_none(6, 0.09, rho), 0.91 ** 6, delta=0.02)

    def test_zero_criteria_is_certain(self):
        self.assertEqual(_prob_none(0, 0.5, 0.3), 1.0)
        self.assertEqual(_prob_all(0, 0.5, 0.3), 1.0)

    def test_clustering_protects_passes_and_promotes_failures(self):
        self.assertLess(_prob_none(8, 0.09, 0.0), _prob_none(8, 0.09, 0.25))
        self.assertLess(_prob_all(3, 0.09, 0.0), _prob_all(3, 0.09, 0.25))


class TestPrediction(unittest.TestCase):
    def test_perfect_judge_predicts_no_disagreement(self):
        ts = toy([3, 2, 5, 0], [0, 1, 2, 4])
        p = predict_task_level(ts, ErrorModel(fnr=0.0, fpr=0.0, rho=0.0))
        self.assertAlmostEqual(p["predicted_disagreement_rate"], 0.0, places=12)
        self.assertAlmostEqual(p["predicted_pass_rate"], p["gold_pass_rate"], places=12)
        self.assertAlmostEqual(p["predicted_pass_rate_bias_pp"], 0.0, places=10)

    def test_gold_pass_requires_every_criterion(self):
        ts = toy([3, 2, 5, 0], [0, 1, 2, 4])
        self.assertEqual(list(ts.gold_pass), [True, False, False, False])

    def test_single_criterion_task_reduces_to_the_raw_rate(self):
        # One met criterion: destroyed exactly at the FNR.
        p = predict_task_level(toy([1], [0]), ErrorModel(fnr=0.09, fpr=0.02, rho=0.0))
        self.assertAlmostEqual(p["predicted_disagreement_rate"], 0.09, places=12)
        # One failed criterion: promoted exactly at the FPR.
        q = predict_task_level(toy([0], [1]), ErrorModel(fnr=0.09, fpr=0.02, rho=0.0))
        self.assertAlmostEqual(q["predicted_disagreement_rate"], 0.02, places=12)

    def test_false_pass_decays_geometrically_in_failed_criteria(self):
        m = ErrorModel(fnr=0.09, fpr=0.02, rho=0.0)
        rates = [predict_task_level(toy([0], [f]), m)["predicted_false_pass_rate"]
                 for f in (1, 2, 3)]
        self.assertAlmostEqual(rates[0], 0.02, places=12)
        self.assertAlmostEqual(rates[1], 0.02 ** 2, places=12)
        self.assertAlmostEqual(rates[2], 0.02 ** 3, places=12)

    def test_no_errors_means_no_disagreement(self):
        ts = toy([3, 2, 5], [0, 1, 2])
        obs = observe_task_level(ts, np.zeros(3, int), np.zeros(3, int))
        self.assertAlmostEqual(obs["observed_disagreement_rate"], 0.0, places=12)
        self.assertAlmostEqual(obs["observed_pass_rate"], obs["gold_pass_rate"], places=12)

    def test_every_failed_criterion_flipped_makes_every_task_pass(self):
        # The only way a gold-fail task is promoted: a false positive on all of them.
        ts = toy([3, 2, 5], [0, 1, 2])
        obs = observe_task_level(ts, np.zeros(3, int), ts.n_failed.copy())
        self.assertAlmostEqual(obs["observed_pass_rate"], 1.0, places=12)
        self.assertAlmostEqual(obs["observed_false_pass_rate"], 2 / 3, places=12)


class TestSimulation(unittest.TestCase):
    def test_error_counts_never_exceed_the_arm_size(self):
        ts = toy([3, 2, 5, 0], [0, 1, 2, 4])
        rng = np.random.default_rng(0)
        for rho in (0.0, 0.25):
            fn, fp = simulate_judge(ts, 0.2, 0.2, rho, rng)
            self.assertTrue((fn <= ts.n_met).all())
            self.assertTrue((fp <= ts.n_failed).all())
            self.assertTrue((fn >= 0).all() and (fp >= 0).all())

    def test_simulated_marginal_rates_match_the_targets(self):
        ts = toy([6] * 3000, [6] * 3000)
        rng = np.random.default_rng(1)
        for rho in (0.0, 0.25):
            fn, fp = simulate_judge(ts, 0.15, 0.10, rho, rng)
            self.assertAlmostEqual(fn.sum() / ts.n_met.sum(), 0.15, delta=0.02)
            self.assertAlmostEqual(fp.sum() / ts.n_failed.sum(), 0.10, delta=0.02)

    def test_fit_recovers_the_generating_parameters(self):
        ts = toy([5] * 4000, [5] * 4000)
        rng = np.random.default_rng(2)
        fn, fp = simulate_judge(ts, 0.12, 0.08, 0.20, rng)
        m = fit_error_model(fn, ts.n_met, fp, ts.n_failed)
        self.assertAlmostEqual(m.fnr, 0.12, delta=0.015)
        self.assertAlmostEqual(m.fpr, 0.08, delta=0.015)
        self.assertAlmostEqual(m.rho, 0.20, delta=0.06)

    def test_forcing_independence_reports_itself(self):
        ts = toy([5] * 500, [5] * 500)
        rng = np.random.default_rng(3)
        fn, fp = simulate_judge(ts, 0.12, 0.08, 0.20, rng)
        m = fit_error_model(fn, ts.n_met, fp, ts.n_failed, assume_independent=True)
        self.assertEqual(m.rho, 0.0)
        self.assertTrue(m.assumed_independent)


@unittest.skipUnless((RAW / "benchmark").exists(), "raw RuVerBench data not present")
class TestRealStructure(unittest.TestCase):
    def setUp(self):
        self.ts = load_deepresearch(RAW)

    def test_structure_matches_the_dataset_card(self):
        self.assertEqual(len(self.ts.n_met), 284)
        self.assertEqual(int(self.ts.sizes.sum()), 1615)
        # 631 positive gold labels are documented in work/progress.md.
        self.assertEqual(int(self.ts.n_met.sum()), 631)
        self.assertEqual(int(self.ts.n_failed.sum()), 1615 - 631)

    def test_gold_pass_rate_is_the_documented_base_rate(self):
        self.assertAlmostEqual(float(self.ts.gold_pass.mean()), 0.0986, delta=0.001)
        self.assertEqual(int(self.ts.gold_pass.sum()), 28)

    def test_split_half_uses_disjoint_tasks(self):
        rng = np.random.default_rng(4)
        r = split_half_check(self.ts, 0.086, 0.086, 0.0348, rng)
        self.assertEqual(r["n_fit_tasks"] + r["n_held_tasks"], 284)
        self.assertGreater(r["n_held_tasks"], 100)

    def test_correctly_specified_model_is_calibrated_out_of_sample(self):
        # The central claim of this module: fitted on one half, it predicts the other.
        r = run_check(self.ts, 0.086, 0.086, 0.0348, n_rep=120, seed=9)
        self.assertLess(abs(r["disagreement_mean_error_pp"]), 1.0)
        self.assertLess(r["disagreement_rmse_pp"], 3.0)
        self.assertAlmostEqual(r["mean_fitted_rho"], 0.0348, delta=0.02)

    def test_a_perfect_judge_is_predicted_perfectly(self):
        r = run_check(self.ts, 0.0, 0.0, 0.0, n_rep=40, seed=10)
        self.assertAlmostEqual(r["disagreement_mean_error_pp"], 0.0, delta=0.01)
        self.assertAlmostEqual(r["bias_mean_error_pp"], 0.0, delta=0.01)



@unittest.skipUnless((RAW / "benchmark").exists(), "raw RuVerBench data not present")
class TestArmCoupling(unittest.TestCase):
    """The propagation formula multiplies the two error arms as if conditionally
    independent given rho. These tests pin down when that is and is not right."""

    def setUp(self):
        self.ts = load_deepresearch(RAW)

    def test_coupling_preserves_both_marginals(self):
        big = toy([6] * 4000, [6] * 4000)
        rng = np.random.default_rng(40)
        for couple in (True, False):
            fn, fp = simulate_judge(big, 0.15, 0.08, 0.25, rng, couple_arms=couple)
            self.assertAlmostEqual(fn.sum() / big.n_met.sum(), 0.15, delta=0.02)
            self.assertAlmostEqual(fp.sum() / big.n_failed.sum(), 0.08, delta=0.02)

    def test_coupling_actually_correlates_the_arms(self):
        big = toy([6] * 4000, [6] * 4000)
        rng = np.random.default_rng(41)
        c = np.corrcoef(*simulate_judge(big, 0.2, 0.2, 0.3, rng, couple_arms=True))[0, 1]
        i = np.corrcoef(*simulate_judge(big, 0.2, 0.2, 0.3, rng, couple_arms=False))[0, 1]
        self.assertGreater(c, 0.15)
        self.assertLess(abs(i), 0.06)

    def test_the_product_formula_is_calibrated_only_without_coupling(self):
        # With independent arms the formula is correctly specified and nearly unbiased.
        indep = run_check(self.ts, 0.086, 0.086, 0.25, n_rep=120, seed=42,
                          couple_arms=False)
        self.assertLess(abs(indep["disagreement_mean_error_pp"]), 0.6)
        # With coupled arms it over-predicts, because the difficulty that supplies the
        # false positives needed to promote a task also supplies the blocking negatives.
        coup = run_check(self.ts, 0.086, 0.086, 0.25, n_rep=120, seed=42,
                         couple_arms=True)
        self.assertGreater(coup["disagreement_mean_error_pp"],
                           indep["disagreement_mean_error_pp"])

    def test_coupling_is_irrelevant_when_rho_is_zero(self):
        a = run_check(self.ts, 0.086, 0.086, 0.0, n_rep=60, seed=43, couple_arms=True)
        b = run_check(self.ts, 0.086, 0.086, 0.0, n_rep=60, seed=43, couple_arms=False)
        self.assertAlmostEqual(a["disagreement_mean_error_pp"],
                               b["disagreement_mean_error_pp"], delta=1e-9)

if __name__ == "__main__":
    unittest.main()
