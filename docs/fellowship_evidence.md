# Evidence and limitations for the current one-page proposal

This page maps the claims in [the proposal](fellowship_proposal.pdf) to their
inputs, calculations, and interpretation. Figure 1 describes completed analyses
of fixed RuVerBench outputs. The paired APEX model comparison, independent
expert re-evaluation, and recorded professional review time remain proposed work.

![Figure 1. Task-verdict disagreement and fixed-label information-disclosure replay.](../artifacts/figures/fellowship_figure1_final.png)

[Full-size PNG](../artifacts/figures/fellowship_figure1_final.png) ·
[Vector SVG](../artifacts/figures/fellowship_figure1_final.svg) ·
[Current proposal text](fellowship_proposal.md)

**Figure 1.** A: Task pass/fail disagreement with fixed released references;
parentheses give task denominators (DR, DeepResearch; AC, AgenticCoding).
B: Mean feasible reference-pass-rate range width for DeepResearch/Gemini across
ten fixed disclosure orders: summary D0, added category counts D1, then complete
links restored for the indicated share of tasks. Reference labels stay fixed.
**Identification ranges are not confidence intervals; link restoration is not an
expert-review budget.**

## Figure 1A: task verdict disagreement

The [released prediction table](../data/derived/judge_predictions.csv) has
4,916 criterion judgments: two graders evaluate each of the 1,615 DeepResearch
criteria and each of the 843 AgenticCoding criteria. It covers **494 distinct
tasks and 2,458 distinct criteria**. Task populations overlap across graders
within a domain; summing the four task denominators would double-count them.
These are this project's judge runs on existing outputs, not four competing
solver executions or reproductions of RuVerBench's published leaderboard scores.

The reference is the benchmark's released binary label for each output–criterion
pair. A task passes if **all of its criteria** pass. The comparison holds outputs,
criterion membership, and scoring rules fixed. It treats the released labels as
a specified reference, without assuming that every independently assigned expert
would reproduce them.

| Judge/domain run | Criteria | Disagreeing task verdicts / tasks | Disagreement | Judge minus reference task pass rate |
|---|---:|---:|---:|---:|
| DeepResearch — Gemini 3.1 Pro Preview | 1,615 | 10 / 284 | 3.521127% | +2.112676 pp |
| DeepResearch — Qwen-plus | 1,615 | 31 / 284 | 10.915493% | +8.802817 pp |
| AgenticCoding — Qwen-plus | 843 | 41 / 210 | 19.523810% | +10.000000 pp |
| AgenticCoding — DeepSeek v4-pro | 843 | 30 / 210 | 14.285714% | −0.952381 pp |

The proposal rounds these disagreement rates to **3.5%–19.5%**. Disagreement
counts errors in both directions, while pass-rate bias is their net effect;
they are different quantities. In notation, if `J_t` and `H_t` are the judged and
reference all-criteria task verdicts, disagreement is the mean of `J_t != H_t`
and pass-rate bias is `100 × mean(J_t − H_t)` percentage points.

### Why 93.1% can coexist with +2.11 percentage points

Both numbers refer to **DeepResearch — Gemini 3.1 Pro Preview** (the CSV run key
is `DR Gemini 3.1 Pro`). Within each criterion category, balanced accuracy is the
average of positive and negative recall; category-macro balanced accuracy then
averages these category scores equally. Its value is **93.120038%**, rounded to
93.1% in the proposal. It is not whole-task accuracy or the micro-average across
all criteria.

The judge marks **34 / 284 tasks as passing**, while the fixed reference marks
**28 / 284**. Eight tasks are false passes and two are false failures relative to
that reference. Thus task disagreement is `(8 + 2) / 284 = 3.521127%`, while the
net pass-rate difference is `(8 − 2) / 284 × 100 = +2.112676 pp`.

This establishes that high criterion-level performance need not guarantee
agreement on whole-task verdicts. It does not establish that model rankings
changed: these data do not contain the proposed pair of solver outputs on every
task. Nor does it estimate an APEX judge's error rate.

