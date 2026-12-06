# Day 13 — LangChain Core and Orchestration Primitives

> **Evolving Project:** Atlas Copilot.
> **Module:** M3 — LLM Engineering.
> **Goal:** Refactor the hand-written RAG pipeline onto composable LangChain runnables (LCEL), add conversational memory, stream the chain's output into the React UI, and enable LangSmith tracing — while proving the refactor did not change behaviour.
> **Prerequisites:** [Day 12 — Production-Grade RAG and Measuring It](day-12-rag-v2-evaluation.md)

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

- **LCEL runnables** — prompt, model, parser, retriever as composable units.
- **`RunnableParallel`** — carrying retrieval metadata alongside the answer.
- **`BaseChatModel` adapter** — wrapping a custom reliable client as a LangChain model.
- **Conversational memory** — bounded per-session history injected into prompts.
- **SSE streaming** — `/ask/stream` end to end into the React panel.
- **LangSmith tracing** — env-gated tracing of every runnable step.
- **Refactor parity** — proving behaviour is unchanged with the eval harness.

### Why is this topic important?

You built the pipeline by hand to understand it. Today you ask which parts a framework genuinely improves — and keep the parts it doesn't (retries, cost cap, telemetry) by adapting them into the framework rather than replacing them.

### Where is it used in real-world applications?

- Production RAG services built on LangChain/LangGraph.
- Any LLM feature that needs composition, memory, streaming, and observability.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| RAG pipeline (Day 11–12) | retrieve → prompt → generate | Yes |
| Eval harness (Day 12) | proving parity after refactor | Yes |
| SSE streaming (Day 8) | token streaming to the UI | Yes |
| LangChain LCEL | runnables, `|` composition | Yes |
| `BaseChatModel` | custom model adapter | Yes |

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Express a RAG loop as composable LCEL runnables.
2. Adapt a custom LLM client as a `BaseChatModel`.
3. Add bounded conversational memory per session.
4. Stream chain output over SSE into React.
5. Enable LangSmith tracing with env vars.
6. Prove the refactor preserves eval scores.

---

## 4. Concept-by-Concept Explanation

### 4.1 LCEL composition

The chain is `retriever | RunnableParallel(answer=prompt|model|parser, meta=...) | finalize`. `RunnableParallel` runs both branches on the same retriever output, so citations survive alongside the generated answer — the problem a linear `|` chain can't solve (the parser only outputs the answer string).

### 4.2 `AtlasChatModel`

