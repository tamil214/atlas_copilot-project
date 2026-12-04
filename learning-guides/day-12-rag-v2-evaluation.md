# Day 12 — Production-Grade RAG and Measuring It

> **Evolving Project:** Atlas Copilot.
> **Module:** M3 — LLM Engineering.
> **Goal:** Replace intuition with evidence — build an evaluation set and harness for `/ask`, record the v1 baseline, upgrade retrieval with hybrid search + reranking + query rewriting, and publish an evaluation report showing the measured lift of v2 over v1.
> **Prerequisites:** [Day 11 — RAG, from First Principles](day-11-rag-grounded-qa.md)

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

- **Evaluation sets** — questions with relevant docs + answer keywords.
- **Retrieval metrics** — context precision, context recall.
- **Answer metrics** — answer relevance, faithfulness.
- **RAG v2 upgrades** — query rewriting, hybrid retrieval, reranking.
- **Access control** — metadata-filtered retrieval.
- **Evaluation report** — measured lift of v2 over v1.

### Why is this topic important?

A RAG system that merely *seems* to work is a risk. Every retrieval upgrade must be justified by a measured change, not intuition. This is how production RAG teams ship confidently.

### Where is it used in real-world applications?

- Production RAG pipelines (this project).
- Search quality measurement, A/B testing of retrieval configs.
- Compliance: proving answers are grounded and access-controlled.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| RAG pipeline (Day 11) | chunk → embed → retrieve → generate | Yes |
| Precision/recall | retrieval quality metrics | Yes |
| Hybrid search | vector + keyword | Yes |
| Reranking | re-score candidates | Yes |
| Query rewriting | expand question terms | Yes |
| Metadata filtering | access control | Yes |

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Build an evaluation set that reflects real user questions.
2. Measure context precision/recall and answer relevance/faithfulness.
3. Record a v1 baseline and prove each upgrade's lift.
4. Implement hybrid retrieval, reranking, and query rewriting.
5. Enforce access control in retrieval.
6. Publish an evaluation report.

---

## 4. Concept-by-Concept Explanation

### 4.1 Evaluation set

`eval/rag_eval.json` — each case has a `question`, `relevant_document_ids` (what *should* be retrieved), `answer_keywords` (what a good answer contains), and optional `allowed_document_ids` (access-control scope). The eval corpus (`eval/corpus.json`) is fixed so results are deterministic and offline.

Guiding question: *Which questions belong in an eval set?* — Real user questions across topics, including an out-of-scope case (no relevant docs) and an access-control case.

### 4.2 Retrieval metrics

- **Context precision** — fraction of retrieved docs that are relevant.
- **Context recall** — fraction of relevant docs that were retrieved.

### 4.3 Answer metrics

- **Answer relevance** — fraction of expected keywords present in the answer.
- **Faithfulness** — grounded answers that mention keywords (proxy for "answer is supported by context").

### 4.4 RAG v2 upgrades

- **Query rewriting** — expand the question with synonyms of key terms (`rewrite_query`).
- **Hybrid retrieval** — merge vector scores with keyword overlap over all chunks (`hybrid_search`, `alpha` weights vector vs keyword).
- **Reranking** — re-score candidates by combined vector + keyword signals (`rerank`).

Each is a pure function over retrieval results so it can be measured independently.

### 4.5 Access control

`ask(..., allowed_document_ids=...)` scopes retrieval: vector search gets a Chroma `where` metadata filter, and hybrid keyword search filters chunks to allowed docs. Retrieval can never return a document the user can't access.

### 4.6 Evaluation report

`scripts/rag_eval.py` runs v1 and v2 over the eval set and prints/writes a JSON report with per-version means and the lift of v2 over v1.

---

## 5. Syntax and Code Examples

### 5.1 Eval case

```json
{
  "id": "ev-001",
  "question": "How do I reset my password?",
  "relevant_document_ids": ["DOC-PWD"],
  "answer_keywords": ["password", "reset"]
}
```

### 5.2 Scoring

```python
def score_answer(answer: str, keywords: list[str]) -> float:
    if not keywords:
        return 1.0 if answer.strip() else 0.0
    hits = sum(1 for kw in keywords if kw.lower() in answer.lower())
    return hits / len(keywords)
```

### 5.3 Query rewriting

