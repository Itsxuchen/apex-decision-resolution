# Reliable Model Comparisons with Expert Review

## How much review is enough, and does the conclusion survive a new panel?

### Background

Professional benchmarks translate expert requirements into scores used to select AI models. Mercor's APEX-Agents 1.1 already combines expert audits, improved specifications and an optimized grader ([Bennett et al., 2026](https://www.mercor.com/blog/introducing-apex-agents-1-1/)). How much review makes a model comparison trustworthy?

### Problem and research contribution

Criterion accuracy does not establish reliable whole-task comparisons. [Ao et al. (2026)](https://arxiv.org/html/2601.21471v1) develop selective-audit inference with synthetic experiments; [Gao et al. (2026)](https://arxiv.org/html/2608.26638v2) evaluate annotation-efficient comparisons using fixed translation ratings. Human-ranking reproducibility also has precedents ([Riley et al., 2024](https://aclanthology.org/2024.naacl-long.275/)). **I will test when established audit methods remain useful under changing professional references and measured review time.** The contribution is empirical validation of their decision-relevant limits.

### What our exploratory work establishes

Four complete judge/domain evaluations on RuVerBench ([Peng et al., 2026](https://arxiv.org/abs/2606.29920v2)) cover 4,916 grading records across 494 tasks. Task verdicts disagree with released references on **3.5%-19.5%** of tasks. One judge achieved 93.12% category-macro balanced accuracy yet overstated task success by **2.11 percentage points**. Coverage-matched auditing showed no consistent advantage over random review. These findings establish public-data aggregation differences, not APEX bias or expert-hour savings. [Public headline checks](https://github.com/jy01294776/apex-decision-resolution) are reproducible.

### Why Mercor's resources matter

Public labels support estimator testing. Professional reference and labor claims require new collection: Mercor can connect frozen paired outputs, qualified reviewers, original task evidence and time records within one occupational workflow. This enables field validation against an optimized incumbent grader; the public-data component can proceed independently.

![Proposed study: distinguish fixed-reference audit validity from sensitivity to independently assigned reviewers.](../../artifacts/figures/fellowship_audit_reference_v9.png)

### Six-month research milestones

**Months 1-2: Establish feasibility.** Start with 20 calibration tasks; select one model pair, practical margin and reference protocol. Use discordance and reviewer time to fix validation size and repeat allocation against a precision target. Reproduce random-audit and PPI baselines; freeze one task-residual candidate on development data.

**Months 3-4: Build the validation reference.** Three independent experts review each held-out output: majority vote per criterion, then all-criteria task pass. Preserve individual ratings and time logs. A blinded, independently assigned panel repeats a probability sample of paired tasks under the same protocol. Deliver linked reference data and a labor ledger.

**Months 5-6: Test validity, efficiency and reference sensitivity.** Replay probability audits at predeclared budgets. Report fixed-reference bias, coverage, correct/wrong decisions and unresolved cases; distinguish reference shifts from interval failures. Require comparable reliability before claiming efficiency. Report recorded review effort separately from total validation cost. Small differences may remain unresolved.

### Research impact and value to Mercor

Deliver a reproducible paper and tool reporting the gap, decision, review budget and reference sensitivity. Mercor can use it to prioritize further validation and qualify unsupported comparisons. Negative efficiency findings can identify where random auditing is preferable. Standard-clarification interventions remain a conditional extension.

### References

Bennett, A., et al. (2026). Introducing APEX-Agents 1.1. Mercor, September 8.

Ao, R., et al. (2026). Best Arm Identification with LLM Judges and Limited Human Audits. arXiv:2601.21471v1.

Gao, M., Sicilia, A., & Shi, W. (2026). Which Metrics Save the Most Human Annotation? Prediction-Powered Evaluation and Meta-Evaluation. arXiv:2608.26638v2.

Riley, P., et al. (2024). Finding Replicable Human Evaluations via Stable Ranking Probability. NAACL.

Peng, Y., et al. (2026). Can LLM-as-a-Judge Reliably Verify Rubrics in Agentic Scenarios? arXiv:2606.29920v2.
