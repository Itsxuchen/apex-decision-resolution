from __future__ import annotations

import pytest

from src import verify_public_results as public
from src.verify_public_results import verify


def test_public_proposal_headlines_reproduce() -> None:
    result = verify()
    assert result["total_criteria"] == 4916
    assert set(result["runs"]) == {
        "DR Gemini 3.1 Pro",
        "DR Qwen-plus",
        "AC Qwen-plus",
        "AC DeepSeek v4-pro",
    }
    assert result["conditional_lp"]["adjacent_orderings_unidentified"] == 6


def test_prediction_parser_rejects_duplicate_identity(tmp_path):
    path = tmp_path / "duplicate.csv"
    header = "run,task_id,criterion_index,gold,prediction,category\n"
    row = "judge,t1,0,True,False,category\n"
    path.write_text(header + row + row)
    with pytest.raises(ValueError, match="duplicate"):
        public.load_predictions(path)


def test_prediction_parser_does_not_invent_binary_labels(tmp_path):
    path = tmp_path / "invalid.csv"
    path.write_text("run,task_id,criterion_index,gold,prediction,category\n"
                    "judge,t1,0,True,unknown,category\n")
    with pytest.raises(ValueError, match="non-binary"):
        public.load_predictions(path)


def test_verifier_executes_resolution_algorithm_not_only_saved_json(monkeypatch):
    def executed(**kwargs):
        assert kwargs["population_size"] == 480
        assert kwargs["budgets"] == (0.4, 0.6, 0.8)
        raise RuntimeError("resolution calculation executed")
    monkeypatch.setattr(public, "build_decision_resolution_curve", executed)
    with pytest.raises(RuntimeError, match="calculation executed"):
        public.verify()
