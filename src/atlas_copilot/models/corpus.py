"""Normalized corpus: the single schema all sources merge into."""

from pydantic import BaseModel, Field

from atlas_copilot.models.document import Document
from atlas_copilot.models.ticket import Ticket


class Corpus(BaseModel):
    """The clean, validated collection Atlas Copilot reasons over."""

    documents: list[Document] = Field(default_factory=list)
    tickets: list[Ticket] = Field(default_factory=list)
