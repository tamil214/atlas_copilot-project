# Day 4 — Async Python & the Service Layer

> **Evolving Project:** Atlas Copilot.
> **Module:** M1 — Python Foundations for AI Engineers.
> **Goal:** Wrap the ingestion pipeline in an async FastAPI service with validated contracts, bounded concurrency, and a Dockerfile.
> **Prerequisites:** [Day 3 — Ingestion Pipeline](day-03-ingestion-pipeline.md)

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

---

## 1. Day Overview

### What will I learn today?

Today Atlas Copilot gets a **front door** — an HTTP API that other programs (and tomorrow's AI layer) can call:

- **FastAPI** — a modern Python web framework for building APIs.
- **Async Python** — `async`/`await` for handling many requests concurrently.
- **Pydantic contracts** — typed request/response models that validate automatically.
- **Bounded concurrency** — `asyncio.Semaphore` to cap simultaneous work.
- **OpenAPI schema** — auto-generated API documentation.
- **Docker** — packaging the service so it runs identically anywhere.

### Why is this topic important?

A pipeline that only runs as a script isn't a product. An API lets a React front end (Day 6), agents (later days), and other services all use the same backend. Async + bounded concurrency means the service stays fast under load without overwhelming upstream APIs.

### Where is it used in real-world applications?

- Every modern backend API (FastAPI powers OpenAI-compatible servers, LangChain, many AI tools).
- Microservices communicate over HTTP — your `/ingest` endpoint is a microservice contract.
- Docker is how every company deploys: "build once, run anywhere."

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| Day 3 pipeline (`run_pipeline`, `Settings`) | The logic being wrapped | Yes |
| Pydantic models | Request/response contracts | Yes |
| HTTP basics (GET/POST, status codes, JSON) | What an API is | Yes |
| `async`/`await` | Python's async syntax | New today — explained below |
| Docker basics | Containers vs VMs | New today — explained below |

**Quick refresher — what is an API?**

An **API** (Application Programming Interface) is a contract: "send me a POST with JSON `{...}`, I'll return JSON `{...}`." It's how programs talk to each other. REST APIs use HTTP verbs: `GET` (read), `POST` (create/trigger), etc.

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Explain what `async`/`await` does and when it helps.
2. Create a FastAPI app with typed endpoints.
3. Define request/response models with pydantic.
4. Use `asyncio.Semaphore` to bound concurrency.
5. Publish an OpenAPI schema and test endpoints with `TestClient`.
6. Write a Dockerfile that builds and runs the service.
7. Explain what `/health`, `/ingest`, `/documents` should guarantee.

---

## 4. Concept-by-Concept Explanation

### 4.1 What is async Python?

**Sync (synchronous) code** runs one thing at a time — if you wait for a network call, everything waits.

**Async code** lets you *pause* while waiting (e.g., for an HTTP response) and *resume* when it's ready — meanwhile other requests get processed.

**Analogy:** A sync waiter takes your order, walks to the kitchen, waits in line, comes back, then serves the next table. An async waiter takes your order, hands it to the kitchen, serves other tables while waiting, then delivers your food when ready.

Key syntax:

```python
async def fetch_data():  # async function
    result = await client.get(...)  # await = pause until done
```

`async def` defines a coroutine; `await` suspends it without blocking the whole program. FastAPI runs many coroutines concurrently on one thread.

### 4.2 What is FastAPI?

FastAPI is a Python framework for APIs. You define:

- **Routes**: `@app.get("/health")`, `@app.post("/ingest")`.
- **Type hints**: FastAPI reads them to validate inputs/outputs automatically.
- **Pydantic models**: request body and response shapes.

It auto-generates **OpenAPI** (Swagger) docs at `/docs` — interactive API explorer.

### 4.3 Request/response contracts

A **contract** is a promise about shapes:

```python
class IngestRequest(BaseModel):
    markdown_dir: str | None = None
    csv_path: str | None = None


class IngestResponse(BaseModel):
    loaded: int
    skipped: int
    errors: list[str]
```

If a client sends wrong types, FastAPI returns `422 Unprocessable Entity` automatically — validation for free.

### 4.4 Bounded concurrency — `asyncio.Semaphore`

If 1000 requests hit `/ingest` at once and each triggers REST calls to a rate-limited upstream, you'll get banned. A **semaphore** is a counter: at most N tasks can hold it at once; others wait.

```python
semaphore = asyncio.Semaphore(5)  # max 5 concurrent ingestions

async with semaphore:  # acquire (wait if 5 already running)
    report = await run_pipeline_async(...)
# released automatically
```

### 4.5 What is Docker?

**Docker** packages your app + its dependencies into a **container** — a lightweight, isolated box that runs identically on any machine with Docker installed.

- **Image**: the recipe (Dockerfile → built image).
- **Container**: a running instance of the image.

**Analogy:** A container is a shipping container — your app, its Python version, and all libraries packed inside, so it works the same on your laptop, a server, or the cloud.

### 4.6 The three endpoints

| Endpoint | Method | Purpose | Contract |
|---|---|---|---|
| `/health` | GET | Is the service alive? | Returns `{"status": "ok"}` — cheap, no dependencies |
| `/ingest` | POST | Run the pipeline | Accepts source config, returns `IngestReport` |
| `/documents` | GET | List ingested documents | Returns document summaries for the UI |

---

## 5. Syntax and Code Examples

### 5.1 A minimal FastAPI app

```python
from fastapi import FastAPI

app = FastAPI(title="Atlas Copilot API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

- `FastAPI(...)` — creates the app; `title` shows in docs.
- `@app.get("/health")` — registers a GET route.
- `-> dict[str, str]` — return type hint; FastAPI uses it for the response model.

Run it:

```powershell
uv run uvicorn atlas_copilot.api:app --reload
```

Visit `http://localhost:8000/docs` — interactive Swagger UI.

### 5.2 Async endpoint with semaphore

```python
import asyncio
from fastapi import FastAPI, HTTPException
from atlas_copilot.ingest import Settings, run_pipeline

app = FastAPI()
_ingest_semaphore = asyncio.Semaphore(5)


@app.post("/ingest")
async def ingest(req: IngestRequest) -> IngestResponse:
    settings = Settings()
    async with _ingest_semaphore:
        # run_pipeline is sync — offload to thread pool so it doesn't block
        report = await asyncio.to_thread(
            run_pipeline,
            settings,
            markdown_dir=req.markdown_dir,
            csv_path=req.csv_path,
        )
    return IngestResponse(
        loaded=report.loaded,
        skipped=report.skipped,
        errors=report.errors,
    )
```

Key parts:

- `async def ingest` — FastAPI runs this concurrently.
- `async with _ingest_semaphore` — only 5 ingestions run at once; others queue.
- `asyncio.to_thread(run_pipeline, ...)` — `run_pipeline` is synchronous (blocking); `to_thread` runs it in a thread pool so the event loop stays free. **Critical**: never call blocking code directly in an async endpoint.
- `IngestRequest`/`IngestResponse` — pydantic models validate input/output.

### 5.3 The `/documents` endpoint

```python
@app.get("/documents")
def list_documents() -> list[DocumentSummary]:
    corpus = get_corpus()  # however you store the last ingested corpus
    return [
        DocumentSummary(id=d.id, title=d.title, source_uri=d.source_uri) for d in corpus.documents
    ]
```

### 5.4 Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy dependency files first (layer caching)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy source
COPY src/ ./src/

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000
CMD ["uvicorn", "atlas_copilot.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

Line by line:

- `FROM python:3.12-slim` — base image with Python 3.12, minimal size.
- `COPY --from=ghcr.io/astral-sh/uv:latest /uv ...` — copies the `uv` binary from its official image.
- `COPY pyproject.toml uv.lock ./` + `RUN uv sync --frozen --no-dev` — install deps first; Docker caches this layer so code changes don't reinstall deps.
- `--frozen` — use `uv.lock` exactly, fail if out of sync.
- `--no-dev` — skip pytest/ruff/mypy in production.
- `EXPOSE 8000` — documents the port (doesn't publish it; `-p` does).
- `CMD ["uvicorn", ...]` — start the ASGI server.

Build and run:

```powershell
docker build -t atlas-copilot .
docker run -p 8000:8000 atlas-copilot
# → http://localhost:8000/health returns {"status":"ok"}
```

### 5.5 Testing with FastAPI's TestClient

```python
from fastapi.testclient import TestClient
from atlas_copilot.api import app

client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_ingest_validation():
    resp = client.post("/ingest", json={"markdown_dir": 123})  # wrong type
    assert resp.status_code == 422
```

`TestClient` runs the app in-process — no server needed, fast tests.

---

## 6. Practical Implementation

### Step-by-step

1. `uv add fastapi uvicorn` (+ `httpx` already there for TestClient).
2. Create `src/atlas_copilot/api.py` with app, models, endpoints.
3. Add `IngestRequest`/`IngestResponse`/`DocumentSummary` pydantic models.
4. Wire `run_pipeline` behind `/ingest` with semaphore + `asyncio.to_thread`.
5. Add `/health` and `/documents`.
6. Write `tests/test_api.py` using `TestClient`.
7. Write `Dockerfile` + `.dockerignore` (`.venv`, `tests`, `docs`, `.git`).
8. Build and verify: `docker build -t atlas-copilot .` then `docker run -p 8000:8000 atlas-copilot` and curl `/health`.

### Common mistakes and solutions

| Mistake | Symptom | Fix |
|---|---|---|
| Calling sync `run_pipeline` directly in `async def` | Blocks event loop, all requests stall | `await asyncio.to_thread(...)` |
| No semaphore | Upstream API gets hammered, 429s | `asyncio.Semaphore(N)` |
| `/health` does heavy work | Health checks time out under load | Keep it trivial — just return ok |
| Forgetting `--no-dev` in Docker | Image bloated with pytest/ruff | `uv sync --frozen --no-dev` |
| `EXPOSE` but no `-p` in `docker run` | Can't reach container | `docker run -p 8000:8000` |
| Hardcoding secrets in Dockerfile | Leaked in image layers | Pass via `--env-file` or `-e` at runtime |
| No `.dockerignore` | `.venv` copied into image, huge/slow | Add `.dockerignore` |
| Returning ORM objects not dicts | Serialization errors | Return pydantic models or dicts |

---

## 7. Real-World Use Cases

- **FastAPI** powers OpenAI-compatible API servers, LangChain integrations, and most modern Python backends.
- **Async + semaphore** is how you protect rate-limited upstreams (OpenAI, Stripe, internal APIs).
- **OpenAPI schema** lets front-end teams generate TypeScript clients automatically.
- **Docker** is the deployment standard — Kubernetes, AWS ECS, Fly.io all run containers.
- **`/health` endpoints** are required by load balancers and orchestrators (Kubernetes liveness probes).

---

## 8. Hands-on Exercises

### Beginner

1. Run `uvicorn atlas_copilot.api:app --reload` and open `/docs`. Click "Try it out" on `/health`.
2. POST to `/ingest` with `{}` — what happens? Why?
3. Explain the difference between `def` and `async def` endpoints in FastAPI.

### Intermediate

4. Add a `GET /corpus/stats` endpoint returning counts of documents/tickets.
5. Add request validation: reject `/ingest` if both `markdown_dir` and `csv_path` are null.
6. Test that the semaphore limits concurrency: fire 10 concurrent `/ingest` requests and verify max 5 run at once (instrument with a counter).
7. Write a `TestClient` test for `/documents` returning 200 and a list.

### Advanced

8. Make `run_pipeline` itself async (convert loaders to `httpx.AsyncClient` + `aiofiles`) and remove `to_thread`.
9. Add API-key auth middleware: reject requests without `Authorization: Bearer <key>`.
10. Add request ID middleware that logs a unique ID per request for tracing.
11. Write a multi-stage Dockerfile that separates build deps from runtime for a smaller image.

---

## 9. Mini Project / Daily Assignment

**Assignment: Atlas Copilot Async API Service**

**Requirements:**

- `atlas_copilot.api` FastAPI app with `/health`, `/ingest`, `/documents`.
- Pydantic request/response contracts; OpenAPI schema published at `/docs`.
- Ingestion runs async with bounded concurrency (semaphore) and the existing retry policy.
- `/health` returns 200 quickly; `/ingest` returns `IngestReport`; `/documents` lists ingested docs.
- Working `Dockerfile`; service starts in container and answers `/health`.
- Tests via `TestClient` covering endpoints and validation errors.

**Expected input/output:**

```bash
curl http://localhost:8000/health
# → {"status":"ok"}

curl -X POST http://localhost:8000/ingest -H "Content-Type: application/json" -d '{"markdown_dir":"kb/"}'
# → {"loaded": 12, "skipped": 1, "errors": [...], ...}

curl http://localhost:8000/documents
# → [{"id":"vpn-setup","title":"VPN Setup Guide","source_uri":"file:///..."}, ...]
```

**Acceptance criteria:**

- [ ] `uvicorn atlas_copilot.api:app` starts without errors.
- [ ] `/docs` shows all three endpoints with schemas.
- [ ] `/ingest` validates input (422 on bad types).
- [ ] Semaphore caps concurrent ingestions.
- [ ] `docker build` + `docker run` → `/health` returns 200 from container.
- [ ] `uv run pytest` → API tests pass; coverage ≥ 80%.

---

## 10. Interview Preparation

**Q1: What does `async`/`await` actually do?**
A: `async def` defines a coroutine that can suspend at `await` points. The event loop runs many coroutines on one thread, switching when one awaits I/O — like a waiter serving many tables.

**Q2: Why use `asyncio.to_thread` for sync code in FastAPI?**
A: Sync blocking code (file I/O, CPU work) would freeze the event loop, stalling all requests. `to_thread` runs it in a thread pool so the loop stays responsive.

**Q3: What is a semaphore and when do you need one?**
A: A counter limiting concurrent access. Use it to cap simultaneous calls to a rate-limited resource (upstream API, database connections).

**Q4: What is OpenAPI and how does FastAPI generate it?**
A: OpenAPI is a spec for describing REST APIs. FastAPI auto-generates it from your type hints and pydantic models — free interactive docs at `/docs`.

**Q5: Explain the Dockerfile layer-caching trick.**
A: Copy `pyproject.toml`/`uv.lock` and install deps BEFORE copying source. Docker caches layers — code changes don't trigger reinstall.

**Q6: Scenario — `/ingest` takes 30s and blocks other requests. Diagnose.**
A: You're calling sync `run_pipeline` directly in an async endpoint. Fix: `await asyncio.to_thread(run_pipeline, ...)` or make the pipeline async.

**Q7: What's the difference between `EXPOSE` and `docker run -p`?**
A: `EXPOSE` documents the port in the image; `-p 8000:8000` actually publishes it to the host. You need `-p` to reach the container.

---

## 11. Common Mistakes and Best Practices

**Mistakes:**

- Blocking the event loop with sync calls in async endpoints.
- No concurrency limit → overwhelming upstream APIs.
- `/health` doing real work → fails under load, orchestrators kill the pod.
- Putting secrets in Dockerfile → leaked in image history.
- Forgetting `.dockerignore` → `.venv` and tests bloat the image.
- Returning raw dicts with wrong types → serialization errors at runtime.

**Best practices:**

- Keep `/health` trivial — it's a liveness check, not a diagnostics endpoint.
- Validate all inputs with pydantic; let FastAPI return 422 automatically.
- Use `asyncio.to_thread` for any blocking call inside async code.
- Bound all external concurrency with semaphores.
- Multi-stage or layer-cached Dockerfiles for fast builds.
- Test endpoints with `TestClient` — fast, no server needed.
- Version your API (`/v1/ingest`) once it stabilizes.

---

## 12. Daily Revision

**Key takeaways:**

- `async`/`await` = concurrency without threads; FastAPI runs coroutines on one event loop.
- Never call blocking code directly in `async def` — use `asyncio.to_thread`.
- `asyncio.Semaphore(N)` caps concurrent work — protects upstream APIs.
- Pydantic models = automatic request/response validation + OpenAPI docs.
- `/health` = trivial liveness check; `/ingest` = the work; `/documents` = read API.
- Dockerfile: base image → install deps (cached) → copy source → `uvicorn` CMD.
- `TestClient` tests endpoints in-process — fast and deterministic.

**One-line summary:** *Day 4 turns the pipeline into a service — async, validated, concurrency-safe, and deployable anywhere via Docker.*

---

## 13. Self-Assessment

### MCQs

1. `asyncio.Semaphore(5)` allows:
   - a) 5 total requests  b) 5 concurrent operations  c) 5 retries  d) 5 threads

