# Decision Resolution and Principled Abstention in APEX
## A task-aligned expert-audit protocol for deciding which leaderboard gaps are resolvable

### Problem

APEX scores models by grading task-specific criteria. Judge validity is established one criterion at a time; leaderboard decisions rest on pairwise comparisons across whole tasks. APEX-Agents reports a 98.5%-accurate judge and rightly notes that its 1.0-point top gap is not significant; APEX-Accounting adds three independent experts per criterion and multiplicity-controlled paired tests ([Vidgen et al., 2026](https://arxiv.org/abs/2601.14242); [Benchek et al., 2026](https://arxiv.org/abs/2607.27189)). The open question is not whether to add humans:

> **At a fixed expert budget, which APEX model gaps can be declared directionally better, practically equivalent, or unresolved once judge error and expert disagreement are both propagated to the whole-task decision?**

The deliverable is a decision certificate: the paired gap, its interval, the expert protocol, and one of four outcomes — A better, B better, practically equivalent, or unresolved. Wrong-resolution error is bounded by the interval's coverage: exact for paired SRS, a pre-registered empirical gate for any candidate design. **Unresolved is a product feature**: it stops a benchmark from forcing a rank on insufficient evidence and prices the expert hours needed to resolve it.

### Evidence from a public-data MVP

Prediction-powered inference ([Angelopoulos et al., 2023](https://arxiv.org/abs/2301.09633); [Fisch et al., 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/c9fcd02e6445c7dfbad6986abee53d0d-Abstract-Conference.html)) and selective-audit best-arm methods ([Ao et al., 2026](https://arxiv.org/abs/2601.21471)) already combine machine predictions with sampled human labels. My contribution is not another estimator but a protocol that aligns audit unit, estimator, and decision rule on one whole-task comparison, treating the expert reference as a measurement rather than an oracle.

**Reproducibility:** [github.com/jy01294776/apex-decision-resolution](https://github.com/jy01294776/apex-decision-resolution).

**Criterion accuracy does not certify task decisions.** Across four complete RuVerBench ([Peng et al., 2026](https://arxiv.org/abs/2606.29920)) judge×domain runs (4,916 criterion judgments), task-verdict disagreement ranged from 3.5% to 19.5%. On DeepResearch, a judge with 93.1% balanced accuracy inflated Pass@1 by **+2.11 points** over the released reference; APEX-Agents' reported top gap is 1.0 point. Not an estimate of APEX bias (different reference), but evidence that task-level distortion can exceed adjudicated gaps.

**Published fields do not identify the correction.** Criterion-level success rates bound an all-criteria-met probability only within Fréchet–Hoeffding limits unless within-task dependence is known. Even with APEX-Agents' strong published validation (208 TP, 4 FN, 7 FP, 528 TN), a feasibility analysis leaves six of seven adjacent leaderboard orderings unidentified — because within-task dependence is not among the published fields. Not a rank reversal; a statement of which task-linked records or audits would close the gap.

**Audit budget, not audit strategy, binds close gaps.** For paired task outcomes, the model gap cannot exceed the fraction of tasks *q* on which the two models differ. With N=480, *q*=10%, and a 1-point practical margin, a 40% audit needs a ~7.9-point expert-reference gap for 80% correct resolution — and on public data no selective-audit design has beaten paired SRS at two adjacent budgets after coverage matching. Published judge-score gaps cannot be substituted for expert-reference gaps; pair discordance must be measured first, which is Aim 1's job.

![Observed task-verdict disagreement across four RuVerBench judge-by-domain populations (left); the proposed budget-to-resolution product (right).](../artifacts/figures/fellowship_problem_resolution.png)

### Twelve-week core

**Aim 1 — Reference layer (Weeks 1–4).** Freeze the APEX-Agents version, judge snapshot, aggregation rule, margin, and expert population. On 20 calibration tasks spanning two to three candidate models, each criterion is labeled independently by three of at least six experts in a balanced assignment, before any adjudication (487–730 judgments); a probability subset also receives an independent second panel. Outputs: within- and between-panel agreement, estimated pair discordance, and a budget-to-resolution curve. The first measurable result, by week 4, is how often re-drawing the expert panel changes a task verdict — a number no benchmark currently reports. The pair for Aims 2–3 is then chosen by estimated discordance and predicted resolution probability, not assumed to be the top pair.

**Aim 2 — Frozen audit-design comparison (Weeks 5–8).** Whole paired tasks are the audit unit, and every design keeps positive inclusion probabilities. At matched expert-task budgets I compare judge-only scoring, full audit, paired human SRS, task-level PPI, StratPPI, and one frozen active-sampling candidate. A 40% audit of 480 tasks is ~4,677 judgments — the same unit and scale as APEX-Accounting's 5,061 validation judgments — though Aim 1 sets the final budget.

**Aim 3 — Validate decision and cost (Weeks 9–12).** On held-out tasks I report paired-gap bias, interval coverage, resolution and abstention rates, panel stability, and measured expert minutes. An efficiency claim requires <1-point bias, the coverage gate, and ≥20% narrower intervals than paired SRS at two adjacent budgets at matched coverage; otherwise I recommend uniform paired auditing. A prospective model snapshot is a Months 4–6 extension.

### Why Mercor, and what it gets

Mercor is uniquely positioned to generate paired trajectories, independent pre-adjudication expert labels, and measured labeling time at APEX scale. APEX-Accounting already collected **5,061** individual expert judgments (92.8% raw agreement, 89.2% unanimity, κ=0.857); the public dev release omits the individual labels. If those labels are retained internally, they give Aim 1 a prior on within-panel disagreement; between-panel stability still requires the repeat panel above.

The core delivers the decision certificate, the panel-replication analysis, the coverage-matched audit comparison with expert-hour costs, and recommended release fields for auditable close-gap claims. The MVP already supports a public paper on identification limits; the Mercor study adds the prospective evidence on panel stability and cost.
