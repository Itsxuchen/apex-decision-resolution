"""P0 checks linking coverage, aggregation, identification, and paired inference.

This module is intentionally an audit layer over the existing analyses.  It makes no
API calls.  It answers the five reviewer-facing questions that cannot be resolved by
the nominal-95% tables alone:

* Does the StratPPI width advantage survive empirical coverage matching?
* Does JudgmentBench's paired precision survive a fixed weighting grain?
* Does additive item attainment resolve a contrast that conjunction does not?
* Which APEX LP conclusions survive an explicit assumption ladder?
* What finite-population interval is valid for paired trinary task differences?
"""

from __future__ import annotations

import argparse
from functools import lru_cache
import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from src.apex_joint_lp import ROUNDING_HALF_WIDTH, joint_feasibility_bounds
from src.disclosure_value import HEADLINE_RHO, ladder, summarise
from src.fellowship_evidence_synthesis import (
    RUNS,
    exact_hypergeometric_total_interval,
    load_population,
    run_coverage_width_frontier,
)
from src.judgmentbench_paired_gap import analyze, load_aligned_blocks


def four_state_error_contract(alpha: float = 0.05) -> dict:
    """State the guarantee induced by one valid confidence set.

    The decision rule itself is deterministic.  Its error control comes entirely from
    the coverage property of the confidence set supplied to it.  Keeping that distinction
    explicit prevents a retrospective Monte Carlo coverage screen from being described as
    an exact or prospective guarantee.
    """
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must lie strictly between zero and one")
    return {
        "alpha": alpha,
        "decision_regions": {
            "A_better": "L_Delta > delta_0",
            "B_better": "U_Delta < -delta_0",
            "equivalent": "[L_Delta,U_Delta] is contained in [-delta_0,+delta_0]",
            "unresolved": "otherwise",
        },
        "directional_error_targets": {
            "A_better": "P(declare A better when Delta <= delta_0) <= alpha",
            "B_better": "P(declare B better when Delta >= -delta_0) <= alpha",
            "equivalent": "P(declare equivalent when |Delta| > delta_0) <= alpha",
        },
        "unified_implication": (
            "If C has uniform coverage P(Delta in C) >= 1-alpha under the declared "
            "sampling design, every incorrect non-unresolved declaration implies Delta "
            "is not in C; hence P(any wrong resolved declaration) <= alpha."
        ),
        "equivalence_note": (
            "Requiring a two-sided 1-alpha confidence interval to fit inside the equivalence "
            "band is conservative relative to the conventional alpha-level TOST construction."
        ),
        "conditioning_boundary": (
            "The bound is unconditional over registered audit samples, conditional on fixed "
            "benchmark outputs and observed expert labels. It is not P(wrong | resolved) <= alpha "
            "and does not automatically cover resampling experts or agent runs."
        ),
        "outcome_support": (
            "The implemented trinary interval requires one fixed binary task verdict per arm: "
            "D_t in {-1,0,1}. Means over repeated runs or Mean Criteria require a different, "
            "support-appropriate interval; counting criteria or runs as independent tasks is invalid."
        ),
        "sequential_note": (
            "Repeatedly inspecting pointwise intervals and stopping at the first resolved "
            "look does not preserve this guarantee. Use one pre-specified terminal budget, "
            "an alpha-spending plan over fixed looks, or an anytime-valid confidence sequence."
        ),
        "evidence_classes": {
            "exact_design_based": (
                "A finite-population interval whose coverage is proved uniformly under the "
                "registered probability-sampling design transfers the alpha guarantee to "
                "the four-state decision."
            ),
            "empirical_coverage_gate": (
                "Monte Carlo coverage in 93%-97% with an outer interval containing 95% is a "
                "screening criterion, not a mathematical or prospective coverage guarantee."
            ),
        },
    }


