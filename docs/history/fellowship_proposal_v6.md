# Reliable Model Comparisons for APEX

## Measuring grading uncertainty and the expert review needed to resolve model differences

### The problem

An agent leaderboard can rank two models even when its grading process cannot reliably distinguish them. For teams selecting models, this risks treating evaluator noise as a capability gain. Checking whether an LLM judge grades individual rubric criteria correctly does not establish whether a difference in whole-task success rates survives grading errors or a change of expert panel. APEX-Agents illustrates the distinction: it reports 98.5% criterion-level judge accuracy while acknowledging that its one-percentage-point top gap is not statistically significant ([Vidgen et al., 2026](https://arxiv.org/html/2601.14242v3)).

> **How much expert review is needed to trust an APEX model comparison?**

I will validate an audit workflow for fixed model outputs. Experts review both models on the same tasks; independent repeat panels measure sensitivity to who grades them. With a pre-specified practical margin, the workflow reports A better, B better, equivalent, or unresolved. The testable question is whether task-linked expert validation changes which comparisons can be supported at a given budget—not whether selective auditing must outperform random auditing.

### What the preliminary work establishes

I first tested whether grading errors materially affect whole-task decisions through four complete judge-by-domain evaluations on public [RuVerBench data](https://arxiv.org/abs/2606.29920), totaling 4,916 criterion judgments. Task pass/fail decisions disagreed with the released reference on 3.5% to 19.5% of tasks. On DeepResearch, a judge with 93.1% category-macro balanced accuracy raised Pass@1 by 2.11 percentage points relative to that reference. Strong criterion-level performance can therefore coexist with consequential task-level distortion. These results do not estimate APEX's grading bias.

Using APEX's own published judge-validation counts, my feasibility analysis left six of seven adjacent leaderboard orderings unidentified under the declared error-rate and dependence assumptions. This is a conditional identification result, not evidence of incorrect rankings. It motivates task-linked expert judgments retained before adjudication.

Selective auditing showed no consistent efficiency gain over random whole-task auditing at two adjacent budgets after matching interval coverage. In an illustrative 480-task scenario with 10% paired discordance and a one-point practical margin, a 40% audit required a 7.9-point expert-reference gap for 80% correct resolution. This motivates measuring discordance before fixing a budget. Existing [selective-audit inference](https://arxiv.org/abs/2601.21471) and [prediction-powered evaluation](https://arxiv.org/abs/2608.26638) supply methods; the proposed contribution is their task-aligned, expert-reference validation. [Code and results](https://github.com/jy01294776/apex-decision-resolution) are public.

![Observed RuVerBench task-verdict disagreement (left) and illustrative audit-budget requirements (right); the scenario is not an APEX bias or cost estimate.](../../artifacts/figures/fellowship_problem_resolution.png)

### Twelve-week research plan

**Weeks 1–4: Establish the expert reference.** Freeze the APEX-Agents version, judge, practical margin, expert population, and one output per model per task. On 20 calibration tasks across two to three models, assign three independent experts per criterion from a balanced pool of at least six, retaining individual labels before majority voting: approximately 487–731 judgments. Select one pair using estimated discordance and predicted resolution at the planned budget; freeze the candidate and evaluation design before revealing held-out labels.

**Weeks 5–8: Compare audit strategies.** Fully label 80 untouched paired tasks for validation. Compare paired random auditing, task-level PPI, StratPPI, and one frozen active candidate, retaining positive inclusion probabilities; judge-only is the unaudited baseline. Add independent second panels on 20 probability-sampled paired tasks across calibration and validation. At 4.06 criteria per task, total labeling is approximately 2,923–3,167 judgments, including the validation reference and repeats, before quality control. This core validates the protocol on the 80-task population, not the full 480-task leaderboard.

**Weeks 9–12: Test reliability and cost.** Replay probability audits on the fixed validation population. Report bias, coverage, decisions, panel mismatch, and expert minutes. For paired random audits, a valid 95% finite-population interval bounds the unconditional probability of a wrong resolved decision by 5%, conditional on observed expert labels. Candidate coverage is an empirical screen, not this guarantee. Claim statistical efficiency only with <1-point bias, coverage compatible with 95% within 93–97%, and at least 20% narrower intervals at two adjacent coverage-matched budgets; otherwise retain random auditing. Cost savings additionally require measured time reductions at matched decision quality. Repeat subsets estimate task-panel instability; full-benchmark panel-flip probabilities require additional dependence assumptions. Full-board validation and repeated agent runs are contingent Months 4–6 extensions.

### Value to Mercor

Mercor's APEX infrastructure can supply paired outputs, independent experts, and labeling-time records. APEX-Accounting's 1,687-criterion, three-expert validation offers relevant infrastructure ([Benchek et al., 2026](https://arxiv.org/html/2607.27189v2)), although estimating panel replication requires new assignments.

The deliverable is an auditable comparison report: gap, interval, decision or principled abstention, reference protocol, and measured review cost. Its core value survives a negative acquisition result. Delivery depends on expert throughput; no gain in full-board resolution or expert-hour savings is presumed.
