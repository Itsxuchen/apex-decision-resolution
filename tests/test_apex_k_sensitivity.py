"""Contract tests for the criteria-count sensitivity bounds."""

from __future__ import annotations

import unittest

from src.apex_propagation import (
    APEX_CONFUSION,
    APEX_MEAN_CRITERIA,
    APEX_N_TASKS,
    APEX_TASKS_WITH_1_CRITERION,
    APEX_TASKS_WITH_2_CRITERIA,
    JudgeErrorRates,
    reconstruct_k_distribution,
)
from src.apex_k_sensitivity import (
    enumerate_vertices,
    evaluate,
    named_distributions,
    run,
    sample_interior,
)


class TestFeasibleSet(unittest.TestCase):
    def test_every_vertex_satisfies_every_published_pin(self):
        for dist in enumerate_vertices():
            self.assertAlmostEqual(sum(dist.values()), 1.0, places=9)
            self.assertAlmostEqual(
                sum(k * p for k, p in dist.items()), APEX_MEAN_CRITERIA, places=9)
            self.assertAlmostEqual(dist[1] * APEX_N_TASKS, APEX_TASKS_WITH_1_CRITERION, places=6)
            self.assertAlmostEqual(dist[2] * APEX_N_TASKS, APEX_TASKS_WITH_2_CRITERIA, places=6)
            self.assertTrue(all(p >= 0 for p in dist.values()))

    def test_vertices_are_sparse_basic_solutions(self):
        # Two equality constraints over the free support means at most two
        # nonzero free entries at a vertex.
        for dist in enumerate_vertices():
            free_nonzero = [k for k in range(3, 11) if dist[k] > 1e-12]
            self.assertLessEqual(len(free_nonzero), 2)

    def test_vertices_are_distinct_and_nonempty(self):
        verts = enumerate_vertices()
        self.assertGreater(len(verts), 1)
        keys = {tuple(round(dist[k], 10) for k in sorted(dist)) for dist in verts}
        self.assertEqual(len(keys), len(verts))

    def test_default_reconstruction_is_inside_the_feasible_set(self):
        d = reconstruct_k_distribution()
        self.assertAlmostEqual(sum(d.values()), 1.0, places=9)
        self.assertAlmostEqual(sum(k * p for k, p in d.items()), APEX_MEAN_CRITERIA, places=6)

    def test_named_alternatives_are_all_admissible_on_the_mean(self):
        for name, dist in named_distributions().items():
            mean = sum(k * p for k, p in dist.items())
            # point_mass_at_mean is deliberately the naive integer-mean case.
            tol = 0.07 if name == "point_mass_at_mean" else 1e-6
            self.assertAlmostEqual(mean, APEX_MEAN_CRITERIA, delta=tol, msg=name)
            self.assertAlmostEqual(sum(dist.values()), 1.0, places=9, msg=name)

    def test_interior_sampler_respects_the_constraints(self):
        for dist in sample_interior(200, seed=11):
            self.assertAlmostEqual(sum(dist.values()), 1.0, places=8)
            self.assertAlmostEqual(
                sum(k * p for k, p in dist.items()), APEX_MEAN_CRITERIA, places=6)
            self.assertTrue(all(p >= 0 for p in dist.values()))


class TestBounds(unittest.TestCase):
    def setUp(self):
        self.rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)

    def test_central_scenario_survives_every_unconditional_distribution(self):
        res = run(rho_grid=(0.0,), n_interior=600, seed=5)["by_rho"]["rho=0.0"]
        self.assertTrue(res["conclusion_holds_at_every_vertex"])
        self.assertTrue(res["conclusion_holds_at_every_interior_draw"])
        self.assertTrue(res["ranking_preserved_at_every_vertex"])

    def test_interior_draws_stay_within_the_vertex_bounds(self):
        res = run(rho_grid=(0.0,), n_interior=600, seed=5)["by_rho"]["rho=0.0"]
        vlo, vhi = res["vertex_bounds"]["p_destroy"]
        ilo, ihi = res["interior_bounds"]["p_destroy"]
        self.assertGreaterEqual(ilo, vlo - 1e-9)
        self.assertLessEqual(ihi, vhi + 1e-9)

    def test_bounds_are_tight_because_the_functional_is_near_linear(self):
        # 1-(1-FNR)^k is nearly linear in k at FNR ~ 1.9%, so a fixed mean nearly
        # determines the functional. The admissible range must stay under 0.5 pp.
        res = run(rho_grid=(0.0,), n_interior=200, seed=5)["by_rho"]["rho=0.0"]
        lo, hi = res["vertex_bounds"]["p_destroy"]
        self.assertLess(100 * (hi - lo), 0.5)

    def test_central_scenario_crosses_the_papers_threshold(self):
        # Descriptive sensitivity only; outcome-conditioned k is not identified here.
        res = run(rho_grid=(0.0, 0.25), n_interior=200, seed=5)["by_rho"]
        self.assertGreater(res["rho=0.0"]["vertex_bounds"]["median_level_bias_pp"][0], 1.0)
        self.assertLess(res["rho=0.25"]["vertex_bounds"]["median_level_bias_pp"][1], 1.0)

    def test_level_bias_dominates_gap_shift_at_both_extremes(self):
        for dist in enumerate_vertices():
            e = evaluate(dist, self.rates, 0.0)
            self.assertGreater(e["median_level_bias_pp"], 10 * e["median_gap_shift_pp"])


if __name__ == "__main__":
    unittest.main()