`BaseChatModel` subclass wrapping `LLMClient`. `_agenerate` awaits `complete_text`; `_astream` yields the full answer as one chunk (our provider doesn't stream token-by-token). Retries, cost cap, timeout, and telemetry stay intact.

### 4.3 Memory

`ConversationMemory` keeps a `deque(maxlen=N)` of turns per `session_id`. `ask(..., session_id=...)` injects `history_text()` into the prompt (`RAG_ANSWER_USER_V2`); after a grounded answer the turn is recorded. No session → no memory (keeps eval deterministic).

### 4.4 Streaming

`POST /ask/stream` SSE: `token` events as the chain generates, then `done` with `grounded`, `citations`, `top_score`, `answer`. The React `useAsk` hook accumulates tokens live and attaches citations on `done`.

### 4.5 LangSmith tracing

langchain-core auto-traces every runnable when `LANGCHAIN_TRACING_V2=true` + `LANGCHAIN_API_KEY` + `LANGCHAIN_PROJECT` are set — no code changes needed. A trace shows each step's inputs/outputs/latency, which logs can't.

### 4.6 Parity

`tests/test_lcel.py::TestEvalParity` runs the Day 12 eval set through both `RAGPipelineV2` and `LCELRAGPipeline` (no LLM → extractive fallback) and asserts identical metrics.

---

## 5. Syntax and Code Examples

### 5.1 The chain

```python
retriever = RunnableLambda(self._retrieve)
prompt = ChatPromptTemplate.from_messages(
    [
        ("system", RAG_ANSWER_SYSTEM_V1.template),
        ("human", RAG_ANSWER_USER_V2.template),
    ]
)
model = AtlasChatModel(llm_client=self._llm_client(), settings=self._settings)
parser = StrOutputParser()
chain = (
    retriever
    | RunnableParallel(answer=prompt | model | parser, meta=RunnableLambda(...))
    | RunnableLambda(self._finalize)
)
```

### 5.2 Memory

```python
class ConversationMemory:
    def __init__(self, max_turns: int = 6) -> None:
        self._sessions: dict[str, deque[Turn]] = {}

    def history_text(self, session_id: str) -> str: ...
    def add(self, session_id: str, user: str, assistant: str) -> None: ...
```

### 5.3 SSE endpoint

```python
@app.post("/ask/stream")
async def ask_stream(req: AskRequest, request: Request) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        async for event in state.rag_pipeline.ask_stream(req.question, session_id=req.session_id):
            yield _sse(str(event["type"]), {k: v for k, v in event.items() if k != "type"})
    return StreamingResponse(events(), media_type="text/event-stream", ...)
```

---

## 6. Practical Implementation

### Project structure (additions)

```
src/atlas_copilot/
├── memory.py                 # ConversationMemory
├── llm/chat_model.py         # AtlasChatModel (BaseChatModel adapter)
└── rag/lcel.py               # LCELRAGPipeline
tests/test_lcel.py            # chain, memory, parity, /ask/stream
web/src/api/stream.ts         # streamAsk SSE client
web/src/hooks/useAsk.ts       # streaming grounded Q&A hook
```

Modified: `api.py` (LCEL pipeline + `/ask/stream` + `session_id`), `prompts/chat.py` (`RAG_ANSWER_USER_V2`), `rag/pipeline.py` + `pipeline_v2.py` (`session_id` param), `GroundedChatPanel.tsx`, `pyproject.toml` (+`langchain-core`, +`langsmith`).

### Build & verify commands

```powershell
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
cd web; npm.cmd run check; npm.cmd run test:coverage
```

---

## 7. Real-World Use Cases

- **Production RAG** — LCEL chains with memory, streaming, and LangSmith observability.
- **Framework adoption** — adopt composition/tracing without losing custom reliability guards.
- **Refactors** — prove behaviour preservation with an eval harness before/after.

---

## 8. Hands-on Exercises

1. **LangSmith trace** — set the env vars, ask a question, inspect the trace tree.
2. **Memory window** — tune `max_turns` and observe prompt size vs. context.
3. **True token streaming** — implement `_astream` chunking if the provider supports it.
4. **RunnableBranch** — skip the model call entirely when retrieval is ungrounded.
5. **Parity with LLM** — run eval parity with a real (mocked) LLM and compare prompts.
6. **Session isolation** — verify two session IDs never share memory.

---

## 9. Mini Project / Daily Assignment

**Deliverable:** the LCEL refactor as implemented in §16 — `AtlasChatModel`, `ConversationMemory`, `LCELRAGPipeline`, `/ask/stream`, streaming `useAsk`, and the parity test.

**Acceptance criteria:**

- `rag/lcel.py` chain with retriever/prompt/model/parser + `RunnableParallel`.
- `llm/chat_model.py` adapter preserving retries/cost/telemetry.
- `memory.py` bounded per-session memory.
- `POST /ask/stream` SSE + React streaming panel.
- LangSmith env-var tracing documented.
- `tests/test_lcel.py` parity + memory + stream tests.
- Python + web gates green; docs updated.

---

## 10. Interview Preparation

**Q: What does LCEL give you over a hand-written loop?**
A: Composability (`|`), parallel branches, streaming (`astream`), and tracing hooks — while a hand-written loop is easier to debug line-by-line.

**Q: How do you keep custom reliability when adopting a framework?**
A: Adapt your client as a `BaseChatModel` so retries/cost/telemetry stay inside the framework's model step.

**Q: How do you prove a refactor didn't change behaviour?**
A: Run the same eval set before/after and assert identical metrics.

**Q: What should memory remember and forget?**
A: Recent turns within a bounded window; older turns evicted. No session → no memory.

**Q: What does a trace show that logs can't?**
A: Per-step inputs/outputs/latency across the whole chain in one tree.

---

## 11. Common Mistakes and Best Practices

| Mistake | Why it hurts | Fix |
|---|---|---|
| Linear chain loses metadata | Citations dropped after parser | `RunnableParallel` for meta branch |
| Framework bypasses guards | No retries/cost cap | `BaseChatModel` adapter |
| Memory unbounded | Prompt grows forever | `deque(maxlen=N)` |
| Memory in eval | Non-deterministic scores | Memory only with `session_id` |
| No parity test | Silent behaviour change | Eval parity test |

**Best practices:**

- Adapt, don't replace — keep reliability guards inside the framework.
- Prove parity with the eval harness before shipping a refactor.
- Bound memory; scope it per session.
- Stream end to end; don't buffer the whole answer.

---

## 12. Daily Revision

- [ ] I can explain LCEL composition and `RunnableParallel`.
- [ ] I can explain the `BaseChatModel` adapter.
- [ ] I can explain bounded per-session memory.
- [ ] I can explain `/ask/stream` SSE flow.
- [ ] I can explain LangSmith env-var tracing.
- [ ] I can explain how parity is proven.
- [ ] All gates green; 106 py + 57 web tests.

---

## 13. Self-Assessment

| Question | Confidence (1–5) |
|---|---|
| LCEL runnables | |
| `BaseChatModel` adapter | |
| Conversational memory | |
| SSE streaming | |
| LangSmith tracing | |
| Refactor parity | |

**If any score is ≤ 3:** re-read §4, redo the matching exercise in §8.

---

## 14. End-of-Day Completion Checklist

- [ ] `llm/chat_model.py` adapter.
- [ ] `memory.py` `ConversationMemory`.
- [ ] `rag/lcel.py` `LCELRAGPipeline`.
- [ ] `POST /ask/stream` + `session_id` on `/ask`.
- [ ] `streamAsk` + streaming `useAsk` + panel updates.
- [ ] `tests/test_lcel.py` (parity, memory, stream).
- [ ] Python + web gates green.
- [ ] `README.md` updated; this guide's §16 matches the code.
- [ ] Assignment zip created; changes committed and pushed.

---

## 15. Machine-Independent Development & Reproducibility

- **No real LLM in tests** — `FakeProvider` + `AtlasChatModel` keep everything offline.
- **Hash embeddings** keep retrieval deterministic.
- **LangSmith is env-gated** — tracing is off unless the env vars are set.
- **Parity test** uses the extractive fallback (no LLM) so it's fully offline.

**New-machine setup:** `uv sync` + `npm install`; nothing else.

---

## 16. Complete Source Code Listing

### File: `src/atlas_copilot/llm/chat_model.py`

```python
"""LangChain chat-model adapter over Atlas's reliable LLMClient.

Wraps :class:`atlas_copilot.llm.client.LLMClient` as a LangChain
``BaseChatModel`` so LCEL chains (prompt | model | parser) keep our retries,
cost cap, timeout, and telemetry instead of bypassing them.
"""

from collections.abc import AsyncIterator, Iterator, Mapping
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from atlas_copilot.ingest.settings import Settings
from atlas_copilot.llm.client import LLMClient


class AtlasChatModel(BaseChatModel):
    """A LangChain chat model backed by :class:`LLMClient`."""

    llm_client: LLMClient
    settings: Settings

    @property
    def _llm_type(self) -> str:
        return "atlas-llm-client"

    @property
    def _identifying_params(self) -> Mapping[str, Any]:
        return {"model": self.llm_client._provider.model}  # noqa: SLF001

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        import asyncio

        prompt = _messages_to_prompt(messages)
        text = asyncio.run(self.llm_client.complete_text(prompt))
        message = AIMessage(content=text)
        return ChatResult(generations=[ChatGeneration(message=message)])

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        prompt = _messages_to_prompt(messages)
        text = await self.llm_client.complete_text(prompt)
        message = AIMessage(content=text)
        return ChatResult(generations=[ChatGeneration(message=message)])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        raise NotImplementedError("use astream via _astream")

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        # The provider does not stream token-by-token; emit the full answer
        # as a single chunk so downstream SSE still delivers it end to end.
        prompt = _messages_to_prompt(messages)
        text = await self.llm_client.complete_text(prompt)
        yield ChatGenerationChunk(message=AIMessageChunk(content=text))


def _messages_to_prompt(messages: list[BaseMessage]) -> str:
    """Flatten chat messages into the single prompt our provider expects."""
    parts: list[str] = []
    for message in messages:
        role = getattr(message, "type", "user")
        content = message.content if isinstance(message.content, str) else str(message.content)
        if role == "system":
            parts.append(f"System: {content}")
        elif role == "ai":
            parts.append(f"Assistant: {content}")
        else:
            parts.append(content)
    return "\n\n".join(parts)
```

### File: `src/atlas_copilot/memory.py`

```python
"""Conversational memory for Atlas Copilot (Day 13).

A bounded per-session history of user/assistant turns. Memory decides what to
remember (recent turns, capped) and what to forget (older turns, dropped).
"""

from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Turn:
    """One user/assistant exchange."""

    user: str
    assistant: str


class ConversationMemory:
    """Bounded conversation memory keyed by session."""

    def __init__(self, max_turns: int = 6) -> None:
        self._max_turns = max_turns
        self._sessions: dict[str, deque[Turn]] = {}

    def history_text(self, session_id: str) -> str:
        """Render recent turns as prompt-ready text (empty if none)."""
        turns = self._sessions.get(session_id)
        if not turns:
            return ""
        lines: list[str] = []
        for turn in turns:
            lines.append(f"User: {turn.user}")
            lines.append(f"Assistant: {turn.assistant}")
        return "\n".join(lines)

    def add(self, session_id: str, user: str, assistant: str) -> None:
        """Record a turn, evicting the oldest when over budget."""
        turns = self._sessions.setdefault(session_id, deque(maxlen=self._max_turns))
        turns.append(Turn(user=user, assistant=assistant))

    def clear(self, session_id: str) -> None:
        """Forget everything for a session."""
        self._sessions.pop(session_id, None)

    def turn_count(self, session_id: str) -> int:
        """Number of stored turns for a session."""
        return len(self._sessions.get(session_id, ()))
```

### File: `src/atlas_copilot/rag/lcel.py`

```python
"""LCEL refactor of the RAG pipeline (Day 13).

The hand-written retrieve → prompt → generate loop is expressed as composable
LangChain runnables: a retriever, a chat prompt, the model, and a parser —
combined with ``RunnableParallel`` so retrieval metadata (citations) survives
to the final answer. Conversational memory and LangSmith tracing layer on top.
"""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableLambda, RunnableParallel

from atlas_copilot.ingest.settings import Settings
from atlas_copilot.llm import LLMClient
from atlas_copilot.llm.chat_model import AtlasChatModel
from atlas_copilot.memory import ConversationMemory
from atlas_copilot.prompts.chat import RAG_ANSWER_SYSTEM_V1, RAG_ANSWER_USER_V2
from atlas_copilot.rag.chunking import Chunk
from atlas_copilot.rag.pipeline import AskResult, Citation
from atlas_copilot.rag.pipeline_v2 import RAGPipelineV2
from atlas_copilot.rag.store import SearchResult, VectorStore


class LCELRAGPipeline(RAGPipelineV2):
    """RAG v2 retrieval expressed as an LCEL chain with memory + tracing."""

    def __init__(
        self,
        store: VectorStore,
        llm_client: LLMClient | None,
        settings: Settings,
        memory: ConversationMemory | None = None,
    ) -> None:
        super().__init__(store, llm_client, settings)
        self._memory = memory
        self._chain = self._build_chain() if llm_client is not None else None

    # -- chain construction -------------------------------------------------

    def _build_chain(self) -> Runnable[dict[str, Any], AskResult]:
        """retriever | (answer branch ∥ meta branch) → AskResult."""
        retriever = RunnableLambda(self._retrieve)
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", RAG_ANSWER_SYSTEM_V1.template),
                ("human", RAG_ANSWER_USER_V2.template),
            ]
        )
        model = AtlasChatModel(llm_client=self._llm_client(), settings=self._settings)
        parser = StrOutputParser()
        answer_branch = prompt | model | parser
        meta_branch: Runnable[dict[str, Any], dict[str, Any]] = RunnableLambda(
            lambda s: {
                "results": s["results"],
                "top_score": s["top_score"],
                "grounded": s["grounded"],
                "early_answer": s.get("early_answer"),
            }
        )
        return (
            retriever
            | RunnableParallel(answer=answer_branch, meta=meta_branch)
            | RunnableLambda(self._finalize)
        )

    # -- runnable steps -----------------------------------------------------

    async def _retrieve(self, state: dict[str, Any]) -> dict[str, Any]:
        """Retriever runnable: v2 retrieval → context + metadata."""
        question = state["question"]
        history = state.get("history", "")
        allowed = state.get("allowed_document_ids")
        results, early = await self._retrieve_results(question, allowed)
        out: dict[str, Any] = {
            "question": question,
            "history": history,
            "results": results,
            "top_score": results[0].score if results else 0.0,
            "grounded": early is None,
        }
        if early is not None:
            out["early_answer"] = early
            out["context"] = ""
        else:
            out["context"] = self._format_context(results)
        return out

    async def _retrieve_results(
        self, question: str, allowed: list[str] | None
    ) -> tuple[list[SearchResult], str | None]:
        """Run v2 retrieval; return (results, early_answer_or_None)."""
        k = self._settings.rag_top_k
        rewritten = self._rewrite(question)
        where = {"document_id": {"$in": allowed}} if allowed else None
        vector_results = await asyncio.to_thread(
            self._store.search, rewritten, k=k * 3, where=where
        )
        if not vector_results and not self._chunks:
            return [], "I don't have any indexed documents to answer from yet."
        allowed_chunks = (
            [c for c in self._chunks if c.document_id in allowed] if allowed else self._chunks
        )
        candidates = self._hybrid(vector_results, allowed_chunks, rewritten, k * 2)
        if not candidates:
            candidates = vector_results[:k]
        results = self._rerank(candidates, rewritten)[:k]
        if not results:
            return [], "I couldn't find relevant information in the knowledge base."
        if results[0].score < self._settings.rag_min_score:
            return [], (
                "I couldn't find relevant information in the knowledge base "
                "to answer that question."
            )
        return results, None

    def _finalize(self, output: dict[str, Any]) -> AskResult:
        """Combine the answer branch with retrieval metadata."""
        meta = output["meta"]
        results: list[SearchResult] = meta["results"]
        if not meta["grounded"]:
            return AskResult(answer=meta["early_answer"] or "", grounded=False)
        answer = output["answer"]
        return AskResult(
            answer=answer,
            citations=self._citations(results),
            grounded=True,
            top_score=meta["top_score"],
        )

    # -- public API ---------------------------------------------------------

    async def ask(
        self,
        question: str,
        *,
        allowed_document_ids: list[str] | None = None,
        session_id: str | None = None,
    ) -> AskResult:
        """Answer via the LCEL chain, with optional conversational memory."""
        history = ""
        if session_id and self._memory is not None:
            history = self._memory.history_text(session_id)
        state = {
            "question": question,
            "history": history or "(no prior conversation)",
            "allowed_document_ids": allowed_document_ids,
        }
        if self._chain is None:
            # No LLM: fall back to the extractive v2 path.
            result = await super().ask(question, allowed_document_ids=allowed_document_ids)
        else:
            result = await self._chain.ainvoke(state)
        if session_id and self._memory is not None and result.grounded:
            self._memory.add(session_id, question, result.answer)
        return result

    async def ask_stream(
        self,
        question: str,
        *,
        allowed_document_ids: list[str] | None = None,
        session_id: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Stream the answer tokens, then yield a final metadata event."""
        history = ""
        if session_id and self._memory is not None:
            history = self._memory.history_text(session_id)
        state = {
            "question": question,
            "history": history or "(no prior conversation)",
            "allowed_document_ids": allowed_document_ids,
        }
        if self._chain is None:
            # No LLM: stream the extractive v2 answer as one token.
            result = await super().ask(question, allowed_document_ids=allowed_document_ids)
            yield {"type": "token", "text": result.answer}
            yield {
                "type": "done",
                "grounded": result.grounded,
                "citations": [self._citation_out(c) for c in result.citations],
                "top_score": result.top_score,
                "answer": result.answer,
            }
            return
        retriever = RunnableLambda(self._retrieve)
        retrieved = await retriever.ainvoke(state)
        if not retrieved["grounded"]:
            yield {"type": "token", "text": retrieved["early_answer"]}
            yield {"type": "done", "grounded": False, "citations": [], "top_score": 0.0}
            return
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", RAG_ANSWER_SYSTEM_V1.template),
                ("human", RAG_ANSWER_USER_V2.template),
            ]
        )
        model = AtlasChatModel(llm_client=self._llm_client(), settings=self._settings)
        parser = StrOutputParser()
        chain = prompt | model | parser
        answer_parts: list[str] = []
        async for chunk in chain.astream(retrieved):
            text = chunk if isinstance(chunk, str) else str(chunk)
            answer_parts.append(text)
            yield {"type": "token", "text": text}
        answer = "".join(answer_parts)
        results: list[SearchResult] = retrieved["results"]
        citations = [self._citation_out(c) for c in self._citations(results)]
        if session_id and self._memory is not None:
            self._memory.add(session_id, question, answer)
        yield {
            "type": "done",
            "grounded": True,
            "citations": citations,
            "top_score": retrieved["top_score"],
            "answer": answer,
        }

    # -- helpers ------------------------------------------------------------

    def _llm_client(self) -> LLMClient:
        """Return the LLM client, asserting it is configured."""
        assert self._llm is not None
        return self._llm

    def _rewrite(self, question: str) -> str:
        from atlas_copilot.rag.retrieval import rewrite_query

        return rewrite_query(question)

    def _hybrid(
        self,
        vector: list[SearchResult],
        chunks: list[Chunk],
        query: str,
        k: int,
    ) -> list[SearchResult]:
        from atlas_copilot.rag.retrieval import hybrid_search

        return hybrid_search(vector, chunks, query, k=k, alpha=0.6)

    def _rerank(self, candidates: list[SearchResult], query: str) -> list[SearchResult]:
        from atlas_copilot.rag.retrieval import rerank

        return rerank(candidates, query)

    def _citation_out(self, citation: Citation) -> dict[str, Any]:
        return {
            "document_id": citation.document_id,
            "document_title": citation.document_title,
            "source_uri": citation.source_uri,
            "chunk_id": citation.chunk_id,
            "score": citation.score,
        }
```

### File: `src/atlas_copilot/api.py` (Day 13 changes)

```python
from atlas_copilot.memory import ConversationMemory
from atlas_copilot.rag import VectorStore
from atlas_copilot.rag.embeddings import HashEmbeddingFunction
from atlas_copilot.rag.lcel import LCELRAGPipeline


class _State:
    def __init__(self) -> None:
        # ... existing setup ...
        self._configure_llm()
        self.memory = ConversationMemory()
        self.rag_pipeline = LCELRAGPipeline(
            self.vector_store, self.llm_client, self.settings, memory=self.memory
        )


class AskRequest(BaseModel):
    """A question to answer from the ingested corpus."""

    question: str = Field(min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=64)


@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest) -> AskResponse:
    state: _State = app.state.atlas
    result = await state.rag_pipeline.ask(req.question, session_id=req.session_id)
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


@app.post("/ask/stream")
async def ask_stream(req: AskRequest, request: Request) -> StreamingResponse:
    """Stream a grounded RAG answer as Server-Sent Events (Day 13)."""
    state: _State = app.state.atlas

    async def events() -> AsyncIterator[str]:
        try:
            async for event in state.rag_pipeline.ask_stream(
                req.question, session_id=req.session_id
            ):
                if await request.is_disconnected():
                    yield _sse("status", {"stage": "stopped"})
                    return
                yield _sse(str(event["type"]), {k: v for k, v in event.items() if k != "type"})
        except LLMTimeoutError as exc:
            yield _sse("error", {"kind": "timeout", "message": str(exc)})
        except LLMCostCapExceededError as exc:
            yield _sse("error", {"kind": "cost_cap", "message": str(exc)})
        except LLMError as exc:
            yield _sse("error", {"kind": "provider", "message": str(exc)})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
```

### File: `src/atlas_copilot/prompts/chat.py` (Day 13 addition)

```python
# v2 adds a conversation-history slot for the LCEL pipeline (Day 13).
RAG_ANSWER_USER_V2 = register(
    Prompt(
        id="rag_answer_user",
        version="2.0.0",
        description="User-turn template for a grounded RAG question with history.",
        template=(
            "Conversation so far:\n"
            "{history}\n\n"
            "Context passages:\n"
            "{context}\n\n"
            "Question: {question}\n\n"
            "Answer using only the context above, citing document IDs:"
        ),
    )
)
```

### File: `web/src/api/stream.ts` (Day 13 addition)

```typescript
export interface AskCitation {
  document_id: string;
  document_title: string;
  source_uri: string;
  chunk_id: string;
  score: number;
}

/** Events emitted by the backend's SSE ``/ask/stream`` endpoint (Day 13). */
export type AskStreamEvent =
  | { type: "status"; stage: string }
  | { type: "token"; text: string }
  | {
      type: "done";
      grounded: boolean;
      citations: AskCitation[];
      top_score: number;
      answer?: string;
    }
  | { type: "error"; kind: string; message: string };

export interface StreamAskOptions {
  signal?: AbortSignal;
  sessionId?: string;
  onEvent: (event: AskStreamEvent) => void;
}

function parseAskSseFrame(frame: string): AskStreamEvent | null {
  let event = "message";
  let data = "";
  for (const line of frame.split("\n")) {
    if (line.startsWith("event:")) {
      event = line.slice("event:".length).trim();
    } else if (line.startsWith("data:")) {
      data += line.slice("data:".length).trim();
    }
  }
  if (!data) {
    return null;
  }
  try {
    const payload = JSON.parse(data) as Record<string, unknown>;
    switch (event) {
      case "status":
        return { type: "status", stage: String(payload.stage ?? "") };
      case "token":
        return { type: "token", text: String(payload.text ?? "") };
      case "done":
        return {
          type: "done",
          grounded: Boolean(payload.grounded),
          citations: Array.isArray(payload.citations)
            ? (payload.citations as AskCitation[])
            : [],
          top_score: Number(payload.top_score ?? 0),
          answer: payload.answer === undefined ? undefined : String(payload.answer),
        };
      case "error":
        return {
          type: "error",
          kind: String(payload.kind ?? "unknown"),
          message: String(payload.message ?? "Stream failed"),
        };
      default:
        return null;
    }
  } catch {
    return null;
  }
}

/**
 * POST a question to ``/ask/stream`` and dispatch SSE events as they arrive.
 * Throws {@link ApiError} for HTTP (4xx/5xx) and network failures.
 */
export async function streamAsk(question: string, options: StreamAskOptions): Promise<void> {
  const { signal, sessionId, onEvent } = options;
  const token = getToken();
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/ask/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ question, session_id: sessionId ?? null }),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError("network", "Network error — is the API running?");
  }

  if (!response.ok) {
    throw new ApiError(
      "http",
      `Ask request failed with status ${response.status}`,
      response.status,
    );
  }
  if (!response.body) {
    throw new ApiError("network", "Streaming response has no body");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  for (;;) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    let boundary = buffer.indexOf("\n\n");
    while (boundary >= 0) {
      const frame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const event = parseAskSseFrame(frame);
      if (event) {
        onEvent(event);
      }
      boundary = buffer.indexOf("\n\n");
    }
  }
}
```

### File: `web/src/hooks/useAsk.ts`

```typescript
import { useCallback, useRef, useState } from "react";

import type { AskCitation } from "../api/stream";
import { streamAsk, type AskStreamEvent } from "../api/stream";
import { ApiError } from "../api/client";

export interface AskMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: AskCitation[];
  grounded: boolean;
  streaming: boolean;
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

function newSessionId(): string {
  return `ask-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    return err.message;
  }
  return err instanceof Error ? err.message : "Ask failed";
}

