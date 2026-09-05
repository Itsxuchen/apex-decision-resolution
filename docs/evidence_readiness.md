# Evidence status and design boundary

Reviewed September 5, 2026. This release supports a bounded public-data measurement audit
and a prospective research proposal. It is not evidence of expert-hour savings at Mercor,
an APEX rank reversal, or a completed peer-reviewed paper.

## What is independently recomputed

`uv run verify-apex-resolution` recalculates the four RuVerBench populations from the
prompt-free 4,916-row prediction table, executes the exact illustrative resolution curve,
and re-solves the 54-scenario conditional APEX LP. The resolution calculation is no longer
just a comparison between saved JSON and constants. `uv sync --dev --locked` supplies the
tested dependency versions; no API credentials are required.

At N=480, paired discordance=10%, and practical margin=1pp, the conservative exact interval
requires gaps of 7.9167, 5.8333, and 4.1667pp at audit fractions 40%, 60%, and 80% to reach
80% correct resolution. A 5pp gap at 40% has probability 0.1786496. These are design
calculations, not empirical APEX discordance or the power of the proposed 80-task core.

## Reference and cost scope

The primary three-person majority defines the observed-panel reference. One fixed output
per arm/task gives a trinary paired contrast. Exact SRS coverage conditions on those
outputs and labels. It does not automatically apply to repeated-run averages, Mean Criteria,
or fresh expert panels; the wrong-decision bound is unconditional over audit samples,
not conditional on obtaining a resolved decision.

The proposed core uses 20 calibration tasks with two to three models, 80 fully labeled
heldout paired tasks, and 20 probability-sampled paired tasks with a second independent
panel (five calibration and fifteen heldout). At a planning mean k=4.06, this is about
2,923–3,167 criterion ratings before QC/rework. Full-board primary labeling alone would
need about 11,693 ratings. The 80-task reference evaluates protocol behavior on that fixed
population; it does not certify the entire 480-task leaderboard.

Repeat subsets estimate task-level panel mismatch and mean paired-contribution changes.
A full-board panel-flip distribution also depends on cross-task expert dependence and
requires additional replication or explicit modeling. Six experts in a balanced pool are
not a guarantee of precise variance components.

Coverage-matched interval-width gains are statistical efficiency, not necessarily economic
savings. Measured expert minutes at matched decision quality are required for the latter.
The public acquisition tests did not establish a stable gain at two adjacent budgets.

## Current and historical reports

- Current: `project_technical_report`, `fellowship_evidence_synthesis`, `p0_resolution_analysis`,
  `decision_resolution_closure`, `judgmentbench_paired_suitability`, and conditional `apex_joint_lp`.
- Partly superseded: raw `aggregation_sensitivity` distortions remain useful; its early pooled
  correction does not match the task-uniform estimand.
- Historical: `audit_design` is superseded by the later coverage-matched screen;
  `disclosure_value` is a conditional assumption exercise, not a measured 68% disclosure benefit.

The manuscript contribution is an aggregation/reporting audit grounded in classical
Fréchet bounds, not a new general PPI estimator. Recent adjacent work includes
[Ao et al.](https://arxiv.org/abs/2601.21471), [Chen et al.](https://arxiv.org/abs/2601.05420),
[Gao et al.](https://arxiv.org/abs/2608.26638), and [Zouhar et al.](https://arxiv.org/abs/2608.03437).
Paired active allocation and prediction-powered evaluation are existing techniques to
adapt and validate, not claim as newly invented here.

Internal discussion sections are excluded from the distributed narrative reports.
Full historical experiment regeneration may require separately obtained upstream raw
data; skipped tests make that boundary explicit. This release does not download raw data
or invoke paid model providers.