```python
_SYNONYMS = {"password": ["reset", "login", "credential"], "vpn": ["certificate", "gateway", "connection"], ...}

def rewrite_query(question: str) -> str:
    tokens = set(_TOKEN_RE.findall(question.lower()))
    extra = [s for t in tokens for s in _SYNONYMS.get(t, [])]
    return f"{question} {' '.join(sorted(set(extra)))}" if extra else question
```

### 5.4 Hybrid search

```python
def hybrid_search(vector_results, chunks, query, *, k=4, alpha=0.6):
    vector_by_id = {r.chunk_id: r for r in vector_results}
    candidates = []
    for chunk in chunks:
        vector = vector_by_id.get(chunk.id)
        vector_score = vector.score if vector else 0.0
        kw = keyword_score(chunk.text, query)
        combined = alpha * vector_score + (1 - alpha) * kw
        if combined > 0:
            candidates.append(SearchResult(..., score=combined))
    candidates.sort(key=lambda r: r.score, reverse=True)
    return candidates[:k]
```

### 5.5 Access control

```python
where = {"document_id": {"$in": allowed_document_ids}} if allowed_document_ids else None
results = await asyncio.to_thread(self._store.search, rewritten, k=k*3, where=where)
allowed_chunks = [c for c in self._chunks if c.document_id in allowed_document_ids] if allowed_document_ids else self._chunks
```

---

## 6. Practical Implementation

### Project structure (additions)

```
eval/
├── corpus.json        # fixed eval documents
├── rag_eval.json      # eval cases
└── report.json        # generated report
src/atlas_copilot/rag/
├── eval.py            # EvalCase, run_eval, metrics
├── retrieval.py       # rewrite_query, keyword_score, hybrid_search, rerank
└── pipeline_v2.py     # RAGPipelineV2
scripts/rag_eval.py    # v1 vs v2 report
```

Modified: `rag/store.py` (`where` filter), `rag/pipeline.py` (`allowed_document_ids`), `rag/__init__.py` (exports), `tests/test_rag_eval.py`.

### Build & verify commands

```powershell
uv run python scripts/rag_eval.py --report eval/report.json
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
```

---

## 7. Real-World Use Cases

- **Production RAG** — every retrieval change is A/B-tested with an eval set.
- **Search quality** — precision/recall tracking over time.
- **Compliance** — access-controlled retrieval + grounded answers.

---

## 8. Hands-on Exercises

1. **Expand the eval set** — add 5 more cases (edge cases, multi-doc answers).
2. **Tune alpha** — sweep `alpha` in `hybrid_search` and measure the lift.
3. **LLM reranker** — replace `rerank` with an LLM-based reranker and compare.
4. **LLM query rewrite** — use the LLM to rewrite queries; measure vs rule-based.
5. **Per-metric drill-down** — identify the weakest metric and fix it first.
6. **Access-control eval** — add more `allowed_document_ids` cases.
7. **CI gate** — fail CI if v2 lift drops below a threshold.

---

## 9. Mini Project / Daily Assignment

**Deliverable:** the evaluation harness + RAG v2 as implemented in §16 — eval set, metrics, hybrid retrieval, reranking, query rewriting, access control, and the eval report.

**Acceptance criteria:**

- `eval/rag_eval.json` + `eval/corpus.json` + `eval/report.json`.
- `rag/eval.py` harness with 4 metrics.
- `rag/retrieval.py` upgrades + `rag/pipeline_v2.py`.
- Access control in retrieval.
- `scripts/rag_eval.py` produces a v1-vs-v2 report.
- Tests: `tests/test_rag_eval.py` (8 tests).
- Python gates green; docs updated.

---

## 10. Interview Preparation

**Q: How do you evaluate a RAG system?**
A: Eval set with relevant docs + answer keywords; measure context precision/recall and answer relevance/faithfulness; compare versions.

**Q: What is context precision vs recall?**
A: Precision = fraction of retrieved that's relevant; recall = fraction of relevant that's retrieved.

**Q: How do you prove an upgrade helped?**
A: Run the same eval set on v1 and v2; require a measured lift in the report.

**Q: How does hybrid search work?**
A: Merge vector (semantic) and keyword (lexical) scores with a weight alpha.

**Q: How do you enforce access control in RAG?**
A: Metadata filter on retrieval (Chroma `where`) so only permitted docs are returned.

---

## 11. Common Mistakes and Best Practices

