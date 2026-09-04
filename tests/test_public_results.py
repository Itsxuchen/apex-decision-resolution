from __future__ import annotations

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

