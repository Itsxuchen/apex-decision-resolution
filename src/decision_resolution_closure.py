"""Close the loop from paired audits to model-selection decisions.

The analyses here are deliberately split into three evidence types:

1. an exact design curve for a declared synthetic finite population;
2. a retrospective paired-acquisition stress test on JudgmentBench; and
3. an exhaustive small-population comparison of exact interval families.

None is relabelled as prospective APEX validation.  The first two artifacts show how the
decision rule behaves; the third checks the finite-population inferential machinery.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch
from scipy.special import gammaln

from src.fellowship_evidence_synthesis import _t_interval, waterfill_probabilities
from src.judgmentbench_paired_gap import FILES, _task_means, load_aligned_blocks
from src.p0_resolution_analysis import (
    four_state_error_contract,
    paired_trinary_finite_population_interval,
)


DECISION_MARGIN = 0.01
PRIMARY_DISCORDANCE = 0.10
APEX_POPULATION = 480


def decision_from_interval(lo: float, hi: float, margin: float) -> str:
    """Four-way decision rule used by every resolution analysis."""
    if lo > margin:
        return "A_better"
    if hi < -margin:
        return "B_better"
    if lo >= -margin and hi <= margin:
        return "equivalent"
    return "unresolved"


def true_decision(delta: float, margin: float) -> str:
    if delta > margin:
        return "A_better"
    if delta < -margin:
        return "B_better"
    return "equivalent"


def _log_comb(n: int, k: int) -> float:
    if k < 0 or k > n:
        return float("-inf")
    return float(gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1))


def _probability3(
    population: tuple[int, int, int], sample: tuple[int, int, int]
) -> float:
    n_population = sum(population)
    n_sample = sum(sample)
    if any(value < 0 for value in sample):
        return 0.0
    if any(x > total for x, total in zip(sample, population)):
        return 0.0
    logp = sum(_log_comb(total, x) for total, x in zip(population, sample))
    logp -= _log_comb(n_population, n_sample)
    return float(np.exp(logp))


def _probability4(
    population: tuple[int, int, int, int], sample: tuple[int, int, int, int]
) -> float:
    n_population = sum(population)
    n_sample = sum(sample)
    if any(value < 0 for value in sample):
        return 0.0
    if any(x > total for x, total in zip(sample, population)):
        return 0.0
    logp = sum(_log_comb(total, x) for total, x in zip(population, sample))
    logp -= _log_comb(n_population, n_sample)
    return float(np.exp(logp))


def _sample_states3(
    population: tuple[int, int, int], sample_size: int
) -> list[tuple[tuple[int, int, int], float]]:
    output = []
    for x_positive in range(min(population[0], sample_size) + 1):
        for x_negative in range(min(population[1], sample_size - x_positive) + 1):
            x_zero = sample_size - x_positive - x_negative
            probability = _probability3(
                population, (x_positive, x_negative, x_zero)
            )
            if probability > 0.0:
                output.append(((x_positive, x_negative, x_zero), probability))
    total = sum(probability for _state, probability in output)
    if not np.isclose(total, 1.0, atol=1e-10):
        raise RuntimeError(f"trivariate hypergeometric probabilities sum to {total}")
    return output


def _sample_states4(
    population: tuple[int, int, int, int], sample_size: int
) -> list[tuple[tuple[int, int, int, int], float]]:
    output = []
    for x11 in range(min(population[0], sample_size) + 1):
        for x10 in range(min(population[1], sample_size - x11) + 1):
            for x01 in range(min(population[2], sample_size - x11 - x10) + 1):
                x00 = sample_size - x11 - x10 - x01
                probability = _probability4(population, (x11, x10, x01, x00))
                if probability > 0.0:
                    output.append(((x11, x10, x01, x00), probability))
    total = sum(probability for _state, probability in output)
    if not np.isclose(total, 1.0, atol=1e-10):
        raise RuntimeError(f"four-cell hypergeometric probabilities sum to {total}")
    return output


@lru_cache(maxsize=None)
def paired_multivariate_exact_interval_map(
    population_size: int, sample_size: int, alpha: float = 0.05
) -> dict[tuple[int, int, int], tuple[float, float]]:
    """Invert a probability-ordered multivariate-hypergeometric exact test.

    For each candidate ``(N_plus,N_minus,N_zero)``, the exact p-value is the total
    probability of sample outcomes no more likely than the observed outcome.  Candidate
    populations with p-value greater than alpha form a valid confidence set.  The returned
    interval is the convex hull of that set after mapping to ``Delta``.
    """
    bounds = {
        (xp, xm, sample_size - xp - xm): [float("inf"), float("-inf")]
        for xp in range(sample_size + 1)
        for xm in range(sample_size - xp + 1)
    }
    for n_positive in range(population_size + 1):
        for n_negative in range(population_size - n_positive + 1):
            population = (
                n_positive,
                n_negative,
                population_size - n_positive - n_negative,
            )
            outcomes = _sample_states3(population, sample_size)
            probabilities = np.asarray([probability for _state, probability in outcomes])
            delta = (n_positive - n_negative) / population_size
            for (state, observed_probability) in outcomes:
                p_value = float(
                    probabilities[probabilities <= observed_probability + 1e-14].sum()
                )
                if p_value > alpha:
                    bounds[state][0] = min(bounds[state][0], delta)
                    bounds[state][1] = max(bounds[state][1], delta)
    output = {}
    for state, (lo, hi) in bounds.items():
        if np.isfinite(lo) and np.isfinite(hi):
            output[state] = (float(lo), float(hi))
    if not output:
        raise RuntimeError("multivariate exact inversion returned no confidence sets")
    return output


@lru_cache(maxsize=None)
def _unpaired_arm_interval(
    population_size: int,
    sample_size: int,
    observed_a: int,
    observed_b: int,
    alpha: float = 0.05,
) -> tuple[float, float]:
    from src.fellowship_evidence_synthesis import exact_hypergeometric_total_interval

    a_lo, a_hi = exact_hypergeometric_total_interval(
        population_size, sample_size, observed_a, alpha / 2.0
    )
    b_lo, b_hi = exact_hypergeometric_total_interval(
        population_size, sample_size, observed_b, alpha / 2.0
    )
    return (a_lo - b_hi) / population_size, (a_hi - b_lo) / population_size


def validate_paired_interval_families(
    population_size: int = 30,
    sample_size: int = 12,
    alpha: float = 0.05,
) -> dict:
    """Exhaust every binary paired-arm finite population and sample outcome."""
    multivariate_map = paired_multivariate_exact_interval_map(
        population_size, sample_size, alpha
    )
    accumulators = {
        method: {"coverage": [], "width": []}
        for method in (
            "unpaired_arm_bonferroni_exact",
            "paired_marginal_bonferroni_exact",
            "paired_multivariate_sterne_exact",
        )
    }
    populations = 0
    for n11 in range(population_size + 1):
        for n10 in range(population_size - n11 + 1):
            for n01 in range(population_size - n11 - n10 + 1):
                n00 = population_size - n11 - n10 - n01
                population = (n11, n10, n01, n00)
                truth = (n10 - n01) / population_size
                coverage = defaultdict(float)
                expected_width = defaultdict(float)
                for (x11, x10, x01, x00), probability in _sample_states4(
                    population, sample_size
                ):
                    intervals = {
                        "unpaired_arm_bonferroni_exact": _unpaired_arm_interval(
                            population_size,
                            sample_size,
                            x11 + x10,
                            x11 + x01,
                            alpha,
                        ),
                        "paired_marginal_bonferroni_exact": paired_trinary_finite_population_interval(
                            population_size, sample_size, x10, x01, alpha
                        ),
                        "paired_multivariate_sterne_exact": multivariate_map[
                            (x10, x01, x11 + x00)
                        ],
                    }
                    for method, (lo, hi) in intervals.items():
                        coverage[method] += probability * float(lo <= truth <= hi)
                        expected_width[method] += probability * (hi - lo)
                for method in accumulators:
                    accumulators[method]["coverage"].append(coverage[method])
                    accumulators[method]["width"].append(expected_width[method])
                populations += 1

    rows = []
    for method, values in accumulators.items():
        coverages = np.asarray(values["coverage"], dtype=float)
        widths = np.asarray(values["width"], dtype=float)
        rows.append(
            {
                "method": method,
                "minimum_coverage": float(coverages.min()),
                "mean_coverage": float(coverages.mean()),
                "mean_expected_width_pp": 100.0 * float(widths.mean()),
                "maximum_expected_width_pp": 100.0 * float(widths.max()),
                "minimum_coverage_excess_pp": 100.0
                * float(coverages.min() - (1.0 - alpha)),
            }
        )
    return {
        "population_size": population_size,
        "sample_size": sample_size,
        "audit_fraction": sample_size / population_size,
        "alpha": alpha,
        "population_tables_exhausted": populations,
        "population_weighting_for_mean_width": "equal weight over all admissible 2x2 finite-population tables",
        "rows": rows,
        "interpretation": (
            "Minimum coverage is a finite-grid guarantee for N=30,n=12. Mean width is a "
            "diagnostic under equal weighting of population tables, not an application prior."
        ),
    }


def _adjust_counts(
    population_size: int, discordance: float, requested_gap: float
) -> tuple[int, int, int, float, float]:
    if population_size <= 0:
        raise ValueError("population_size must be positive")
    if not 0.0 <= discordance <= 1.0:
        raise ValueError("discordance must lie in [0,1]")
    # D_t is trinary. Its mean cannot exceed the proportion of non-zero D_t's.
    # Silently clipping an infeasible requested gap makes a design curve appear to
    # evaluate a scenario that cannot exist (for example, a 10.5pp gap at q=10%).
    if abs(requested_gap) > discordance + 1e-12:
        raise ValueError("absolute requested_gap cannot exceed paired discordance")
    discordant = int(round(population_size * discordance))
    difference = int(round(population_size * requested_gap))
    difference = max(-discordant, min(discordant, difference))
    if (discordant - difference) % 2:
        candidates = [difference - 1, difference + 1]
        difference = min(
            (value for value in candidates if abs(value) <= discordant),
            key=lambda value: abs(value / population_size - requested_gap),
        )
    n_positive = (discordant + difference) // 2
    n_negative = (discordant - difference) // 2
    n_zero = population_size - discordant
    return (
        n_positive,
        n_negative,
        n_zero,
        difference / population_size,
        discordant / population_size,
    )


def build_design_geometry_audit(
    population_size: int = APEX_POPULATION,
    margin: float = DECISION_MARGIN,
) -> dict:
    """Recompute reviewer-suggested gap examples under feasible paired populations.

    The examples are deliberately generic. A published difference between two judged
    leaderboard scores is not the expert-reference ``Delta``, and its paired discordance
    is not public. These rows therefore audit the geometry of the proposed rule rather
    than diagnose any named APEX pair.
    """
    scenarios = (
        (0.10, 0.031),
        (0.10, 0.046),
        (0.10, 0.080),
        (0.10, 0.100),
        (0.20, 0.105),
    )
    budgets = (0.40, 0.60, 0.80, 1.00)
    rows = []
    for discordance, requested_gap in scenarios:
        n_positive, n_negative, _n_zero, realized_gap, realized_q = _adjust_counts(
            population_size, discordance, requested_gap
        )
        for budget_frac in budgets:
            sample_size = int(round(population_size * budget_frac))
            result = exact_resolution_probability(
                population_size,
                sample_size,
                n_positive,
                n_negative,
                margin,
            )
            rows.append(
                {
                    "requested_gap_pp": 100.0 * requested_gap,
                    "realized_gap_pp": 100.0 * realized_gap,
                    "discordance": realized_q,
                    "budget_frac": budget_frac,
                    "sample_size": sample_size,
                    "correct_resolution_probability": result[
                        "correct_resolution_probability"
                    ],
                    "unresolved_probability": result["unresolved_probability"],
                    "wrong_decision_probability": result["wrong_decision_probability"],
                }
            )
    return {
        "rows": rows,
        "feasibility_identity": "For D_t in {-1,0,+1}, abs(Delta) <= q_discordant.",
        "margin_boundary": (
            "At Delta=delta_0 the directional rule cannot declare A better; with a "
            "positive-width interval it is unresolved, while a census point interval "
            "at the boundary may be declared equivalent."
        ),
        "estimand_boundary": (
            "Two judges disagreeing on one output does not estimate paired model-arm "
            "expert discordance P(D_t != 0)."
        ),
    }


def exact_resolution_probability(
    population_size: int,
    sample_size: int,
    n_positive: int,
    n_negative: int,
    margin: float = DECISION_MARGIN,
) -> dict:
    population = (n_positive, n_negative, population_size - n_positive - n_negative)
    truth = (n_positive - n_negative) / population_size
    truth_label = true_decision(truth, margin)
    probabilities = defaultdict(float)
    for (x_positive, x_negative, _x_zero), probability in _sample_states3(
        population, sample_size
    ):
        lo, hi = paired_trinary_finite_population_interval(
            population_size, sample_size, x_positive, x_negative
        )
        label = decision_from_interval(lo, hi, margin)
        probabilities[label] += probability
    return {
        "true_gap": truth,
        "true_decision": truth_label,
        "correct_resolution_probability": float(probabilities[truth_label]),
        "unresolved_probability": float(probabilities["unresolved"]),
        "wrong_decision_probability": float(
            sum(
                value
                for label, value in probabilities.items()
                if label not in {truth_label, "unresolved"}
            )
        ),
        "decision_probabilities": dict(probabilities),
    }


def build_decision_resolution_curve(
    population_size: int = APEX_POPULATION,
    margin: float = DECISION_MARGIN,
    primary_discordance: float = PRIMARY_DISCORDANCE,
    budgets: Iterable[float] = (0.10, 0.20, 0.40, 0.60, 0.80),
    gap_grid_pp: Iterable[float] = (0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0),
    discordance_grid: Iterable[float] = (0.05, 0.10, 0.20, 0.40),
    target_probability: float = 0.80,
) -> dict:
    rows = []
    for budget_frac in budgets:
        sample_size = int(round(population_size * budget_frac))
        for gap_pp in gap_grid_pp:
            counts = _adjust_counts(
                population_size, primary_discordance, gap_pp / 100.0
            )
            result = exact_resolution_probability(
                population_size, sample_size, counts[0], counts[1], margin
            )
            rows.append(
                {
                    "budget_frac": float(budget_frac),
                    "sample_size": sample_size,
                    "requested_gap_pp": float(gap_pp),
                    "realized_gap_pp": 100.0 * result["true_gap"],
                    "discordance": counts[4],
                    **{key: value for key, value in result.items() if key != "true_gap"},
                }
            )

    mrd_rows = []
    for discordance in discordance_grid:
        for budget_frac in budgets:
            sample_size = int(round(population_size * budget_frac))
            discordant = int(round(population_size * discordance))
            candidates = []
            for difference in range(discordant % 2, discordant + 1, 2):
                gap = difference / population_size
                if gap <= margin:
                    continue
                n_positive = (discordant + difference) // 2
                n_negative = (discordant - difference) // 2
                probability = exact_resolution_probability(
                    population_size, sample_size, n_positive, n_negative, margin
                )["correct_resolution_probability"]
                if probability >= target_probability:
                    candidates.append((gap, probability))
                    break
            mrd_rows.append(
                {
                    "discordance": float(discordant / population_size),
                    "budget_frac": float(budget_frac),
                    "sample_size": sample_size,
                    "mrd_pp": None if not candidates else 100.0 * candidates[0][0],
                    "attained_probability": None if not candidates else candidates[0][1],
                    "target_probability": target_probability,
                }
            )
    return {
        "population_size": population_size,
        "practical_margin_pp": 100.0 * margin,
        "primary_discordance": primary_discordance,
        "interval": "paired marginal-Bonferroni exact finite-population interval",
        "rows": rows,
        "mrd": mrd_rows,
        "interpretation": (
            "Design curve under declared trinary finite populations; discordance is a "
            "sensitivity parameter because APEX has not released paired human outcomes."
        ),
    }


def _proportional_allocation(sizes: np.ndarray, budget: int) -> np.ndarray:
    raw = budget * sizes / sizes.sum()
    allocation = np.floor(raw).astype(int)
    nonempty = np.where(sizes > 0)[0]
    if budget >= len(nonempty):
        allocation[nonempty] = np.maximum(allocation[nonempty], 1)
    allocation = np.minimum(allocation, sizes)
    while allocation.sum() < budget:
        available = np.where(allocation < sizes)[0]
        chosen = int(
            max(available, key=lambda h: (raw[h] - allocation[h], sizes[h], -h))
        )
        allocation[chosen] += 1
    while allocation.sum() > budget:
        removable = np.where(allocation > 1)[0]
        chosen = int(min(removable, key=lambda h: (raw[h] - allocation[h], h)))
        allocation[chosen] -= 1
    return allocation


def _stress_estimate(
    human: np.ndarray,
    proxy: np.ndarray,
    budget: int,
    method: str,
    rng: np.random.Generator,
) -> tuple[float, float, float, int]:
    n = len(human)
    residual = human - proxy
    if method in {"paired_srs", "task_ppi"}:
        selected = rng.choice(n, budget, replace=False)
        values = human[selected] if method == "paired_srs" else residual[selected]
        estimate = float(values.mean()) if method == "paired_srs" else float(proxy.mean() + values.mean())
        variance = float(values.var(ddof=1) * (1.0 - budget / n) / budget)
        lo, hi = _t_interval(estimate, variance, budget - 1)
        return estimate, lo, hi, budget
    if method == "strat_ppi":
        order = np.argsort(np.argsort(proxy, kind="stable"), kind="stable")
        labels = np.minimum(2, (3 * order / n).astype(int))
        sizes = np.asarray([(labels == h).sum() for h in range(3)], dtype=int)
        allocation = _proportional_allocation(sizes, budget)
        estimate = float(proxy.mean())
        variance = 0.0
        parts = []
        for h in range(3):
            members = np.where(labels == h)[0]
            take = rng.choice(members, int(allocation[h]), replace=False)
            values = residual[take]
            weight = len(members) / n
            estimate += weight * float(values.mean())
            if len(take) > 1:
                part = weight**2 * float(values.var(ddof=1)) * (1.0 - len(take) / len(members)) / len(take)
                variance += max(part, 0.0)
                parts.append((max(part, 0.0), len(take) - 1))
        denominator = sum(part**2 / df for part, df in parts if df > 0)
        df = variance**2 / denominator if denominator > 0 else max(budget - 3, 1)
        lo, hi = _t_interval(estimate, variance, df)
        return estimate, lo, hi, budget
    if method == "targeted_ht":
        centered = np.abs(proxy - np.median(proxy))
        weights = 0.25 + centered / max(float(centered.max()), 1e-12)
        pi = waterfill_probabilities(weights, float(budget))
        selected = rng.random(n) < pi
        used = int(selected.sum())
        if used < 2:
            return float("nan"), float("nan"), float("nan"), used
        estimate = float(proxy.mean() + np.sum(residual[selected] / pi[selected]) / n)
        variance = float(
            np.sum((1.0 - pi[selected]) * residual[selected] ** 2 / pi[selected] ** 2)
            / n**2
        )
        lo, hi = _t_interval(estimate, variance, used - 1)
        return estimate, lo, hi, used
    raise ValueError(f"unknown stress-test method: {method}")


def judgmentbench_paired_audit_stress(
    repetitions: int = 20_000,
    budgets: Iterable[float] = (0.20, 0.40, 0.60, 0.80),
    margin: float = DECISION_MARGIN,
    seed: int = 20260903,
) -> dict:
    blocks = load_aligned_blocks()
    metrics = {
        "mean_criteria": ("human_mean_criteria_gap", "gpt_5_4_mean_criteria_gap"),
        "strict_conjunction": ("human_pass_gap", "gpt_5_4_pass_gap"),
    }
    methods = ("paired_srs", "task_ppi", "strat_ppi", "targeted_ht")
    rows = []
    metric_truth: dict[str, dict[str, float | str]] = {}
    for metric_index, (metric, (human_field, proxy_field)) in enumerate(metrics.items()):
        task_ids, human = _task_means(blocks, human_field)
        proxy_ids, proxy = _task_means(blocks, proxy_field)
        if task_ids != proxy_ids:
            raise RuntimeError("human and proxy task arrays are not aligned")
        truth = float(human.mean())
        truth_label = true_decision(truth, margin)
        metric_truth[metric] = {
            "human_gap_pp": 100.0 * truth,
            "proxy_gap_pp": 100.0 * float(proxy.mean()),
            "reference_decision": truth_label,
        }
        rows.append(
            {
                "metric": metric,
                "budget_frac": 0.0,
                "method": "judge_only",
                "bias_pp": 100.0 * float(proxy.mean() - truth),
                "coverage": None,
                "mean_width_pp": None,
                "correct_resolution_probability": float(
                    true_decision(float(proxy.mean()), margin) == truth_label
                ),
                "unresolved_probability": 0.0,
                "wrong_decision_probability": float(
                    true_decision(float(proxy.mean()), margin) != truth_label
                ),
                "mean_audits": 0.0,
            }
        )
        for budget_frac in budgets:
            budget = int(round(len(human) * float(budget_frac)))
            for method_index, method in enumerate(methods):
                values = []
                rng = np.random.default_rng(
                    seed + metric_index * 1_000_003 + method_index * 10_007 + budget
                )
                for _ in range(repetitions):
                    estimate, lo, hi, audits = _stress_estimate(
                        human, proxy, budget, method, rng
                    )
                    if np.isfinite(estimate) and np.isfinite(lo) and np.isfinite(hi):
                        label = decision_from_interval(lo, hi, margin)
                        values.append((estimate, lo, hi, audits, label))
                estimates = np.asarray([value[0] for value in values])
                los = np.asarray([value[1] for value in values])
                his = np.asarray([value[2] for value in values])
                labels = [value[4] for value in values]
                rows.append(
                    {
                        "metric": metric,
                        "budget_frac": float(budget_frac),
                        "method": method,
                        "bias_pp": 100.0 * float(np.mean(estimates - truth)),
                        "coverage": float(np.mean((los <= truth) & (truth <= his))),
                        "mean_width_pp": 100.0 * float(np.mean(his - los)),
                        "correct_resolution_probability": float(
                            np.mean([label == truth_label for label in labels])
                        ),
                        "unresolved_probability": float(
                            np.mean([label == "unresolved" for label in labels])
                        ),
                        "wrong_decision_probability": float(
                            np.mean(
                                [
                                    label not in {truth_label, "unresolved"}
                                    for label in labels
                                ]
                            )
                        ),
                        "mean_audits": float(np.mean([value[3] for value in values])),
                        "replications": len(values),
                    }
                )
        rows.append(
            {
                "metric": metric,
                "budget_frac": 1.0,
                "method": "full_audit",
                "bias_pp": 0.0,
                "coverage": 1.0,
                "mean_width_pp": 0.0,
                "correct_resolution_probability": 1.0,
                "unresolved_probability": 0.0,
                "wrong_decision_probability": 0.0,
                "mean_audits": float(len(human)),
            }
        )
    return {
        "tasks": 30,
        "arms": "constructed excellent versus good quality tiers",
        "reference": "task-uniform mean of aligned human expert-task block contributions",
        "proxy": "task-uniform GPT-5.4 contribution on the identical blocks",
        "practical_margin_pp": 100.0 * margin,
        "repetitions": repetitions,
        "metric_truth": metric_truth,
        "rows": rows,
        "boundary": (
            "Retrospective adjacent-domain small-sample stress test; tasks contain repeated "
            "constructed-tier blocks and are not named APEX solver-model arms."
        ),
    }


def plot_decision_resolution_artifact(
    curve: dict, stress: dict, path: Path
) -> None:
    budgets = sorted({row["budget_frac"] for row in curve["rows"]})
    gaps = sorted({row["realized_gap_pp"] for row in curve["rows"]})
    matrix = np.full((len(budgets), len(gaps)), np.nan)
    for row in curve["rows"]:
        matrix[budgets.index(row["budget_frac"]), gaps.index(row["realized_gap_pp"])] = row[
            "correct_resolution_probability"
        ]

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2), gridspec_kw={"width_ratios": [1.18, 1]})
    image = axes[0].imshow(
        matrix,
        origin="lower",
        aspect="auto",
        vmin=0,
        vmax=1,
        cmap="Blues",
    )
    axes[0].set_xticks(range(len(gaps)), [f"{value:.1f}" for value in gaps], rotation=45)
    axes[0].set_yticks(range(len(budgets)), [f"{100*value:.0f}%" for value in budgets])
    axes[0].set_xlabel("True paired gap (pp; realized finite-population value)")
    axes[0].set_ylabel("Expert task-audit budget")
    axes[0].set_title("Exact paired-SRS resolution probability")
    for i in range(len(budgets)):
        for j in range(len(gaps)):
            value = matrix[i, j]
            axes[0].text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=7.5, color="white" if value > 0.58 else "#0F172A")
    fig.colorbar(image, ax=axes[0], fraction=0.046, pad=0.04, label="Correct-resolution probability")

    methods = {
        "paired_srs": ("Paired SRS", "#111827", "o"),
        "task_ppi": ("Task-PPI", "#2563EB", "s"),
        "strat_ppi": ("Proxy-stratified PPI", "#D97706", "^"),
        "targeted_ht": ("Targeted HT", "#64748B", "D"),
    }
    for method, (label, color, marker) in methods.items():
        rows = sorted(
            [
                row
                for row in stress["rows"]
                if row["metric"] == "strict_conjunction" and row["method"] == method
            ],
            key=lambda row: row["budget_frac"],
        )
        axes[1].plot(
            [100 * row["budget_frac"] for row in rows],
            [row["unresolved_probability"] for row in rows],
            label=label,
            color=color,
            marker=marker,
        )
    axes[1].set_ylim(0.92, 1.002)
    axes[1].set_xlabel("Audited JudgmentBench tasks (%)")
    axes[1].set_ylabel("Unresolved probability")
    axes[1].set_title("Near-margin stress: unresolved remains dominant")
    axes[1].text(
        0.02,
        0.04,
        "Human strict gap = -0.72pp; equivalence band = +/-1pp",
        transform=axes[1].transAxes,
        fontsize=8.4,
        color="#475569",
    )
    axes[1].legend(frameon=False, fontsize=8)
    axes[1].grid(alpha=0.18)
    axes[1].spines[["top", "right"]].set_visible(False)
    fig.suptitle("Decision resolution is a function of gap, audit budget, and paired discordance")
    fig.text(
        0.01,
        -0.015,
        "Left: N=480, 10% discordant tasks, 1pp practical margin, conservative exact paired interval. Right: 30 legal tasks; constructed quality arms, not APEX models.",
        fontsize=8.8,
        color="#475569",
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_inference_table(validation: dict, path: Path) -> None:
    labels = {
        "unpaired_arm_bonferroni_exact": "Unpaired arm CIs",
        "paired_marginal_bonferroni_exact": "Paired marginal exact",
        "paired_multivariate_sterne_exact": "Paired multivariate exact",
    }
    rows = validation["rows"]
    columns = ["Method", "Min coverage", "Mean coverage", "Mean width", "Max width"]
    cell_text = [
        [
            labels[row["method"]],
            f"{100*row['minimum_coverage']:.2f}%",
            f"{100*row['mean_coverage']:.2f}%",
            f"{row['mean_expected_width_pp']:.2f} pp",
            f"{row['maximum_expected_width_pp']:.2f} pp",
        ]
        for row in rows
    ]
    fig, ax = plt.subplots(figsize=(10.8, 3.2))
    ax.axis("off")
    table = ax.table(
        cellText=cell_text,
        colLabels=columns,
        cellLoc="center",
        colLoc="center",
        loc="center",
        colWidths=[0.30, 0.15, 0.15, 0.17, 0.17],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9.5)
    table.scale(1, 1.65)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor("#CBD5E1")
        if row == 0:
            cell.set_facecolor("#E2E8F0")
            cell.set_text_props(weight="bold", color="#0F172A")
        elif row == 3:
            cell.set_facecolor("#EFF6FF")
        else:
            cell.set_facecolor("white")
    ax.set_title(
        "Paired finite-population interval validation",
        fontsize=14,
        pad=18,
    )
    fig.text(
        0.5,
        0.08,
        f"Exhaustive N={validation['population_size']}, n={validation['sample_size']} over {validation['population_tables_exhausted']:,} binary paired-arm population tables; equal table weights for mean width.",
        ha="center",
        fontsize=8.8,
        color="#475569",
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_identification_diagram(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(12.8, 3.6))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 4)
    ax.axis("off")
    stages = [
        (0.25, "Criterion marginals", "Observed FNR/FPR\nand scores", "#F8FAFC"),
        (2.85, "Fréchet set", "Conjunction not\npoint identified", "#FFF7ED"),
        (5.45, "Task-linked fields", "Co-occurrence narrows\nthe conditional set", "#EFF6FF"),
        (8.05, "Probability audit", "Paired Δ becomes\npoint-estimable", "#EFF6FF"),
        (10.65, "Decision resolution", "Budget + CI + margin:\nwin / equivalent / unresolved", "#ECFDF5"),
    ]
    for index, (x, title, body, color) in enumerate(stages):
        box = FancyBboxPatch(
            (x, 1.15),
            2.05,
            1.65,
            boxstyle="round,pad=0.05,rounding_size=0.08",
            facecolor=color,
            edgecolor="#475569",
            linewidth=1.1,
        )
        ax.add_patch(box)
        ax.text(x + 1.025, 2.37, title, ha="center", va="center", fontsize=10.5, weight="bold")
        ax.text(x + 1.025, 1.72, body, ha="center", va="center", fontsize=9.2, color="#334155")
        if index < len(stages) - 1:
            ax.annotate(
                "",
                xy=(x + 2.52, 1.98),
                xytext=(x + 2.08, 1.98),
                arrowprops={"arrowstyle": "->", "color": "#64748B", "lw": 1.5},
            )
    ax.text(
        6.5,
        3.52,
        "From criterion validation to a resolved paired benchmark decision",
        ha="center",
        fontsize=14,
        weight="bold",
    )
    ax.text(
        6.5,
        0.55,
        "Structural theorem                     Conditional sensitivity                     Design-based inference                     Operational decision",
        ha="center",
        fontsize=9,
        color="#475569",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def _write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    for row in rows:
        for field in row:
            if field not in fieldnames:
                fieldnames.append(field)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_report(result: dict, path: Path) -> None:
    validation = result["paired_inference_validation"]
    stress = result["judgmentbench_paired_stress"]
    geometry = result["design_geometry_audit"]
    strict_rows = [
        row
        for row in stress["rows"]
        if row["metric"] == "strict_conjunction"
        and row["budget_frac"] in {0.20, 0.40, 0.80}
        and row["method"] in {"paired_srs", "task_ppi", "strat_ppi", "targeted_ht"}
    ]
    strict_truth = stress["metric_truth"]["strict_conjunction"]
    lines = [
        "# Decision-resolution closure",
        "",
        "Reviewed 2026-09-05. This is a public-data design/stress-test report, not completed Mercor validation. "
        "See [current design review](../../output/research_readiness_review.md).",
        "",
        "The N=480 design curve is illustrative and does not power the proposed 80-task heldout prototype. "
        "Exact trinary inference conditions on one fixed binary output per arm/task and observed panel labels. "
        "It does not cover run-averaged scores or fresh expert panels without additional methodology. "
        "A repeat-panel subset measures task instability; full-board panel-flip probabilities require "
        "a cross-task dependence model or more complete replication.",
        "",
        "## Bottom line",
        "",
        "The four conceptual loops are now closed in code, but the evidence boundary remains "
        "deliberately asymmetric. The decision curve is an exact design calculation under "
        "declared finite-population scenarios; the acquisition comparison is a retrospective "
        "30-task JudgmentBench stress test; the APEX application remains conditional partial "
        "identification. None is a prospective Mercor cost-saving estimate.",
        "",
        "## Error-control contract",
        "",
        "The four-state rule inherits its validity from the interval. If the confidence set "
        "uniformly covers the paired gap with probability at least `1-alpha` under the "
        "registered design, every incorrect non-unresolved declaration implies noncoverage; "
        "therefore the probability of any wrong resolved declaration is at most `alpha`. "
        "The same two-sided 95% interval is used for direction and equivalence, making the "
        "equivalence rule conservative relative to a conventional 5% TOST.",
        "",
        "Only the exact finite-population construction carries that design-based guarantee. "
        "The retrospective 93%-97% Monte Carlo coverage criterion is an empirical gate. "
        "Repeatedly inspecting pointwise intervals and stopping at the first resolution would "
        "invalidate the guarantee; sequential operation requires a terminal look, alpha "
        "spending, or an anytime-valid confidence sequence.",
        "",
        "## Artifact 1 — Decision Resolution Curve and paired audit stress test",
        "",
        "![Decision Resolution Curve](../figures/decision_resolution_curve.png)",
        "",
        "The formal rule uses a 1pp illustrative practical margin: A is better when "
        "`L_Delta > 1pp`, B is better when `U_Delta < -1pp`, equivalent when the full interval "
        "lies within `[-1pp,+1pp]`, and unresolved otherwise. The left panel integrates exact "
        "sampling probabilities for N=480 and 10% paired discordance. Because APEX has not "
        "released paired human outcomes, discordance is a sensitivity input, not an estimate.",
        "",
        "The right panel uses the task-uniform mean of JudgmentBench human blocks as the 30-task "
        "reference and GPT-5.4 on identical blocks as proxy. Its quality-tier arms are not solver "
        "models, and task contributions are continuous block means rather than trinary APEX task "
        "outcomes.",
        "",
        "| budget | method | coverage | width | unresolved | wrong decision |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for row in sorted(strict_rows, key=lambda item: (item["budget_frac"], item["method"])):
        lines.append(
            f"| {100*row['budget_frac']:.0f}% | {row['method']} | {row['coverage']:.3f} | "
            f"{row['mean_width_pp']:.2f} pp | {row['unresolved_probability']:.3f} | "
            f"{row['wrong_decision_probability']:.3f} |"
        )
    lines.extend(
        [
            "",
            f"The strict human gap is {strict_truth['human_gap_pp']:.2f}pp, inside the "
            f"illustrative +/-{stress['practical_margin_pp']:.0f}pp equivalence band, so "
            "equivalence is the correct reference state. High unresolved rates are safe "
            "abstention rather than false ordering, but they are not successful equivalence "
            "resolution. None of "
            "the candidate stacks demonstrates a stable resolution or width advantage over "
            "paired SRS, and the small-sample coverage failures rule out a public-data "
            "efficiency claim.",
            "",
            "### Geometry audit: why the suggested 38%/78% table is not the 80% result",
            "",
            "For paired task contributions, `abs(Delta) <= q_discordant`. Therefore a "
            "10.5pp paired gap is infeasible in a `q=10%` scenario. The APEX score gaps "
            "printed in a leaderboard are also judge-based observed differences, not the "
            "expert-reference Delta used by this design curve. Without pair-specific expert "
            "discordance, the curve cannot label named APEX pairs resolvable or unresolvable.",
            "",
            "The following probabilities use the same conservative exact interval and 80% "
            "correct-resolution target as the figure. They are not normal half-width "
            "approximations:",
            "",
            "| q | realized gap | audit | correct resolution | unresolved |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for row in geometry["rows"]:
        if row["budget_frac"] not in {0.40, 0.60, 0.80}:
            continue
        lines.append(
            f"| {100*row['discordance']:.1f}% | {row['realized_gap_pp']:.2f}pp | "
            f"{100*row['budget_frac']:.0f}% | "
            f"{row['correct_resolution_probability']:.3f} | "
            f"{row['unresolved_probability']:.3f} |"
        )
    lines.extend(
        [
            "",
            "For example, at `q=10%` a realized 4.58pp gap has only 12.1% correct "
            "resolution at a 40% audit and reaches 97.4% at 80%; the proposed 38% figure "
            "was a roughly 50%-power normal boundary, not Figure 5's 80% criterion. At "
            "`Delta=delta_0`, the directional rule cannot declare A better. A positive-width "
            "interval is normally unresolved, but a full-census point interval at the "
            "boundary can be declared equivalent, so the phrase 'impossible at any budget' "
            "is too strong. Finally, disagreement between two judges on the same output is "
            "not a proxy for paired expert model-arm discordance; the latter remains a "
            "Mercor-only pilot quantity.",
            "",
            "## Artifact 2 — Paired exact-inference validation",
            "",
            "![Paired inference table](../figures/paired_inference_validation.png)",
            "",
            "| method | minimum coverage | mean coverage | mean expected width | maximum expected width |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for row in validation["rows"]:
        lines.append(
            f"| {row['method']} | {row['minimum_coverage']:.4f} | "
            f"{row['mean_coverage']:.4f} | {row['mean_expected_width_pp']:.2f} pp | "
            f"{row['maximum_expected_width_pp']:.2f} pp |"
        )
    lines.extend(
        [
            "",
            "The grid exhausts every binary paired-arm population table for N=30 and every "
            "possible n=12 without-replacement sample. The multivariate interval inverts a "
            "probability-ordered exact test and takes the hull after mapping to Delta. Minimum "
            "coverage is a finite-grid guarantee; equal-population-table mean width is only a "
            "diagnostic and is not a prior for APEX.",
            "",
            "## Artifact 3 — Identification-to-resolution diagram",
            "",
            "![Identification diagram](../figures/identification_to_resolution.png)",
            "",
            "The diagram enforces the paper's three-level distinction: Proposition 1 is a sharp "
            "Fréchet result under known marginals and unrestricted copulas; its ordering corollary "
            "states when model order remains set identified; the APEX LP is a conditional numerical "
            "application. Task-linked probability audits then move the problem from identification "
            "to estimation, and the practical margin converts an interval into an operational "
            "decision.",
            "",
            "## Remaining boundary",
            "",
            "The artifacts close the public-method loop, not the external-validity loop. A "
            "fellowship-stage confirmation still requires unseen paired APEX outputs, a frozen "
            "policy, a primary three-expert panel plus an independent repeat-panel subset, and "
            "observed expert minutes or dollars.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_result(repetitions: int = 20_000) -> dict:
    return {
        "decision_rule": {
            "margin_pp": 100.0 * DECISION_MARGIN,
            "A_better": "L_Delta > margin",
            "B_better": "U_Delta < -margin",
            "equivalent": "[L_Delta,U_Delta] subset of [-margin,+margin]",
            "otherwise": "unresolved",
            "margin_status": "illustrative; Mercor must prespecify the operational margin",
            "error_contract": four_state_error_contract(),
        },
        "decision_resolution_curve": build_decision_resolution_curve(),
        "design_geometry_audit": build_design_geometry_audit(),
        "judgmentbench_paired_stress": judgmentbench_paired_audit_stress(
            repetitions=repetitions
        ),
        "paired_inference_validation": validate_paired_interval_families(),
        "identification_hierarchy": {
            "proposition_1": "Sharp Frechet conjunction bounds given criterion marginals and unrestricted within-task copula",
            "corollary": "Pairwise ordering is not point identified when feasible gap values cross the decision boundary",
            "apex_application": "Conditional LP sensitivity set under released margins plus declared transition restrictions",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=20_000)
    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path("artifacts/reports/decision_resolution_closure.json"),
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("artifacts/reports/decision_resolution_closure.md"),
    )
    args = parser.parse_args()
    result = build_result(args.repetitions)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    _write_csv(
        result["paired_inference_validation"]["rows"],
        Path("artifacts/reports/paired_inference_validation.csv"),
    )
    _write_csv(
        result["judgmentbench_paired_stress"]["rows"],
        Path("artifacts/reports/judgmentbench_paired_audit_stress.csv"),
    )
    plot_decision_resolution_artifact(
        result["decision_resolution_curve"],
        result["judgmentbench_paired_stress"],
        Path("artifacts/figures/decision_resolution_curve.png"),
    )
    plot_inference_table(
        result["paired_inference_validation"],
        Path("artifacts/figures/paired_inference_validation.png"),
    )
    plot_identification_diagram(
        Path("artifacts/figures/identification_to_resolution.png")
    )
    write_report(result, args.report)
    print(
        json.dumps(
            {
                "output": str(args.output_json),
                "paired_validation": result["paired_inference_validation"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