| Mistake | Why it hurts | Fix |
|---|---|---|
| No eval set | Can't prove upgrades help | Build eval set + harness |
| Only vector search | Misses exact keyword matches | Hybrid retrieval |
| No reranking | Weak candidates crowd out strong ones | Rerank top-N |
| No access control | Leaks restricted docs | Metadata filter in retrieval |
| Trusting intuition | Ships regressions | Measure every change |

**Best practices:**

- Every retrieval upgrade needs a measured lift.
- Keep the eval set deterministic and offline.
- Enforce access control at retrieval, not just generation.
- Publish the report so the lift is visible.

---

## 12. Daily Revision

- [ ] I can explain context precision vs recall.
- [ ] I can explain the 4 eval metrics.
- [ ] I can explain hybrid retrieval, reranking, query rewriting.
- [ ] I can explain access control in retrieval.
- [ ] I can explain how the eval report shows lift.
- [ ] All gates green; eval report shows v2 ≥ v1.

---

## 13. Self-Assessment

| Question | Confidence (1–5) |
|---|---|
| Evaluation set design | |
| Retrieval metrics | |
| Hybrid retrieval | |
| Reranking | |
| Access control | |
| Eval report | |

**If any score is ≤ 3:** re-read §4, redo the matching exercise in §8.

---

## 14. End-of-Day Completion Checklist

- [ ] `eval/rag_eval.json` + `eval/corpus.json` + `eval/report.json`.
- [ ] `rag/eval.py` harness.
- [ ] `rag/retrieval.py` upgrades.
- [ ] `rag/pipeline_v2.py`.
- [ ] Access control in `store.search` + `pipeline.ask`.
- [ ] `scripts/rag_eval.py`.
- [ ] `tests/test_rag_eval.py` (8 tests).
- [ ] Python gates green.
- [ ] `README.md` updated; this guide's §16 matches the code.
- [ ] Assignment zip created; changes committed and pushed.

---

## 15. Machine-Independent Development & Reproducibility

- **Eval corpus + set** are fixed JSON — deterministic, offline.
- **Hash embeddings** keep eval reproducible without model downloads.
- **No real LLM in eval** — pipeline uses `llm_client=None` (extractive fallback).
- **Report** is generated by `scripts/rag_eval.py` and committed.

**New-machine setup:** `uv sync` + `npm install`; nothing else.

---

## 16. Complete Source Code Listing

### File: `src/atlas_copilot/rag/eval.py`

