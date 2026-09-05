# APEX joint feasibility LP

> Reviewed 2026-09-05: retained as conditional partial identification, not a confidence interval
> or a universally sharp nonparametric set. The six-of-seven conclusion is conditional on the
> stated transition model and sensitivity support. See [P0 assumption ladder](p0_resolution_analysis.md).

## Bottom line

This analysis replaces incompatible per-model extrema with one shared-capacity latent-transition LP. All eight models must use the same criteria-count distribution, which exactly matches APEX's published k=1, k=2, mean-k, and support pins.

| model | published | joint LP lower | joint LP upper | correction sign |
|---|---:|---:|---:|---|
| Gemini 3 Flash | 24.0% | 22.58% | 34.71% | not identified |
| GPT-5.2 | 23.0% | 21.54% | 33.53% | not identified |
| Claude Opus 4.5 | 18.4% | 16.78% | 28.03% | not identified |
| Gemini 3 Pro | 18.4% | 16.79% | 28.03% | not identified |
| GPT-5 | 18.3% | 16.72% | 27.92% | not identified |
| Grok 4 | 15.2% | 13.53% | 24.19% | not identified |
| GPT-OSS-120B | 4.7% | 2.99% | 7.60% | not identified |
| Kimi K2 Thinking | 4.0% | 2.62% | 6.59% | not identified |

Adjacent gaps are optimized directly under the same feasible q distribution:

| pair | observed gap | joint feasible gap | ordering identified? |
|---|---:|---:|---|
| Gemini 3 Flash - GPT-5.2 | +1.0 pp | [-8.58, +10.91] pp | no |
| GPT-5.2 - Claude Opus 4.5 | +4.6 pp | [-4.15, +14.82] pp | no |
| Claude Opus 4.5 - Gemini 3 Pro | +0.0 pp | [-9.26, +9.25] pp | no |
| Gemini 3 Pro - GPT-5 | +0.1 pp | [-9.17, +9.33] pp | no |
| GPT-5 - Grok 4 | +3.1 pp | [-5.47, +12.60] pp | no |
| Grok 4 - GPT-OSS-120B | +10.5 pp | [+7.70, +19.95] pp | yes |
| GPT-OSS-120B - Kimi K2 Thinking | +0.7 pp | [-2.82, +3.98] pp | no |

## Interpretation boundary

Let `O` denote the published outcome margins, benchmark-level criteria-count pins, and criterion-confusion restrictions. Let `P(O)` be the class of latent task-state and judge-transition distributions compatible with those restrictions. The level identified set is `I(tau_m | O) = {tau_m(P): P in P(O)}`; for a pair it is `I(Delta_ab | O) = {tau_a(P) - tau_b(P): P in P(O)}`. The table reports extrema over the declared finite LP relaxation and sensitivity grid, not an unconditional nonparametric identified set.

The LP enforces the capacity constraint missing from the earlier outer scan. Its bounds are therefore materially more informative if they contract, but they remain conditional on the declared beta-binomial error model and rho support. A sign is identified only if the entire reported envelope lies on one side of the published score.

The adjacent-pair calculation is genuinely joint: it never subtracts a leader minimum from a trailer maximum obtained under a different pooled k distribution.

## Why marginal criterion validation is insufficient

**Proposition (conjunction non-identification).** For a task with `k >= 2`, suppose the available restrictions identify each corrected criterion-success marginal `p_j = Pr(C_j = 1)` but do not identify their within-task copula. Then the task Pass@1 rate `Pr(C_1 = ... = C_k = 1)` is generally not point identified. It can range within the Frechet-Hoeffding interval `[max(0, sum_j p_j - (k - 1)), min_j p_j]`; whenever these endpoints differ, at least two joint laws have identical criterion marginals and different Pass@1 rates.

This proposition is structural and does not depend on the APEX numerical LP. The LP adds APEX's observed task-outcome margins, shared criteria-count capacity, rounding constraints, and sensitivity restrictions, which can narrow—but need not collapse—the identified set. Outcome-conditioned error co-occurrence or direct whole-task audits are therefore identifying information rather than optional diagnostics.

## Solver checks

- scenarios solved: 54
- maximum equality residual: 6.308e-11
- maximum inequality violation: 5.796e-09

## Remaining limitations

- FNR/FPR intervals are row-wise Wilson intervals, not task-cluster robust
- rho support is a sensitivity range, not identified from released APEX data
- Fréchet flow bounds may choose different feasible cross-arm couplings by latent cell
- Table-5 printed margins are treated as rounded population shares
- task-level k capacity is shared, but model-by-task identity is not released

## Reproduce

```bash
.venv/bin/python -m src.apex_joint_lp
```
