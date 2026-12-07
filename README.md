# Atlas Copilot

An enterprise support-and-knowledge copilot. Atlas Copilot ingests support
tickets and documents, answers questions with citations, and — in later
iterations — acts through a team of agents behind a React front end.

This repository is built day by day across the Python to Agentic AI program.
Day 1 established the foundations; Day 5 adds reliable, schema-validated LLM
calls to the Atlas Copilot API; Day 6 adds the React web client; Day 7 adds an
interactive chat panel driven by a reusable `useChat` hook; Day 8 joins the
two halves — a typed, cached API client and an SSE-streamed chat answer;
Day 9 ships it: routing with an auth guard and lazy routes, coverage/a11y/
bundle-budget gates, and a single-image container that serves client + API;
Day 10 starts the LLM-engineering week — prompts become a versioned,
templated library measured by a golden-set regression; Day 11 gives Atlas
Copilot its knowledge — a RAG pipeline (chunk → embed → Chroma → retrieve →
generate) behind `POST /ask` with inline citations, surfaced in the chat
panel; Day 12 replaces intuition with evidence — an evaluation harness
scores retrieval and answer quality, and RAG v2 (hybrid retrieval,
reranking, query rewriting) ships only with a measured lift over v1;
Day 13 refactors the pipeline onto LangChain LCEL runnables with
conversational memory, SSE-streamed answers, and LangSmith tracing;
Day 14 adds a bounded ReAct agent — a hand-written reason → act → observe
loop with three tools, a step budget, a cost guard, and a live reasoning
trace in the React client; Day 15 rebuilds it as a LangGraph state machine
with explicit state, nodes and conditional edges, a retry branch, a
checkpointer, and human-approval interrupts that resume from the last
checkpoint.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (Python package/project manager)
- Python 3.12+ (uv will provision it automatically)
- Node.js 20+ and npm (for the `web/` React client, Day 6+)

## Setup

```powershell
uv sync
```

This creates a `.venv` and installs runtime and dev dependencies (pinned via
`uv.lock`).

## Usage

```powershell
uv run atlas --version
```

## Development

Run the lint gate:

```powershell
uv run ruff check .
uv run ruff format --check .
```

Run the type check:

```powershell
uv run mypy
```

Run the test suite (enforces an 80% coverage gate):

```powershell
uv run pytest
```

## Architecture

```
src/atlas_copilot/
├── cli.py        # `atlas` command-line entrypoint
├── errors.py     # custom error hierarchy (ValidationError, LLMError, ...)
├── models/       # typed domain models: Ticket, Document, Answer, AgentRun
├── ingest/       # ingestion pipeline: markdown/csv/rest loaders, quality checks
├── llm/          # provider-abstracted LLM calls, schemas, retries, telemetry
├── api.py        # async FastAPI service: /health, /ingest, /documents, /summarize
└── agents.py     # agent orchestration — TBD

web/              # React + TypeScript client (Vite, Tailwind, component library)
```

## Ingestion

`atlas_copilot.ingest` loads three heterogeneous sources and normalizes them
into one validated `Corpus`:

- **Markdown** — `*.md` files with optional `id:`/`title:` front matter
- **CSV** — ticket exports (`id,title,requester,...`); bad rows are skipped
- **REST** — paginated `{ATLAS_REST_BASE_URL}/tickets` with retries,
  exponential backoff, timeouts, and API-key auth

Configuration comes from `ATLAS_*` environment variables (see
`ingest/settings.py`); secrets use `SecretStr` and `.env` is gitignored.

```python
from atlas_copilot.ingest import Settings, run_pipeline

report = run_pipeline(Settings(), markdown_dir="docs/kb", csv_path="tickets.csv")
print(report.loaded, report.skipped, report.quality_issues)
```

## API

`atlas_copilot.api` is an async FastAPI service:

- `GET /health` — liveness probe
- `POST /ingest` — run the pipeline (`{"markdown_dir": ..., "csv_path": ..., "include_rest": bool}`)
- `GET /documents` — list documents from the latest corpus
- `POST /summarize` — summarize a ticket via the LLM (`{"ticket_id": "T-1"}`)
- `POST /chat/stream` — SSE-streamed free-text chat answer (`{"message": "..."}`;
  events: `status`, `token`, `done`, `error`)
- `POST /ask` — grounded RAG answer with citations (`{"question": "..."}` →
  `{answer, citations, grounded, top_score}`; Day 11)