def expert_reference_contract() -> dict:
    """Define the observed-panel and protocol-replication targets separately."""
    return {
        "observed_panel_estimand": (
            "Delta^(3,obs): paired benchmark gap after the pre-specified majority vote of "
            "the three experts actually assigned to every audited criterion."
        ),
        "protocol_replication_estimand": (
            "The distribution of Delta^(3,P) and the final decision over a fresh three-expert "
            "panel P sampled from the registered qualified-expert population."
        ),
        "stability_target": (
            "P_Pnew{Decision^(3,Pnew) differs from Decision^(3,observed)} and the corresponding "
            "panel-to-panel variance in the paired gap."
        ),
        "directly_estimable_target": (
            "A probability-sampled repeat subset estimates task-verdict panel mismatch and the "
            "mean change in paired task contributions under the registered panel protocol."
        ),
        "design": (
            "Use one primary three-expert panel on all audited tasks and assign a probability "
            "sample of tasks to an independent second three-expert panel; retain individual "
            "labels, panel identifiers, expert identifiers, time, and pre-adjudication responses."
        ),
        "identification_boundary": (
            "One observed three-person majority can measure within-panel disagreement but cannot "
            "nonparametrically identify fresh-panel decision stability. Even one independent "
            "second panel on a task subset does not identify the joint distribution of a full "
            "benchmark decision. That requires cross-task panel-dependence assumptions or "
            "additional full-panel replications. Population exchangeability alone is insufficient."
        ),
        "variance_boundary": (
            "Task, judge, expert-panel, and agent-run uncertainty are variance facets with "
            "interactions and covariances; they must not be added as four scalar uncertainties "
            "without an orthogonality model."
        ),
    }


def cost_resolution_contract() -> dict:
    """Define the operational cost target without using criterion count as cost."""
    return {
        "primary_cost_unit": "observed expert minutes, converted to dollars using recorded rates",
        "components": [
            "independent expert labeling time",
            "adjudication time when invoked",
            "quality-control and rework time",
            "judge/API cost and wall-clock latency reported separately",
        ],
        "target": (
            "C_star is the minimum measured expert cost among pre-specified budgets at which a "
            "method makes a valid non-unresolved decision and passes bias, coverage, and reference-"
            "stability gates. If no budget qualifies, the result remains unresolved."
        ),
        "sequential_boundary": (
            "A data-dependent first-crossing cost is valid only with an alpha-spending design or "
            "an anytime-valid confidence sequence; pointwise confidence intervals are insufficient."
        ),
    }


def fellowship_design_contract() -> dict:
    """Planning counts, not observed cost or a power calculation for APEX."""
    k = 4.06  # Published APEX-Agents planning average, not APEX-Accounting.
    pilot_low, pilot_high = (20 * arms * 3 * k for arms in (2, 3))
    reference = 80 * 2 * 3 * k
    repeat = 20 * 2 * 3 * k
    return {
        "status": "proposed; contingent on expert access and throughput",
        "fixed_runs_per_arm_task": 1,
        "pilot_tasks": 20,
        "pilot_arms": [2, 3],
        "heldout_tasks": 80,
        "repeat_paired_tasks": 20,
        "planning_mean_criteria": k,
        "pilot_judgments": [round(pilot_low), round(pilot_high)],
        "heldout_primary_judgments": round(reference),
        "repeat_panel_judgments": round(repeat),
        "total_judgments": [round(pilot_low + reference + repeat),
                            round(pilot_high + reference + repeat)],
        "full_480_primary_judgments": round(480 * 2 * 3 * k),
        "boundary": (
            "The 80-task fully labeled heldout subset is the finite population for core audit "
            "validation, not a certification of the 480-task leaderboard. Select size and pair "
            "before inspecting heldout labels. Record actual k and expert minutes; quality "
            "control and rework add cost. Small discordant counts may leave all budgets unresolved."
        ),
    }