**Calculation entry points:**
[`load_predictions` and `summarize_run`](../src/verify_public_results.py),
[aggregate results](../artifacts/reports/fellowship_evidence_synthesis.json), and
[Figure 1 verification](../src/reproduce_fellowship_figure.py).

## Figure 1B: what is restored and what the range means

### Inputs and disclosed information

This panel is the **DeepResearch/Gemini part of experiment F27**, using the same
284 tasks and 1,615 criterion records as Fig. 1A. It fixes the actual reference
labels, machine labels, task slots, and criterion categories, then changes which
reference-label associations are disclosed to the analysis. No new reference
labels or human ratings are collected.

- **D0 — summary information:** retain the judged task/criterion map, including
  each task's number of criteria and its machine labels. Disclose reference versus
  judge confusion counts separately by task size. The hidden information is
  which reference labels occupy the known task slots, not the existence of the
  machine-side task map.
- **D1 — add category counts:** additionally disclose reference/judge counts
  within task-size and criterion-category groups. No individual task's reference
  links have yet been restored.
- **Restore 50%, 75%, or 100% of task links:** retain D1 and reveal all actual
  reference-label assignments for 142, 213, or 284 tasks, respectively. Each of
  ten fixed, nested random orders selects the tasks; its 50% prefix is contained
  in its 75% prefix. Fractions refer to tasks, not individual criteria.

For each release, binary completion variables assign reference labels to the
remaining hidden slots, subject to the disclosed count constraints and every
restored assignment. Task-pass variables enforce conjunction of the assigned
criterion labels. Minimizing and maximizing the number of passing tasks gives
the feasible reference-pass-rate endpoints. The observed complete reference is
one feasible completion. This is a **partial-identification calculation**, not
an estimated confidence interval from a new sample.

### Every point in the proposal

| Plotted stage | Tasks with complete reference links restored | Mean range width (pp) | Width across orders: minimum–maximum (pp) |
|---|---:|---:|---:|
| Summary D0 | 0 / 284 | 12.676056 | 12.676056–12.676056 |
| Add category counts D1 | 0 / 284 | 10.915493 | 10.915493–10.915493 |
| Restore 50% of task links | 142 / 284 | 5.140845 | 4.225352–6.690141 |
| Restore 75% of task links | 213 / 284 | 1.654930 | 0.704225–2.464789 |
| Restore 100% of task links | 284 / 284 | 0.000000 | 0.000000–0.000000 |

For each stage/order, width is `upper endpoint − lower endpoint` in percentage
points. The plotted value is the arithmetic mean of the ten widths; there is no
pooling of tasks across orders. The fixed seeds are **20262907–20262916**.
D0, D1, and full restoration are order-invariant; they are not ten independent
observations. The min–max column describes disclosure-order variation, not a
confidence interval. The 75% mean rounds directly to **1.65 pp** at two decimals.

D0's feasible pass-rate endpoints are **[4.225352%, 16.901408%]**; D1's are
**[4.929577%, 15.845070%]**. At full restoration both endpoints equal the observed
reference pass rate, **28 / 284 = 9.859155%**. The declining width is expected
under nested information constraints; the empirical result quantifies how much
ambiguity these particular summaries leave and how it changes under the fixed
orders. It is not a new monotonicity theorem. Some other summaries can be
sufficient; the task-uniform Mean Criteria score is already identified under D0.

### Public reproduction and its limits

The public package contains the necessary derived input, all ten task orders,
23 distinct disclosed-information releases underlying the five plotted stages,
and the lower/upper endpoint witnesses. It supports more than redrawing the
saved curve:

```bash
# Check input identity, Fig. 1A, saved constraints/witnesses, and Fig. 1B tables.
uv run python -m src.reproduce_fellowship_figure

# Additionally rebuild constraints and re-solve every plotted endpoint.
uv run python -m src.reproduce_fellowship_figure --recompute

# Redraw the PNG and SVG from the released Figure 1 data.
uv run python -m src.fellowship_pitch_figure --final
```