- `GET /telemetry` — recorded LLM token/cost telemetry
- `GET /*` — serves the built React client (`web/dist`) with an SPA fallback
  when the bundle exists (production packaging; API routes always win)

Concurrency is bounded by an `asyncio.Semaphore(5)`; the sync pipeline runs via `asyncio.to_thread`.

```powershell
uv run uvicorn atlas_copilot.api:app --reload   # → http://localhost:8000/docs
```

The multi-stage `Dockerfile` builds the React client and serves it with the
API from one process (see `web/dist` static serving above):

```powershell
docker build -t atlas-copilot .
docker run -p 8000:8000 atlas-copilot
# or the one-step full-stack deploy:
docker compose up --build   # → http://localhost:8000 serves client + API
```

## Prompt library & golden-set regression (Day 10)

Prompts are first-class, versioned assets in `src/atlas_copilot/prompts/`:

- `base.py` — `Prompt` (id, version, template) with validated `render()`.
- `ticket_summary.py`, `chat.py` — the ticket-summary, chat, and JSON-mode
  system prompts, each pinned to `1.0.0`.
- `golden.py` — golden-set loader, scorers (accuracy/latency/cost), and the
  `run_golden` harness. Each case pins `prompt_id` + `prompt_version` so a
  past result can be reproduced; version mismatches are flagged.

Golden cases live in `golden/*.json` (ticket-summary + chat). The regression
script scores accuracy, latency, and cost:

```powershell
uv run python scripts/prompt_regression.py --mock   # deterministic, no API key
uv run python scripts/prompt_regression.py          # real LLM (needs ATLAS_LLM_*)
uv run python scripts/prompt_regression.py --min-accuracy 0.8 --report report.json
```

`tests/test_prompt_regression.py` runs the golden set against canned
completions in the normal test run, so the harness is always exercised.

## Retrieval-augmented generation (Day 11)

`src/atlas_copilot/rag/` grounds answers in the ingested corpus:

- `chunking.py` — splits documents into overlapping chunks on paragraph/sentence boundaries.
- `embeddings.py` — `HashEmbeddingFunction` (deterministic, offline) or Chroma's ONNX MiniLM (`ATLAS_RAG_EMBEDDING=onnx`).
- `store.py` — Chroma vector store (persistent at `ATLAS_VECTOR_DB_PATH`, default `.atlas_vectors/`).
- `pipeline.py` — `RAGPipeline`: index the corpus, retrieve top-k, augment a versioned prompt, generate, cite.

`POST /ask` returns `{answer, citations, grounded, top_score}`; when retrieval
scores below `ATLAS_RAG_MIN_SCORE` it returns an honest no-answer. `/ingest`
re-indexes the corpus automatically. The chat page shows grounded answers
with clickable sources (`GroundedChatPanel`) alongside the free-text
streaming chat.

## RAG evaluation & v2 (Day 12)

`src/atlas_copilot/rag/eval.py` is the evaluation harness: an eval set
(`eval/rag_eval.json`) of questions with relevant document IDs and answer
keywords is scored on context precision/recall, answer relevance, and
faithfulness. `scripts/rag_eval.py` runs v1 and v2 and writes a JSON report
showing the measured lift.

RAG v2 (`rag/pipeline_v2.py` + `rag/retrieval.py`) adds three upgrades, each
measured against the v1 baseline:

- **Query rewriting** — expands the question with synonyms of key terms.
- **Hybrid retrieval** — merges vector scores with keyword overlap over all chunks.
- **Reranking** — re-scores candidates by combined vector + keyword signals.

Access control is enforced in retrieval: `ask(..., allowed_document_ids=...)`
scopes both vector and keyword search to permitted documents.

## LCEL pipeline, memory & tracing (Day 13)

`src/atlas_copilot/rag/lcel.py` (`LCELRAGPipeline`) expresses the RAG loop as
composable LangChain runnables — retriever → `ChatPromptTemplate` →
`AtlasChatModel` → `StrOutputParser`, combined with `RunnableParallel` so
retrieval metadata (citations) survives to the final `AskResult`.
`AtlasChatModel` (`llm/chat_model.py`) adapts our reliable `LLMClient` (retries,
cost cap, telemetry) as a `BaseChatModel`, so the framework adds composition
and tracing without bypassing our guards.

- **Memory** — `memory.py` `ConversationMemory` keeps a bounded per-session
  history; `ask(..., session_id=...)` injects it into the prompt.
