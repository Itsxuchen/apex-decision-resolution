"""Contract tests for the JudgmentBench paired-gap suitability check."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.judgmentbench_paired_gap import analyze, load_aligned_blocks


RAW_AVAILABLE = Path("data/raw/judgmentbench/human_annotations_rubric.csv").exists()


@pytest.mark.skipif(
    not RAW_AVAILABLE,
    reason="raw JudgmentBench tables are obtained separately from the authors",
)
def test_released_tables_align_into_complete_triplets():
    blocks = load_aligned_blocks()
    assert len(blocks) == 513
    assert len({row["task_id"] for row in blocks}) == 30
    assert len({row["annotator_id"] for row in blocks}) == 49
    for row in blocks:
        for source in ("human", "gpt_5_4", "gpt_5_4_mini"):
            assert row[f"{source}_pass_gap"] in {-1.0, 0.0, 1.0}
            assert -1.0 <= row[f"{source}_mean_criteria_gap"] <= 1.0
            assert row[f"{source}_rubric_items"] > 0


@pytest.mark.skipif(
    not RAW_AVAILABLE,
    reason="raw JudgmentBench tables are obtained separately from the authors",
)
def test_analysis_keeps_external_validity_boundary_explicit():
    result = analyze(load_aligned_blocks())
    assert result["scope"]["aligned_annotations_per_source"] == 1539
    assert result["suitability"]["same_task_arms"] is True
    assert result["suitability"]["expert_labels"] is True
    assert result["suitability"]["named_solver_model_arms"] is False
    assert result["suitability"]["qualifies_as_apex_paired_model_gap_validation"] is False
    assert result["paired_design"]["paired_to_unpaired_se_ratio"] < 1.0
    assert (
        result["paired_design"]["block_weighted"]["paired_to_unpaired_se_ratio"]
        < 1.0
    )
    assert result["paired_design"]["blocks_per_task"]["minimum"] == 10
    assert result["paired_design"]["blocks_per_task"]["maximum"] == 24
    for source in ("human", "gpt_5_4", "gpt_5_4_mini"):
        lo, hi = result["paired_gap"][source][
            "task_cluster_bootstrap95_pass_gap_pp"
        ]
        assert lo <= result["paired_gap"][source]["task_uniform_pass_gap_pp"] <= hi
        mc_lo, mc_hi = result["paired_gap"][source][
            "task_cluster_bootstrap95_mean_criteria_gap_pp"
        ]
        assert mc_lo <= result["paired_gap"][source]["task_uniform_mean_criteria_gap_pp"] <= mc_hi


def test_loader_detects_misaligned_files(tmp_path):
    source = {
        "human": "annotation_id,annotator_id,annotation_order,task_id,task_slot_order,method_step_order,output_id,output_quality_level,output_quality_level_order,rubric_total_points,rubric_max_points\n"
        "annotation_1,a,1,t,1,1,o,good,2,1,1\n",
        "gpt_5_4": "annotation_id,corresponding_annotator_id,annotation_order,task_id,task_slot_order,method_step_order,output_id,output_quality_level,output_quality_level_order,rubric_total_points,rubric_max_points\n"
        "auto_1,a,1,t,1,1,DIFFERENT,good,2,1,1\n",
        "gpt_5_4_mini": "annotation_id,corresponding_annotator_id,annotation_order,task_id,task_slot_order,method_step_order,output_id,output_quality_level,output_quality_level_order,rubric_total_points,rubric_max_points\n"
        "auto_1,a,1,t,1,1,o,good,2,1,1\n",
    }
    files = {}
    for name, text in source.items():
        path = tmp_path / f"{name}.csv"
        path.write_text(text)
        files[name] = path
    with pytest.raises(ValueError, match="not aligned"):
        load_aligned_blocks(files)
