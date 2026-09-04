"""Contract tests for the rho power analysis."""

from __future__ import annotations

import math
import unittest
from pathlib import Path

import numpy as np

from src.rho_power import (
    TARONE_CRIT_05,
    TOKENS_PER_CRITERION,
    _ab,
    build_designs,
    fit,
    load_sizes,
    loglik,
    profile_ci,
    power_for_stratified_domains,
    simulate,
    tarone_z,
)

RAW = Path("data/raw/ruverbench")
MANIFEST = Path("artifacts/runs/20260831_gpt54_mvp_001/batch_manifest.json")


class TestLikelihood(unittest.TestCase):
    def test_rho_zero_is_the_binomial(self):
        e, k = np.array([1, 0, 2, 1]), np.array([5, 3, 8, 2])
        exact = float(np.sum(e * np.log(0.12) + (k - e) * np.log(0.88)))
        self.assertAlmostEqual(loglik(e, k, 0.12, 0.0), exact, places=10)

    def test_rho_limit_converges_to_binomial(self):
        e, k = np.array([1, 0, 2, 1]), np.array([5, 3, 8, 2])
        base = loglik(e, k, 0.12, 0.0)
        # Monotone convergence as rho -> 0, at the same eps.
        prev = abs(loglik(e, k, 0.12, 1e-3) - base)
        for rho in (1e-4, 1e-5, 1e-6, 1e-7):
            gap = abs(loglik(e, k, 0.12, rho) - base)
            self.assertLess(gap, prev + 1e-12)
            prev = gap
        self.assertLess(prev, 1e-5)

    def test_product_form_matches_lgamma_form(self):
        eps, rho, e_, k_ = 0.2, 0.3, 2, 7
        a, b = _ab(eps, rho)
        ref = (math.lgamma(a + e_) + math.lgamma(b + k_ - e_) - math.lgamma(a + b + k_)
               - (math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)))
        self.assertAlmostEqual(loglik(np.array([e_]), np.array([k_]), eps, rho), ref, places=9)

    def test_parameter_recovery_on_a_large_sample(self):
        rng = np.random.default_rng(0)
        sizes = rng.integers(1, 11, 4000)
        e = simulate(sizes, 0.086, 0.25, rng)
        f = fit(e, sizes)
        self.assertAlmostEqual(f["eps_hat"], 0.086, delta=0.012)
        self.assertAlmostEqual(f["rho_hat"], 0.25, delta=0.06)
        self.assertTrue(f["reject_rho0"])

    def test_null_data_does_not_reject(self):
        rng = np.random.default_rng(1)
        sizes = rng.integers(1, 11, 3000)
        f = fit(simulate(sizes, 0.09, 0.0, rng), sizes)
        self.assertLess(f["rho_hat"], 0.03)
        self.assertFalse(f["reject_rho0"])

    def test_profile_ci_brackets_the_estimate(self):
        rng = np.random.default_rng(2)
        sizes = rng.integers(2, 11, 800)
        e = simulate(sizes, 0.15, 0.25, rng)
        f = fit(e, sizes)
        lo, hi = profile_ci(e, sizes, f["rho_hat"], f["ll1"])
        self.assertLessEqual(lo, f["rho_hat"] + 1e-9)
        self.assertGreaterEqual(hi, f["rho_hat"] - 1e-9)
        self.assertLess(lo, 0.25)
        self.assertGreater(hi, 0.25)


