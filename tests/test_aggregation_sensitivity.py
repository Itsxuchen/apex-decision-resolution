"""The claim under test is an identification asymmetry, so the tests are about invariance.

A linear functional of the judge labels has an expectation that does not involve the
within-task error dependence; a conjunctive one does. If that is true, then simulating two
populations with identical marginal FNR/FPR but different rho must leave the linear metric
alone and move the conjunctive one.
"""

import numpy as np
import pytest

from src.aggregation_sensitivity import (
    conjunctive_correct,
    conjunctive_forward,
    mean_criteria,
    pass_at_1,
    rates,
    rogan_gladen,
)


def _simulate(n_tasks: int, k: int, p_met: float, fnr: float, fpr: float,
              rho: float, seed: int) -> list[dict]:
    """Tasks with exchangeable within-task error propensities (beta-binomial).

    Gold and error draws come from *separate* streams so that changing rho -- which
    consumes a different number of variates -- leaves the reference population bit-for-bit
    identical. Without that, the rho comparison would confound a change in the judge with
    a change in the population being judged.
    """
    rng_gold = np.random.default_rng(seed)
    rng_err = np.random.default_rng(seed + 10_000)
    out = []
    for _ in range(n_tasks):
        g = rng_gold.random(k) < p_met
        if rho <= 0:
            e_fn, e_fp = fnr, fpr
        else:
            c = (1 - rho) / rho
            e_fn = rng_err.beta(fnr * c, (1 - fnr) * c)
            e_fp = rng_err.beta(fpr * c, (1 - fpr) * c)
        u = rng_err.random(k)
        p = np.where(g, u > e_fn, u < e_fp)
        out.append({"gold": g, "pred": p, "k": k})
    return out


class TestDependenceInvariance:
    """rho moves the conjunction and leaves the mean alone. This is the whole argument."""

    def test_linear_metric_is_insensitive_to_within_task_correlation(self):
        kw = dict(n_tasks=6000, k=8, p_met=0.7, fnr=0.05, fpr=0.20)
        indep = _simulate(**kw, rho=0.0, seed=11)
        clust = _simulate(**kw, rho=0.30, seed=11)
        # Same reference population by construction (same seed drives gold first).
        assert mean_criteria(indep, "gold") == pytest.approx(mean_criteria(clust, "gold"), abs=1e-12)
        delta = abs(mean_criteria(indep, "pred") - mean_criteria(clust, "pred"))
        assert delta < 0.01, f"linear metric moved {delta:.4f} with rho"

    def test_conjunctive_metric_is_sensitive_to_within_task_correlation(self):
        kw = dict(n_tasks=6000, k=8, p_met=0.7, fnr=0.05, fpr=0.20)
        indep = _simulate(**kw, rho=0.0, seed=11)
        clust = _simulate(**kw, rho=0.30, seed=11)
        delta = abs(pass_at_1(indep, "pred") - pass_at_1(clust, "pred"))
        assert delta > 0.02, f"conjunctive metric only moved {delta:.4f} with rho"


class TestRoganGladen:
    def test_recovers_the_reference_mean_under_clustering(self):
        """The inversion needs no dependence parameter, so clustering must not break it."""
        tasks = _simulate(n_tasks=8000, k=8, p_met=0.7, fnr=0.05, fpr=0.20, rho=0.25, seed=3)
        fnr, fpr = rates(tasks)
        est = rogan_gladen(mean_criteria(tasks, "pred"), fnr, fpr)
        assert est == pytest.approx(mean_criteria(tasks, "gold"), abs=0.01)

    def test_returns_nan_when_the_judge_carries_no_information(self):
        assert np.isnan(rogan_gladen(0.5, 0.5, 0.5))


class TestConjunctiveForward:
    def test_all_met_profile_reduces_to_no_false_negative(self):
        got = conjunctive_forward([(5, 0)], fnr=0.1, fpr=0.3, rho=0.0)
        assert got == pytest.approx(0.9 ** 5)

    def test_a_failing_task_needs_every_failure_flipped(self):
        got = conjunctive_forward([(5, 2)], fnr=0.0, fpr=0.3, rho=0.0)
        assert got == pytest.approx(0.3 ** 2)


class TestConjunctiveCorrection:
    def test_reports_a_boundary_solution_when_the_model_overshoots(self):
        """A judge whose real errors cluster more than the fitted rho admits no solution.

        The forward model then exceeds the observed pass rate even with zero promotion,
        and the search must say so rather than silently returning the endpoint as an answer.
        """
        tasks = _simulate(n_tasks=400, k=6, p_met=0.75, fnr=0.05, fpr=0.45, rho=0.0, seed=7)
        fnr, fpr = rates(tasks)
        sol = conjunctive_correct(tasks, fnr, fpr, rho=0.0)
        assert set(sol) == {"corrected", "n_promote", "forward_residual", "boundary"}
        assert isinstance(sol["boundary"], bool)
        assert sol["boundary"] == (sol["n_promote"] == 0)