- **Streaming** — `POST /ask/stream` SSE-streams tokens then a `done` event
  with citations; the grounded chat panel consumes it live.
- **Tracing** — set `LANGCHAIN_TRACING_V2=true`, `LANGCHAIN_API_KEY`, and
  `LANGCHAIN_PROJECT` to send every runnable step to LangSmith.
- **Parity** — `tests/test_lcel.py` proves the refactor reproduces the v2
  eval scores exactly.

## Agent v1: bounded ReAct (Day 14)

`src/atlas_copilot/agent/` implements a hand-written ReAct loop — no
framework — so every failure mode is visible and guarded:

- **Tools** (`agent/tools.py`) — `knowledge_search` (vector store),
  `ticket_lookup` (corpus tickets), and a safe `calculator` (AST-whitelisted
  arithmetic, no `eval`).
- **Loop** (`agent/react.py`) — each turn the LLM emits
  `Thought/Action/Action Input` or `Final Answer`; the loop parses, executes,
  and records an `AgentStep` observation.
- **Bounds** — `max_steps` budget, a `max_cost_usd` guard measured from
  telemetry, and explicit termination reasons (`final_answer`, `max_steps`,
  `cost_cap`, `llm_error`).
- **Decision log** — every step (thought, action, input, observation) is
  returned and streamed.
- **API** — `POST /agent` returns the answer + log; `POST /agent/stream`
  SSE-streams `step` events live, then `done`.
- **UI** — the `/agent` page (`AgentPanel` + `useAgent`) renders the trace
  live with the final answer, termination reason, LLM calls, and cost.

## Agent v2: LangGraph state machine (Day 15)

`src/atlas_copilot/agent/graph.py` rebuilds the agent as an explicit
LangGraph `StateGraph` — the loop's structure is now visible:

- **State** (`AgentState`) — question, observations, steps, llm_calls,
  cost_before, pending_action, consecutive_failures, answer,
  terminated_reason.
- **Nodes** — `think` (LLM → parse), `act` (tool exec), `retry` (failure
  branch, terminates after 2 consecutive failures), `confirm` (interrupt
  for human approval), `finish`.
- **Edges** — `think → act | confirm | think | finish`,
  `act → think | retry`, `retry → think | finish`.
- **Checkpointer** — `MemorySaver` persists state after every node; a
  `confirm` interrupt pauses the run and `/agent/graph/resume` continues
  it from the checkpoint with `approve`/`reject`.
- **API** — `POST /agent/graph` (run → done or interrupted),
  `POST /agent/graph/resume`, `POST /agent/graph/stream` (SSE node events).
- **UI** — the `/agent` page has ReAct/LangGraph tabs; `GraphAgentPanel`
  streams node events and shows Approve/Reject on interrupts.

## Web client

`web/` is a Vite + React + TypeScript app with Tailwind CSS design tokens
(`src/tokens.ts` → `tailwind.config.ts`) and a typed, composable component
library (`Button`, `Badge`, `Card`, `MessageBubble`, `Skeleton`, `Toast`,
`Modal`, `EmptyState`, `ChatPanel`) plus a layout shell in `App.tsx`.

Day 7 adds the chat panel: a controlled input with validation, optimistic
send with rollback on failure, and loading/error states — all extracted into
the UI-independent `useChat` custom hook (`src/hooks/useChat.ts`).

Day 8 turns it into a real full-stack slice:

- **Typed client** — `src/api/schema.d.ts` is generated from the FastAPI
  OpenAPI schema (`npm run gen:api` → `scripts/export_openapi.py` +
  `openapi-typescript`); `src/api/client.ts` wraps it with `openapi-fetch`
  and a typed `ApiError` (4xx / 5xx / network).
- **Caching** — TanStack Query (`src/api/queries.ts`, `useDocuments`) with
  stale time, retries, and a `QueryClientProvider` in `main.tsx`.
- **Streaming chat** — `src/hooks/useStreamingChat.ts` +
  `src/components/StreamingChatPanel.tsx` consume `POST /chat/stream` (SSE)
  token by token, with Stop (AbortController), Retry, a status line, and
  graceful mid-stream failure handling (partial answer is kept).
- **Backend** — CORS (`ATLAS_CORS_ORIGINS`), `LLMClient.complete_text`,
  `provider.complete_chat`, and the SSE endpoint with disconnect checks.

Day 9 makes it shippable:

