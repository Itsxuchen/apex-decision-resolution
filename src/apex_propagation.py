"""Tier-0 analysis: propagate published judge error through APEX conjunctive scoring.

This module uses only figures published in the APEX-Agents paper (arXiv:2601.14242)
and the RuVerBench paper (arXiv:2606.29920). It issues no API calls and reads no
gated data. Every constant carries its source location so the derivation can be
audited against the papers.

The question it answers is the one APEX-Agents leaves open. The paper measures a
criterion-level judge confusion matrix, then states that score differences below
one percentage point should be read cautiously -- without identifying how that
confusion matrix propagates through Pass@1. Because APEX does not release the
joint distribution of outcome, criteria count, failed-count, or judge errors, this
module reports conservative partial-identification outer bounds. The older point
propagation is retained only as a named scenario, never as an identified correction.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

# --------------------------------------------------------------------------
# Published constants. Do not edit without updating the source reference.
# --------------------------------------------------------------------------

# APEX-Agents Table 2: judge confusion against expert labels, n = 747 criteria
# drawn from 60 tasks x 3 models. Rows are the expert label, columns the judge.
APEX_CONFUSION = {
    "true_met_graded_met": 208,
    "true_met_graded_failed": 4,
    "true_failed_graded_met": 7,
    "true_failed_graded_failed": 528,
}
APEX_CONFUSION_SOURCE = "APEX-Agents (arXiv:2601.14242) Table 2, n=747"

# APEX-Agents Table 1 and Section 5: criteria-per-task structure.
APEX_N_TASKS = 480
APEX_MEAN_CRITERIA = 4.06
APEX_TASKS_WITH_1_CRITERION = 92   # Section 5, "92/480 tasks have only one criterion"
APEX_TASKS_WITH_2_CRITERIA = 79    # Section 5, "79/480 have two"
APEX_MAX_CRITERIA = 10             # Section 3.3, "between 1 and 10 criteria per task"

# APEX-Agents Table 3 (Pass@1 with task-bootstrap CI) and Table 5 (outcome split).
# ci_low/ci_high are the published task-level bootstrap intervals.
APEX_MODELS = [
    # name,             pass@1, ci_low, ci_high, zero, partial
    ("Gemini 3 Flash",   24.0,   20.7,   27.3,   40.3,  32.6),
    ("GPT-5.2",          23.0,   19.8,   26.2,   40.8,  33.5),
    ("Claude Opus 4.5",  18.4,   15.5,   21.3,   46.4,  35.1),
    ("Gemini 3 Pro",     18.4,   15.7,   21.1,   46.6,  34.9),
    ("GPT-5",            18.3,   15.4,   21.3,   46.9,  33.7),
    ("Grok 4",           15.2,   12.8,   17.7,   50.5,  34.3),
    ("GPT-OSS-120B",      4.7,    3.3,    6.1,   62.2,  26.6),
    ("Kimi K2 Thinking",  4.0,    2.9,    5.2,   47.1,  19.1),
]
APEX_MODELS_SOURCE = "APEX-Agents Tables 3 and 5"

# The paper's own stated caution threshold, which this analysis evaluates.
APEX_STATED_CAUTION_PP = 1.0

# RuVerBench (arXiv:2606.29920) Section 3.2: two independent human label sets.
RUVERBENCH_HUMAN_AGREEMENT = 0.904
RUVERBENCH_HUMAN_KAPPA = 0.808

# RuVerBench Table 2, GPT-5.4 rows. Overall is Avg BAcc = macro mean over categories.
RUVERBENCH_GPT54_DR = {
    "overall": 91.4, "format": 95.1, "numbers": 93.3, "logic": 86.4, "facts": 91.0,
}
RUVERBENCH_GPT54_AC = {
    "overall": 89.4, "task": 86.4, "planning": 92.6, "tools": 89.7, "rules": 88.9,
}
RUVERBENCH_BEST_DR_OVERALL = 94.7  # Gemini-3.1 Pro Preview, top of the DeepResearch board


# --------------------------------------------------------------------------
# Error model
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class JudgeErrorRates:
    """Criterion-level judge error, conditioned on the true expert label."""

    fnr: float  # P(graded Failed | truly Met)
    fpr: float  # P(graded Met   | truly Failed)

    @classmethod
    def from_confusion(cls, confusion: dict[str, int]) -> "JudgeErrorRates":
        met = confusion["true_met_graded_met"] + confusion["true_met_graded_failed"]
        failed = confusion["true_failed_graded_met"] + confusion["true_failed_graded_failed"]
        return cls(
            fnr=confusion["true_met_graded_failed"] / met,
            fpr=confusion["true_failed_graded_met"] / failed,
        )


def _beta_params(mean: float, rho: float) -> tuple[float, float]:
    """Beta parameters for an exchangeable binary vector with pairwise correlation rho.

    For an exchangeable Bernoulli vector with marginal `mean` and within-group
    pairwise correlation `rho`, the beta-binomial mixing distribution satisfies
    rho = 1 / (a + b + 1). rho = 0 degenerates to the independent case.
    """
    if rho <= 0:
        raise ValueError("rho must be positive; call the independent branch instead")
    total = (1.0 - rho) / rho
    return mean * total, (1.0 - mean) * total


def prob_no_event(k: int, rate: float, rho: float) -> float:
    """P(zero events among k exchangeable trials) at marginal `rate`, correlation `rho`."""
    if k <= 0:
        return 1.0
    if rate <= 0:
        return 1.0
    if rho <= 0:
        return (1.0 - rate) ** k
    a, b = _beta_params(rate, rho)
    # Beta-binomial pmf at 0 successes: B(a, b + k) / B(a, b), computed in log space.
    return math.exp(
        math.lgamma(a + b) - math.lgamma(b)
        + math.lgamma(b + k) - math.lgamma(a + b + k)
    )


def prob_all_events(k: int, rate: float, rho: float) -> float:
    """P(all k exchangeable trials are events) at marginal `rate`, correlation `rho`."""
    if k <= 0:
        return 1.0
    if rate <= 0:
        return 0.0
    if rho <= 0:
        return rate ** k
    a, b = _beta_params(rate, rho)
    return math.exp(
        math.lgamma(a + b) - math.lgamma(a)
        + math.lgamma(a + k) - math.lgamma(a + b + k)
    )


def prob_true_pass_destroyed(k: int, rates: JudgeErrorRates, rho: float = 0.0) -> float:
    """A task whose k criteria are all truly Met is failed if ANY criterion is a FN."""
    return 1.0 - prob_no_event(k, rates.fnr, rho)


def prob_true_fail_promoted(n_failed: int, rates: JudgeErrorRates, rho: float = 0.0) -> float:
    """A task with `n_failed` truly-Failed criteria passes only if ALL of them are FPs."""
    return prob_all_events(n_failed, rates.fpr, rho)


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson interval for one conditional error rate.

    These intervals describe sampling uncertainty in the published confusion rows.
    They are not cluster-robust because APEX does not release the 60 task identifiers
    for the 747 validation criteria. The limitation is carried into the output.
    """
    if total <= 0:
        raise ValueError("total must be positive")
    p = successes / total
    den = 1.0 + z * z / total
    centre = (p + z * z / (2.0 * total)) / den
    half = z * math.sqrt(p * (1.0 - p) / total + z * z / (4.0 * total * total)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def partial_joint_probability(p_no_fn: float, p_all_fp: float, coupling: str) -> float:
    """Joint probability of the two arms needed to promote a Partial task.

    A Partial task passes only when every truly-met criterion avoids a false negative
    (event A) and every truly-failed criterion receives a false positive (event B).
    Their joint dependence is not published. Frechet bounds are therefore the only
    assumption-free bounds available from the two marginals.
    """
    if coupling == "frechet_lower":
        return max(0.0, p_no_fn + p_all_fp - 1.0)
    if coupling == "independent":
        return p_no_fn * p_all_fp
    if coupling == "frechet_upper":
        return min(p_no_fn, p_all_fp)
    raise ValueError(f"unknown arm coupling: {coupling}")


def partial_identification_bounds(
    rho_grid: tuple[float, ...] | None = None,
) -> dict:
    """Conservative outer bounds for each model's latent true Pass@1.

    The scan jointly varies all quantities unavailable in the paper:

    * pass, Zero, and Partial tasks may have different criteria counts;
    * Partial tasks may have any failed count ``f`` in ``1..k-1``;
    * FNR and FPR take their point estimate or either Wilson endpoint;
    * within-arm exchangeable correlation ``rho`` is scanned; and
    * dependence between the no-FN and all-FP arms uses Frechet lower,
      independence, and Frechet upper coupling.

    Within each rate/rho/coupling scenario, extrema over outcome-conditioned k and f
    are exact on the finite support. Combining those extrema across outcome groups
    ignores unpublished capacity constraints from the pooled k histogram, so the
    result is an *outer* identified set, not a claim of sharpness.
    """
    if rho_grid is None:
        rho_grid = tuple(sorted(set(np.linspace(0.0, 0.5, 51).tolist() + [0.0348])))

    rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)
    n_met = APEX_CONFUSION["true_met_graded_met"] + APEX_CONFUSION["true_met_graded_failed"]
    n_failed = APEX_CONFUSION["true_failed_graded_met"] + APEX_CONFUSION["true_failed_graded_failed"]
    fnr_lo, fnr_hi = wilson_interval(APEX_CONFUSION["true_met_graded_failed"], n_met)
    fpr_lo, fpr_hi = wilson_interval(APEX_CONFUSION["true_failed_graded_met"], n_failed)
    fnr_grid = {"lower": fnr_lo, "point": rates.fnr, "upper": fnr_hi}
    fpr_grid = {"lower": fpr_lo, "point": rates.fpr, "upper": fpr_hi}
    rate_pairs = [
        (f"fnr={fn_name}|fpr={fp_name}", JudgeErrorRates(fnr=fnr, fpr=fpr))
        for fn_name, fnr in fnr_grid.items()
        for fp_name, fpr in fpr_grid.items()
    ]
    couplings = ("frechet_lower", "independent", "frechet_upper")

    model_extrema = {
        name: {
            "model": name,
            "observed_pass1": observed,
            "lower": {"corrected_pass1": float("inf")},
            "upper": {"corrected_pass1": float("-inf")},
        }
        for name, observed, *_ in APEX_MODELS
    }
    envelope_by_rho: dict[str, dict[str, list[float]]] = {}

    for rho in rho_grid:
        rho_extrema = {name: [float("inf"), float("-inf")] for name, *_ in APEX_MODELS}
        for rate_label, scenario_rates in rate_pairs:
            destroy = {
                k: prob_true_pass_destroyed(k, scenario_rates, rho)
                for k in range(1, APEX_MAX_CRITERIA + 1)
            }
            promote_zero = {
                k: prob_true_fail_promoted(k, scenario_rates, rho)
                for k in range(1, APEX_MAX_CRITERIA + 1)
            }
            destroy_ext = {
                "min": min(destroy.items(), key=lambda kv: kv[1]),
                "max": max(destroy.items(), key=lambda kv: kv[1]),
            }
            zero_ext = {
                "min": min(promote_zero.items(), key=lambda kv: kv[1]),
                "max": max(promote_zero.items(), key=lambda kv: kv[1]),
            }

            for coupling in couplings:
                partial = {}
                for k in range(2, APEX_MAX_CRITERIA + 1):
                    for f in range(1, k):
                        p_no_fn = prob_no_event(k - f, scenario_rates.fnr, rho)
                        p_all_fp = prob_all_events(f, scenario_rates.fpr, rho)
                        partial[(k, f)] = partial_joint_probability(
                            p_no_fn, p_all_fp, coupling)
                partial_ext = {
                    "min": min(partial.items(), key=lambda kv: kv[1]),
                    "max": max(partial.items(), key=lambda kv: kv[1]),
                }

                # true = (observed - false_pass)/(1-destroy): its minimum combines
                # the smallest destruction with the largest promotion, and vice versa.
                for name, observed, _lo, _hi, zero_share, partial_share in APEX_MODELS:
                    candidates = []
                    for side, d_key, z_key, p_key in (
                        ("lower", "min", "max", "max"),
                        ("upper", "max", "min", "min"),
                    ):
                        pass_k, p_destroy = destroy_ext[d_key]
                        zero_k, p_zero = zero_ext[z_key]
                        (partial_k, failed_count), p_partial = partial_ext[p_key]
                        false_pass = zero_share * p_zero + partial_share * p_partial
                        corrected = (observed - false_pass) / (1.0 - p_destroy)
                        detail = {
                            "corrected_pass1": corrected,
                            "net_correction_pp": corrected - observed,
                            "rho": rho,
                            "rate_scenario": rate_label,
                            "fnr": scenario_rates.fnr,
                            "fpr": scenario_rates.fpr,
                            "arm_coupling": coupling,
                            "pass_k": pass_k,
                            "zero_k": zero_k,
                            "partial_k": partial_k,
                            "partial_failed_count": failed_count,
                            "p_destroy": p_destroy,
                            "p_promote_zero": p_zero,
                            "p_promote_partial": p_partial,
                            "false_pass_pp": false_pass,
                        }
                        candidates.append((side, detail))

                    for side, detail in candidates:
                        corrected = detail["corrected_pass1"]
                        better = (
                            corrected < model_extrema[name][side]["corrected_pass1"]
                            if side == "lower"
                            else corrected > model_extrema[name][side]["corrected_pass1"]
                        )
                        if better:
                            model_extrema[name][side] = detail
                        rho_extrema[name][0] = min(rho_extrema[name][0], corrected)
                        rho_extrema[name][1] = max(rho_extrema[name][1], corrected)

        envelope_by_rho[f"{rho:.4f}"] = {
            name: [float(bounds[0]), float(bounds[1])]
            for name, bounds in rho_extrema.items()
        }

    rows = []
    for name, observed, *_ in APEX_MODELS:
        row = model_extrema[name]
        lo_corr = row["lower"]["net_correction_pp"]
        hi_corr = row["upper"]["net_correction_pp"]
        row["correction_sign_identified"] = (
            "upward" if lo_corr > 0 else "downward" if hi_corr < 0 else "not_identified"
        )
        rows.append(row)

    pair_bounds = []
    for leader, trailer in zip(rows, rows[1:]):
        gap_lo = leader["lower"]["corrected_pass1"] - trailer["upper"]["corrected_pass1"]
        gap_hi = leader["upper"]["corrected_pass1"] - trailer["lower"]["corrected_pass1"]
        pair_bounds.append({
            "pair": f"{leader['model']} - {trailer['model']}",
            "observed_gap_pp": leader["observed_pass1"] - trailer["observed_pass1"],
            "outer_gap_bounds_pp": [gap_lo, gap_hi],
            "ordering_identified": gap_lo > 0.0,
        })

    return {
        "estimand": "latent true task Pass@1 under the published criterion confusion rates",
        "bound_type": "conservative outer bounds; not sharp identified bounds",
        "rate_scenarios": {
            "fnr": fnr_grid,
            "fpr": fpr_grid,
            "interval_note": (
                "Wilson row-wise intervals; not cluster-robust because criterion-to-task "
                "membership for the APEX validation panel is not released"
            ),
        },
        "rho_grid": list(rho_grid),
        "rho_scope": "0 to 0.5 sensitivity range; not an empirically identified support",
        "arm_couplings": list(couplings),
        "outcome_conditioned_support": {
            "pass_k": [1, APEX_MAX_CRITERIA],
            "zero_k": [1, APEX_MAX_CRITERIA],
            "partial_k": [2, APEX_MAX_CRITERIA],
            "partial_failed_count": "1..k-1",
        },
        "models": rows,
        "adjacent_pair_bounds": pair_bounds,
        "envelope_by_rho": envelope_by_rho,
        "identified_claims": {
            "every_score_moves_up": all(r["correction_sign_identified"] == "upward" for r in rows),
            "ranking_preserved": all(p["ordering_identified"] for p in pair_bounds),
            "unique_rho_threshold": False,
        },
        "unidentified_inputs": [
            "criteria count conditional on model and observed outcome",
            "failed-criterion count within Partial tasks",
            "within-task judge-error correlation",
            "coupling between false-negative and false-positive arms",
            "task-clustered uncertainty of the published confusion rates",
        ],
    }


