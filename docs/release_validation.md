# Final application snapshot and validation

## September 10, 2026 — user formatting and archive cleanup

Current formatted application snapshot: [`219454c`](https://github.com/jy01294776/apex-decision-resolution/tree/219454c0cf03c7b2db5b5fffe55da941ace2009b).
[Proposal PDF](https://github.com/jy01294776/apex-decision-resolution/blob/219454c0cf03c7b2db5b5fffe55da941ace2009b/docs/fellowship_proposal.pdf) ·
[proposal text](https://github.com/jy01294776/apex-decision-resolution/blob/219454c0cf03c7b2db5b5fffe55da941ace2009b/docs/fellowship_proposal.md) ·
[English evidence](https://github.com/jy01294776/apex-decision-resolution/blob/219454c0cf03c7b2db5b5fffe55da941ace2009b/docs/fellowship_evidence.md).
This permalink entry was recorded after the formatting checks; it does not
change the application content or scientific package.

The current one-page PDF was exported from the applicant's reformatted
`Mercor_Fellowship_Xu_final.docx`. The Word source was left unchanged. Its body
matches the preceding final proposal; this update preserves the applicant's
paragraph indents and italic figure caption. Markdown uses the same text.

The applicant's commit
[`0f07d93`](https://github.com/jy01294776/apex-decision-resolution/commit/0f07d93edfd2a67479d3c2a6a14b6f8e6769344d)
already removed the four old proposal files from the current repository. This
update removes the remaining archive links and labels the retained design notes
as historical. The old proposal directory is absent from this release.

Checks performed for this update:

- Rendered and visually inspected the complete one-page PDF: title, body,
  7.3-inch double-panel figure, readable caption and footer are intact.
- Matched every Word body paragraph and the footer to the exported PDF; verified
  the GitHub hyperlink and identical local/public PDF and Markdown files.
- Checked the relative file links and relevant heading anchors in the README,
  proposal, English evidence, design-status note and validation record.
- Confirmed that all 72 tracked scientific source, test, data, artifact and
  dependency files are unchanged relative to `0f07d93`; checked diff whitespace.

No scientific experiments or test suite were rerun for this formatting and
navigation update. The **149 passed / 22 skipped** result below belongs to
`dc4445d`; its date, result and scope have not been refreshed. No fellowship
application was submitted.

---

## September 10, 2026 — earlier content freeze and Figure 1 reproduction

The earlier application content and scientific package were frozen and tested at
[`dc4445d`](https://github.com/jy01294776/apex-decision-resolution/tree/dc4445d1d49c7a8972366f414cc94616c2073f50). Files at that tested checkpoint:
[proposal PDF](https://github.com/jy01294776/apex-decision-resolution/blob/dc4445d1d49c7a8972366f414cc94616c2073f50/docs/fellowship_proposal.pdf) ·
[proposal text](https://github.com/jy01294776/apex-decision-resolution/blob/dc4445d1d49c7a8972366f414cc94616c2073f50/docs/fellowship_proposal.md) ·
[English evidence](https://github.com/jy01294776/apex-decision-resolution/blob/dc4445d1d49c7a8972366f414cc94616c2073f50/docs/fellowship_evidence.md) ·
[README](https://github.com/jy01294776/apex-decision-resolution/blob/dc4445d1d49c7a8972366f414cc94616c2073f50/README.md).
This validation record was added after those checks; application content and
scientific code were not changed by the record update.

The supplied Word body is the final source. Figure 1 was redesigned to fit
7.3 × 1.65 inches with larger labels and a separate readable caption; body text
remains 10 pt. The screenshot footer was restored. One scientific clarification
narrows the claim to the disclosed summaries and describes restoring reference
labels to known task slots; D0 already contains the machine task map. The final
PDF, Word and Markdown preserve the rest of the supplied body. Old proposal files
were subsequently removed from the current repository on September 10.

The public entry now follows current proposal → completed evidence → proposed
professional study → reproduction. Chinese notes and the detailed inventory
retain their existing paths under supplementary navigation. The former candidate,
C intervention and knowledge-transfer study are not core application commitments.
The conditional APEX LP is supplementary.

### Checks performed on the frozen content

The checkout was installed using `uv sync --dev --locked` and its own Python
3.12.12 environment (NumPy 2.5.2, SciPy 1.18.1). Commands below omit optional
receipt-file destinations; those destinations do not change the calculations.

| Command or check | September 10 result | Scope |
|---|---|---|
| `python -m pytest -q -ra` | **149 passed, 22 skipped**, 157.60 s reported | 19 skips need raw RuVerBench and 3 need raw JudgmentBench. No failures. |
| `python -m src.verify_public_results` | Passed, 19.809 s process time | Four run aggregates, specified resolution scenario, 54 historical conditional LP scenarios; excludes Fig. 1B. |
| `python -m src.reproduce_fellowship_figure` | Passed, 0.103 s process time | Four Fig. 1A runs; Fig. 1B input identity, 874 saved witnesses, 50 endpoint rows and five summary rows. No fresh optimization. |
| `python -m src.reproduce_fellowship_figure --recompute` | Passed, 1.299 s process time | Rebuilt all 23 selected disclosure releases and re-solved 874 stratum endpoints; all match original F27. |
| `python -m src.fellowship_pitch_figure --final` | Executed successfully on the prepared public content | Recreates PNG/SVG from verified values. Plotting alone is not an endpoint optimality check. |
| Proposal content and visual review | Passed | One page; all final DOCX body text in PDF; 10 pt body, 9 pt caption, exact footer, retained GitHub link and 7.3-inch figure. |
| Preservation during scientific checks | 89 tracked files unchanged | No result or input was rewritten by verification. |
| Navigation and publication review | Passed | File links, relevant anchors, diff whitespace and explicit distribution scope checked. |

[Machine-readable results](../artifacts/reports/fellowship_validation_20260910.json)
and [test output with every skip reason](../artifacts/reports/fellowship_tests_20260910.txt)
are included. The focused Figure 1 package had separately passed 27 targeted
checks before the complete suite; those are included in, not added to, the
149 passing tests. Local historical proposal-renderer checks also passed 4/4.

Fig. 1B's saved-witness checker establishes feasibility and attainment. Fresh
recomputation also requires the MILP solver's closed objective bounds; it is not
an optimizer-independent proof of global extrema. The public recomputation scope
is the five plotted DR Gemini stages, not all F27 runs or the unplotted fractions.
No paid judge calls, human collection or historical audit Monte Carlo reruns were
performed. These are local checks, not GitHub Actions results.

The application has not been submitted by this update. No original prompts,
benchmark response text, provider usage records, participant files or credentials
were added. The earlier September 8 record follows unchanged in its dates,
numbers and original scope; it does not certify this later revision.

---

## Preserved September 8 record

Reviewed September 8, 2026. At that time, the update replaced the reviewer-facing
proposal with v9 and archived the prior v6. The old proposal files were later
removed from the current repository on September 10. The checks below describe
the September 8 state.

### Scope of the update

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

### Checks actually performed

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

### Distribution boundary

Only selected documentation, the proposal PDF, its diagram and the portable
report are added. Raw benchmark content, prompts, solver outputs, model
justifications, API responses, provider usage records, participant packets,
credentials and user-supplied scholarly PDFs are not uploaded. The reading guide
links to original sources. Historical costs in the report are aggregate research
accounting, not current provider quotations or a live account bill audit.

No fellowship application was submitted by this update. Professional pilot,
precision planning, resource agreement and independent expert validation remain
future work.