- **Routing** — React Router with nested routes (`/`, `/chat`, `/documents`,
  `/login`, `*`), a `RequireAuth` guard (bearer token in localStorage,
  attached to every API call), and a lazy-loaded chat route.
- **Quality gates** — `npm run check` = oxlint + vitest (53 tests, incl.
  streamed-response and axe accessibility tests) + build + bundle budget
  (`scripts/check-bundle.mjs`: JS ≤ 160 kB gzip, CSS ≤ 30 kB gzip);
  `npm run test:coverage` enforces v8 thresholds (70% lines/functions,
  60% branches).
- **Packaging** — the multi-stage `Dockerfile` builds `web/dist` in a node
  stage, then serves API + client from one FastAPI process; a single
  `docker-compose.yml` service is the whole deployment.

```powershell
cd web
npm install
npm run dev      # → http://localhost:5173
npm test         # vitest component tests
npm run lint     # oxlint
npm run build    # tsc + production bundle → dist/
npm run check    # lint + test + build + bundle budget (the gate)
npm run test:coverage  # vitest with v8 coverage thresholds
```

`web/package.json` + `web/package-lock.json` are committed for reproducible
installs; `node_modules/` and `dist/` are gitignored.

For the full-stack slice, run both servers:

```powershell
# terminal 1 — API on :8000
uv run uvicorn atlas_copilot.api:app --reload

# terminal 2 — web on :5173
cd web; npm run dev
```

The web client calls `http://localhost:8000` by default; override with
`VITE_ATLAS_API_URL` (e.g. in `web/.env`, gitignored) if needed. CORS origins
are configured via `ATLAS_CORS_ORIGINS` (default allows `:5173` and `:4173`).

## LLM Summaries

`POST /summarize` looks up a ticket in the most recent corpus and returns a
schema-validated `TicketSummary` (`severity`, `category`, `entities`,
`summary`). The LLM layer is provider-abstracted and uses an
OpenAI-compatible `/chat/completions` endpoint.

Configure it with `ATLAS_*` environment variables (or a gitignored `.env`):

```powershell
$env:ATLAS_LLM_API_KEY="sk-..."          # optional for local OpenAI-compatible servers
$env:ATLAS_LLM_BASE_URL="https://api.openai.com/v1"  # optional; defaults to OpenAI
$env:ATLAS_LLM_MODEL="gpt-4o-mini"
$env:ATLAS_LLM_TIMEOUT_SECONDS="30"
$env:ATLAS_LLM_MAX_RETRIES="2"
$env:ATLAS_LLM_MAX_COST_USD="0.01"
$env:ATLAS_LLM_TELEMETRY_PATH="telemetry.jsonl"      # optional JSONL persistence
```

Every call records prompt/completion tokens, estimated cost, latency,
attempts, and success/failure. Tests use a deterministic `FakeProvider`, so
`uv run pytest` never calls a real model API.

The layout above is a placeholder that will grow as features are added over
the coming days. Each module has an obvious home for the code it will hold.

## Project Status

| Day | Milestone |
|-----|-----------|
| 1   | Reproducible scaffold, lint/test gates, `atlas --version` CLI |
| 2   | Typed domain models, error hierarchy, mypy + 80% coverage gate |
| 3   | Ingestion pipeline: md/csv/rest loaders, retries, quality checks |
| 4   | Async FastAPI service (/health, /ingest, /documents) + Dockerfile |
| 5   | Reliable LLM calls: /summarize, schema validation, retries, cost cap, telemetry |
| 6   | React web client: Vite + TS scaffold, design tokens, component library, tests |
| 7   | Chat panel: controlled input, optimistic send + rollback, `useChat` hook, tests |
| 8   | Full-stack slice: OpenAPI typed client, TanStack Query, SSE streaming chat with stop/retry |
| 9   | Production front end: routing + auth guard + lazy routes, a11y/coverage/bundle gates, single-image compose |
| 10  | Versioned prompt library + golden-set regression (accuracy/latency/cost) |
| 11  | RAG: chunking + embeddings + Chroma, `/ask` with citations, grounded chat UI |
| 12  | RAG v2: eval harness + hybrid retrieval + reranking + query rewriting + access control, eval report |
| 13  | LCEL refactor + conversational memory + `/ask/stream` SSE + LangSmith tracing, eval parity |
| 14  | Bounded ReAct agent: 3 tools, step budget + cost guard + decision log, `/agent` + live trace UI |
| 15  | LangGraph agent v2: state graph + retry branch + checkpointer + approval interrupt/resume, node-event streaming |