# --------------------------------------------------------------------------
# Criteria-count distribution
# --------------------------------------------------------------------------

def reconstruct_k_distribution(
    n_tasks: int = APEX_N_TASKS,
    mean_k: float = APEX_MEAN_CRITERIA,
    k1: int = APEX_TASKS_WITH_1_CRITERION,
    k2: int = APEX_TASKS_WITH_2_CRITERIA,
    kmax: int = APEX_MAX_CRITERIA,
) -> dict[int, float]:
    """Maximum-entropy k-distribution consistent with every published pin.

    APEX-Agents publishes the mean (4.06), the counts at k=1 and k=2, and the
    support (1..10). It does not publish the full histogram. This returns the
    maximum-entropy distribution over k in 3..kmax that reproduces the residual
    task count and the residual criteria mass exactly, so no unpublished shape
    assumption is smuggled in beyond maximum entropy.
    """
    rest_tasks = n_tasks - k1 - k2
    rest_mass = mean_k * n_tasks - (1 * k1 + 2 * k2)
    target_mean = rest_mass / rest_tasks
    support = np.arange(3, kmax + 1, dtype=float)
    if not support[0] <= target_mean <= support[-1]:
        raise ValueError(f"target mean {target_mean:.3f} outside support {support[0]}..{support[-1]}")

    # Exponential-tilt the uniform distribution until its mean hits the target.
    def mean_at(theta: float) -> float:
        w = np.exp(theta * support)
        return float((w * support).sum() / w.sum())

    lo, hi = -5.0, 5.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mean_at(mid) < target_mean:
            lo = mid
        else:
            hi = mid
    theta = 0.5 * (lo + hi)
    w = np.exp(theta * support)
    w = w / w.sum()

    dist = {1: k1 / n_tasks, 2: k2 / n_tasks}
    for k, p in zip(support.astype(int), w):
        dist[int(k)] = float(p) * rest_tasks / n_tasks
    return dist


