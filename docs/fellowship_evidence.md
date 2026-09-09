# Fellowship evidence: what is established and what comes next

Updated September 8, 2026. The current application is
[proposal v9](fellowship_proposal.md): audit inference (**A**) with independent
reference-sensitivity checks (**B**). This page separates completed evidence from
the validation still required. Earlier reports retain their original dates and
historical design choices; they do not supersede the current proposal.

## 1. Completed public-data evidence

The [released prediction table](../data/derived/judge_predictions.csv) contains
4,916 binary criterion judgments across four complete grader/domain populations.
They cover 494 distinct tasks and 2,458 distinct criteria, each evaluated by two
graders within its domain. They evaluate fixed public outputs, not four solver
models. The benchmark's released labels define the reference for these
calculations; this project has collected no new professional reference panels.

| Population | Task verdict disagreement | Task-uniform Mean Criteria shift | All-criteria Pass@1 shift |
|---|---:|---:|---:|
| DeepResearch — Gemini 3.1 Pro Preview | 3.52% | +4.48 pp | +2.11 pp |
| DeepResearch — Qwen-plus | 10.92% | +14.41 pp | +8.80 pp |
| AgenticCoding — Qwen-plus | 19.52% | +4.95 pp | +10.00 pp |
| AgenticCoding — DeepSeek v4-pro | 14.29% | −0.80 pp | −0.95 pp |

Mean Criteria averages criterion attainment within each task and then averages
tasks equally. All-criteria Pass@1 requires every criterion on a task to be met.
They measure average requirement attainment and complete task success,
respectively. Neither is universally preferable. Gemini's DeepResearch
category-macro balanced accuracy is 93.12%, which coexists with the task-level
changes above. These findings do not estimate APEX grading bias.

Sources: [aggregation and audit evidence](../artifacts/reports/fellowship_evidence_synthesis.md),
[machine verification](../artifacts/reports/public_headline_verification.json),
and [verification code](../src/verify_public_results.py).

## 2. The audit screen includes a negative result

The retrospective screen hides released reference labels and replays
probability audits on a fixed reference population. Development and evaluation
tasks are separated within each split. These are statistical comparisons, not
observations of newly recruited experts at work.

The favorable nominal interval-width result did not survive at both adjacent
budgets after matching empirical coverage. For DeepResearch Qwen, at 95%
empirical coverage:

| Fraction of evaluation tasks audited | Random-audit interval width | StratPPI width | Width ratio |
|---|---:|---:|---:|
| 10% | 23.15 pp | 23.44 pp | 1.012 |
| 20% | 17.94 pp | 13.52 pp | 0.754 |

These retrospective comparisons interpolate by randomized mixing between
interval procedures. The isolated 20% result is not a stable gain across budgets,
a prospective coverage guarantee, or evidence of saved expert hours. The local
PPI-style baselines do not constitute full reproductions of the research studies
cited in the proposal.

Sources: [coverage and decision audit](../artifacts/reports/p0_resolution_analysis.md),
[numerical results](../artifacts/reports/p0_resolution_analysis.json), and
[implementation](../src/p0_resolution_analysis.py).

## 3. Identification, precision, and resolution answer different questions

**Identification.** The APEX analysis uses published aggregates under explicit
error-rate, dependence, and capacity assumptions. Under the primary sensitivity
specification, six of seven adjacent orderings remain unidentified. Its feasible
ranges are conditional sensitivity sets, not confidence intervals or evidence
that the actual ranking is wrong.
[Specification and results](../artifacts/reports/apex_joint_lp.md).

**Sampling precision.** The exact paired random-audit interval conditions on
fixed task outputs and fixed reference labels. Its binary task contrast has
support −1, 0, or +1. Mean Criteria and repeated-run averages require a different,
support-appropriate analysis. The fixed-reference guarantee does not
automatically cover variation from assigning new expert panels.
[Inference contract](../artifacts/reports/p0_resolution_analysis.md).

**Decision resolution.** With a practical margin fixed in advance, an interval
can support model A, model B, equivalence, or remain unresolved. A valid
registered 95% interval bounds the probability of an incorrect resolved decision
by 5% over the audit-sampling design. This is not a 5% bound conditional on having
obtained a resolved result. Repeated looks require an appropriate stopping rule;
an unresolved result is not automatically a successful equivalence decision.

The illustrative N=480 calculation assumes 10% paired discordance and a 1 pp
practical margin. At a 40% audit, approximately 7.9 pp is needed for 80% correct
resolution; a 5 pp gap resolves correctly with probability about 0.179. These
are design calculations, not measured APEX discordance, professional labor
costs, or the power of the proposed study.
[Resolution analysis](../artifacts/reports/decision_resolution_closure.md).

## 4. An adjacent expert dataset supports a bounded stress test

The JudgmentBench analysis aligns 1,539 annotations and 23,487 item scores per
source, including 513 complete expert/task blocks across 30 legal tasks. Its
constructed excellent/good arms are not two named solver models. It does not
provide independent three-person reference panels for every identical output
pair.

For human annotations, the task-uniform Mean Criteria gap is +1.03 pp with a
task-bootstrap interval of [−0.51, +2.64] pp; strict conjunction gives −0.72 pp
[−3.50, +2.11] pp. Pairing improves precision in the matched comparison, yet
neither interval resolves the contrast. This supports checking aggregation and
pairing, without establishing validation of the proposed APEX study.
[Data alignment and results](../artifacts/reports/judgmentbench_paired_suitability.md).

## 5. What the fellowship would add

The A+B study needs frozen paired professional outputs, a specified independent
expert-reference protocol, a held-out validation population, and actual review
time records. It will compare credible established audit baselines. Candidates
must be frozen before held-out evaluation, retain positive audit probabilities,
and be assessed at matched decision quality.

Independent repeat judgments will examine reference sensitivity. Two fixed
expert groups do not, by themselves, identify population variance over future
panels. Expert assignment, repeat sampling, shared-rater dependence, and the
target of inference must be stated. Changing the reference target must be
distinguished from failing to estimate the original target. Panel mismatch
alone cannot establish why an audit policy succeeds or fails.

Economic claims require measured expert minutes, including calibration, review,
disagreement handling, and quality control, at comparable decision quality.
API spend and revealed public-label counts are separate resource measures.
The completed work establishes neither prospective Mercor performance nor
professional labor savings.

The conditional C extension would compare extra ratings with clarification of
existing requirements. It first needs a professional feasibility pilot and
independent final outcomes. Clarification must preserve the original acceptance
target, and its preparation, verification, and reuse costs must be included.
It is not a completed result or a core A+B commitment.

## 6. Reproduction and related artifacts

`uv run verify-apex-resolution` recalculates the RuVerBench headlines, illustrative
resolution probabilities, and conditional APEX LP results. The test suite checks
statistical implementations, including small finite-population cases. These
commands require no model API credentials.

Other reports document analyses whose complete raw inputs or historical
execution environment are not included. Their presence does not mean the
headline verifier reruns them. Upstream raw-data-dependent tests may skip.
See the [reading guide](reading_guide.md) and
[completed analysis report](completed_analysis_report.md) for the wider evidence
and its reproduction boundary.

The separate [knowledge-transfer prototype](https://github.com/jy01294776/expert-knowledge-transfer-prototype)
is synthetic engineering evidence. It has not run a real expert transfer
experiment, strong-model G0 extraction, or demonstrated an agent performance
benefit from using extracted knowledge. It remains independent of A+B.
