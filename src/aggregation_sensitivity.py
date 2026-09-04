"""How much of a benchmark's exposure to judge error is chosen by its aggregation rule?

Mercor runs two flagship rubric benchmarks with *different* primary metrics:

* APEX-Agents makes Pass@1 primary -- "the proportion of tasks where the agents' outputs
  meet all criteria" (arXiv:2601.14242). A conjunction.
* APEX-Accounting makes Mean Criteria@3 primary -- "the percentage of rubric criteria met"
  (arXiv:2607.27189), on the stated rationale that partial credit separates a model that
  completes most of a task from one that fails outright. A linear functional.

Both underwrite their headline with the same kind of evidence -- a criterion-level judge
validation against expert majority vote (98.5% / 97.1% accuracy) -- and both report the
same kind of interval: a task-level bootstrap, resampling tasks with the judge's labels
carried along as fixed.

That symmetry of evidence is not matched by a symmetry of exposure, and the reason is
elementary. Write the judge's label as ``Yhat_j`` and the reference label as ``Y_j``.

  LINEAR.  E[mean_j Yhat_j] = (1 - FNR) * E[mean_j Y_j] + FPR * (1 - E[mean_j Y_j]).
  Expectation is linear, so *no term involving the dependence between criteria appears*.
  The marginal error rates alone invert it: Rogan-Gladen. Whatever the within-task error
  correlation is, it cancels out of the mean.

  CONJUNCTIVE.  E[prod_j Yhat_j] depends on the full joint law of the error vector. Two
  judges with identical FNR and FPR but different clustering give different Pass@1. The
  published margins do not pin it down; that gap is exactly the identified set this
  project's LP measures.

So the same validation evidence certifies a linear headline and fails to certify a
conjunctive one. This module measures the size of that asymmetry on real judge outputs.

Three quantities per run:

1. Distortion of each metric, absolute and relative to its own base rate.
2. Whether a marginal-only correction recovers the reference value. For the linear metric
   this is Rogan-Gladen and should work. For the conjunctive metric a practitioner has to
   supply a joint; we give them the most natural proxy available (the judge's own
   criteria-count and failure-count profile) plus the fitted rho, and measure the residual.
3. The interval a task-bootstrap reports against the interval that also carries the
   judge-error component, for each metric.

No API cost: this reads prediction files already on disk.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from src.apex_propagation import prob_all_events, prob_no_event
from src.rho_power import fit as fit_rho

RUNS = {
    "DR Gemini 3.1 Pro": "artifacts/runs/20260901_cross_provider_dr_001/gemini_predictions.jsonl",
    "DR Qwen-plus": "artifacts/runs/20260901_qwen_plus_dr_001/qwen_predictions.jsonl",
    "AC Qwen-plus": "artifacts/runs/20260901_qwen_ac_001/qwen_predictions.jsonl",
    "AC DeepSeek v4-pro": "artifacts/runs/20260902_deepseek_ac_001/deepseek_predictions.jsonl",
}


# --------------------------------------------------------------------------
# Population
# --------------------------------------------------------------------------

def load_tasks(path: Path) -> list[dict]:
    """Whole tasks with every criterion resolved. Unresolved tasks are dropped whole.

    A task is the unit because both metrics are task-uniform averages and a conjunction
    over a partially observed task is undefined.
    """
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    by: dict[str, list[dict]] = defaultdict(list)
    dropped = {r["task_id"] for r in rows if r.get("prediction") is None}
    for r in rows:
        if r.get("prediction") is not None:
            by[r["task_id"]].append(r)
    for t in dropped:
        by.pop(t, None)

    out = []
    for t in sorted(by):
        crit = sorted(by[t], key=lambda r: r.get("criterion_index", 0))
        g = np.array([bool(c["gold"]) for c in crit])
        p = np.array([bool(c["prediction"]) for c in crit])
        out.append({"task_id": t, "gold": g, "pred": p, "k": len(crit)})
    return out


def rates(tasks: list[dict]) -> tuple[float, float]:
    """Criterion-level FNR and FPR, pooled -- what a validation panel would publish.

    FNR = P(judge says not-met | reference says met). FPR = P(judge says met | not met).
    """
    g = np.concatenate([t["gold"] for t in tasks])
    p = np.concatenate([t["pred"] for t in tasks])
    fnr = float(np.sum(g & ~p) / max(np.sum(g), 1))
    fpr = float(np.sum(~g & p) / max(np.sum(~g), 1))
    return fnr, fpr


# --------------------------------------------------------------------------
# The two aggregation rules
# --------------------------------------------------------------------------

def mean_criteria(tasks: list[dict], key: str) -> float:
    """Task-uniform mean of the per-task fraction of criteria met (APEX-Accounting shape)."""
    return float(np.mean([t[key].mean() for t in tasks]))


def pass_at_1(tasks: list[dict], key: str) -> float:
    """Fraction of tasks meeting every criterion (APEX-Agents shape)."""
    return float(np.mean([bool(t[key].all()) for t in tasks]))


# --------------------------------------------------------------------------
# Marginal-only correction, applied to each rule
# --------------------------------------------------------------------------

def rogan_gladen(observed: float, fnr: float, fpr: float) -> float:
    """Invert a linear metric using marginal rates alone. No dependence assumption needed."""
    denom = 1.0 - fnr - fpr
    if abs(denom) < 1e-9:
        return float("nan")
    return (observed - fpr) / denom


def conjunctive_forward(profile: list[tuple[int, int]], fnr: float, fpr: float,
                        rho: float) -> float:
    """Judged pass rate implied by a (k, n_failed) profile of *reference* task states.

    A task whose reference has all k met is judged pass iff no criterion draws a false
    negative. A task with f reference-failed criteria is judged pass iff all f draw false
    positives AND none of the remaining k-f draws a false negative.
    """
    tot = 0.0
    for k, f in profile:
        if f == 0:
            tot += prob_no_event(k, fnr, rho)
        else:
            tot += prob_all_events(f, fpr, rho) * prob_no_event(k - f, fnr, rho)
    return tot / max(len(profile), 1)


def conjunctive_correct(tasks: list[dict], fnr: float, fpr: float, rho: float) -> float:
    """Best a practitioner can do for Pass@1 from marginals plus a proxy joint.

    The inversion needs the distribution of (k, n_failed) over *reference* task states,
    which is unobserved -- that is the whole identification problem. The only proxy on hand
    is the judge's own profile, so we use it and solve for the reference pass rate that
    reproduces the observed judged pass rate.

    Concretely: scale the judged profile's failure counts by a factor s, and find s such
    that the forward model matches the observation. The returned value is the implied
    reference Pass@1 under that profile.
    """
    obs = pass_at_1(tasks, "pred")
    judged_profile = [(t["k"], int((~t["pred"]).sum())) for t in tasks]

    def implied(s: float) -> tuple[float, float]:
        # s scales how many criteria a failing task actually fails; s=1 trusts the judge.
        prof = []
        for k, f in judged_profile:
            f2 = 0 if f == 0 else max(1, min(k, int(round(f * s))))
            prof.append((k, f2))
        ref_pass = float(np.mean([f == 0 for _, f in prof]))
        return conjunctive_forward(prof, fnr, fpr, rho), ref_pass

    # The judged profile has a fixed count of judged-pass tasks; the free quantity is how
    # many judged-fail tasks are truly passes. Sweep that directly.
    judged_fail = [i for i, (_, f) in enumerate(judged_profile) if f > 0]
    best, best_ref, best_n = None, float("nan"), -1
    for n_promote in range(len(judged_fail) + 1):
        prof = list(judged_profile)
        for i in judged_fail[:n_promote]:
            prof[i] = (prof[i][0], 0)
        ref_pass = float(np.mean([f == 0 for _, f in prof]))
        fwd = conjunctive_forward(prof, fnr, fpr, rho)
        d = abs(fwd - obs)
        if best is None or d < best:
            best, best_ref, best_n = d, ref_pass, n_promote
    # n=0 means the forward model already overshoots the observation with no promotion:
    # the search hit the boundary and no admissible reference profile reproduces the data.
    return {"corrected": best_ref, "n_promote": best_n,
            "forward_residual": best, "boundary": best_n == 0}


# --------------------------------------------------------------------------
# Intervals: task bootstrap, and task bootstrap + judge error
# --------------------------------------------------------------------------

def intervals(tasks: list[dict], fnr: float, fpr: float, rho: float,
              n_boot: int = 4000, seed: int = 20260903) -> dict:
    """Two interval widths per metric.

    ``task`` resamples tasks with the judge's labels fixed -- what APEX publishes.
    ``task+judge`` additionally redraws the judge's labels from the fitted error model on
    each resample, so criterion-level measurement error contributes variance.
    """
    rng = np.random.default_rng(seed)
    n = len(tasks)
    gold_arr = [t["gold"] for t in tasks]
    pred_arr = [t["pred"] for t in tasks]

    mc_t, p1_t, mc_j, p1_j = [], [], [], []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        mc_t.append(np.mean([pred_arr[i].mean() for i in idx]))
        p1_t.append(np.mean([bool(pred_arr[i].all()) for i in idx]))

        # Redraw judge labels on the resampled tasks from the fitted model.
        mcs, p1s = [], []
        for i in idx:
            g = gold_arr[i]
            k = len(g)
            # Exchangeable per-task error propensity (beta-binomial), one draw per task.
            e_fn = _draw_rate(rng, fnr, rho)
            e_fp = _draw_rate(rng, fpr, rho)
            u = rng.random(k)
            lab = np.where(g, u > e_fn, u < e_fp)
            mcs.append(lab.mean())
            p1s.append(bool(lab.all()))
        mc_j.append(np.mean(mcs))
        p1_j.append(np.mean(p1s))

    def w(a):
        lo, hi = np.percentile(a, [2.5, 97.5])
        return float(hi - lo)

    return {
        "mean_criteria_task_width": w(mc_t),
        "mean_criteria_taskjudge_width": w(mc_j),
        "pass1_task_width": w(p1_t),
        "pass1_taskjudge_width": w(p1_j),
    }


def _draw_rate(rng: np.random.Generator, mean: float, rho: float) -> float:
    """One task's error propensity. rho=0 collapses to the pooled rate."""
    if rho <= 1e-9 or mean <= 0 or mean >= 1:
        return mean
    conc = (1.0 - rho) / rho
    return float(rng.beta(mean * conc, (1.0 - mean) * conc))


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------