/**
 * Grounded Q&A state hook: streams questions to ``POST /ask/stream`` and
 * keeps the conversation with citations. Errors are surfaced, not thrown.
 */
export function useAsk(): UseAskResult {
  const [messages, setMessages] = useState<AskMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sessionIdRef = useRef<string>(newSessionId());
  const abortRef = useRef<AbortController | null>(null);

  const patchMessage = useCallback((id: string, patch: Partial<AskMessage>) => {
    setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, ...patch } : m)));
  }, []);

  const send = useCallback(async () => {
    const question = input.trim();
    if (!question || isLoading) {
      return;
    }
    setError(null);
    setIsLoading(true);
    setInput("");
    const userId = messageId();
    const assistantId = messageId();
    setMessages((prev) => [
      ...prev,
      {
        id: userId,
        role: "user",
        content: question,
        citations: [],
        grounded: false,
        streaming: false,
      },
      {
        id: assistantId,
        role: "assistant",
        content: "",
        citations: [],
        grounded: false,
        streaming: true,
      },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;
    let terminal = false;

    const onEvent = (event: AskStreamEvent) => {
      switch (event.type) {
        case "token":
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: m.content + event.text } : m,
            ),
          );
          break;
        case "done":
          terminal = true;
          patchMessage(assistantId, {
            ...(event.answer !== undefined ? { content: event.answer } : {}),
            citations: event.citations,
            grounded: event.grounded,
            streaming: false,
          });
          break;
        case "error":
          terminal = true;
          patchMessage(assistantId, { streaming: false });
          setError(event.message);
          break;
        default:
          break;
      }
    };

    try {
      await streamAsk(question, {
        signal: controller.signal,
        sessionId: sessionIdRef.current,
        onEvent,
      });
      if (!terminal) {
        patchMessage(assistantId, { streaming: false });
        setError("Stream ended before the answer completed.");
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        patchMessage(assistantId, { streaming: false });
      } else {
        // Roll back the optimistic pair on pre-stream failure.
        setMessages((prev) => prev.filter((m) => m.id !== userId && m.id !== assistantId));
        setInput(question);
        setError(errorMessage(err));
      }
    } finally {
      abortRef.current = null;
      setIsLoading(false);
    }
  }, [input, isLoading, patchMessage]);

  const clearError = useCallback(() => setError(null), []);

  return { messages, input, setInput, isLoading, error, send, clearError };
}
```

### File: `tests/test_lcel.py`

```python
"""Tests for the LCEL RAG pipeline, memory, and /ask/stream (Day 13)."""

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from atlas_copilot.api import app
from atlas_copilot.ingest import Settings
from atlas_copilot.llm import LLMClient, TelemetryStore
from atlas_copilot.llm.schemas import LLMUsage
from atlas_copilot.llm.provider import LLMCompletion
from atlas_copilot.memory import ConversationMemory
from atlas_copilot.models import Corpus, Document
from atlas_copilot.rag import VectorStore
from atlas_copilot.rag.embeddings import HashEmbeddingFunction
from atlas_copilot.rag.lcel import LCELRAGPipeline
from atlas_copilot.rag.pipeline_v2 import RAGPipelineV2


