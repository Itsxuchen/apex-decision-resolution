"""Audit whether JudgmentBench can validate the proposed paired APEX estimand.

JudgmentBench has same-task expert and LLM rubric scores for three constructed
quality levels.  That makes it useful for checking paired-gap algebra and task-cluster
uncertainty.  It does not contain two named solver-model arms or a three-expert panel
for every identical output pair, so this module deliberately reports a suitability
boundary instead of relabelling the data as an APEX validation.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


RAW = Path("data/raw/judgmentbench")
FILES = {
    "human": RAW / "human_annotations_rubric.csv",
    "gpt_5_4": RAW / "gpt_5_4_annotations_rubric.csv",
    "gpt_5_4_mini": RAW / "gpt_5_4_mini_annotations_rubric.csv",
}
ITEM_FILES = {
    "human": RAW / "human_rubric_item_scores.csv",
    "gpt_5_4": RAW / "gpt_5_4_rubric_item_scores.csv",
    "gpt_5_4_mini": RAW / "gpt_5_4_mini_rubric_item_scores.csv",
}
RUBRIC_FILE = RAW / "rubric_items.csv"
QUALITY_LEVELS = ("intermediate", "good", "excellent")
ALIGNMENT_FIELDS = (
    "annotation_order",
    "task_id",
    "task_slot_order",
    "method_step_order",
    "output_id",
    "output_quality_level",
    "output_quality_level_order",
    "rubric_max_points",
)


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_aligned_blocks(
    files: dict[str, Path] = FILES,
    item_files: dict[str, Path] = ITEM_FILES,
    rubric_file: Path = RUBRIC_FILE,
) -> list[dict]:
    tables = {name: _read(path) for name, path in files.items()}
    lengths = {name: len(rows) for name, rows in tables.items()}
    if len(set(lengths.values())) != 1:
        raise ValueError(f"annotation tables have different lengths: {lengths}")

    human = tables["human"]
    for judge in ("gpt_5_4", "gpt_5_4_mini"):
        for index, (left, right) in enumerate(zip(human, tables[judge])):
            mismatch = [field for field in ALIGNMENT_FIELDS if left[field] != right[field]]
            if left["annotator_id"] != right["corresponding_annotator_id"]:
                mismatch.append("annotator_id")
            if mismatch:
                raise ValueError(
                    f"{judge} row {index} is not aligned on {sorted(set(mismatch))}"
                )

    rubric_rows = _read(rubric_file)
    rubric_by_task: dict[str, list[dict[str, str]]] = defaultdict(list)
    rubric_lookup = {}
    for row in rubric_rows:
        rubric_by_task[row["task_id"]].append(row)
        rubric_lookup[row["rubric_item_id"]] = row
    for task_id in rubric_by_task:
        rubric_by_task[task_id].sort(key=lambda row: int(row["item_order"]))

    item_tables = {name: _read(path) for name, path in item_files.items()}
    items_by_annotation: dict[str, dict[str, list[dict[str, str]]]] = {}
    for source, rows in item_tables.items():
        grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in rows:
            grouped[row["annotation_id"]].append(row)
        for annotation_id in grouped:
            grouped[annotation_id].sort(key=lambda row: int(row["score_order"]))
        items_by_annotation[source] = grouped

    blocks: dict[tuple[str, str, str], dict] = {}
    for index, human_row in enumerate(human):
        key = (
            human_row["annotator_id"],
            human_row["task_id"],
            human_row["task_slot_order"],
        )
        block = blocks.setdefault(
            key,
            {
                "block_id": "/".join(key),
                "annotator_id": key[0],
                "task_id": key[1],
                "task_slot_order": key[2],
                "scores": defaultdict(dict),
            },
        )
        quality = human_row["output_quality_level"]
        for source, row in (
            ("human", human_row),
            ("gpt_5_4", tables["gpt_5_4"][index]),
            ("gpt_5_4_mini", tables["gpt_5_4_mini"][index]),
        ):
            points = float(row["rubric_total_points"])
            maximum = float(row["rubric_max_points"])
            if maximum <= 0:
                raise ValueError("rubric_max_points must be positive")
            item_rows = items_by_annotation[source].get(row["annotation_id"], [])
            expected = rubric_by_task[row["task_id"]]
            if [item["rubric_item_id"] for item in item_rows] != [
                item["rubric_item_id"] for item in expected
            ]:
                raise ValueError(
                    f"{source} item scores do not align for annotation {row['annotation_id']}"
                )
            item_met = []
            for item_score in item_rows:
                rubric = rubric_lookup[item_score["rubric_item_id"]]
                raw = float(item_score["raw_value"])
                awarded = float(item_score["awarded_points"])
                if rubric["scoring_mode"] == "binary":
                    met = awarded >= float(rubric["max_score"]) - 1e-12
                elif rubric["scoring_mode"] == "occurrence_count":
                    met = raw == 0.0
                else:
                    raise ValueError(f"unknown scoring mode: {rubric['scoring_mode']}")
                item_met.append(float(met))
            pass_all_items = float(all(item_met))
            pass_from_total = float(points >= maximum - 1e-12)
            if pass_all_items != pass_from_total:
                raise ValueError(
                    f"strict item conjunction disagrees with rubric total for {row['annotation_id']}"
                )
            block["scores"][source][quality] = {
                "normalized": points / maximum,
                "mean_criteria": float(np.mean(item_met)),
                "pass_all": pass_all_items,
                "n_items": len(item_met),
                "output_id": row["output_id"],
            }

    output: list[dict] = []
    for block in blocks.values():
        for source in FILES:
            if set(block["scores"][source]) != set(QUALITY_LEVELS):
                raise ValueError(f"incomplete quality triplet: {block['block_id']} {source}")
        row = {key: value for key, value in block.items() if key != "scores"}
        for source in FILES:
            scores = block["scores"][source]
            row[f"{source}_excellent_pass"] = scores["excellent"]["pass_all"]
            row[f"{source}_good_pass"] = scores["good"]["pass_all"]
            row[f"{source}_pass_gap"] = (
                scores["excellent"]["pass_all"] - scores["good"]["pass_all"]
            )
            row[f"{source}_score_gap"] = (
                scores["excellent"]["normalized"] - scores["good"]["normalized"]
            )
            row[f"{source}_excellent_mean_criteria"] = scores["excellent"][
                "mean_criteria"
            ]
            row[f"{source}_good_mean_criteria"] = scores["good"]["mean_criteria"]
            row[f"{source}_mean_criteria_gap"] = (
                scores["excellent"]["mean_criteria"]
                - scores["good"]["mean_criteria"]
            )
            row[f"{source}_rubric_items"] = scores["excellent"]["n_items"]
        output.append(row)
    return sorted(output, key=lambda row: row["block_id"])


def _task_means(blocks: list[dict], field: str) -> tuple[list[str], np.ndarray]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for row in blocks:
        grouped[row["task_id"]].append(float(row[field]))
    tasks = sorted(grouped)
    return tasks, np.asarray([np.mean(grouped[task]) for task in tasks], dtype=float)


def _cluster_bootstrap_interval(
    values: np.ndarray, seed: int = 20260903, repetitions: int = 20_000
) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    means = rng.choice(values, size=(repetitions, len(values)), replace=True).mean(axis=1)
    return tuple(float(value) for value in np.quantile(means, [0.025, 0.975]))


def _block_weighted_cluster_bootstrap(
    blocks: list[dict], field: str, seed: int, repetitions: int = 20_000
) -> tuple[float, float]:
    grouped: dict[str, np.ndarray] = {}
    for task in sorted({row["task_id"] for row in blocks}):
        grouped[task] = np.asarray(
            [float(row[field]) for row in blocks if row["task_id"] == task], dtype=float
        )
    tasks = list(grouped)
    rng = np.random.default_rng(seed)
    draws = np.empty(repetitions, dtype=float)
    for repetition in range(repetitions):
        chosen = rng.integers(0, len(tasks), size=len(tasks))
        values = np.concatenate([grouped[tasks[index]] for index in chosen])
        draws[repetition] = values.mean()
    return tuple(float(value) for value in np.quantile(draws, [0.025, 0.975]))


def _cluster_se(blocks: list[dict], field: str) -> float:
    """One-way task-cluster sandwich SE for a block-weighted intercept."""
    values = np.asarray([float(row[field]) for row in blocks], dtype=float)
    mean = float(values.mean())
    tasks = sorted({row["task_id"] for row in blocks})
    cluster_sums = np.asarray(
        [
            sum(float(row[field]) - mean for row in blocks if row["task_id"] == task)
            for task in tasks
        ],
        dtype=float,
    )
    variance = len(tasks) / (len(tasks) - 1) * float(np.sum(cluster_sums**2)) / len(values) ** 2
    return float(np.sqrt(max(variance, 0.0)))


def analyze(blocks: list[dict]) -> dict:
    tasks = sorted({row["task_id"] for row in blocks})
    methods: dict[str, dict] = {}
    for source in FILES:
        _, pass_gap = _task_means(blocks, f"{source}_pass_gap")
        _, score_gap = _task_means(blocks, f"{source}_score_gap")
        _, mean_criteria_gap = _task_means(blocks, f"{source}_mean_criteria_gap")
        pass_ci = _cluster_bootstrap_interval(pass_gap)
        score_ci = _cluster_bootstrap_interval(score_gap, seed=20260904)
        mean_criteria_ci = _cluster_bootstrap_interval(
            mean_criteria_gap, seed=20260905
        )
        block_pass = np.asarray([row[f"{source}_pass_gap"] for row in blocks])
        block_mc = np.asarray([row[f"{source}_mean_criteria_gap"] for row in blocks])
        methods[source] = {
            "task_uniform_pass_gap_pp": 100.0 * float(pass_gap.mean()),
            "task_cluster_bootstrap95_pass_gap_pp": [100.0 * x for x in pass_ci],
            "task_uniform_normalized_score_gap_pp": 100.0 * float(score_gap.mean()),
            "task_cluster_bootstrap95_score_gap_pp": [100.0 * x for x in score_ci],
            "task_uniform_mean_criteria_gap_pp": 100.0 * float(mean_criteria_gap.mean()),
            "task_cluster_bootstrap95_mean_criteria_gap_pp": [
                100.0 * x for x in mean_criteria_ci
            ],
            "block_weighted_pass_gap_pp": 100.0 * float(block_pass.mean()),
            "block_cluster_bootstrap95_pass_gap_pp": [
                100.0 * x
                for x in _block_weighted_cluster_bootstrap(
                    blocks, f"{source}_pass_gap", seed=20260906
                )
            ],
            "block_weighted_mean_criteria_gap_pp": 100.0 * float(block_mc.mean()),
            "block_cluster_bootstrap95_mean_criteria_gap_pp": [
                100.0 * x
                for x in _block_weighted_cluster_bootstrap(
                    blocks, f"{source}_mean_criteria_gap", seed=20260907
                )
            ],
            "block_pass_gap_counts": {
                str(value): int(sum(row[f"{source}_pass_gap"] == value for row in blocks))
                for value in (-1.0, 0.0, 1.0)
            },
        }

    _, human_a = _task_means(blocks, "human_excellent_pass")
    _, human_b = _task_means(blocks, "human_good_pass")
    paired_contribution = human_a - human_b
    paired_se = float(paired_contribution.std(ddof=1) / np.sqrt(len(tasks)))
    unpaired_se = float(
        np.sqrt((human_a.var(ddof=1) + human_b.var(ddof=1)) / len(tasks))
    )
    covariance = float(np.cov(human_a, human_b, ddof=1)[0, 1])

    human_a_block = np.asarray([row["human_excellent_pass"] for row in blocks])
    human_b_block = np.asarray([row["human_good_pass"] for row in blocks])
    block_paired_se = _cluster_se(blocks, "human_pass_gap")
    block_unpaired_se = float(
        np.sqrt(
            _cluster_se(blocks, "human_excellent_pass") ** 2
            + _cluster_se(blocks, "human_good_pass") ** 2
        )
    )
    block_counts = np.asarray(
        [sum(row["task_id"] == task for row in blocks) for task in tasks], dtype=float
    )

    proxy_diagnostics = {}
    _, human_gap = _task_means(blocks, "human_pass_gap")
    for source in ("gpt_5_4", "gpt_5_4_mini"):
        _, proxy_gap = _task_means(blocks, f"{source}_pass_gap")
        proxy_diagnostics[source] = {
            "task_gap_bias_pp": 100.0 * float((proxy_gap - human_gap).mean()),
            "task_gap_rmse_pp": 100.0 * float(np.sqrt(np.mean((proxy_gap - human_gap) ** 2))),
            "task_gap_correlation": float(np.corrcoef(proxy_gap, human_gap)[0, 1]),
        }

    return {
        "scope": {
            "aligned_annotations_per_source": len(blocks) * 3,
            "complete_expert_task_blocks": len(blocks),
            "tasks": len(tasks),
            "human_annotators": len({row["annotator_id"] for row in blocks}),
            "arms": "constructed excellent versus good quality levels",
            "audit_unit_in_this_check": "completed expert-task block",
        },
        "paired_gap": methods,
        "paired_design": {
            "human_task_arm_covariance": covariance,
            "paired_standard_error_pp": 100.0 * paired_se,
            "unpaired_independence_standard_error_pp": 100.0 * unpaired_se,
            "paired_to_unpaired_se_ratio": paired_se / unpaired_se,
            "block_weighted": {
                "human_arm_covariance_naive": float(
                    np.cov(human_a_block, human_b_block, ddof=1)[0, 1]
                ),
                "paired_task_cluster_standard_error_pp": 100.0 * block_paired_se,
                "unpaired_same_grain_task_cluster_standard_error_pp": 100.0
                * block_unpaired_se,
                "paired_to_unpaired_se_ratio": block_paired_se / block_unpaired_se,
            },
            "blocks_per_task": {
                "minimum": int(block_counts.min()),
                "median": float(np.median(block_counts)),
                "maximum": int(block_counts.max()),
                "coefficient_of_variation": float(
                    block_counts.std(ddof=1) / block_counts.mean()
                ),
            },
        },
        "aggregation_contrast": {
            "mean_criteria_definition": (
                "Unweighted item attainment: binary item earns full credit; occurrence-count "
                "penalty item has zero occurrences. This is JudgmentBench-specific and is not "
                "the weighted rubric total."
            ),
            "strict_conjunction_definition": "Every rubric item is attained within an annotation",
            "task_uniform_primary": True,
        },
        "proxy_diagnostics": proxy_diagnostics,
        "suitability": {
            "same_task_arms": True,
            "same_rubric_scale": True,
            "expert_labels": True,
            "named_solver_model_arms": False,
            "three_experts_per_identical_output_pair": False,
            "qualifies_as_apex_paired_model_gap_validation": False,
            "safe_use": (
                "external stress test for paired-gap algebra, aggregation resolution, "
                "and task-cluster uncertainty"
            ),
            "unsafe_use": (
                "evidence that an audit allocator saves expert cost on an APEX model ranking"
            ),
        },
        "source_urls": [
            "https://huggingface.co/datasets/judgmentbench/JudgmentBench",
            "https://arxiv.org/abs/2605.25240",
        ],
        "raw_files": {
            name: {"path": str(path), "sha256": _sha256(path)}
            for name, path in {**FILES, **{f"{key}_items": value for key, value in ITEM_FILES.items()}, "rubric_items": RUBRIC_FILE}.items()
        },
    }


def plot_result(result: dict, blocks: list[dict], path: Path) -> None:
    human = result["paired_gap"]["human"]
    metric_labels = ["Mean item attainment", "Strict conjunction"]
    means = [
        human["task_uniform_mean_criteria_gap_pp"],
        human["task_uniform_pass_gap_pp"],
    ]
    cis = [
        human["task_cluster_bootstrap95_mean_criteria_gap_pp"],
        human["task_cluster_bootstrap95_pass_gap_pp"],
    ]
    lower = [mean - ci[0] for mean, ci in zip(means, cis)]
    upper = [ci[1] - mean for mean, ci in zip(means, cis)]
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.8))
    y = np.arange(2)
    axes[0].errorbar(means, y, xerr=np.asarray([lower, upper]), fmt="o", capsize=4)
    axes[0].axvline(0, color="#64748B", linewidth=1)
    axes[0].set_yticks(y, metric_labels)
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Excellent − good gap (percentage points)")
    axes[0].set_title("Aggregation changes the paired decision")

    design = result["paired_design"]
    paired = [
        design["paired_standard_error_pp"],
        design["block_weighted"]["paired_task_cluster_standard_error_pp"],
    ]
    unpaired = [
        design["unpaired_independence_standard_error_pp"],
        design["block_weighted"]["unpaired_same_grain_task_cluster_standard_error_pp"],
    ]
    x = np.arange(2)
    width = 0.34
    axes[1].bar(x - width / 2, paired, width, label="Paired", color="#2563EB")
    axes[1].bar(x + width / 2, unpaired, width, label="Covariance removed", color="#CBD5E1")
    axes[1].set_xticks(x, ["Task-uniform", "Block-weighted"])
    axes[1].set_ylabel("Standard error (percentage points)")
    axes[1].set_title("Pairing helps at either fixed weighting grain")
    axes[1].legend(frameon=False)
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=0.18)
    fig.suptitle("JudgmentBench: aggregation and weighting are separate design choices")
    fig.text(
        0.01,
        -0.01,
        "Human annotations; 30 legal tasks and 513 complete expert-task blocks. Task-cluster bootstrap intervals on the left.",
        fontsize=9,
        color="#475569",
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def write_report(result: dict, path: Path) -> None:
    lines = [
        "# JudgmentBench paired-gap suitability check",
        "",
        "## Bottom line",
        "",
        "JudgmentBench supplies genuinely aligned expert and LLM rubric scores on the same "
        "legal tasks, so it can test paired-gap algebra and task-cluster uncertainty. It does "
        "not supply named solver-model arms or three experts for every identical output pair. "
        "It is therefore an external stress test, not empirical validation of the proposed "
        "APEX paired-model audit policy.",
        "",
        "![Paired-gap suitability](../figures/judgmentbench_paired_gap.png)",
        "",
        "## Data integrity",
        "",
        f"- aligned annotations per source: {result['scope']['aligned_annotations_per_source']}",
        f"- complete expert-task blocks: {result['scope']['complete_expert_task_blocks']}",
        f"- tasks: {result['scope']['tasks']}",
        f"- human annotators represented: {result['scope']['human_annotators']}",
        "- every block contains intermediate, good, and excellent outputs aligned row-for-row "
        "across human, GPT-5.4, and GPT-5.4-mini annotations",
        "",
        "## Paired results",
        "",
        "The primary diagnostic defines a strict all-rubric pass when total points reach the "
        "rubric maximum, then compares excellent versus good within the same expert-task block. "
        "Task-level estimates weight the 30 legal tasks equally; intervals resample tasks.",
        "",
        "| source | paired gap | task-cluster bootstrap 95% interval | block D counts (-1/0/+1) |",
        "|---|---:|---:|---:|",
    ]
    for key, label in (
        ("human", "Human experts"),
        ("gpt_5_4", "GPT-5.4"),
        ("gpt_5_4_mini", "GPT-5.4-mini"),
    ):
        row = result["paired_gap"][key]
        lo, hi = row["task_cluster_bootstrap95_pass_gap_pp"]
        counts = row["block_pass_gap_counts"]
        lines.append(
            f"| {label} | {row['task_uniform_pass_gap_pp']:+.2f} pp | "
            f"[{lo:+.2f}, {hi:+.2f}] pp | {counts['-1.0']}/{counts['0.0']}/{counts['1.0']} |"
        )
    paired = result["paired_design"]
    lines.extend(
        [
            "",
            "## Weighting-grain audit",
            "",
            "The human excellent and good outcomes are positively paired. The comparison below "
            "holds the estimand weights and task cluster unit fixed, then removes only the "
            "cross-arm covariance. The large precision gain is therefore not created by changing "
            "from 30 tasks to 513 independent rows.",
            "",
            "| grain | paired SE | covariance-removed SE | ratio |",
            "|---|---:|---:|---:|",
            f"| Task-uniform | {paired['paired_standard_error_pp']:.2f} pp | "
            f"{paired['unpaired_independence_standard_error_pp']:.2f} pp | "
            f"{paired['paired_to_unpaired_se_ratio']:.3f} |",
            f"| Block-weighted, task-clustered | "
            f"{paired['block_weighted']['paired_task_cluster_standard_error_pp']:.2f} pp | "
            f"{paired['block_weighted']['unpaired_same_grain_task_cluster_standard_error_pp']:.2f} pp | "
            f"{paired['block_weighted']['paired_to_unpaired_se_ratio']:.3f} |",
            "",
            f"Blocks per task range from {paired['blocks_per_task']['minimum']} to "
            f"{paired['blocks_per_task']['maximum']} (median "
            f"{paired['blocks_per_task']['median']:.1f}; coefficient of variation "
            f"{paired['blocks_per_task']['coefficient_of_variation']:.3f}). Consequently, "
            "task-uniform and block-weighted effects answer different questions and are both "
            "reported rather than silently interchanged.",
            "",
            "## Aggregation contrast",
            "",
            "Mean Criteria is reconstructed from all 23,487 released item scores per source. "
            "A binary item is met at full credit; an occurrence-count penalty item is met only "
            "when it has zero occurrences. The result is an unweighted JudgmentBench item-"
            "attainment rate, not the weighted rubric total and not an APEX score.",
            "",
            "| source | task-uniform Mean Criteria gap (95% task bootstrap) | strict conjunction gap (95% task bootstrap) |",
            "|---|---:|---:|",
        ]
    )
    for key, label in (
        ("human", "Human experts"),
        ("gpt_5_4", "GPT-5.4"),
        ("gpt_5_4_mini", "GPT-5.4-mini"),
    ):
        row = result["paired_gap"][key]
        mc_lo, mc_hi = row["task_cluster_bootstrap95_mean_criteria_gap_pp"]
        p_lo, p_hi = row["task_cluster_bootstrap95_pass_gap_pp"]
        lines.append(
            f"| {label} | {row['task_uniform_mean_criteria_gap_pp']:+.2f} pp "
            f"[{mc_lo:+.2f}, {mc_hi:+.2f}] | {row['task_uniform_pass_gap_pp']:+.2f} pp "
            f"[{p_lo:+.2f}, {p_hi:+.2f}] |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "The constructed excellent arm does not achieve a reliably higher strict perfect-rubric "
            "rate than the good arm under either experts or the two judges. That is not an allocator "
            "failure; it shows that the chosen conjunction is a low-resolution outcome for this "
            "dataset. The experiment supports the proposal's insistence that aggregation and "
            "reference resolution be checked before optimizing acquisition.",
            "",
            "With the proposal's illustrative +/-1pp practical-equivalence band, the human "
            "strict-conjunction gap is inside the equivalence region. The correct reference "
            "state is therefore equivalent. An interval that remains unresolved is a safe "
            "abstention rather than a false ordering, but it is not a correct equivalence "
            "resolution. Decision-policy evaluation must report correct resolution, wrong "
            "resolution, and abstention separately; 'unresolved' is not automatically success.",
            "",
            "The public-data search therefore ends with a qualified answer: paired expert data now "
            "exist in an adjacent high-expertise domain, but no inspected release simultaneously "
            "provides APEX-style named model arms, task/rubric alignment, and a multi-expert reference. "
            "That exact empirical test remains a Mercor-stage aim.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path("artifacts/reports/judgmentbench_paired_suitability.json"),
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("artifacts/reports/judgmentbench_paired_suitability.md"),
    )
    parser.add_argument(
        "--figure",
        type=Path,
        default=Path("artifacts/figures/judgmentbench_paired_gap.png"),
    )
    args = parser.parse_args()
    blocks = load_aligned_blocks()
    result = analyze(blocks)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    plot_result(result, blocks, args.figure)
    write_report(result, args.report)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
