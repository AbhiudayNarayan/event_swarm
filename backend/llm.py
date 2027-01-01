"""The only file that may name a model. Change LLM_FAST to switch models without a code edit."""

import os

from langchain_openai import ChatOpenAI

DEFAULT_MODEL = "gpt-6-luna"
TIMEOUT_SECONDS = 60


def model_name() -> str:
    return os.getenv("LLM_FAST", "").strip() or DEFAULT_MODEL


def chat_model(temperature: float | None = None) -> ChatOpenAI:
    """Return the chat model.

    The default model reasons before it answers and rejects `temperature` while it does, so
    reasoning is off unless LLM_REASONING_EFFORT says otherwise. Set that variable to "default"
    for a model that does not know the parameter at all.
    """
    effort = os.getenv("LLM_REASONING_EFFORT", "").strip().lower() or "none"
    options = {}
    if effort != "default":
        options["reasoning_effort"] = effort
    if temperature is not None and effort in ("none", "default"):
        options["temperature"] = temperature
    return ChatOpenAI(model=model_name(), timeout=TIMEOUT_SECONDS, max_retries=1, **options)
