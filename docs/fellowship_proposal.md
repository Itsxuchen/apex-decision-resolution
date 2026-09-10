# When Do Agent Benchmark Scores Support a Model Comparison?

## Problem & Motivation

LLM judges enable large-scale evaluation of professional AI agents, but accuracy on individual requirements does not by itself establish whether a score difference supports a model comparison. When a task passes only if every requirement is met, grading disagreements matter differently depending on whether they change the task outcome and affect the two models unequally. Expert review can check these differences, but a conclusion supported against one expert reference may remain sensitive to independent re-evaluation.

Mercor’s APEX-Agents provides a concrete setting for testing this distinction on professional work. Therefore, I propose an empirical study of whether limited expert review can substantiate a prespecified model comparison, and whether an independently assigned expert panel supports the resulting conclusion. The aim is to distinguish uncertainty from reviewing only a subset of tasks from sensitivity to the expert reference itself.

**Research question**: At a fixed expert-review budget, what comparison does the evidence support for a prespecified model pair, and how sensitive is that conclusion to independent expert re-evaluation?

## Preliminary Evidence

Using 284 DeepResearch tasks and 210 AgenticCoding tasks from RuVerBench (Peng et al, 2026), I found that high criterion-level accuracy did not guarantee agreement on whole-task pass/fail verdicts. Across four evaluation runs, judges disagreed with the released reference on 3.5% - 19.5% of task pass/fail decisions (Fig. 1A). On DeepResearch, a judge with 93.1% category-macro balanced accuracy overstated the conjunctive pass rate on those same outputs by 2.11 percentage points. Additionally, with the public reference labels held fixed, the disclosed criterion-level summaries did not uniquely determine the task pass rate. Adding category counts and restoring reference-label links to their task slots narrowed this ambiguity (Fig. 1B). These single-system findings motivate testing whether task-level grading disagreements alter comparisons between models, and whether expert audits support conclusions that persist under independent re-evaluation. They do not yet establish expert-review savings or changes in model rankings. (Code and derived predictions: [https://github.com/jy01294776/apex-decision-resolution](https://github.com/jy01294776/apex-decision-resolution)).

![Figure 1: task verdict disagreement and fixed-label disclosure replay](../artifacts/figures/fellowship_figure1_final.png)

*Fig. 1. A: Task disagreement with released references (n tasks); DR = DeepResearch, AC = AgenticCoding. B: Mean range width across ten fixed orders, with labels fixed (DR/Gemini); D0 gives summary counts, D1 adds category counts, then task links are restored. Feasible ranges are not confidence intervals; link restoration is not an expert-review budget.*

## Proposed Approach

**Phase 1: Measure grading effects on the model comparison.** Within one APEX occupation, I will compare two models on identical tasks, keeping outputs and scoring rules fixed. Independent expert ratings of each requirement will establish a complete reference for the evaluation set. I will then trace disagreements with automated grades through whole-task pass/fail outcomes, distinguishing errors that cancel across models from those that distort the difference in their pass rates.

**Phase 2: Test what limited expert review can support.** Using the complete reference for validation, I will replay audits that reveal expert judgments only for sampled task pairs and compare random paired review with paired implementations of PPI++ and StratPPI. A separate pilot will set the validation and re-review sample sizes, expected review-time budgets, and precision targets before held-out evaluation. At review-time budgets informed by the pilot, I will measure incorrect and unresolved decisions against the full reference; practical equivalence will require a predefined margin. Audit costs will be reconstructed from recorded review times and reported separately from the cost of building the validation reference.

**Phase 3: Check whether conclusions survive independent review.** A second, blinded expert panel will re-evaluate a randomly selected subset of paired tasks under the same rubric. On the same re-reviewed tasks, I will compare the two panels’ contributions to the model gap and estimate the implications for the full evaluation set, accounting for subsampling uncertainty. This separates sensitivity to the expert reference from how accurately an audit estimates the first panel’s results.

## Expected Outcomes & Industry Value

I will deliver linked expert-evaluation records, a reproducible audit toolkit, and a research manuscript for one prespecified APEX model comparison. The study will report which conclusions each tested budget supports, audit costs estimated from recorded review times, and sensitivity to independent expert re-evaluation. Success is a sufficiently precise assessment of the comparison and its reference sensitivity, not necessarily a ranking change or an efficiency gain. For Mercor, these outputs would inform expert-review budgets and provide a tested way to report what a model comparison supports, and what remains unresolved. Code and shareable results will be prepared for release subject to data permissions.

Mercor Research Fellowship (APEX) · Fellowship Proposal · September 2026