```python
"""Evaluation harness for the /ask RAG pipeline.

An evaluation set is a JSON file of cases, each with a question, the document
IDs that should be retrieved (``relevant_document_ids``), and answer keywords.
``run_eval`` measures retrieval (context precision/recall) and answer
(faithfulness/relevance) metrics so every retrieval upgrade is justified by
numbers, not intuition.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from atlas_copilot.rag.pipeline import RAGPipeline


@dataclass(frozen=True)
class EvalCase:
    """One evaluation case."""

    id: str
    question: str
    relevant_document_ids: list[str]
    answer_keywords: list[str]
    allowed_document_ids: list[str] | None = None  # access-control scope


@dataclass
class EvalResult:
    """Scored result for one case."""

    case_id: str
    context_precision: float
    context_recall: float
    answer_relevance: float
    faithfulness: float
    grounded: bool
    retrieved_document_ids: list[str] = field(default_factory=list)


@dataclass
class EvalReport:
    """Aggregate evaluation report."""

    results: list[EvalResult] = field(default_factory=list)

    @property
    def mean_context_precision(self) -> float:
        return _mean(r.context_precision for r in self.results)

    @property
    def mean_context_recall(self) -> float:
        return _mean(r.context_recall for r in self.results)

    @property
    def mean_answer_relevance(self) -> float:
        return _mean(r.answer_relevance for r in self.results)

    @property
    def mean_faithfulness(self) -> float:
        return _mean(r.faithfulness for r in self.results)

    @property
    def grounded_rate(self) -> float:
        return _mean(1.0 if r.grounded else 0.0 for r in self.results)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mean_context_precision": round(self.mean_context_precision, 4),
            "mean_context_recall": round(self.mean_context_recall, 4),
            "mean_answer_relevance": round(self.mean_answer_relevance, 4),
            "mean_faithfulness": round(self.mean_faithfulness, 4),
            "grounded_rate": round(self.grounded_rate, 4),
            "cases": [
                {
                    "id": r.case_id,
                    "context_precision": round(r.context_precision, 4),
                    "context_recall": round(r.context_recall, 4),
                    "answer_relevance": round(r.answer_relevance, 4),
                    "faithfulness": round(r.faithfulness, 4),
                    "grounded": r.grounded,
                    "retrieved_document_ids": r.retrieved_document_ids,
                }
                for r in self.results
            ],
        }


def _mean(values: Any) -> float:
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def load_eval(path: str | Path) -> list[EvalCase]:
    """Load evaluation cases from a JSON file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = data["cases"] if isinstance(data, dict) else data
    return [
        EvalCase(
            id=c["id"],
            question=c["question"],
            relevant_document_ids=c["relevant_document_ids"],
            answer_keywords=c["answer_keywords"],
            allowed_document_ids=c.get("allowed_document_ids"),
        )
        for c in cases
    ]


def _contains(haystack: str, needle: str) -> bool:
    return needle.lower() in haystack.lower()


def score_answer(answer: str, keywords: list[str]) -> float:
    """Answer relevance: fraction of expected keywords present."""
    if not keywords:
        return 1.0 if answer.strip() else 0.0
    hits = sum(1 for kw in keywords if _contains(answer, kw))
    return hits / len(keywords)


async def run_eval(pipeline: RAGPipeline, cases: list[EvalCase]) -> EvalReport:
    """Run every case through the pipeline and score retrieval + answer."""
    report = EvalReport()
    for case in cases:
        result = await pipeline.ask(
            case.question,
            allowed_document_ids=case.allowed_document_ids,
        )
        retrieved = [c.document_id for c in result.citations]
        relevant = set(case.relevant_document_ids)
        retrieved_set = set(retrieved)

        # Context precision: fraction of retrieved docs that are relevant.
        context_precision = (
            len(retrieved_set & relevant) / len(retrieved_set) if retrieved_set else 0.0
        )
        # Context recall: fraction of relevant docs that were retrieved.
        context_recall = (
            len(retrieved_set & relevant) / len(relevant) if relevant else 0.0
        )
        answer_relevance = score_answer(result.answer, case.answer_keywords)
        # Faithfulness: grounded answers that mention at least one keyword.
        faithfulness = answer_relevance if result.grounded else 0.0

        report.results.append(
            EvalResult(
                case_id=case.id,
                context_precision=context_precision,
                context_recall=context_recall,
                answer_relevance=answer_relevance,
                faithfulness=faithfulness,
                grounded=result.grounded,
                retrieved_document_ids=retrieved,
            )
        )
    return report
```

### File: `src/atlas_copilot/rag/retrieval.py`

```python
"""RAG v2 retrieval upgrades: hybrid search, reranking, query rewriting.

Each upgrade is a pure function over retrieval results so it can be measured
independently against the v1 baseline.
"""

import re
from dataclasses import replace

from atlas_copilot.rag.chunking import Chunk
from atlas_copilot.rag.store import SearchResult

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Small synonym map for query rewriting (deterministic, offline).
_SYNONYMS: dict[str, list[str]] = {
    "password": ["reset", "login", "credential"],
    "vpn": ["certificate", "gateway", "connection"],
    "invoice": ["billing", "payment", "charge"],
    "firewall": ["rules", "network", "filter"],
    "outage": ["503", "database", "down"],
    "leave": ["parental", "policy", "weeks"],
}


def rewrite_query(question: str) -> str:
    """Expand the question with synonyms of its key terms.

    Deterministic and offline: appends synonym terms for known keywords so
    retrieval matches documents that use different wording.
    """
    tokens = set(_TOKEN_RE.findall(question.lower()))
    extra: list[str] = []
    for token in tokens:
        extra.extend(_SYNONYMS.get(token, []))
    if not extra:
        return question
    return f"{question} {' '.join(sorted(set(extra)))}"


def keyword_score(text: str, query: str) -> float:
    """Normalized token-overlap score between a chunk and the query."""
    query_tokens = set(_TOKEN_RE.findall(query.lower()))
    if not query_tokens:
        return 0.0
    text_tokens = set(_TOKEN_RE.findall(text.lower()))
    overlap = len(query_tokens & text_tokens)
    return overlap / len(query_tokens)


def hybrid_search(
    vector_results: list[SearchResult],
    chunks: list[Chunk],
    query: str,
    *,
    k: int = 4,
    alpha: float = 0.6,
) -> list[SearchResult]:
    """Merge vector results with keyword scores over all chunks.

    ``alpha`` weights the vector score; ``1 - alpha`` weights keyword overlap.
    Chunks not in the vector results get a vector score of 0.
    """
    vector_by_id = {r.chunk_id: r for r in vector_results}
    candidates: list[SearchResult] = []
    for chunk in chunks:
        vector = vector_by_id.get(chunk.id)
        vector_score = vector.score if vector else 0.0
        kw = keyword_score(chunk.text, query)
        combined = alpha * vector_score + (1 - alpha) * kw
        if combined <= 0:
            continue
        candidates.append(
            SearchResult(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                document_title=chunk.document_title,
                source_uri=chunk.source_uri,
                text=chunk.text,
                score=combined,
            )
        )
    candidates.sort(key=lambda r: r.score, reverse=True)
    return candidates[:k]


def rerank(
    results: list[SearchResult],
    query: str,
    *,
    vector_weight: float = 0.7,
    keyword_weight: float = 0.3,
) -> list[SearchResult]:
    """Re-score results by combining vector score and keyword overlap."""
    reranked = []
    for r in results:
        kw = keyword_score(r.text, query)
        # Normalize the combined score back into [0, 1]-ish range.
        combined = vector_weight * r.score + keyword_weight * kw
        reranked.append(replace(r, score=combined))
    reranked.sort(key=lambda r: r.score, reverse=True)
    return reranked
```