The default check evaluates endpoint witness feasibility and attainment without
calling the optimizer. It does not independently certify global optimality.
The recomputation mode uses the included binary-completion implementation and
SciPy/HiGHS, requires closed optimization bounds, and compares the new endpoints
with the saved results. The optimization certificate remains a solver result;
the witness check provides a separate constraint-and-objective check.

| Public material | Purpose |
|---|---|
| [Derived input table](../data/derived/judge_predictions.csv) | Fixed criterion identities, task membership, categories, reference labels, and judge labels. |
| [Five-point summary](../artifacts/reports/fellowship_figure1b_summary.csv) | Every plotted mean and the across-order spread. |
| [Stage/order endpoints](../artifacts/reports/fellowship_figure1b_endpoints.csv) | Fifty rows: five stages × ten orders, including both endpoints and widths. |
| [Release details and witnesses](../artifacts/reports/fellowship_figure1b.json) | Task orders, disclosed stages, solver results, and endpoint label assignments. |
| [Reproduction entry point](../src/reproduce_fellowship_figure.py) | Saved-result checks and optional fresh endpoint optimization. |
| [Figure renderer](../src/fellowship_pitch_figure.py) | Redraws the two-panel PNG/SVG from the released table and saved F27 endpoints. |
| [Binary completion implementation](../src/information_disclosure_replay.py) | Constraints and optimizer used for the fixed-label disclosure replay. |

This release covers **the five plotted stages for one run**. It does not
regenerate all four-run F27 experiments, their unplotted 10%/25% link stages,
the separate JudgmentBench pairing replay, or historical audit simulations.
The older `verify-apex-resolution` command does not reproduce Fig. 1B. The
historical APEX conditional LP and assumption-tightening analysis are different
experiments and are not substitutes for this replay.

The narrow interpretation matters: link restoration here reveals already known
reference associations. It is not a measured expert-review intervention, a
review-time budget, or proof of professional labor savings. Ten orders are not
ten independently collected benchmarks. The figure motivates preserving linked
records when evaluating task-level decisions; it does not itself validate the
proposed paired professional study.

## Existing audit results: no stable efficiency advantage established

A separate retrospective screen hides released labels and replays audits under
a fixed reference. An initially favorable nominal-width result did not survive
at both adjacent budgets after matching empirical coverage. For
DeepResearch/Qwen, at matched 95% empirical coverage:

| Fraction of evaluation tasks audited | Random-audit width | StratPPI width | StratPPI / random width |
|---|---:|---:|---:|
| 10% | 23.155 pp | 23.442 pp | 1.012 |
| 20% | 17.935 pp | 13.525 pp | 0.754 |

These retrospective comparisons interpolate by randomized mixing between
interval procedures. The isolated improvement at 20% is not a stable gain across
budgets, a prospective coverage guarantee, or evidence of saved expert hours.
The local historical PPI-style baselines are not a full reproduction of the
paired PPI++ study now proposed. See the [coverage-matched
analysis](../artifacts/reports/p0_resolution_analysis.md),
[numerical record](../artifacts/reports/p0_resolution_analysis.json), and
[detailed inventory](completed_analysis_report.md) for the original screen,
subsequent qualification, and other negative results.

## What the fellowship would add

The planned study would produce evidence unavailable from the current public
replay: **paired professional outputs, a complete expert reference, independent
repeat ratings, and recorded review time**.

1. **One prespecified model comparison.** Within one APEX occupation, evaluate two
   models on identical tasks with outputs and scoring rules fixed. Build the
   first expert reference and trace criterion disagreements into each model's
   whole-task verdict and the paired pass-rate difference.
2. **Validation of limited review.** A separate pilot sets sample sizes,
   precision targets, expected time budgets, and the practical-equivalence
   margin before held-out evaluation. Compare random paired review with paired
   implementations of PPI++ and StratPPI. Report incorrect and unresolved
   decisions against the complete reference; an unresolved result is not proof
   of equivalence. Method-specific sampling, weighting, tuning, and interval
   assumptions must match the paired target.
