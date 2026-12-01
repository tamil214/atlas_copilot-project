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

Run the test suite:

```powershell
uv run pytest
```

## Architecture

```
src/atlas_copilot/
├── cli.py        # `atlas` command-line entrypoint
├── models.py     # domain models (tickets, documents, citations) — TBD
├── ingestion.py  # ticket/document ingestion pipeline — TBD
├── api.py        # HTTP API layer — TBD
└── agents.py     # agent orchestration — TBD
```

The layout above is a placeholder that will grow as features are added over
the coming days. Each module has an obvious home for the code it will hold.

## Project Status

| Day | Milestone |
|-----|-----------|
| 1   | Reproducible scaffold, lint/test gates, `atlas --version` CLI |
| 2+  | Typed domain models and ingestion (in progress) |