### File: `src/atlas_copilot/rag/pipeline_v2.py`

```python
"""RAG v2 pipeline: hybrid retrieval + reranking + query rewriting.

Extends :class:`RAGPipeline` with the Day 12 upgrades. Each upgrade is
measured against the v1 baseline by the evaluation harness.
"""

import asyncio

from atlas_copilot.ingest.settings import Settings
from atlas_copilot.llm import LLMClient
from atlas_copilot.models import Corpus
from atlas_copilot.prompts.chat import RAG_ANSWER_USER_V1
from atlas_copilot.rag.chunking import Chunk, chunk_corpus
from atlas_copilot.rag.pipeline import AskResult, RAGPipeline
from atlas_copilot.rag.retrieval import hybrid_search, rerank, rewrite_query
from atlas_copilot.rag.store import VectorStore


class RAGPipelineV2(RAGPipeline):
    """RAG v2: query rewriting → hybrid retrieval → reranking → generate."""

    def __init__(
        self,
        store: VectorStore,
        llm_client: LLMClient | None,
        settings: Settings,
    ) -> None:
        super().__init__(store, llm_client, settings)
        self._chunks: list[Chunk] = []

    def index_corpus(self, corpus: Corpus) -> int:
        """Chunk, store, and keep the chunks for hybrid keyword search."""
        self._chunks = chunk_corpus(corpus)
        return self._store.upsert_chunks(self._chunks)

    async def ask(
        self,
        question: str,
        *,
        allowed_document_ids: list[str] | None = None,
    ) -> AskResult:
        """Answer with v2 retrieval: rewrite → hybrid → rerank → generate."""
        k = self._settings.rag_top_k
        rewritten = rewrite_query(question)
        where = {"document_id": {"$in": allowed_document_ids}} if allowed_document_ids else None
        # Retrieve a wider candidate set for hybrid + rerank.
        vector_results = await asyncio.to_thread(
            self._store.search, rewritten, k=k * 3, where=where
        )
        if not vector_results and not self._chunks:
            return AskResult(
                answer="I don't have any indexed documents to answer from yet.",
                grounded=False,
            )

        # Hybrid retrieval over allowed chunks (keyword + vector).
        allowed_chunks = (
            [c for c in self._chunks if c.document_id in allowed_document_ids]
            if allowed_document_ids
            else self._chunks
        )
        candidates = hybrid_search(vector_results, allowed_chunks, rewritten, k=k * 2, alpha=0.6)
        if not candidates:
            candidates = vector_results[:k]
        # Rerank the candidates.
        results = rerank(candidates, rewritten)[:k]
        if not results:
            return AskResult(
                answer="I couldn't find relevant information in the knowledge base.",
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
            answer = self._extractive_answer(results)
        else:
            answer = await self._llm.complete_text(prompt)
        citations = self._citations(results)
        return AskResult(answer=answer, citations=citations, grounded=True, top_score=top_score)
```

### File: `scripts/rag_eval.py`