2. `asyncio.to_thread` is used to:
   - a) Speed up sync code  b) Run blocking code without freezing the event loop  c) Create threads manually  d) Retry requests

3. FastAPI auto-generates:
   - a) Dockerfile  b) OpenAPI docs at /docs  c) Tests  d) Database schema

4. `EXPOSE 8000` in Dockerfile:
   - a) Publishes port to host  b) Documents the port  c) Opens firewall  d) Runs server

5. `/health` should:
   - a) Run the pipeline  b) Return quickly with status  c) Check database  d) Require auth

### Conceptual questions

6. Explain sync vs async with the waiter analogy.
7. Why is bounded concurrency important for `/ingest` specifically?
8. What does a 422 response mean and when does FastAPI return it?

### Coding questions

9. Write a FastAPI endpoint `POST /summarize` accepting `{"ticket_id": "T-1"}` and returning `{"summary": "..."}`.
10. Add a semaphore of 3 to a `/process` endpoint and explain the code.
11. Write a `TestClient` test asserting `/health` returns 200.

### Practical problem-solving

12. Your `/ingest` endpoint works but under load, upstream API returns 429s. Diagnose and fix.
13. Docker image is 2GB. What's likely wrong and how do you shrink it?
14. A teammate says "async is always faster." When is that false?

