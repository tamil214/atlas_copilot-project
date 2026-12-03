"""Prompt construction for Atlas Copilot LLM calls."""

import json

from atlas_copilot.llm.schemas import TicketSummary
from atlas_copilot.models import Ticket


def ticket_summary_prompt(ticket: Ticket) -> str:
    """Build the prompt used to summarize a support ticket."""
    schema = json.dumps(TicketSummary.model_json_schema(), indent=2)
    return f"""Summarize the following support ticket for Atlas Copilot.

Return ONLY a JSON object that conforms to this schema:
{schema}

Rules:
- severity must be one of: low, medium, high, critical.
- category must be a short lowercase label such as "authentication" or "billing".
- entities must be a list of named things mentioned in the ticket.
- summary must be one concise paragraph.

Ticket:
ID: {ticket.id}
Title: {ticket.title}
Requester: {ticket.requester}
Priority: {ticket.priority.value}
Status: {ticket.status.value}
Description:
{ticket.description}
"""