# --------------------------------------------------------------------------
# Model-level propagation
# --------------------------------------------------------------------------

@dataclass
class ModelPropagation:
    name: str
    observed_pass: float
    published_ci: tuple[float, float]
    zero_share: float
    partial_share: float
    true_pass: float = 0.0
    false_fail_pp: float = 0.0
    false_pass_pp: float = 0.0
    net_bias_pp: float = 0.0
    partial_f_assumption: str = ""
    extras: dict = field(default_factory=dict)


def propagate_model(
    name: str,
    observed_pass: float,
    published_ci: tuple[float, float],
    zero_share: float,
    partial_share: float,
    rates: JudgeErrorRates,
    k_dist: dict[int, float],
    rho: float = 0.0,
    partial_f: str = "uniform",
) -> ModelPropagation:
    """Invert observed Pass@1 to a judge-error-corrected true pass rate.

    observed_pass = true_pass * (1 - P(destroyed)) + failing_mass * P(promoted)

    The destruction term is averaged over the published criteria-count distribution.
    The promotion term needs the number of truly-failed criteria per failing task,
    which APEX does not publish. Table 5 splits failing tasks into Zero (no criteria
    met, so every criterion is failed) and Partial (at least one met, at least one
    failed). `partial_f` selects how the failed count is filled in within Partial:

      "one"     every partial task misses exactly one criterion -- the upper bound
                on false passes, since P(promoted) falls geometrically in f
      "uniform" the failed count is uniform on 1..k-1 -- the central case
    """
    p_destroy = sum(p * prob_true_pass_destroyed(k, rates, rho) for k, p in k_dist.items())

    # A Zero task has every criterion truly failed, so promotion needs only false
    # positives. A Partial task also carries truly-met criteria, and a false negative on
    # any of them blocks the promotion -- so both factors apply.
    p_promote_zero = sum(p * prob_true_fail_promoted(k, rates, rho) for k, p in k_dist.items())

    def promote_partial(k: int, f: int) -> float:
        return prob_true_fail_promoted(f, rates, rho) * prob_no_event(k - f, rates.fnr, rho)

    if partial_f == "one":
        total = sum(p * promote_partial(k, 1) for k, p in k_dist.items() if k >= 2)
        renorm = sum(p for k, p in k_dist.items() if k >= 2)
        p_promote_partial = total / renorm if renorm else 0.0
    elif partial_f == "uniform":
        total = 0.0
        for k, p in k_dist.items():
            if k < 2:
                continue  # a 1-criterion task cannot be partial
            fs = list(range(1, k))
            total += p * sum(promote_partial(k, f) for f in fs) / len(fs)
        renorm = sum(p for k, p in k_dist.items() if k >= 2)
        p_promote_partial = total / renorm if renorm else 0.0
    else:
        raise ValueError(f"unknown partial_f: {partial_f}")

    false_pass_pp = zero_share * p_promote_zero + partial_share * p_promote_partial
    true_pass = (observed_pass - false_pass_pp) / (1.0 - p_destroy)
    false_fail_pp = true_pass * p_destroy

    return ModelPropagation(
        name=name,
        observed_pass=observed_pass,
        published_ci=published_ci,
        zero_share=zero_share,
        partial_share=partial_share,
        true_pass=true_pass,
        false_fail_pp=false_fail_pp,
        false_pass_pp=false_pass_pp,
        net_bias_pp=true_pass - observed_pass,
        partial_f_assumption=partial_f,
        extras={"p_destroy": p_destroy, "p_promote_zero": p_promote_zero,
                "p_promote_partial": p_promote_partial},
    )


