# Atlas Copilot

An enterprise support-and-knowledge copilot. Atlas Copilot ingests support
tickets and documents, answers questions with citations, and — in later
iterations — acts through a team of agents behind a React front end.

This repository is built day by day across the Python to Agentic AI program.
Day 1 establishes the foundations: a reproducible, lint-clean Python project
with a working command-line entrypoint.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (Python package/project manager)
- Python 3.12+ (uv will provision it automatically)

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
├── errors.py     # custom error hierarchy (ValidationError, NotFoundError, ...)
├── models/       # typed domain models: Ticket, Document, Answer, AgentRun
├── ingest/       # ingestion pipeline: markdown/csv/rest loaders, quality checks
├── api.py        # async FastAPI service: /health, /ingest, /documents
└── agents.py     # agent orchestration — TBD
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

`atlas_copilot.api` is an async FastAPI service (Day 4):

- `GET /health` — liveness probe
- `POST /ingest` — run the pipeline (`{"markdown_dir": ..., "csv_path": ..., "include_rest": bool}`)
- `GET /documents` — list documents from the latest corpus

Concurrency is bounded by an `asyncio.Semaphore(5)`; the sync pipeline runs via `asyncio.to_thread`.

```powershell
uv run uvicorn atlas_copilot.api:app --reload   # → http://localhost:8000/docs
```

A `Dockerfile` is included:

```powershell
docker build -t atlas-copilot .
docker run -p 8000:8000 atlas-copilot
```

The layout above is a placeholder that will grow as features are added over
the coming days. Each module has an obvious home for the code it will hold.

## Project Status

| Day | Milestone |
|-----|-----------|
| 1   | Reproducible scaffold, lint/test gates, `atlas --version` CLI |
| 2   | Typed domain models, error hierarchy, mypy + 80% coverage gate |
| 3   | Ingestion pipeline: md/csv/rest loaders, retries, quality checks |
| 4   | Async FastAPI service (/health, /ingest, /documents) + Dockerfile |
