"""Prompt construction for Atlas Copilot LLM calls.

Prompts now live in the versioned ``atlas_copilot.prompts`` library; this
module keeps the historical import path working.
"""

from atlas_copilot.models import Ticket
from atlas_copilot.prompts.ticket_summary import ticket_summary_prompt as _render


def ticket_summary_prompt(ticket: Ticket) -> str:
    """Build the prompt used to summarize a support ticket."""
    return _render(ticket)