def analyse(name: str, path: Path, n_boot: int) -> dict:
    tasks = load_tasks(path)
    fnr, fpr = rates(tasks)

    errs = np.array([int((t["gold"] != t["pred"]).sum()) for t in tasks])
    ks = np.array([t["k"] for t in tasks])
    rho = float(fit_rho(errs, ks)["rho_hat"])

    mc_gold, mc_pred = mean_criteria(tasks, "gold"), mean_criteria(tasks, "pred")
    p1_gold, p1_pred = pass_at_1(tasks, "gold"), pass_at_1(tasks, "pred")

    mc_corr = rogan_gladen(mc_pred, fnr, fpr)
    p1_sol = conjunctive_correct(tasks, fnr, fpr, rho)
    p1_corr = p1_sol["corrected"]

    out = {
        "run": name, "tasks": len(tasks), "criteria": int(ks.sum()),
        "fnr": fnr, "fpr": fpr, "rho": rho,
        "mean_criteria": {
            "gold": mc_gold, "judged": mc_pred,
            "bias_pp": 100 * (mc_pred - mc_gold),
            "relative_pct": 100 * (mc_pred - mc_gold) / mc_gold,
            "corrected": mc_corr,
            "residual_pp": 100 * (mc_corr - mc_gold),
        },
        "pass_at_1": {
            "gold": p1_gold, "judged": p1_pred,
            "bias_pp": 100 * (p1_pred - p1_gold),
            "relative_pct": 100 * (p1_pred - p1_gold) / max(p1_gold, 1e-9),
            "corrected": p1_corr,
            "residual_pp": 100 * (p1_corr - p1_gold),
            "boundary": p1_sol["boundary"],
            "forward_residual_pp": 100 * p1_sol["forward_residual"],
        },
    }
    out.update(intervals(tasks, fnr, fpr, rho, n_boot=n_boot))
    # The comparison that matters for a leaderboard: how large is the omitted bias
    # relative to the interval the benchmark actually publishes?
    out["mean_criteria"]["bias_over_width"] = (
        abs(out["mean_criteria"]["bias_pp"]) / (100 * out["mean_criteria_task_width"]))
    out["mean_criteria"]["residual_over_width"] = (
        abs(out["mean_criteria"]["residual_pp"]) / (100 * out["mean_criteria_task_width"]))
    out["pass_at_1"]["bias_over_width"] = (
        abs(out["pass_at_1"]["bias_pp"]) / (100 * out["pass1_task_width"]))
    out["pass_at_1"]["residual_over_width"] = (
        abs(out["pass_at_1"]["residual_pp"]) / (100 * out["pass1_task_width"]))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="artifacts/reports/aggregation_sensitivity.json")
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()

    res = [analyse(n, Path(p), a.boot) for n, p in RUNS.items()]

    print(f"{'run':22} {'metric':16} {'gold':>7} {'judged':>7} {'bias':>8} {'rel':>8} {'resid':>8}")
    print("-" * 82)
    for r in res:
        for key, label in (("mean_criteria", "Mean Criteria"), ("pass_at_1", "Pass@1")):
            m = r[key]
            print(f"{r['run']:22} {label:16} {100*m['gold']:6.1f}% {100*m['judged']:6.1f}% "
                  f"{m['bias_pp']:+7.2f}pp {m['relative_pct']:+7.1f}% {m['residual_pp']:+7.2f}pp")
        print()

    print(f"{'run':22} {'MC task':>9} {'MC +judge':>10} {'P1 task':>9} {'P1 +judge':>10}")
    print("-" * 66)
    for r in res:
        print(f"{r['run']:22} {100*r['mean_criteria_task_width']:8.2f}pp "
              f"{100*r['mean_criteria_taskjudge_width']:9.2f}pp "
              f"{100*r['pass1_task_width']:8.2f}pp {100*r['pass1_taskjudge_width']:9.2f}pp")

    print(f"\n{'run':22} {'MC resid/width':>15} {'P1 resid/width':>15} {'P1 solution':>14}")
    print("-" * 70)
    for r in res:
        st = "boundary" if r["pass_at_1"]["boundary"] else f"interior"
        print(f"{r['run']:22} {r['mean_criteria']['residual_over_width']:14.0%} "
              f"{r['pass_at_1']['residual_over_width']:14.0%} {st:>14}")

    Path(a.out).write_text(json.dumps(res, indent=2))
    print(f"\nwrote {a.out}")


if __name__ == "__main__":
    main()
