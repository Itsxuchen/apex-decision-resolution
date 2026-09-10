"""Independent finite enumeration and public-package integrity checks for Fig. 1B."""
import itertools
import json
from collections import defaultdict

import pytest

from src.information_disclosure_replay import conjunction_bounds, disclose_reference
from src.reproduce_fellowship_figure import (
    PACKAGE, RUN, as_csv, endpoint_records, prediction_path, recompute,
    summary_records, verify_panel_a, verify_saved,
)


def package():
    return json.loads(PACKAGE.read_text(encoding="utf-8"))


def literal_bounds(release):
    tasks = defaultdict(list)
    for index, row in enumerate(release["visible_slots"]):
        tasks[row["task_id"]].append(index)
    feasible = []
    for labels in itertools.product((0, 1), repeat=len(release["visible_slots"])):
        if any(labels[i] != value for i, value in release["reference_links"].items()):
            continue
        if any(sum(labels[i] for i in group["slots"]) != group["reference_successes"]
               for group in release["groups"]):
            continue
        feasible.append(sum(all(labels[i] for i in indices) for indices in tasks.values()))
    return [min(feasible), max(feasible)]


@pytest.mark.parametrize("gold", [(0, 0, 0, 0, 0), (1, 1, 1, 1, 1),
                                  (1, 0, 1, 1, 0), (1, 1, 0, 1, 0)])
@pytest.mark.parametrize("category,selected", [(False, set()), (True, set()),
                                               (True, {"t1"}), (True, {"t0", "t1", "t2"})])
def test_milp_endpoints_match_all_literal_worlds(gold, category, selected):
    rows = []
    for task, k in enumerate((1, 2, 2)):
        for slot in range(k):
            index = len(rows)
            rows.append({"task_id": f"t{task}", "slot": slot, "k": k,
                         "category": "A" if slot else "B", "prediction": int(index % 2 == 0),
                         "gold": gold[index]})
    release = disclose_reference(rows, category, selected)
    assert all("gold" not in row for row in release["visible_slots"])
    assert conjunction_bounds(release)["pass_count_bounds"] == literal_bounds(release)


def test_actual_saved_package_and_exact_rounded_figure_points():
    data = package()
    result = verify_saved(data, prediction_path())
    assert result["endpoint_witnesses"] == 874
    assert result["witness_reference_bits"] == 74290
    assert [f"{row['width_mean_pp']:.2f}" for row in summary_records(data)] == ["12.68", "10.92", "5.14", "1.65", "0.00"]
    assert [row["restored_tasks"] for row in summary_records(data)] == [0, 0, 142, 213, 284]
    assert len(endpoint_records(data)) == 50
    for suffix, records in (("endpoints", endpoint_records(data)), ("summary", summary_records(data))):
        assert PACKAGE.with_name(f"fellowship_figure1b_{suffix}.csv").read_text() == as_csv(records)


def test_default_saved_check_does_not_call_optimizer(monkeypatch):
    import src.information_disclosure_replay as replay
    def forbidden(*args, **kwargs):
        raise AssertionError("optimizer or release builder was called")
    monkeypatch.setattr(replay, "conjunction_bounds", forbidden)
    monkeypatch.setattr(replay, "disclose_reference", forbidden)
    assert verify_saved(package(), prediction_path())["status"] == "passed"


def test_panel_a_recomputes_four_runs_and_category_macro_accuracy():
    result = verify_panel_a(prediction_path())
    assert [row["disagreeing_task_verdicts"] for row in result["runs"]] == [10, 31, 41, 30]
    assert [row["tasks"] for row in result["runs"]] == [284, 284, 210, 210]
    assert result["runs"][0]["category_macro_balanced_accuracy_pct"] == pytest.approx(93.12003823607443)
    assert result["runs"][0]["pass_rate_bias_pp"] == pytest.approx(2.112676056338028)


def test_figure_loader_public_fallback_matches_full_local_source(tmp_path, monkeypatch):
    import src.fellowship_pitch_figure as figure
    expected = figure.load_f27_figure_data()
    public_data = tmp_path / "data/derived"
    public_data.mkdir(parents=True)
    (public_data / "judge_predictions.csv").symlink_to(prediction_path())
    reports = tmp_path / "artifacts/reports"
    reports.mkdir(parents=True)
    (reports / PACKAGE.name).symlink_to(PACKAGE)
    monkeypatch.setattr(figure, "ROOT", tmp_path)
    actual = figure.load_f27_figure_data()
    assert actual["disagreement"] == expected["disagreement"]
    assert actual["records"] == expected["records"] == 4916
    assert actual["n_tasks"] == expected["n_tasks"] == 284
    assert [row["width_pp"] for row in actual["stages"]] == pytest.approx([row["width_pp"] for row in expected["stages"]])


@pytest.mark.parametrize("mutation,match", [
    (lambda data: data.update(input_sha256="changed"), "SHA-256"),
    (lambda data: data["orders"][0].update(seed=0), "seed/order"),
    (lambda data: data["releases"][3].update(requested_fraction=0.25), "stage fraction"),
    (lambda data: data["releases"][0].update(solver_certificates=[]), "missing witness"),
    (lambda data: data["releases"][0]["solver_certificates"][0].update(reference_label_witness_bits="2"), "invalid witness bits"),
    (lambda data: data["releases"][0].update(feasible_width_pp=0), "width"),
])
def test_saved_evidence_corruption_fails_closed(mutation, match):
    data = package()
    mutation(data)
    with pytest.raises(AssertionError, match=match):
        verify_saved(data, prediction_path())


def test_fresh_solves_match_every_selected_endpoint():
    result = recompute(package(), prediction_path())
    assert result["status"] == "passed"
    assert result["recomputed_stratum_endpoints"] == 874
