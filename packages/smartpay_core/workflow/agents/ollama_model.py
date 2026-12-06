"""Create configured Ollama chat models for workflow agents."""

import os

from langchain_ollama import ChatOllama


def create_ollama_chat_model(model: str | None = None) -> ChatOllama:
    model_name = model or os.environ.get("SMARTPAY_OLLAMA_MODEL", "llama3.1")
    return ChatOllama(model=model_name, temperature=0)
