"""Corrected public-evidence synthesis for the Mercor APEX fellowship proposal.

This module deliberately does less than the historical acquisition and disclosure
experiments.  It keeps only claims that can be tied to a coherent estimand and sampling
design:

* aggregation is recomputed at the task-uniform grain used by the benchmark metric;
* a task-level audit policy is fitted on a calibration split, frozen, and evaluated on
  disjoint tasks over many outer splits;
* every fixed-size design audits exactly the same number of whole tasks;
* the targeted design uses positive Poisson inclusion probabilities whose sum is exactly
  the requested *expected* budget and a matching Horvitz--Thompson residual estimator;
* the human-only reference uses an exact finite-population hypergeometric interval;
  candidate intervals remain asymptotic design-based screens whose empirical coverage is
  measured rather than assumed.

The public RuVerBench data contain one reference task outcome and one judge outcome, not
paired outputs from two solver models and not three independent expert labels.  Therefore
this module does not claim to validate the fellowship's eventual paired model-gap
estimand or its proposed expert-reference protocol.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch
from scipy.stats import hypergeom, rankdata, t as student_t


RUNS = {
    "DR Gemini 3.1 Pro": Path(
        "artifacts/runs/20260901_cross_provider_dr_001/gemini_predictions.jsonl"
    ),
    "DR Qwen-plus": Path(
        "artifacts/runs/20260901_qwen_plus_dr_001/qwen_predictions.jsonl"
    ),
    "AC Qwen-plus": Path(
        "artifacts/runs/20260901_qwen_ac_001/qwen_predictions.jsonl"
    ),
    "AC DeepSeek v4-pro": Path(
        "artifacts/runs/20260902_deepseek_ac_001/deepseek_predictions.jsonl"
    ),
}

SECONDARY_JUDGE = {
    "DR Gemini 3.1 Pro": "DR Qwen-plus",
    "DR Qwen-plus": "DR Gemini 3.1 Pro",
    "AC Qwen-plus": "AC DeepSeek v4-pro",
    "AC DeepSeek v4-pro": "AC Qwen-plus",
}


def load_population(path: Path) -> dict:
    """Load a complete whole-task population from criterion-level JSONL rows."""
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    by_task: dict[str, list[dict]] = defaultdict(list)
    unresolved = {row["task_id"] for row in rows if row.get("prediction") is None}
    for row in rows:
        if row.get("prediction") is not None:
            by_task[row["task_id"]].append(row)
    for task_id in unresolved:
        by_task.pop(task_id, None)

    task_ids = sorted(by_task)
    crit_gold: list[np.ndarray] = []
    crit_pred: list[np.ndarray] = []
    for task_id in task_ids:
        criteria = sorted(by_task[task_id], key=lambda row: row.get("criterion_index", 0))
        crit_gold.append(np.asarray([bool(row["gold"]) for row in criteria], dtype=bool))
        crit_pred.append(np.asarray([bool(row["prediction"]) for row in criteria], dtype=bool))

    return {
        "task_id": np.asarray(task_ids),
        "gold": np.asarray([values.all() for values in crit_gold], dtype=bool),
        "pred": np.asarray([values.all() for values in crit_pred], dtype=bool),
        "k": np.asarray([len(values) for values in crit_gold], dtype=int),
        "pred_failed": np.asarray([int((~values).sum()) for values in crit_pred], dtype=int),
        "crit_gold": crit_gold,
        "crit_pred": crit_pred,
    }


def subset(pop: dict, indices: np.ndarray) -> dict:
    """Subset a population without changing the criterion arrays inside each task."""
    return {
        key: [value[i] for i in indices] if isinstance(value, list) else value[indices]
        for key, value in pop.items()
    }


def _weighted_confusion(pop: dict, task_uniform: bool) -> tuple[float, float]:
    """FNR/FPR using either criterion pooling or 1/k task-uniform criterion weights."""
    gold = np.concatenate(pop["crit_gold"])
    pred = np.concatenate(pop["crit_pred"])
    if task_uniform:
        weights = np.concatenate(
            [np.full(len(values), 1.0 / len(values)) for values in pop["crit_gold"]]
        )
    else:
        weights = np.ones(len(gold), dtype=float)
    fnr = float(weights[gold & ~pred].sum() / max(weights[gold].sum(), 1e-15))
    fpr = float(weights[~gold & pred].sum() / max(weights[~gold].sum(), 1e-15))
    return fnr, fpr


def _rogan_gladen(observed: float, fnr: float, fpr: float) -> float:
    denom = 1.0 - fnr - fpr
    return float("nan") if abs(denom) < 1e-12 else (observed - fpr) / denom


def aggregation_summary(name: str, pop: dict) -> dict:
    """Compare linear task-uniform and conjunctive aggregation without fake inversion."""
    mc_gold = float(np.mean([values.mean() for values in pop["crit_gold"]]))
    mc_pred = float(np.mean([values.mean() for values in pop["crit_pred"]]))
    pass_gold = float(pop["gold"].mean())
    pass_pred = float(pop["pred"].mean())
    pooled_fnr, pooled_fpr = _weighted_confusion(pop, task_uniform=False)
    weighted_fnr, weighted_fpr = _weighted_confusion(pop, task_uniform=True)
    pooled_corrected = _rogan_gladen(mc_pred, pooled_fnr, pooled_fpr)
    weighted_corrected = _rogan_gladen(mc_pred, weighted_fnr, weighted_fpr)

    return {
        "run": name,
        "tasks": int(len(pop["gold"])),
        "criteria": int(pop["k"].sum()),
        "mean_criteria": {
            "reference": mc_gold,
            "judged": mc_pred,
            "bias_pp": 100.0 * (mc_pred - mc_gold),
            "pooled_rate_correction_residual_pp": 100.0 * (pooled_corrected - mc_gold),
            "task_weighted_rate_correction_residual_pp": 100.0 * (
                weighted_corrected - mc_gold
            ),
        },
        "pass_at_1": {
            "reference": pass_gold,
            "judged": pass_pred,
            "bias_pp": 100.0 * (pass_pred - pass_gold),
            "task_disagreement_pct": 100.0 * float(np.mean(pop["gold"] != pop["pred"])),
        },
        "criterion_rates": {
            "pooled_fnr": pooled_fnr,
            "pooled_fpr": pooled_fpr,
            "task_weighted_fnr": weighted_fnr,
            "task_weighted_fpr": weighted_fpr,
        },
    }


def _k_bin(k: int) -> str:
    if k <= 1:
        return "1"
    if k == 2:
        return "2"
    if k <= 4:
        return "3-4"
    return "5+"


def _failed_bin(failed: int) -> str:
    if failed <= 0:
        return "0"
    if failed == 1:
        return "1"
    return "2+"


def _feature_key(pred: bool, k: int, failed: int) -> tuple[str, str, str]:
    return ("pass" if pred else "fail", _k_bin(int(k)), _failed_bin(int(failed)))


def _posterior_error_rate(errors: int, count: int, alpha: float = 1.0) -> float:
    return float((errors + alpha) / (count + 2.0 * alpha))


@dataclass(frozen=True)
class FrozenRiskPolicy:
    """Task-error score and allocation inputs fitted only on calibration tasks."""

    exact: dict[tuple[str, str, str], float]
    by_pred_k: dict[tuple[str, str], float]
    by_pred: dict[str, float]
    overall: float
    edges: tuple[float, ...]
    residual_sd: tuple[float, ...]
    calibration_task_ids: tuple[str, ...]


def _score_from_maps(
    key: tuple[str, str, str],
    exact: dict,
    by_pred_k: dict,
    by_pred: dict,
    overall: float,
) -> float:
    if key in exact:
        return float(exact[key])
    if key[:2] in by_pred_k:
        return float(by_pred_k[key[:2]])
    if key[0] in by_pred:
        return float(by_pred[key[0]])
    return float(overall)


def risk_scores(pop: dict, policy: FrozenRiskPolicy) -> np.ndarray:
    return np.asarray(
        [
            _score_from_maps(
                _feature_key(bool(pred), int(k), int(failed)),
                policy.exact,
                policy.by_pred_k,
                policy.by_pred,
                policy.overall,
            )
            for pred, k, failed in zip(pop["pred"], pop["k"], pop["pred_failed"])
        ],
        dtype=float,
    )


def _strata(scores: np.ndarray, edges: tuple[float, ...]) -> np.ndarray:
    return np.digitize(scores, np.asarray(edges), right=False)


def fit_risk_policy(cal: dict, n_strata: int = 4) -> FrozenRiskPolicy:
    """Fit a smoothed direct task-error score; no inverted FNR/FPR formula is used."""
    error = np.asarray(cal["gold"] != cal["pred"], dtype=int)
    exact_counts: dict[tuple[str, str, str], list[int]] = defaultdict(lambda: [0, 0])
    pred_k_counts: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    pred_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for pred, k, failed, err in zip(cal["pred"], cal["k"], cal["pred_failed"], error):
        key = _feature_key(bool(pred), int(k), int(failed))
        for bucket, bkey in (
            (exact_counts, key),
            (pred_k_counts, key[:2]),
            (pred_counts, key[0]),
        ):
            bucket[bkey][0] += int(err)
            bucket[bkey][1] += 1

    exact = {key: _posterior_error_rate(*counts) for key, counts in exact_counts.items()}
    by_pred_k = {
        key: _posterior_error_rate(*counts) for key, counts in pred_k_counts.items()
    }
    by_pred = {key: _posterior_error_rate(*counts) for key, counts in pred_counts.items()}
    overall = _posterior_error_rate(int(error.sum()), len(error))
    raw_scores = np.asarray(
        [
            _score_from_maps(
                _feature_key(bool(pred), int(k), int(failed)),
                exact,
                by_pred_k,
                by_pred,
                overall,
            )
            for pred, k, failed in zip(cal["pred"], cal["k"], cal["pred_failed"])
        ]
    )
    quantiles = np.linspace(0.0, 1.0, n_strata + 1)[1:-1]
    edges = tuple(float(x) for x in np.unique(np.quantile(raw_scores, quantiles)))
    labels = _strata(raw_scores, edges)
    residual = cal["gold"].astype(float) - cal["pred"].astype(float)
    sds: list[float] = []
    for label in range(len(edges) + 1):
        values = residual[labels == label]
        sds.append(float(values.std(ddof=1)) if len(values) > 1 else 0.0)
    positive = [value for value in sds if value > 0]
    floor = max(0.02, 0.10 * max(positive, default=0.20))
    sds = [max(value, floor) for value in sds]
    return FrozenRiskPolicy(
        exact=exact,
        by_pred_k=by_pred_k,
        by_pred=by_pred,
        overall=overall,
        edges=edges,
        residual_sd=tuple(sds),
        calibration_task_ids=tuple(str(task_id) for task_id in cal["task_id"]),
    )


def _auc(labels: np.ndarray, scores: np.ndarray) -> float:
    labels = labels.astype(bool)
    n_pos = int(labels.sum())
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    ranks = rankdata(scores, method="average")
    return float((ranks[labels].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def exact_neyman_allocation(
    sizes: np.ndarray, residual_sd: np.ndarray, budget: int, minimum: int = 2
) -> np.ndarray:
    """Integer allocation summing to budget without exceeding any stratum."""
    sizes = np.asarray(sizes, dtype=int)
    if budget > int(sizes.sum()):
        raise ValueError("budget exceeds population")
    nonempty = np.where(sizes > 0)[0]
    min_each = minimum if budget >= minimum * len(nonempty) else 1
    allocation = np.zeros(len(sizes), dtype=int)
    allocation[nonempty] = np.minimum(min_each, sizes[nonempty])
    if allocation.sum() > budget:
        allocation[:] = 0
        allocation[nonempty[:budget]] = 1
        return allocation

    weights = sizes.astype(float) * np.maximum(np.asarray(residual_sd, dtype=float), 1e-8)
    while allocation.sum() < budget:
        available = np.where(allocation < sizes)[0]
        if len(available) == 0:
            break
        # Greedy integer Neyman allocation: add the unit with the largest reduction in
        # the leading variance term (N_h S_h)^2 / n_h.  Ties are stable by index.
        marginal_gain = np.full(len(sizes), -np.inf)
        for h in available:
            nh = int(allocation[h])
            marginal_gain[h] = np.inf if nh == 0 else weights[h] ** 2 / (nh * (nh + 1))
        chosen = int(available[np.argmax(marginal_gain[available])])
        allocation[chosen] += 1
    if int(allocation.sum()) != budget:
        raise RuntimeError("allocation failed to conserve budget")
    return allocation


def waterfill_probabilities(weights: np.ndarray, expected_budget: float) -> np.ndarray:
    """Positive Poisson inclusion probabilities with exactly the requested total."""
    weights = np.asarray(weights, dtype=float)
    if np.any(weights <= 0):
        raise ValueError("all sampling weights must be positive")
    if not 0 < expected_budget <= len(weights):
        raise ValueError("expected budget must lie in (0, N]")
    if expected_budget == len(weights):
        return np.ones(len(weights), dtype=float)

    lo, hi = 0.0, expected_budget / weights.min()
    for _ in range(100):
        mid = (lo + hi) / 2.0
        total = float(np.minimum(1.0, mid * weights).sum())
        if total < expected_budget:
            lo = mid
        else:
            hi = mid
    probabilities = np.minimum(1.0, hi * weights)
    probabilities *= expected_budget / probabilities.sum()
    # The final rescale cannot push a value meaningfully above one because hi is the
    # bisection solution; clip round-off and correct the final tiny remainder on free cells.
    probabilities = np.minimum(probabilities, 1.0)
    remainder = expected_budget - float(probabilities.sum())
    free = probabilities < 1.0 - 1e-12
    if abs(remainder) > 1e-10 and np.any(free):
        probabilities[free] += remainder * weights[free] / weights[free].sum()
    if not np.isclose(probabilities.sum(), expected_budget, atol=1e-8):
        raise RuntimeError("water filling failed to conserve expected budget")
    return probabilities


def _t_interval(
    estimate: float, variance: float, df: float, alpha: float = 0.05
) -> tuple[float, float]:
    if not np.isfinite(variance) or variance < 0 or df <= 0:
        return float("nan"), float("nan")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must lie in (0, 1)")
    critical = float(student_t.ppf(1.0 - alpha / 2.0, max(df, 1.0)))
    half = critical * np.sqrt(variance)
    return estimate - half, estimate + half


@lru_cache(maxsize=None)
def exact_hypergeometric_total_interval(
    population_size: int,
    sample_size: int,
    observed_successes: int,
    alpha: float = 0.05,
) -> tuple[int, int]:
    """Invert the exact without-replacement law for the unknown success total."""
    if not 0 < sample_size <= population_size:
        raise ValueError("sample_size must lie in [1, population_size]")
    if not 0 <= observed_successes <= sample_size:
        raise ValueError("observed_successes must lie in [0, sample_size]")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must lie in (0, 1)")

    feasible_lower = observed_successes
    feasible_upper = population_size - (sample_size - observed_successes)
    accepted: list[int] = []
    for total_successes in range(feasible_lower, feasible_upper + 1):
        lower_tail = float(
            hypergeom.cdf(
                observed_successes,
                population_size,
                total_successes,
                sample_size,
            )
        )
        upper_tail = float(
            hypergeom.sf(
                observed_successes - 1,
                population_size,
                total_successes,
                sample_size,
            )
        )
        if lower_tail >= alpha / 2.0 and upper_tail >= alpha / 2.0:
            accepted.append(total_successes)
    if not accepted:
        raise RuntimeError("exact hypergeometric confidence set is unexpectedly empty")
    return min(accepted), max(accepted)


def estimate_human_srs_exact(
    ev: dict, rng: np.random.Generator, budget: int
) -> tuple:
    n = len(ev["gold"])
    idx = rng.choice(n, budget, replace=False)
    values = ev["gold"][idx].astype(float)
    estimate = float(values.mean())
    total_lo, total_hi = exact_hypergeometric_total_interval(
        n, budget, int(values.sum())
    )
    return estimate, total_lo / n, total_hi / n, budget


def estimate_human_srs_asymptotic(
    ev: dict, rng: np.random.Generator, budget: int
) -> tuple:
    """Legacy symmetric t interval retained only as an undercoverage diagnostic."""
    n = len(ev["gold"])
    idx = rng.choice(n, budget, replace=False)
    values = ev["gold"][idx].astype(float)
    estimate = float(values.mean())
    variance = (
        float(values.var(ddof=1)) * (1.0 - budget / n) / budget
        if budget > 1
        else float("nan")
    )
    lo, hi = _t_interval(estimate, variance, budget - 1)
    return estimate, lo, hi, budget


def estimate_task_ppi(ev: dict, rng: np.random.Generator, budget: int) -> tuple:
    n = len(ev["gold"])
    idx = rng.choice(n, budget, replace=False)
    residual = ev["gold"][idx].astype(float) - ev["pred"][idx].astype(float)
    estimate = float(ev["pred"].mean() + residual.mean())
    variance = (
        float(residual.var(ddof=1)) * (1.0 - budget / n) / budget
        if budget > 1
        else float("nan")
    )
    lo, hi = _t_interval(estimate, variance, budget - 1)
    return estimate, lo, hi, budget


def estimate_strat_ppi(
    ev: dict, policy: FrozenRiskPolicy, rng: np.random.Generator, budget: int
) -> tuple:
    estimate, variance, df, used = _sample_strat_ppi(ev, policy, rng, budget)
    lo, hi = _t_interval(estimate, variance, df)
    return estimate, lo, hi, used


def _sample_strat_ppi(
    ev: dict, policy: FrozenRiskPolicy, rng: np.random.Generator, budget: int
) -> tuple[float, float, float, int]:
    """Draw one frozen StratPPI sample and retain its interval ingredients.

    Keeping the estimate, design variance, and Satterthwaite degrees of freedom
    separate lets the coverage--width audit apply multiple confidence levels to
    the *same* probability samples.  That prevents a Monte Carlo sample change
    from masquerading as an interval-family comparison.
    """
    scores = risk_scores(ev, policy)
    labels = _strata(scores, policy.edges)
    n = len(ev["gold"])
    n_strata = len(policy.edges) + 1
    sizes = np.asarray([(labels == h).sum() for h in range(n_strata)], dtype=int)
    allocation = exact_neyman_allocation(
        sizes, np.asarray(policy.residual_sd), budget, minimum=2
    )
    estimate = float(ev["pred"].mean())
    variance = 0.0
    variance_parts: list[tuple[float, int]] = []
    used = 0
    for h in range(n_strata):
        members = np.where(labels == h)[0]
        nh = int(allocation[h])
        if nh == 0:
            continue
        take = rng.choice(members, nh, replace=False)
        residual = ev["gold"][take].astype(float) - ev["pred"][take].astype(float)
        weight = len(members) / n
        estimate += weight * float(residual.mean())
        if nh > 1:
            part = weight**2 * float(residual.var(ddof=1)) * (1.0 - nh / len(members)) / nh
            variance += max(part, 0.0)
            variance_parts.append((max(part, 0.0), nh - 1))
        used += nh
    denom = sum((part**2) / df for part, df in variance_parts if df > 0)
    df = variance**2 / denom if denom > 0 else max(used - n_strata, 1)
    return estimate, variance, float(df), used


def run_coverage_width_frontier(
    pop: dict,
    budgets: Sequence[float] = (0.10, 0.20),
    nominal_coverages: Sequence[float] = (
        0.80,
        0.85,
        0.875,
        0.90,
        0.925,
        0.94,
        0.95,
        0.96,
        0.97,
        0.98,
        0.99,
        0.995,
        0.999,
    ),
    cal_frac: float = 0.45,
    n_splits: int = 20,
    n_rep: int = 750,
    seed: int = 20260903,
) -> dict:
    """Empirical coverage--width frontiers on identical repeated samples.

    This is a retrospective interval-family diagnostic, not a new prospective
    validity claim.  Human SRS is recomputed by exact hypergeometric inversion at
    every nominal level; StratPPI reuses one probability sample and changes only
    the Student-t critical value.  The 95% matched-width summary linearly mixes
    adjacent procedures that bracket 95% empirical coverage, which is equivalent
    to an explicitly randomized interval rule and is labelled as such.
    """
    levels = tuple(sorted(set(float(value) for value in nominal_coverages)))
    if not levels or any(not 0.0 < value < 1.0 for value in levels):
        raise ValueError("nominal_coverages must lie in (0, 1)")
    n = len(pop["gold"])
    n_cal = int(round(cal_frac * n))
    records: dict[tuple[float, str, float], list[tuple[bool, float]]] = defaultdict(list)

    for split in range(n_splits):
        split_rng = np.random.default_rng(seed + 100_003 * split)
        permutation = split_rng.permutation(n)
        cal_idx, ev_idx = permutation[:n_cal], permutation[n_cal:]
        cal, ev = subset(pop, cal_idx), subset(pop, ev_idx)
        policy = fit_risk_policy(cal)
        truth = float(ev["gold"].mean())
        n_ev = len(ev["gold"])
        for frac in budgets:
            budget = max(4, int(round(float(frac) * n_ev)))
            frac_code = int(round(10_000 * float(frac)))
            srs_rng = np.random.default_rng(seed + 1_000_003 * split + frac_code)
            strat_rng = np.random.default_rng(
                seed + 1_000_003 * split + 10_007 * 3 + frac_code
            )
            for _ in range(n_rep):
                idx = srs_rng.choice(n_ev, budget, replace=False)
                observed = int(ev["gold"][idx].sum())
                srs_estimate = observed / budget
                strat_estimate, strat_variance, strat_df, _used = _sample_strat_ppi(
                    ev, policy, strat_rng, budget
                )
                for level in levels:
                    alpha = 1.0 - level
                    total_lo, total_hi = exact_hypergeometric_total_interval(
                        n_ev, budget, observed, alpha
                    )
                    srs_lo, srs_hi = total_lo / n_ev, total_hi / n_ev
                    records[(float(frac), "human_srs_exact", level)].append(
                        (srs_lo <= truth <= srs_hi, srs_hi - srs_lo)
                    )
                    strat_lo, strat_hi = _t_interval(
                        strat_estimate, strat_variance, strat_df, alpha
                    )
                    records[(float(frac), "strat_ppi", level)].append(
                        (strat_lo <= truth <= strat_hi, strat_hi - strat_lo)
                    )

    rows: list[dict] = []
    for (frac, method, level), values in sorted(records.items()):
        rows.append(
            {
                "budget_frac": frac,
                "method": method,
                "nominal_coverage": level,
                "empirical_coverage": float(np.mean([value[0] for value in values])),
                "mean_ci_width_pp": 100.0 * float(np.mean([value[1] for value in values])),
                "n_replications": len(values),
            }
        )

    matched: list[dict] = []
    target = 0.95
    for frac in budgets:
        at_budget: dict[str, dict] = {}
        for method in ("human_srs_exact", "strat_ppi"):
            curve = sorted(
                [
                    row
                    for row in rows
                    if row["budget_frac"] == float(frac) and row["method"] == method
                ],
                key=lambda row: (row["empirical_coverage"], row["mean_ci_width_pp"]),
            )
            below = [row for row in curve if row["empirical_coverage"] <= target]
            above = [row for row in curve if row["empirical_coverage"] >= target]
            if not below or not above:
                at_budget[method] = {
                    "width_pp": None,
                    "bracket": None,
                    "status": "target_not_bracketed",
                }
                continue
            left = max(below, key=lambda row: row["empirical_coverage"])
            right = min(above, key=lambda row: row["empirical_coverage"])
            if right["empirical_coverage"] == left["empirical_coverage"]:
                weight = 0.0
            else:
                weight = (target - left["empirical_coverage"]) / (
                    right["empirical_coverage"] - left["empirical_coverage"]
                )
            width = (1.0 - weight) * left["mean_ci_width_pp"] + weight * right[
                "mean_ci_width_pp"
            ]
            at_budget[method] = {
                "width_pp": float(width),
                "bracket": [
                    float(left["empirical_coverage"]),
                    float(right["empirical_coverage"]),
                ],
                "mix_weight_on_upper": float(weight),
                "status": "randomized_adjacent_interval_mix",
            }
        srs_width = at_budget["human_srs_exact"]["width_pp"]
        strat_width = at_budget["strat_ppi"]["width_pp"]
        ratio = None if srs_width in (None, 0.0) or strat_width is None else strat_width / srs_width
        matched.append(
            {
                "budget_frac": float(frac),
                "target_empirical_coverage": target,
                "human_srs_exact": at_budget["human_srs_exact"],
                "strat_ppi": at_budget["strat_ppi"],
                "strat_to_srs_width_ratio": ratio,
                "strat_width_reduction_pct": None if ratio is None else 100.0 * (1.0 - ratio),
            }
        )
    return {
        "status": "retrospective coverage-width diagnostic",
        "population_tasks": n,
        "n_calibration": n_cal,
        "n_evaluation": n - n_cal,
        "n_splits": n_splits,
        "n_rep_per_split": n_rep,
        "rows": rows,
        "matched_95": matched,
        "interpretation": (
            "Matched widths interpolate by randomized mixing between adjacent interval "
            "procedures; they are descriptive on this fixed population and are not a "
            "prospective coverage guarantee."
        ),
    }


def estimate_risk_ht(
    ev: dict, policy: FrozenRiskPolicy, rng: np.random.Generator, budget: int
) -> tuple:
    """Poisson targeted audit with a matching HT residual estimator."""
    scores = risk_scores(ev, policy)
    scaled = 0.20 + 0.80 * scores / max(float(scores.max()), 1e-12)
    pi = waterfill_probabilities(scaled, float(budget))
    selected = rng.random(len(pi)) < pi
    used = int(selected.sum())
    if used == 0:
        return float("nan"), float("nan"), float("nan"), used
    residual = ev["gold"].astype(float) - ev["pred"].astype(float)
    estimate = float(ev["pred"].mean() + np.sum(residual[selected] / pi[selected]) / len(pi))
    variance = float(
        np.sum((1.0 - pi[selected]) * residual[selected] ** 2 / pi[selected] ** 2)
        / len(pi) ** 2
    )
    lo, hi = _t_interval(estimate, variance, max(used - 1, 1))
    return estimate, lo, hi, used


def estimate_multi_judge_ht(
    ev: dict,
    secondary_ev: dict,
    rng: np.random.Generator,
    budget: int,
) -> tuple:
    """Disagreement-prioritized audit with AIPW/HT residual correction.

    The second judge affects acquisition only.  The estimand and correction remain
    anchored to the released human reference; shared judge errors therefore do not
    disappear merely because both judges agree.
    """
    if not np.array_equal(ev["task_id"], secondary_ev["task_id"]):
        raise ValueError("primary and secondary judge tasks are not aligned")
    task_disagreement = np.asarray(ev["pred"] != secondary_ev["pred"], dtype=float)
    criterion_disagreement = np.asarray(
        [
            float(np.mean(left != right))
            for left, right in zip(ev["crit_pred"], secondary_ev["crit_pred"])
        ],
        dtype=float,
    )
    score = 0.60 * task_disagreement + 0.40 * criterion_disagreement
    weights = 0.20 + 0.80 * score / max(float(score.max()), 1e-12)
    pi = waterfill_probabilities(weights, float(budget))
    selected = rng.random(len(pi)) < pi
    used = int(selected.sum())
    if used == 0:
        return float("nan"), float("nan"), float("nan"), used
    residual = ev["gold"].astype(float) - ev["pred"].astype(float)
    estimate = float(
        ev["pred"].mean() + np.sum(residual[selected] / pi[selected]) / len(pi)
    )
    variance = float(
        np.sum((1.0 - pi[selected]) * residual[selected] ** 2 / pi[selected] ** 2)
        / len(pi) ** 2
    )
    lo, hi = _t_interval(estimate, variance, max(used - 1, 1))
    return estimate, lo, hi, used


ESTIMATORS = {
    "human_srs_exact": estimate_human_srs_exact,
    "human_srs_asymptotic": estimate_human_srs_asymptotic,
    "task_ppi": estimate_task_ppi,
    "strat_ppi": estimate_strat_ppi,
    "risk_ht": estimate_risk_ht,
}


def run_audit_screen(
    pop: dict,
    secondary_pop: dict | None = None,
    budgets: Sequence[float] = (0.10, 0.20, 0.40),
    cal_frac: float = 0.45,
    n_splits: int = 20,
    n_rep: int = 750,
    seed: int = 20260903,
) -> dict:
    """Multi-split, frozen-policy repeated-sampling screen on a finite population."""
    collectors: dict[tuple[float, str], list[dict]] = defaultdict(list)
    policy_rows: list[dict] = []
    n = len(pop["gold"])
    if secondary_pop is not None:
        for key in ("task_id", "gold", "k"):
            if not np.array_equal(pop[key], secondary_pop[key]):
                raise ValueError(f"primary and secondary populations differ on {key}")
    n_cal = int(round(cal_frac * n))
    for split in range(n_splits):
        split_rng = np.random.default_rng(seed + 100_003 * split)
        permutation = split_rng.permutation(n)
        cal_idx, ev_idx = permutation[:n_cal], permutation[n_cal:]
        cal, ev = subset(pop, cal_idx), subset(pop, ev_idx)
        secondary_ev = (
            subset(secondary_pop, ev_idx) if secondary_pop is not None else None
        )
        if set(cal["task_id"]) & set(ev["task_id"]):
            raise RuntimeError("calibration and evaluation tasks overlap")
        policy = fit_risk_policy(cal)
        scores = risk_scores(ev, policy)
        heldout_error = np.asarray(ev["gold"] != ev["pred"], dtype=int)
        policy_rows.append(
            {
                "split": split,
                "n_cal": len(cal["gold"]),
                "n_eval": len(ev["gold"]),
                "heldout_auc": _auc(heldout_error, scores),
                "heldout_brier": float(np.mean((scores - heldout_error) ** 2)),
                "heldout_error_rate": float(heldout_error.mean()),
            }
        )
        truth = float(ev["gold"].mean())
        judge = float(ev["pred"].mean())
        for frac in budgets:
            budget = max(4, int(round(frac * len(ev["gold"]))))
            collectors[(frac, "judge_only")].append(
                {
                    "estimate": judge,
                    "truth": truth,
                    "lo": float("nan"),
                    "hi": float("nan"),
                    "audits": 0,
                    "split": split,
                }
            )
            collectors[(frac, "full_audit")].append(
                {
                    "estimate": truth,
                    "truth": truth,
                    "lo": truth,
                    "hi": truth,
                    "audits": len(ev["gold"]),
                    "split": split,
                }
            )
            for method_index, (method, estimator) in enumerate(ESTIMATORS.items()):
                frac_code = int(round(10_000 * frac))
                method_rng = np.random.default_rng(
                    seed + 1_000_003 * split + 10_007 * method_index + frac_code
                )
                for _ in range(n_rep):
                    if method in {"strat_ppi", "risk_ht"}:
                        estimate, lo, hi, audits = estimator(ev, policy, method_rng, budget)
                    else:
                        estimate, lo, hi, audits = estimator(ev, method_rng, budget)
                    if np.isfinite(estimate) and np.isfinite(lo) and np.isfinite(hi):
                        collectors[(frac, method)].append(
                            {
                                "estimate": estimate,
                                "truth": truth,
                                "lo": lo,
                                "hi": hi,
                                "audits": audits,
                                "split": split,
                            }
                        )
            if secondary_ev is not None:
                frac_code = int(round(10_000 * frac))
                method_rng = np.random.default_rng(
                    seed + 1_000_003 * split + 10_007 * len(ESTIMATORS) + frac_code
                )
                for _ in range(n_rep):
                    estimate, lo, hi, audits = estimate_multi_judge_ht(
                        ev, secondary_ev, method_rng, budget
                    )
                    if np.isfinite(estimate) and np.isfinite(lo) and np.isfinite(hi):
                        collectors[(frac, "multi_judge_ht")].append(
                            {
                                "estimate": estimate,
                                "truth": truth,
                                "lo": lo,
                                "hi": hi,
                                "audits": audits,
                                "split": split,
                            }
                        )

    rows: list[dict] = []
    for (frac, method), records in sorted(collectors.items()):
        estimates = np.asarray([row["estimate"] for row in records])
        truths = np.asarray([row["truth"] for row in records])
        los = np.asarray([row["lo"] for row in records])
        his = np.asarray([row["hi"] for row in records])
        has_interval = np.isfinite(los) & np.isfinite(his)
        coverage = (
            float(np.mean((los[has_interval] <= truths[has_interval]) & (truths[has_interval] <= his[has_interval])))
            if has_interval.any()
            else None
        )
        coverage_mc95 = None
        if has_interval.any():
            # The policy is refitted once per outer split, so 750 conditional draws from
            # one frozen policy are not 750 independent validations of policy transfer.
            # Use split-level coverage rates as the independent Monte Carlo units.
            split_values = []
            for split in sorted({int(row["split"]) for row in records}):
                split_rows = [row for row in records if int(row["split"]) == split]
                split_values.append(
                    np.mean(
                        [
                            float(row["lo"] <= row["truth"] <= row["hi"])
                            for row in split_rows
                            if np.isfinite(row["lo"]) and np.isfinite(row["hi"])
                        ]
                    )
                )
            split_values = np.asarray(split_values, dtype=float)
            if len(split_values) > 1:
                half = float(
                    student_t.ppf(0.975, len(split_values) - 1)
                    * split_values.std(ddof=1)
                    / np.sqrt(len(split_values))
                )
                coverage_mc95 = [
                    max(0.0, float(split_values.mean() - half)),
                    min(1.0, float(split_values.mean() + half)),
                ]
        width = float(np.mean(his[has_interval] - los[has_interval])) if has_interval.any() else None
        rows.append(
            {
                "budget_frac": frac,
                "method": method,
                "bias_pp": 100.0 * float(np.mean(estimates - truths)),
                "rmse_pp": 100.0 * float(np.sqrt(np.mean((estimates - truths) ** 2))),
                "coverage": coverage,
                "coverage_mc95": coverage_mc95,
                "ci_width_pp": None if width is None else 100.0 * width,
                "mean_audits": float(np.mean([row["audits"] for row in records])),
                "n_replications": len(records),
            }
        )

    for frac in budgets:
        at_budget = {row["method"]: row for row in rows if row["budget_frac"] == frac}
        srs_width = at_budget["human_srs_exact"]["ci_width_pp"]
        for row in rows:
            if row["budget_frac"] == frac and row["ci_width_pp"] is not None:
                # Backward-compatible alias: the reference is now the exact
                # finite-population SRS interval, not the legacy symmetric t CI.
                row["width_ratio_to_srs"] = row["ci_width_pp"] / srs_width
                row["width_ratio_to_exact_srs"] = row["width_ratio_to_srs"]
                row["passes_public_screen"] = bool(
                    row["method"]
                    not in {
                        "judge_only",
                        "full_audit",
                        "human_srs_exact",
                        "human_srs_asymptotic",
                    }
                    and row["coverage"] is not None
                    and 0.93 <= row["coverage"] <= 0.97
                    and row["coverage_mc95"] is not None
                    and row["coverage_mc95"][0] <= 0.95 <= row["coverage_mc95"][1]
                    and abs(row["bias_pp"]) < 1.0
                    and row["width_ratio_to_srs"] <= 0.80
                )

    auc_values = np.asarray([row["heldout_auc"] for row in policy_rows], dtype=float)
    brier_values = np.asarray([row["heldout_brier"] for row in policy_rows], dtype=float)
    return {
        "n_tasks": n,
        "n_calibration": n_cal,
        "n_evaluation": n - n_cal,
        "n_splits": n_splits,
        "n_rep_per_split": n_rep,
        "budgets": list(budgets),
        "efficiency_reference": "human_srs_exact_hypergeometric",
        "secondary_judge_used": secondary_pop is not None,
        "policy_diagnostics": {
            "mean_heldout_auc": float(np.nanmean(auc_values)),
            "min_heldout_auc": float(np.nanmin(auc_values)),
            "max_heldout_auc": float(np.nanmax(auc_values)),
            "mean_heldout_brier": float(np.mean(brier_values)),
        },
        "rows": rows,
    }


def _set_plot_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "figure.dpi": 140,
        }
    )


def plot_aggregation(rows: list[dict], out: Path) -> None:
    _set_plot_style()
    labels = [row["run"] for row in rows]
    mean_bias = [row["mean_criteria"]["bias_pp"] for row in rows]
    pass_bias = [row["pass_at_1"]["bias_pp"] for row in rows]
    disagreement = [row["pass_at_1"]["task_disagreement_pct"] for row in rows]
    y = np.arange(len(labels))
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.2), gridspec_kw={"width_ratios": [1.25, 1]})
    width = 0.34
    axes[0].barh(y - width / 2, mean_bias, height=width, label="Mean Criteria", color="#3B82F6")
    axes[0].barh(y + width / 2, pass_bias, height=width, label="Pass@1", color="#F97316")
    axes[0].axvline(0, color="#111827", linewidth=0.9)
    axes[0].set_yticks(y, labels)
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Judged score − released reference (percentage points)")
    axes[0].set_title("The same criterion labels induce metric-specific score distortion")
    axes[0].legend(frameon=False, loc="lower right")
    for container in axes[0].containers:
        axes[0].bar_label(container, fmt="%+.1f", padding=3, fontsize=9)

    axes[1].barh(y, disagreement, color="#64748B", height=0.52)
    axes[1].set_yticks(y, labels)
    axes[1].invert_yaxis()
    axes[1].set_xlabel("Tasks with different pass/fail verdict (%)")
    axes[1].set_title("Task disagreement is the directly observed decision error")
    for container in axes[1].containers:
        axes[1].bar_label(container, fmt="%.1f", padding=3, fontsize=9)
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="x", alpha=0.20)
    fig.suptitle("RuVerBench: aggregation changes what judge error does to the headline", fontsize=14, y=1.02)
    fig.text(
        0.01,
        -0.02,
        "Four complete judge×domain populations (4,916 criterion labels). Released RuVerBench gold is a reference, not proof of expert consensus.",
        fontsize=9,
        color="#475569",
    )
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def plot_audit_screen(screens: dict[str, dict], out: Path) -> None:
    _set_plot_style()
    methods = [
        "human_srs_exact",
        "task_ppi",
        "strat_ppi",
        "risk_ht",
        "multi_judge_ht",
    ]
    labels = {
        "human_srs_exact": "Human SRS (exact)",
        "task_ppi": "Task-PPI",
        "strat_ppi": "Frozen StratPPI",
        "risk_ht": "Frozen risk + HT",
        "multi_judge_ht": "Two-judge disagreement + HT",
    }
    colors = {
        "human_srs_exact": "#111827",
        "task_ppi": "#3B82F6",
        "strat_ppi": "#16A34A",
        "risk_ht": "#F97316",
        "multi_judge_ht": "#9333EA",
    }
    fig, axes = plt.subplots(len(screens), 2, figsize=(12.8, 3.1 * len(screens)), sharex="col")
    for row_idx, (run, screen) in enumerate(screens.items()):
        by_method = defaultdict(list)
        for row in screen["rows"]:
            by_method[row["method"]].append(row)
        cov_ax, width_ax = axes[row_idx]
        cov_ax.axhspan(0.93, 0.97, color="#DCFCE7", alpha=0.8)
        cov_ax.axhline(0.95, color="#15803D", linestyle="--", linewidth=0.9)
        width_ax.axhline(1.0, color="#111827", linestyle="--", linewidth=0.9)
        width_ax.axhline(0.8, color="#64748B", linestyle=":", linewidth=0.9)
        for method in methods:
            method_rows = sorted(by_method[method], key=lambda item: item["budget_frac"])
            if not method_rows:
                continue
            x = [100 * item["budget_frac"] for item in method_rows]
            cov = [item["coverage"] for item in method_rows]
            ratio = [item.get("width_ratio_to_srs", np.nan) for item in method_rows]
            lower = [
                value - item["coverage_mc95"][0]
                for value, item in zip(cov, method_rows)
            ]
            upper = [
                item["coverage_mc95"][1] - value
                for value, item in zip(cov, method_rows)
            ]
            cov_ax.errorbar(
                x,
                cov,
                yerr=np.asarray([lower, upper]),
                marker="o",
                capsize=2.5,
                linewidth=1.5,
                color=colors[method],
                label=labels[method],
            )
            width_ax.plot(x, ratio, marker="o", color=colors[method], label=labels[method])
        cov_ax.set_ylim(0.40, 1.005)
        width_ax.set_ylim(0.0, max(1.25, width_ax.get_ylim()[1]))
        cov_ax.set_ylabel(f"{run}\nEmpirical coverage")
        cov_ax.grid(alpha=0.18)
        width_ax.grid(alpha=0.18)
        if row_idx == 0:
            cov_ax.set_title("Coverage must be valid before width is called an efficiency gain")
            width_ax.set_title("Mean CI width relative to exact finite-population SRS")
        if row_idx == len(screens) - 1:
            cov_ax.set_xlabel("Audited share of held-out tasks (%)")
            width_ax.set_xlabel("Audited share of held-out tasks (%)")
    handles, legend_labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, legend_labels, loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 1.01))
    fig.suptitle(
        "Corrected public-data screen: 20 calibration/evaluation splits, whole-task audits",
        fontsize=14,
        y=1.035,
    )
    fig.text(
        0.01,
        0.005,
        "Human SRS uses an exact hypergeometric finite-population interval; candidate intervals are asymptotic screens. Public data do not validate paired model-gap inference.",
        fontsize=9,
        color="#475569",
    )
    fig.tight_layout(rect=(0, 0.025, 1, 0.98))
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def plot_method_fusion(out: Path) -> None:
    """Static report flow: distinguish fixed-reference inference from panel sensitivity.

    Chart contract: four ordered protocol stages, no empirical axes or invented data;
    retain the report's native Matplotlib footprint, neutral/blue palette and numbered
    stages so meaning does not depend on color. The footer explicitly rejects minimality.
    """
    _set_plot_style()
    fig, ax = plt.subplots(figsize=(15.2, 5.7))
    ax.set_xlim(0, 15.2)
    ax.set_ylim(0, 5.7)
    ax.axis("off")
    stages = [
        (0.35, "1  Reference", "Observed 3-expert majority\nRepeat subset: task stability", "#DBEAFE"),
        (4.05, "2  Acquisition", "Whole paired tasks\nSRS + one frozen candidate", "#F1F5F9"),
        (7.75, "3  Estimation + validity", "R=1: exact paired SRS\nPPI / StratPPI: empirical gate", "#F1F5F9"),
        (11.45, "4  Decision", "Gap + interval + decision\nExpert minutes; unresolved", "#DBEAFE"),
    ]
    for x, title, body, color in stages:
        box = FancyBboxPatch(
            (x, 2.15),
            3.35,
            2.15,
            boxstyle="round,pad=0.04,rounding_size=0.08",
            facecolor=color,
            edgecolor="#334155",
            linewidth=1.1,
        )
        ax.add_patch(box)
        ax.text(x + 0.18, 3.85, title, fontsize=11, fontweight="bold", va="top")
        ax.text(x + 0.18, 3.28, body, fontsize=10.5, va="top", linespacing=1.45)
        if x < 11:
            ax.annotate(
                "",
                xy=(x + 3.68, 3.22),
                xytext=(x + 3.37, 3.22),
                arrowprops={"arrowstyle": "->", "lw": 1.5, "color": "#475569"},
            )
    contract = FancyBboxPatch(
        (1.40, 0.38),
        12.40,
        1.04,
        boxstyle="round,pad=0.04,rounding_size=0.06",
        facecolor="#F8FAFC",
        edgecolor="#64748B",
        linewidth=1.0,
    )
    ax.add_patch(contract)
    ax.text(
        7.60,
        0.90,
        "Recommended fields (not a proven minimal set): task/model/run IDs · criterion outcomes · inclusion probabilities\n"
        "individual expert labels · repeat-panel assignments · paired outcomes · measured expert minutes",
        ha="center",
        va="center",
        fontsize=10.5,
    )
    ax.text(
        7.6,
        5.15,
        "Task-aligned audit workflow and reference-replication boundary",
        ha="center",
        fontsize=15,
        fontweight="bold",
    )
    ax.text(
        7.6,
        4.75,
        "Fixed-output audit inference is conditional on observed labels; a repeat subset does not identify full-board panel flips.",
        ha="center",
        fontsize=10.5,
        color="#475569",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def build_data_app_snapshot(result: dict) -> dict:
    """Convert reviewed analysis output to the shared report-app query contract."""
    aggregation_rows = []
    for row in result["aggregation"]:
        aggregation_rows.append(
            {
                "run": row["run"],
                "tasks": row["tasks"],
                "criteria": row["criteria"],
                "meanCriteriaBiasPp": row["mean_criteria"]["bias_pp"],
                "pass1BiasPp": row["pass_at_1"]["bias_pp"],
                "taskDisagreementPct": row["pass_at_1"]["task_disagreement_pct"],
            }
        )
    audit_rows = []
    for run, screen in result["audit_screen"].items():
        for row in screen["rows"]:
            if row["method"] not in {
                "human_srs_exact",
                "task_ppi",
                "strat_ppi",
                "risk_ht",
                "multi_judge_ht",
            }:
                continue
            audit_rows.append(
                {
                    "run": run,
                    "heldoutRiskAuc": screen["policy_diagnostics"]["mean_heldout_auc"],
                    "budgetPct": 100.0 * row["budget_frac"],
                    "method": row["method"],
                    "biasPp": row["bias_pp"],
                    "coverage": row["coverage"],
                    "coverageLow": row["coverage_mc95"][0],
                    "coverageHigh": row["coverage_mc95"][1],
                    "ciWidthPp": row["ci_width_pp"],
                    "widthRatioToSrs": row["width_ratio_to_srs"],
                    "meanAudits": row["mean_audits"],
                    "passesSinglePointScreen": row["passes_public_screen"],
                }
            )
    source_files = [str(path) for path in RUNS.values()]
    return {
        "surface": "report",
        "title": "APEX needs task-aligned audit evidence before claiming expert-cost savings",
        "generatedAt": "2026-09-03T08:00:00Z",
        "status": "reviewed",
        "filters": [],
        "queries": {
            "aggregation_comparison": {
                "rows": aggregation_rows,
                "source": {
                    "label": "Four complete RuVerBench judge-by-domain prediction populations",
                    "files": source_files,
                    "filters": ["Complete tasks only; all four runs have zero unresolved criteria"],
                    "assumptions": [
                        "RuVerBench released gold is treated as the fixed reference, not expert consensus"
                    ],
                    "metricDefinitions": [
                        {
                            "label": "Score bias",
                            "definition": "Judged score minus the released-reference score, in percentage points, using task-uniform aggregation.",
                            "componentIds": ["aggregation-evidence"],
                            "sourceLineage": [{"files": source_files}],
                        },
                        {
                            "label": "Task disagreement",
                            "definition": "Share of tasks whose judged conjunction differs from the released-reference conjunction.",
                            "componentIds": ["aggregation-evidence"],
                            "sourceLineage": [{"files": source_files}],
                        },
                    ],
                },
            },
            "audit_screen": {
                "rows": audit_rows,
                "source": {
                    "label": "Corrected 20-split whole-task audit simulation",
                    "files": source_files + ["src/fellowship_evidence_synthesis.py"],
                    "filters": [
                        "45% calibration and 55% disjoint evaluation tasks per outer split",
                        "Audit budgets of 10%, 20%, and 40% of held-out whole tasks",
                    ],
                    "assumptions": [
                        "Fixed finite-population released-reference estimand",
                        "Human SRS uses an exact finite-population hypergeometric interval",
                        "Candidate intervals are asymptotic design-based screening intervals",
                        "Public data do not identify a paired solver-model gap or three-expert reference",
                    ],
                    "metricDefinitions": [
                        {
                            "label": "Coverage",
                            "definition": "Empirical containment rate of the held-out released-reference pass rate over repeated probability samples.",
                            "componentIds": ["audit-evidence"],
                            "sourceLineage": [{"files": ["src/fellowship_evidence_synthesis.py"]}],
                        },
                        {
                            "label": "Width ratio to human SRS",
                            "definition": "Mean confidence-interval width divided by the equal-budget exact hypergeometric finite-population SRS width.",
                            "componentIds": ["audit-evidence"],
                            "sourceLineage": [{"files": ["src/fellowship_evidence_synthesis.py"]}],
                        },
                    ],
                },
            },
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", type=int, default=20)
    parser.add_argument("--rep", type=int, default=750)
    parser.add_argument(
        "--out", default="artifacts/reports/fellowship_evidence_synthesis.json"
    )
    args = parser.parse_args()

    aggregation: list[dict] = []
    screens: dict[str, dict] = {}
    populations = {name: load_population(path) for name, path in RUNS.items()}
    for name, pop in populations.items():
        aggregation.append(aggregation_summary(name, pop))
        screens[name] = run_audit_screen(
            pop,
            secondary_pop=populations[SECONDARY_JUDGE[name]],
            n_splits=args.splits,
            n_rep=args.rep,
        )

    result = {
        "generated": "2026-09-03",
        "scope": {
            "criterion_labels": int(sum(row["criteria"] for row in aggregation)),
            "judge_domain_runs": len(aggregation),
            "reference": "RuVerBench released gold",
            "not_validated": [
                "three-expert reference estimand",
                "paired solver-model gap",
                "APEX rank correction",
                "prospective expert-cost savings",
            ],
        },
        "aggregation": aggregation,
        "audit_screen": screens,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=False))
    snapshot = out.with_name("fellowship_evidence_snapshot.json")
    snapshot.write_text(json.dumps(build_data_app_snapshot(result), indent=2, sort_keys=False))
    plot_aggregation(aggregation, Path("artifacts/figures/fellowship_aggregation_comparison.png"))
    plot_audit_screen(screens, Path("artifacts/figures/fellowship_audit_screen.png"))
    plot_method_fusion(Path("artifacts/figures/fellowship_method_fusion.png"))
    print(f"wrote {out} and {snapshot}")
    for row in aggregation:
        print(
            f"{row['run']}: Mean Criteria bias {row['mean_criteria']['bias_pp']:+.2f} pp; "
            f"Pass@1 bias {row['pass_at_1']['bias_pp']:+.2f} pp; "
            f"task disagreement {row['pass_at_1']['task_disagreement_pct']:.2f}%"
        )
    for name, screen in screens.items():
        passes = [
            (row["budget_frac"], row["method"])
            for row in screen["rows"]
            if row.get("passes_public_screen")
        ]
        print(
            f"{name}: held-out risk AUC {screen['policy_diagnostics']['mean_heldout_auc']:.3f}; "
            f"screen passes={passes or 'none'}"
        )


if __name__ == "__main__":
    main()