@lru_cache(maxsize=None)
def paired_trinary_finite_population_interval(
    population_size: int,
    sample_size: int,
    observed_positive: int,
    observed_negative: int,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """A finite-population-valid interval for mean paired difference.

    For task contributions ``D_t in {-1, 0, +1}``, the estimand is
    ``Delta=(N_plus-N_minus)/N``.  We invert two exact hypergeometric laws at
    ``1-alpha/2`` and intersect their Cartesian product with the multinomial
    capacity constraints.  Bonferroni gives joint coverage at least ``1-alpha``.

    This construction uses the paired trinary outcome rather than subtracting two
    unrelated arm intervals.  It is conservative and is *not* claimed to be the
    shortest multivariate-hypergeometric confidence set.
    """
    if observed_positive < 0 or observed_negative < 0:
        raise ValueError("observed category counts must be nonnegative")
    if observed_positive + observed_negative > sample_size:
        raise ValueError("positive and negative sample counts exceed sample size")
    plus_lo, plus_hi = exact_hypergeometric_total_interval(
        population_size, sample_size, observed_positive, alpha / 2.0
    )
    minus_lo, minus_hi = exact_hypergeometric_total_interval(
        population_size, sample_size, observed_negative, alpha / 2.0
    )
    feasible = [
        (n_plus, n_minus)
        for n_plus in range(plus_lo, plus_hi + 1)
        for n_minus in range(minus_lo, minus_hi + 1)
        if n_plus + n_minus <= population_size
        and n_plus >= observed_positive
        and n_minus >= observed_negative
        and population_size - n_plus - n_minus
        >= sample_size - observed_positive - observed_negative
    ]
    if not feasible:
        raise RuntimeError("paired finite-population confidence set is empty")
    values = [(n_plus - n_minus) / population_size for n_plus, n_minus in feasible]
    return float(min(values)), float(max(values))


def exact_paired_interval_coverage(
    population_size: int,
    sample_size: int,
    n_positive: int,
    n_negative: int,
    alpha: float = 0.05,
) -> float:
    """Enumerate the multivariate-hypergeometric coverage of the paired interval."""
    n_zero = population_size - n_positive - n_negative
    if min(n_positive, n_negative, n_zero) < 0:
        raise ValueError("population category counts are infeasible")
    denominator = float(math.comb(population_size, sample_size))
    truth = (n_positive - n_negative) / population_size
    coverage = 0.0
    for x_positive in range(min(sample_size, n_positive) + 1):
        for x_negative in range(min(sample_size - x_positive, n_negative) + 1):
            x_zero = sample_size - x_positive - x_negative
            if x_zero < 0 or x_zero > n_zero:
                continue
            probability = (
                math.comb(n_positive, x_positive)
                * math.comb(n_negative, x_negative)
                * math.comb(n_zero, x_zero)
                / denominator
            )
            lo, hi = paired_trinary_finite_population_interval(
                population_size,
                sample_size,
                x_positive,
                x_negative,
                alpha,
            )
            if lo <= truth <= hi:
                coverage += probability
    return float(coverage)


def _lp_summary(label: str, result: dict, assumption_class: str) -> dict:
    summary = summarise(result)
    return {
        "scenario": label,
        "assumption_class": assumption_class,
        **summary,
        "solver_scenarios": result["solver_validation"]["scenarios"],
        "max_equality_residual": result["solver_validation"][
            "max_equality_abs_residual"
        ],
        "max_inequality_violation": result["solver_validation"][
            "max_inequality_violation"
        ],
    }


def lp_assumption_ladder() -> dict:
    """Run an explicit structural-to-parametric LP sensitivity ladder."""
    scenarios = [
        (
            "A published margins + k pins only",
            dict(
                rho_grid=(0.0,),
                include_rate_uncertainty=False,
                coupling="unrestricted",
                rounding_half_width=ROUNDING_HALF_WIDTH,
            ),
            "assumption-light LP relaxation",
        ),
        (
            "B point FNR/FPR, rho=0, Frechet",
            dict(
                rho_grid=(0.0,),
                include_rate_uncertainty=False,
                coupling="frechet",
                rounding_half_width=ROUNDING_HALF_WIDTH,
            ),
            "beta-binomial transitions; point rates",
        ),
        (
            "C Wilson rates + rho grid + Frechet",
            dict(
                rho_grid=(0.0, 0.0348, 0.05, 0.10, 0.25, 0.50),
                include_rate_uncertainty=True,
                coupling="frechet",
                rounding_half_width=ROUNDING_HALF_WIDTH,
            ),
            "declared primary sensitivity envelope",
        ),
        (
            "D C without printed-margin rounding",
            dict(
                rho_grid=(0.0, 0.0348, 0.05, 0.10, 0.25, 0.50),
                include_rate_uncertainty=True,
                coupling="frechet",
                rounding_half_width=0.0,
            ),
            "rounding sensitivity",
        ),
        (
            "E Wilson rates + rho grid + independent arms",
            dict(
                rho_grid=(0.0, 0.0348, 0.05, 0.10, 0.25, 0.50),
                include_rate_uncertainty=True,
                coupling="independent",
                rounding_half_width=ROUNDING_HALF_WIDTH,
            ),
            "stronger cross-arm dependence assumption",
        ),
    ]
    rows = []
    for label, kwargs, assumption_class in scenarios:
        result = joint_feasibility_bounds(**kwargs)
        rows.append(_lp_summary(label, result, assumption_class))

    disclosure_rows = []
    for row in ladder(HEADLINE_RHO):
        disclosure_rows.append(
            {
                **row,
                "interpretation": (
                    "Counterfactual constraint addition at disclosed rho=0.05; not an "
                    "observed return to data collection."
                ),
            }
        )
    return {
        "rows": rows,
        "incremental_disclosure": disclosure_rows,
        "sharpness": {
            "structural_theorem": (
                "The Frechet-Hoeffding conjunction bounds are sharp given criterion "
                "marginals and an unrestricted within-task copula."
            ),
            "fixed_lp_scenario": (
                "Each numerical endpoint is an attained optimum and therefore sharp for "
                "that declared finite LP relaxation."
            ),
            "sensitivity_envelope": (
                "The union over Wilson/rho/coupling scenarios is a conditional sensitivity "
                "set, not a nonparametric sharp identified set for the APEX data-generating process."
            ),
        },
    }


def plot_coverage_frontier(frontier: dict, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.8), sharey=True)
    labels = {"human_srs_exact": "Human SRS (exact)", "strat_ppi": "Frozen StratPPI"}
    colors = {"human_srs_exact": "#111827", "strat_ppi": "#16A34A"}
    for ax, match in zip(axes, frontier["matched_95"]):
        frac = match["budget_frac"]
        for method in labels:
            rows = sorted(
                [
                    row
                    for row in frontier["rows"]
                    if row["budget_frac"] == frac and row["method"] == method
                    and row["nominal_coverage"] <= 0.99
                ],
                key=lambda row: row["empirical_coverage"],
            )
            ax.plot(
                [row["empirical_coverage"] for row in rows],
                [row["mean_ci_width_pp"] for row in rows],
                marker="o",
                markersize=3,
                label=labels[method],
                color=colors[method],
            )
        ax.axvline(0.95, color="#64748B", linestyle="--", linewidth=1)
        ratio = match["strat_to_srs_width_ratio"]
        ax.set_title(f"{100 * frac:.0f}% audit: matched ratio {ratio:.3f}")
        ax.set_xlabel("Empirical coverage")
        ax.set_xlim(0.90, 1.002)
        ax.grid(alpha=0.18)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Mean confidence-interval width (pp)")
    axes[0].legend(frameon=False)
    fig.suptitle("RuVerBench DeepResearch Qwen: coverage–width frontier")
    fig.text(
        0.01,
        -0.01,
        "20 retrospective outer splits x 750 samples. Matched-95% widths use randomized mixing between adjacent interval procedures.",
        fontsize=9,
        color="#475569",
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_lp_ladder(result: dict, path: Path) -> None:
    rows = result["rows"]
    labels = [row["scenario"].split(" ", 1)[0] for row in rows]
    widths = [row["gap_width_mean_pp"] for row in rows]
    resolved = [row["ordering_identified"] for row in rows]
    fig, ax = plt.subplots(figsize=(9.2, 4.8))
    bars = ax.bar(labels, widths, color=["#CBD5E1", "#94A3B8", "#2563EB", "#60A5FA", "#16A34A"])
    ax.bar_label(bars, labels=[f"{value:.1f} pp\n{count}/7 resolved" for value, count in zip(widths, resolved)], padding=3)
    ax.set_ylabel("Mean adjacent-gap identified-set width (pp)")
    ax.set_xlabel("Assumption-ladder scenario (see report for definitions)")
    ax.set_ylim(0.0, max(widths) * 1.16)
    ax.set_title(
        "APEX numerical conclusions depend on declared transition restrictions", pad=16
    )
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.18)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def build_result() -> dict:
    dr_qwen = load_population(RUNS["DR Qwen-plus"])
    frontier = run_coverage_width_frontier(dr_qwen)
    judgment = analyze(load_aligned_blocks())
    lp = lp_assumption_ladder()
    paired_examples = []
    for budget in (24, 48, 96, 192):
        observed_positive = max(1, round(budget * 0.06))
        observed_negative = max(1, round(budget * 0.04))
        lo, hi = paired_trinary_finite_population_interval(
            480, budget, observed_positive, observed_negative
        )
        paired_examples.append(
            {
                "population_size": 480,
                "sample_size": budget,
                "observed_positive": observed_positive,
                "observed_negative": observed_negative,
                "interval_pp": [100.0 * lo, 100.0 * hi],
                "width_pp": 100.0 * (hi - lo),
                "illustrative_only": True,
            }
        )
    return {
        "decision_framework": four_state_error_contract(),
        "expert_reference": expert_reference_contract(),
        "cost_resolution": cost_resolution_contract(),
        "fellowship_design": fellowship_design_contract(),
        "coverage_width": frontier,
        "judgmentbench": judgment,
        "lp_assumption_ladder": lp,
        "paired_finite_population": {
            "estimand": "Delta=(N_plus-N_minus)/N for D_t in {-1,0,+1}",
            "method": "Bonferroni intersection of two exact hypergeometric inversions",
            "coverage_guarantee": "at least 1-alpha under simple random sampling without replacement",
            "optimality_boundary": "valid but conservative; not the shortest multivariate interval",
            "illustrative_intervals": paired_examples,
        },
        "publication_scope": {
            "public_only_paper": (
                "Supported as a bounded measurement-and-identification audit using RuVerBench, "
                "released APEX margins, JudgmentBench, exact paired design calculations, and a "
                "recommended release schema. It must not claim prospective expert-cost savings."
            ),
            "mercor_only_extension": (
                "Requires close-model paired APEX outputs, task-linked individual expert labels, "
                "an independent repeat-panel subset, observed expert time/cost, and a frozen "
                "prospective task or model-snapshot holdout."
            ),
        },
    }


