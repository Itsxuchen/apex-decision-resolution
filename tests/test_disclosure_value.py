"""Disclosure can only shrink the identified set.

Each field in the ladder replaces a range with a point that lies inside it: rho moves from
a grid to one of its members, the rates from a Wilson interval to its centre, the cross-arm
dependence from Fréchet bounds to a value they contain. Every step is therefore a subset of
the previous feasible set, so widths must be non-increasing and the count of identified
decisions non-decreasing. If that fails, a disclosure is being modelled as something other
than a constraint.
"""

import pytest

from src.disclosure_value import HEADLINE_RHO, ladder, marginal, solve, summarise

# The reported ladder sweeps six rho values against nine rate scenarios and takes minutes.
# Monotonicity is a property of the constraint structure, not of the grid's resolution, so
# these tests use a coarse grid that still brackets the reported one.
TEST_GRID = (0.0, 0.50)


@pytest.fixture(scope="module")
def rungs():
    return ladder(HEADLINE_RHO, base_grid=TEST_GRID)


class TestMonotone:
    def test_widths_never_grow_as_fields_are_added(self, rungs):
        for key in ("correction_width_mean_pp", "gap_width_mean_pp"):
            vals = [r[key] for r in rungs]
            assert all(a >= b - 1e-9 for a, b in zip(vals, vals[1:])), f"{key}: {vals}"

    def test_identified_decisions_never_decrease(self, rungs):
        for key in ("sign_identified", "ordering_identified"):
            vals = [r[key] for r in rungs]
            assert all(a <= b for a, b in zip(vals, vals[1:])), f"{key}: {vals}"

    def test_every_marginal_disclosure_has_non_negative_value(self):
        for r in marginal(HEADLINE_RHO, base_grid=TEST_GRID):
            assert r["vod_gap_pp"] >= -1e-9, r


class TestBaseline:
    def test_the_current_release_leaves_the_sign_unidentified(self, rungs):
        """The premise of the whole exercise; if it ever stops holding, say so loudly."""
        d0 = rungs[0]
        assert d0["sign_identified"] == 0
        assert d0["ordering_identified"] <= 1


class TestSummarise:
    def test_sign_is_identified_only_when_the_interval_excludes_zero(self):
        res = {
            "models": [
                {"correction_bounds_pp": [1.0, 3.0]},     # identified, upward
                {"correction_bounds_pp": [-3.0, -1.0]},   # identified, downward
                {"correction_bounds_pp": [-1.0, 2.0]},    # spans zero
            ],
            "adjacent_pairs": [
                {"joint_gap_bounds_pp": [0.5, 2.0]},
                {"joint_gap_bounds_pp": [-2.0, 2.0]},
            ],
        }
        got = summarise(res)
        assert got["sign_identified"] == 2
        assert got["ordering_identified"] == 1
        assert got["gap_width_mean_pp"] == pytest.approx((1.5 + 4.0) / 2)

    def test_solve_is_cached(self):
        solve.cache_clear()
        a = solve((0.05,), True, "independent")
        b = solve((0.05,), True, "independent")
        assert a is b
        assert solve.cache_info().hits >= 1