class TestTarone(unittest.TestCase):
    def test_type1_is_calibrated(self):
        rng = np.random.default_rng(3)
        sizes = rng.integers(1, 11, 284)
        rej = sum(tarone_z(simulate(sizes, 0.086, 0.0, rng), sizes) > TARONE_CRIT_05
                  for _ in range(1500))
        self.assertLess(rej / 1500, 0.09)

    def test_detects_strong_overdispersion(self):
        rng = np.random.default_rng(4)
        sizes = rng.integers(2, 11, 284)
        rej = sum(tarone_z(simulate(sizes, 0.30, 0.25, rng), sizes) > TARONE_CRIT_05
                  for _ in range(200))
        self.assertGreater(rej / 200, 0.9)

    def test_singleton_tasks_carry_no_information(self):
        # A task with one criterion cannot exhibit within-task correlation, so the
        # statistic must be degenerate when every task has k = 1.
        sizes = np.ones(200, dtype=int)
        rng = np.random.default_rng(5)
        self.assertEqual(tarone_z(rng.binomial(sizes, 0.2), sizes), 0.0)

    def test_agrees_with_the_lrt(self):
        rng = np.random.default_rng(6)
        sizes = rng.integers(1, 11, 284)
        agree = 0
        for _ in range(60):
            e = simulate(sizes, 0.15, 0.25, rng)
            agree += (tarone_z(e, sizes) > TARONE_CRIT_05) == fit(e, sizes)["reject_rho0"]
        self.assertGreaterEqual(agree, 55)

    def test_domain_stratification_controls_a_marginal_rate_confound(self):
        rng = np.random.default_rng(61)
        sizes = np.tile(np.array([3, 5, 7, 9]), 100)
        domains = np.array(["deepresearch"] * 200 + ["agenticcoding"] * 200)
        res = power_for_stratified_domains(
            sizes, domains,
            {"deepresearch": 0.05, "agenticcoding": 0.30},
            rho_true=0.0, n_sim=800, rng=rng,
        )
        self.assertLess(res["type1"], 0.10)


@unittest.skipUnless((RAW / "benchmark").exists(), "raw RuVerBench data not present")
class TestDesigns(unittest.TestCase):
    def test_sizes_match_the_published_dataset_card(self):
        s = load_sizes(RAW)
        self.assertEqual(len(s["deepresearch"]), 284)
        self.assertEqual(int(s["deepresearch"].sum()), 1615)
        self.assertEqual(len(s["agenticcoding"]), 210)
        self.assertEqual(int(s["agenticcoding"].sum()), 843)
        self.assertEqual(len(s["deepresearch_drb2"]), 132)
        self.assertEqual(int(s["deepresearch_drb2"].sum()), 1160)

    def test_drb2_is_the_high_k_subset(self):
        s = load_sizes(RAW)
        self.assertGreater(s["deepresearch_drb2"].mean(), s["deepresearch"].mean())
        self.assertAlmostEqual(float(s["deepresearch_drb2"].mean()), 8.79, delta=0.01)

    def test_designs_are_costed_from_the_measured_token_inventory(self):
        s = load_sizes(RAW)
        d = build_designs(s)
        full = d["DR + AC full"]
        self.assertEqual(full["n_criteria"] if "n_criteria" in full else int(full["sizes"].sum()),
                         2458)
        # The exact tiktoken inventory totals 54,886,671 input tokens.
        self.assertAlmostEqual(full["input_tokens"], 54_886_671, delta=2000)

    def test_agenticcoding_is_the_expensive_domain_per_criterion(self):
        self.assertGreater(TOKENS_PER_CRITERION["agenticcoding"],
                           5 * TOKENS_PER_CRITERION["deepresearch"])

    def test_equal_criterion_budgets_are_actually_equal(self):
        s = load_sizes(RAW)
        d = build_designs(s, frozen_manifest=MANIFEST)
        for name in ("frozen criterion budget, DR only", "frozen criterion budget, highest k"):
            self.assertGreaterEqual(int(d[name]["sizes"].sum()), 595)
            self.assertLess(int(d[name]["sizes"].sum()), 595 + 25)

    def test_frozen_design_is_reconstructed_from_manifest_ids(self):
        d = build_designs(load_sizes(RAW), frozen_manifest=MANIFEST)[
            "frozen manifest 74 DR + 50 AC"
        ]
        self.assertEqual(d["n_criteria"], 595)
        self.assertEqual(len(d["sizes"]), 124)
        self.assertEqual(d["composition"], {"deepresearch": 410, "agenticcoding": 185})
        self.assertEqual(d["input_tokens"], 12_800_196)
        self.assertAlmostEqual(
            d["cost_accounting"]["all_in_upper_cost_usd"], 58.82686875, places=8
        )

    def test_frozen_ids_are_not_positional_slices(self):
        s = load_sizes(RAW)
        d = build_designs(s, frozen_manifest=MANIFEST)["frozen manifest 74 DR + 50 AC"]
        positional = np.concatenate([s["deepresearch"][:74], s["agenticcoding"][:50]])
        self.assertNotEqual(int(positional.sum()), d["n_criteria"])