### Answer Key

1. **b** — semaphore limits concurrent holders to 5.
2. **b** — offloads blocking work to thread pool, keeps event loop free.
3. **b** — OpenAPI/Swagger at `/docs`.
4. **b** — documents intent; `-p` flag actually publishes.
5. **b** — trivial liveness check.
6. Sync = one waiter does everything sequentially. Async = waiter takes order, serves others while kitchen cooks, delivers when ready.
7. Each `/ingest` may call the rate-limited REST source. Unbounded concurrency → 429s/bans. Semaphore caps simultaneous upstream calls.
8. 422 = request body failed pydantic validation (wrong types, missing required fields). FastAPI returns it automatically.
9. ```python
   class SummarizeRequest(BaseModel): ticket_id: str
   class SummarizeResponse(BaseModel): summary: str
   @app.post("/summarize")
   async def summarize(req: SummarizeRequest) -> SummarizeResponse: ...
   ```
10. ```python
    sem = asyncio.Semaphore(3)
    @app.post("/process")
    async def process():
        async with sem:
            return await asyncio.to_thread(do_work)
    ```
11. ```python
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    ```
12. No concurrency limit → too many simultaneous upstream calls. Add `asyncio.Semaphore` and ensure REST loader's retry/backoff handles remaining 429s.
13. Probably `.venv` or `tests/` copied in, or `--dev` deps installed. Fix: `.dockerignore` + `uv sync --frozen --no-dev` + multi-stage build.
14. Async helps I/O-bound work (network, DB). For CPU-bound work (image processing, ML inference), it doesn't help — use processes or `asyncio.to_thread`/`ProcessPoolExecutor`.

