"""Retrieval-augmented generation over the Atlas corpus.

Chunking, embedding, vector storage (Chroma), and the retrieve-augment-
generate loop behind ``POST /ask``.
"""

from atlas_copilot.rag.chunking import Chunk, chunk_corpus, chunk_document
from atlas_copilot.rag.pipeline import AskResult, RAGPipeline
from atlas_copilot.rag.store import SearchResult, VectorStore

__all__ = [
    "AskResult",
    "Chunk",
    "RAGPipeline",
    "SearchResult",
    "VectorStore",
    "chunk_corpus",
    "chunk_document",
]
