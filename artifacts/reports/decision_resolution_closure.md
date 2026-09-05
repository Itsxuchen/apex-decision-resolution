# Decision-resolution closure

Reviewed 2026-09-05. This is a public-data design/stress-test report, not completed Mercor validation. See [current design review](../../docs/evidence_readiness.md).

The N=480 design curve is illustrative and does not power the proposed 80-task heldout prototype. Exact trinary inference conditions on one fixed binary output per arm/task and observed panel labels. It does not cover run-averaged scores or fresh expert panels without additional methodology. A repeat-panel subset measures task instability; full-board panel-flip probabilities require a cross-task dependence model or more complete replication.

## Bottom line

The four conceptual loops are now closed in code, but the evidence boundary remains deliberately asymmetric. The decision curve is an exact design calculation under declared finite-population scenarios; the acquisition comparison is a retrospective 30-task JudgmentBench stress test; the APEX application remains conditional partial identification. None is a prospective Mercor cost-saving estimate.

## Error-control contract

The four-state rule inherits its validity from the interval. If the confidence set uniformly covers the paired gap with probability at least `1-alpha` under the registered design, every incorrect non-unresolved declaration implies noncoverage; therefore the probability of any wrong resolved declaration is at most `alpha`. The same two-sided 95% interval is used for direction and equivalence, making the equivalence rule conservative relative to a conventional 5% TOST.

Only the exact finite-population construction carries that design-based guarantee. The retrospective 93%-97% Monte Carlo coverage criterion is an empirical gate. Repeatedly inspecting pointwise intervals and stopping at the first resolution would invalidate the guarantee; sequential operation requires a terminal look, alpha spending, or an anytime-valid confidence sequence.

## Artifact 1 — Decision Resolution Curve and paired audit stress test

![Decision Resolution Curve](../figures/decision_resolution_curve.png)

The formal rule uses a 1pp illustrative practical margin: A is better when `L_Delta > 1pp`, B is better when `U_Delta < -1pp`, equivalent when the full interval lies within `[-1pp,+1pp]`, and unresolved otherwise. The left panel integrates exact sampling probabilities for N=480 and 10% paired discordance. Because APEX has not released paired human outcomes, discordance is a sensitivity input, not an estimate.

The right panel uses the task-uniform mean of JudgmentBench human blocks as the 30-task reference and GPT-5.4 on identical blocks as proxy. Its quality-tier arms are not solver models, and task contributions are continuous block means rather than trinary APEX task outcomes.

| budget | method | coverage | width | unresolved | wrong decision |
|---:|---|---:|---:|---:|---:|
| 20% | paired_srs | 0.965 | 13.95 pp | 0.987 | 0.005 |
| 20% | strat_ppi | 0.983 | 40.58 pp | 0.986 | 0.003 |
| 20% | targeted_ht | 0.956 | 14.67 pp | 0.994 | 0.000 |
| 20% | task_ppi | 0.971 | 15.25 pp | 0.983 | 0.007 |
| 40% | paired_srs | 0.953 | 7.64 pp | 0.988 | 0.012 |
| 40% | strat_ppi | 0.971 | 9.85 pp | 0.985 | 0.015 |
| 40% | targeted_ht | 0.954 | 7.51 pp | 0.997 | 0.001 |
| 40% | task_ppi | 0.951 | 8.48 pp | 0.978 | 0.022 |
| 80% | paired_srs | 0.941 | 3.00 pp | 0.987 | 0.013 |
| 80% | strat_ppi | 0.944 | 3.52 pp | 0.975 | 0.025 |
| 80% | targeted_ht | 0.933 | 2.91 pp | 0.989 | 0.009 |
| 80% | task_ppi | 0.943 | 3.33 pp | 0.978 | 0.022 |

The strict human gap is -0.72pp, inside the illustrative +/-1pp equivalence band, so equivalence is the correct reference state. High unresolved rates are safe abstention rather than false ordering, but they are not successful equivalence resolution. None of the candidate stacks demonstrates a stable resolution or width advantage over paired SRS, and the small-sample coverage failures rule out a public-data efficiency claim.

