"""Sensitivity of the old central scenario to the pooled-k reconstruction.

APEX-Agents publishes the mean criteria per task (4.06), the task counts at k=1
(92/480) and k=2 (79/480), and the support (1..10). It does not publish the full
histogram, so `apex_propagation.reconstruct_k_distribution` fills the gap with a
maximum-entropy distribution. That is a choice. This module checks that choice
while holding fixed the stronger assumption that every model/outcome has the same
pooled criteria-count distribution.

This module removes only the pooled-histogram choice. The set of distributions consistent with every
published pin is a polytope. Its vertices are enumerated exactly, giving hard
bounds on the old central scenario over *all* admissible pooled histograms, not a
partial-identification result for the leaderboard. Outcome-conditioned k and failed
counts remain unpublished; `apex_propagation.partial_identification_bounds` handles
those unknowns conservatively.
"""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import numpy as np

from src.apex_propagation import (
    APEX_CONFUSION,
    APEX_MAX_CRITERIA,
    APEX_MEAN_CRITERIA,
    APEX_MODELS,
    APEX_N_TASKS,
    APEX_TASKS_WITH_1_CRITERION,
    APEX_TASKS_WITH_2_CRITERIA,
    JudgeErrorRates,
    prob_true_pass_destroyed,
    propagate_model,
    reconstruct_k_distribution,
)

FREE_SUPPORT = tuple(range(3, APEX_MAX_CRITERIA + 1))


def _pins() -> tuple[float, float, float, float]:
    """(p1, p2, residual probability mass, residual criteria mass) over k>=3."""
    p1 = APEX_TASKS_WITH_1_CRITERION / APEX_N_TASKS
    p2 = APEX_TASKS_WITH_2_CRITERIA / APEX_N_TASKS
    rest_p = 1.0 - p1 - p2
    rest_m = APEX_MEAN_CRITERIA - (1 * p1 + 2 * p2)
    return p1, p2, rest_p, rest_m


def enumerate_vertices() -> list[dict[int, float]]:
    """Vertices of the admissible polytope.

    Free variables are p_3..p_10 subject to two equalities (total probability and
    total criteria mass) and nonnegativity. A basic feasible solution therefore has
    at most two nonzero entries, so enumerating support pairs enumerates vertices.
    """
    p1, p2, rest_p, rest_m = _pins()
    seen: list[dict[int, float]] = []

    def add(weights: dict[int, float]) -> None:
        dist = {1: p1, 2: p2}
        for k in FREE_SUPPORT:
            dist[k] = weights.get(k, 0.0)
        if any(v < -1e-12 for v in dist.values()):
            return
        dist = {k: max(v, 0.0) for k, v in dist.items()}
        if abs(sum(dist.values()) - 1.0) > 1e-9:
            return
        if abs(sum(k * v for k, v in dist.items()) - APEX_MEAN_CRITERIA) > 1e-9:
            return
        for prev in seen:
            if all(abs(prev[k] - dist[k]) < 1e-12 for k in dist):
                return
        seen.append(dist)

    # Degenerate vertices: all residual mass on one k, feasible only if k hits the mean.
    for k in FREE_SUPPORT:
        if abs(k * rest_p - rest_m) < 1e-9:
            add({k: rest_p})

    # Two-point vertices: solve a + b = rest_p, i*a + j*b = rest_m.
    for i, j in itertools.combinations(FREE_SUPPORT, 2):
        b = (rest_m - i * rest_p) / (j - i)
        a = rest_p - b
        if a >= -1e-12 and b >= -1e-12:
            add({i: a, j: b})

    return seen


def named_distributions() -> dict[str, dict[int, float]]:
    """Interpretable alternatives, each consistent with the published pins."""
    p1, p2, rest_p, rest_m = _pins()
    out: dict[str, dict[int, float]] = {
        "max_entropy (default)": reconstruct_k_distribution(),
    }

    # Per-job mixture. The paper publishes per-job means (IB 2.93, Law 4.57, MC 4.68)
    # over 160 tasks each. This uses strictly more published information than the
    # max-entropy fit, which only sees the pooled mean.
    job_means = {"investment_banking": 2.93, "law": 4.57, "consulting": 4.68}
    mix: dict[int, float] = {k: 0.0 for k in range(1, APEX_MAX_CRITERIA + 1)}
    for mean in job_means.values():
        lo, hi = int(np.floor(mean)), int(np.ceil(mean))
        w_hi = mean - lo
        mix[lo] += (1 - w_hi) / 3
        mix[hi] += w_hi / 3
    out["per_job_two_point"] = mix

    # Empirical shape borrowed from RuVerBench DeepResearch, rescaled to the pins.
    out["ruverbench_dr_shape"] = _shape_matched_to_pins(
        {3: 45, 4: 29, 5: 27, 6: 15, 7: 18, 8: 20, 9: 10, 10: 12}, p1, p2, rest_p, rest_m
    )
    # Naive assumption a reader might make: everything sits at the mean.
    out["point_mass_at_mean"] = {4: 1.0}
    return out


def _shape_matched_to_pins(
    counts: dict[int, float], p1: float, p2: float, rest_p: float, rest_m: float
) -> dict[int, float]:
    """Tilt an empirical shape over k>=3 until its mean matches the residual pin."""
    ks = np.array(sorted(counts), dtype=float)
    w0 = np.array([counts[int(k)] for k in ks], dtype=float)
    w0 = w0 / w0.sum()
    target = rest_m / rest_p

    def mean_at(theta: float) -> float:
        w = w0 * np.exp(theta * ks)
        return float((w * ks).sum() / w.sum())

    lo, hi = -5.0, 5.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mean_at(mid) < target:
            lo = mid
        else:
            hi = mid
    w = w0 * np.exp(0.5 * (lo + hi) * ks)
    w = w / w.sum() * rest_p
    dist = {1: p1, 2: p2}
    dist.update({int(k): float(v) for k, v in zip(ks, w)})
    return dist


