"""Retrospective comparison of expert-audit acquisition policies.

The project has shown that routing every cross-judge disagreement to an expert is a poor
use of audit budget. That is a negative result. It does not show that anything better
exists, and a proposal that only says "the obvious fix fails" is weaker than one that
carries a positive baseline.

This is the positive experiment, on real judge outputs with no API cost.

**Setting.** A judge has graded every criterion. During each simulated audit, the policy
does not inspect the selected task's reference label. An audit budget buys the
true labels for a limited number of *whole tasks* -- whole, because a conjunctive task
verdict is undefined when only some of its criteria are known. The estimand is the gold
task pass rate, and the decision APEX actually makes is whether an observed gap exceeds
about one percentage point, so interval width at fixed coverage is the quantity that
matters.

**Policies compared.**

* ``human_only`` -- audit at random, estimate from audited tasks alone. The baseline any
  method must beat to justify using the judge at all.
* ``random_ppi`` -- audit at random, then prediction-powered inference: the judge's verdict
  on the full population, debiased by the audited residual.
* ``disagreement_ppi`` -- spend the budget on tasks where two judges disagree, then PPI.
  This is the policy the earlier oracle analysis found wanting; here it is measured under
  a real budget with real uncertainty rather than as an oracle bound.
* ``influence_ppi`` -- rank tasks by the probability that the judge's *task verdict* is
  wrong under the error model fitted to this project's own propagation work, then audit
  the most doubtful. The policy is derived from the propagation model rather than bolted
  on beside it.

**Why the influence score is computable after calibration.** For a task the judge marked as
passing, every criterion it marked met could be a false negative it failed to catch, so
the verdict is wrong with probability 1 - P(no true failure hidden). For a task it marked
as failing, the verdict is wrong only if every criterion it marked failed is a false
positive. Both use the judge's own predictions, the fitted FNR/FPR, and the criteria
counts. In this retrospective experiment, however, the fitted FNR/FPR are estimated from
the same released-gold population used for evaluation. The task ranking does not inspect
each task's gold label directly, but the efficiency result is not a prospective,
gold-hidden validation.

**Honest limitation.** RuVerBench provides judge-versus-gold, not model A versus model B,
so the estimand here is one population's pass rate rather than a pairwise agent gap. The
pairwise extension and the transport of policy rankings are proposed, not demonstrated.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

RUNS = {
    "DR Gemini 3.1 Pro": "artifacts/runs/20260901_cross_provider_dr_001/gemini_predictions.jsonl",
    "DR Qwen-plus": "artifacts/runs/20260901_qwen_plus_dr_001/qwen_predictions.jsonl",
    "AC Qwen-plus": "artifacts/runs/20260901_qwen_ac_001/qwen_predictions.jsonl",
    "AC DeepSeek v4-pro": "artifacts/runs/20260902_deepseek_ac_001/deepseek_predictions.jsonl",
}
PAIRS = {"DR Gemini 3.1 Pro": "DR Qwen-plus", "AC DeepSeek v4-pro": "AC Qwen-plus"}


# --------------------------------------------------------------------------
# Population
# --------------------------------------------------------------------------

def load_population(path: Path) -> dict[str, np.ndarray]:
    """Per-task gold verdict, judge verdict, and the judge-visible features."""
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    by: dict[str, list[dict]] = defaultdict(list)
    unresolved = {r["task_id"] for r in rows if r.get("prediction") is None}
    for r in rows:
        if r.get("prediction") is not None:
            by[r["task_id"]].append(r)
    for t in unresolved:
        by.pop(t, None)

    tasks = sorted(by)
    gold = np.array([all(bool(x["gold"]) for x in by[t]) for t in tasks])
    pred = np.array([all(bool(x["prediction"]) for x in by[t]) for t in tasks])
    k = np.array([len(by[t]) for t in tasks])
    pred_failed = np.array([sum(1 for x in by[t] if not bool(x["prediction"])) for t in tasks])
    # Criterion-level rates, which a practitioner would have from a validation panel.
    tp = sum(1 for t in tasks for x in by[t] if x["gold"] and x["prediction"])
    fn = sum(1 for t in tasks for x in by[t] if x["gold"] and not x["prediction"])
    tn = sum(1 for t in tasks for x in by[t] if not x["gold"] and not x["prediction"])
    fp = sum(1 for t in tasks for x in by[t] if not x["gold"] and x["prediction"])
    return {
        "tasks": np.array(tasks), "gold": gold, "pred": pred,
        "k": k, "pred_failed": pred_failed,
        "fnr": fn / max(tp + fn, 1), "fpr": fp / max(tn + fp, 1),
    }


def verdict_doubt(pop: dict, fnr: float, fpr: float) -> np.ndarray:
    """P(the judge's task verdict is wrong), from judge-visible quantities only.

    Judge says pass: wrong if any criterion it called met was truly failed, i.e. it
    committed a false negative on a truly-failed criterion. Under the criterion model the
    chance a called-met criterion is truly failed is governed by the false-positive rate,
    since the judge calling "met" on a truly-failed criterion *is* a false positive.

    Judge says fail: wrong only if every criterion it called failed was truly met, each
    requiring a false negative.
    """
    doubt = np.empty(len(pop["k"]), dtype=float)
    for i, (is_pass, k, nf) in enumerate(zip(pop["pred"], pop["k"], pop["pred_failed"])):
        if is_pass:
            doubt[i] = 1.0 - (1.0 - fpr) ** k          # any called-met is really failed
        else:
            doubt[i] = fnr ** max(nf, 1)               # every called-failed is really met
    return doubt


# --------------------------------------------------------------------------
# Estimators
# --------------------------------------------------------------------------

def human_only(gold: np.ndarray, audited: np.ndarray) -> tuple[float, float]:
    y = gold[audited]
    n = len(y)
    if n == 0:
        return float("nan"), float("nan")
    m = y.mean()
    return m, float(np.sqrt(max(m * (1 - m), 1e-12) / n))


def ppi(gold: np.ndarray, pred: np.ndarray, audited: np.ndarray) -> tuple[float, float]:
    """Prediction-powered estimate of the gold rate, with its standard error.

    The judge's verdict over the whole population, corrected by the mean residual on the
    audited subsample. Unbiased for any audit rule whose selection is independent of the
    residual given what it conditions on; the influence policy is not, which is exactly
    why its coverage has to be measured rather than assumed.
    """
    n = int(audited.sum())
    if n == 0:
        return float("nan"), float("nan")
    resid = gold[audited].astype(float) - pred[audited].astype(float)
    est = float(pred.mean() + resid.mean())
    se = float(resid.std(ddof=1) / np.sqrt(n)) if n > 1 else float("nan")
    return est, se


# --------------------------------------------------------------------------
# Acquisition policies -> a boolean audit mask
# --------------------------------------------------------------------------

def policy_random(pop: dict, budget: int, rng: np.random.Generator, **_) -> np.ndarray:
    m = np.zeros(len(pop["gold"]), bool)
    m[rng.choice(len(m), budget, replace=False)] = True
    return m


def policy_disagreement(pop: dict, budget: int, rng: np.random.Generator,
                        other_pred: np.ndarray | None = None, **_) -> np.ndarray:
    """Spend on tasks where the two judges' verdicts differ; fill the rest at random."""
    m = np.zeros(len(pop["gold"]), bool)
    if other_pred is None:
        return policy_random(pop, budget, rng)
    differ = np.where(pop["pred"] != other_pred)[0]
    rng.shuffle(differ)
    take = differ[:budget]
    m[take] = True
    if len(take) < budget:
        rest = np.where(~m)[0]
        m[rng.choice(rest, budget - len(take), replace=False)] = True
    return m


def policy_influence(pop: dict, budget: int, rng: np.random.Generator, **_) -> np.ndarray:
    """Audit the tasks whose verdict the fitted error model says is most likely wrong."""
    m = np.zeros(len(pop["gold"]), bool)
    d = verdict_doubt(pop, pop["fnr"], pop["fpr"])
    order = np.argsort(-(d + rng.random(len(d)) * 1e-9))   # deterministic, ties broken
    m[order[:budget]] = True
    return m


def inclusion_probs(pop: dict, budget: int, floor: float = 0.15) -> np.ndarray:
    """Inclusion probabilities proportional to verdict doubt, with a floor.

    Targeted auditing breaks plain PPI: it deliberately over-samples tasks where the
    judge's residual is large, so the audited residual mean is not the population's. The
    fix is to know the inclusion probability of every task and weight by its inverse. A
    floor keeps every probability strictly positive, which Horvitz-Thompson requires, and
    caps the variance the weights can introduce.
    """
    d = verdict_doubt(pop, pop["fnr"], pop["fpr"])
    w = floor + (1.0 - floor) * (d / max(d.max(), 1e-12))
    pi = w * (budget / w.sum())
    return np.clip(pi, 1e-6, 1.0)


def policy_influence_ipw(pop: dict, budget: int, rng: np.random.Generator,
                         **_) -> tuple[np.ndarray, np.ndarray]:
    """Poisson sampling with doubt-proportional probabilities; returns the mask and pi."""
    pi = inclusion_probs(pop, budget)
    return rng.random(len(pi)) < pi, pi


def ppi_ipw(gold: np.ndarray, pred: np.ndarray, audited: np.ndarray,
            pi: np.ndarray) -> tuple[float, float]:
    """Horvitz-Thompson corrected prediction-powered estimate.

    est = mean(pred) + (1/N) * sum_{audited} (gold - pred) / pi
    Unbiased for any inclusion rule with known positive probabilities, which is what makes
    a targeted policy admissible at all.
    """
    n_pop = len(gold)
    if audited.sum() == 0:
        return float("nan"), float("nan")
    resid = (gold[audited].astype(float) - pred[audited].astype(float)) / pi[audited]
    est = float(pred.mean() + resid.sum() / n_pop)
    # Variance of a Poisson-sampled HT total, ignoring the fixed prediction term.
    var = float(np.sum((1.0 - pi[audited]) * (resid ** 2))) / (n_pop ** 2)
    return est, float(np.sqrt(max(var, 1e-18)))


POLICIES: dict[str, tuple[Callable, Callable]] = {
    "human_only": (policy_random, None),
    "random_ppi": (policy_random, ppi),
    "disagreement_ppi": (policy_disagreement, ppi),
    "influence_ppi": (policy_influence, ppi),
    "influence_ipw": (policy_influence_ipw, ppi_ipw),
}


# --------------------------------------------------------------------------
# Experiment
# --------------------------------------------------------------------------

def evaluate(pop: dict, other_pred: np.ndarray | None, budgets: Sequence[float],
             n_rep: int, seed: int) -> list[dict]:
    rng = np.random.default_rng(seed)
    truth = float(pop["gold"].mean())
    n_tasks = len(pop["gold"])
    out = []
    for frac in budgets:
        b = max(2, int(round(frac * n_tasks)))
        for name, (sel, est) in POLICIES.items():
            ests, los, his = [], [], []
            for _ in range(n_rep):
                got = sel(pop, b, rng, other_pred=other_pred)
                pi = None
                if isinstance(got, tuple):
                    mask, pi = got
                else:
                    mask = got
                if est is None:
                    m, se = human_only(pop["gold"], mask)
                elif pi is not None:
                    m, se = est(pop["gold"], pop["pred"], mask, pi)
                else:
                    m, se = est(pop["gold"], pop["pred"], mask)
                if not np.isfinite(se):
                    continue
                ests.append(m); los.append(m - 1.96 * se); his.append(m + 1.96 * se)
            e = np.array(ests); lo = np.array(los); hi = np.array(his)
            out.append({
                "budget_frac": frac, "budget_tasks": b, "policy": name,
                "truth": truth,
                "bias_pp": 100 * float(e.mean() - truth),
                "rmse_pp": 100 * float(np.sqrt(((e - truth) ** 2).mean())),
                "mean_ci_width_pp": 100 * float((hi - lo).mean()),
                "coverage": float(((lo <= truth) & (truth <= hi)).mean()),
                "n_valid": len(e),
            })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-rep", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20260903)
    ap.add_argument("--out", type=Path,
                    default=Path("artifacts/apex_propagation/acquisition_policy.json"))
    args = ap.parse_args()

    budgets = (0.05, 0.10, 0.20, 0.40)
    result: dict = {"budgets": list(budgets), "n_rep": args.n_rep, "seed": args.seed,
                    "estimand": "gold task pass rate", "audit_unit": "whole task",
                    "runs": {}}
    for name, partner in PAIRS.items():
        pop = load_population(Path(RUNS[name]))
        other = load_population(Path(RUNS[partner]))
        shared = np.isin(other["tasks"], pop["tasks"])
        other_pred = other["pred"][shared] if shared.sum() == len(pop["gold"]) else None
        rows = evaluate(pop, other_pred, budgets, args.n_rep, args.seed)
        result["runs"][name] = {"partner_judge": partner, "n_tasks": len(pop["gold"]),
                                "truth": float(pop["gold"].mean()),
                                "judge_uncorrected": float(pop["pred"].mean()),
                                "fnr": pop["fnr"], "fpr": pop["fpr"], "rows": rows}
        print(f"\n=== {name} (partner {partner}) — truth {100*pop['gold'].mean():.1f}%, "
              f"judge says {100*pop['pred'].mean():.1f}% ===")
        print(f"{'budget':<9}{'policy':<20}{'bias pp':>9}{'CI width pp':>13}{'coverage':>10}")
        for r in rows:
            print(f"{r['budget_frac']:<9.0%}{r['policy']:<20}{r['bias_pp']:>+9.2f}"
                  f"{r['mean_ci_width_pp']:>13.2f}{r['coverage']:>10.3f}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, default=float))
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