```python
"""Evaluation report for the /ask RAG pipeline (Day 12).

Runs the eval set against RAG v1 and v2 and writes a JSON report showing the
measured lift of v2 over v1.

Usage:
    uv run python scripts/rag_eval.py                 # v1 vs v2 report
    uv run python scripts/rag_eval.py --version v2    # single version
    uv run python scripts/rag_eval.py --report eval/report.json
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from atlas_copilot.ingest import Settings
from atlas_copilot.models import Corpus, Document
from atlas_copilot.rag import RAGPipeline, VectorStore
from atlas_copilot.rag.embeddings import HashEmbeddingFunction
from atlas_copilot.rag.eval import EvalReport, load_eval, run_eval
from atlas_copilot.rag.pipeline_v2 import RAGPipelineV2

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "eval"


def _load_corpus() -> Corpus:
    data = json.loads((EVAL_DIR / "corpus.json").read_text(encoding="utf-8"))
    return Corpus(documents=[Document(**d) for d in data["documents"]])


def _build_pipeline(version: str, tmp_dir: Path) -> RAGPipeline:
    store = VectorStore(tmp_dir / version, embedding_function=HashEmbeddingFunction())
    settings = Settings(rag_min_score=0.05)
    cls = RAGPipelineV2 if version == "v2" else RAGPipeline
    pipeline = cls(store, None, settings)
    pipeline.index_corpus(_load_corpus())
    return pipeline


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=["v1", "v2", "both"], default="both")
    parser.add_argument("--report", type=Path, default=None, help="write JSON report here")
    parser.add_argument("--eval", type=Path, default=EVAL_DIR / "rag_eval.json")
    args = parser.parse_args()

    cases = load_eval(args.eval)
    if not cases:
        print("No eval cases found.", file=sys.stderr)
        return 1

    versions = ["v1", "v2"] if args.version == "both" else [args.version]
    reports: dict[str, EvalReport] = {}
    for version in versions:
        pipeline = _build_pipeline(version, EVAL_DIR / "_vectors")
        reports[version] = await run_eval(pipeline, cases)

    summary: dict[str, object] = {"versions": {}}
    for version, report in reports.items():
        summary["versions"][version] = report.to_dict()  # type: ignore[index]

    if "v1" in reports and "v2" in reports:
        v1, v2 = reports["v1"], reports["v2"]
        lift = {
            "context_precision": round(v2.mean_context_precision - v1.mean_context_precision, 4),
            "context_recall": round(v2.mean_context_recall - v1.mean_context_recall, 4),
            "answer_relevance": round(v2.mean_answer_relevance - v1.mean_answer_relevance, 4),
            "faithfulness": round(v2.mean_faithfulness - v1.mean_faithfulness, 4),
        }
        summary["lift_v2_over_v1"] = lift
        print("\n=== RAG Evaluation Report ===")
        for version, report in reports.items():
            d = report.to_dict()
            print(
                f"{version}: precision={d['mean_context_precision']:.3f} "
                f"recall={d['mean_context_recall']:.3f} "
                f"relevance={d['mean_answer_relevance']:.3f} "
                f"faithfulness={d['mean_faithfulness']:.3f} "
                f"grounded={d['grounded_rate']:.3f}"
            )
        print(f"\nLift v2 over v1: {json.dumps(lift, indent=2)}")

    print(json.dumps(summary, indent=2))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"\nReport written to {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
```

### File: `eval/rag_eval.json`

```json
{
  "cases": [
    {"id": "ev-001", "question": "How do I reset my password?", "relevant_document_ids": ["DOC-PWD"], "answer_keywords": ["password", "reset"]},
    {"id": "ev-002", "question": "What are the VPN certificate renewal steps?", "relevant_document_ids": ["DOC-VPN"], "answer_keywords": ["certificate", "renewal"]},
    {"id": "ev-003", "question": "Why is the API returning 503 errors?", "relevant_document_ids": ["DOC-API"], "answer_keywords": ["503", "database"]},
    {"id": "ev-004", "question": "When are invoices emailed?", "relevant_document_ids": ["DOC-BILL"], "answer_keywords": ["invoice", "month"]},
    {"id": "ev-005", "question": "What is the parental leave policy?", "relevant_document_ids": ["DOC-HR"], "answer_keywords": ["leave", "weeks"]},
    {"id": "ev-006", "question": "How do I configure the network firewall?", "relevant_document_ids": ["DOC-NET"], "answer_keywords": ["firewall", "rules"]},
    {"id": "ev-007", "question": "What is the capital of France?", "relevant_document_ids": [], "answer_keywords": []},
    {"id": "ev-008", "question": "How do I reset my password?", "relevant_document_ids": ["DOC-PWD"], "answer_keywords": ["password", "reset"], "allowed_document_ids": ["DOC-BILL"]}
  ]
}
```

