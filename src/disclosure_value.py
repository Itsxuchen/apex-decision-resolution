"""What would a benchmark have to publish before its own leaderboard became identified?

The [joint feasibility LP](../reports/apex_joint_lp.md) showed that APEX's released
validation margins leave the Pass@1 correction unidentified in sign for 8 of 8 models and
the ordering unidentified for 6 of 7 adjacent pairs. That is a finding about what is
missing. It is not yet a recommendation, because it does not say *which* missing thing
matters.

This module turns it into one. Each additional disclosure a benchmark could make is a
constraint the LP can be run with or without, so the value of that disclosure is the amount
it shrinks the identified set:

    VoD(field) = width(identified set without it) - width(identified set with it)

Three fields, each a concrete line a benchmark could add to a results table:

* **rho** -- the within-task error correlation of the judge, estimated on the validation
  panel that is already being collected. This project measures it at 0.002 to 0.066 across
  four judges, and it is published by nobody.
* **tighter rates** -- a larger judge-validation panel, collapsing the Wilson interval on
  FNR and FPR toward a point. APEX-Agents validates on 747 labels, APEX-Accounting on 1,687.
* **cross-arm co-occurrence** -- whether a task's false negatives and false positives occur
  together. Unpublished, so the LP can only bound their joint by Fréchet inequalities; a
  published co-occurrence rate replaces the bound with a value.

Cumulative and marginal values are both reported: cumulative says what a release contract
would buy, marginal says which single field to ask for first.

No API cost, no new data: this re-solves an LP over published numbers.
"""

from __future__ import annotations

import argparse
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from src.apex_joint_lp import joint_feasibility_bounds

# What the current release supports: rates known only to a Wilson interval, rho entirely
# free over a plausible range, cross-arm dependence bounded only by Fréchet.
FULL_RHO_GRID = (0.0, 0.0348, 0.05, 0.10, 0.25, 0.50)

# A disclosed rho would be whatever the benchmark measured. This project measured 0.002 to
# 0.066 over four judges, so the ladder is reported across that range and headlined at the
# midpoint rather than at a single flattering value.
DISCLOSED_RHO = (0.0, 0.035, 0.05, 0.07)
HEADLINE_RHO = 0.05


def summarise(res: dict) -> dict:
    """Identified-set widths and how many decisions those sets actually resolve."""
    corr = [m["correction_bounds_pp"] for m in res["models"]]
    gaps = [p["joint_gap_bounds_pp"] for p in res["adjacent_pairs"]]
    cw = np.array([hi - lo for lo, hi in corr])
    gw = np.array([hi - lo for lo, hi in gaps])
    return {
        "correction_width_mean_pp": float(cw.mean()),
        "correction_width_max_pp": float(cw.max()),
        # A sign is identified when the whole feasible interval sits on one side of zero.
        "sign_identified": int(sum(1 for lo, hi in corr if lo > 0 or hi < 0)),
        "n_models": len(corr),
        "gap_width_mean_pp": float(gw.mean()),
        "gap_width_max_pp": float(gw.max()),
        "ordering_identified": int(sum(1 for lo, hi in gaps if lo > 0 or hi < 0)),
        "n_pairs": len(gaps),
    }


@lru_cache(maxsize=None)
def solve(rho_grid: tuple[float, ...], rates_pinned: bool, coupling: str) -> dict:
    """One LP configuration. Cached: the current-release scenario is re-solved by every
    ladder and every marginal row, and it is the most expensive one (6 rho values x 9 rate
    scenarios)."""
    return summarise(joint_feasibility_bounds(
        rho_grid=rho_grid,
        include_rate_uncertainty=not rates_pinned,
        coupling=coupling,
    ))


def ladder(rho: float, base_grid: tuple[float, ...] = FULL_RHO_GRID) -> list[dict]:
    """Cumulative disclosure, cheapest field first.

    ``base_grid`` is the rho range the current release leaves free. It is injectable only so
    tests can exercise the monotonicity property on a coarse grid; every reported number
    uses FULL_RHO_GRID.
    """
    steps = [
        ("D0  current release", base_grid, False, "frechet"),
        ("D1  + within-task error correlation", (rho,), False, "frechet"),
        ("D2  + expanded validation panel", (rho,), True, "frechet"),
        ("D3  + cross-arm error co-occurrence", (rho,), True, "independent"),
    ]
    return [{"tier": name, "rho": rho, **solve(g, pinned, cp)}
            for name, g, pinned, cp in steps]


def marginal(rho: float, base_grid: tuple[float, ...] = FULL_RHO_GRID) -> list[dict]:
    """Each field added to the current release alone, so they can be ranked."""
    steps = [
        ("current release", base_grid, False, "frechet"),
        ("+ rho only", (rho,), False, "frechet"),
        ("+ tighter rates only", base_grid, True, "frechet"),
        ("+ co-occurrence only", base_grid, False, "independent"),
    ]
    rows = [{"field": name, "rho": rho, **solve(g, pinned, cp)}
            for name, g, pinned, cp in steps]
    base = rows[0]["gap_width_mean_pp"]
    for r in rows:
        r["vod_gap_pp"] = base - r["gap_width_mean_pp"]
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="artifacts/reports/disclosure_value.json")
    a = ap.parse_args()

    out = {"headline_rho": HEADLINE_RHO,
           "ladder": ladder(HEADLINE_RHO),
           "marginal": marginal(HEADLINE_RHO),
           "ladder_by_rho": {str(r): ladder(r) for r in DISCLOSED_RHO}}

    print(f"{'tier':38}{'corr width':>11}{'sign id':>9}{'gap width':>11}{'order id':>10}")
    print("-" * 79)
    for r in out["ladder"]:
        print(f"{r['tier']:38}{r['correction_width_mean_pp']:9.2f}pp"
              f"{r['sign_identified']:>6}/{r['n_models']}"
              f"{r['gap_width_mean_pp']:9.2f}pp{r['ordering_identified']:>7}/{r['n_pairs']}")

    print(f"\n{'field added alone':26}{'gap width':>11}{'VoD':>10}{'order id':>10}")
    print("-" * 57)
    for r in out["marginal"]:
        print(f"{r['field']:26}{r['gap_width_mean_pp']:9.2f}pp{r['vod_gap_pp']:8.2f}pp"
              f"{r['ordering_identified']:>7}/{r['n_pairs']}")

    print(f"\nsensitivity of the ladder to the disclosed rho:")
    print(f"  {'rho':>6}{'D1 gap':>10}{'D2 gap':>10}{'D3 gap':>10}{'D3 order id':>13}")
    for rho, rows in out["ladder_by_rho"].items():
        print(f"  {float(rho):6.3f}{rows[1]['gap_width_mean_pp']:8.2f}pp"
              f"{rows[2]['gap_width_mean_pp']:8.2f}pp{rows[3]['gap_width_mean_pp']:8.2f}pp"
              f"{rows[3]['ordering_identified']:>9}/{rows[3]['n_pairs']}")

    Path(a.out).write_text(json.dumps(out, indent=2, default=float))
    print(f"\nwrote {a.out}")


if __name__ == "__main__":
    main()
