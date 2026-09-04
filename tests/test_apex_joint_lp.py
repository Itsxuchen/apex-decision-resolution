"""Contract tests for the APEX shared-capacity feasibility LP."""

from __future__ import annotations

import unittest

import numpy as np

from src.apex_joint_lp import (
    build_joint_lp,
    joint_feasibility_bounds,
    solve_objective,
    transition_bounds,
    true_pass_objective,
)
from src.apex_propagation import (
    APEX_CONFUSION,
    APEX_MEAN_CRITERIA,
    APEX_N_TASKS,
    APEX_TASKS_WITH_1_CRITERION,
    APEX_TASKS_WITH_2_CRITERIA,
    JudgeErrorRates,
)


class TestTransitions(unittest.TestCase):
    def test_perfect_judge_maps_latent_outcomes_exactly(self):
        perfect = JudgeErrorRates(fnr=0.0, fpr=0.0)
        passing = transition_bounds(5, 0, perfect, 0.0)
        zero = transition_bounds(5, 5, perfect, 0.0)
        partial = transition_bounds(5, 2, perfect, 0.0)
        self.assertEqual((passing.pass_lower, passing.pass_upper), (1.0, 1.0))
        self.assertEqual((passing.zero_lower, passing.zero_upper), (0.0, 0.0))
        self.assertEqual((zero.pass_lower, zero.pass_upper), (0.0, 0.0))
        self.assertEqual((zero.zero_lower, zero.zero_upper), (1.0, 1.0))
        self.assertEqual((partial.pass_lower, partial.pass_upper), (0.0, 0.0))
        self.assertEqual((partial.zero_lower, partial.zero_upper), (0.0, 0.0))

    def test_independence_is_inside_frechet_bounds(self):
        rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)
        for k, failed in ((2, 1), (5, 2), (10, 7)):
            outer = transition_bounds(k, failed, rates, 0.25, "frechet")
            point = transition_bounds(k, failed, rates, 0.25, "independent")
            self.assertLessEqual(outer.pass_lower, point.pass_lower)
            self.assertLessEqual(point.pass_upper, outer.pass_upper)
            self.assertLessEqual(outer.zero_lower, point.zero_lower)
            self.assertLessEqual(point.zero_upper, outer.zero_upper)


class TestJointSystem(unittest.TestCase):
    def setUp(self):
        self.rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)
        self.system = build_joint_lp(self.rates, rho=0.0)

    def test_dimensions_and_published_pins(self):
        self.assertEqual(self.system.n_variables, 1650)
        result = solve_objective(
            self.system,
            true_pass_objective(self.system, self.system.names[0]),
        )
        q = {int(k): value for k, value in result["q_distribution"].items()}
        self.assertAlmostEqual(sum(q.values()), 1.0, places=9)
        self.assertAlmostEqual(q[1], APEX_TASKS_WITH_1_CRITERION / APEX_N_TASKS, places=9)
        self.assertAlmostEqual(q[2], APEX_TASKS_WITH_2_CRITERIA / APEX_N_TASKS, places=9)
        self.assertAlmostEqual(sum(k * value for k, value in q.items()), APEX_MEAN_CRITERIA, places=9)

    def test_all_model_margins_are_jointly_feasible(self):
        zero = np.zeros(self.system.n_variables)
        result = solve_objective(self.system, zero)
        self.assertLess(result["equality_max_abs_residual"], 1e-8)
        self.assertLess(result["inequality_max_violation"], 1e-8)

    def test_point_scenario_capacity_reidentifies_top_direction(self):
        name = "Gemini 3 Flash"
        objective = true_pass_objective(self.system, name)
        lower = solve_objective(self.system, objective)["value"] * 100
        # This is the precise capacity correction Fable asked to test: under
        # published point rates, rho=0, and Fréchet coupling, the lower bound is
        # above the printed 24.0 score. It is not asserted for the robust envelope.
        self.assertGreater(lower, 24.0)

    def test_joint_gap_uses_one_feasible_solution(self):
        left = true_pass_objective(self.system, self.system.names[0])
        right = true_pass_objective(self.system, self.system.names[1])
        gap_lo = solve_objective(self.system, left - right)["value"]
        separate_lo = (
            solve_objective(self.system, left)["value"]
            - solve_objective(self.system, right, maximize=True)["value"]
        )
        # Separate extrema are an outer bound; the joint optimum cannot be lower.
        self.assertGreaterEqual(gap_lo + 1e-10, separate_lo)


class TestEnvelope(unittest.TestCase):
    def test_small_envelope_runs_and_reports_solver_checks(self):
        out = joint_feasibility_bounds(
            rho_grid=(0.0, 0.25),
            include_rate_uncertainty=False,
        )
        self.assertEqual(out["solver_validation"]["scenarios"], 2)
        self.assertLess(out["solver_validation"]["max_equality_abs_residual"], 1e-7)
        self.assertLess(out["solver_validation"]["max_inequality_violation"], 1e-7)
        self.assertEqual(len(out["models"]), 8)
        self.assertEqual(len(out["adjacent_pairs"]), 7)
        self.assertIn("identified_set", out)
        self.assertIn("I(tau_m | O)", out["identified_set"]["level"])
        self.assertIn("I(Delta_ab | O)", out["identified_set"]["gap"])
        for row in out["models"]:
            lo, hi = row["joint_lp_bounds_pct"]
            self.assertLessEqual(lo, hi)

    def test_rounding_width_is_explicit_in_output(self):
        out = joint_feasibility_bounds(
            rho_grid=(0.0,),
            include_rate_uncertainty=False,
            rounding_half_width=0.0,
        )
        self.assertEqual(
            out["transition_model"]["rounding_half_width_probability"], 0.0
        )


if __name__ == "__main__":
    unittest.main()