def bootstrap_rates(
    confusion: dict[str, int], n_boot: int, seed: int
) -> list[JudgeErrorRates]:
    """Resample the confusion matrix. Row totals are fixed by the true expert label,
    so each row is an independent binomial rather than one multinomial over cells."""
    rng = np.random.default_rng(seed)
    n_met = confusion["true_met_graded_met"] + confusion["true_met_graded_failed"]
    n_failed = confusion["true_failed_graded_met"] + confusion["true_failed_graded_failed"]
    fn = rng.binomial(n_met, confusion["true_met_graded_failed"] / n_met, n_boot)
    fp = rng.binomial(n_failed, confusion["true_failed_graded_met"] / n_failed, n_boot)
    return [JudgeErrorRates(fnr=a / n_met, fpr=b / n_failed) for a, b in zip(fn, fp)]


# --------------------------------------------------------------------------
# Pairwise resolution
# --------------------------------------------------------------------------

def differential_exposure_breakeven(
    obs_gap_pp: float, rates: JudgeErrorRates, k_dist: dict[int, float], rho: float = 0.0
) -> dict:
    """How much differential judge-error exposure would erase an observed gap?

    Judge error is common-mode: both models are graded by the same judge, so the
    level bias largely cancels in a difference. A ranking only moves if the two
    models differ in *exposure* -- if the tasks model A passes carry more criteria
    than the tasks model B passes, A loses more true passes to false fails.

    This returns the difference in mean criteria-per-passed-task that would be
    needed to close `obs_gap_pp`, which is the quantity a follow-up study has to
    measure. APEX does not publish per-model pass-k profiles.
    """
    ks = sorted(k_dist)
    destroy = {k: prob_true_pass_destroyed(k, rates, rho) for k in ks}
    baseline = sum(k_dist[k] * destroy[k] for k in ks)

    # Sweep a shift in the mean criteria-per-passed-task for the leading model.
    rows = []
    for k_lead in ks:
        for k_trail in ks:
            d_lead, d_trail = destroy[k_lead], destroy[k_trail]
            # True gap implied if the leader's passes sit at k_lead and the trailer's at k_trail.
            # obs = true * (1 - destroy); invert each side at its own exposure.
            rows.append({
                "k_leader": k_lead,
                "k_trailer": k_trail,
                "delta_k": k_lead - k_trail,
                "destroy_leader": d_lead,
                "destroy_trailer": d_trail,
                "gap_inflation_factor": (1 - d_trail) / (1 - d_lead),
            })
    return {"baseline_destroy": baseline, "grid": rows, "observed_gap_pp": obs_gap_pp}