---

## 14. End-of-Day Completion Checklist

- [ ] I can explain `async`/`await` and the event loop.
- [ ] I built a FastAPI app with `/health`, `/ingest`, `/documents`.
- [ ] Request/response models validate automatically (422 on bad input).
- [ ] Semaphore bounds concurrent ingestions.
- [ ] Blocking pipeline runs via `asyncio.to_thread`.
- [ ] OpenAPI docs visible at `/docs`.
- [ ] Dockerfile builds and container answers `/health`.
- [ ] `TestClient` tests pass; coverage ≥ 80%.
- [ ] I scored ≥10/14 on self-assessment.
- [ ] **Topics needing more practice:** async loaders, auth middleware, Docker multi-stage builds, WebSockets.

---

*Next: [Day 5 — Reliable Model Calls](day-05-llm-calls.md) — schema-validated LLM output, cost caps, and telemetry.*

---

## 15. Machine-Independent Development & Reproducibility

> Goal: recreate Day 4 on any fresh machine. Day 4 adds `fastapi` + `uvicorn` via uv, plus **Docker** for containerization — Docker is the one genuinely new tool to install.

### A. Environment Setup from Scratch

| Tool | Version | Install |
|---|---|---|
| uv | latest | https://docs.astral.sh/uv/getting-started/installation/ |
| Git | 2.x | https://git-scm.com/downloads |
| Docker Desktop | latest | https://www.docker.com/products/docker-desktop/ |
| Python 3.12 | auto via uv | — |

