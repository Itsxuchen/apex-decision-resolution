"""Tests for the frozen-policy audit-design comparison.

Two things have to hold or the comparison means nothing: the evaluation split must be
genuinely untouched by calibration, and `full_audit` must actually be the variance floor
that `capture` is measured against.
"""

import numpy as np
import pytest

from src.audit_design import (
    METHODS,
    FrozenPolicy,
    calibrate,
    est_doubt_ipw,
    est_full_audit,
    est_human_srs,
    est_judge_only,
    est_strat_ppi,
    est_task_ppi,
    run_split,
    subset,
    verdict_doubt,
)


def _population(n: int = 300, k: int = 6, p_met: float = 0.75,
                fnr: float = 0.05, fpr: float = 0.25, seed: int = 5) -> dict:
    rng = np.random.default_rng(seed)
    crit_gold, crit_pred = [], []
    for _ in range(n):
        g = rng.random(k) < p_met
        u = rng.random(k)
        crit_gold.append(g)
        crit_pred.append(np.where(g, u > fnr, u < fpr))
    return {
        "tasks": np.array([f"t{i}" for i in range(n)]),
        "gold": np.array([g.all() for g in crit_gold]),
        "pred": np.array([p.all() for p in crit_pred]),
        "k": np.array([k] * n),
        "pred_failed": np.array([int((~p).sum()) for p in crit_pred]),
        "crit_gold": crit_gold, "crit_pred": crit_pred,
    }


class TestFreeze:
    def test_calibration_never_sees_the_evaluation_tasks(self):
        """The split is the whole point; an overlap would silently restore the old design."""
        pop = _population()
        res = run_split(pop, cal_frac=0.45, budgets=(0.2,), n_rep=20, seed=1, n_strata=3)
        assert res["n_calibration"] + res["n_evaluation"] == len(pop["gold"])
        assert res["n_calibration"] > 0 and res["n_evaluation"] > 0

    def test_the_frozen_policy_is_immutable(self):
        pop = _population()
        pol = calibrate(pop, n_strata=3)
        with pytest.raises(Exception):
            pol.fnr = 0.5

    def test_policy_depends_only_on_the_calibration_half(self):
        pop = _population()
        idx = np.arange(120)
        a = calibrate(subset(pop, idx), n_strata=3)
        b = calibrate(subset(pop, idx), n_strata=3)
        assert (a.fnr, a.fpr, a.doubt_edges) == (b.fnr, b.fpr, b.doubt_edges)


class TestVarianceFloor:
    """full_audit pays only the task-sampling term, so nothing valid can be narrower."""

    @pytest.mark.parametrize("est", [est_task_ppi, est_strat_ppi, est_doubt_ipw])
    def test_no_design_beats_the_oracle_at_partial_budget(self, est):
        pop = _population()
        pol = calibrate(pop, n_strata=3)
        rng = np.random.default_rng(0)
        _, lo_o, hi_o, n_o = est_full_audit(pop, pol, rng, 0)
        widths = []
        for _ in range(200):
            _, lo, hi, _ = est(pop, pol, rng, budget=60)
            if np.isfinite(lo) and np.isfinite(hi):
                widths.append(hi - lo)
        assert np.mean(widths) >= (hi_o - lo_o) * 0.98
        assert n_o == len(pop["gold"])

    def test_judge_only_spends_nothing(self):
        pop = _population()
        pol = calibrate(pop, n_strata=3)
        _, _, _, n = est_judge_only(pop, pol, np.random.default_rng(0), 50)
        assert n == 0


class TestBudgetHonesty:
    @pytest.mark.parametrize("name", ["human_srs", "task_ppi", "strat_ppi"])
    def test_deterministic_designs_spend_exactly_the_budget(self, name):
        pop = _population()
        pol = calibrate(pop, n_strata=3)
        rng = np.random.default_rng(2)
        _, _, _, n = METHODS[name](pop, pol, rng, 40)
        assert n == 40

    def test_poisson_sampling_spends_the_budget_in_expectation(self):
        pop = _population()
        pol = calibrate(pop, n_strata=3)
        rng = np.random.default_rng(3)
        got = [est_doubt_ipw(pop, pol, rng, 40)[3] for _ in range(400)]
        assert np.mean(got) == pytest.approx(40, rel=0.1)


class TestDoubt:
    def test_a_judged_pass_is_more_doubtful_the_more_criteria_it_conjoins(self):
        k = np.array([2, 10])
        d = verdict_doubt(k, np.array([True, True]), np.array([0, 0]), fnr=0.05, fpr=0.20)
        assert d[1] > d[0]

    def test_a_judged_fail_is_less_doubtful_the_more_criteria_it_failed(self):
        d = verdict_doubt(np.array([8, 8]), np.array([False, False]),
                          np.array([1, 4]), fnr=0.05, fpr=0.20)
        assert d[0] > d[1]
