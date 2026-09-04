"""Capacity-constrained partial identification for APEX Pass@1.

The earlier Tier-0 scan intentionally ignored the pooled criteria-count capacity
constraints and therefore returned an outer (not sharp) envelope.  This module
adds the published benchmark pins and all eight model outcome margins to one
linear program.  It does not call an API and it does not treat unpublished
quantities as observed.

For a fixed FNR, FPR, and within-arm exchangeable correlation ``rho``, the LP
allocates latent task states ``(k, f)`` where ``k`` is the number of criteria and
``f`` the number truly failed.  Flow variables map those latent states into the
published Pass, Zero, and Partial outcome margins.  Fréchet inequalities bound
the unobserved dependence between the false-negative and false-positive arms.
Every model shares one pooled ``k`` distribution satisfying APEX's published
support, mean, and k=1/k=2 pins.  Adjacent model gaps are optimized jointly, not
by subtracting incompatible per-model extrema.

The result is sharp for this declared LP relaxation and the supplied scenario
grid.  It is not a nonparametric identification theorem: the beta-binomial
within-arm model, the rho support, and the row-wise Wilson rate ranges remain
assumptions/sensitivity choices.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Iterable

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, csr_matrix

from src.apex_propagation import (
    APEX_CONFUSION,
    APEX_MAX_CRITERIA,
    APEX_MEAN_CRITERIA,
    APEX_MODELS,
    APEX_N_TASKS,
    APEX_TASKS_WITH_1_CRITERION,
    APEX_TASKS_WITH_2_CRITERIA,
    JudgeErrorRates,
    prob_all_events,
    prob_no_event,
    wilson_interval,
)


OBSERVED_OUTCOMES = ("pass", "zero", "partial")
ROUNDING_HALF_WIDTH = 0.0005  # Table 5 is printed to 0.1 percentage point.


@dataclass(frozen=True)
class TransitionBounds:
    pass_lower: float
    pass_upper: float
    zero_lower: float
    zero_upper: float


@dataclass
class LPSystem:
    names: list[str]
    index: dict[tuple, int]
    n_variables: int
    a_eq: csr_matrix
    b_eq: np.ndarray
    a_ub: csr_matrix
    b_ub: np.ndarray
    bounds: list[tuple[float, float | None]]
    rates: JudgeErrorRates
    rho: float
    coupling: str


def _clip_probability(value: float) -> float:
    return min(1.0, max(0.0, float(value)))


def transition_bounds(
    k: int,
    failed: int,
    rates: JudgeErrorRates,
    rho: float,
    coupling: str = "frechet",
) -> TransitionBounds:
    """Return bounds on observed Pass and Zero for one latent ``(k, f)`` cell."""
    if not 1 <= k <= APEX_MAX_CRITERIA or not 0 <= failed <= k:
        raise ValueError("latent state must satisfy 1 <= k <= 10 and 0 <= failed <= k")
    met = k - failed

    p_no_fn = prob_no_event(met, rates.fnr, rho)
    p_all_fn = prob_all_events(met, rates.fnr, rho)
    p_all_fp = prob_all_events(failed, rates.fpr, rho)
    p_no_fp = prob_no_event(failed, rates.fpr, rho)

    if coupling == "unrestricted":
        # Published task margins and benchmark-level k pins alone do not link a
        # latent pass state to an observed Pass/Zero/Partial label.  This rung is
        # deliberately assumption-light and should be maximally uninformative.
        pass_lo, pass_hi = 0.0, 1.0
        zero_lo, zero_hi = 0.0, 1.0
    elif failed == 0:
        pass_lo = pass_hi = p_no_fn
        zero_lo = zero_hi = p_all_fn
    elif met == 0:
        pass_lo = pass_hi = p_all_fp
        zero_lo = zero_hi = p_no_fp
    elif coupling == "independent":
        pass_lo = pass_hi = p_no_fn * p_all_fp
        zero_lo = zero_hi = p_all_fn * p_no_fp
    elif coupling == "frechet":
        pass_lo = max(0.0, p_no_fn + p_all_fp - 1.0)
        pass_hi = min(p_no_fn, p_all_fp)
        zero_lo = max(0.0, p_all_fn + p_no_fp - 1.0)
        zero_hi = min(p_all_fn, p_no_fp)
    else:
        raise ValueError(f"unknown coupling: {coupling}")

    values = [_clip_probability(v) for v in (pass_lo, pass_hi, zero_lo, zero_hi)]
    if values[0] > values[1] + 1e-12 or values[2] > values[3] + 1e-12:
        raise RuntimeError("invalid transition bounds")
    # Pass and Zero are disjoint.  If both lower bounds cannot coexist, the
    # declared scenario is internally inconsistent rather than silently clipped.
    if values[0] + values[2] > 1.0 + 1e-12:
        raise RuntimeError("transition lower bounds exceed unit probability")
    return TransitionBounds(*values)


def _row_matrix(rows: list[dict[int, float]], n_cols: int) -> csr_matrix:
    data: list[float] = []
    rr: list[int] = []
    cc: list[int] = []
    for i, row in enumerate(rows):
        for j, value in row.items():
            if value:
                rr.append(i)
                cc.append(j)
                data.append(float(value))
    return coo_matrix((data, (rr, cc)), shape=(len(rows), n_cols)).tocsr()


def _add_bound(
    rows: list[dict[int, float]],
    rhs: list[float],
    coefficients: dict[int, float],
    lower: float,
    upper: float,
) -> None:
    rows.append(dict(coefficients))
    rhs.append(float(upper))
    rows.append({key: -value for key, value in coefficients.items()})
    rhs.append(float(-lower))


def _published_shares() -> dict[str, dict[str, float]]:
    shares: dict[str, dict[str, float]] = {}
    for name, observed, _lo, _hi, zero, partial in APEX_MODELS:
        timeout = 100.0 - observed - zero - partial
        if timeout < -1e-8:
            raise ValueError(f"published outcome shares exceed 100 for {name}")
        shares[name] = {
            "pass": observed / 100.0,
            "zero": zero / 100.0,
            "partial": partial / 100.0,
            "timeout": max(0.0, timeout / 100.0),
        }
    return shares


def build_joint_lp(
    rates: JudgeErrorRates,
    rho: float,
    coupling: str = "frechet",
    rounding_half_width: float = ROUNDING_HALF_WIDTH,
) -> LPSystem:
    """Build the shared-capacity latent-transition LP for all published models."""
    if not 0.0 <= rho < 1.0:
        raise ValueError("rho must lie in [0, 1)")
    if rounding_half_width < 0.0:
        raise ValueError("rounding_half_width must be nonnegative")
    names = [row[0] for row in APEX_MODELS]
    index: dict[tuple, int] = {}

    def allocate(key: tuple) -> int:
        if key in index:
            raise RuntimeError(f"duplicate variable key: {key}")
        index[key] = len(index)
        return index[key]

    for k in range(1, APEX_MAX_CRITERIA + 1):
        allocate(("q", k))
    for name in names:
        for k in range(1, APEX_MAX_CRITERIA + 1):
            for failed in range(0, k + 1):
                for outcome in OBSERVED_OUTCOMES:
                    allocate(("flow", name, k, failed, outcome))
            allocate(("timeout", name, k))

    n_variables = len(index)
    eq_rows: list[dict[int, float]] = []
    eq_rhs: list[float] = []
    ub_rows: list[dict[int, float]] = []
    ub_rhs: list[float] = []

    # One shared benchmark-level k distribution, pinned to every published fact.
    eq_rows.append({index[("q", k)]: 1.0 for k in range(1, APEX_MAX_CRITERIA + 1)})
    eq_rhs.append(1.0)
    eq_rows.append({index[("q", 1)]: 1.0})
    eq_rhs.append(APEX_TASKS_WITH_1_CRITERION / APEX_N_TASKS)
    eq_rows.append({index[("q", 2)]: 1.0})
    eq_rhs.append(APEX_TASKS_WITH_2_CRITERIA / APEX_N_TASKS)
    eq_rows.append({index[("q", k)]: float(k) for k in range(1, APEX_MAX_CRITERIA + 1)})
    eq_rhs.append(APEX_MEAN_CRITERIA)

    shares = _published_shares()
    for name in names:
        # Each model faces every benchmark task, so its latent state masses plus
        # timeouts reproduce the same q_k capacity at every k.
        for k in range(1, APEX_MAX_CRITERIA + 1):
            row = {index[("q", k)]: -1.0, index[("timeout", name, k)]: 1.0}
            for failed in range(0, k + 1):
                for outcome in OBSERVED_OUTCOMES:
                    row[index[("flow", name, k, failed, outcome)]] = 1.0
            eq_rows.append(row)
            eq_rhs.append(0.0)

            for failed in range(0, k + 1):
                tb = transition_bounds(k, failed, rates, rho, coupling)
                cell = {
                    outcome: index[("flow", name, k, failed, outcome)]
                    for outcome in OBSERVED_OUTCOMES
                }
                total = {cell[outcome]: 1.0 for outcome in OBSERVED_OUTCOMES}
                # y_pass <= upper * x; y_pass >= lower * x.
                pass_upper = {cell["pass"]: 1.0 - tb.pass_upper}
                pass_lower = {cell["pass"]: tb.pass_lower - 1.0}
                zero_upper = {cell["zero"]: 1.0 - tb.zero_upper}
                zero_lower = {cell["zero"]: tb.zero_lower - 1.0}
                for outcome in ("zero", "partial"):
                    pass_upper[cell[outcome]] = -tb.pass_upper
                    pass_lower[cell[outcome]] = tb.pass_lower
                for outcome in ("pass", "partial"):
                    zero_upper[cell[outcome]] = -tb.zero_upper
                    zero_lower[cell[outcome]] = tb.zero_lower
                ub_rows.extend([pass_upper, pass_lower, zero_upper, zero_lower])
                ub_rhs.extend([0.0, 0.0, 0.0, 0.0])

        for outcome in OBSERVED_OUTCOMES:
            coefficients = {
                index[("flow", name, k, failed, outcome)]: 1.0
                for k in range(1, APEX_MAX_CRITERIA + 1)
                for failed in range(0, k + 1)
            }
            centre = shares[name][outcome]
            _add_bound(
                ub_rows,
                ub_rhs,
                coefficients,
                max(0.0, centre - rounding_half_width),
                min(1.0, centre + rounding_half_width),
            )

        # Timeout is the residual of three independently rounded Table-5 columns.
        # Its interval is therefore three times as wide, truncated at zero.
        timeout_coefficients = {
            index[("timeout", name, k)]: 1.0
            for k in range(1, APEX_MAX_CRITERIA + 1)
        }
        centre = shares[name]["timeout"]
        timeout_half_width = 3.0 * rounding_half_width
        _add_bound(
            ub_rows,
            ub_rhs,
            timeout_coefficients,
            max(0.0, centre - timeout_half_width),
            min(1.0, centre + timeout_half_width),
        )

    return LPSystem(
        names=names,
        index=index,
        n_variables=n_variables,
        a_eq=_row_matrix(eq_rows, n_variables),
        b_eq=np.asarray(eq_rhs),
        a_ub=_row_matrix(ub_rows, n_variables),
        b_ub=np.asarray(ub_rhs),
        bounds=[(0.0, 1.0)] * n_variables,
        rates=rates,
        rho=rho,
        coupling=coupling,
    )


def true_pass_objective(system: LPSystem, name: str) -> np.ndarray:
    if name not in system.names:
        raise KeyError(name)
    objective = np.zeros(system.n_variables)
    for k in range(1, APEX_MAX_CRITERIA + 1):
        for outcome in OBSERVED_OUTCOMES:
            objective[system.index[("flow", name, k, 0, outcome)]] = 1.0
    return objective


def solve_objective(system: LPSystem, objective: np.ndarray, maximize: bool = False) -> dict:
    c = -objective if maximize else objective
    result = None
    # Highly degenerate flow polytopes can occasionally make HiGHS' automatic
    # strategy return status=unknown even though a deterministic simplex solve is
    # optimal. Retry with dual simplex and presolve disabled before declaring a
    # scenario infeasible; both paths solve the identical LP.
    for method, options in (
        ("highs", {"time_limit": 30.0}),
        ("highs-ds", {"time_limit": 30.0}),
        ("highs-ds", {"presolve": False, "time_limit": 30.0}),
    ):
        result = linprog(
            c,
            A_ub=system.a_ub,
            b_ub=system.b_ub,
            A_eq=system.a_eq,
            b_eq=system.b_eq,
            bounds=system.bounds,
            method=method,
            options=options,
        )
        if result.success:
            break
    assert result is not None
    if not result.success:
        raise RuntimeError(
            f"joint LP failed: status={result.status} message={result.message} "
            f"rho={system.rho} rates={system.rates} coupling={system.coupling}"
        )
    value = float(objective @ result.x)
    q = {
        str(k): float(result.x[system.index[("q", k)]])
        for k in range(1, APEX_MAX_CRITERIA + 1)
    }
    return {
        "value": value,
        "solver_status": int(result.status),
        "solver_message": str(result.message),
        "equality_max_abs_residual": float(np.max(np.abs(system.a_eq @ result.x - system.b_eq))),
        "inequality_max_violation": float(max(0.0, np.max(system.a_ub @ result.x - system.b_ub))),
        "q_distribution": q,
    }


def _rate_scenarios() -> dict[str, JudgeErrorRates]:
    point = JudgeErrorRates.from_confusion(APEX_CONFUSION)
    n_met = APEX_CONFUSION["true_met_graded_met"] + APEX_CONFUSION["true_met_graded_failed"]
    n_failed = APEX_CONFUSION["true_failed_graded_met"] + APEX_CONFUSION["true_failed_graded_failed"]
    fn_lo, fn_hi = wilson_interval(APEX_CONFUSION["true_met_graded_failed"], n_met)
    fp_lo, fp_hi = wilson_interval(APEX_CONFUSION["true_failed_graded_met"], n_failed)
    fn = {"lower": fn_lo, "point": point.fnr, "upper": fn_hi}
    fp = {"lower": fp_lo, "point": point.fpr, "upper": fp_hi}
    return {
        f"fnr={fn_name}|fpr={fp_name}": JudgeErrorRates(fnr=fn_value, fpr=fp_value)
        for fn_name, fn_value in fn.items()
        for fp_name, fp_value in fp.items()
    }


def joint_feasibility_bounds(
    rho_grid: Iterable[float] = (0.0, 0.0348, 0.05, 0.10, 0.25, 0.50),
    include_rate_uncertainty: bool = True,
    coupling: str = "frechet",
    rounding_half_width: float = ROUNDING_HALF_WIDTH,
) -> dict:
    """Optimize levels and adjacent gaps over a common feasible population."""
    rhos = tuple(sorted(set(float(value) for value in rho_grid)))
    rate_scenarios = _rate_scenarios()
    if not include_rate_uncertainty:
        rate_scenarios = {
            "fnr=point|fpr=point": JudgeErrorRates.from_confusion(APEX_CONFUSION)
        }

    observed = {name: score / 100.0 for name, score, *_ in APEX_MODELS}
    level_envelope = {
        name: {"lower": float("inf"), "upper": float("-inf")}
        for name in observed
    }
    pairs = [(left[0], right[0]) for left, right in zip(APEX_MODELS, APEX_MODELS[1:])]
    gap_envelope = {
        f"{left} - {right}": {"lower": float("inf"), "upper": float("-inf")}
        for left, right in pairs
    }
    scenario_summaries: list[dict] = []
    max_eq_residual = 0.0
    max_ub_violation = 0.0

    for rate_label, rates in rate_scenarios.items():
        for rho in rhos:
            system = build_joint_lp(
                rates=rates,
                rho=rho,
                coupling=coupling,
                rounding_half_width=rounding_half_width,
            )
            current: dict[str, object] = {
                "rate_scenario": rate_label,
                "fnr": rates.fnr,
                "fpr": rates.fpr,
                "rho": rho,
                "models": {},
                "pairs": {},
            }
            objectives = {name: true_pass_objective(system, name) for name in system.names}
            for name, objective in objectives.items():
                lo = solve_objective(system, objective, maximize=False)
                hi = solve_objective(system, objective, maximize=True)
                level_envelope[name]["lower"] = min(level_envelope[name]["lower"], lo["value"])
                level_envelope[name]["upper"] = max(level_envelope[name]["upper"], hi["value"])
                current["models"][name] = [lo["value"], hi["value"]]
                max_eq_residual = max(max_eq_residual, lo["equality_max_abs_residual"], hi["equality_max_abs_residual"])
                max_ub_violation = max(max_ub_violation, lo["inequality_max_violation"], hi["inequality_max_violation"])

            for left, right in pairs:
                objective = objectives[left] - objectives[right]
                lo = solve_objective(system, objective, maximize=False)
                hi = solve_objective(system, objective, maximize=True)
                label = f"{left} - {right}"
                gap_envelope[label]["lower"] = min(gap_envelope[label]["lower"], lo["value"])
                gap_envelope[label]["upper"] = max(gap_envelope[label]["upper"], hi["value"])
                current["pairs"][label] = [lo["value"], hi["value"]]
                max_eq_residual = max(max_eq_residual, lo["equality_max_abs_residual"], hi["equality_max_abs_residual"])
                max_ub_violation = max(max_ub_violation, lo["inequality_max_violation"], hi["inequality_max_violation"])
            scenario_summaries.append(current)

    model_rows = []
    for name, _score, *_ in APEX_MODELS:
        lo = 100.0 * level_envelope[name]["lower"]
        hi = 100.0 * level_envelope[name]["upper"]
        obs = 100.0 * observed[name]
        correction = [lo - obs, hi - obs]
        sign = "upward" if correction[0] > 0 else "downward" if correction[1] < 0 else "not_identified"
        model_rows.append({
            "model": name,
            "observed_pass1_pct": obs,
            "joint_lp_bounds_pct": [lo, hi],
            "correction_bounds_pp": correction,
            "correction_sign_identified": sign,
        })

    pair_rows = []
    for left, right in pairs:
        label = f"{left} - {right}"
        lo = 100.0 * gap_envelope[label]["lower"]
        hi = 100.0 * gap_envelope[label]["upper"]
        pair_rows.append({
            "pair": label,
            "observed_gap_pp": 100.0 * (observed[left] - observed[right]),
            "joint_gap_bounds_pp": [lo, hi],
            "ordering_identified": lo > 0.0,
        })

    return {
        "estimand": "latent true task Pass@1 after criterion-judge error",
        "bound_type": "shared-capacity latent-transition LP envelope over declared rate/rho scenarios",
        "identified_set": {
            "observed_object": (
                "Published Pass/Zero/Partial/timeout margins, benchmark-level criteria-count "
                "pins, and criterion-level judge-confusion uncertainty"
            ),
            "feasible_class": (
                "All latent task-state and judge-transition distributions satisfying the "
                "declared LP constraints for at least one rate/rho sensitivity scenario"
            ),
            "level": "I(tau_m | O) = {tau_m(P): P in P(O)}",
            "gap": "I(Delta_ab | O) = {tau_a(P) - tau_b(P): P in P(O)}",
            "reported_endpoints": (
                "Extrema over the finite LP relaxation and declared sensitivity grid; not an "
                "unconditional nonparametric identified set"
            ),
        },
        "models": model_rows,
        "adjacent_pairs": pair_rows,
        "published_capacity_constraints": {
            "tasks": APEX_N_TASKS,
            "support_k": [1, APEX_MAX_CRITERIA],
            "mean_k": APEX_MEAN_CRITERIA,
            "tasks_k1": APEX_TASKS_WITH_1_CRITERION,
            "tasks_k2": APEX_TASKS_WITH_2_CRITERIA,
            "shared_across_models": True,
        },
        "transition_model": {
            "within_arm": "beta-binomial exchangeable errors",
            "cross_arm": coupling,
            "rho_grid": list(rhos),
            "rate_scenarios": list(rate_scenarios),
            "rounding_half_width_probability": rounding_half_width,
        },
        "solver_validation": {
            "scenarios": len(scenario_summaries),
            "max_equality_abs_residual": max_eq_residual,
            "max_inequality_violation": max_ub_violation,
        },
        "scenario_bounds": scenario_summaries,
        "limitations": [
            "FNR/FPR intervals are row-wise Wilson intervals, not task-cluster robust",
            "rho support is a sensitivity range, not identified from released APEX data",
            "Fréchet flow bounds may choose different feasible cross-arm couplings by latent cell",
            "Table-5 printed margins are treated as rounded population shares",
            "task-level k capacity is shared, but model-by-task identity is not released",
        ],
    }


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_report(result: dict, path: Path) -> None:
    lines = [
        "# APEX joint feasibility LP",
        "",
        "## Bottom line",
        "",
        "This analysis replaces incompatible per-model extrema with one shared-capacity "
        "latent-transition LP. All eight models must use the same criteria-count distribution, "
        "which exactly matches APEX's published k=1, k=2, mean-k, and support pins.",
        "",
        "| model | published | joint LP lower | joint LP upper | correction sign |",
        "|---|---:|---:|---:|---|",
    ]
    for row in result["models"]:
        lo, hi = row["joint_lp_bounds_pct"]
        lines.append(
            f"| {row['model']} | {row['observed_pass1_pct']:.1f}% | {lo:.2f}% | {hi:.2f}% | "
            f"{row['correction_sign_identified'].replace('_', ' ')} |"
        )
    lines.extend([
        "",
        "Adjacent gaps are optimized directly under the same feasible q distribution:",
        "",
        "| pair | observed gap | joint feasible gap | ordering identified? |",
        "|---|---:|---:|---|",
    ])
    for row in result["adjacent_pairs"]:
        lo, hi = row["joint_gap_bounds_pp"]
        lines.append(
            f"| {row['pair']} | {row['observed_gap_pp']:+.1f} pp | "
            f"[{lo:+.2f}, {hi:+.2f}] pp | {'yes' if row['ordering_identified'] else 'no'} |"
        )
    validation = result["solver_validation"]
    lines.extend([
        "",
        "## Interpretation boundary",
        "",
        "Let `O` denote the published outcome margins, benchmark-level criteria-count pins, "
        "and criterion-confusion restrictions. Let `P(O)` be the class of latent task-state "
        "and judge-transition distributions compatible with those restrictions. The level "
        "identified set is `I(tau_m | O) = {tau_m(P): P in P(O)}`; for a pair it is "
        "`I(Delta_ab | O) = {tau_a(P) - tau_b(P): P in P(O)}`. The table reports extrema "
        "over the declared finite LP relaxation and sensitivity grid, not an unconditional "
        "nonparametric identified set.",
        "",
        "The LP enforces the capacity constraint missing from the earlier outer scan. Its bounds "
        "are therefore materially more informative if they contract, but they remain conditional "
        "on the declared beta-binomial error model and rho support. A sign is identified only if "
        "the entire reported envelope lies on one side of the published score.",
        "",
        "The adjacent-pair calculation is genuinely joint: it never subtracts a leader minimum "
        "from a trailer maximum obtained under a different pooled k distribution.",
        "",
        "## Why marginal criterion validation is insufficient",
        "",
        "**Proposition (conjunction non-identification).** For a task with `k >= 2`, suppose "
        "the available restrictions identify each corrected criterion-success marginal "
        "`p_j = Pr(C_j = 1)` but do not identify their within-task copula. Then the task Pass@1 "
        "rate `Pr(C_1 = ... = C_k = 1)` is generally not point identified. It can range within "
        "the Frechet-Hoeffding interval "
        "`[max(0, sum_j p_j - (k - 1)), min_j p_j]`; whenever these endpoints differ, at "
        "least two joint laws have identical criterion marginals and different Pass@1 rates.",
        "",
        "This proposition is structural and does not depend on the APEX numerical LP. The LP "
        "adds APEX's observed task-outcome margins, shared criteria-count capacity, rounding "
        "constraints, and sensitivity restrictions, which can narrow—but need not collapse—the "
        "identified set. Outcome-conditioned error co-occurrence or direct whole-task audits are "
        "therefore identifying information rather than optional diagnostics.",
        "",
        "## Solver checks",
        "",
        f"- scenarios solved: {validation['scenarios']}",
        f"- maximum equality residual: {validation['max_equality_abs_residual']:.3e}",
        f"- maximum inequality violation: {validation['max_inequality_violation']:.3e}",
        "",
        "## Remaining limitations",
        "",
    ])
    lines.extend(f"- {item}" for item in result["limitations"])
    lines.extend([
        "",
        "## Reproduce",
        "",
        "```bash",
        ".venv/bin/python -m src.apex_joint_lp",
        "```",
    ])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path("artifacts/apex_propagation/joint_lp.json"),
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("artifacts/reports/apex_joint_lp.md"),
    )
    parser.add_argument(
        "--rho-grid",
        default="0,0.0348,0.05,0.10,0.25,0.50",
        help="Comma-separated global rho sensitivity grid",
    )
    parser.add_argument("--point-rates-only", action="store_true")
    parser.add_argument("--coupling", choices=("frechet", "independent"), default="frechet")
    args = parser.parse_args()
    rho_grid = [float(value) for value in args.rho_grid.split(",") if value.strip()]
    result = joint_feasibility_bounds(
        rho_grid=rho_grid,
        include_rate_uncertainty=not args.point_rates_only,
        coupling=args.coupling,
    )
    _write_json(args.output_json, result)
    write_report(result, args.report)
    print(json.dumps({
        "output_json": str(args.output_json),
        "report": str(args.report),
        "scenarios": result["solver_validation"]["scenarios"],
        "models": [
            {
                "model": row["model"],
                "bounds": row["joint_lp_bounds_pct"],
                "sign": row["correction_sign_identified"],
            }
            for row in result["models"]
        ],
    }, indent=2))


if __name__ == "__main__":
    main()
