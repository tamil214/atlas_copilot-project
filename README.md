# Atlas Copilot

An enterprise support-and-knowledge copilot. Atlas Copilot ingests support
tickets and documents, answers questions with citations, and — in later
iterations — acts through a team of agents behind a React front end.

This repository is built day by day across the Python to Agentic AI program.
Day 1 established the foundations; Day 5 adds reliable, schema-validated LLM
calls to the Atlas Copilot API; Day 6 adds the React web client.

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
- `GET /telemetry` — recorded LLM token/cost telemetry

Concurrency is bounded by an `asyncio.Semaphore(5)`; the sync pipeline runs via `asyncio.to_thread`.

```powershell
uv run uvicorn atlas_copilot.api:app --reload   # → http://localhost:8000/docs
```

A `Dockerfile` is included:

```powershell
docker build -t atlas-copilot .
docker run -p 8000:8000 atlas-copilot
```

## Web client

`web/` is a Vite + React + TypeScript app with Tailwind CSS design tokens
(`src/tokens.ts` → `tailwind.config.ts`) and a typed, composable component
library (`Button`, `Badge`, `Card`, `MessageBubble`, `Skeleton`, `Toast`,
`Modal`, `EmptyState`) plus a layout shell in `App.tsx`.

```powershell
cd web
npm install
npm run dev      # → http://localhost:5173
npm test         # vitest component tests
npm run lint     # oxlint
npm run build    # tsc + production bundle → dist/
```

`web/package.json` + `web/package-lock.json` are committed for reproducible
installs; `node_modules/` and `dist/` are gitignored.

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