**OS:** Windows 10/11 (Docker Desktop with WSL2), macOS (Apple Silicon/Intel), Linux (Docker Engine).

**Install Docker:**

- Windows/macOS: download Docker Desktop installer → install → start it → wait for "Engine running" (whale icon steady).
- Linux: `curl -fsSL https://get.docker.com | sh` then `sudo usermod -aG docker $USER` and re-login.

**Verify:**

```powershell
docker --version        # Docker version 2x.x
docker run hello-world  # pulls test image, prints "Hello from Docker!"
uv --version
```

**PATH:** Docker Desktop adds itself; if `docker: command not found`, restart terminal or reinstall.

**Troubleshooting:**

- `docker: command not found` → Docker Desktop not started or PATH not refreshed; start Docker Desktop, restart terminal.
- `permission denied` on Linux → `sudo usermod -aG docker $USER` then log out/in.
- Docker Desktop won't start on Windows → enable WSL2 (`wsl --install` in admin PowerShell, reboot).
- `uvicorn` port in use → change port: `--port 8001`.

### B. Project Creation from Scratch

Clone Day 3 repo. Day 4 adds:

```
src/atlas_copilot/
└── api.py                # NEW — FastAPI app: /health, /ingest, /documents
Dockerfile                # NEW — container image recipe
.dockerignore             # NEW — excludes .venv, tests, docs, .git from image
tests/
└── test_api.py           # NEW — TestClient tests
```

