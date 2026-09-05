# What would a benchmark have to publish before its own leaderboard became identified?

> WITHDRAWN AS AN EMPIRICAL DISCLOSURE-BENEFIT ESTIMATE — reviewed 2026-09-05.
> D2 fixes uncertain rates and D3 adds a dependence restriction, not merely observed new fields.
> The 5.18 pp / 68% ladder below is a historical counterfactual calculation, not demonstrated
> value of disclosure. Current assumption-sensitive interpretation: [P0 audit](p0_resolution_analysis.md).

> **Status note (2026-09-03): retain as conditional sensitivity, not realized value.**
> The LP is useful for asking which missing fields can tighten an identified set, but its
> D2 exact-rate and D3 dependence scenarios are counterfactual disclosure regimes rather
> than fields observed in the current public release. It also has no expert-time cost
> model. The application-safe interpretation and minimum release contract are consolidated
> in [`fellowship_evidence_synthesis.md`](fellowship_evidence_synthesis.md).

Generated 2026-09-03. Zero API cost, no new data — this re-solves an LP over published
numbers. Regenerate with `.venv/bin/python -m src.disclosure_value`. Data:
[`disclosure_value.json`](disclosure_value.json). Tests: `tests/test_disclosure_value.py`.

## The question

The [joint feasibility LP](apex_joint_lp.md) established that APEX's released validation
margins leave the Pass@1 correction unidentified in sign for 8 of 8 models and the ordering
unidentified for 6 of 7 adjacent pairs. That says something is missing. It does not say
*which* missing thing matters, and without that it is a complaint rather than a
recommendation.

Each additional disclosure is a constraint the LP can be run with or without, so its value
is what it does to the identified set:

$$\mathrm{VoD}(\text{field}) = \mathrm{width}\big(\mathcal I_\Delta \text{ without it}\big) - \mathrm{width}\big(\mathcal I_\Delta \text{ with it}\big)$$

Three fields, each a concrete line a benchmark could add to a results table:

| field | what it is | who has it already |
|---|---|---|
| **ρ** | the judge's within-task error correlation | anyone with a validation panel; this project measures 0.002–0.066 across four judges |
| **tighter rates** | a larger judge-validation panel, collapsing the Wilson interval on FNR/FPR | APEX-Agents validates on 747 labels, APEX-Accounting on 1,687 |
| **co-occurrence** | whether a task's false negatives and false positives happen together | nobody; the LP can only bound their joint by Fréchet inequalities |

Every field replaces a range with a point inside it, so each step is a subset of the
previous feasible set. Widths must fall and identified decisions must not fall —
`tests/test_disclosure_value.py` pins that, because a disclosure that failed it would be
modelled as something other than a constraint.

## 1. The ladder

Cumulative, at a disclosed ρ of 0.05.

| tier | correction width | sign identified | **gap width** | **ordering identified** |
|---|---:|---:|---:|---:|
| D0 current release | 9.63 pp | 0/8 | 16.08 pp | 1/7 |
| D1 + within-task error correlation | 7.89 pp | 0/8 | 13.37 pp | 1/7 |
| D2 + expanded validation panel | 2.61 pp | **2/8** | 5.31 pp | **3/7** |
| D3 + cross-arm co-occurrence | 2.55 pp | 2/8 | **5.18 pp** | 3/7 |

**A full release contract takes the mean gap interval from 16.08 pp to 5.18 pp — 68%
narrower — and still identifies the ordering for only 3 of 7 adjacent pairs.**

That second half is the important half. Publishing everything a benchmark could reasonably
publish about its judge does **not** identify its own leaderboard. Four of seven adjacent
pairs remain unresolved, and 6 of 8 corrections remain unsigned, under complete disclosure
of the three fields. The residual is not a reporting deficit; it is missing measurement,
and closing it requires task-linked audits rather than better tables.

## 2. Which field to ask for first

Each field added to the current release **alone**, so they can be ranked rather than merely
accumulated:

| field added alone | gap width | **VoD** | share of D0 width | ordering identified |
|---|---:|---:|---:|---:|
| current release | 16.08 pp | — | — | 1/7 |
| + ρ only | 13.37 pp | 2.71 pp | 17% | 1/7 |
| **+ tighter rates only** | **6.47 pp** | **9.62 pp** | **60%** | **3/7** |
| + co-occurrence only | 15.71 pp | 0.37 pp | 2% | 1/7 |

**The single most valuable disclosure is the cheapest and least glamorous one: more
judge-validation labels.** Collapsing the Wilson interval on FNR and FPR is worth 9.62 pp of
the 16.08 pp gap width — more than three times the correlation parameter and 26× the
cross-arm dependence — and on its own it moves ordering from 1/7 to 3/7, matching what full
disclosure achieves.

This is a mildly deflating result for the rest of this project, and it should be said
plainly. The dependence structure that §2b and §3 of the historical evidence master (not distributed)
spend most of their effort on is real, is unpublished, and is worth 17% of the identified
set. The panel size, which every benchmark already knows how to expand, is worth 60%.

Two qualifications keep that from being the whole story. First, the panel-size lever
saturates: at D2 the rates are pinned to a *point*, which is the limit of that lever, and
4 of 7 pairs are still unresolved. Second, ρ's contribution is not substitutable — D2 with
ρ still free (6.47 pp) against D2 with ρ disclosed (5.31 pp) is an 18% further reduction
that no amount of extra validation labels supplies.

## 3. Robustness to the disclosed ρ

The ladder above fixes ρ at 0.05. The disclosed value would be whatever the benchmark
measured; across the range this project observed:

| disclosed ρ | D1 gap | D2 gap | D3 gap | D3 ordering |
|---:|---:|---:|---:|---:|
| 0.000 | 16.08 pp | 6.47 pp | 6.38 pp | 3/7 |
| 0.035 | 14.10 pp | 5.60 pp | 5.49 pp | 3/7 |
| 0.050 | 13.37 pp | 5.31 pp | 5.18 pp | 3/7 |
| 0.070 | 12.52 pp | 4.97 pp | 4.82 pp | 3/7 |

**The conclusion does not depend on what ρ turns out to be**: 3 of 7 orderings at every
value. Disclosing a *larger* ρ helps more, because the grid's widest case is attained at
ρ = 0 — a judge whose errors cluster produces a more concentrated Pass@1 distribution than
one whose errors are independent, so knowing the clustering is worth more when there is
more of it.

## 4. The release contract this supports

Ranked by measured value, not by how interesting the quantity is:

1. **Report the judge-validation panel size and per-class counts**, not just accuracy. This
   is the 60% lever and it is already collected.
2. **Report the within-task error correlation** of the judge on that panel. One number,
   17% of the identified set, currently published by nobody.
3. **Report criterion-level co-occurrence** of the two error types within a task. 2%; worth
   asking for because it is nearly free, not because it decides anything.
4. **None of the above is sufficient.** Under all three, 4 of 7 adjacent pairs and 6 of 8
   correction signs remain unidentified. A probability sample of task-linked expert audits
   is required, which is the measurement this reporting contract cannot substitute for.

## 5. Boundaries

- **This is an LP relaxation, not an identification theorem.** The beta-binomial within-arm
  model, the ρ support, and the Wilson rate ranges are assumptions. Bounds are sharp *for
  the declared relaxation and scenario grid*.
- The three fields are the levers this LP exposes. Other disclosures — the full
  criteria-count histogram, category-conditioned error rates, per-task validation outcomes
  — would need new constraints and are not measured here. Task-linked outcomes in particular
  are likely to dominate all three, which is exactly why §1's residual matters.
- No contact with APEX data. Every number is derived from published margins.
- **No rank reversal is claimed.** These are statements about what the released evidence
  identifies, not about any published ordering being wrong.