def evaluate(dist: dict[int, float], rates: JudgeErrorRates, rho: float = 0.0) -> dict:
    """Level bias and pairwise ranking shift under one criteria-count distribution."""
    props = [
        propagate_model(n, p, (lo, hi), z, pa, rates, dist, rho, "uniform")
        for n, p, lo, hi, z, pa in APEX_MODELS
    ]
    level = [abs(x.net_bias_pp) for x in props]
    shifts = []
    for a, b in zip(props, props[1:]):
        observed = a.observed_pass - b.observed_pass
        corrected = a.true_pass - b.true_pass
        shifts.append(abs(corrected - observed))
    return {
        "mean_k": sum(k * p for k, p in dist.items()),
        "p_destroy": sum(p * prob_true_pass_destroyed(k, rates, rho) for k, p in dist.items()),
        "median_level_bias_pp": float(np.median(level)),
        "max_level_bias_pp": float(np.max(level)),
        "median_gap_shift_pp": float(np.median(shifts)),
        "max_gap_shift_pp": float(np.max(shifts)),
        "conclusion_holds": float(np.median(level)) > float(np.median(shifts)),
        "ranking_preserved": all(
            (a.true_pass - b.true_pass) * (a.observed_pass - b.observed_pass) >= 0
            for a, b in zip(props, props[1:])
        ),
    }


def sample_interior(n: int, seed: int) -> list[dict[int, float]]:
    """Random admissible distributions, to check no interior point beats the vertices."""
    p1, p2, rest_p, rest_m = _pins()
    rng = np.random.default_rng(seed)
    ks = np.array(FREE_SUPPORT, dtype=float)
    target = rest_m / rest_p
    out = []
    while len(out) < n:
        w = rng.dirichlet(np.ones(len(ks)))
        # Exponential-tilt the draw onto the mean constraint.
        lo, hi = -20.0, 20.0
        for _ in range(120):
            mid = 0.5 * (lo + hi)
            wt = w * np.exp(mid * ks)
            if float((wt * ks).sum() / wt.sum()) < target:
                lo = mid
            else:
                hi = mid
        wt = w * np.exp(0.5 * (lo + hi) * ks)
        wt = wt / wt.sum()
        if abs(float((wt * ks).sum()) - target) > 1e-6:
            continue
        dist = {1: p1, 2: p2}
        dist.update({int(k): float(v) * rest_p for k, v in zip(ks, wt)})
        out.append(dist)
    return out


def run(rho_grid: tuple[float, ...] = (0.0, 0.25), n_interior: int = 4000,
        seed: int = 20260831) -> dict:
    rates = JudgeErrorRates.from_confusion(APEX_CONFUSION)
    vertices = enumerate_vertices()
    named = named_distributions()

    results: dict = {
        "scope": (
            "Pooled-k sensitivity for the old central scenario only; does not identify "
            "outcome-conditioned k, failed count, error-arm coupling, or a true correction."
        ),
        "headline_eligible": False,
        "n_vertices": len(vertices),
        "pins": {
            "mean_criteria": APEX_MEAN_CRITERIA,
            "tasks_k1": APEX_TASKS_WITH_1_CRITERION,
            "tasks_k2": APEX_TASKS_WITH_2_CRITERIA,
            "support": [1, APEX_MAX_CRITERIA],
        },
        "by_rho": {},
    }

    for rho in rho_grid:
        vert_evals = [evaluate(d, rates, rho) for d in vertices]
        interior = [evaluate(d, rates, rho) for d in sample_interior(n_interior, seed)]
        named_evals = {name: evaluate(d, rates, rho) for name, d in named.items()}

        def rng_of(key: str, evals: list[dict]) -> list[float]:
            vals = [e[key] for e in evals]
            return [float(min(vals)), float(max(vals))]

        extreme_lo = min(vert_evals, key=lambda e: e["p_destroy"])
        extreme_hi = max(vert_evals, key=lambda e: e["p_destroy"])

        results["by_rho"][f"rho={rho}"] = {
            "vertex_bounds": {
                "p_destroy": rng_of("p_destroy", vert_evals),
                "median_level_bias_pp": rng_of("median_level_bias_pp", vert_evals),
                "max_level_bias_pp": rng_of("max_level_bias_pp", vert_evals),
                "median_gap_shift_pp": rng_of("median_gap_shift_pp", vert_evals),
                "max_gap_shift_pp": rng_of("max_gap_shift_pp", vert_evals),
            },
            "interior_bounds": {
                "p_destroy": rng_of("p_destroy", interior),
                "median_level_bias_pp": rng_of("median_level_bias_pp", interior),
                "median_gap_shift_pp": rng_of("median_gap_shift_pp", interior),
            },
            "extremes": {
                "min_p_destroy": extreme_lo,
                "max_p_destroy": extreme_hi,
            },
            "named": named_evals,
            "conclusion_holds_at_every_vertex": all(e["conclusion_holds"] for e in vert_evals),
            "conclusion_holds_at_every_interior_draw": all(
                e["conclusion_holds"] for e in interior),
            "ranking_preserved_at_every_vertex": all(
                e["ranking_preserved"] for e in vert_evals),
            "n_interior_draws": len(interior),
        }

    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path,
                    default=Path("artifacts/apex_propagation/k_sensitivity.json"))
    ap.add_argument("--n-interior", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=20260831)
    args = ap.parse_args()
    res = run(n_interior=args.n_interior, seed=args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2, default=float))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
