"""Regression tests for the corrected fellowship evidence synthesis."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.stats import hypergeom

from src.fellowship_evidence_synthesis import (
    _rogan_gladen,
    _weighted_confusion,
    aggregation_summary,
    exact_hypergeometric_total_interval,
    exact_neyman_allocation,
    fit_risk_policy,
    risk_scores,
    run_audit_screen,
    subset,
    waterfill_probabilities,
)


def _population(n: int = 240, seed: int = 11) -> dict:
    rng = np.random.default_rng(seed)
    task_ids = np.asarray([f"task-{i:04d}" for i in range(n)])
    crit_gold, crit_pred = [], []
    for i in range(n):
        k = 1 + (i % 7)
        gold = rng.random(k) < (0.72 if i % 3 else 0.60)
        error = rng.random(k)
        pred = np.where(gold, error > 0.06, error < 0.16)
        crit_gold.append(gold.astype(bool))
        crit_pred.append(pred.astype(bool))
    return {
        "task_id": task_ids,
        "gold": np.asarray([values.all() for values in crit_gold]),
        "pred": np.asarray([values.all() for values in crit_pred]),
        "k": np.asarray([len(values) for values in crit_gold]),
        "pred_failed": np.asarray([int((~values).sum()) for values in crit_pred]),
        "crit_gold": crit_gold,
        "crit_pred": crit_pred,
    }


def test_task_weighted_rogan_gladen_matches_task_uniform_mean_exactly():
    pop = _population()
    fnr, fpr = _weighted_confusion(pop, task_uniform=True)
    judged = float(np.mean([values.mean() for values in pop["crit_pred"]]))
    reference = float(np.mean([values.mean() for values in pop["crit_gold"]]))
    assert _rogan_gladen(judged, fnr, fpr) == pytest.approx(reference, abs=1e-12)


def test_aggregation_summary_refuses_to_hide_grain_mismatch():
    result = aggregation_summary("synthetic", _population())
    assert abs(result["mean_criteria"]["task_weighted_rate_correction_residual_pp"]) < 1e-9
    assert "pooled_rate_correction_residual_pp" in result["mean_criteria"]
    assert "corrected" not in result["pass_at_1"]


def test_neyman_allocation_conserves_exact_budget_and_caps_strata():
    sizes = np.asarray([8, 20, 30, 12])
    allocation = exact_neyman_allocation(sizes, np.asarray([0.1, 0.5, 0.2, 0.3]), 25)
    assert allocation.sum() == 25
    assert np.all(allocation <= sizes)
    assert np.all(allocation[sizes > 0] >= 2)


def test_waterfill_conserves_expected_budget_with_saturation():
    probabilities = waterfill_probabilities(np.asarray([0.01, 0.02, 1.0, 2.0, 5.0]), 3.5)
    assert probabilities.sum() == pytest.approx(3.5, abs=1e-8)
    assert np.all(probabilities > 0)
    assert np.all(probabilities <= 1)


def test_policy_scores_use_only_calibration_tasks():
    pop = _population()
    cal = subset(pop, np.arange(100))
    ev = subset(pop, np.arange(100, len(pop["gold"])))
    policy = fit_risk_policy(cal)
    assert not (set(policy.calibration_task_ids) & set(ev["task_id"]))
    scores = risk_scores(ev, policy)
    assert len(scores) == len(ev["gold"])
    assert np.all((scores > 0) & (scores < 1))


def test_multi_split_screen_has_equal_fixed_budgets_and_finite_diagnostics():
    result = run_audit_screen(
        _population(), budgets=(0.20,), n_splits=3, n_rep=60, seed=71
    )
    rows = {row["method"]: row for row in result["rows"]}
    expected = round(0.20 * result["n_evaluation"])
    for method in (
        "human_srs_exact",
        "human_srs_asymptotic",
        "task_ppi",
        "strat_ppi",
    ):
        assert rows[method]["mean_audits"] == expected
    assert rows["risk_ht"]["mean_audits"] == pytest.approx(expected, rel=0.12)
    assert np.isfinite(result["policy_diagnostics"]["mean_heldout_auc"])
    assert rows["full_audit"]["ci_width_pp"] == 0
    assert rows["judge_only"]["coverage"] is None
    assert rows["task_ppi"]["coverage_mc95"] is not None
    assert len(rows["task_ppi"]["coverage_mc95"]) == 2
    assert result["efficiency_reference"] == "human_srs_exact_hypergeometric"
    assert rows["human_srs_exact"]["width_ratio_to_exact_srs"] == pytest.approx(1.0)


@pytest.mark.parametrize("population_size,sample_size", [(40, 4), (63, 6), (156, 16)])
def test_exact_hypergeometric_interval_has_nominal_finite_population_coverage(
    population_size: int, sample_size: int
):
    coverages = []
    for total_successes in range(population_size + 1):
        support_lo = max(0, sample_size - (population_size - total_successes))
        support_hi = min(sample_size, total_successes)
        coverage = 0.0
        for observed in range(support_lo, support_hi + 1):
            lo, hi = exact_hypergeometric_total_interval(
                population_size, sample_size, observed
            )
            if lo <= total_successes <= hi:
                coverage += float(
                    hypergeom.pmf(
                        observed,
                        population_size,
                        total_successes,
                        sample_size,
                    )
                )
        coverages.append(coverage)
    assert min(coverages) >= 0.95 - 1e-12


def test_exact_hypergeometric_interval_respects_observed_sample_support():
    population_size, sample_size, observed = 156, 16, 2
    lo, hi = exact_hypergeometric_total_interval(
        population_size, sample_size, observed
    )
    assert observed <= lo <= hi <= population_size - (sample_size - observed)


def test_multi_judge_baseline_uses_aligned_secondary_and_equal_expected_budget():
    primary = _population()
    secondary = {
        key: [item.copy() for item in value]
        if isinstance(value, list)
        else value.copy()
        for key, value in primary.items()
    }
    secondary["crit_pred"] = [values.copy() for values in primary["crit_pred"]]
    for i in range(0, len(secondary["crit_pred"]), 5):
        secondary["crit_pred"][i][0] = ~secondary["crit_pred"][i][0]
    secondary["pred"] = np.asarray(
        [values.all() for values in secondary["crit_pred"]]
    )
    secondary["pred_failed"] = np.asarray(
        [int((~values).sum()) for values in secondary["crit_pred"]]
    )
    result = run_audit_screen(
        primary,
        secondary_pop=secondary,
        budgets=(0.20,),
        n_splits=3,
        n_rep=80,
        seed=99,
    )
    rows = {row["method"]: row for row in result["rows"]}
    expected = round(0.20 * result["n_evaluation"])
    assert result["secondary_judge_used"] is True
    assert "multi_judge_ht" in rows
    assert rows["multi_judge_ht"]["mean_audits"] == pytest.approx(expected, rel=0.15)


def test_multi_judge_baseline_rejects_misaligned_gold():
    primary = _population()
    secondary = {
        key: [item.copy() for item in value]
        if isinstance(value, list)
        else value.copy()
        for key, value in primary.items()
    }
    secondary["gold"][0] = ~secondary["gold"][0]
    with pytest.raises(ValueError, match="gold"):
        run_audit_screen(
            primary,
            secondary_pop=secondary,
            budgets=(0.20,),
            n_splits=1,
            n_rep=1,
        )
