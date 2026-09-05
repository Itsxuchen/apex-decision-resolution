"""Recompute the released RuVerBench headlines and illustrative resolution curve.

The release intentionally contains no task text, prompts, justifications, raw
provider responses, or credentials. The compact CSV is sufficient to audit the
aggregation claims. Exact sampling probabilities are recalculated from the
declared finite-population scenario and compared with the saved resolution JSON.
The conditional APEX LP is also re-solved. Retrospective acquisition results have
separate raw-data-dependent checks and are not recomputed by this entry point.
"""

from __future__ import annotations

import csv
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

from src.decision_resolution_closure import build_decision_resolution_curve
from src.apex_joint_lp import joint_feasibility_bounds


ROOT = Path(__file__).resolve().parents[1]
PREDICTIONS = ROOT / "data/derived/judge_predictions.csv"
if not PREDICTIONS.exists():
    PREDICTIONS = ROOT / "data/processed/public_judge_predictions.csv"
EVIDENCE = ROOT / "artifacts/reports/fellowship_evidence_synthesis.json"
RESOLUTION = ROOT / "artifacts/reports/decision_resolution_closure.json"

EXPECTED_RUNS = {
    "DR Gemini 3.1 Pro": {
        "tasks": 284,
        "criteria": 1615,
        "macro_bacc": 0.931,
        "mean_bias_pp": 4.478281200526441,
        "pass_bias_pp": 2.112676056338028,
        "disagreement_pct": 3.5211267605633805,
    },
    "DR Qwen-plus": {
        "tasks": 284,
        "criteria": 1615,
        "pass_bias_pp": 8.80281690140845,
        "disagreement_pct": 10.915492957746478,
    },
    "AC Qwen-plus": {
        "tasks": 210,
        "criteria": 843,
        "pass_bias_pp": 10.0,
        "disagreement_pct": 19.523809523809526,
    },
    "AC DeepSeek v4-pro": {
        "tasks": 210,
        "criteria": 843,
        "pass_bias_pp": -0.9523809523809543,
        "disagreement_pct": 14.285714285714285,
    },
}


def _as_bool(value: str) -> bool:
    if value == "True":
        return True
    if value == "False":
        return False
    raise ValueError(f"non-binary value: {value!r}")


def _balanced_accuracy(rows: list[dict[str, object]]) -> float:
    positives = [row for row in rows if row["gold"] is True]
    negatives = [row for row in rows if row["gold"] is False]
    if not positives or not negatives:
        raise ValueError("balanced accuracy requires both classes")
    tpr = sum(row["prediction"] is True for row in positives) / len(positives)
    tnr = sum(row["prediction"] is False for row in negatives) / len(negatives)
    return 0.5 * (tpr + tnr)