`api.py` contains: `IngestRequest`/`IngestResponse`/`DocumentSummary` pydantic models, `app = FastAPI()`, `_ingest_semaphore = asyncio.Semaphore(5)`, and the three endpoints (§5).

### C. Step-by-Step Development Instructions

1. Terminal at project root (`git clone <url> && cd atlas_copilot-project`).
2. `uv add fastapi uvicorn`.
3. Create `src/atlas_copilot/api.py` (§5 code).
4. Create `tests/test_api.py` with `TestClient` tests.
5. Create `Dockerfile` + `.dockerignore` (§5.4).
6. `uv sync`.
7. `uv run ruff check . && uv run ruff format .` → clean.
8. `uv run mypy` → clean.
9. `uv run pytest` → all pass, coverage ≥ 80%.
10. `uv run uvicorn atlas_copilot.api:app --reload` → open `http://localhost:8000/docs`.
11. `curl http://localhost:8000/health` → `{"status":"ok"}`.
12. `docker build -t atlas-copilot .` then `docker run -p 8000:8000 atlas-copilot` → `curl localhost:8000/health`.
13. `git add -A && git commit -m "Day 4: async API + Docker" && git push`.

### D. IDE and Terminal Instructions

**Terminal:** `uv`/`git`/`docker`/`curl` commands from project root. `curl` exists on Win 10+ (PowerShell: `curl.exe` or `Invoke-RestMethod`).

**VS Code/Windsurf:** Python interpreter = `.venv` python (as Day 2). For Docker, install the **Docker** extension to view containers/images in the sidebar.

**File types:** `api.py` = FastAPI routes; `Dockerfile` = image recipe (no extension); `.dockerignore` = build exclusions.

### E. Dependencies and Version Management

- **New deps**: `fastapi`, `uvicorn` (runtime); `httpx` already present (TestClient uses it) — via `uv add`, locked in `uv.lock`.
- **Docker base image**: `python:3.12-slim` — pinned major.minor; `uv` binary copied from `ghcr.io/astral-sh/uv:latest`.
- **Production deps only in image**: `uv sync --frozen --no-dev` — pytest/ruff/mypy excluded.
- **Env vars**: same `ATLAS_*` settings; pass to container via `docker run -e ATLAS_REST_API_KEY=...` or `--env-file .env`.

### F. Testing and Verification

```powershell
uv run pytest                    # API tests via TestClient — no server needed
uv run uvicorn atlas_copilot.api:app --reload   # manual: http://localhost:8000/docs
curl http://localhost:8000/health               # {"status":"ok"}
docker build -t atlas-copilot .                 # builds image
docker run -p 8000:8000 atlas-copilot           # runs container
curl http://localhost:8000/health               # {"status":"ok"} from container
```

**Debug failures:**

- `Address already in use` → another process on 8000; use `--port 8001`.
- `/docs` 404 → app not running or wrong module path (`atlas_copilot.api:app`).
- Docker build slow first time → normal (pulls base image); subsequent builds cached.
- Container starts but `/health` fails → check `EXPOSE`/port mapping `-p 8000:8000`.
- `ModuleNotFoundError` in container → `uv sync --frozen` needs `uv.lock` + `pyproject.toml` copied before `src/` (layer order in Dockerfile).

### G. Machine-to-Machine Migration

Clone → `uv sync` → `uv run pytest` (API tests run without Docker). For container testing, install Docker Desktop/Engine on the new machine, then `docker build` + `docker run`. The `Dockerfile` + `uv.lock` guarantee identical images anywhere.

### H. Git and Project Management

```powershell
git add -A
git commit -m "Day 4: async FastAPI service + Dockerfile"
git push
```

Commit `Dockerfile`, `.dockerignore`, `api.py`, `test_api.py`, updated `pyproject.toml`/`uv.lock`. `.dockerignore` excludes `.venv`, `tests`, `docs`, `.git`, `learning-guides` from the image context.

### I. Final Reproducibility Checklist

