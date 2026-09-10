# When Do Agent Benchmark Scores Support a Model Comparison?

**Xu Chen — Fellowship proposal and preliminary research evidence**

This project studies whether limited expert review can support a professional
agent comparison, and how sensitive that support is to independent expert
re-evaluation.

The repository contains completed public-data analyses. The paired professional
study and independent expert re-evaluation are proposed work.

**Start here:**
[Current one-page proposal (PDF)](docs/fellowship_proposal.pdf) ·
[Evidence and limitations](docs/fellowship_evidence.md) ·
[Reproduce public results](#reproduce-public-results)

## Preliminary evidence

![Figure 1. Task-verdict disagreement and fixed-label information-disclosure replay.](artifacts/figures/fellowship_figure1_final.png)

**Figure 1.** A: Task pass/fail disagreement with released references across four
RuVerBench judge/domain runs. B: Mean width of feasible reference-pass-rate ranges
for DeepResearch/Gemini, after category-count disclosure and within-task link
restoration, over ten fixed disclosure orders. The reference labels stay fixed.
**These are identification ranges, not confidence intervals; restored links are
not an expert-review budget.** [Full-size figure](artifacts/figures/fellowship_figure1_final.png)

Across four judge/domain runs on 494 distinct tasks, task verdicts disagree with
the released reference on **3.5%–19.5%** of tasks. DeepResearch/Gemini achieves
**93.1% category-macro balanced accuracy** while overstating the pass rate on
those same outputs by **2.11 percentage points**. In Fig. 1B, the disclosed
criterion-level summaries leave the reference pass rate only partially
identified; category counts and restored reference-label links narrow the
feasible range from **12.68 pp to 0 pp**.

These are completed analyses of fixed public outputs, not comparisons of four
solver models. They establish neither a model-ranking change nor expert-review
savings. A separate retrospective audit screen has **not established a stable
efficiency advantage over random review**. The [English evidence
page](docs/fellowship_evidence.md) gives every plotted value, definitions,
source files, and the negative-result boundary.

## What the fellowship would add

Within one APEX occupation, the study would compare **two models on identical
tasks**, with outputs and scoring rules fixed. A complete expert reference would
support held-out validation of **random paired review, paired PPI++, and paired
StratPPI**. A pilot would set sample sizes, precision targets, expected review-time
budgets, and a practical-equivalence margin before the main evaluation.

A second, blinded expert panel would re-evaluate a randomly selected subset of
paired tasks. Comparing the panels on those same tasks would distinguish
sampling uncertainty under the first reference from sensitivity to independent
re-evaluation. Review time would be recorded; reconstructed audit costs would be
reported separately from the cost of building the complete validation reference.

The intended outputs are linked expert-evaluation records, an audit toolkit, and
a research manuscript. For Mercor, the study would identify which conclusions a
review budget supports and what remains unresolved. A sufficiently precise
negative result is informative; success does not require a ranking change or an
efficiency gain. See the [current proposal](docs/fellowship_proposal.md) for the
three study phases.

## Reproduce public results

No model API credentials or new expert judgments are required. From the repository
root, install the locked environment:

```bash
uv sync --dev --locked
```

| Command | What it checks | What it does not run |
|---|---|---|
| `uv run python -m src.reproduce_fellowship_figure` | Fig. 1A from the released criterion table; Fig. 1B saved endpoints, completion witnesses, disclosure orders, and plotted summaries. | It does not optimize the endpoints afresh. |
| `uv run python -m src.reproduce_fellowship_figure --recompute` | Rebuilds Fig. 1B's disclosed constraints from the released table, re-solves its lower/upper endpoints, and compares them with the saved values. | It does not regenerate the unplotted F27 stages or other workspace analyses. |
| `uv run python -m src.fellowship_pitch_figure --final` | Redraws the full-size PNG and SVG from the released Fig. 1 data. | Plotting alone is not a fresh endpoint optimization. |
| `uv run verify-apex-resolution` | Four RuVerBench headline calculations, a specified illustrative resolution calculation, and the historical conditional APEX LP analysis. | It does not reproduce Fig. 1B, historical audit Monte Carlo runs, or the proposed expert study. |
| `uv run pytest -q -ra` | The included tests; tests requiring undistributed upstream raw data may skip. | Passing tests do not validate future professional outcomes or labor savings. |

In an existing environment with the dependencies in `pyproject.toml`, omit
`uv run` and use `python -m src.verify_public_results` for the older verifier.
Fig. 1B's [stage table](artifacts/reports/fellowship_figure1b_summary.csv),
[order-level endpoints](artifacts/reports/fellowship_figure1b_endpoints.csv),
[completion witnesses and orders](artifacts/reports/fellowship_figure1b.json), and
[verification/recomputation code](src/reproduce_fellowship_figure.py) are included.
See [the experiment and reproduction boundary](docs/fellowship_evidence.md#figure-1b-what-is-restored-and-what-the-range-means).

The [release validation record](docs/release_validation.md) records the date,
commands, revision, and actual results of checks. Its September 8 result of
122 passed / 22 skipped belongs to that earlier release; it is not automatically
a test result for later commits. Local checks are distinguished from GitHub
Actions. Use the commit permalinks recorded there to identify the application
snapshot.

## Supplementary notes and data terms

<details>
<summary>Research notes, detailed inventory, and earlier analyses</summary>

- [**Literature reading notes — Chinese; background for research development**](docs/reading_guide.md).
  These include earlier design alternatives; they are not additional commitments
  of the current proposal. The small set of current core sources and their roles
  is summarized in [English on the evidence page](docs/fellowship_evidence.md#core-sources-and-their-role-in-this-proposal).
- [**Detailed analysis inventory — Chinese; includes historical and out-of-scope analyses**](docs/completed_analysis_report.md)
  ([September 8 HTML snapshot](docs/completed_analysis_report.html)). It preserves current evidence,
  negative results, withdrawals, and historical analyses. It is not uniformly
  superseded. The current Fig. 1 evidence can be checked from the English page
  without reading this inventory.
- [Conditional APEX LP sensitivity analysis](artifacts/reports/apex_joint_lp.md)
  and [JudgmentBench paired-data stress test](artifacts/reports/judgmentbench_paired_suitability.md).
  Neither is a substitute for the fixed-label Fig. 1B replay.
- [Earlier evidence-readiness record](docs/evidence_readiness.md).
  This is a historical design note, not an additional proposal.

</details>

Code is MIT licensed. `data/derived/` and RuVerBench-created analysis artifacts
are subject to CC BY-NC 4.0; upstream materials retain their source terms.
The public package excludes raw benchmark text, prompts, model justifications,
raw API responses, provider usage records, credentials, and internal work logs.
See [data terms](DATA_LICENSE.md), [source notices](THIRD_PARTY_NOTICES.md), and
[citation metadata](CITATION.cff).
