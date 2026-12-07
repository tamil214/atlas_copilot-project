# Atlas Copilot — Session Handoff

> Read this first in any new chat session. It captures the full project state so work can continue without prior conversation context.

## Project

-   **Repo**: `atlas_copilot-project` (local: `D:Agentic AI Learningsatlas_copilotatlas_copilot-project`)
-   **Remote**: `https://github.com/tamil214/atlas_copilot-project.git` — branch `main`, always commit + push after each day.
-   **Program**: Python to Agentic AI — Evolving Project, day-by-day handbook in `docs/` (gitignored, docx files).
-   **Learning guides**: `learning-guides/day-XX-*.md` — committed, updated every day to match implementation, each ends with a full source listing (§16).

## Status — Days 1–15 COMPLETE (all committed + pushed)

| Day | Milestone | Commit |
|-----|-----------|--------|
| 1 | uv scaffold, ruff/mypy/pytest gates, `atlas --version` CLI | `78b4f9c` |
| 2 | Typed domain models, error hierarchy, 80% coverage gate | `41d7273` |
| 3 | Ingestion pipeline: md/csv/rest loaders, retries, quality checks | `53800af` |
| 4 | Async FastAPI: `/health`, `/ingest`, `/documents` + Dockerfile | `864306d` |
| 5 | Reliable LLM calls: `/summarize`, `/telemetry`, schema validation, retries, cost cap | `baf5715` |
| 6 | React web client: Vite + TS, design tokens, 8-component library, 22 tests | `2af53c4` |
| 7 | Chat panel: controlled input, optimistic send + rollback, `useChat` hook, 31 web tests | (see git log) |
| 8 | Full-stack slice: OpenAPI typed client, TanStack Query, SSE streaming chat w/ stop/retry, 66 py + 43 web tests | `aa9cb9b` |
| 9 | Production front end: routing + auth guard + lazy routes, a11y/coverage/bundle gates, single-image compose, 66 py + 53 web tests | `0fbb350` |
| 10 | Versioned prompt library + golden-set regression (accuracy/latency/cost), 78 py tests | `f1e0efd` |
| 11 | RAG: chunking + embeddings + Chroma, `/ask` with citations, grounded chat UI, 88 py + 57 web tests | `5be04a6` |
| 12 | RAG v2: eval harness + hybrid retrieval + reranking + query rewriting + access control, eval report, 96 py tests | `5d392f3` |
| 13 | LCEL refactor + conversational memory + `/ask/stream` SSE + LangSmith tracing, eval parity, 106 py + 57 web tests | `2f4c480` |
| 14 | Bounded ReAct agent: 3 tools, step budget + cost guard + decision log, `/agent` + live trace UI, 120 py + 60 web tests | `d550b71` |
| 15 | LangGraph agent v2: state graph + retry branch + checkpointer + approval interrupt/resume, node-event streaming, 129 py + 64 web tests | `616dbfd` |

Latest commit on `main`; working tree clean after each day.

## Daily workflow (follow every day)

1.  Read the day's handbook docx in `docs/` (extract text: `python -c "import zipfile,re; ..."` on `word/document.xml`).
2.  Implement the day per the handbook.
3.  Update `README.md` + the day's learning guide to match the code (add §16 source listing).
4.  Run gates:
    -   Python (repo root): `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest` (129 tests, ≥80% coverage)
    -   Web (`web/`): `npm.cmd run check` (lint + 64 tests + build + bundle budget) and `npm.cmd run test:coverage` (v8 thresholds). Use `npm.cmd`, not `npm` (ps1 blocked).
5.  Create assignment zip at `D:Agentic AI Learningsatlas_copilotAtlas_Copilot_DayNN.zip` — same layout as Days 1–6: project files + `web/` (exclude `node_modules/`, `dist/`, `.env`, `docs/`, `learning-guides/`).
6.  `git add` only implementation files + README + that day's guide → commit → `git push`.

## Environment gotchas (important)

