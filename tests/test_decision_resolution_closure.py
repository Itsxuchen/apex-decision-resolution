"""Tests for the paired decision-resolution closure artifacts."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.decision_resolution_closure import (
    _adjust_counts,
    build_design_geometry_audit,
    build_decision_resolution_curve,
    decision_from_interval,
    exact_resolution_probability,
    judgmentbench_paired_audit_stress,
    paired_multivariate_exact_interval_map,
    validate_paired_interval_families,
)


def test_four_way_decision_rule_has_explicit_unresolved_region():
    assert decision_from_interval(0.02, 0.04, 0.01) == "A_better"
    assert decision_from_interval(-0.04, -0.02, 0.01) == "B_better"
    assert decision_from_interval(-0.005, 0.008, 0.01) == "equivalent"
    assert decision_from_interval(-0.02, 0.03, 0.01) == "unresolved"


def test_multivariate_exact_inversion_covers_full_small_grid():
    result = validate_paired_interval_families(population_size=8, sample_size=3)
    assert result["population_tables_exhausted"] == 165
    for row in result["rows"]:
        assert row["minimum_coverage"] >= 0.95 - 1e-10
    rows = {row["method"]: row for row in result["rows"]}
    assert (
        rows["paired_multivariate_sterne_exact"]["mean_expected_width_pp"]
        <= rows["paired_marginal_bonferroni_exact"]["mean_expected_width_pp"]
    )


def test_exact_resolution_probabilities_partition_probability_mass():
    result = exact_resolution_probability(40, 8, 5, 3, margin=0.025)
    assert sum(result["decision_probabilities"].values()) == pytest.approx(1.0)
    assert result["correct_resolution_probability"] >= 0.0
    assert result["unresolved_probability"] >= 0.0
    assert result["wrong_decision_probability"] >= 0.0


def test_resolution_curve_records_declared_sensitivity_inputs():
    result = build_decision_resolution_curve(
        population_size=40,
        margin=0.025,
        primary_discordance=0.20,
        budgets=(0.20, 0.40),
        gap_grid_pp=(0.0, 5.0, 10.0),
        discordance_grid=(0.10, 0.20),
    )
    assert result["population_size"] == 40
    assert len(result["rows"]) == 6
    assert len(result["mrd"]) == 4
    assert all(row["discordance"] == pytest.approx(0.20) for row in result["rows"])


def test_gap_cannot_exceed_paired_discordance():
    with pytest.raises(ValueError, match="cannot exceed paired discordance"):
        _adjust_counts(480, 0.10, 0.105)


def test_design_geometry_uses_exact_eighty_percent_standard():
    result = build_design_geometry_audit(population_size=480, margin=0.01)
    rows = {
        (round(row["requested_gap_pp"], 1), row["budget_frac"]): row
        for row in result["rows"]
    }
    assert rows[(4.6, 0.40)]["correct_resolution_probability"] < 0.20
    assert rows[(4.6, 0.80)]["correct_resolution_probability"] > 0.80
    assert "abs(Delta) <= q_discordant" in result["feasibility_identity"]


@pytest.mark.skipif(
    not Path("data/raw/judgmentbench/human_annotations_rubric.csv").exists(),
    reason="raw JudgmentBench tables are obtained separately from the authors",
)
def test_judgmentbench_stress_uses_equal_task_budgets_and_honest_boundary():
    result = judgmentbench_paired_audit_stress(
        repetitions=100, budgets=(0.40,), seed=17
    )
    assert result["tasks"] == 30
    assert "not named APEX" in result["boundary"]
    assert result["metric_truth"]["strict_conjunction"]["human_gap_pp"] == pytest.approx(
        -0.72, abs=0.01
    )
    assert (
        result["metric_truth"]["strict_conjunction"]["reference_decision"]
        == "equivalent"
    )
    rows = [
        row
        for row in result["rows"]
        if row["budget_frac"] == 0.40
        and row["method"] in {"paired_srs", "task_ppi", "strat_ppi"}
    ]
    assert len(rows) == 6
    assert all(row["mean_audits"] == 12 for row in rows)
    assert all(0.0 <= row["coverage"] <= 1.0 for row in rows)
