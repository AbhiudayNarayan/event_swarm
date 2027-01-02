import re
from pathlib import Path

import pytest

import llm

BACKEND = Path(__file__).parent.parent


def payload(model):
    from langchain_core.messages import HumanMessage

    return model._get_request_payload([HumanMessage("hi")])


def test_default_model_gets_temperature_only_with_reasoning_off(monkeypatch):
    monkeypatch.delenv("LLM_FAST", raising=False)
    monkeypatch.delenv("LLM_REASONING_EFFORT", raising=False)
    sent = payload(llm.chat_model(temperature=0.2))
    assert sent["model"] == llm.DEFAULT_MODEL
    assert sent["reasoning_effort"] == "none"
    assert sent["temperature"] == 0.2


def test_temperature_is_dropped_when_the_model_reasons(monkeypatch):
    monkeypatch.setenv("LLM_REASONING_EFFORT", "low")
    sent = payload(llm.chat_model(temperature=0.2))
    assert sent["reasoning_effort"] == "low"
    assert "temperature" not in sent


def test_environment_changes_the_model(monkeypatch):
    monkeypatch.setenv("LLM_FAST", "some-other-model")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "default")
    sent = payload(llm.chat_model(temperature=0))
    assert sent["model"] == "some-other-model"
    assert "reasoning_effort" not in sent


APP_FILES = [
    path
    for folder in (".", "agents", "tools")
    for path in sorted((BACKEND / folder).glob("*.py"))
    if path.name != "llm.py" and not path.name.startswith("test_")
]


@pytest.mark.parametrize("path", APP_FILES, ids=lambda p: p.name)
def test_model_names_live_in_one_file(path):
    assert not re.search(
        r"\b(gpt-\d|o\d-|claude-|gemini-)[\w.-]*|ChatOpenAI\(",
        path.read_text(encoding="utf-8"),
        re.IGNORECASE,
    )
