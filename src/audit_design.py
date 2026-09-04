"""Frozen-policy, held-out evaluation of expert-audit designs against a full baseline stack.

The earlier acquisition experiment (`src/acquisition_policy.py`) fitted the judge's error
rates on the same released-gold population it then evaluated on. Its own docstring says so.
That establishes feasibility and nothing more: a policy tuned on the data it is scored on
can look efficient without being able to repeat the trick on data it has not seen.

This module replaces that with the design a prospective claim requires.

    calibration split  ->  fit rates, doubt model, strata, allocation  ->  FREEZE
    evaluation split   ->  repeated probability sampling, never touched during calibration

Nothing fitted on the evaluation split. The estimand is the evaluation split's own
reference pass rate, so the comparison is internal to that split and the calibration data
contributes only the frozen policy.

**The baseline stack.** A method that beats nothing is not evidence. Six designs, all
priced on the same axis (expected audited tasks):

* ``judge_only`` -- spend zero. Report the judge's pass rate with a task-level interval.
  This is what APEX-Agents and APEX-Accounting publish. It is the anchor that says what
  buying expert labels has to improve on, and its coverage is the cost of not buying them.
* ``human_srs`` -- audit B tasks at random, estimate from those alone. The anchor that says
  what the judge is worth: any judge-assisted method must beat this at equal budget or the
  judge is contributing nothing.
* ``task_ppi`` -- audit B at random, then prediction-powered inference. The obvious correct
  method, and the first thing a reviewer will ask why not.
* ``strat_ppi`` -- StratPPI: stratify by frozen doubt, allocate by frozen within-stratum
  residual spread, PPI within strata.
* ``doubt_ipw`` -- Poisson sampling with frozen doubt-proportional inclusion probabilities,
  Horvitz-Thompson corrected. The candidate.
* ``full_audit`` -- audit everything. The ceiling: no design can be narrower at valid
  coverage, so it fixes the top of the scale that improvements are measured against.

**What is being measured.** Coverage first -- a narrower interval that does not cover is
not an improvement, it is a bug. Then width at equal expected cost. Then the fraction of
the achievable precision gain a method captures,

    capture = (width(human_srs) - width(method)) / (width(human_srs) - width(full_audit))

which is 0 for a method that adds nothing to random auditing and 1 for one that matches the
oracle at a fraction of its cost.

No API cost: reads prediction files already on disk.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

import numpy as np

from src.apex_propagation import wilson_interval
from src.rho_power import fit as fit_rho

RUNS = {
    "DR Gemini 3.1 Pro": "artifacts/runs/20260901_cross_provider_dr_001/gemini_predictions.jsonl",
    "DR Qwen-plus": "artifacts/runs/20260901_qwen_plus_dr_001/qwen_predictions.jsonl",
    "AC Qwen-plus": "artifacts/runs/20260901_qwen_ac_001/qwen_predictions.jsonl",
    "AC DeepSeek v4-pro": "artifacts/runs/20260902_deepseek_ac_001/deepseek_predictions.jsonl",
}
Z = 1.959963984540054


# --------------------------------------------------------------------------
# Population
# --------------------------------------------------------------------------

def load_population(path: Path) -> dict[str, np.ndarray]:
    """Per-task reference verdict, judge verdict, and judge-visible features.

    Tasks with any unresolved criterion are dropped whole: a conjunction over a partially
    observed task is undefined.
    """
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    by: dict[str, list[dict]] = defaultdict(list)
    unresolved = {r["task_id"] for r in rows if r.get("prediction") is None}
    for r in rows:
        if r.get("prediction") is not None:
            by[r["task_id"]].append(r)
    for t in unresolved:
        by.pop(t, None)

    tasks = sorted(by)
    return {
        "tasks": np.array(tasks),
        "gold": np.array([all(bool(x["gold"]) for x in by[t]) for t in tasks]),
        "pred": np.array([all(bool(x["prediction"]) for x in by[t]) for t in tasks]),
        "k": np.array([len(by[t]) for t in tasks]),
        "pred_failed": np.array(
            [sum(1 for x in by[t] if not bool(x["prediction"])) for t in tasks]),
        "crit_gold": [np.array([bool(x["gold"]) for x in by[t]]) for t in tasks],
        "crit_pred": [np.array([bool(x["prediction"]) for x in by[t]]) for t in tasks],
    }


def subset(pop: dict, idx: np.ndarray) -> dict:
    out = {}
    for key, val in pop.items():
        out[key] = [val[i] for i in idx] if isinstance(val, list) else val[idx]
    return out


# --------------------------------------------------------------------------
# The frozen policy
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class FrozenPolicy:
    """Everything the evaluation split is allowed to know, fitted only on calibration."""
    fnr: float
    fpr: float
    rho: float
    n_strata: int
    doubt_edges: tuple[float, ...]          # interior quantile cuts of calibration doubt
    stratum_resid_sd: tuple[float, ...]     # within-stratum |gold - pred| spread, frozen
    ipw_floor: float
    calibration_tasks: tuple[str, ...] = field(default=(), repr=False)


def verdict_doubt(k: np.ndarray, pred: np.ndarray, pred_failed: np.ndarray,
                  fnr: float, fpr: float) -> np.ndarray:
    """P(the judge's task verdict is wrong), from judge-visible quantities only.

    Judge says pass: wrong iff some criterion it called met is really failed -- a false
    positive on that criterion. Judge says fail: wrong iff every criterion it called failed
    is really met, each a false negative.
    """
    doubt = np.empty(len(k), dtype=float)
    for i in range(len(k)):
        if pred[i]:
            doubt[i] = 1.0 - (1.0 - fpr) ** int(k[i])
        else:
            doubt[i] = fnr ** max(int(pred_failed[i]), 1)
    return doubt


def calibrate(cal: dict, n_strata: int = 4, ipw_floor: float = 0.15) -> FrozenPolicy:
    """Fit every free quantity on the calibration split, then freeze."""
    cg = np.concatenate(cal["crit_gold"])
    cp = np.concatenate(cal["crit_pred"])
    fnr = float(np.sum(cg & ~cp) / max(np.sum(cg), 1))
    fpr = float(np.sum(~cg & cp) / max(np.sum(~cg), 1))

    errs = np.array([int((g != p).sum()) for g, p in zip(cal["crit_gold"], cal["crit_pred"])])
    rho = float(fit_rho(errs, cal["k"])["rho_hat"])

    d = verdict_doubt(cal["k"], cal["pred"], cal["pred_failed"], fnr, fpr)
    qs = np.linspace(0, 1, n_strata + 1)[1:-1]
    edges = tuple(float(x) for x in np.quantile(d, qs))

    resid = cal["gold"].astype(float) - cal["pred"].astype(float)
    lab = np.digitize(d, edges)
    sds = []
    for h in range(n_strata):
        r = resid[lab == h]
        sds.append(float(r.std(ddof=1)) if len(r) > 1 else 1.0)
    # A stratum with no observed disagreement would otherwise be allocated zero budget and
    # could never reveal one. Floor it so every stratum keeps positive allocation.
    floor_sd = max(1e-3, 0.05 * max(sds))
    sds = tuple(max(s, floor_sd) for s in sds)

    return FrozenPolicy(fnr=fnr, fpr=fpr, rho=rho, n_strata=n_strata,
                        doubt_edges=edges, stratum_resid_sd=sds, ipw_floor=ipw_floor,
                        calibration_tasks=tuple(cal["tasks"]))


# --------------------------------------------------------------------------
# Estimators
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# One variance decomposition, applied to every design
# --------------------------------------------------------------------------
#
# Every estimator here targets the same quantity on the same scale: the reference pass rate
# of the task *distribution* the evaluation split is drawn from. That is what APEX's
# task-level bootstrap already targets -- resampling tasks with replacement asks what
# another draw of tasks would have given.
#
# Each estimate is a population judge term plus an audited correction, so its variance
# splits into two sources that must both be counted:
#
#     Var(theta_hat)  =  Var(Y)/N            which tasks the benchmark drew
#                     +  design variance     which tasks the audit happened to buy
#
# The first term is common to every design and is the floor: `full_audit` pays only it, so
# no design can be narrower at valid coverage, which is what makes it the ceiling `capture`
# is measured against. The second term is what a budget buys down, and it is the only place
# the designs differ.
#
# Var(Y) = Var(f) + Var(r) + 2Cov(f, r) with f the judge label and r = reference - f. Var(f)
# is known on every task; Var(r) and Cov(f, r) are estimated from the audited subsample,
# with inverse-probability weights wherever the audit was targeted rather than random.
# Dropping the covariance -- the two-term form usually quoted, exact only as n/N -> 0 --
# makes every interval conservative enough to cover 100% of the time and hides the
# differences between designs behind a common safety margin.


def _var_mean(x: np.ndarray) -> float:
    n = len(x)
    return float("inf") if n < 2 else float(x.var(ddof=1)) / n


def _var_Y(pred: np.ndarray, raw: np.ndarray, sel_pred: np.ndarray,
           w: np.ndarray | None = None) -> float:
    """Population variance of the reference label, from the audited subsample.

    ``w`` are inverse-probability weights, normalised to sum to the audited count; omit
    them when the audit was a simple or stratified random sample.
    """
    if len(raw) < 2:
        return float(pred.var(ddof=1))
    if w is None:
        w = np.ones(len(raw))
    w = w / w.sum() * len(raw)
    rbar = float(np.average(raw, weights=w))
    var_r = float(np.average((raw - rbar) ** 2, weights=w)) * len(raw) / (len(raw) - 1)
    cov = float(np.average((sel_pred - pred.mean()) * (raw - rbar), weights=w))
    return max(float(pred.var(ddof=1)) + var_r + 2.0 * cov, 1e-12)


def _normal(est: float, var: float) -> tuple[float, float, float]:
    se = float(np.sqrt(max(var, 1e-18)))
    return est, est - Z * se, est + Z * se


def _proportion(y: np.ndarray) -> tuple[float, float, float]:
    """Wilson interval for a proportion.

    A normal interval on 8 Bernoulli draws at p = 0.10 under-covers badly, so scoring the
    human-only baseline with one would handicap the very baseline every judge-assisted
    method has to beat. The comparison is only informative if each estimator gets the
    interval a competent analyst would actually use for it.
    """
    lo, hi = wilson_interval(int(y.sum()), len(y))
    return float(y.mean()), lo, hi


def est_judge_only(ev: dict, pol: FrozenPolicy, rng, budget: int):
    """Zero audit spend: the judge's own rate with a task-resampling interval.

    This is exactly what APEX publishes. Its interval is honest about task sampling and
    silent about the judge, so its coverage here measures what that silence costs.
    """
    return (*_proportion(ev["pred"]), 0)


def est_full_audit(ev: dict, pol: FrozenPolicy, rng, budget: int):
    return (*_proportion(ev["gold"]), len(ev["gold"]))


def est_human_srs(ev: dict, pol: FrozenPolicy, rng, budget: int):
    idx = rng.choice(len(ev["gold"]), budget, replace=False)
    return (*_proportion(ev["gold"][idx]), budget)


def est_task_ppi(ev: dict, pol: FrozenPolicy, rng, budget: int):
    pred = ev["pred"].astype(float)
    n_pop = len(pred)
    idx = rng.choice(n_pop, budget, replace=False)
    raw = ev["gold"][idx].astype(float) - pred[idx]
    est = float(pred.mean() + raw.mean())
    design = float(raw.var(ddof=1)) * (1.0 / budget - 1.0 / n_pop) if budget > 1 else np.inf
    var = _var_Y(pred, raw, pred[idx]) / n_pop + max(design, 0.0)
    return (*_normal(est, var), budget)


def est_strat_ppi(ev: dict, pol: FrozenPolicy, rng, budget: int):
    """StratPPI on frozen strata with frozen Neyman weights.

    Stratum boundaries and within-stratum residual spreads both come from calibration; the
    evaluation split supplies only stratum membership, which is judge-visible.
    """
    d = verdict_doubt(ev["k"], ev["pred"], ev["pred_failed"], pol.fnr, pol.fpr)
    lab = np.digitize(d, pol.doubt_edges)
    pred = ev["pred"].astype(float)
    n_pop = len(pred)

    sizes = np.array([int((lab == h).sum()) for h in range(pol.n_strata)])
    weight = sizes * np.array(pol.stratum_resid_sd)
    if weight.sum() <= 0:
        return est_task_ppi(ev, pol, rng, budget)
    alloc = np.floor(budget * weight / weight.sum()).astype(int)
    alloc = np.maximum(alloc, np.where(sizes > 1, 2, sizes))
    alloc = np.minimum(alloc, sizes)
    while alloc.sum() > budget and np.any(alloc > 2):
        h = int(np.argmax(np.where(alloc > 2, alloc, -1)))
        alloc[h] -= 1
    while alloc.sum() < budget and np.any(alloc < sizes):
        h = int(np.argmax(np.where(alloc < sizes, sizes - alloc, -1)))
        alloc[h] += 1

    est, design, used = float(pred.mean()), 0.0, 0
    all_raw, all_pred, all_w = [], [], []
    for h in range(pol.n_strata):
        members = np.where(lab == h)[0]
        if len(members) == 0 or alloc[h] == 0:
            continue
        take = rng.choice(members, alloc[h], replace=False)
        raw = ev["gold"][take].astype(float) - pred[take]
        w = len(members) / n_pop
        est += w * float(raw.mean())
        if alloc[h] > 1:
            design += (w ** 2) * float(raw.var(ddof=1)) * (1.0 / alloc[h] - 1.0 / len(members))
        all_raw.append(raw); all_pred.append(pred[take])
        all_w.append(np.full(len(take), len(members) / alloc[h]))
        used += int(alloc[h])
    if not all_raw:
        return est_task_ppi(ev, pol, rng, budget)
    raw_all = np.concatenate(all_raw)
    var = _var_Y(pred, raw_all, np.concatenate(all_pred), np.concatenate(all_w)) / n_pop
    return (*_normal(est, var + max(design, 0.0)), used)


def est_doubt_ipw(ev: dict, pol: FrozenPolicy, rng, budget: int):
    """Poisson sampling with frozen doubt-proportional probabilities, HT corrected.

    Targeted auditing breaks plain PPI: it over-samples tasks where the residual is large,
    so the audited residual mean is not the population's. Knowing every inclusion
    probability and weighting by its inverse is what makes the targeting admissible.
    """
    d = verdict_doubt(ev["k"], ev["pred"], ev["pred_failed"], pol.fnr, pol.fpr)
    w = pol.ipw_floor + (1.0 - pol.ipw_floor) * (d / max(d.max(), 1e-12))
    pi = np.clip(w * (budget / w.sum()), 1e-6, 1.0)

    sel = rng.random(len(pi)) < pi
    if sel.sum() < 2:
        return float("nan"), float("nan"), float("nan"), int(sel.sum())
    pred = ev["pred"].astype(float)
    n_pop = len(pred)
    raw = ev["gold"][sel].astype(float) - pred[sel]
    est = float(pred.mean() + np.sum(raw / pi[sel]) / n_pop)
    design = float(np.sum((1.0 - pi[sel]) * (raw / pi[sel]) ** 2)) / (n_pop ** 2)
    var = _var_Y(pred, raw, pred[sel], w=1.0 / pi[sel]) / n_pop + design
    return (*_normal(est, var), int(sel.sum()))


METHODS = {
    "judge_only": est_judge_only,
    "human_srs": est_human_srs,
    "task_ppi": est_task_ppi,
    "strat_ppi": est_strat_ppi,
    "doubt_ipw": est_doubt_ipw,
    "full_audit": est_full_audit,
}


# --------------------------------------------------------------------------
# Experiment
# --------------------------------------------------------------------------

def run_split(pop: dict, cal_frac: float, budgets: Sequence[float],
              n_rep: int, seed: int, n_strata: int) -> dict:
    rng = np.random.default_rng(seed)
    n = len(pop["gold"])
    perm = rng.permutation(n)
    n_cal = int(round(cal_frac * n))
    cal = subset(pop, perm[:n_cal])
    ev = subset(pop, perm[n_cal:])

    pol = calibrate(cal, n_strata=n_strata)
    truth = float(ev["gold"].mean())

    rows = []
    for frac in budgets:
        b = max(2, int(round(frac * len(ev["gold"]))))
        for name, fn in METHODS.items():
            ests, los, his, used = [], [], [], []
            reps = 1 if name in ("judge_only", "full_audit") else n_rep
            for _ in range(reps):
                m, lo_i, hi_i, nu = fn(ev, pol, rng, b)
                if not (np.isfinite(m) and np.isfinite(lo_i) and np.isfinite(hi_i)):
                    continue
                ests.append(m); los.append(lo_i); his.append(hi_i); used.append(nu)
            if not ests:
                continue
            e, lo, hi = np.array(ests), np.array(los), np.array(his)
            rows.append({
                "budget_frac": frac, "budget_tasks": b, "method": name,
                "bias_pp": 100 * float(e.mean() - truth),
                "rmse_pp": 100 * float(np.sqrt(((e - truth) ** 2).mean())),
                "ci_width_pp": 100 * float((hi - lo).mean()),
                "coverage": float(((lo <= truth) & (truth <= hi)).mean()),
                "mean_audits": float(np.mean(used)),
                "n_valid": len(e),
            })

    # capture fraction, per budget, against the two anchors
    for frac in budgets:
        at = {r["method"]: r for r in rows if r["budget_frac"] == frac}
        srs = at.get("human_srs"); orc = at.get("full_audit")
        if not srs or not orc:
            continue
        span = srs["ci_width_pp"] - orc["ci_width_pp"]
        for r in rows:
            if r["budget_frac"] == frac and span > 1e-9:
                r["capture"] = (srs["ci_width_pp"] - r["ci_width_pp"]) / span
                # A narrower interval that does not cover is not an improvement. Capture is
                # only readable off a row whose interval is actually valid.
                r["valid"] = r["coverage"] >= 0.90

    return {
        "n_calibration": n_cal, "n_evaluation": n - n_cal,
        "eval_truth": truth, "eval_judge": float(ev["pred"].mean()),
        "policy": {"fnr": pol.fnr, "fpr": pol.fpr, "rho": pol.rho,
                   "doubt_edges": list(pol.doubt_edges),
                   "stratum_resid_sd": list(pol.stratum_resid_sd),
                   "n_strata": pol.n_strata, "ipw_floor": pol.ipw_floor},
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cal-frac", type=float, default=0.45)
    ap.add_argument("--n-rep", type=int, default=3000)
    ap.add_argument("--n-strata", type=int, default=4)
    ap.add_argument("--seed", type=int, default=20260903)
    ap.add_argument("--out", default="artifacts/reports/audit_design.json")
    a = ap.parse_args()

    budgets = (0.05, 0.10, 0.20, 0.40)
    result = {"cal_frac": a.cal_frac, "n_rep": a.n_rep, "seed": a.seed,
              "budgets": list(budgets), "runs": {}}

    for name, path in RUNS.items():
        pop = load_population(Path(path))
        res = run_split(pop, a.cal_frac, budgets, a.n_rep, a.seed, a.n_strata)
        result["runs"][name] = res
        print(f"\n=== {name} — eval split n={res['n_evaluation']}, "
              f"reference {100*res['eval_truth']:.1f}%, judge {100*res['eval_judge']:.1f}% ===")
        print(f"  frozen on n={res['n_calibration']}: FNR {res['policy']['fnr']:.4f} "
              f"FPR {res['policy']['fpr']:.4f} rho {res['policy']['rho']:.4f}")
        print(f"  {'budget':<8}{'method':<13}{'bias pp':>9}{'width pp':>10}"
              f"{'coverage':>10}{'audits':>8}{'capture':>9}")
        for r in res["rows"]:
            cap = f"{r['capture']:.2f}" if "capture" in r else "  -- "
            if not r.get("valid", True):
                cap = f"({cap.strip()})"
            print(f"  {r['budget_frac']:<8.0%}{r['method']:<13}{r['bias_pp']:>+9.2f}"
                  f"{r['ci_width_pp']:>10.2f}{r['coverage']:>10.3f}"
                  f"{r['mean_audits']:>8.1f}{cap:>9}")

    Path(a.out).write_text(json.dumps(result, indent=2, default=float))
    print(f"\nwrote {a.out}")


if __name__ == "__main__":
    main()
