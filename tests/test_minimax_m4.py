import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from promptqc.parser import parse_prompt
from promptqc.rules.llm_judge import LLMJudgeRule
from promptqc.rules.tokens import compute_token_budget


@pytest.mark.parametrize(
    ("model", "context"), [("MiniMax-M4", 1_000_000), ("MiniMax-M2.5", 204_000)]
)
def test_context_budget(model, context):
    budget = compute_token_budget(parse_prompt("Summarize the document."), model)
    assert budget.context_window == context
    assert budget.tokens_remaining == context - budget.total_tokens


@pytest.mark.parametrize("model", ["MiniMax-M4", "MiniMax-M2.5"])
def test_judge_request(monkeypatch, model):
    message = SimpleNamespace(content='{"issues": []}')
    complete = Mock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=message)]))
    monkeypatch.setitem(sys.modules, "litellm", SimpleNamespace(completion=complete))
    monkeypatch.setenv("MINIMAX_API_KEY", "test-only")

    issues = LLMJudgeRule(f"minimax/{model}").check(parse_prompt("Summarize the document."), None)
    assert issues == []
    complete.assert_called_once()
    request = complete.call_args.kwargs
    assert request["model"] == f"openai/{model}"
    assert request["api_base"] == "https://api.minimax.io/v1"
    assert request["api_key"] == "test-only"
    assert "JSON" in request["messages"][0]["content"]
    if model == "MiniMax-M4":
        assert "temperature" not in request
        assert "response_format" not in request
    else:
        assert request["temperature"] == 0.1
        assert request["response_format"] == {"type": "json_object"}