- [ ] uv, Git, Docker installed from scratch on the new machine.
- [ ] `docker run hello-world` succeeds (engine working).
- [ ] `uv sync` installs fastapi + uvicorn.
- [ ] `api.py` + `Dockerfile` + `.dockerignore` created per §B.
- [ ] `uv run uvicorn atlas_copilot.api:app` serves `/health` = `{"status":"ok"}`.
- [ ] `docker build` + `docker run -p 8000:8000` → `/health` works from container.
- [ ] `uv run pytest` → TestClient tests pass, coverage ≥ 80%.
- [ ] No `.venv`/caches/`.env` in image or repo.
- [ ] Another beginner can recreate the service from §5 code + Dockerfile.

---

## 16. Complete Source Code Listing

> Every file Day 4 adds, verbatim. Start from the Day 3 project.

### Step 0: dependencies

```powershell
uv add fastapi uvicorn
```

`pyproject.toml` `dependencies` becomes:

```toml
dependencies = [
    "fastapi>=0.115.0",
    "httpx>=0.28.1",
    "pydantic>=2.14.4",
    "pydantic-settings>=2.15.0",
    "uvicorn>=0.30.0",
]
```

### File: `src/atlas_copilot/api.py`

```python
"""Async FastAPI service exposing the Atlas Copilot ingestion pipeline.

Endpoints:
- ``GET  /health``     — liveness probe, always cheap.
- ``POST /ingest``     — run the pipeline over the requested sources.
- ``GET  /documents``  — list documents from the most recent corpus.

Concurrency is bounded by ``_ingest_semaphore`` so a burst of requests
cannot overwhelm the rate-limited upstream REST source.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from pydantic import BaseModel

from atlas_copilot.ingest import Settings, run_pipeline
from atlas_copilot.models import Corpus


class _State:
    """Mutable service state: settings, REST client, last corpus."""

    def __init__(self) -> None:
        self.settings = Settings()
        self.rest_client = httpx.Client(base_url=self.settings.rest_base_url)
        self.corpus = Corpus()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.atlas = _State()
    yield
    app.state.atlas.rest_client.close()


app = FastAPI(title="Atlas Copilot API", version="0.1.0", lifespan=lifespan)

# Bound concurrent ingestions so we never overwhelm upstream sources.
_ingest_semaphore = asyncio.Semaphore(5)


# --- Contracts ---


class IngestRequest(BaseModel):
    """Which sources to ingest. ``None`` disables a source."""

    markdown_dir: str | None = None
    csv_path: str | None = None
    include_rest: bool = True


class QualityIssueOut(BaseModel):
    severity: str
    source: str
    message: str


class IngestResponse(BaseModel):
    loaded: int
    skipped: int
    errors: list[str]
    quality_issues: list[QualityIssueOut]
    documents: int
    tickets: int


class DocumentSummary(BaseModel):
    id: str
    title: str
    source_uri: str


class HealthResponse(BaseModel):
    status: str = "ok"


# --- Endpoints ---


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness probe — must stay cheap and dependency-free."""
    return HealthResponse()


@app.post("/ingest", response_model=IngestResponse)
async def ingest(req: IngestRequest) -> IngestResponse:
    """Run the ingestion pipeline over the requested sources."""
    state: _State = app.state.atlas

    async with _ingest_semaphore:
        # run_pipeline is synchronous — offload to a thread so the event
        # loop stays free for other requests.
        report = await asyncio.to_thread(
            run_pipeline,
            state.settings,
            markdown_dir=req.markdown_dir,
            csv_path=req.csv_path,
            rest_client=state.rest_client,
            include_rest=req.include_rest,
        )

    state.corpus = report.corpus
    return IngestResponse(
        loaded=report.loaded,
        skipped=report.skipped,
        errors=report.errors,
        quality_issues=[
            QualityIssueOut(severity=i.severity, source=i.source, message=i.message)
            for i in report.quality_issues
        ],
        documents=len(report.corpus.documents),
        tickets=len(report.corpus.tickets),
    )


@app.get("/documents", response_model=list[DocumentSummary])
def list_documents() -> list[DocumentSummary]:
    """List documents from the most recently ingested corpus."""
    state: _State = app.state.atlas
    return [
        DocumentSummary(id=d.id, title=d.title, source_uri=d.source_uri)
        for d in state.corpus.documents
    ]
```

### File: `tests/test_api.py`