def write_report(result: dict, path: Path) -> None:
    matched = result["coverage_width"]["matched_95"]
    judgment = result["judgmentbench"]
    lp_rows = result["lp_assumption_ladder"]["rows"]
    human = judgment["paired_gap"]["human"]
    design = judgment["paired_design"]
    lines = [
        "# P0 decision-resolution audit",
        "",
        "Reviewed 2026-09-05. Numerical experiments are unchanged; expert-reference, outcome-support "
        "and feasibility contracts are updated. See [readiness review](../../output/research_readiness_review.md).",
        "",
        "## Bottom line",
        "",
        "All five requested P0 checks are now implemented. The core paper survives, but one "
        "claim becomes narrower: StratPPI's favorable nominal-95% width ratio must be replaced "
        "by the coverage-matched number below. JudgmentBench confirms that pairing helps after "
        "holding the weighting grain fixed, while aggregation changes the contrast's sign and "
        "precision; both aggregations remain unresolved. The APEX theorem is structural; the numerical LP remains "
            "a conditional sensitivity exercise.",
            "",
            "## 1. Decision-validity contract",
            "",
            "Let `C=[L_Delta,U_Delta]` be a confidence set for the paired gap and fix the practical "
            "margin `delta_0` before inspecting outcomes. Declare A better if `L_Delta>delta_0`, "
            "B better if `U_Delta<-delta_0`, equivalent if `C` is contained in the equivalence "
            "band, and unresolved otherwise. If `C` has uniform `1-alpha` coverage under the "
            "declared design, any incorrect resolved declaration implies that the true gap is "
            "outside `C`; therefore the probability of any wrong resolved declaration is at most "
            "`alpha`. Using the same two-sided 95% interval for equivalence is conservative relative "
            "to a conventional 5% TOST.",
            "",
            "This guarantee applies to the exact paired-SRS interval under its registered finite-"
            "population design. The 93%-97% Monte Carlo coverage gate used for candidate methods is "
            "an empirical screen, not an exact or prospective guarantee. Repeatedly inspecting "
            "pointwise intervals and stopping at the first resolved budget would also invalidate "
            "the guarantee; a terminal budget, alpha-spending plan, or anytime-valid confidence "
            "sequence must be pre-specified.",
            "",
            four_state_error_contract()["conditioning_boundary"],
            "",
            four_state_error_contract()["outcome_support"],
            "",
            "## 2. Coverage-matched efficiency",
        "",
        "![Coverage-width frontier](../figures/coverage_width_frontier.png)",
        "",
        "| audit budget | exact SRS width at 95% empirical coverage | StratPPI width | ratio | reduction |",
        "|---:|---:|---:|---:|---:|",
    ]
    for row in matched:
        lines.append(
            f"| {100*row['budget_frac']:.0f}% | {row['human_srs_exact']['width_pp']:.2f} pp | "
            f"{row['strat_ppi']['width_pp']:.2f} pp | {row['strat_to_srs_width_ratio']:.3f} | "
            f"{row['strat_width_reduction_pct']:.1f}% |"
        )
    lines.extend(
        [
            "",
            "These values interpolate through randomized mixing of adjacent interval procedures "
            "that bracket 95% empirical coverage. They are a retrospective Pareto comparison on "
            "one fixed population—not a new prospective guarantee.",
            "",
            "## 3. JudgmentBench grain and aggregation audit",
            "",
            "![JudgmentBench aggregation and grain audit](../figures/judgmentbench_paired_gap.png)",
            "",
            f"At the task-uniform grain, the paired/unpaired SE ratio is "
            f"{design['paired_to_unpaired_se_ratio']:.3f}; at the block-weighted grain with task-"
            f"cluster sandwich SEs, it is "
            f"{design['block_weighted']['paired_to_unpaired_se_ratio']:.3f}. The covariance benefit "
            "therefore survives a like-for-like comparison.",
            "",
            f"For human annotations, the task-uniform Mean Criteria gap is "
            f"{human['task_uniform_mean_criteria_gap_pp']:+.2f} pp with bootstrap interval "
            f"[{human['task_cluster_bootstrap95_mean_criteria_gap_pp'][0]:+.2f}, "
            f"{human['task_cluster_bootstrap95_mean_criteria_gap_pp'][1]:+.2f}], whereas the strict "
            f"conjunction gap is {human['task_uniform_pass_gap_pp']:+.2f} pp "
            f"[{human['task_cluster_bootstrap95_pass_gap_pp'][0]:+.2f}, "
            f"{human['task_cluster_bootstrap95_pass_gap_pp'][1]:+.2f}]. This is direct evidence "
            "that the aggregation rule changes the direction and precision of the same paired "
            "contrast in this adjacent domain. Both intervals include zero, so neither rule "
            "resolves the human contrast, and the result does not establish that conjunction is "
            "universally worse.",
            "",
            "## 4. LP assumption ladder and sharpness",
            "",
            "![LP assumption ladder](../figures/lp_assumption_ladder.png)",
            "",
            "| scenario | mean gap width | correction signs identified | adjacent orderings identified |",
            "|---|---:|---:|---:|",
        ]
    )
    for row in lp_rows:
        lines.append(
            f"| {row['scenario']} | {row['gap_width_mean_pp']:.2f} pp | "
            f"{row['sign_identified']}/{row['n_models']} | "
            f"{row['ordering_identified']}/{row['n_pairs']} |"
        )
    sharp = result["lp_assumption_ladder"]["sharpness"]
    lines.extend(
        [
            "",
            f"- Structural sharpness: {sharp['structural_theorem']}",
            f"- Numerical sharpness: {sharp['fixed_lp_scenario']}",
            f"- Boundary: {sharp['sensitivity_envelope']}",
            "",
            "## 5. Paired finite-population inference",
            "",
            "For a probability sample of paired task differences, write the finite population as "
            "counts `(N_plus, N_minus, N_zero)`. The implemented interval inverts exact "
            "hypergeometric laws for `N_plus` and `N_minus` at `1-alpha/2`, intersects them with "
            "the shared population-capacity constraints, and maps the feasible pairs to "
            "`Delta=(N_plus-N_minus)/N`. Bonferroni guarantees at least `1-alpha` coverage under "
            "sampling without replacement. It is conservative, but unlike subtracting two arm "
            "intervals it preserves the paired trinary estimand.",
            "",
            "## 6. Expert-reference and cost contracts",
            "",
            "The current three-expert majority defines `Delta^(3,obs)`, conditional on the panel "
            "that was actually assigned. It measures within-panel disagreement but does not, by "
            "itself, propagate fresh-panel uncertainty. The fellowship design therefore assigns "
            "all audited tasks to a primary three-expert panel and a probability sample of tasks "
            "to an independent second three-expert panel. The repeated subset directly estimates "
            "task-verdict mismatch and mean paired-contribution changes. Full-benchmark decision-"
            "flip probabilities remain model-dependent unless cross-task panel dependence is "
            "identified through additional replication; exchangeability alone does not suffice.",
            "",
            "The proposed core uses 20 calibration tasks, 80 fully primary-labeled heldout paired "
            "tasks and a 20-task repeat-panel subset: approximately 2,923–3,167 individual criterion "
            "ratings at APEX-Agents' planning mean k=4.06, before QC/rework. The 80-task reference "
            "supports protocol validation on that subset, not certification of the 480-task board. "
            "A full 480-task primary reference alone would require about 11,693 ratings.",
            "",
            "Cost is observed expert minutes (plus adjudication and quality-control time), not the "
            "number of criteria. `C_star` is the lowest measured cost among pre-specified budgets "
            "that produces a valid non-unresolved decision and passes the coverage, bias, and "
            "reference-stability gates. Judge/API spend and latency are reported separately.",
            "",
            "## Interpretation boundary",
            "",
            "RuVerBench remains cross-fitted retrospective screening because method choices were "
            "adapted after inspecting the release. JudgmentBench remains an adjacent-domain "
            "stress test with constructed quality arms. APEX results remain partial-identification "
            "statements based on released margins. None of these analyses establishes expert-hour "
            "savings, a rank reversal, or prospective transport to Mercor.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path("artifacts/reports/p0_resolution_analysis.json"),
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("artifacts/reports/p0_resolution_analysis.md"),
    )
    args = parser.parse_args()
    result = build_result()
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    plot_coverage_frontier(
        result["coverage_width"], Path("artifacts/figures/coverage_width_frontier.png")
    )
    plot_lp_ladder(
        result["lp_assumption_ladder"], Path("artifacts/figures/lp_assumption_ladder.png")
    )
    # Regenerate the expanded JudgmentBench figure/report from the same aligned blocks.
    from src.judgmentbench_paired_gap import plot_result, write_report as write_jb_report

    blocks = load_aligned_blocks()
    plot_result(result["judgmentbench"], blocks, Path("artifacts/figures/judgmentbench_paired_gap.png"))
    write_jb_report(
        result["judgmentbench"], Path("artifacts/reports/judgmentbench_paired_suitability.md")
    )
    write_report(result, args.report)
    print(json.dumps({"output": str(args.output_json), "matched_95": result["coverage_width"]["matched_95"]}, indent=2))


if __name__ == "__main__":
    main()
