"""Bind reconciliation tools to Ollama or deterministic mock agents."""

from typing import Protocol, Sequence

from langchain_core.messages import AIMessage
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_core.tools import BaseTool

from packages.smartpay_core.workflow.agents.ollama_model import (
    create_ollama_chat_model,
)


class ReconciliationAgent(Protocol):
    def bind_tools(self, tools: Sequence[BaseTool]) -> Runnable: ...


class OllamaReconciliationAgent:
    def __init__(self, model: str | None = None):
        self._model = create_ollama_chat_model(model)

    def bind_tools(self, tools: Sequence[BaseTool]) -> Runnable:
        return self._model.bind_tools(tools)


class MockReconciliationAgent:
    def bind_tools(self, tools: Sequence[BaseTool]) -> Runnable:
        if not tools:
            raise ValueError("At least one matching tool is required.")
        tool_name = tools[0].name

        def create_tool_call(_: object) -> AIMessage:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": tool_name,
                        "args": {},
                        "id": "mock-reconciliation-tool-call",
                        "type": "tool_call",
                    }
                ],
            )

        return RunnableLambda(create_tool_call)