def load_predictions(path: Path = PREDICTIONS) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            rows.append(
                {
                    **row,
                    "criterion_index": int(row["criterion_index"]),
                    "gold": _as_bool(row["gold"]),
                    "prediction": _as_bool(row["prediction"]),
                }
            )
    keys = [(r["run"], r["task_id"], r["criterion_index"]) for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate run/task/criterion identity")
    return rows


def summarize_run(rows: list[dict[str, object]]) -> dict[str, float | int]:
    by_task: dict[str, list[dict[str, object]]] = defaultdict(list)
    by_category: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        by_task[str(row["task_id"])].append(row)
        by_category[str(row["category"])].append(row)

    reference_mean = sum(
        sum(row["gold"] is True for row in task_rows) / len(task_rows)
        for task_rows in by_task.values()
    ) / len(by_task)
    judged_mean = sum(
        sum(row["prediction"] is True for row in task_rows) / len(task_rows)
        for task_rows in by_task.values()
    ) / len(by_task)
    reference_pass = sum(
        all(row["gold"] is True for row in task_rows)
        for task_rows in by_task.values()
    ) / len(by_task)
    judged_pass = sum(
        all(row["prediction"] is True for row in task_rows)
        for task_rows in by_task.values()
    ) / len(by_task)
    disagreement = sum(
        all(row["gold"] is True for row in task_rows)
        != all(row["prediction"] is True for row in task_rows)
        for task_rows in by_task.values()
    ) / len(by_task)
    category_bacc = [_balanced_accuracy(category) for category in by_category.values()]

    return {
        "tasks": len(by_task),
        "criteria": len(rows),
        "category_macro_bacc": sum(category_bacc) / len(category_bacc),
        "mean_bias_pp": 100 * (judged_mean - reference_mean),
        "pass_bias_pp": 100 * (judged_pass - reference_pass),
        "disagreement_pct": 100 * disagreement,
    }


def compute() -> dict[str, object]:
    rows = load_predictions()
    by_run: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        by_run[str(row["run"])].append(row)
    return {
        "total_criteria": len(rows),
        "runs": {name: summarize_run(run_rows) for name, run_rows in by_run.items()},
    }


def _close(actual: float, expected: float, tolerance: float = 1e-9) -> None:
    if not math.isclose(actual, expected, rel_tol=0.0, abs_tol=tolerance):
        raise AssertionError(f"expected {expected}, observed {actual}")


def verify() -> dict[str, object]:
    result = compute()
    if result["total_criteria"] != 4916:
        raise AssertionError(f"expected 4,916 rows, observed {result['total_criteria']}")
    if set(result["runs"]) != set(EXPECTED_RUNS):
        raise AssertionError("run names differ from the frozen release contract")

    for run, expected in EXPECTED_RUNS.items():
        observed = result["runs"][run]
        for field, value in expected.items():
            if isinstance(value, int):
                if observed[field] != value:
                    raise AssertionError(f"{run} {field}: expected {value}, observed {observed[field]}")
            elif field == "macro_bacc":
                _close(float(observed["category_macro_bacc"]), value, tolerance=5e-4)
            else:
                _close(float(observed[field]), value)

    canonical = json.loads(EVIDENCE.read_text())
    canonical_by_run = {row["run"]: row for row in canonical["aggregation"]}
    for run, observed in result["runs"].items():
        frozen = canonical_by_run[run]
        _close(float(observed["mean_bias_pp"]), frozen["mean_criteria"]["bias_pp"])
        _close(float(observed["pass_bias_pp"]), frozen["pass_at_1"]["bias_pp"])
        _close(
            float(observed["disagreement_pct"]),
            frozen["pass_at_1"]["task_disagreement_pct"],
        )

    frozen_resolution = json.loads(RESOLUTION.read_text())["decision_resolution_curve"]
    resolution = build_decision_resolution_curve(
        population_size=480, margin=0.01, primary_discordance=0.10,
        budgets=(0.4, 0.6, 0.8), gap_grid_pp=(5.0,), discordance_grid=(0.10,),
        target_probability=0.80,
    )
    mrd = {
        int(100 * row["budget_frac"]): float(row["mrd_pp"])
        for row in resolution["mrd"]
        if row["discordance"] == 0.1 and row["budget_frac"] in {0.4, 0.6, 0.8}
    }
    for budget, expected in {40: 7.916666666666666, 60: 5.833333333333333, 80: 4.166666666666667}.items():
        _close(mrd[budget], expected)
        frozen = next(r for r in frozen_resolution["mrd"]
                      if r["discordance"] == 0.1 and int(100*r["budget_frac"]) == budget)
        _close(mrd[budget], float(frozen["mrd_pp"]))
    five_point = next(
        row
        for row in resolution["rows"]
        if row["discordance"] == 0.1
        and row["budget_frac"] == 0.4
        and row["requested_gap_pp"] == 5.0
    )
    _close(float(five_point["correct_resolution_probability"]), 0.17864962076585653)
    frozen_five_point = next(r for r in frozen_resolution["rows"]
                            if r["discordance"] == 0.1 and r["budget_frac"] == 0.4
                            and r["requested_gap_pp"] == 5.0)
    _close(float(five_point["correct_resolution_probability"]),
           float(frozen_five_point["correct_resolution_probability"]))
    result["resolution"] = {
        "scenario": "N=480, q=10%, practical margin=1pp; illustrative, not APEX",
        "minimum_gap_pp_for_80pct_resolution": mrd,
        "five_point_gap_resolution_probability_at_40pct": five_point[
            "correct_resolution_probability"
        ],
    }
    lp = joint_feasibility_bounds(
        rho_grid=(0.0, 0.0348, 0.05, 0.10, 0.25, 0.50),
        include_rate_uncertainty=True, coupling="frechet",
    )
    identified = [r["pair"] for r in lp["adjacent_pairs"] if r["ordering_identified"]]
    if identified != ["Grok 4 - GPT-OSS-120B"]:
        raise AssertionError(f"conditional LP ordering result drifted: {identified}")
    if any(r["correction_sign_identified"] != "not_identified" for r in lp["models"]):
        raise AssertionError("conditional correction-sign identification changed")
    result["conditional_lp"] = {
        "adjacent_orderings_unidentified": 7 - len(identified),
        "identified_pair": identified[0],
        "solver_validation": lp["solver_validation"],
        "scope": "declared transition/rate/rho model; not a confidence interval",
    }
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-json", type=Path)
    args = parser.parse_args()
    result = verify()
    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    print("PASS: RuVerBench, illustrative resolution, and conditional LP headline claims recomputed.")


if __name__ == "__main__":
    main()
