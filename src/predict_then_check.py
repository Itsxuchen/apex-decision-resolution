"""Does the criterion-to-task propagation model actually predict out of sample?

Tier 0 applies a propagation model to APEX: given criterion-level judge error rates
and a within-task correlation, it computes task-level and leaderboard-level bias. That
step is currently unvalidated. APEX publishes only the criterion-level confusion matrix,
so nothing there can check whether the propagation is right.

RuVerBench can, because it has criterion-level human labels *and* the task grouping
needed to observe task-level verdicts. The check is:

    fit the criterion-level error model on one half of the tasks
    -> predict the task-level disagreement rate on the held-out half
    -> compare the prediction to what is actually observed there

Only if that holds is applying the model to APEX calibrated transfer rather than
extrapolation.

Real judge predictions over RuVerBench do not exist yet in this project beyond a
90-criterion fast lane, so this module does two things that do not need them:

1. establishes the ceiling -- how well the propagation can predict even when the
   error model is correctly specified, which bounds what any real run can achieve;
2. prices misspecification -- what it costs at the task level to assume independence
   when the truth is correlated, which is the Tier-0 assumption stated as a
   falsifiable predictive claim rather than an algebraic one.

The gold pattern per task is real throughout: predictions use the released RuVerBench
labels, so the task structure and pass-rate base rates are not simulated.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from src.rho_power import _ab, fit, tarone_z


# --------------------------------------------------------------------------
# Task structure from the released labels
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class TaskStructure:
    """Per-task gold pattern. `n_met` and `n_failed` come from human labels."""

    task_ids: list[str]
    n_met: np.ndarray
    n_failed: np.ndarray
    categories: list[list[str]]

    @property
    def sizes(self) -> np.ndarray:
        return self.n_met + self.n_failed

    @property
    def gold_pass(self) -> np.ndarray:
        """A task passes only if every criterion is met -- the conjunctive rule."""
        return self.n_failed == 0

    def subset(self, idx: np.ndarray) -> "TaskStructure":
        return TaskStructure(
            task_ids=[self.task_ids[i] for i in idx],
            n_met=self.n_met[idx],
            n_failed=self.n_failed[idx],
            categories=[self.categories[i] for i in idx],
        )


def load_deepresearch(raw_root: Path) -> TaskStructure:
    labels = json.loads((raw_root / "benchmark" / "deepresearch_labels.json").read_text())
    tax = json.loads((raw_root / "benchmark" / "deepresearch_taxonomy.json").read_text())
    points = tax.get("points", {})
    default = tax.get("default_category", "facts")

    ids, met, failed, cats = [], [], [], []
    for rec in labels:
        cr = rec["result"]["coverage_results"]
        if not cr:
            continue
        ids.append(rec["id"])
        met.append(sum(1 for c in cr if c["covered"]))
        failed.append(sum(1 for c in cr if not c["covered"]))
        cats.append([points.get(c["point"], default) if isinstance(points, dict) else default
                     for c in cr])
    return TaskStructure(ids, np.array(met), np.array(failed), cats)


# --------------------------------------------------------------------------
# Error model
# --------------------------------------------------------------------------

@dataclass
class ErrorModel:
    """Criterion-level judge error, optionally with within-task clustering."""

    fnr: float
    fpr: float
    rho: float
    assumed_independent: bool = False

    def p_no_fn(self, k: int) -> float:
        return _prob_none(k, self.fnr, self.rho)

    def p_all_fp(self, k: int) -> float:
        return _prob_all(k, self.fpr, self.rho)


def _prob_none(k: int, rate: float, rho: float) -> float:
    if k <= 0:
        return 1.0
    if rho <= 1e-9:
        return (1.0 - rate) ** k
    a, b = _ab(rate, rho)
    out = 1.0
    for i in range(k):
        out *= (b + i) / (a + b + i)
    return out


def _prob_all(k: int, rate: float, rho: float) -> float:
    if k <= 0:
        return 1.0
    if rho <= 1e-9:
        return rate ** k
    a, b = _ab(rate, rho)
    out = 1.0
    for i in range(k):
        out *= (a + i) / (a + b + i)
    return out


def fit_error_model(
    fn_events: np.ndarray, n_met: np.ndarray,
    fp_events: np.ndarray, n_failed: np.ndarray,
    assume_independent: bool = False,
) -> ErrorModel:
    """Estimate FNR, FPR and a shared within-task correlation from observed errors.

    The two arms are fitted separately for their rates. The correlation is estimated on
    the pooled per-task error counts, because within a single task both arms are driven
    by the same underlying difficulty and splitting them further would leave too few
    events per task to identify anything.
    """
    fnr = float(fn_events.sum() / max(n_met.sum(), 1))
    fpr = float(fp_events.sum() / max(n_failed.sum(), 1))
    if assume_independent:
        return ErrorModel(fnr=fnr, fpr=fpr, rho=0.0, assumed_independent=True)
    total_err = fn_events + fp_events
    total_k = n_met + n_failed
    rho = float(fit(total_err, total_k)["rho_hat"])
    return ErrorModel(fnr=fnr, fpr=fpr, rho=rho)


# --------------------------------------------------------------------------
# Prediction
# --------------------------------------------------------------------------

def predict_task_level(ts: TaskStructure, model: ErrorModel) -> dict:
    """Predicted task-level quantities under the fitted criterion-level model.

    For a task whose gold pattern has `m` met and `f` failed criteria, the judge
    returns a pass only if it commits no false negative on the met criteria and a
    false positive on every failed one. Disagreement with gold follows directly.
    """
    p_pass = np.array([
        model.p_no_fn(int(m)) * model.p_all_fp(int(f))
        for m, f in zip(ts.n_met, ts.n_failed)
    ])
    gold = ts.gold_pass
    p_disagree = np.where(gold, 1.0 - p_pass, p_pass)
    return {
        "predicted_pass_rate": float(p_pass.mean()),
        "gold_pass_rate": float(gold.mean()),
        "predicted_pass_rate_bias_pp": 100.0 * float(p_pass.mean() - gold.mean()),
        "predicted_disagreement_rate": float(p_disagree.mean()),
        "predicted_false_pass_rate": float(np.where(~gold, p_pass, 0.0).mean()),
        "predicted_false_fail_rate": float(np.where(gold, 1.0 - p_pass, 0.0).mean()),
    }


def observe_task_level(ts: TaskStructure, fn_events: np.ndarray,
                       fp_events: np.ndarray) -> dict:
    """What actually happened at the task level, given realised per-task error counts."""
    judged_pass = (fn_events == 0) & (fp_events == ts.n_failed)
    gold = ts.gold_pass
    return {
        "observed_pass_rate": float(judged_pass.mean()),
        "gold_pass_rate": float(gold.mean()),
        "observed_pass_rate_bias_pp": 100.0 * float(judged_pass.mean() - gold.mean()),
        "observed_disagreement_rate": float((judged_pass != gold).mean()),
        "observed_false_pass_rate": float((judged_pass & ~gold).mean()),
        "observed_false_fail_rate": float((~judged_pass & gold).mean()),
    }


# --------------------------------------------------------------------------
# Simulation of a judge over the real task structure
# --------------------------------------------------------------------------

def simulate_judge(
    ts: TaskStructure, fnr: float, fpr: float, rho: float, rng: np.random.Generator,
    couple_arms: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Realised per-task false-negative and false-positive counts.

    `couple_arms` decides whether one task-level difficulty draw drives both error
    directions. It is not a cosmetic switch: the propagation formula in
    `predict_task_level` multiplies P(no FN | met) by P(all FP | failed) as if the two
    arms were conditionally independent given rho, and that product is only right when
    `couple_arms` is False.

    Coupling is the physically plausible story -- a judge that misreads a long output
    tends to misjudge several of its criteria at once, in both directions -- and it works
    *against* task promotion, because the same difficulty that supplies the false
    positives needed to promote a failing task also supplies the false negatives that
    block it. The product formula ignores that cancellation and therefore over-predicts
    false passes. Which regime holds is an empirical question about real judges that
    this project cannot yet answer, so both are kept and reported.
    """
    n = len(ts.n_met)
    if rho <= 1e-9:
        return (rng.binomial(ts.n_met, fnr), rng.binomial(ts.n_failed, fpr))
    a_fn, b_fn = _ab(fnr, rho)
    a_fp, b_fp = _ab(fpr, rho)
    p_fn = rng.beta(a_fn, b_fn, n)
    if couple_arms:
        # Rank-couple the second arm to the first, which preserves its marginal exactly.
        ranks = np.argsort(np.argsort(p_fn))
        p_fp = np.sort(rng.beta(a_fp, b_fp, n))[ranks]
    else:
        p_fp = rng.beta(a_fp, b_fp, n)
    return rng.binomial(ts.n_met, p_fn), rng.binomial(ts.n_failed, p_fp)