def analyze_pair(
    a: ModelPropagation, b: ModelPropagation, rate_draws: list[JudgeErrorRates],
    k_dist: dict[int, float], rho: float = 0.0, partial_f: str = "uniform",
) -> dict:
    """Distribution of the corrected gap between two models under judge-error uncertainty."""
    gaps = []
    for rates in rate_draws:
        pa = propagate_model(a.name, a.observed_pass, a.published_ci, a.zero_share,
                             a.partial_share, rates, k_dist, rho, partial_f)
        pb = propagate_model(b.name, b.observed_pass, b.published_ci, b.zero_share,
                             b.partial_share, rates, k_dist, rho, partial_f)
        gaps.append(pa.true_pass - pb.true_pass)
    gaps = np.array(gaps)
    return {
        "pair": f"{a.name} - {b.name}",
        "observed_gap_pp": a.observed_pass - b.observed_pass,
        "corrected_gap_mean_pp": float(gaps.mean()),
        "corrected_gap_p2_5": float(np.percentile(gaps, 2.5)),
        "corrected_gap_p97_5": float(np.percentile(gaps, 97.5)),
        "judge_only_sd_pp": float(gaps.std(ddof=1)),
        "published_ci_overlap": not (a.published_ci[0] > b.published_ci[1]
                                     or b.published_ci[0] > a.published_ci[1]),
    }


