"""The only file that may name a model. Change LLM_FAST to switch models without a code edit."""

import asyncio
import json
import logging
import os
import re

from langchain_openai import ChatOpenAI

log = logging.getLogger(__name__)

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


class AIError(RuntimeError):
    """The model could not help. The message is safe to show to the user."""


async def ask(messages, temperature: float | None = None) -> str:
    """Send messages to the model and return its text, or raise AIError within the time limit."""
    try:
        answer = await asyncio.wait_for(chat_model(temperature).ainvoke(messages), TIMEOUT_SECONDS)
    except TimeoutError as error:
        raise AIError(f"The AI did not answer within {TIMEOUT_SECONDS} seconds. Try again.") from error
    except Exception as error:
        log.exception("AI request failed")
        raise AIError(f"The AI service refused or dropped the request ({type(error).__name__}).") from error
    content = answer.content
    if isinstance(content, list):
        content = "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content).strip()


def read_json(text: str):
    """Read JSON from a model answer, with or without a Markdown fence around it."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise AIError("The AI returned an answer that could not be read. Try again.") from error


async def ask_json(messages, temperature: float | None = 0):
    return read_json(await ask(messages, temperature))
