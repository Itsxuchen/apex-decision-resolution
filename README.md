# Decision Resolution and Principled Abstention in APEX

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
uv sync --dev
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
resolution-curve values cited above. It exits nonzero if any published claim
drifts from the released data.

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

## Evidence and license boundary

The released RuVerBench labels are treated as a fixed public reference, not as
metaphysical truth and not as evidence that experts never disagree. The APEX
analysis is a partial-identification exercise over published aggregate fields;
it does not claim an APEX rank reversal. Expert-panel replication and cost
measurement require Mercor-only data and are proposed work.

Code is MIT licensed. `data/derived/` and RuVerBench-created analysis artifacts
are CC BY-NC 4.0. Raw benchmark content, prompts, model justifications, raw API
responses, provider usage records, credentials, and internal work notes are not
included. See `DATA_LICENSE.md` and `THIRD_PARTY_NOTICES.md`.

