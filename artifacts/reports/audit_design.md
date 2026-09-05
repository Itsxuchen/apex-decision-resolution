# Frozen policy, held-out evaluation, full baseline stack

> Reviewed 2026-09-05: still superseded for application claims. The later
> [coverage-matched P0 comparison](p0_resolution_analysis.md) is canonical; no stable adjacent-budget gain survives.

> **Status note (2026-09-03): superseded for proposal claims.** This version used one
> train/evaluation split, an acquisition score whose error-direction mapping was not a
> valid posterior task-error risk, and variance formulas that did not consistently match
> the finite-population whole-task design. Use
> [`fellowship_evidence_synthesis.md`](fellowship_evidence_synthesis.md) and
> [`fellowship_evidence_synthesis.json`](fellowship_evidence_synthesis.json). The
> replacement uses 20 disjoint calibration/evaluation splits, direct smoothed task-error
> cells, exact fixed-budget allocation or positive HT inclusion probabilities, and
> cluster-aware coverage uncertainty. No method clears the full gate at two adjacent
> budgets in the corrected screen.

Generated 2026-09-03. Zero API cost. Regenerate with
`.venv/bin/python -m src.audit_design --n-rep 4000`. Data:
[`audit_design.json`](audit_design.json). Tests: `tests/test_audit_design.py` (13).

## What changed and why

The earlier acquisition experiment (`acquisition_policy.md` (historical local-workspace experiment))
fitted the judge's error rates on the same released-gold population it then scored on. Its
own docstring said so. That established feasibility and nothing more: a policy tuned on the
data it is graded on can look efficient without being able to repeat it on data it has not
seen.

    calibration split (45%)  ->  fit FNR, FPR, rho, doubt model, strata, allocation  ->  FREEZE
    evaluation split  (55%)  ->  repeated probability sampling; never touched before the freeze

Six designs, priced on one axis (expected audited tasks), scored on one estimand (the
evaluation split's reference pass rate under task resampling — the quantity APEX's
task-level bootstrap already targets).

| design | what it is | why it is in the stack |
|---|---|---|
| `judge_only` | judge's rate, task-level interval, **zero spend** | exactly what APEX publishes |
| `human_srs` | audit *B* at random, ignore the judge | if a method cannot beat this, the judge adds nothing |
| `task_ppi` | audit *B* at random, then PPI | the obvious correct method; the first thing a reviewer asks about |
| `strat_ppi` | StratPPI on frozen doubt strata, frozen Neyman allocation | the strongest published alternative |
| `doubt_ipw` | Poisson sampling on frozen doubt-proportional π, Horvitz–Thompson | **the candidate** |
| `full_audit` | audit everything | the variance floor; fixes the ceiling `capture` measures against |

$$\text{capture} = \frac{W(\texttt{human\_srs}) - W(\text{method})}{W(\texttt{human\_srs}) - W(\texttt{full\_audit})}$$

0 means the judge bought nothing; 1 means the oracle's precision at a fraction of its cost.
**Capture is only readable off a row that covers.** Rows with coverage < 0.90 are
parenthesised in the tool output and excluded from every claim below.

## 1. The result that matters most has nothing to do with the methods

`judge_only` is APEX's published practice: report the judge's number with a task-level
bootstrap interval. On held-out data:

| run | judge bias on eval split | interval width | **coverage** |
|---|---:|---:|---:|
| DR Gemini 3.1 Pro | +0.64 pp | 9.84 pp | **1.000** |
| DR Qwen-plus | +7.69 pp | 12.00 pp | **0.000** |
| AC Qwen-plus | +10.34 pp | 16.73 pp | **0.000** |
| AC DeepSeek v4-pro | −2.59 pp | 17.81 pp | **1.000** |

