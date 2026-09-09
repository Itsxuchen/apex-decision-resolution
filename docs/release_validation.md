# Fellowship material and verification record

Reviewed September 8, 2026. This update replaces the reviewer-facing proposal
with v9 and preserves the previous public v6 in `docs/history/`.

## Scope of the update

- One-page A+B application: audit inference under a fixed reference, plus
  independent-reference sensitivity. Sample size follows the calibration and
  precision gate; C is conditional.
- English evidence overview and a Chinese annotated reading guide: 23 main
  sources, comprising 22 scholarly works and one official technical announcement,
  plus three auxiliary source pages. Eight readings are marked as core.
- Detailed Chinese report covering 38 evidence families, including unsuccessful
  calls, superseded analyses, negative results, simulations and engineering checks.
- Existing public scientific code and derived evidence are retained. Newly
  discussed workspace analyses are not all reproducible from this public subset;
  undistributed sources are marked explicitly in the detailed report.

## Checks actually performed

| Check | Result | Interpretation |
|---|---|---|
| `python -m src.verify_public_results` | Passed; 27.116 seconds | Recomputed 4,916 grading records, the specified N=480 resolution scenario, and 54 conditional APEX LP scenarios. |
| `python -m pytest -q -ra` | 122 passed, 22 skipped | 19 skips require RuVerBench raw data; 3 require JudgmentBench. No failure. |
| Preservation of 49 public scientific files | All hashes unchanged | Existing scientific source, tests, derived data and old result files were preserved. |
| Local proposal PDF checks | 4 passed | One page, source text and external links retained, old v6 text/figure preserved. |
| PDF visual review | Passed | Final one-page layout inspected for readable text, margins and overlaps. |
| Portable HTML report | Validation, packaging and browser verification passed | 14 blocks, one chart, source-dialog interaction and 1440/390-width views; canonical light/dark reader retained. |

These are local checks on the release checkout, not a GitHub Actions result.
They do not validate prospective expert panels, realized labor savings, new
model-pair audit effects or real-expert knowledge transfer. Historical Monte
Carlo experiments were not all rerun.

## Distribution boundary

Only selected documentation, the proposal PDF, its diagram and the portable
report are added. Raw benchmark content, prompts, solver outputs, model
justifications, API responses, provider usage records, participant packets,
credentials and user-supplied scholarly PDFs are not uploaded. The reading guide
links to original sources. Historical costs in the report are aggregate research
accounting, not current provider quotations or a live account bill audit.

No fellowship application was submitted by this update. Professional pilot,
precision planning, resource agreement and independent expert validation remain
future work.
