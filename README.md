# Reliable Model Comparisons for APEX

Research proposal and public evidence by **Xu Chen** for the Mercor APEX
Fellowship.

**When does limited expert review support a model comparison, and how sensitive
is that conclusion to the expert reference?** The proposed study compares audit
methods on the same frozen model outputs, then uses independent regrading to
check the stability of the reference. It reports the model gap, its interval,
whether the evidence supports a practical decision, and the review time used.

## Start here

- **Application:** [proposal v9](docs/fellowship_proposal.md) ·
  [one-page PDF](docs/fellowship_proposal.pdf).
- **Reading guide:** [core methods, closest prior work, and an annotated reading sequence](docs/reading_guide.md).
- **Evidence:** [completed results, limitations, and proposed validation](docs/fellowship_evidence.md).
- **Detailed report:** [completed analyses and their interpretation](docs/completed_analysis_report.md)
  (Chinese; also available as a [portable HTML report](docs/completed_analysis_report.html)).
  The proposal and evidence overview are in English.

## Current fellowship study: audit inference and reference sensitivity

**A — Audit inference.** Compare paired random auditing with appropriate
prediction-powered baselines and a candidate frozen before held-out evaluation.
Audit both model outputs on the same sampled task. Evaluate coverage, interval
width, correct and incorrect decisions, unresolved comparisons, and measured
expert time at comparable budgets.

**B — Reference sensitivity.** Obtain independent repeat judgments under a
specified expert protocol. Check how task verdicts, paired model differences,
and audit conclusions change with the reference. A fixed-panel result and a
result averaged over a panel-generating process are different targets; regrading
does not automatically extend the first result's statistical guarantee.

The contribution sought is evidence about **when audit methods support a
professional model decision and when the reference limits that conclusion**.
Prediction-powered inference, probability auditing, and human disagreement are
established ideas. The project does not claim to invent them or presume that a
selective audit will outperform random auditing.

**C — Conditional extension.** A separate prospective experiment could compare
additional independent ratings with source-grounded clarification of existing
acceptance requirements at matched additional expert budgets. It requires a
professional pilot, independent final evaluation, preservation of the original
requirements, and complete time accounting. It is not a completed experiment or
a parallel commitment of the core A+B application.

## What the completed evidence shows

| Evidence | Finding | Interpretation |
|---|---|---|
| Four RuVerBench grader/domain populations; 4,916 criterion judgments | Task pass/fail disagreement with the released reference ranges from 3.52% to 19.52%. | Criterion-level performance alone does not certify a whole-task decision. These are not APEX bias estimates. |
| DeepResearch, Gemini 3.1 Pro Preview | 93.12% category-macro balanced accuracy; task-uniform Mean Criteria shifts by +4.48 pp and all-criteria Pass@1 by +2.11 pp. | Mean Criteria and conjunction answer different questions; neither is universally preferable. |
| Retrospective audit comparison | No stable advantage over random auditing at two adjacent budgets after matching coverage. | A narrower nominal interval alone is insufficient evidence of efficiency; no expert-hour saving has been established. |
| Conditional analysis of published APEX aggregates | Six of seven adjacent orderings remain unidentified under the stated sensitivity specification. | This is a conditional information limit, not an observed rank reversal or a confidence interval. |

See the [evidence overview](docs/fellowship_evidence.md) for sources, the
JudgmentBench stress test, and the separation between completed analyses and
future expert data collection. The four RuVerBench populations are **grader/domain
evaluations of fixed outputs**, not four competing solver models.

## Reproduce the public headline checks

```bash
uv sync --dev --locked
uv run verify-apex-resolution
uv run pytest -q
```

With an existing environment containing NumPy, SciPy, Matplotlib, and pytest:

```bash
python -m src.verify_public_results
pytest -q
```

The [verifier](src/verify_public_results.py) recomputes the RuVerBench headline
statistics from the [4,916-row derived table](data/derived/judge_predictions.csv),
executes the illustrative finite-population resolution calculation, and
re-solves the 54-scenario conditional APEX analysis. These commands require no
model API credentials. September 8 local verification: **122 tests passed,
22 skipped** for absent upstream raw data; headline recomputation passed. See the
[validation record](docs/release_validation.md). These are local checks, not a GitHub
Actions result for this repository. Raw-data-dependent historical analyses are not all
regenerated by this command; some tests skip without upstream raw data.

This repository distributes a public subset of the research workspace:
application documents, analysis reports, selected derived evidence, and public
verification code. The reading guide distinguishes current material from
historical analyses. A report's inclusion does not imply that all its inputs or
its complete execution environment are distributed here.

## Related engineering prototype

The separate [expert-knowledge-transfer prototype](https://github.com/jy01294776/expert-knowledge-transfer-prototype)
demonstrates synthetic workflow acceptance checks, knowledge-package assembly,
and recipient-material boundaries. It is an independent engineering artifact.
It has not demonstrated real-expert knowledge transfer, strong-model G0
extraction, or an agent's performance gain from using that knowledge. It is not
an additional experimental arm of this fellowship proposal.

## Evidence and licenses

New professional reference panels, prospective audit comparisons, and measured
expert labor remain proposed work. Public labels serve as a specified reference;
they are not evidence of universal expert agreement. The application has not
established Mercor-specific cost savings.

Code is MIT licensed. `data/derived/` and RuVerBench-created analysis artifacts
are subject to CC BY-NC 4.0. Upstream materials retain their source terms.
Raw benchmark content, prompts, model justifications, raw API responses,
provider usage records, credentials, and internal work logs are excluded.
See [data terms](DATA_LICENSE.md), [source notices](THIRD_PARTY_NOTICES.md), and
[citation metadata](CITATION.cff).