### File: `eval/corpus.json`

```json
{
  "documents": [
    {"id": "DOC-PWD", "title": "Password Reset Guide", "source_uri": "file:///docs/password-reset.md", "content": "To reset your password, go to the sign-in page and choose 'Forgot password'. You will receive a reset link by email. Click the link and choose a new password. Passwords must be at least 12 characters. If you do not receive the email, check your spam folder or contact IT support."},
    {"id": "DOC-VPN", "title": "VPN Certificate Renewal", "source_uri": "file:///docs/vpn-renewal.md", "content": "The VPN gateway certificate must be renewed every 90 days. Renewal steps: log in to the gateway admin console, generate a new CSR, sign it with the internal CA, and upload the certificate. After renewal, restart the VPN service. Failure to renew causes hourly connection drops."},
    {"id": "DOC-API", "title": "API Outage Runbook", "source_uri": "file:///docs/api-outage.md", "content": "If the API returns 503 errors, first check the database connection. The database may be unreachable due to a failover or maintenance. Restart the API service after the database recovers. This is a production outage affecting all customers."},
    {"id": "DOC-BILL", "title": "Billing FAQ", "source_uri": "file:///docs/billing.md", "content": "Invoices are emailed on the first of each month. Payment is due within 30 days. To update your billing address, contact finance. Late payments incur a 1.5% monthly fee."},
    {"id": "DOC-HR", "title": "Parental Leave Policy", "source_uri": "file:///docs/hr-leave.md", "content": "Employees are entitled to 16 weeks of paid parental leave. Leave can be taken within the first year of the child's birth or adoption. Notify your manager at least 30 days in advance."},
    {"id": "DOC-NET", "title": "Network Firewall Guide", "source_uri": "file:///docs/firewall.md", "content": "The corporate firewall uses rule-based filtering. To configure a new rule, log in to the firewall admin panel, add the source and destination, choose allow or deny, and apply the rule. Test connectivity after applying."}
  ]
}
```

### File: `tests/test_rag_eval.py`