-   **Node.js**: installed at `C:Program Filesnodejs` (v26.14.0), now on PATH. If a shell says `node: command not found`, restart the terminal/IDE.
-   **PowerShell npm**: `npm.ps1` is blocked by execution policy — use `npm.cmd` or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
-   **`.env`**: exists at repo root (gitignored) with `ATLAS_LLM_*` settings — `ATLAS_LLM_API_KEY=PASTE_YOUR_API_KEY_HERE` still needs the real key pasted in. Never commit it.
-   **LLM provider**: OpenAI-compatible via `httpx`; tests use `FakeProvider` — never call a real API in tests.
-   **`docs/` is gitignored** — handbook docx files are never committed.
-   **`web/`**: separate npm project inside the repo; `package-lock.json` IS committed, `node_modules/`/`dist/`/`coverage/` are not.
-   **`typescript` pinned to ~5.9** in `web/` — `openapi-typescript` needs the classic TS compiler API (TS7 native lacks it). Don't upgrade to TS7 without replacing the codegen tool.
-   **API codegen**: `web/openapi.json` + `web/src/api/schema.d.ts` are committed; regenerate with `npm run gen:api` (runs `scripts/export_openapi.py` + `openapi-typescript`) after backend contract changes.
-   **Full-stack run**: `uv run uvicorn atlas_copilot.api:app --reload` (:8000) + `cd web; npm run dev` (:5173). CORS via `ATLAS_CORS_ORIGINS`; web base URL via `VITE_ATLAS_API_URL`.
-   **Day 9 packaging**: `web/dist` is served by FastAPI when present (SPA fallback); multi-stage `Dockerfile` + `docker-compose.yml` deploy client+API as one service on :8000. Auth is demo bearer-token (localStorage) — API doesn't validate it yet.
-   **Day 10 prompts**: `src/atlas_copilot/prompts/` is the versioned prompt library; golden sets in `golden/*.json`; regression via `uv run python scripts/prompt_regression.py --mock` (deterministic) or without `--mock` (real LLM).
-   **Day 11 RAG**: `src/atlas_copilot/rag/` (chunking/embeddings/store/pipeline); `POST /ask` returns `{answer, citations, grounded, top_score}`; `/ingest` re-indexes. Embedding: `ATLAS_RAG_EMBEDDING=hash` (default, offline) or `onnx` (MiniLM, downloads). Vector DB at `ATLAS_VECTOR_DB_PATH` (default `.atlas_vectors/`, gitignored). Chroma 1.x embedding functions need `__call__(input)`, `embed_query`, `embed_documents`, `name()`, `is_legacy()`, `default_space`.
-   **Day 12 RAG v2**: `rag/eval.py` harness + `eval/rag_eval.json`/`corpus.json`/`report.json`; `rag/retrieval.py` (rewrite/hybrid/rerank) + `rag/pipeline_v2.py`; `scripts/rag_eval.py` prints v1-vs-v2 lift. Access control: `ask(..., allowed_document_ids=...)` filters vector + keyword retrieval. `keyword_score` ignores stopwords.
-   **Day 13 LCEL**: `rag/lcel.py` `LCELRAGPipeline` (retriever | RunnableParallel(answer, meta) | finalize); `llm/chat_model.py` `AtlasChatModel` adapts `LLMClient` as `BaseChatModel` (langchain-core 1.x: `_identifying_params` is a property, `_astream` yields `AIMessageChunk`); `memory.py` `ConversationMemory` (bounded per-session, only with `session_id`); `POST /ask/stream` SSE + `streamAsk`/`useAsk` streaming. LangSmith: set `LANGCHAIN_TRACING_V2=true` + `LANGCHAIN_API_KEY` + `LANGCHAIN_PROJECT`. Parity: `tests/test_lcel.py::TestEvalParity`. Web `vitest.config.ts` has `testTimeout: 20000` (slow jsdom on this machine).
-   **Day 14 agent**: `agent/` package — `react.py` `ReActAgent` (Thought/Action/Final Answer parsing, `max_steps` + `max_cost_usd` guard, termination reasons `final_answer`/`max_steps`/`cost_cap`/`llm_error`), `tools.py` `AgentTools` (knowledge_search/ticket_lookup/calculator; calculator is AST-whitelisted, no eval), `models.py` `AgentStep`/`AgentResult`. `POST /agent` + `POST /agent/stream` (SSE `step`/`done`); `AgentTools` rebuilt on `/ingest`. Web: `useAgent` + `AgentPanel` + lazy `/agent` route. `write_to_file` sometimes leaves 0-byte files — verify with `Get-Item` after writing.
-   **Day 15 LangGraph**: `agent/graph.py` `build_agent_graph` — `StateGraph(AgentState)` with nodes think/act/retry/confirm/finish; conditional edges; `MemorySaver` checkpointer; `confirm` node uses `interrupt()` for approval, resumed via `Command(resume=...)`. Gotcha: **declare every state key in the TypedDict** — undeclared keys (e.g. `_tool_ok`) are silently dropped and routing breaks. `astream(stream_mode="updates")` is async; `__interrupt__` chunks carry interrupts. Endpoints: `/agent/graph`, `/agent/graph/resume`, `/agent/graph/stream` (SSE node/interrupt/done). Web: `useGraphAgent` + `GraphAgentPanel` + AgentPage tabs.
-   **PowerShell file edits**: `Set-Content` without `-Encoding utf8` corrupts non-ASCII (em-dashes, ≥) — prefer the edit tools or specify UTF-8.

## Next up

-   **Day 16**: per the Day 15 handbook's closing direction — likely multi-agent orchestration, agent evaluation, or the next module topic; handbook docx will be in `docs/`.
-   Day 15 guide exercises (optional): add a reflect node, SqliteSaver checkpoints, retry backoff, token-level streaming, reject-loop cap, planner/executor split.