# --------------------------------------------------------------------------
# RuVerBench fast-lane gate diagnosis
# --------------------------------------------------------------------------

def diagnose_fast_lane_gap(
    fast_lane_categories: dict[str, dict],
    published: dict[str, float],
    n_boot: int = 200_000,
    seed: int = 20260831,
) -> dict:
    """Is the fast lane's category-macro BAcc consistent with the published value?

    The observed macro BAcc came from 77 criteria spread over four categories. Under
    the null that this judge performs at the published per-category rate, we resample
    the fast lane's own per-category positive/negative counts and ask how often the
    macro BAcc lands at or above what was observed. A large p-value means the gap is
    sampling noise on a small, easy draw, not a protocol or parsing difference.
    """
    rng = np.random.default_rng(seed)
    cats, n_pos, n_neg, rate = [], [], [], []
    for name, m in fast_lane_categories.items():
        key = name.lower()
        if key not in published:
            continue
        cats.append(name)
        n_pos.append(m["tp"] + m["fn"])
        n_neg.append(m["tn"] + m["fp"])
        rate.append(published[key] / 100.0)

    n_pos_a = np.array(n_pos); n_neg_a = np.array(n_neg); rate_a = np.array(rate)
    observed = float(np.mean([
        0.5 * (m["tp"] / (m["tp"] + m["fn"]) + m["tn"] / (m["tn"] + m["fp"]))
        for name, m in fast_lane_categories.items() if name.lower() in published
    ]))

    # Under H0 assume the published category BAcc splits symmetrically into TPR = TNR.
    tp = rng.binomial(n_pos_a, rate_a, size=(n_boot, len(cats)))
    tn = rng.binomial(n_neg_a, rate_a, size=(n_boot, len(cats)))
    macro = (0.5 * (tp / n_pos_a + tn / n_neg_a)).mean(axis=1)
    p_value = float((macro >= observed).mean())

    return {
        "categories": cats,
        "n_positive": n_pos,
        "n_negative": n_neg,
        "published_category_bacc": [100 * r for r in rate],
        "observed_macro_bacc": 100 * observed,
        "published_macro_bacc": 100 * float(rate_a.mean()),
        "gap_pp": 100 * (observed - float(rate_a.mean())),
        "null_macro_mean": 100 * float(macro.mean()),
        "null_macro_p2_5": 100 * float(np.percentile(macro, 2.5)),
        "null_macro_p97_5": 100 * float(np.percentile(macro, 97.5)),
        "p_value_one_sided": p_value,
        "n_boot": n_boot,
        "interpretation": (
            "consistent with sampling noise on a small easy draw"
            if p_value > 0.05 else
            "not explained by sampling; diagnose prompt, snapshot, or parsing"
        ),
    }


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------