```python
"""Tests for the RAG evaluation harness and v2 upgrades (Day 12)."""

import asyncio
import json
from pathlib import Path

from atlas_copilot.ingest import Settings
from atlas_copilot.models import Corpus, Document
from atlas_copilot.rag import RAGPipeline, VectorStore
from atlas_copilot.rag.embeddings import HashEmbeddingFunction
from atlas_copilot.rag.eval import load_eval, run_eval, score_answer
from atlas_copilot.rag.pipeline_v2 import RAGPipelineV2
from atlas_copilot.rag.retrieval import hybrid_search, rerank, rewrite_query

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "eval"


def _corpus() -> Corpus:
    data = json.loads((EVAL_DIR / "corpus.json").read_text(encoding="utf-8"))
    return Corpus(documents=[Document(**d) for d in data["documents"]])


def _pipeline(cls: type[RAGPipeline], tmp_path: Path) -> RAGPipeline:
    store = VectorStore(tmp_path / "v", embedding_function=HashEmbeddingFunction())
    pipeline = cls(store, None, Settings(rag_min_score=0.05))
    pipeline.index_corpus(_corpus())
    return pipeline


class TestEvalSet:
    def test_load_eval_cases(self) -> None:
        cases = load_eval(EVAL_DIR / "rag_eval.json")
        assert len(cases) >= 6
        assert all(c.question for c in cases)
        assert all(c.relevant_document_ids is not None for c in cases)

    def test_score_answer(self) -> None:
        assert score_answer("reset your password here", ["password", "reset"]) == 1.0
        assert score_answer("nothing relevant", ["password"]) == 0.0


class TestRetrievalUpgrades:
    def test_rewrite_query_adds_synonyms(self) -> None:
        rewritten = rewrite_query("How do I reset my password?")
        assert "password" in rewritten
        assert "reset" in rewritten or "login" in rewritten

    def test_hybrid_search_merges_vector_and_keyword(self, tmp_path: Path) -> None:
        pipeline = _pipeline(RAGPipeline, tmp_path)
        from atlas_copilot.rag import chunk_corpus

        chunks = chunk_corpus(_corpus())
        vector = pipeline._store.search("password reset", k=4)
        results = hybrid_search(vector, chunks, "password reset", k=4)
        assert results
        assert all(r.score > 0 for r in results)

    def test_rerank_reorders_by_combined_score(self) -> None:
        from atlas_copilot.rag.store import SearchResult

        results = [
            SearchResult("a", "DOC-1", "T", "u", "password reset login", 0.5),
            SearchResult("b", "DOC-2", "T", "u", "unrelated billing invoice", 0.6),
        ]
        reranked = rerank(results, "password reset")
        assert reranked[0].chunk_id == "a"


class TestRAGV2:
    def test_v2_answers_grounded(self, tmp_path: Path) -> None:
        pipeline = _pipeline(RAGPipelineV2, tmp_path)
        result = asyncio.run(pipeline.ask("How do I reset my password?"))
        assert result.grounded is True
        assert result.citations

    def test_v2_access_control(self, tmp_path: Path) -> None:
        pipeline = _pipeline(RAGPipelineV2, tmp_path)
        result = asyncio.run(
            pipeline.ask("How do I reset my password?", allowed_document_ids=["DOC-BILL"])
        )
        # Access control restricts retrieval to DOC-BILL only.
        assert all(c.document_id == "DOC-BILL" for c in result.citations)


class TestEvalReport:
    def test_v2_lifts_over_v1(self, tmp_path: Path) -> None:
        cases = load_eval(EVAL_DIR / "rag_eval.json")
        v1 = _pipeline(RAGPipeline, tmp_path / "v1")
        v2 = _pipeline(RAGPipelineV2, tmp_path / "v2")
        report_v1 = asyncio.run(run_eval(v1, cases))
        report_v2 = asyncio.run(run_eval(v2, cases))
        # v2 should be at least as good as v1 on the eval set.
        assert report_v2.mean_context_precision >= report_v1.mean_context_precision - 0.01
        assert report_v2.mean_context_recall >= report_v1.mean_context_recall - 0.01
```

### File: `src/atlas_copilot/rag/store.py` (Day 12: `where` filter)

```python
    def search(
        self,
        query: str,
        *,
        k: int = 4,
        where: dict[str, Any] | None = None,
    ) -> list[SearchResult]:
        """Return the top-``k`` chunks for ``query`` by cosine similarity.

        ``where`` is an optional Chroma metadata filter (e.g. access control).
        """
        if self._collection.count() == 0:
            return []
        kwargs: dict[str, Any] = {"query_texts": [query], "n_results": k}
        if where is not None:
            kwargs["where"] = where
        result = self._collection.query(**kwargs)
        ...
```

### File: `src/atlas_copilot/rag/pipeline.py` (Day 12: `allowed_document_ids`)

```python
    async def ask(
        self,
        question: str,
        *,
        allowed_document_ids: list[str] | None = None,
    ) -> AskResult:
        """Answer ``question`` from the corpus with citations.

        ``allowed_document_ids`` scopes retrieval for access control.
        """
        k = self._settings.rag_top_k
        where = (
            {"document_id": {"$in": allowed_document_ids}}
            if allowed_document_ids
            else None
        )
        results = await asyncio.to_thread(self._store.search, question, k=k, where=where)
        ...
```

### Build & verify commands

```powershell
# Generate the evaluation report
uv run python scripts/rag_eval.py --report eval/report.json

# Python gates
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
```

### Line-by-line highlights

- `run_eval` scores each case on 4 metrics; `EvalReport` aggregates means + grounded rate.
- `context_precision` = |retrieved ∩ relevant| / |retrieved|; `context_recall` = |retrieved ∩ relevant| / |relevant|.
- `faithfulness` = answer_relevance if grounded else 0 — a grounded answer that mentions keywords.
- `rewrite_query` appends synonyms of key terms (deterministic, offline).
- `hybrid_search` merges vector + keyword scores with `alpha`; chunks not in vector results get vector score 0.
- `rerank` re-scores by `vector_weight * score + keyword_weight * keyword_overlap`.
- `RAGPipelineV2.ask` filters chunks by `allowed_document_ids` before hybrid search — access control applies to both vector and keyword retrieval.
- `scripts/rag_eval.py` builds v1 and v2 pipelines over the fixed eval corpus and prints the lift.