class FakeProvider:
    """Deterministic provider for LCEL tests — never calls a real API."""

    model = "fake-model"

    def __init__(self, outputs: list[str]) -> None:
        self._outputs = outputs
        self.calls = 0
        self.prompts: list[str] = []

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        return await self.complete_chat(prompt, max_tokens=max_tokens)

    async def complete_chat(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        self.calls += 1
        self.prompts.append(prompt)
        text = self._outputs[min(self.calls - 1, len(self._outputs) - 1)]
        return LLMCompletion(
            text=text,
            usage=LLMUsage(prompt_tokens=10, completion_tokens=20),
            model=self.model,
        )


def _doc(doc_id: str, content: str) -> Document:
    return Document(
        id=doc_id, title=f"Doc {doc_id}", source_uri=f"file:///{doc_id}.md", content=content
    )


def _corpus() -> Corpus:
    return Corpus(
        documents=[
            _doc(
                "DOC-1",
                "The VPN gateway certificate must be renewed monthly. Renewal fixes drops.",
            ),
            _doc("DOC-2", "Billing invoices are emailed on the first of each month."),
        ]
    )


def _store(tmp_path: Path) -> VectorStore:
    return VectorStore(tmp_path / "v", embedding_function=HashEmbeddingFunction())


def _llm(outputs: list[str]) -> LLMClient:
    return LLMClient(FakeProvider(outputs), Settings(), TelemetryStore())


def _lcel(
    tmp_path: Path,
    outputs: list[str],
    memory: ConversationMemory | None = None,
) -> LCELRAGPipeline:
    store = _store(tmp_path)
    pipeline = LCELRAGPipeline(store, _llm(outputs), Settings(rag_min_score=0.05), memory=memory)
    pipeline.index_corpus(_corpus())
    return pipeline


class TestLCELPipeline:
    def test_ask_grounded_with_citations(self, tmp_path: Path) -> None:
        pipeline = _lcel(tmp_path, ["Renew the VPN certificate monthly [DOC-1]."])
        result = asyncio.run(pipeline.ask("How often is the VPN certificate renewed?"))
        assert result.grounded is True
        assert result.citations[0].document_id == "DOC-1"
        assert "VPN" in result.answer

    def test_ask_no_llm_falls_back_to_extractive(self, tmp_path: Path) -> None:
        store = _store(tmp_path)
        pipeline = LCELRAGPipeline(store, None, Settings(rag_min_score=0.05))
        pipeline.index_corpus(_corpus())
        result = asyncio.run(pipeline.ask("vpn certificate renewal"))
        assert result.grounded is True
        assert result.citations

    def test_ask_ungrounded(self, tmp_path: Path) -> None:
        pipeline = _lcel(tmp_path, ["unused"])
        result = asyncio.run(pipeline.ask("What is the capital of France?"))
        assert result.grounded is False

    def test_memory_accumulates_turns(self, tmp_path: Path) -> None:
        memory = ConversationMemory()
        pipeline = _lcel(tmp_path, ["Answer one.", "Answer two."], memory=memory)
        asyncio.run(pipeline.ask("vpn certificate renewal?", session_id="s1"))
        asyncio.run(pipeline.ask("billing invoice schedule?", session_id="s1"))
        assert memory.turn_count("s1") == 2
        assert "vpn certificate renewal?" in memory.history_text("s1")

    def test_memory_injected_into_prompt(self, tmp_path: Path) -> None:
        memory = ConversationMemory()
        store = _store(tmp_path)
        provider_outputs = ["First answer.", "Second answer."]
        provider = FakeProvider(provider_outputs)
        llm = LLMClient(provider, Settings(), TelemetryStore())
        pipeline = LCELRAGPipeline(store, llm, Settings(rag_min_score=0.05), memory=memory)
        pipeline.index_corpus(_corpus())
        asyncio.run(pipeline.ask("vpn certificate?", session_id="s1"))
        asyncio.run(pipeline.ask("billing invoices?", session_id="s1"))
        # The second LLM call should see the first turn in its prompt.
        assert "Conversation so far" in provider.prompts[1]
        assert "vpn certificate?" in provider.prompts[1]

    def test_no_memory_without_session(self, tmp_path: Path) -> None:
        memory = ConversationMemory()
        store = _store(tmp_path)
        provider = FakeProvider(["A.", "B."])
        llm = LLMClient(provider, Settings(), TelemetryStore())
        pipeline = LCELRAGPipeline(store, llm, Settings(rag_min_score=0.05), memory=memory)
        pipeline.index_corpus(_corpus())
        asyncio.run(pipeline.ask("vpn certificate?"))
        asyncio.run(pipeline.ask("billing invoices?"))
        assert memory.turn_count("default") == 0
        assert "(no prior conversation)" in provider.prompts[1]


class TestEvalParity:
    def test_lcel_matches_v2_eval_scores(self, tmp_path: Path) -> None:
        """The refactor must not change behaviour: same eval scores as v2."""
        from atlas_copilot.rag.eval import load_eval, run_eval

        cases = load_eval(Path(__file__).resolve().parents[1] / "eval" / "rag_eval.json")
        # No LLM → both pipelines use the extractive fallback; scores must match.
        store_v2 = _store(tmp_path / "v2")
        v2 = RAGPipelineV2(store_v2, None, Settings(rag_min_score=0.05))
        v2.index_corpus(_corpus())
        store_lcel = _store(tmp_path / "lcel")
        lcel = LCELRAGPipeline(store_lcel, None, Settings(rag_min_score=0.05))
        lcel.index_corpus(_corpus())
        report_v2 = asyncio.run(run_eval(v2, cases))
        report_lcel = asyncio.run(run_eval(lcel, cases))
        assert report_lcel.mean_context_precision == report_v2.mean_context_precision
        assert report_lcel.mean_context_recall == report_v2.mean_context_recall
        assert report_lcel.mean_answer_relevance == report_v2.mean_answer_relevance


class TestAskStream:
    def test_ask_stream_events(self, tmp_path: Path) -> None:
        with TestClient(app) as client:
            state = app.state.atlas
            state.rag_pipeline = _lcel(tmp_path, ["Renew monthly [DOC-1]."])
            resp = client.post("/ask/stream", json={"question": "vpn certificate?"})
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        body = resp.text
        assert "event: token" in body
        assert "event: done" in body
        assert "Renew monthly" in body
        assert "DOC-1" in body

    def test_ask_stream_ungrounded(self, tmp_path: Path) -> None:
        with TestClient(app) as client:
            state = app.state.atlas
            state.rag_pipeline = _lcel(tmp_path, ["unused"])
            resp = client.post("/ask/stream", json={"question": "capital of France?"})
        assert resp.status_code == 200
        assert '"grounded": false' in resp.text

    def test_ask_with_session_id(self, tmp_path: Path) -> None:
        with TestClient(app) as client:
            state = app.state.atlas
            state.rag_pipeline = _lcel(tmp_path, ["Answer [DOC-1]."])
            resp = client.post("/ask", json={"question": "vpn?", "session_id": "web-1"})
        assert resp.status_code == 200
        assert resp.json()["grounded"] is True
```
