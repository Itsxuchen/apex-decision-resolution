"""Contract tests for the reviewer-facing P0 resolution audit."""

from __future__ import annotations

import pytest

from src.apex_joint_lp import joint_feasibility_bounds
from src.p0_resolution_analysis import (
    exact_paired_interval_coverage,
    four_state_error_contract,
    expert_reference_contract,
    fellowship_design_contract,
    paired_trinary_finite_population_interval,
)


def test_paired_trinary_interval_validates_inputs_and_contains_sample_support():
    lo, hi = paired_trinary_finite_population_interval(40, 10, 2, 1)
    assert -1.0 <= lo <= hi <= 1.0
    with pytest.raises(ValueError, match="exceed"):
        paired_trinary_finite_population_interval(40, 10, 8, 4)


def test_paired_trinary_interval_has_finite_population_coverage():
    population_size, sample_size = 12, 4
    coverages = []
    for n_positive in range(population_size + 1):
        for n_negative in range(population_size - n_positive + 1):
            coverages.append(
                exact_paired_interval_coverage(
                    population_size,
                    sample_size,
                    n_positive,
                    n_negative,
                )
            )
    assert min(coverages) >= 0.95 - 1e-12


def test_assumption_light_lp_is_deliberately_uninformative():
    result = joint_feasibility_bounds(
        rho_grid=(0.0,),
        include_rate_uncertainty=False,
        coupling="unrestricted",
    )
    assert result["transition_model"]["cross_arm"] == "unrestricted"
    assert all(not row["ordering_identified"] for row in result["adjacent_pairs"])
    assert all(
        row["joint_lp_bounds_pct"][0] == pytest.approx(0.0, abs=1e-7)
        and row["joint_lp_bounds_pct"][1] >= 70.0
        for row in result["models"]
    )


def test_four_state_contract_separates_exact_guarantee_from_empirical_gate():
    contract = four_state_error_contract(alpha=0.05)
    assert contract["alpha"] == pytest.approx(0.05)
    assert "wrong resolved declaration" in contract["unified_implication"]
    assert "not a mathematical" in contract["evidence_classes"]["empirical_coverage_gate"]
    assert "anytime-valid" in contract["sequential_note"]
    with pytest.raises(ValueError, match="strictly"):
        four_state_error_contract(alpha=0.0)


def test_fellowship_reference_budget_includes_full_validation_and_repeats():
    design = fellowship_design_contract()
    assert design["pilot_judgments"] == [487, 731]
    assert design["heldout_primary_judgments"] == 1949
    assert design["repeat_panel_judgments"] == 487
    assert design["total_judgments"] == [2923, 3167]
    assert design["full_480_primary_judgments"] == 11693
    assert design["fixed_runs_per_arm_task"] == 1


def test_expert_replication_is_not_automatically_full_board_identification():
    contract = expert_reference_contract()
    assert "task-verdict" in contract["directly_estimable_target"]
    assert "exchangeability alone is insufficient" in contract["identification_boundary"]
    contract = four_state_error_contract()
    assert "not P(wrong | resolved)" in contract["conditioning_boundary"]
    assert "Means over repeated runs" in contract["outcome_support"]
