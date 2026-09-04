"""Scenario power for within-task judge-error correlation.

The released APEX data do not identify a unique rho threshold or even the sign of a
leaderboard correction once outcome-conditioned criteria counts, failed counts, and
the coupling of error arms are allowed to vary. This module therefore treats rho as
a sensitivity axis for design planning, not as a single effect the study "must" find.

Given the real criteria-count structure of RuVerBench, it estimates the probability
of detecting beta-binomial overdispersion at several illustrative rho values. The
frozen paid design is reconstructed from its manifest task IDs and its exact all-in
budget ledger; it is never approximated by positional slices of the raw labels.

The likelihood is beta-binomial. Because k <= 20 the Beta function ratio is computed
as a short exact product rather than through lgamma, which keeps the simulation fast
and removes the scipy dependency.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

# Boundary-corrected 5% critical value. Under H0 the LRT for rho = 0 is a 50:50
# mixture of a point mass at zero and chi-square with one degree of freedom, so the
# cutoff is the 90th percentile of chi-square(1), not the 95th.
LRT_CRIT_05 = 2.7055

# RuVerBench Table 2, Overall = macro Avg BAcc. Under TPR = TNR the marginal error
# rate is exactly 1 - BAcc regardless of class balance.
JUDGE_BOARD = {
    "deepresearch": {
        "Gemini-3.1 Pro": 94.7, "Kimi K2.6": 92.2, "Claude Opus 4.7": 91.7,
        "GLM-5.1": 91.5, "GPT-5.4": 91.4, "GPT-OSS-120B": 88.9,
        "Qwen3.5-9B": 88.1, "GPT-OSS-20B": 85.6, "Llama-3.1-8B": 51.6,
    },
    "agenticcoding": {
        "GPT-5.4": 89.4, "Gemini-3.1 Pro": 86.5, "Claude Opus 4.7": 85.0,
        "Kimi K2.6": 84.3, "Qwen3.5-27B": 74.0, "Qwen3.5-9B": 71.6,
        "Qwen3.5-35B-A3B": 70.8, "Llama-3.1-8B": 61.7,
    },
}


# --------------------------------------------------------------------------
# Beta-binomial likelihood
# --------------------------------------------------------------------------

def _ab(eps: float, rho: float) -> tuple[float, float]:
    total = (1.0 - rho) / rho
    return eps * total, (1.0 - eps) * total


def loglik(errors: np.ndarray, sizes: np.ndarray, eps: float, rho: float) -> float:
    """Log-likelihood of per-task error counts. rho = 0 gives the binomial."""
    eps = min(max(eps, 1e-9), 1 - 1e-9)
    if rho <= 1e-9:
        return float(np.sum(errors * np.log(eps) + (sizes - errors) * np.log1p(-eps)))
    a, b = _ab(eps, rho)
    kmax = int(sizes.max())
    total = np.zeros(len(errors))
    # log B(a+e, b+k-e) - log B(a, b) as three short exact products.
    for i in range(kmax):
        total += np.where(errors > i, np.log(a + i), 0.0)
        total += np.where((sizes - errors) > i, np.log(b + i), 0.0)
        total -= np.where(sizes > i, np.log(a + b + i), 0.0)
    return float(total.sum())


def _golden(f, lo: float, hi: float, iters: int = 34) -> tuple[float, float]:
    """Maximise a unimodal f on [lo, hi]."""
    gr = (np.sqrt(5.0) - 1.0) / 2.0
    c, d = hi - gr * (hi - lo), lo + gr * (hi - lo)
    fc, fd = f(c), f(d)
    for _ in range(iters):
        if fc > fd:
            hi, d, fd = d, c, fc
            c = hi - gr * (hi - lo)
            fc = f(c)
        else:
            lo, c, fc = c, d, fd
            d = lo + gr * (hi - lo)
            fd = f(d)
    x = 0.5 * (lo + hi)
    return x, f(x)


def fit(errors: np.ndarray, sizes: np.ndarray, rho_max: float = 0.95) -> dict:
    """Profile-likelihood fit of (eps, rho), plus the LRT against rho = 0."""
    eps_hat = float(errors.sum() / sizes.sum())
    ll0 = loglik(errors, sizes, eps_hat, 0.0)

    def profile(rho: float) -> float:
        return _golden(lambda e: loglik(errors, sizes, e, rho), 1e-6, 0.999)[1]

    rho_hat, ll1 = _golden(profile, 1e-6, rho_max)
    if ll1 < ll0:  # boundary solution
        rho_hat, ll1 = 0.0, ll0
    return {
        "eps_hat": eps_hat,
        "rho_hat": rho_hat,
        "lrt": max(0.0, 2.0 * (ll1 - ll0)),
        "reject_rho0": max(0.0, 2.0 * (ll1 - ll0)) > LRT_CRIT_05,
        "ll0": ll0, "ll1": ll1,
    }


def tarone_z(errors: np.ndarray, sizes: np.ndarray) -> float:
    """Tarone's (1979) score test for beta-binomial overdispersion against a binomial.

    Closed form, so it needs no optimisation. Under H0 (rho = 0) the statistic is
    asymptotically standard normal, and overdispersion pushes it positive, so the
    test is one-sided. This is the standard tool for exactly this null and it is
    what the power simulation uses; the likelihood-ratio machinery above is kept
    for point estimation and interval width.
    """
    n = float(sizes.sum())
    p = float(errors.sum()) / n
    if p <= 0.0 or p >= 1.0:
        return 0.0
    chi = float(np.sum((errors - sizes * p) ** 2) / (p * (1.0 - p)))
    denom = float(np.sqrt(2.0 * np.sum(sizes * (sizes - 1.0))))
    if denom == 0.0:
        return 0.0
    return (chi - n) / denom


TARONE_CRIT_05 = 1.6449  # one-sided 5%


def profile_ci(errors: np.ndarray, sizes: np.ndarray, rho_hat: float,
               ll1: float, rho_max: float = 0.95) -> tuple[float, float]:
    """95% profile-likelihood interval for rho (drop of 1.92 log-likelihood units)."""
    def profile(rho: float) -> float:
        return _golden(lambda e: loglik(errors, sizes, e, rho), 1e-6, 0.999)[1]

    target = ll1 - 1.9207

    def bisect(lo: float, hi: float) -> float:
        for _ in range(45):
            mid = 0.5 * (lo + hi)
            if profile(mid) > target:
                hi = mid
            else:
                lo = mid
        return 0.5 * (lo + hi)

    low = 0.0 if profile(1e-6) > target else bisect(1e-6, rho_hat)
    high = rho_max if profile(rho_max) > target else bisect(rho_max, rho_hat)
    return low, high


# --------------------------------------------------------------------------
# Simulation
# --------------------------------------------------------------------------

def simulate(sizes: np.ndarray, eps: float, rho: float, rng: np.random.Generator) -> np.ndarray:
    if rho <= 1e-9:
        return rng.binomial(sizes, eps)
    a, b = _ab(eps, rho)
    return rng.binomial(sizes, rng.beta(a, b, size=len(sizes)))


@dataclass
class PowerResult:
    label: str
    n_tasks: int
    n_criteria: int
    mean_k: float
    eps: float
    rho_true: float
    expected_errors: float
    power: float
    type1: float
    median_rho_hat: float | None
    median_ci_width: float | None


def power_for(
    sizes: np.ndarray, eps: float, rho_true: float, n_sim: int,
    rng: np.random.Generator, label: str, ci_subsample: int = 40,
) -> PowerResult:
    """Power of Tarone's test against rho_true, with a calibrated type-1 check.

    Interval width is estimated on a subsample using the profile likelihood, because
    the MLE is far more expensive than the score test and only a rough sense of
    precision is needed for design purposes.
    """
    zs = np.array([tarone_z(simulate(sizes, eps, rho_true, rng), sizes)
                   for _ in range(n_sim)])
    z0 = np.array([tarone_z(simulate(sizes, eps, 0.0, rng), sizes)
                   for _ in range(n_sim)])

    rho_hats, widths = [], []
    for _ in range(min(ci_subsample, n_sim)):
        e = simulate(sizes, eps, rho_true, rng)
        f = fit(e, sizes)
        rho_hats.append(f["rho_hat"])
        lo, hi = profile_ci(e, sizes, f["rho_hat"], f["ll1"])
        widths.append(hi - lo)

    return PowerResult(
        label=label,
        n_tasks=len(sizes),
        n_criteria=int(sizes.sum()),
        mean_k=float(sizes.mean()),
        eps=eps,
        rho_true=rho_true,
        expected_errors=float(eps * sizes.sum()),
        power=float((zs > TARONE_CRIT_05).mean()),
        type1=float((z0 > TARONE_CRIT_05).mean()),
        median_rho_hat=float(np.median(rho_hats)) if rho_hats else None,
        median_ci_width=float(np.median(widths)) if widths else None,
    )


def stratified_statistic(
    errors: np.ndarray,
    sizes: np.ndarray,
    domains: np.ndarray,
) -> float:
    """Test overdispersion within domain, avoiding domain-rate confounding.

    A pooled Tarone test interprets different DR and AC marginal error rates as
    overdispersion. We instead compute a one-sided test within each observed domain
    and combine independent domain p-values with Fisher's method. With one domain,
    this reduces to the ordinary Tarone decision.
    """
    unique = sorted(set(str(x) for x in domains))
    pvalues = []
    for domain in unique:
        keep = domains == domain
        pvalues.append(max(_norm_sf(tarone_z(errors[keep], sizes[keep])), 1e-12))
    if len(pvalues) == 1:
        return tarone_z(errors, sizes)
    return -2.0 * sum(math.log(p) for p in pvalues)


def stratified_reject(
    errors: np.ndarray,
    sizes: np.ndarray,
    domains: np.ndarray,
    alpha: float = 0.05,
) -> bool:
    """Asymptotic convenience wrapper; design power uses empirical calibration."""
    unique = sorted(set(str(x) for x in domains))
    stat = stratified_statistic(errors, sizes, domains)
    if len(unique) == 1:
        return stat > TARONE_CRIT_05
    return _chi2_sf_even(stat, 2 * len(unique)) < alpha


def power_for_stratified_domains(
    sizes: np.ndarray,
    domains: np.ndarray,
    eps_by_domain: dict[str, float],
    rho_true: float,
    n_sim: int,
    rng: np.random.Generator,
    calibration_draws: int = 2000,
    critical_value: float | None = None,
) -> dict[str, float]:
    """Empirically calibrated power with domain-specific marginal judge error."""
    if len(sizes) != len(domains):
        raise ValueError("sizes and domains must align")

    def draw(rho: float) -> np.ndarray:
        out = np.zeros(len(sizes), dtype=int)
        for domain in sorted(set(str(x) for x in domains)):
            keep = domains == domain
            if domain not in eps_by_domain:
                raise ValueError(f"missing error rate for domain {domain}")
            out[keep] = simulate(sizes[keep], eps_by_domain[domain], rho, rng)
        return out

    if critical_value is None:
        null_calibration = np.array([
            stratified_statistic(draw(0.0), sizes, domains) for _ in range(calibration_draws)
        ])
        critical_value = float(np.quantile(null_calibration, 0.95, method="higher"))
        calibration_used = calibration_draws
    else:
        calibration_used = 0
    alt_stats = np.array([
        stratified_statistic(draw(rho_true), sizes, domains) for _ in range(n_sim)
    ])
    null_check = np.array([
        stratified_statistic(draw(0.0), sizes, domains) for _ in range(n_sim)
    ])
    power = np.mean(alt_stats > critical_value)
    type1 = np.mean(null_check > critical_value)
    expected_errors = sum(
        float(sizes[domains == domain].sum()) * eps
        for domain, eps in eps_by_domain.items()
    )
    return {
        "power": float(power),
        "type1": float(type1),
        "expected_errors": float(expected_errors),
        "critical_value": critical_value,
        "calibration_draws": calibration_used,
    }


# --------------------------------------------------------------------------
# Designs grounded in the real RuVerBench structure
# --------------------------------------------------------------------------

# From artifacts/runs/.../inventory.json, an exact local tiktoken count.
TOKENS_PER_CRITERION = {
    "deepresearch": 14_337_415 / 1_615,   # 8,878 -- reports average 7.1K tokens
    "agenticcoding": 40_549_256 / 843,    # 48,101 -- trajectories average 49.4K tokens
}

DEFAULT_FROZEN_MANIFEST = Path(
    "artifacts/runs/20260831_gpt54_mvp_001/batch_manifest.json"
)


def load_sizes(raw_root: Path) -> dict[str, object]:
    """Per-task criteria counts and ID maps, taken from released labels."""
    import json as _json

    dr = _json.loads((raw_root / "benchmark" / "deepresearch_labels.json").read_text())
    dr_all, dr_drb2 = [], []
    dr_by_id, drb2_by_id = {}, {}
    for rec in dr:
        k = len(rec["result"]["coverage_results"])
        if k == 0:
            continue
        dr_all.append(k)
        dr_by_id[rec["id"]] = k
        if rec["id"].startswith("DRB2"):
            dr_drb2.append(k)
            drb2_by_id[rec["id"]] = k

    ac_raw = _json.loads((raw_root / "benchmark" / "agenticcoding_labels.json").read_text())
    selected = {
        _json.loads(line)["instance_id"]
        for line in (raw_root / "benchmark" / "agenticcoding_dataset.jsonl").read_text().splitlines()
        if line.strip()
    }
    ac = []
    ac_by_id = {}
    for rec in ac_raw["results"]:
        if rec["instance_id"] not in selected:
            continue
        k = sum(len(rec[g]["checks"]) for g in rec if g != "instance_id")
        if k:
            ac.append(k)
            ac_by_id[rec["instance_id"]] = k

    return {
        "deepresearch": np.array(dr_all),
        "deepresearch_drb2": np.array(dr_drb2),
        "agenticcoding": np.array(ac),
        "deepresearch_by_id": dr_by_id,
        "deepresearch_drb2_by_id": drb2_by_id,
        "agenticcoding_by_id": ac_by_id,
    }


def build_designs(
    sizes: dict[str, object],
    seed: int = 20260831,
    frozen_manifest: Path | dict | None = DEFAULT_FROZEN_MANIFEST,
) -> dict[str, dict]:
    """Candidate populations plus the exact frozen paid design.

    Synthetic alternatives are costed on measured average input tokens only. The
    frozen design additionally carries the manifest's exact token inventory and
    conservative all-in upper cost (fast lane + formal Batch + retry reserve).
    These are deliberately different cost bases and must not be compared as though
    they were equivalent.
    """
    dr, drb2, ac = sizes["deepresearch"], sizes["deepresearch_drb2"], sizes["agenticcoding"]
    dr_by_id = sizes["deepresearch_by_id"]
    ac_by_id = sizes["agenticcoding_by_id"]

    def cost_tokens(spec: list[tuple[str, np.ndarray]]) -> float:
        return sum(float(s.sum()) * TOKENS_PER_CRITERION[dom] for dom, s in spec)

    def make(label: str, spec: list[tuple[str, np.ndarray]]) -> dict:
        allsizes = np.concatenate([s for _, s in spec])
        domains = np.concatenate([np.full(len(s), dom, dtype=object) for dom, s in spec])
        input_tokens = cost_tokens(spec)
        return {
            "label": label,
            "sizes": allsizes,
            "domains": domains,
            "n_criteria": int(allsizes.sum()),
            "input_tokens": input_tokens,
            "composition": {dom: int(s.sum()) for dom, s in spec},
            "cost_accounting": {
                "basis": "estimated input tokens only; excludes output, reasoning, retries, and fast lane",
                "input_tokens": input_tokens,
                "all_in_upper_cost_usd": None,
            },
        }

    designs = {
        "DR full": make("DR full", [("deepresearch", dr)]),
        "DR DRB2 only (high k)": make("DR DRB2 only (high k)", [("deepresearch", drb2)]),
        "AC full": make("AC full", [("agenticcoding", ac)]),
        "DR + AC full": make("DR + AC full", [("deepresearch", dr), ("agenticcoding", ac)]),
    }

    manifest = None
    if isinstance(frozen_manifest, dict):
        manifest = frozen_manifest
    elif frozen_manifest is not None and Path(frozen_manifest).exists():
        manifest = json.loads(Path(frozen_manifest).read_text())

    criterion_budget = 595
    if manifest is not None:
        missing_dr = [i for i in manifest["deepresearch_task_ids"] if i not in dr_by_id]
        missing_ac = [i for i in manifest["agenticcoding_task_ids"] if i not in ac_by_id]
        if missing_dr or missing_ac:
            raise ValueError(f"manifest IDs absent from released labels: DR={missing_dr}, AC={missing_ac}")
        frozen_dr = np.array([dr_by_id[i] for i in manifest["deepresearch_task_ids"]])
        frozen_ac = np.array([ac_by_id[i] for i in manifest["agenticcoding_task_ids"]])
        if int(frozen_dr.sum()) != int(manifest["deepresearch_criteria"]):
            raise ValueError("manifest DeepResearch task IDs do not reproduce criterion total")
        if int(frozen_ac.sum()) != int(manifest["agenticcoding_criteria"]):
            raise ValueError("manifest AgenticCoding task IDs do not reproduce criterion total")
        frozen = make(
            "frozen manifest: 74 DR + 50 AC",
            [("deepresearch", frozen_dr), ("agenticcoding", frozen_ac)],
        )
        frozen["input_tokens"] = int(manifest["total_tiktoken_input_tokens"])
        frozen["task_ids"] = {
            "deepresearch": list(manifest["deepresearch_task_ids"]),
            "agenticcoding": list(manifest["agenticcoding_task_ids"]),
        }
        frozen["cost_accounting"] = {
            "basis": "exact frozen manifest and conservative budget ledger",
            "tiktoken_input_tokens": int(manifest["total_tiktoken_input_tokens"]),
            "estimated_input_tokens": int(manifest["total_estimated_input_tokens"]),
            "fast_lane_actual_cost_usd": float(manifest["fast_lane_actual_cost_usd"]),
            "formal_upper_cost_usd": float(manifest["formal_upper_cost_usd"]),
            "retry_reserve_usd": float(manifest["retry_reserve_usd"]),
            "all_in_upper_cost_usd": float(manifest["total_upper_cost_usd"]),
        }
        designs["frozen manifest 74 DR + 50 AC"] = frozen
        criterion_budget = int(frozen["n_criteria"])

    # Same criterion budget as the current plan, but spent only on DeepResearch.
    n_dr = int(np.searchsorted(np.cumsum(dr), criterion_budget) + 1)
    designs["frozen criterion budget, DR only"] = make(
        "frozen criterion budget, DR only", [("deepresearch", dr[:n_dr])])

    # Same criterion budget concentrated on the highest-k tasks available.
    order = np.argsort(-drb2)
    cum = np.cumsum(drb2[order])
    n_hi = int(np.searchsorted(cum, criterion_budget) + 1)
    designs["frozen criterion budget, highest k"] = make(
        "frozen criterion budget, highest k", [("deepresearch", drb2[order][:n_hi])])
    return designs


# --------------------------------------------------------------------------
# Multi-judge designs
# --------------------------------------------------------------------------

def _norm_sf(z: float) -> float:
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def _chi2_sf_even(x: float, df: int) -> float:
    """Survival function of chi-square with even df, by the exact finite series."""
    k = df // 2
    term = math.exp(-x / 2.0)
    total = term
    for i in range(1, k):
        term *= (x / 2.0) / i
        total += term
    return min(1.0, total)


def combined_power(
    sizes: np.ndarray, eps_list: list[float], n_judges: int, rho: float,
    n_sim: int, rng: np.random.Generator, alpha: float = 0.05,
) -> float:
    """Power when several judges grade the SAME tasks and their tests are combined.

    Each judge is an independent replicate of the error process over one fixed task
    structure, so Fisher's method applies to their one-sided Tarone p-values. This is
    the cheapest way to buy power here: judge passes are far cheaper than new tasks,
    and the same design also supplies the cross-judge stability check that a
    single-judge estimate of rho would need in order to generalise.
    """
    hits = 0
    for _ in range(n_sim):
        stat = 0.0
        for j in range(n_judges):
            e = simulate(sizes, eps_list[j % len(eps_list)], rho, rng)
            p = max(_norm_sf(tarone_z(e, sizes)), 1e-12)
            stat += -2.0 * math.log(p)
        hits += _chi2_sf_even(stat, 2 * n_judges) < alpha
    return hits / n_sim


def _norm_cdf(z: np.ndarray) -> np.ndarray:
    return 0.5 * (1.0 + np.vectorize(math.erf)(z / math.sqrt(2.0)))


def simulate_judges(
    sizes: np.ndarray, eps_list: list[float], n_judges: int, rho: float,
    omega: float, rng: np.random.Generator,
) -> list[np.ndarray]:
    """Several judges over the same tasks, sharing a fraction `omega` of task difficulty.

    `combined_power` assumes the judges' tests are independent. They grade the same
    tasks, so if difficulty is shared their statistics are correlated and Fisher's
    method could be anti-conservative. `omega` interpolates: 0 is the independence
    assumption, 1 makes every judge's difficulty ranking identical.

    Coupling is done by rank, not by an inverse-CDF transform. Each judge's Beta draw
    is generated directly and then permuted onto the shared ranking, so the marginal is
    preserved exactly by construction. Two alternatives were tried and rejected: a
    linear mix of uniforms does not stay uniform and silently shrinks the effective
    rho, and a numerical Beta inverse-CDF on a uniform grid mishandles the integrable
    singularity at zero when a < 1, which is the usual case here (a = 0.45 at
    eps = 0.15, rho = 0.25).
    """
    n = len(sizes)
    if rho <= 1e-9:
        return [rng.binomial(sizes, eps_list[j % len(eps_list)]) for j in range(n_judges)]
    z_shared = rng.standard_normal(n)
    out = []
    for j in range(n_judges):
        a, b = _ab(eps_list[j % len(eps_list)], rho)
        p = np.sort(rng.beta(a, b, size=n))
        z = math.sqrt(omega) * z_shared + math.sqrt(1.0 - omega) * rng.standard_normal(n)
        out.append(rng.binomial(sizes, p[np.argsort(np.argsort(z))]))
    return out


def combined_power_shared(
    sizes: np.ndarray, eps_list: list[float], n_judges: int, rho: float,
    omega: float, n_sim: int, rng: np.random.Generator, alpha: float = 0.05,
) -> float:
    """Fisher-combined power when judges share a fraction `omega` of task difficulty."""
    hits = 0
    for _ in range(n_sim):
        stat = 0.0
        for e in simulate_judges(sizes, eps_list, n_judges, rho, omega, rng):
            stat += -2.0 * math.log(max(_norm_sf(tarone_z(e, sizes)), 1e-12))
        hits += _chi2_sf_even(stat, 2 * n_judges) < alpha
    return hits / n_sim