### Geometry audit: why the suggested 38%/78% table is not the 80% result

For paired task contributions, `abs(Delta) <= q_discordant`. Therefore a 10.5pp paired gap is infeasible in a `q=10%` scenario. The APEX score gaps printed in a leaderboard are also judge-based observed differences, not the expert-reference Delta used by this design curve. Without pair-specific expert discordance, the curve cannot label named APEX pairs resolvable or unresolvable.

The following probabilities use the same conservative exact interval and 80% correct-resolution target as the figure. They are not normal half-width approximations:

| q | realized gap | audit | correct resolution | unresolved |
|---:|---:|---:|---:|---:|
| 10.0% | 2.92pp | 40% | 0.017 | 0.983 |
| 10.0% | 2.92pp | 60% | 0.072 | 0.928 |
| 10.0% | 2.92pp | 80% | 0.330 | 0.670 |
| 10.0% | 4.58pp | 40% | 0.121 | 0.879 |
| 10.0% | 4.58pp | 60% | 0.501 | 0.499 |
| 10.0% | 4.58pp | 80% | 0.974 | 0.026 |
| 10.0% | 7.92pp | 40% | 0.844 | 0.156 |
| 10.0% | 7.92pp | 60% | 0.999 | 0.001 |
| 10.0% | 7.92pp | 80% | 1.000 | 0.000 |
| 10.0% | 10.00pp | 40% | 0.999 | 0.001 |
| 10.0% | 10.00pp | 60% | 1.000 | 0.000 |
| 10.0% | 10.00pp | 80% | 1.000 | 0.000 |
| 20.0% | 10.42pp | 40% | 0.779 | 0.221 |
| 20.0% | 10.42pp | 60% | 0.997 | 0.003 |
| 20.0% | 10.42pp | 80% | 1.000 | 0.000 |

For example, at `q=10%` a realized 4.58pp gap has only 12.1% correct resolution at a 40% audit and reaches 97.4% at 80%; the proposed 38% figure was a roughly 50%-power normal boundary, not Figure 5's 80% criterion. At `Delta=delta_0`, the directional rule cannot declare A better. A positive-width interval is normally unresolved, but a full-census point interval at the boundary can be declared equivalent, so the phrase 'impossible at any budget' is too strong. Finally, disagreement between two judges on the same output is not a proxy for paired expert model-arm discordance; the latter remains a Mercor-only pilot quantity.

## Artifact 2 — Paired exact-inference validation

![Paired inference table](../figures/paired_inference_validation.png)

| method | minimum coverage | mean coverage | mean expected width | maximum expected width |
|---|---:|---:|---:|---:|
| unpaired_arm_bonferroni_exact | 0.9818 | 0.9986 | 83.08 pp | 92.82 pp |
| paired_marginal_bonferroni_exact | 0.9818 | 0.9974 | 73.85 pp | 92.82 pp |
| paired_multivariate_sterne_exact | 0.9550 | 0.9899 | 62.86 pp | 82.14 pp |

The grid exhausts every binary paired-arm population table for N=30 and every possible n=12 without-replacement sample. The multivariate interval inverts a probability-ordered exact test and takes the hull after mapping to Delta. Minimum coverage is a finite-grid guarantee; equal-population-table mean width is only a diagnostic and is not a prior for APEX.

## Artifact 3 — Identification-to-resolution diagram

![Identification diagram](../figures/identification_to_resolution.png)

The diagram enforces the paper's three-level distinction: Proposition 1 is a sharp Fréchet result under known marginals and unrestricted copulas; its ordering corollary states when model order remains set identified; the APEX LP is a conditional numerical application. Task-linked probability audits then move the problem from identification to estimation, and the practical margin converts an interval into an operational decision.

## Remaining boundary

The artifacts close the public-method loop, not the external-validity loop. A fellowship-stage confirmation still requires unseen paired APEX outputs, a frozen policy, a primary three-expert panel plus an independent repeat-panel subset, and observed expert minutes or dollars.
