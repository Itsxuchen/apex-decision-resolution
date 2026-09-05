# Reliable Model Comparisons for APEX

This is the public reproducibility artifact for Xu Chen's task-aligned
expert-audit research proposal. It asks a narrower question than whether an
LLM judge is accurate on individual criteria: at a fixed expert budget, which
whole-task model gaps can be declared directionally better, practically
equivalent, or unresolved?

## What this release establishes

- Four complete RuVerBench judge-by-domain populations contain 4,916 binary
  criterion judgments. Depending on judge and domain, 3.52% to 19.52% of tasks
  change their all-criteria-met verdict relative to the released reference.
- On DeepResearch, Gemini 3.1 Pro Preview reaches 93.1% category-macro balanced
  accuracy while increasing task Pass@1 by 2.11 percentage points. This is not
  an estimate of APEX bias; it demonstrates that high criterion accuracy alone
  does not certify a task-level decision margin.
- Under an explicitly illustrative finite-population design with N=480,
  pair-discordance q=10%, and a 1-point practical margin, auditing 40%, 60%, and
  80% of paired tasks requires gaps of approximately 7.9, 5.8, and 4.2 points
  for 80% correct resolution. At 40%, a 5-point gap resolves only 18% of the
  time. These values are not APEX estimates; pair-specific discordance must be
  measured before fixing a budget.

## Reproduce the headline checks

Using `uv`:

```bash
uv sync --dev --locked
uv run verify-apex-resolution
uv run pytest -q
```

Or with an existing Python environment containing NumPy, SciPy, Matplotlib,
and pytest:

```bash
python -m src.verify_public_results
pytest -q
```

The verifier recomputes the criterion counts, task-level disagreement,
Mean-Criteria and Pass@1 distortions, category-macro balanced accuracy, and the
resolution-curve probabilities by executing the exact calculation, and the conditional
APEX LP's six-of-seven result by re-solving its 54 scenarios. It exits nonzero if these
claims drift. It does not recompute the raw-data-dependent retrospective acquisition
experiments. The previous version only checked saved resolution JSON values; this
release corrects that reproducibility limitation.

The lockfile was tested in a fresh Python 3.12 environment. Some full-research tests
skip because mixed-license upstream raw data are intentionally absent. API runners,
private experiment directories, and a command that regenerates every historical report
are not part of this release. See [evidence status and design boundary](docs/evidence_readiness.md).

## Repository map

- `src/`: statistical implementation for aggregation sensitivity, APEX
  partial-identification LPs, paired finite-population inference, audit-design
  comparisons, and decision-resolution curves.
- `tests/`: unit and exhaustive small-population coverage tests.
- `data/derived/judge_predictions.csv`: 4,916 prompt-free, justification-free
  derived predictions used for the public-data headline checks.
- `artifacts/reports/`: machine-readable and narrative outputs.
- `artifacts/figures/`: final evidence and methods figures.
- `docs/fellowship_proposal.md`: proposal narrative associated with the
  artifact.
- [One-page proposal PDF](docs/fellowship_proposal.pdf), rendered from that Markdown
  and checked paragraph-by-paragraph against its source.

## Evidence and license boundary

The released RuVerBench labels are treated as a fixed public reference, not as
metaphysical truth and not as evidence that experts never disagree. The APEX
analysis is a partial-identification exercise over published aggregate fields;
it does not claim an APEX rank reversal. Expert-panel replication and cost
measurement require newly collected expert data and are proposed work. Mercor has relevant
infrastructure, but the public experiments have not established Mercor-specific savings.

The proposed core has 20 calibration tasks, 80 fully primary-labeled heldout paired tasks,
and 20 paired tasks with an independent repeat panel: approximately 2,923–3,167 individual
criterion ratings at a planning mean of 4.06 criteria/task, before quality control and rework.
It validates the protocol on the 80-task population, not the full 480-task leaderboard.
The exact trinary interval conditions on one fixed binary outcome per arm/task and the
observed expert reference. A repeat subset measures task instability; full-board panel-flip
probabilities need additional dependence assumptions or replication.

Code is MIT licensed. `data/derived/` and RuVerBench-created analysis artifacts
are CC BY-NC 4.0. Raw benchmark content, prompts, model justifications, raw API
responses, provider usage records, credentials, and internal work notes are not
included. See `DATA_LICENSE.md` and `THIRD_PARTY_NOTICES.md`.