class TestMultiJudge(unittest.TestCase):
    def setUp(self):
        from src.rho_power import combined_power
        self.combined_power = combined_power
        self.eps = [0.053, 0.086, 0.111, 0.144, 0.484]

    def test_type1_stays_calibrated_as_judges_are_added(self):
        rng = np.random.default_rng(21)
        sizes = np.random.default_rng(0).integers(1, 11, 284)
        for j in (1, 3, 5):
            t1 = self.combined_power(sizes, self.eps, j, 0.0, 800, rng)
            self.assertLess(t1, 0.10, msg=f"J={j}")

    def test_power_increases_monotonically_with_judges(self):
        rng = np.random.default_rng(22)
        sizes = np.random.default_rng(0).integers(1, 11, 284)
        powers = [self.combined_power(sizes, self.eps, j, 0.0348, 600, rng)
                  for j in (1, 2, 4)]
        self.assertLess(powers[0], powers[1])
        self.assertLess(powers[1], powers[2])

    @unittest.skipUnless((RAW / "benchmark").exists(), "raw RuVerBench data not present")
    def test_three_judges_over_full_deepresearch_clears_80_percent(self):
        # Scenario property only; no policy recommendation follows without all-in cost.
        rng = np.random.default_rng(23)
        sizes = load_sizes(RAW)["deepresearch"]
        p = self.combined_power(sizes, self.eps, 3, 0.0348, 800, rng)
        self.assertGreater(p, 0.80)

    @unittest.skipUnless((RAW / "benchmark").exists(), "raw RuVerBench data not present")
    def test_the_frozen_74_50_plan_does_not_clear_80_percent(self):
        # The frozen protocol at one illustrative effect size, using its actual IDs.
        rng = np.random.default_rng(24)
        d = build_designs(load_sizes(RAW), frozen_manifest=MANIFEST)[
            "frozen manifest 74 DR + 50 AC"
        ]
        p = self.combined_power(d["sizes"], self.eps, 1, 0.0348, 800, rng)
        self.assertLess(p, 0.70)

class TestCrossJudgeSharing(unittest.TestCase):
    """Fisher's method assumes independent tests. The judges grade the same tasks, so
    this checks that shared task difficulty does not invalidate the combination."""

    def setUp(self):
        from src.rho_power import combined_power_shared, simulate_judges
        self.cps = combined_power_shared
        self.sim = simulate_judges
        self.eps = [0.053, 0.086, 0.111, 0.144, 0.484]

    def test_copula_preserves_the_marginal_at_every_omega(self):
        # A linear mix of uniforms would shrink the effective rho at intermediate
        # omega; the Gaussian copula must not.
        rng = np.random.default_rng(31)
        sizes = np.full(4000, 6)
        means = []
        for om in (0.0, 0.5, 1.0):
            e = self.sim(sizes, [0.15], 1, 0.25, om, rng)[0]
            means.append(e.sum() / sizes.sum())
        for m in means:
            self.assertAlmostEqual(m, 0.15, delta=0.02)
        self.assertLess(max(means) - min(means), 0.02)

    def test_type1_is_unaffected_by_sharing(self):
        # Under H0 there is no task effect, so there is nothing to share.
        rng = np.random.default_rng(32)
        sizes = np.random.default_rng(0).integers(1, 11, 284)
        for om in (0.0, 1.0):
            self.assertLess(self.cps(sizes, self.eps, 3, 0.0, om, 600, rng), 0.10)

    @unittest.skipUnless((RAW / "benchmark").exists(), "raw RuVerBench data not present")
    def test_recommended_design_survives_full_sharing(self):
        # Exploratory scenario: a power property, not a costed recommendation.
        rng = np.random.default_rng(33)
        sizes = load_sizes(RAW)["deepresearch"]
        self.assertGreater(self.cps(sizes, self.eps, 3, 0.0348, 1.0, 500, rng), 0.85)


if __name__ == "__main__":
    unittest.main()