```python
"""Tests for the Atlas Copilot FastAPI service."""

from collections.abc import Callable
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from atlas_copilot.api import app


def mock_client(
    handler: Callable[[httpx.Request], httpx.Response],
) -> httpx.Client:
    return httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://api.test",
    )


def empty_rest_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"items": [], "has_more": False})


def use_mock_rest() -> None:
    """Point the app's REST client at an empty mock (call inside `with`)."""
    app.state.atlas.rest_client = mock_client(empty_rest_handler)


def test_health() -> None:
    with TestClient(app) as client:
        use_mock_rest()
        resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_ingest_validation_error() -> None:
    with TestClient(app) as client:
        use_mock_rest()
        resp = client.post("/ingest", json={"markdown_dir": 123})
    assert resp.status_code == 422


def test_documents_empty_before_ingest() -> None:
    with TestClient(app) as client:
        use_mock_rest()
        resp = client.get("/documents")
    assert resp.status_code == 200
    assert resp.json() == []


def test_ingest_markdown_and_list_documents(tmp_path: Path) -> None:
    (tmp_path / "guide.md").write_text(
        "---\nid: guide-1\ntitle: Setup Guide\n---\n# Setup\n\nSteps.\n",
        encoding="utf-8",
    )
    with TestClient(app) as client:
        use_mock_rest()
        resp = client.post(
            "/ingest",
            json={"markdown_dir": str(tmp_path), "include_rest": False},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["loaded"] == 1
        assert body["documents"] == 1
        assert body["skipped"] == 0

        docs = client.get("/documents")
        assert docs.status_code == 200
        assert docs.json() == [
            {
                "id": "guide-1",
                "title": "Setup Guide",
                "source_uri": (tmp_path / "guide.md").as_uri(),
            }
        ]


def test_ingest_reports_skipped_rows(tmp_path: Path) -> None:
    csv_file = tmp_path / "tickets.csv"
    csv_file.write_text(
        "id,title,requester,description\nT-1,Login fails,jane@x.com,desc\n,, , ,\n",
        encoding="utf-8",
    )
    with TestClient(app) as client:
        use_mock_rest()
        resp = client.post(
            "/ingest",
            json={"csv_path": str(csv_file), "include_rest": False},
        )
        body = resp.json()
        assert body["loaded"] == 1
        assert body["skipped"] == 1
        assert body["tickets"] == 1
        assert any("row 3" in e for e in body["errors"])
```

### File: `Dockerfile` (project root)

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install uv from its official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy dependency manifests first so this layer is cached across code changes
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy application source
COPY src/ ./src/

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

CMD ["uvicorn", "atlas_copilot.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

### File: `.dockerignore` (project root)

```text
.venv/
.git/
.gitignore
.pytest_cache/
.ruff_cache/
.mypy_cache/
.coverage
__pycache__/
*.pyc
tests/
docs/
learning-guides/
.vscode/
.env
```

### Build & verify commands

```powershell
uv sync
uv run ruff check . && uv run ruff format .
uv run mypy          # → Success: no issues found
uv run pytest        # → all pass, coverage ≥ 80%

uv run uvicorn atlas_copilot.api:app --reload
# → open http://localhost:8000/docs (Swagger UI)
# → curl http://localhost:8000/health → {"status":"ok"}

docker build -t atlas-copilot .
docker run -p 8000:8000 atlas-copilot
# → curl http://localhost:8000/health → {"status":"ok"} from container
```

### Line-by-line highlights

- `@asynccontextmanager` + `lifespan` — FastAPI startup/shutdown hook: creates `_State` (settings, REST client, empty corpus) on boot, closes the HTTP client on shutdown.
- `app.state.atlas` — attaches state to the app so endpoints can reach it.
- `_ingest_semaphore = asyncio.Semaphore(5)` — at most 5 ingestions run concurrently; the rest queue.
- `async def ingest` — async endpoint; FastAPI runs it on the event loop.
- `await asyncio.to_thread(run_pipeline, ...)` — `run_pipeline` is sync/blocking; `to_thread` runs it in a worker thread so the event loop isn't frozen.
- `response_model=IngestResponse` — FastAPI validates/serializes output against the pydantic model automatically.
- `TestClient(app)` — in-process test client; `with` triggers lifespan startup.
- `use_mock_rest()` — swaps the app's REST client for an `httpx.MockTransport` fake so tests never hit the network.
- Dockerfile layer order — `pyproject.toml`/`uv.lock` copied and `uv sync` run BEFORE `src/`, so code changes don't bust the dependency cache.
- `uv sync --frozen --no-dev` — installs exactly `uv.lock` versions, skips pytest/ruff/mypy in the image.