3. **Independent reference sensitivity.** A second, blinded panel re-evaluates a
   randomly selected subset of task pairs under the same rubric. Compare the
   two panels on those same tasks and account for the subsampling uncertainty
   when estimating implications for the complete evaluation set. A changed
   reference and an inaccurate estimate of the original reference are different
   phenomena; disagreement does not establish which panel is correct.

Review-time records would support reconstructed audit costs, reported separately
from the complete validation reference and other study costs. These are proposed
measurements, not current savings estimates. Independent expert assignment and
reviewer dependence must be specified; two observed panels alone do not identify
variation over all possible future panels.

For Mercor, the intended value is a tested way to connect review budgets with
supported and unresolved comparison conclusions, plus a check of their
sensitivity to an independently assigned professional reference. The project
uses established statistical methods; a sufficiently precise finding of little
efficiency gain or little reference change remains a useful outcome.

## Core sources and their role in this proposal

These sources support the current evidence and methods. They are not a claim
that model auditing, prediction-powered comparison, or reference sensitivity is
new. Primary records were checked on September 10, 2026.

| Source | Role here | Boundary |
|---|---|---|
| Peng et al. (2026), [*Can LLM-as-a-Judge Reliably Verify Rubrics in Agentic Scenarios?*](https://arxiv.org/html/2606.29920v1), with the [RuVerBench data card](https://github.com/THU-KEG/RuVerBench/blob/main/DATASET_CARD.md). | Data provenance, released binary rubric labels, and category-macro balanced accuracy. | Our four judge runs and downstream analyses are separate from its published leaderboard; released labels do not supply this project's independent expert panels or review times. |
| Angelopoulos, Duchi, and Zrnic, [*PPI++: Efficient Prediction-Powered Inference*](https://arxiv.org/abs/2311.01453) (2023; revised 2024). | Prediction-assisted residual correction and tuning for inference with limited human labels. | Applying it to the paired task contrast requires a matching sampling and variance specification; a finite-population replay does not automatically inherit every source guarantee. |
| Fisch et al., [*Stratified Prediction-Powered Inference for Effective Hybrid Evaluation of Language Models*](https://proceedings.neurips.cc/paper_files/paper/2024/hash/c9fcd02e6445c7dfbad6986abee53d0d-Abstract-Conference.html) (NeurIPS 2024). | Established stratified prediction-powered baseline and label-allocation design. | Strata, sampling probabilities, and tuning must be defined before evaluation; smaller intervals are not useful if coverage fails. |
| Riley et al., [*Finding Replicable Human Evaluations via Stable Ranking Probability*](https://aclanthology.org/2024.naacl-long.275/) (NAACL 2024). | Direct precedent for ranking stability across human evaluations and the roles of task/rater allocation. | Replicability is not a new topic; the proposed independent professional re-evaluation and review-time records need actual data. |
| Gao, Sicilia, and Shi, [*Which Metrics Save the Most Human Annotation? Prediction-Powered Evaluation and Meta-Evaluation*](https://arxiv.org/abs/2608.26638v2) (2026 preprint; author record reports EMNLP 2026 Main acceptance). | Close prior work on prediction-powered system comparison, paired designs, and annotation efficiency. | The present proposal seeks an empirical professional validation with reference sensitivity and recorded time, not a first use of limited labels for model comparison. |

Mercor's [APEX-Agents 1.1 announcement](https://www.mercor.com/blog/introducing-apex-agents-1-1/)
provides the current application context: expert task review and judge validation
already exist. Our RuVerBench findings are not evidence of bias in that system.
The fellowship asks what a specified professional comparison supports under
limited review and independent re-evaluation.

For broader research development, the [Chinese reading notes](reading_guide.md)
and [Chinese analysis inventory](completed_analysis_report.md) remain available.
They preserve earlier alternatives and historical evidence; reviewers need not
read them to verify Figure 1 or understand the current proposal. Dated checks and
release-specific scope are in [the validation record](release_validation.md).
