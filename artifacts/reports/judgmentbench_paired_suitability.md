# JudgmentBench paired-gap suitability check

Reviewed 2026-09-05: numeric results retained. This is a 30-task, constructed-arm, retrospective stress
test, not the planned 80-task named-model validation. Bootstrap/asymptotic task-mean intervals here
are distinct from the binary trinary exact interval used in the illustrative N=480 curve.
See the [current review and reference design](../../docs/evidence_readiness.md).

## Bottom line

JudgmentBench supplies genuinely aligned expert and LLM rubric scores on the same legal tasks, so it can test paired-gap algebra and task-cluster uncertainty. It does not supply named solver-model arms or three experts for every identical output pair. It is therefore an external stress test, not empirical validation of the proposed APEX paired-model audit policy.

![Paired-gap suitability](../figures/judgmentbench_paired_gap.png)

## Data integrity

- aligned annotations per source: 1539
- complete expert-task blocks: 513
- tasks: 30
- human annotators represented: 49
- every block contains intermediate, good, and excellent outputs aligned row-for-row across human, GPT-5.4, and GPT-5.4-mini annotations

## Paired results

The primary diagnostic defines a strict all-rubric pass when total points reach the rubric maximum, then compares excellent versus good within the same expert-task block. Task-level estimates weight the 30 legal tasks equally; intervals resample tasks.

| source | paired gap | task-cluster bootstrap 95% interval | block D counts (-1/0/+1) |
|---|---:|---:|---:|
| Human experts | -0.72 pp | [-3.50, +2.11] pp | 24/469/20 |
| GPT-5.4 | -0.39 pp | [-1.18, +0.00] pp | 8/499/6 |
| GPT-5.4-mini | -1.90 pp | [-4.48, -0.03] pp | 17/489/7 |

## Weighting-grain audit

The human excellent and good outcomes are positively paired. The comparison below holds the estimand weights and task cluster unit fixed, then removes only the cross-arm covariance. The large precision gain is therefore not created by changing from 30 tasks to 513 independent rows.

| grain | paired SE | covariance-removed SE | ratio |
|---|---:|---:|---:|
| Task-uniform | 1.46 pp | 5.53 pp | 0.263 |
| Block-weighted, task-clustered | 1.36 pp | 5.78 pp | 0.236 |

Blocks per task range from 10 to 24 (median 17.0; coefficient of variation 0.181). Consequently, task-uniform and block-weighted effects answer different questions and are both reported rather than silently interchanged.

## Aggregation contrast

Mean Criteria is reconstructed from all 23,487 released item scores per source. A binary item is met at full credit; an occurrence-count penalty item is met only when it has zero occurrences. The result is an unweighted JudgmentBench item-attainment rate, not the weighted rubric total and not an APEX score.

| source | task-uniform Mean Criteria gap (95% task bootstrap) | strict conjunction gap (95% task bootstrap) |
|---|---:|---:|
| Human experts | +1.03 pp [-0.51, +2.64] | -0.72 pp [-3.50, +2.11] |
| GPT-5.4 | +0.76 pp [-0.58, +2.12] | -0.39 pp [-1.18, +0.00] |
| GPT-5.4-mini | +0.27 pp [-0.92, +1.47] | -1.90 pp [-4.48, -0.03] |

## Interpretation

The constructed excellent arm does not achieve a reliably higher strict perfect-rubric rate than the good arm under either experts or the two judges. That is not an allocator failure; it shows that the chosen conjunction is a low-resolution outcome for this dataset. The experiment supports the proposal's insistence that aggregation and reference resolution be checked before optimizing acquisition.

With the proposal's illustrative +/-1pp practical-equivalence band, the human strict-conjunction gap is inside the equivalence region. The correct reference state is therefore equivalent. An interval that remains unresolved is a safe abstention rather than a false ordering, but it is not a correct equivalence resolution. Decision-policy evaluation must report correct resolution, wrong resolution, and abstention separately; 'unresolved' is not automatically success.

## Paired acquisition stress test

![Decision-resolution curve and JudgmentBench replay](../figures/decision_resolution_curve.png)

The strict human task gap is -0.72 pp, so the reference decision under the illustrative
`[-1,+1]` pp band is equivalence. The table below replays equal-task-budget paired SRS,
task-PPI, proxy-stratified PPI, and targeted Horvitz-Thompson estimation. These are
retrospective 30-task simulations with asymptotic candidate intervals; they are not exact
Mercor guarantees.

| budget | method | coverage | mean width | correct equivalence | unresolved | wrong resolved |
|---:|---|---:|---:|---:|---:|---:|
| 20% | paired SRS | 0.965 | 13.95 pp | 0.008 | 0.987 | 0.005 |
| 20% | task-PPI | 0.971 | 15.25 pp | 0.009 | 0.983 | 0.007 |
| 20% | StratPPI | 0.983 | 40.58 pp | 0.011 | 0.986 | 0.003 |
| 20% | targeted HT | 0.956 | 14.67 pp | 0.006 | 0.994 | <0.001 |
| 40% | paired SRS | 0.953 | 7.64 pp | <0.001 | 0.988 | 0.012 |
| 40% | task-PPI | 0.951 | 8.48 pp | 0.000 | 0.978 | 0.022 |
| 40% | StratPPI | 0.971 | 9.85 pp | 0.000 | 0.985 | 0.015 |
| 40% | targeted HT | 0.954 | 7.51 pp | 0.002 | 0.997 | 0.001 |
| 80% | paired SRS | 0.941 | 3.00 pp | <0.001 | 0.987 | 0.013 |
| 80% | task-PPI | 0.943 | 3.33 pp | 0.000 | 0.978 | 0.022 |
| 80% | StratPPI | 0.944 | 3.52 pp | 0.000 | 0.975 | 0.025 |
| 80% | targeted HT | 0.933 | 2.91 pp | 0.002 | 0.989 | 0.009 |

The apparent paradox—more auditing does not yield equivalence decisions—is caused by the
decision rule requiring the entire interval to fit inside a narrow band while the candidate
intervals are not built as optimized equivalence intervals. This makes the current rule
conservative and the small dataset low-resolution. It does not show that abstention is a
bad policy. It shows that acquisition efficiency must be evaluated jointly with the exact
decision target, interval family, and practical margin. Machine-readable values and the
20,000-repetition seed are in
[`decision_resolution_closure.json`](decision_resolution_closure.json).

The public-data search therefore ends with a qualified answer: paired expert data now exist in an adjacent high-expertise domain, but no inspected release simultaneously provides APEX-style named model arms, task/rubric alignment, and a multi-expert reference. That exact empirical test remains a Mercor-stage aim.
