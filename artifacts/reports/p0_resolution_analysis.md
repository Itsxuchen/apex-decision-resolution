# P0 decision-resolution audit

Reviewed 2026-09-05. Numerical experiments are unchanged; expert-reference, outcome-support and feasibility contracts are updated. See [readiness review](../../docs/evidence_readiness.md).

## Bottom line

All five requested P0 checks are now implemented. The core paper survives, but one claim becomes narrower: StratPPI's favorable nominal-95% width ratio must be replaced by the coverage-matched number below. JudgmentBench confirms that pairing helps after holding the weighting grain fixed, while aggregation changes the contrast's sign and precision; both aggregations remain unresolved. The APEX theorem is structural; the numerical LP remains a conditional sensitivity exercise.

## 1. Decision-validity contract

Let `C=[L_Delta,U_Delta]` be a confidence set for the paired gap and fix the practical margin `delta_0` before inspecting outcomes. Declare A better if `L_Delta>delta_0`, B better if `U_Delta<-delta_0`, equivalent if `C` is contained in the equivalence band, and unresolved otherwise. If `C` has uniform `1-alpha` coverage under the declared design, any incorrect resolved declaration implies that the true gap is outside `C`; therefore the probability of any wrong resolved declaration is at most `alpha`. Using the same two-sided 95% interval for equivalence is conservative relative to a conventional 5% TOST.

This guarantee applies to the exact paired-SRS interval under its registered finite-population design. The 93%-97% Monte Carlo coverage gate used for candidate methods is an empirical screen, not an exact or prospective guarantee. Repeatedly inspecting pointwise intervals and stopping at the first resolved budget would also invalidate the guarantee; a terminal budget, alpha-spending plan, or anytime-valid confidence sequence must be pre-specified.

The bound is unconditional over registered audit samples, conditional on fixed benchmark outputs and observed expert labels. It is not P(wrong | resolved) <= alpha and does not automatically cover resampling experts or agent runs.

The implemented trinary interval requires one fixed binary task verdict per arm: D_t in {-1,0,1}. Means over repeated runs or Mean Criteria require a different, support-appropriate interval; counting criteria or runs as independent tasks is invalid.

## 2. Coverage-matched efficiency

![Coverage-width frontier](../figures/coverage_width_frontier.png)

| audit budget | exact SRS width at 95% empirical coverage | StratPPI width | ratio | reduction |
|---:|---:|---:|---:|---:|
| 10% | 23.15 pp | 23.44 pp | 1.012 | -1.2% |
| 20% | 17.94 pp | 13.52 pp | 0.754 | 24.6% |

These values interpolate through randomized mixing of adjacent interval procedures that bracket 95% empirical coverage. They are a retrospective Pareto comparison on one fixed population—not a new prospective guarantee.

## 3. JudgmentBench grain and aggregation audit

![JudgmentBench aggregation and grain audit](../figures/judgmentbench_paired_gap.png)

At the task-uniform grain, the paired/unpaired SE ratio is 0.263; at the block-weighted grain with task-cluster sandwich SEs, it is 0.236. The covariance benefit therefore survives a like-for-like comparison.

For human annotations, the task-uniform Mean Criteria gap is +1.03 pp with bootstrap interval [-0.51, +2.64], whereas the strict conjunction gap is -0.72 pp [-3.50, +2.11]. This is direct evidence that the aggregation rule changes the direction and precision of the same paired contrast in this adjacent domain. Both intervals include zero, so neither rule resolves the human contrast, and the result does not establish that conjunction is universally worse.

## 4. LP assumption ladder and sharpness

![LP assumption ladder](../figures/lp_assumption_ladder.png)

| scenario | mean gap width | correction signs identified | adjacent orderings identified |
|---|---:|---:|---:|
| A published margins + k pins only | 192.53 pp | 0/8 | 0/7 |
| B point FNR/FPR, rho=0, Frechet | 6.47 pp | 2/8 | 3/7 |
| C Wilson rates + rho grid + Frechet | 16.08 pp | 0/8 | 1/7 |
| D C without printed-margin rounding | 15.84 pp | 0/8 | 1/7 |
| E Wilson rates + rho grid + independent arms | 15.71 pp | 0/8 | 1/7 |

- Structural sharpness: The Frechet-Hoeffding conjunction bounds are sharp given criterion marginals and an unrestricted within-task copula.
- Numerical sharpness: Each numerical endpoint is an attained optimum and therefore sharp for that declared finite LP relaxation.
- Boundary: The union over Wilson/rho/coupling scenarios is a conditional sensitivity set, not a nonparametric sharp identified set for the APEX data-generating process.

## 5. Paired finite-population inference

For a probability sample of paired task differences, write the finite population as counts `(N_plus, N_minus, N_zero)`. The implemented interval inverts exact hypergeometric laws for `N_plus` and `N_minus` at `1-alpha/2`, intersects them with the shared population-capacity constraints, and maps the feasible pairs to `Delta=(N_plus-N_minus)/N`. Bonferroni guarantees at least `1-alpha` coverage under sampling without replacement. It is conservative, but unlike subtracting two arm intervals it preserves the paired trinary estimand.

## 6. Expert-reference and cost contracts

The current three-expert majority defines `Delta^(3,obs)`, conditional on the panel that was actually assigned. It measures within-panel disagreement but does not, by itself, propagate fresh-panel uncertainty. The fellowship design therefore assigns all audited tasks to a primary three-expert panel and a probability sample of tasks to an independent second three-expert panel. The repeated subset directly estimates task-verdict mismatch and mean paired-contribution changes. Full-benchmark decision-flip probabilities remain model-dependent unless cross-task panel dependence is identified through additional replication; exchangeability alone does not suffice.

The proposed core uses 20 calibration tasks, 80 fully primary-labeled heldout paired tasks and a 20-task repeat-panel subset: approximately 2,923–3,167 individual criterion ratings at APEX-Agents' planning mean k=4.06, before QC/rework. The 80-task reference supports protocol validation on that subset, not certification of the 480-task board. A full 480-task primary reference alone would require about 11,693 ratings.

Cost is observed expert minutes (plus adjudication and quality-control time), not the number of criteria. `C_star` is the lowest measured cost among pre-specified budgets that produces a valid non-unresolved decision and passes the coverage, bias, and reference-stability gates. Judge/API spend and latency are reported separately.

## Interpretation boundary

RuVerBench remains cross-fitted retrospective screening because method choices were adapted after inspecting the release. JudgmentBench remains an adjacent-domain stress test with constructed quality arms. APEX results remain partial-identification statements based on released margins. None of these analyses establishes expert-hour savings, a rank reversal, or prospective transport to Mercor.
