"""Reproduce the selected fixed-label F27 evidence shown in proposal Figure 1B.

Default: independent saved-witness and table arithmetic, without optimization.
--recompute: also rerun every selected MILP and compare all endpoint counts.
This command needs only the released sanitized prediction CSV, not raw prompts,
JudgmentBench data, API credentials, new labels, or professional reviewers.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import io
import json
import math
import platform
import statistics
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import scipy

ROOT = Path(__file__).resolve().parents[1]
RUN = "DR Gemini 3.1 Pro"
PACKAGE = ROOT / "artifacts/reports/fellowship_figure1b.json"
STAGES = ("D0", "D1", "D2_50", "D2_75", "D2_100")
FRACTIONS = {"D0": 0.0, "D1": 0.0, "D2_50": 0.5, "D2_75": 0.75, "D2_100": 1.0}
SEEDS = tuple(range(20262907, 20262917))


def prediction_path() -> Path:
    public = ROOT / "data/derived/judge_predictions.csv"
    return public if public.exists() else ROOT / "data/processed/public_judge_predictions.csv"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def independent_rows(path: Path) -> tuple[list[dict], int]:
    """Separate CSV reader for witness checks; does not call the replay loader."""
    output, identities, total = [], set(), 0
    with path.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            total += 1
            if raw["gold"] not in ("True", "False") or raw["prediction"] not in ("True", "False"):
                raise AssertionError("nonbinary CSV label")
            key = (raw["run"], raw["domain"], raw["task_id"], int(raw["criterion_index"]))
            if key in identities:
                raise AssertionError("duplicate CSV identity")
            identities.add(key)
            if raw["run"] == RUN:
                output.append({"task": f"{raw['domain']}/{raw['task_id']}",
                               "slot": int(raw["criterion_index"]), "category": raw["category"],
                               "gold": int(raw["gold"] == "True"),
                               "prediction": int(raw["prediction"] == "True")})
    output.sort(key=lambda row: (row["task"], row["slot"]))
    return output, total


def close(a: float, b: float, label: str) -> None:
    if not math.isclose(a, b, rel_tol=0, abs_tol=1e-8):
        raise AssertionError(f"{label}: {a} != {b}")


def verify_panel_a(predictions: Path) -> dict:
    """Directly recompute the four bars and the named criterion/task headline."""
    by_run = defaultdict(list)
    with predictions.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            by_run[row["run"]].append(row)
    evidence = json.loads((ROOT / "artifacts/reports/fellowship_evidence_synthesis.json").read_text())
    results = []
    for saved in evidence["aggregation"]:
        rows = by_run[saved["run"]]
        tasks, categories = defaultdict(list), defaultdict(list)
        for row in rows:
            tasks[(row["domain"], row["task_id"])].append(row)
            categories[row["category"]].append(row)
        truth = [all(r["gold"] == "True" for r in values) for values in tasks.values()]
        judged = [all(r["prediction"] == "True" for r in values) for values in tasks.values()]
        changed = sum(a != b for a, b in zip(truth, judged))
        disagreement = 100 * changed / len(tasks)
        bias = 100 * (sum(judged) - sum(truth)) / len(tasks)
        if (len(rows), len(tasks)) != (saved["criteria"], saved["tasks"]):
            raise AssertionError("Figure 1A denominator mismatch")
        close(disagreement, saved["pass_at_1"]["task_disagreement_pct"], "Figure 1A disagreement")
        close(bias, saved["pass_at_1"]["bias_pp"], "Figure 1A pass-rate bias")
        balanced = []
        for values in categories.values():
            positive = [r for r in values if r["gold"] == "True"]
            negative = [r for r in values if r["gold"] == "False"]
            if not positive or not negative:
                raise AssertionError("category balanced accuracy needs both classes")
            balanced.append(0.5 * (sum(r["prediction"] == "True" for r in positive) / len(positive)
                                  + sum(r["prediction"] == "False" for r in negative) / len(negative)))
        results.append({"run": saved["run"], "criteria": len(rows), "tasks": len(tasks),
                        "disagreeing_task_verdicts": changed, "disagreement_pct": disagreement,
                        "reference_pass_tasks": sum(truth), "judged_pass_tasks": sum(judged),
                        "pass_rate_bias_pp": bias, "category_macro_balanced_accuracy_pct": 100 * statistics.mean(balanced)})
    return {"status": "passed", "runs": results}


def release_for(package: dict, stage: str, order: int) -> dict:
    key = f"{stage}:{order}" if stage in ("D2_50", "D2_75") else stage
    return next(row for row in package["releases"] if row["release_id"] == key)


def endpoint_records(package: dict) -> list[dict]:
    """Expand three shared stages to ten orders for an explicit plot-data table."""
    output = []
    for stage in STAGES:
        for order in range(10):
            row = release_for(package, stage, order)
            lo, hi = row["pass_rate_bounds_pp"]
            output.append({"stage": stage, "order": order, "seed": SEEDS[order],
                "restored_tasks": row["restored_tasks"], "n_tasks": package["n_tasks"],
                "restored_task_fraction": row["restored_task_fraction"],
                "restored_reference_links": row["restored_reference_links"],
                "lower_pass_count": sum(w["pass_count"] for w in row["solver_certificates"] if w["endpoint"] == "lower"),
                "upper_pass_count": sum(w["pass_count"] for w in row["solver_certificates"] if w["endpoint"] == "upper"),
                "lower_pass_rate_pp": lo, "upper_pass_rate_pp": hi,
                "feasible_width_pp": hi - lo})
    return output


def summary_records(package: dict) -> list[dict]:
    endpoints = endpoint_records(package)
    result = []
    for stage in STAGES:
        rows = [row for row in endpoints if row["stage"] == stage]
        widths = [r["feasible_width_pp"] for r in rows]
        result.append({"stage": stage, "restored_tasks": rows[0]["restored_tasks"],
            "n_tasks": package["n_tasks"], "n_orders": 10,
            "unique_release_results": 10 if stage in ("D2_50", "D2_75") else 1,
            "width_mean_pp": statistics.mean(widths), "width_min_pp": min(widths),
            "width_max_pp": max(widths),
            "lower_pass_rate_mean_pp": statistics.mean(r["lower_pass_rate_pp"] for r in rows),
            "upper_pass_rate_mean_pp": statistics.mean(r["upper_pass_rate_pp"] for r in rows),
            "restored_reference_links_min": min(r["restored_reference_links"] for r in rows),
            "restored_reference_links_max": max(r["restored_reference_links"] for r in rows)})
    return result


def as_csv(records: list[dict]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buffer.getvalue()


def verify_saved(package: dict, predictions: Path) -> dict:
    """Check literal labels/counts/conjunctions without the MILP or release builder.

    Witness arithmetic checks feasibility and attainment, not independent global
    optimality. --recompute additionally requires the solver's closed bound.
    """
    if package["run"] != RUN or package["input_sha256"] != sha256(predictions):
        raise AssertionError("run or input SHA-256 mismatch")
    rows, total = independent_rows(predictions)
    tasks = defaultdict(list)
    for row in rows:
        tasks[row["task"]].append(row)
    ids = sorted(tasks)
    if (total, len(rows), len(ids)) != (4916, 1615, 284):
        raise AssertionError("public population contract changed")
    if (package["input_rows"], package["n_criteria"], package["n_tasks"]) != (total, len(rows), len(ids)):
        raise AssertionError("saved population mismatch")
    for task_rows in tasks.values():
        if [r["slot"] for r in task_rows] != list(range(len(task_rows))):
            raise AssertionError("noncontiguous task slots")
    if len(package["orders"]) != 10:
        raise AssertionError("expected ten orders")
    for index, order in enumerate(package["orders"]):
        expected = np.random.default_rng(SEEDS[index]).permutation(ids).tolist()
        if (order["order"], order["seed"], order["task_order"]) != (index, SEEDS[index], expected):
            raise AssertionError("seed/order mismatch")
    by_k = {k: [r for task in ids if len(tasks[task]) == k for r in tasks[task]]
            for k in sorted({len(values) for values in tasks.values()})}
    expected_release_ids = {"D0", "D1", "D2_100"} | {f"{stage}:{i}" for stage in ("D2_50", "D2_75") for i in range(10)}
    if len(package["releases"]) != 23 or {r["release_id"] for r in package["releases"]} != expected_release_ids:
        raise AssertionError("selected release set mismatch")
    truth = 100 * sum(all(r["gold"] for r in values) for values in tasks.values()) / len(ids)
    prediction = 100 * sum(all(r["prediction"] for r in values) for values in tasks.values()) / len(ids)
    close(truth, package["reference_pass_pp"], "reference pass")
    close(prediction, package["predicted_pass_pp"], "predicted pass")
    counts = {"unique_releases": 23, "endpoint_witnesses": 0, "witness_reference_bits": 0,
              "marginal_count_checks": 0, "restored_label_checks": 0}
    for release in package["releases"]:
        stage = release["release_id"].split(":")[0]
        fraction = FRACTIONS[stage]
        close(release["requested_fraction"], fraction, "stage fraction")
        original_stage = "D0_k_confusion" if stage == "D0" else "D1_k_category_confusion" if stage == "D1" else "D2_task_links"
        if release["stage"] != original_stage:
            raise AssertionError("stage name mismatch")
        if stage in ("D2_50", "D2_75"):
            order_index = int(release["release_id"].split(":")[1])
            if release["order"] != order_index:
                raise AssertionError("release order mismatch")
            selected = set(package["orders"][order_index]["task_order"][:math.floor(fraction * len(ids))])
        else:
            selected = set(ids) if stage == "D2_100" else set()
        if release["restored_tasks"] != len(selected) or release["restored_reference_links"] != sum(len(tasks[t]) for t in selected):
            raise AssertionError("restored-link count mismatch")
        close(release["restored_task_fraction"], len(selected) / len(ids), "task fraction")
        if release["new_reference_labels"] != 0:
            raise AssertionError("replay cannot add reference labels")
        category = stage != "D0"
        cells = {(k, r["prediction"], r["category"] if category else "all") for k, values in by_k.items() for r in values}
        if release["n_disclosed_count_cells"] != len(cells):
            raise AssertionError("disclosed-cell count mismatch")
        totals, seen = {"lower": 0, "upper": 0}, set()
        for witness in release["solver_certificates"]:
            k, endpoint = witness["k"], witness["endpoint"]
            if (k, endpoint) in seen or k not in by_k or endpoint not in totals:
                raise AssertionError("invalid or duplicate witness stratum")
            seen.add((k, endpoint))
            bit_text = witness["reference_label_witness_bits"]
            if set(bit_text) - {"0", "1"} or len(bit_text) != len(by_k[k]):
                raise AssertionError("invalid witness bits")
            bits = list(map(int, bit_text))
            actual_groups, required_groups = defaultdict(int), defaultdict(int)
            for row, bit in zip(by_k[k], bits):
                key = (row["prediction"], row["category"] if category else "all")
                actual_groups[key] += bit
                required_groups[key] += row["gold"]
                if row["task"] in selected:
                    if bit != row["gold"]:
                        raise AssertionError("witness violates restored label")
                    counts["restored_label_checks"] += 1
            if actual_groups != required_groups:
                raise AssertionError("witness violates disclosed counts")
            passes = [int(all(bits[i:i+k])) for i in range(0, len(bits), k)]
            if witness["task_pass_witness_bits"] != "".join(map(str, passes)) or sum(passes) != witness["pass_count"]:
                raise AssertionError("witness conjunction mismatch")
            totals[endpoint] += sum(passes)
            counts["endpoint_witnesses"] += 1
            counts["witness_reference_bits"] += len(bits)
            counts["marginal_count_checks"] += len(required_groups)
            # These are saved solver diagnostics, not independently verified dual proofs.
            if witness["constraint_violation"] > 1e-8 or witness["objective_gap"] > 1e-7:
                raise AssertionError("saved solver diagnostics do not meet tolerance")
        if seen != {(k, endpoint) for k in by_k for endpoint in totals}:
            raise AssertionError("missing witness stratum")
        bounds = [100 * totals[e] / len(ids) for e in ("lower", "upper")]
        for actual, saved in zip(bounds, release["pass_rate_bounds_pp"]):
            close(actual, saved, "endpoint")
        if not bounds[0] - 1e-8 <= truth <= bounds[1] + 1e-8:
            raise AssertionError("truth containment failed")
        close(bounds[1] - bounds[0], release["feasible_width_pp"], "width")
        for actual, saved in zip([v - prediction for v in bounds], release["correction_bounds_pp"]):
            close(actual, saved, "correction")
        linear = 100 * sum(r["gold"] / k for k, values in by_k.items() for r in values) / len(ids)
        close(linear, release["linear_reference_score_pp"], "fixed linear control")
        if stage == "D2_100":
            for bound in bounds:
                close(bound, truth, "full-link recovery")
    for order in range(10):
        previous = [0.0, 100.0]
        for stage in STAGES:
            bounds = release_for(package, stage, order)["pass_rate_bounds_pp"]
            if bounds[0] < previous[0] - 1e-8 or bounds[1] > previous[1] + 1e-8:
                raise AssertionError("nested-release check failed")
            previous = bounds
    return {"status": "passed", "mode": "Independent CSV/count/conjunction witness arithmetic; no optimizer called",
            **counts, "optimality_scope": "Witness checks establish feasible attained endpoints. Global extrema additionally rely on the MILP solver bound closure, checked afresh only with --recompute."}


def recompute(package: dict, predictions: Path) -> dict:
    # Deliberately reuse the declared optimizer; the independent saved check above
    # does not import either builder and therefore tests a different code path.
    from src.information_disclosure_replay import conjunction_bounds, disclose_reference, load_reference_runs
    rows = load_reference_runs(predictions)[RUN]
    all_ids = {row["task_id"] for row in rows}
    fresh = copy.deepcopy(package)
    started = time.perf_counter()
    for release in fresh["releases"]:
        stage = release["release_id"].split(":")[0]
        if stage in ("D2_50", "D2_75"):
            order_index = int(release["release_id"].split(":")[1])
            selected = set(package["orders"][order_index]["task_order"][:math.floor(FRACTIONS[stage] * len(all_ids))])
        else:
            selected = all_ids if stage == "D2_100" else set()
        disclosed = disclose_reference(rows, stage != "D0", selected)
        if any("gold" in slot for slot in disclosed["visible_slots"]):
            raise AssertionError("hidden gold passed in visible slots")
        solved = conjunction_bounds(disclosed)
        for actual, expected in zip(solved["pass_rate_bounds"], release["pass_rate_bounds_pp"]):
            close(100 * actual, expected, f"fresh solve {release['release_id']}")
        release["solver_certificates"] = solved["solver_certificates"]
    witness_check = verify_saved(fresh, predictions)
    return {"status": "passed", "seconds": time.perf_counter() - started,
            "recomputed_unique_releases": 23, "recomputed_stratum_endpoints": witness_check["endpoint_witnesses"],
            "solver": "scipy.optimize.milp / bundled HiGHS; integer variables; mip_rel_gap=0; status=0; absolute objective-gap check <=1e-7",
            "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "scope": "All selected Figure 1B endpoints, not the other F27 runs/fractions, JudgmentBench, old conditional APEX LP, paid graders, or professional study."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, default=prediction_path())
    parser.add_argument("--package", type=Path, default=PACKAGE)
    parser.add_argument("--recompute", action="store_true")
    parser.add_argument("--receipt", type=Path, help="optional path for a new validation receipt")
    args = parser.parse_args()
    started = time.perf_counter()
    package = json.loads(args.package.read_text(encoding="utf-8"))
    receipt = {"figure": "1A and 1B", "input_sha256": sha256(args.predictions),
               "package_sha256": sha256(args.package), "saved_check": verify_saved(package, args.predictions)}
    receipt["panel_a_check"] = verify_panel_a(args.predictions)
    stem = args.package.with_suffix("")
    for suffix, rows in (("_endpoints.csv", endpoint_records(package)), ("_summary.csv", summary_records(package))):
        path = Path(str(stem) + suffix)
        if path.read_text(encoding="utf-8") != as_csv(rows):
            raise AssertionError(f"plot-data CSV mismatch: {path.name}")
    receipt["plot_table_check"] = {"status": "passed", "endpoint_rows": 50, "summary_rows": 5}
    if args.recompute:
        receipt["recomputation"] = recompute(package, args.predictions)
    receipt["seconds"] = time.perf_counter() - started
    if args.receipt:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