def run_analysis(
    rho_grid: tuple[float, ...] = (0.0, 0.1, 0.25, 0.5),
    n_boot: int = 20_000,
    seed: int = 20260831,
    fast_lane_path: Path | None = None,
) -> dict:
    rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)
    k_dist = reconstruct_k_distribution()
    draws = bootstrap_rates(APEX_CONFUSION, n_boot, seed)

    results: dict = {
        "source": {
            "confusion": APEX_CONFUSION_SOURCE,
            "models": APEX_MODELS_SOURCE,
            "human_reference": (
                "RuVerBench (arXiv:2606.29920) Section 3.2: two independent human "
                "label sets agree on 90.4% of rubrics, Cohen's kappa = 0.808"
            ),
        },
        "point_rates": {"fnr": rates.fnr, "fpr": rates.fpr,
                        "n_true_met": 212, "n_true_failed": 535},
        "k_distribution": k_dist,
        "k_distribution_note": (
            "Maximum-entropy fill over k=3..10 pinned to the published mean 4.06, "
            "92 tasks at k=1 and 79 at k=2. APEX does not publish the full histogram."
        ),
        "conditional_amplification": {},
        "models": {},
        "pairs": {},
        "caution_threshold": {},
        "partial_identification": {},
    }

    # Assumption-free layer: the amplification conditional on k, no reconstruction needed.
    for rho in rho_grid:
        results["conditional_amplification"][f"rho={rho}"] = {
            "true_pass_destroyed": {k: prob_true_pass_destroyed(k, rates, rho)
                                    for k in range(1, APEX_MAX_CRITERIA + 1)},
            "true_fail_promoted": {f: prob_true_fail_promoted(f, rates, rho)
                                   for f in range(1, 6)},
        }

    for rho in rho_grid:
        for partial_f in ("uniform", "one"):
            key = f"rho={rho}|partial_f={partial_f}"
            props = [
                propagate_model(n, p, (lo, hi), z, pa, rates, k_dist, rho, partial_f)
                for n, p, lo, hi, z, pa in APEX_MODELS
            ]
            # Judge-error uncertainty on each level, from the bootstrapped confusion matrix.
            rows = []
            for base, (n, p, lo, hi, z, pa) in zip(props, APEX_MODELS):
                tp = np.array([
                    propagate_model(n, p, (lo, hi), z, pa, r, k_dist, rho, partial_f).true_pass
                    for r in draws
                ])
                rows.append({
                    "model": n,
                    "observed_pass1": p,
                    "published_ci": [lo, hi],
                    "published_ci_halfwidth_pp": (hi - lo) / 2,
                    "corrected_pass1": base.true_pass,
                    "net_bias_pp": base.net_bias_pp,
                    "false_fail_pp": base.false_fail_pp,
                    "false_pass_pp": base.false_pass_pp,
                    "judge_ci": [float(np.percentile(tp, 2.5)), float(np.percentile(tp, 97.5))],
                    "judge_only_halfwidth_pp": float(
                        (np.percentile(tp, 97.5) - np.percentile(tp, 2.5)) / 2),
                })
            results["models"][key] = rows

            if partial_f == "uniform":
                pairs = []
                for i in range(len(props) - 1):
                    pairs.append(analyze_pair(props[i], props[i + 1], draws[:2000],
                                              k_dist, rho, partial_f))
                results["pairs"][key] = pairs

    # Retain the old point scenario for reproducibility, but do not interpret it as
    # an identified correction. The outer bounds below are the headline result.
    base_rows = results["models"]["rho=0.0|partial_f=uniform"]
    level_bias = [abs(r["net_bias_pp"]) for r in base_rows]
    gap_shift = [abs(p["corrected_gap_mean_pp"] - p["observed_gap_pp"])
                 for p in results["pairs"]["rho=0.0|partial_f=uniform"]]
    results["caution_threshold"] = {
        "paper_stated_pp": APEX_STATED_CAUTION_PP,
        "median_level_bias_pp": float(np.median(level_bias)),
        "max_level_bias_pp": float(np.max(level_bias)),
        "median_pairwise_gap_shift_pp": float(np.median(gap_shift)),
        "max_pairwise_gap_shift_pp": float(np.max(gap_shift)),
        "scenario_only": True,
        "verdict": (
            "Illustrative only: this result assumes a common unconditional k distribution, "
            "a uniform failed-count distribution for Partial tasks, rho=0, and independent "
            "false-negative/false-positive arms. It is not identified by released APEX data."
        ),
    }

    results["partial_identification"] = partial_identification_bounds()

    if fast_lane_path and fast_lane_path.exists():
        fl = json.loads(fast_lane_path.read_text())
        dr = fl["metrics"]["deepresearch"]
        results["fast_lane_gate"] = diagnose_fast_lane_gap(
            dr["category_metrics"],
            {k: v for k, v in RUVERBENCH_GPT54_DR.items() if k != "overall"},
            seed=seed,
        )
        results["fast_lane_gate"]["reported_overall_in_paper"] = RUVERBENCH_GPT54_DR["overall"]
        results["fast_lane_gate"]["best_model_on_full_board"] = RUVERBENCH_BEST_DR_OVERALL
        results["fast_lane_gate"]["human_human_agreement"] = RUVERBENCH_HUMAN_AGREEMENT
        results["fast_lane_gate"]["human_human_kappa"] = RUVERBENCH_HUMAN_KAPPA

    return results


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, default=Path("artifacts/apex_propagation"))
    ap.add_argument("--fast-lane", type=Path, default=Path("artifacts/fast_lane_preliminary.json"))
    ap.add_argument("--n-boot", type=int, default=20_000)
    ap.add_argument("--seed", type=int, default=20260831)
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    results = run_analysis(n_boot=args.n_boot, seed=args.seed, fast_lane_path=args.fast_lane)
    out = args.out_dir / "apex_propagation.json"
    out.write_text(json.dumps(results, indent=2, default=float))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
