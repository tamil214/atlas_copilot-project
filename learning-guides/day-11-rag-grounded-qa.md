# Day 11 — Retrieval-Augmented Generation, from First Principles

> **Evolving Project:** Atlas Copilot.
> **Module:** M3 — LLM Engineering.
> **Goal:** Ground answers in the ingested corpus — chunk, embed, store in Chroma, retrieve, augment, generate — and expose it as `POST /ask` with inline citations, surfaced in the chat panel.
> **Prerequisites:** [Day 10 — Prompting as Engineering, Not Art](day-10-prompt-library.md)

---

## Table of Contents

1. [Day Overview](#1-day-overview)
2. [Prerequisites](#2-prerequisites)
3. [Learning Objectives](#3-learning-objectives)
4. [Concept-by-Concept Explanation](#4-concept-by-concept-explanation)
5. [Syntax and Code Examples](#5-syntax-and-code-examples)
6. [Practical Implementation](#6-practical-implementation)
7. [Real-World Use Cases](#7-real-world-use-cases)
8. [Hands-on Exercises](#8-hands-on-exercises)
9. [Mini Project / Daily Assignment](#9-mini-project--daily-assignment)
10. [Interview Preparation](#10-interview-preparation)
11. [Common Mistakes and Best Practices](#11-common-mistakes-and-best-practices)
12. [Daily Revision](#12-daily-revision)
13. [Self-Assessment](#13-self-assessment)
14. [End-of-Day Completion Checklist](#14-end-of-day-completion-checklist)
15. [Machine-Independent Development & Reproducibility](#15-machine-independent-development--reproducibility)
16. [Complete Source Code Listing](#16-complete-source-code-listing)

---

## 1. Day Overview

### What will I learn today?

- **Chunking** — splitting documents into retrievable passages with overlap.
- **Embeddings** — turning text into vectors; deterministic offline vs ONNX MiniLM.
- **Vector store** — Chroma persistent collection, cosine similarity.
- **Retrieve-augment-generate** — retrieve top-k, build context, generate with citations.
- **Grounded Q&A API + UI** — `POST /ask` with citations; clickable sources in the chat panel.

### Why is this topic important?

LLMs answer from memory — confidently wrong. RAG grounds answers in *your* corpus and shows where each answer came from, so users can verify. This is the difference between a chatbot and a knowledge copilot.

### Where is it used in real-world applications?

- Enterprise support copilots (this project).
- Document Q&A, internal search, compliance assistants.
- Any LLM feature that must cite sources and avoid hallucination.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| Chunking strategies | Paragraph/sentence splitting with overlap | Yes |
| Embeddings & cosine similarity | Text → vector → nearest neighbors | Yes |
| Chroma | Embedded vector DB, persistent collections | Yes |
| Versioned prompts (Day 10) | RAG answer prompt | Yes |
| FastAPI endpoints | `/ask` request/response models | Yes |
| React hooks + typed API client | `useAsk`, `askQuestion` | Yes |
| Async offloading | `asyncio.to_thread` for sync Chroma work | Yes |

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Design a chunking strategy that keeps passages meaningful on their own.
2. Choose and configure an embedding function (offline vs model-based).
3. Build a Chroma-backed vector store with metadata and cosine search.
4. Implement the retrieve-augment-generate loop with a relevance threshold.
5. Expose grounded Q&A via `POST /ask` and render citations in React.

---

## 4. Concept-by-Concept Explanation

### 4.1 Chunking

Documents are split into chunks on **paragraph boundaries**, then on **sentence boundaries** when a paragraph exceeds `max_chars`, with a small **overlap** tail carried into the next chunk so context isn't lost at seams. Each chunk carries `document_id`, `document_title`, `source_uri`, and `index` so answers can cite the source.

Guiding question: *How should documents be split so retrieved chunks are meaningful on their own?* — Small enough to be precise, large enough to be self-contained; overlap preserves context.

### 4.2 Embeddings

Text → fixed-dimension vector; cosine similarity measures relevance. Two options:

- **`HashEmbeddingFunction`** — deterministic bag-of-words: tokens hash into buckets, L2-normalized TF vector, stopwords removed. No model download; good for tests/offline.
- **Chroma ONNX MiniLM** — real semantic embeddings; downloads ~80MB on first use. Enabled with `ATLAS_RAG_EMBEDDING=onnx`.

Chroma's `EmbeddingFunction` protocol requires `__call__(input)`, `embed_query`, `embed_documents`, `name()`, `is_legacy()`, and `default_space` — the hash embedder implements all of them.

### 4.3 Vector store

`VectorStore` wraps a Chroma collection (`atlas_documents`) with `hnsw:space=cosine`. `upsert_chunks` stores text + metadata; `search(query, k)` returns top-k `SearchResult`s with `score = 1 - cosine_distance`. Persistent at `ATLAS_VECTOR_DB_PATH` (default `.atlas_vectors/`, gitignored); ephemeral when `path=None` (tests).

### 4.4 Retrieve-augment-generate

`RAGPipeline.ask(question)`:

1. **Retrieve** — `store.search(question, k=rag_top_k)` (offloaded to a thread).
2. **Gate** — if no results or `top_score < rag_min_score` → honest no-answer (`grounded=false`).
3. **Augment** — format context as `[DOC-ID] Title\ntext` blocks; render the versioned `rag_answer_user` prompt.
4. **Generate** — `llm.complete_text(prompt)` (or extractive fallback when no LLM).
5. **Cite** — unique document citations, best score first.

Guiding question: *What could make a retrieved passage look relevant yet lead to a wrong answer?* — Lexical overlap ≠ correctness; the relevance threshold and "answer only from context" instruction mitigate it.

### 4.5 API + UI

`POST /ask` returns `{answer, citations, grounded, top_score}`. `/ingest` re-indexes the corpus automatically. The chat page adds `GroundedChatPanel` (grounded Q&A with clickable sources) alongside the Day 8 streaming free chat.

---

## 5. Syntax and Code Examples

### 5.1 Chunking

```python
@dataclass(frozen=True)
class Chunk:
    id: str
    document_id: str
    document_title: str
    source_uri: str
    text: str
    index: int


def chunk_document(doc: Document, *, max_chars: int = 1000, overlap: int = 150) -> list[Chunk]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", doc.content) if p.strip()]
    units: list[str] = []
    for paragraph in paragraphs:
        units.extend(_split_long(paragraph, max_chars))
    # accumulate units into chunks, carrying an overlap tail at seams
    ...
```

### 5.2 Hash embedding (offline)

```python
class HashEmbeddingFunction:
    default_space = "cosine"

    def is_legacy(self) -> bool:
        return False

    def name(self) -> str:
        return "hash"

    def __call__(self, input: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in input]

    def embed_query(self, input):
        return self(input)

    def embed_documents(self, input):
        return self(input)

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self._dimensions
        for token in _TOKEN_RE.findall(text.lower()):
            if token in _STOPWORDS:
                continue
            index = (
                int.from_bytes(hashlib.blake2b(token.encode(), digest_size=8).digest(), "big")
                % self._dimensions
            )
            vector[index] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]
```

### 5.3 Vector store search

```python
class VectorStore:
    def __init__(self, path=None, *, embedding_function=None, collection="atlas_documents"):
        self._client = (
            chromadb.EphemeralClient()
            if path is None
            else chromadb.PersistentClient(path=str(path))
        )
        kwargs = {"metadata": {"hnsw:space": "cosine"}}
        if embedding_function is not None:
            kwargs["embedding_function"] = embedding_function
        self._collection = self._client.get_or_create_collection(collection, **kwargs)

    def search(self, query: str, *, k: int = 4) -> list[SearchResult]:
        result = self._collection.query(query_texts=[query], n_results=k)
        # score = 1 - cosine distance
        ...
```

### 5.4 RAG pipeline

```python
async def ask(self, question: str) -> AskResult:
    results = await asyncio.to_thread(self._store.search, question, k=self._settings.rag_top_k)
    if not results:
        return AskResult(answer="I don't have any indexed documents...", grounded=False)
    top_score = results[0].score
    if top_score < self._settings.rag_min_score:
        return AskResult(
            answer="I couldn't find relevant information...", grounded=False, top_score=top_score
        )
    context = self._format_context(results)  # [DOC-ID] Title\ntext blocks
    prompt = RAG_ANSWER_USER_V1.render(context=context, question=question)
    answer = (
        await self._llm.complete_text(prompt) if self._llm else self._extractive_answer(results)
    )
    return AskResult(
        answer=answer, citations=self._citations(results), grounded=True, top_score=top_score
    )
```

### 5.5 `/ask` endpoint

```python
@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest) -> AskResponse:
    state: _State = app.state.atlas
    result = await state.rag_pipeline.ask(req.question)
    return AskResponse(
        answer=result.answer,
        citations=[...],
        grounded=result.grounded,
        top_score=round(result.top_score, 4),
    )
```

---

## 6. Practical Implementation

### Project structure (additions)

```
src/atlas_copilot/rag/
├── __init__.py        # exports
├── chunking.py        # Chunk, chunk_document, chunk_corpus
├── embeddings.py      # EmbeddingFunction protocol, HashEmbeddingFunction
├── store.py           # VectorStore (Chroma), SearchResult
└── pipeline.py        # RAGPipeline, AskResult, Citation
tests/test_rag.py
web/src/api/ask.ts
web/src/hooks/useAsk.ts
web/src/components/GroundedChatPanel.tsx
web/src/components/__tests__/GroundedChatPanel.test.tsx
```

Modified: `prompts/chat.py` + `__init__.py` (RAG prompts), `ingest/settings.py` (RAG settings), `api.py` (`/ask`, state, ingest indexing), `web/src/api/schema-types.ts`, `web/src/pages/ChatPage.tsx`, `web/openapi.json` + `schema.d.ts` (regen), `pyproject.toml`/`uv.lock` (chromadb), `.gitignore` (`.atlas_vectors/`).

### Step-by-step

1. **Dependency**: `uv add chromadb`.
2. **Chunking**: `rag/chunking.py`.
3. **Embeddings**: `rag/embeddings.py` (hash, offline).
4. **Store**: `rag/store.py` (Chroma, cosine).
5. **Pipeline**: `rag/pipeline.py` + RAG prompts in `prompts/chat.py`.
6. **API**: settings, `_State` wiring, `/ingest` indexing, `/ask`.
7. **Frontend**: regen schema, `ask.ts`, `useAsk`, `GroundedChatPanel`, `ChatPage`.
8. **Tests**: `test_rag.py` (chunking/store/pipeline/endpoint), `GroundedChatPanel.test.tsx`.
9. **Gates**: ruff/mypy/pytest + web lint/test/build/bundle/coverage.

### Build & verify commands

```powershell
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
cd web; npm run check; npm run test:coverage
```

---

## 7. Real-World Use Cases

- **Enterprise support copilot** — answers from internal docs with citations (this project).
- **Compliance assistants** — answers must cite policy documents.
- **Internal search** — semantic search over wikis/docs.
- **Hallucination guard** — relevance threshold returns "I don't know" instead of guessing.

---

## 8. Hands-on Exercises

1. **Metadata filtering** — add `where={"document_id": ...}` filtering to `store.search` and a `/ask` option to scope to one document.
2. **Hybrid retrieval** — combine vector search with keyword (BM25) search and merge results.
3. **Re-ranking** — retrieve top-20, re-rank with a cross-encoder or LLM, keep top-4.
4. **Chunk size sweep** — run the golden set (Day 10) with different `max_chars`/`overlap` and compare answer quality.
5. **Citation click-through** — make citation chips navigate to the document in the Documents page instead of `source_uri`.
6. **Streaming grounded answers** — stream the `/ask` generation via SSE like `/chat/stream`.
7. **Incremental indexing** — only re-index changed documents on `/ingest` (hash-based diff).

---

## 9. Mini Project / Daily Assignment

**Deliverable:** the RAG pipeline as implemented in §16 — chunking, embeddings, Chroma store, retrieve-augment-generate with citations, `POST /ask`, and the grounded chat UI.

**Acceptance criteria:**

- `rag/` package: chunking, embeddings, store, pipeline.
- `POST /ask` returns `{answer, citations, grounded, top_score}`; no-answer case covered.
- `/ingest` re-indexes the corpus.
- Chat page shows grounded answers with clickable sources.
- Tests: `test_rag.py` (10 tests) + `GroundedChatPanel.test.tsx` (4 tests).
- Python + web gates green; docs updated.

---

## 10. Interview Preparation

**Q: How do you chunk documents for RAG?**
A: Paragraph/sentence boundaries with overlap; size tuned so chunks are self-contained; metadata carried for citations.

**Q: What embedding model do you use?**
A: Trade-off: ONNX MiniLM (semantic, downloads) vs deterministic hash (offline, lexical). Production uses a real model; tests use hash.

**Q: How do you prevent hallucination?**
A: Retrieve-then-generate with "answer only from context"; relevance threshold returns "I don't know"; citations let users verify.

**Q: How do you handle the no-answer case?**
A: If top retrieval score < threshold, return `grounded=false` with an honest message and no citations.

**Q: Why cosine similarity?**
A: Normalized vectors → cosine distance ∈ [0,2]; score = 1 - distance ∈ [0,1]; threshold-able.

**Q: How do you keep the event loop responsive?**
A: Chroma search/upsert is sync → `asyncio.to_thread`; LLM calls are already async.

---

## 11. Common Mistakes and Best Practices

| Mistake | Why it hurts | Fix |
|---|---|---|
| No relevance threshold | Hallucinated answers to unrelated questions | `rag_min_score` gate → honest no-answer |
| Chunks too large/small | Lost context or noisy retrieval | Tune `max_chars`/`overlap`; self-contained chunks |
| Blocking event loop with Chroma | API stalls under load | `asyncio.to_thread` for sync store ops |
| No citations | Users can't verify | Carry document metadata; return citations |
| Real embedding model in tests | Slow, flaky, needs download | Deterministic hash embedder for tests |
| Re-indexing everything every ingest | Wasted work | (Exercise) incremental indexing |

**Best practices:**

- Always cite sources; show `grounded` state to the user.
- Keep the prompt versioned (Day 10) and golden-tested.
- Use cosine space explicitly (`hnsw:space=cosine`).
- Offload sync vector-DB work to threads.

---

## 12. Daily Revision

- [ ] I can explain chunking with overlap and why it matters.
- [ ] I can explain hash vs ONNX embeddings and when to use each.
- [ ] I can explain cosine similarity and the relevance threshold.
- [ ] I can explain the retrieve-augment-generate loop.
- [ ] I can explain how `/ask` returns citations and the no-answer case.
- [ ] All gates green; `/ask` returns grounded answers with citations.

---

## 13. Self-Assessment

| Question | Confidence (1–5) |
|---|---|
| Chunking strategy | |
| Embedding function choice | |
| Chroma vector store | |
| Retrieve-augment-generate | |
| Grounded Q&A API + UI | |

**If any score is ≤ 3:** re-read §4 of this guide, then redo the matching exercise in §8.

---

## 14. End-of-Day Completion Checklist

- [ ] `rag/` package: `chunking.py`, `embeddings.py`, `store.py`, `pipeline.py`, `__init__.py`.
- [ ] RAG prompts in `prompts/chat.py` + exports.
- [ ] Settings: `vector_db_path`, `rag_top_k`, `rag_min_score`, `rag_embedding`.
- [ ] `api.py`: `_State` wiring, `/ingest` indexing, `/ask` endpoint.
- [ ] Frontend: `ask.ts`, `useAsk.ts`, `GroundedChatPanel.tsx`, `ChatPage.tsx`, schema regen.
- [ ] `tests/test_rag.py` (10 tests) + `GroundedChatPanel.test.tsx` (4 tests).
- [ ] Python + web gates green.
- [ ] `README.md` updated; this guide's §16 matches the code.
- [ ] Assignment zip created; changes committed and pushed.

---

## 15. Machine-Independent Development & Reproducibility

- **chromadb** added via `uv add` — pinned in `uv.lock`.
- **Hash embeddings** are deterministic and offline — tests need no model download.
- **ONNX MiniLM** is opt-in (`ATLAS_RAG_EMBEDDING=onnx`) and downloads on first use.
- **Vector DB** persists at `.atlas_vectors/` (gitignored); tests use `tmp_path` + ephemeral client.
- **No real LLM in tests** — pipeline tests use `llm_client=None` (extractive fallback); API tests override the pipeline.
- **Schema regen** is reproducible: `npm run gen:api`.

**New-machine setup:** `uv sync` (pulls chromadb) + `npm install`; nothing else.

---

## 16. Complete Source Code Listing

### File: `src/atlas_copilot/rag/chunking.py`

```python
"""Document chunking for retrieval.

Chunks are split on paragraph boundaries, then on sentences when a paragraph
is too long, with a small character overlap so context isn't lost at seams.
Each chunk carries its source document metadata so answers can cite it.
"""

import re
from dataclasses import dataclass

from atlas_copilot.models import Corpus, Document

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Chunk:
    """A retrievable passage from a document."""

    id: str
    document_id: str
    document_title: str
    source_uri: str
    text: str
    index: int


def _split_long(text: str, max_chars: int) -> list[str]:
    """Split text into pieces of at most ``max_chars`` on sentence boundaries."""
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    current = ""
    for sentence in _SENTENCE_RE.split(text):
        if current and len(current) + len(sentence) + 1 > max_chars:
            pieces.append(current.strip())
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current.strip():
        pieces.append(current.strip())
    # Hard-split any piece still over the limit (no sentence boundaries).
    result: list[str] = []
    for piece in pieces:
        while len(piece) > max_chars:
            result.append(piece[:max_chars].strip())
            piece = piece[max_chars:].strip()
        if piece:
            result.append(piece)
    return result


def chunk_document(
    doc: Document,
    *,
    max_chars: int = 1000,
    overlap: int = 150,
) -> list[Chunk]:
    """Split a document into overlapping chunks."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", doc.content) if p.strip()]
    units: list[str] = []
    for paragraph in paragraphs:
        units.extend(_split_long(paragraph, max_chars))

    chunks: list[Chunk] = []
    current = ""
    index = 0
    for unit in units:
        candidate = f"{current}\n\n{unit}".strip() if current else unit
        if len(candidate) > max_chars and current:
            chunks.append(
                Chunk(
                    id=f"{doc.id}#c{index}",
                    document_id=doc.id,
                    document_title=doc.title,
                    source_uri=doc.source_uri,
                    text=current,
                    index=index,
                )
            )
            index += 1
            # Carry an overlap tail into the next chunk.
            current = (current[-overlap:] + "\n\n" + unit).strip() if overlap else unit
        else:
            current = candidate
    if current.strip():
        chunks.append(
            Chunk(
                id=f"{doc.id}#c{index}",
                document_id=doc.id,
                document_title=doc.title,
                source_uri=doc.source_uri,
                text=current,
                index=index,
            )
        )
    return chunks


def chunk_corpus(corpus: Corpus, **kwargs: int) -> list[Chunk]:
    """Chunk every document in the corpus."""
    return [chunk for doc in corpus.documents for chunk in chunk_document(doc, **kwargs)]
```

### File: `src/atlas_copilot/rag/embeddings.py`

```python
"""Embedding functions for the vector store.

The default is Chroma's ONNX MiniLM embedder (downloads on first use). Tests
and offline runs inject :class:`HashEmbeddingFunction`, a deterministic
bag-of-words embedder that needs no model download.
"""

import hashlib
import math
import re
from typing import Protocol

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Common English stopwords — ignored so unrelated questions don't score high
# on shared function words.
_STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "she",
        "should",
        "so",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    ]
)


class EmbeddingFunction(Protocol):
    """Anything Chroma accepts as an embedding function."""

    def __call__(self, input: list[str]) -> list[list[float]]: ...


class HashEmbeddingFunction:
    """Deterministic bag-of-words embedder (no model download).

    Each token hashes into one of ``dimensions`` buckets; the vector is the
    L2-normalized term-frequency vector. Cosine similarity then approximates
    lexical overlap — good enough for tests and offline development.
    """

    def __init__(self, dimensions: int = 384) -> None:
        self._dimensions = dimensions

    # Chroma's embedding-function protocol requires these.
    default_space = "cosine"

    def is_legacy(self) -> bool:
        return False

    def name(self) -> str:
        return "hash"

    def __call__(self, input: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in input]

    def embed_query(self, input: list[str]) -> list[list[float]]:
        return self(input)

    def embed_documents(self, input: list[str]) -> list[list[float]]:
        return self(input)

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self._dimensions
        for token in _TOKEN_RE.findall(text.lower()):
            if token in _STOPWORDS:
                continue
            digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
            index = int.from_bytes(digest, "big") % self._dimensions
            vector[index] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]
```

### File: `src/atlas_copilot/rag/store.py`

```python
"""Chroma-backed vector store for corpus chunks."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chromadb
from chromadb.api import ClientAPI

from atlas_copilot.rag.chunking import Chunk
from atlas_copilot.rag.embeddings import EmbeddingFunction

COLLECTION_NAME = "atlas_documents"


@dataclass(frozen=True)
class SearchResult:
    """One retrieved chunk with its similarity score."""

    chunk_id: str
    document_id: str
    document_title: str
    source_uri: str
    text: str
    score: float


class VectorStore:
    """Thin wrapper over a Chroma collection of document chunks."""

    def __init__(
        self,
        path: str | Path | None = None,
        *,
        embedding_function: EmbeddingFunction | None = None,
        collection: str = COLLECTION_NAME,
    ) -> None:
        if path is None:
            self._client: ClientAPI = chromadb.EphemeralClient()
        else:
            self._client = chromadb.PersistentClient(path=str(path))
        kwargs: dict[str, Any] = {"metadata": {"hnsw:space": "cosine"}}
        if embedding_function is not None:
            kwargs["embedding_function"] = embedding_function
        self._collection = self._client.get_or_create_collection(collection, **kwargs)

    def count(self) -> int:
        return self._collection.count()

    def upsert_chunks(self, chunks: list[Chunk]) -> int:
        """Insert or replace chunks; returns the number stored."""
        if not chunks:
            return 0
        self._collection.upsert(
            ids=[c.id for c in chunks],
            documents=[c.text for c in chunks],
            metadatas=[
                {
                    "document_id": c.document_id,
                    "document_title": c.document_title,
                    "source_uri": c.source_uri,
                    "chunk_index": c.index,
                }
                for c in chunks
            ],
        )
        return len(chunks)

    def search(self, query: str, *, k: int = 4) -> list[SearchResult]:
        """Return the top-``k`` chunks for ``query`` by cosine similarity."""
        if self._collection.count() == 0:
            return []
        result = self._collection.query(query_texts=[query], n_results=k)
        documents = result.get("documents") or [[]]
        metadatas = result.get("metadatas") or [[]]
        distances = result.get("distances") or [[]]
        ids = result.get("ids") or [[]]

        out: list[SearchResult] = []
        for i, doc_id in enumerate(ids[0]):
            meta = metadatas[0][i] if i < len(metadatas[0]) else {}
            distance = distances[0][i] if i < len(distances[0]) else 1.0
            out.append(
                SearchResult(
                    chunk_id=doc_id,
                    document_id=str(meta.get("document_id", "")),
                    document_title=str(meta.get("document_title", "")),
                    source_uri=str(meta.get("source_uri", "")),
                    text=documents[0][i] if i < len(documents[0]) else "",
                    score=max(0.0, 1.0 - float(distance)),
                )
            )
        return out
```

### File: `src/atlas_copilot/rag/pipeline.py`

```python
"""Retrieve-augment-generate pipeline for grounded Q&A."""

import asyncio
from dataclasses import dataclass, field

from atlas_copilot.ingest.settings import Settings
from atlas_copilot.llm import LLMClient
from atlas_copilot.models import Corpus
from atlas_copilot.prompts.chat import RAG_ANSWER_USER_V1
from atlas_copilot.rag.chunking import chunk_corpus
from atlas_copilot.rag.store import SearchResult, VectorStore


@dataclass(frozen=True)
class Citation:
    """A source cited by an answer."""

    document_id: str
    document_title: str
    source_uri: str
    chunk_id: str
    score: float


@dataclass(frozen=True)
class AskResult:
    """A grounded answer with citations, or an honest no-answer."""

    answer: str
    citations: list[Citation] = field(default_factory=list)
    grounded: bool = False
    top_score: float = 0.0


class RAGPipeline:
    """Indexes the corpus into a vector store and answers grounded questions."""

    def __init__(
        self,
        store: VectorStore,
        llm_client: LLMClient | None,
        settings: Settings,
    ) -> None:
        self._store = store
        self._llm = llm_client
        self._settings = settings

    def index_corpus(self, corpus: Corpus) -> int:
        """Chunk and upsert the corpus; returns the number of chunks stored."""
        chunks = chunk_corpus(corpus)
        return self._store.upsert_chunks(chunks)

    async def ask(self, question: str) -> AskResult:
        """Answer ``question`` from the corpus with citations."""
        k = self._settings.rag_top_k
        results = await asyncio.to_thread(self._store.search, question, k=k)
        if not results:
            return AskResult(
                answer="I don't have any indexed documents to answer from yet.",
                grounded=False,
            )

        top_score = results[0].score
        threshold = self._settings.rag_min_score
        if top_score < threshold:
            return AskResult(
                answer=(
                    "I couldn't find relevant information in the knowledge base "
                    "to answer that question."
                ),
                grounded=False,
                top_score=top_score,
            )

        context = self._format_context(results)
        prompt = RAG_ANSWER_USER_V1.render(context=context, question=question)

        if self._llm is None:
            # No LLM configured — return the retrieved passages as the answer.
            answer = self._extractive_answer(results)
        else:
            answer = await self._llm.complete_text(prompt)

        citations = self._citations(results)
        return AskResult(answer=answer, citations=citations, grounded=True, top_score=top_score)

    @staticmethod
    def _format_context(results: list[SearchResult]) -> str:
        parts = []
        for r in results:
            parts.append(f"[{r.document_id}] {r.document_title}\n{r.text}")
        return "\n\n---\n\n".join(parts)

    @staticmethod
    def _extractive_answer(results: list[SearchResult]) -> str:
        """Fallback answer when no LLM is configured: lead with the top passage."""
        top = results[0]
        return f"Based on {top.document_title}: {top.text.strip()}"

    @staticmethod
    def _citations(results: list[SearchResult]) -> list[Citation]:
        """Unique document citations, best score first."""
        seen: dict[str, Citation] = {}
        for r in results:
            if r.document_id not in seen:
                seen[r.document_id] = Citation(
                    document_id=r.document_id,
                    document_title=r.document_title,
                    source_uri=r.source_uri,
                    chunk_id=r.chunk_id,
                    score=r.score,
                )
        return list(seen.values())
```

### File: `src/atlas_copilot/rag/__init__.py`

```python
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
```

### File: `tests/test_rag.py`

```python
"""Tests for the RAG pipeline: chunking, vector store, ask, and /ask endpoint."""

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from atlas_copilot.api import app
from atlas_copilot.ingest import Settings
from atlas_copilot.models import Corpus, Document
from atlas_copilot.rag import RAGPipeline, VectorStore, chunk_document
from atlas_copilot.rag.embeddings import HashEmbeddingFunction


def _doc(
    doc_id: str = "DOC-1",
    content: str = "The VPN gateway certificate must be renewed monthly.",
) -> Document:
    return Document(id=doc_id, title="VPN Guide", source_uri="file:///vpn.md", content=content)


def _corpus() -> Corpus:
    return Corpus(
        documents=[
            _doc(
                "DOC-1",
                "The VPN gateway certificate must be renewed monthly. Renewal fixes hourly drops.",
            ),
            _doc("DOC-2", "Billing invoices are emailed on the first of each month."),
        ]
    )


def _pipeline(tmp_path: Path) -> RAGPipeline:
    store = VectorStore(tmp_path / "vectors", embedding_function=HashEmbeddingFunction())
    return RAGPipeline(store, None, Settings(rag_min_score=0.05))


class TestChunking:
    def test_short_document_single_chunk(self) -> None:
        chunks = chunk_document(_doc())
        assert len(chunks) == 1
        assert chunks[0].document_id == "DOC-1"
        assert chunks[0].id == "DOC-1#c0"

    def test_long_document_multiple_chunks_with_overlap(self) -> None:
        content = "\n\n".join(
            f"Paragraph {i} about VPN certificates and renewal." for i in range(30)
        )
        chunks = chunk_document(_doc(content=content), max_chars=200, overlap=40)
        assert len(chunks) > 1
        assert all(c.document_id == "DOC-1" for c in chunks)
        assert chunks[0].id != chunks[1].id

    def test_chunk_corpus(self) -> None:
        from atlas_copilot.rag import chunk_corpus

        chunks = chunk_corpus(_corpus())
        assert len(chunks) == 2


class TestVectorStore:
    def test_upsert_and_search(self, tmp_path: Path) -> None:
        store = VectorStore(tmp_path / "v", embedding_function=HashEmbeddingFunction())
        from atlas_copilot.rag import chunk_corpus

        store.upsert_chunks(chunk_corpus(_corpus()))
        assert store.count() == 2
        results = store.search("vpn certificate renewal")
        assert results
        assert results[0].document_id == "DOC-1"
        assert results[0].score > 0

    def test_search_empty_store(self, tmp_path: Path) -> None:
        store = VectorStore(tmp_path / "v", embedding_function=HashEmbeddingFunction())
        assert store.search("anything") == []


class TestRAGPipeline:
    def test_index_and_ask_grounded(self, tmp_path: Path) -> None:
        pipeline = _pipeline(tmp_path)
        pipeline.index_corpus(_corpus())
        result = asyncio.run(pipeline.ask("How often must the VPN certificate be renewed?"))
        assert result.grounded is True
        assert result.citations
        assert result.citations[0].document_id == "DOC-1"
        assert "VPN" in result.answer or "certificate" in result.answer

    def test_ask_no_answer_when_irrelevant(self, tmp_path: Path) -> None:
        pipeline = _pipeline(tmp_path)
        pipeline.index_corpus(_corpus())
        # Unrelated question → low score → honest no-answer.
        result = asyncio.run(pipeline.ask("What is the capital of France?"))
        assert result.grounded is False
        assert "couldn't find" in result.answer.lower() or "don't have" in result.answer.lower()

    def test_ask_empty_store(self, tmp_path: Path) -> None:
        pipeline = _pipeline(tmp_path)
        result = asyncio.run(pipeline.ask("anything"))
        assert result.grounded is False


class TestAskEndpoint:
    def test_ask_returns_citations(self, tmp_path: Path) -> None:
        with TestClient(app) as client:
            state = app.state.atlas
            state.rag_pipeline = _pipeline(tmp_path)
            state.rag_pipeline.index_corpus(_corpus())
            resp = client.post("/ask", json={"question": "vpn certificate renewal"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["grounded"] is True
        assert data["citations"]
        assert data["citations"][0]["document_id"] == "DOC-1"
        assert data["answer"]

    def test_ask_validation_error(self) -> None:
        with TestClient(app) as client:
            resp = client.post("/ask", json={"question": ""})
        assert resp.status_code == 422
```

### File: `web/src/api/ask.ts`

```typescript
import { api, ApiError } from "./client";
import type { AskResponse } from "./schema-types";

/**
 * Ask a grounded question against the ingested corpus.
 * Returns an answer with citations, or an honest no-answer (grounded=false).
 */
export async function askQuestion(question: string): Promise<AskResponse> {
  const { data, error, response } = await api.POST("/ask", {
    body: { question },
  });
  if (error || !data) {
    throw new ApiError(
      "http",
      `Ask request failed with status ${response.status}`,
      response.status,
    );
  }
  return data;
}
```

### File: `web/src/hooks/useAsk.ts`

```typescript
import { useCallback, useState } from "react";

import { askQuestion } from "../api/ask";
import type { AskResponse, CitationOut } from "../api/schema-types";

export interface AskMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: CitationOut[];
  grounded: boolean;
}

export interface UseAskResult {
  messages: AskMessage[];
  input: string;
  setInput: (value: string) => void;
  isLoading: boolean;
  error: string | null;
  send: () => Promise<void>;
  clearError: () => void;
}

let nextId = 0;
function messageId(): string {
  nextId += 1;
  return `m${nextId}`;
}

/**
 * Grounded Q&A state hook: sends questions to POST /ask and keeps the
 * conversation with citations. Errors are surfaced, not thrown.
 */
export function useAsk(): UseAskResult {
  const [messages, setMessages] = useState<AskMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const send = useCallback(async () => {
    const question = input.trim();
    if (!question || isLoading) {
      return;
    }
    setError(null);
    setIsLoading(true);
    setInput("");
    setMessages((prev) => [
      ...prev,
      { id: messageId(), role: "user", content: question, citations: [], grounded: false },
    ]);
    try {
      const result: AskResponse = await askQuestion(question);
      setMessages((prev) => [
        ...prev,
        {
          id: messageId(),
          role: "assistant",
          content: result.answer,
          citations: result.citations,
          grounded: result.grounded,
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ask failed");
      setMessages((prev) => prev.slice(0, -1)); // roll back the optimistic user message
      setInput(question);
    } finally {
      setIsLoading(false);
    }
  }, [input, isLoading]);

  const clearError = useCallback(() => setError(null), []);

  return { messages, input, setInput, isLoading, error, send, clearError };
}
```

### File: `web/src/components/GroundedChatPanel.tsx`

```typescript
import { useRef, useEffect } from "react";

import { useAsk } from "../hooks/useAsk";
import { Button } from "./Button";
import { Card } from "./Card";
import { EmptyState } from "./EmptyState";
import { MessageBubble } from "./MessageBubble";
import { Skeleton } from "./Skeleton";

/**
 * Grounded Q&A panel: answers from POST /ask with clickable source citations.
 * Shows an honest no-answer state when the corpus lacks the information.
 */
export function GroundedChatPanel({ title = "Grounded Q&A" }: { title?: string }) {
  const { messages, input, setInput, isLoading, error, send, clearError } = useAsk();
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView?.({ behavior: "smooth" });
  }, [messages, isLoading]);

  const onSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void send();
  };

  return (
    <Card title={title}>
      <div className="space-y-2 mb-4 max-h-96 overflow-y-auto" aria-live="polite">
        {messages.length === 0 ? (
          <EmptyState
            title="Ask about the knowledge base"
            description="Answers are grounded in your ingested documents and cite their sources."
          />
        ) : (
          messages.map((message) => (
            <div key={message.id}>
              <MessageBubble
                role={message.role}
                content={message.content}
                citations={message.citations.map((c) => c.document_id)}
              />
              {message.role === "assistant" && message.citations.length > 0 ? (
                <div className="-mt-2 mb-3 ml-1 flex flex-wrap gap-2">
                  {message.citations.map((c) => (
                    <a
                      key={c.chunk_id}
                      href={c.source_uri}
                      target="_blank"
                      rel="noreferrer"
                      className="text-xs text-primary hover:underline"
                      title={`score ${c.score.toFixed(2)}`}
                    >
                      {c.document_title} ({c.document_id})
                    </a>
                  ))}
                </div>
              ) : null}
              {message.role === "assistant" && !message.grounded ? (
                <p className="text-xs text-gray-400 -mt-2 mb-3 ml-1">
                  Not grounded in the corpus — no matching sources.
                </p>
              ) : null}
            </div>
          ))
        )}
        {isLoading ? <Skeleton className="h-10 w-2/3" /> : null}
        <div ref={bottomRef} />
      </div>

      {error ? (
        <div role="alert" className="mb-3 flex items-center justify-between text-sm text-red-600">
          <span>{error}</span>
          <Button variant="ghost" onClick={clearError}>
            Dismiss
          </Button>
        </div>
      ) : null}

      <form onSubmit={onSubmit} className="flex gap-2">
        <label htmlFor="ask-input" className="sr-only">
          Ask a question
        </label>
        <input
          id="ask-input"
          type="text"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Ask a question about the knowledge base…"
          disabled={isLoading}
          className="flex-1 rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/40 disabled:opacity-50"
        />
        <Button type="submit" disabled={isLoading || input.trim().length === 0}>
          {isLoading ? "Asking…" : "Ask"}
        </Button>
      </form>
    </Card>
  );
}
```

### File: `web/src/components/__tests__/GroundedChatPanel.test.tsx`

```typescript
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, test, vi } from "vitest";

import { GroundedChatPanel } from "../GroundedChatPanel";

afterEach(() => {
  vi.unstubAllGlobals();
});

function mockAskResponse(body: unknown, status = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
    ),
  );
}

describe("GroundedChatPanel", () => {
  test("shows the empty state initially", () => {
    render(<GroundedChatPanel />);
    expect(screen.getByText("Ask about the knowledge base")).toBeInTheDocument();
  });

  test("sends a question and renders the answer with citations", async () => {
    mockAskResponse({
      answer: "Renew the VPN certificate monthly [DOC-1].",
      citations: [
        {
          document_id: "DOC-1",
          document_title: "VPN Guide",
          source_uri: "file:///vpn.md",
          chunk_id: "DOC-1#c0",
          score: 0.9,
        },
      ],
      grounded: true,
      top_score: 0.9,
    });
    const user = userEvent.setup();
    render(<GroundedChatPanel />);

    await user.type(screen.getByLabelText("Ask a question"), "vpn renewal?");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByText(/Renew the VPN certificate monthly/)).toBeInTheDocument();
    expect(screen.getByText("VPN Guide (DOC-1)")).toBeInTheDocument();
  });

  test("shows the no-answer state when not grounded", async () => {
    mockAskResponse({
      answer: "I couldn't find relevant information in the knowledge base.",
      citations: [],
      grounded: false,
      top_score: 0.1,
    });
    const user = userEvent.setup();
    render(<GroundedChatPanel />);

    await user.type(screen.getByLabelText("Ask a question"), "capital of France?");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByText(/couldn't find relevant information/)).toBeInTheDocument();
    expect(screen.getByText(/Not grounded in the corpus/)).toBeInTheDocument();
  });

  test("shows an error and rolls back on failure", async () => {
    mockAskResponse({ detail: "boom" }, 500);
    const user = userEvent.setup();
    render(<GroundedChatPanel />);

    await user.type(screen.getByLabelText("Ask a question"), "vpn?");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
    // The optimistic user message was rolled back.
    expect(screen.queryByText("vpn?")).not.toBeInTheDocument();
  });
});
```

### File: `web/src/pages/ChatPage.tsx` (Day 11: adds grounded panel)

```typescript
import { GroundedChatPanel } from "../components/GroundedChatPanel";
import { StreamingChatPanel } from "../components/StreamingChatPanel";

/** Chat route: grounded Q&A with citations + free-text streaming chat. */
export function ChatPage() {
  return (
    <div className="space-y-6">
      <h2 className="text-lg font-semibold text-text">Chat</h2>
      <GroundedChatPanel title="Grounded Q&A (from your documents)" />
      <StreamingChatPanel title="Atlas Copilot" />
    </div>
  );
}
```

### File: `src/atlas_copilot/prompts/chat.py` (Day 11: RAG prompts added)

```python
# RAG grounded Q&A prompts.
RAG_ANSWER_SYSTEM_V1 = register(
    Prompt(
        id="rag_answer_system",
        version="1.0.0",
        description="System instruction for grounded RAG answers with citations.",
        template=(
            "You are Atlas Copilot, an enterprise support copilot. "
            "Answer ONLY from the provided context passages. "
            "If the context does not contain the answer, say you don't know. "
            "Cite the source document IDs in square brackets, e.g. [DOC-1]. "
            "Be concise and factual."
        ),
    )
)

RAG_ANSWER_USER_V1 = register(
    Prompt(
        id="rag_answer_user",
        version="1.0.0",
        description="User-turn template for a grounded RAG question.",
        template=(
            "Context passages:\n"
            "{context}\n\n"
            "Question: {question}\n\n"
            "Answer using only the context above, citing document IDs:"
        ),
    )
)
```

### File: `src/atlas_copilot/ingest/settings.py` (Day 11: RAG settings)

```python
    # RAG / vector store
    vector_db_path: str = ".atlas_vectors"
    rag_top_k: int = Field(default=4, ge=1, le=20)
    rag_min_score: float = Field(default=0.25, ge=0.0, le=1.0)
    # "hash" = deterministic offline embedder; "onnx" = Chroma's MiniLM (downloads on first use)
    rag_embedding: Literal["hash", "onnx"] = "hash"
```

### File: `src/atlas_copilot/api.py` (Day 11: /ask + state + ingest indexing)

```python
from atlas_copilot.rag import RAGPipeline, VectorStore
from atlas_copilot.rag.embeddings import HashEmbeddingFunction

# in _State.__init__:
embedding = HashEmbeddingFunction() if self.settings.rag_embedding == "hash" else None
self.vector_store = VectorStore(self.settings.vector_db_path, embedding_function=embedding)
self._configure_llm()
self.rag_pipeline = RAGPipeline(self.vector_store, self.llm_client, self.settings)

# in /ingest, after state.corpus = report.corpus:
await asyncio.to_thread(state.rag_pipeline.index_corpus, state.corpus)


# request/response models:
class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class CitationOut(BaseModel):
    document_id: str
    document_title: str
    source_uri: str
    chunk_id: str
    score: float


class AskResponse(BaseModel):
    answer: str
    citations: list[CitationOut]
    grounded: bool
    top_score: float


# endpoint:
@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest) -> AskResponse:
    state: _State = app.state.atlas
    result = await state.rag_pipeline.ask(req.question)
    return AskResponse(
        answer=result.answer,
        citations=[
            CitationOut(
                document_id=c.document_id,
                document_title=c.document_title,
                source_uri=c.source_uri,
                chunk_id=c.chunk_id,
                score=round(c.score, 4),
            )
            for c in result.citations
        ],
        grounded=result.grounded,
        top_score=round(result.top_score, 4),
    )
```

### Build & verify commands

```powershell
# Python gates
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q

# Web gates
cd web; npm run check; npm run test:coverage

# Regenerate API schema after backend contract changes
cd web; npm run gen:api
```

### Line-by-line highlights

- `chunk_document` splits on paragraphs, then sentences, carrying an `overlap` tail into the next chunk — context survives seams.
- `HashEmbeddingFunction` implements Chroma's full `EmbeddingFunction` protocol (`__call__`, `embed_query`, `embed_documents`, `name`, `is_legacy`, `default_space`) — required by chromadb 1.x.
- Stopword filtering keeps unrelated questions from scoring high on shared function words.
- `VectorStore` forces `hnsw:space=cosine` so `score = 1 - distance` is a true cosine similarity.
- `RAGPipeline.ask` gates on `rag_min_score` → honest no-answer; offloads sync Chroma search to a thread.
- `_extractive_answer` is the no-LLM fallback — the pipeline still works without an API key.
- `useAsk` rolls back the optimistic user message on error and restores the input — same pattern as `useChat`.
- `GroundedChatPanel` renders citations as clickable links to `source_uri` and shows a "Not grounded" note when `grounded=false`.