# --------------------------------------------------------------------------
# The split-half check
# --------------------------------------------------------------------------

def split_half_check(
    ts: TaskStructure, fnr: float, fpr: float, rho: float,
    rng: np.random.Generator, assume_independent: bool = False,
    couple_arms: bool = True,
) -> dict:
    """Fit on half the tasks, predict the other half, compare to what happened there.

    The split is over tasks, not criteria, so the held-out half shares no task with the
    fitting half. That is the contract the APEX transfer needs: parameters estimated on
    one set of tasks must predict task-level behaviour on tasks never used to fit them.
    """
    fn_all, fp_all = simulate_judge(ts, fnr, fpr, rho, rng, couple_arms)
    n = len(ts.n_met)
    perm = rng.permutation(n)
    fit_idx, held_idx = perm[: n // 2], perm[n // 2:]

    model = fit_error_model(
        fn_all[fit_idx], ts.n_met[fit_idx],
        fp_all[fit_idx], ts.n_failed[fit_idx],
        assume_independent=assume_independent,
    )
    held = ts.subset(held_idx)
    pred = predict_task_level(held, model)
    obs = observe_task_level(held, fn_all[held_idx], fp_all[held_idx])

    return {
        "fitted_fnr": model.fnr,
        "fitted_fpr": model.fpr,
        "fitted_rho": model.rho,
        "assumed_independent": model.assumed_independent,
        "true_fnr": fnr, "true_fpr": fpr, "true_rho": rho,
        "predicted_disagreement": pred["predicted_disagreement_rate"],
        "observed_disagreement": obs["observed_disagreement_rate"],
        "disagreement_error_pp": 100.0 * (pred["predicted_disagreement_rate"]
                                          - obs["observed_disagreement_rate"]),
        "predicted_bias_pp": pred["predicted_pass_rate_bias_pp"],
        "observed_bias_pp": obs["observed_pass_rate_bias_pp"],
        "bias_error_pp": pred["predicted_pass_rate_bias_pp"] - obs["observed_pass_rate_bias_pp"],
        "n_fit_tasks": len(fit_idx), "n_held_tasks": len(held_idx),
    }


def run_check(
    ts: TaskStructure, fnr: float, fpr: float, rho: float, n_rep: int,
    seed: int, assume_independent: bool = False, couple_arms: bool = True,
) -> dict:
    """Repeat the split-half check and summarise calibration and precision."""
    rng = np.random.default_rng(seed)
    reps = [split_half_check(ts, fnr, fpr, rho, rng, assume_independent, couple_arms)
            for _ in range(n_rep)]
    d_err = np.array([r["disagreement_error_pp"] for r in reps])
    b_err = np.array([r["bias_error_pp"] for r in reps])
    rho_hat = np.array([r["fitted_rho"] for r in reps])
    return {
        "true_fnr": fnr, "true_fpr": fpr, "true_rho": rho,
        "assumed_independent": assume_independent,
        "couple_arms": couple_arms,
        "n_rep": n_rep,
        "mean_fitted_rho": float(rho_hat.mean()),
        "disagreement_mean_error_pp": float(d_err.mean()),
        "disagreement_p2_5_pp": float(np.percentile(d_err, 2.5)),
        "disagreement_p97_5_pp": float(np.percentile(d_err, 97.5)),
        "disagreement_rmse_pp": float(np.sqrt((d_err ** 2).mean())),
        "bias_mean_error_pp": float(b_err.mean()),
        "bias_p2_5_pp": float(np.percentile(b_err, 2.5)),
        "bias_p97_5_pp": float(np.percentile(b_err, 97.5)),
        "bias_rmse_pp": float(np.sqrt((b_err ** 2).mean())),
        "mean_observed_disagreement": float(np.mean([r["observed_disagreement"] for r in reps])),
    }
