"""LLM integration: providers, schemas, reliable client, telemetry."""

from atlas_copilot.llm.client import LLMClient
from atlas_copilot.llm.prompts import ticket_summary_prompt
from atlas_copilot.llm.provider import LLMCompletion, LLMProvider, OpenAICompatibleProvider
from atlas_copilot.llm.schemas import LLMUsage, TicketSummary
from atlas_copilot.llm.telemetry import LLMCallRecord, TelemetryStore

__all__ = [
    "LLMCallRecord",
    "LLMClient",
    "LLMCompletion",
    "LLMProvider",
    "LLMUsage",
    "OpenAICompatibleProvider",
    "TelemetryStore",
    "TicketSummary",
    "ticket_summary_prompt",
]