**For two of four judges the published interval never contains the truth. For the other two
it always does.** Not sometimes — never and always. The interval is the right width for the
question it asks (which tasks did we draw); it is silent on the question that decides
coverage (is the judge's number right for these tasks).

Nothing in the published criterion-level validation separates the two regimes. AC
DeepSeek and AC Qwen graded the *identical* 843 criteria; one lands at coverage 1.000 and
the other at 0.000. This is the [aggregation-sensitivity](aggregation_sensitivity.md)
finding arriving as a decision error rather than as a bias estimate.

## 2. The candidate policy loses

Best **valid** design at each budget:

| run | 5% | 10% | 20% | 40% |
|---|---|---|---|---|
| DR Gemini 3.1 Pro | `doubt_ipw` 0.76 | `strat_ppi` 0.77 | `strat_ppi` 0.88 | `strat_ppi` **1.00** |
| DR Qwen-plus | *none valid* | `doubt_ipw` 0.38 | `strat_ppi` 0.53 | `strat_ppi` 0.88 |
| AC Qwen-plus | *none valid* | `strat_ppi` 0.15 | `strat_ppi` 0.27 | `strat_ppi` 0.30 |
| AC DeepSeek v4-pro | `strat_ppi` 0.22 | `strat_ppi` 0.20 | `strat_ppi` 0.26 | `strat_ppi` 0.31 |

**StratPPI wins 14 of 16 cells.** The Horvitz–Thompson policy this project built wins twice,
both at the smallest budgets on DeepResearch, and on AgenticCoding its capture is
**negative at every budget** (−0.06 to −0.31): it is worse than auditing at random.

The retrospective experiment reported 63–67% narrower intervals for the targeted policy.
Under a frozen policy on held-out tasks that advantage is mostly gone, and where it
survives it is smaller than StratPPI's. **The earlier number was an artefact of calibrating
and evaluating on the same population, which is what this design was built to detect.**

The right reading is not that targeting fails. It is that **the contribution is the
stratification variable, not the estimator.** Verdict doubt — derived from the conjunctive
propagation model, computable from judge-visible quantities alone — is a good thing to
stratify on. Once you have it, a standard stratified estimator extracts more from it than a
bespoke inverse-probability scheme, because continuous π weights add variance that discrete
strata do not.

## 3. Why AgenticCoding is hard, and it is not the judge

Capture on AgenticCoding tops out at 0.31 for every method, against 1.00 on DeepResearch.
The reference pass rate is 57.8% there against 10.3% on DeepResearch — near the maximum of
$p(1-p)$. Most of the interval is irreducible task-sampling variance that no audit policy
touches, so the fraction any design can capture is small. The same policy machinery meets a
different variance budget, not a different judge.

This is the domain-transfer failure the earlier report flagged, now with a mechanism.

## 4. Plain PPI can be worse than ignoring the judge

`task_ppi` capture on DR Qwen-plus: **+0.13, +0.04, −0.01, −0.04**. On AC Qwen-plus:
**−0.07, +0.01, +0.05, +0.10**. At a judge FPR of 23.7% and 50.8% the residual carries more
variance than the reference labels alone, so prediction-powered inference on a bad judge is
*worse than not using it*. This is a known property of PPI and it shows cleanly here.

It is also the answer to "why not just use task-level PPI?" — you can, and you should
measure whether it helps, because on two of these four judges it does not.

## 5. Where all of this breaks: small budgets

At 5% of the evaluation split — 6 to 8 audited tasks — coverage collapses for the
PPI-family estimators: 0.398 to 0.716 across `task_ppi` and `strat_ppi` on the two
Qwen-plus runs, where no design is valid at all. The asymptotic normal interval is
not usable at these counts.

That is a limitation of the *interval*, not the estimator, and it is the single most
consequential open item: audit budgets in practice will be small. A finite-sample-valid
construction (finite-population bootstrap, randomisation inference, or an anytime-valid
confidence sequence) is required before any of this is deployable at realistic budgets.
`human_srs` with a Wilson interval covers at 0.916–0.966 at the same budgets, so the
baseline degrades gracefully where the judge-assisted estimators do not.

## 6. What this licenses

**Licensed.** On held-out tasks with a frozen policy: the published judge-only interval
covers for two judges and never covers for two others; verdict-doubt stratification is
worth 0.15–1.00 of the achievable precision gain at valid coverage; the targeted-IPW
advantage reported earlier does not survive the freeze; plain PPI is not always an
improvement over ignoring the judge.

**Not licensed.** That StratPPI is the right answer in general — four judges, two domains,
one split. That any of this transfers to a *pairwise* estimand: the estimand here is one
population's pass rate, because RuVerBench provides judge-versus-gold and not model A
versus model B. That the reference is truth — it is RuVerBench's released gold, not an
expert panel, so every "coverage" above is coverage of that gold.

**One split.** The calibration/evaluation partition is a single random draw at seed
20260903. Repeating over splits would separate policy quality from split luck and has not
been done.
