# Day 3 — The Ingestion Pipeline

> **Evolving Project:** Atlas Copilot.
> **Module:** M1 — Python Foundations for AI Engineers.
> **Goal:** Build `atlas_copilot.ingest` — a pipeline that loads Markdown docs, CSV tickets, and a paginated REST API into one validated, clean `Corpus`.
> **Prerequisites:** [Day 1](day-01-reproducible-environments.md) · [Day 2 — Typed Models](day-02-typed-models.md)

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

Atlas Copilot's AI is only as good as its data. Today you build the **ingestion pipeline** — the machinery that turns three messy real-world sources into one trustworthy corpus:

- **Markdown files** → `Document` objects (knowledge base)
- **CSV export** → `Ticket` objects (support tickets)
- **Paginated REST API** → `Ticket` objects (live ticket system)

Along the way you'll learn: ETL concepts, front-matter parsing, CSV handling, HTTP clients with retries/backoff, environment-based configuration, and data-quality checks.

### Why is this topic important?

Real enterprise data is **dirty**: missing columns, malformed rows, flaky APIs, rate limits. A pipeline that crashes on the first bad row is useless. Today's pipeline is judged on **how it behaves when things go wrong** — skip bad records, retry flaky calls, and report everything.

### Where is it used in real-world applications?

- Every data team runs ETL/ELT pipelines (Airbyte, Fivetran, custom scripts).
- Every backend integrates external APIs — retries/timeouts are non-negotiable.
- "Data quality checks" are what separate a demo from a production system.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| Day 2 models (`Ticket`, `Document`, `Corpus`) | The validation targets | Yes — loaders produce these |
| `pathlib.Path` | Modern file/folder handling | Yes — markdown/csv loaders |
| `csv` module | Reading CSV files | Yes |
| `httpx` | HTTP client library | Yes — REST loader |
| `pydantic-settings` | Env-var configuration | Yes — `Settings` |
| `pytest` `tmp_path`, `monkeypatch` | Test fixtures | Yes — tests |
| `httpx.MockTransport` | Fake HTTP for tests | Yes — REST tests |

**Quick refresher — `pathlib`:**

```python
from pathlib import Path

p = Path("docs") / "guide.md"  # joins paths safely
p.read_text()  # reads file as string
p.is_dir()  # True if it's a folder
```

`pathlib` replaces old `os.path` string manipulation with an object-oriented API.

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Explain the **ETL pattern** (Extract → Transform → Load) and map it to this pipeline.
2. Parse **front matter** (YAML-style metadata at the top of a Markdown file).
3. Read CSV files with `csv.DictReader` and handle malformed rows.
4. Make HTTP requests with `httpx`, including timeouts and retries with exponential backoff.
5. Handle **pagination** — fetching data page by page until exhausted.
6. Configure the app via environment variables with `pydantic-settings`.
7. Write **data-quality checks** that flag suspicious records.
8. Test failure paths: missing files, bad rows, HTTP 500s, timeouts.

---

## 4. Concept-by-Concept Explanation

### 4.1 What is ETL / an ingestion pipeline?

**ETL** = **E**xtract, **T**ransform, **L**oad:

- **Extract**: pull raw data from sources (files, APIs, databases).
- **Transform**: clean, validate, normalize into your internal schema.
- **Load**: store the clean result (here: an in-memory `Corpus`).

Our pipeline: Markdown/CSV/REST → validate with pydantic → `Corpus`.

**Analogy:** A water treatment plant. Sources are rivers (dirty water), treatment is validation/filtering, and the reservoir is the clean `Corpus` everyone drinks from.

### 4.2 Front matter — metadata in Markdown

Markdown files can start with a `---` block containing `key: value` pairs:

```markdown
---
id: vpn-setup
title: VPN Setup Guide
---
# VPN Setup

Steps to configure VPN...
```

This is **front matter** — metadata separated from the body. We parse it to get `id` and `title` without guessing from content.

### 4.3 CSV — the universal (messy) export format

CSV = Comma-Separated Values. `csv.DictReader` turns each row into a dict keyed by the header:

```csv
id,title,requester,description
T-1,Login fails,jane@x.com,Cannot log in
```

```python
{"id": "T-1", "title": "Login fails", "requester": "jane@x.com", "description": "Cannot log in"}
```

Real CSVs have missing values, extra whitespace, bad priorities — the loader must skip bad rows, not crash.

### 4.4 HTTP clients and `httpx`

`httpx` is a modern HTTP library (like `requests` but async-capable). Key concepts:

- **Client**: reusable object holding base URL, headers, timeouts.
- **Timeout**: max seconds to wait — prevents hanging forever.
- **Status codes**: 200 OK, 429 rate-limited, 500 server error, 503 unavailable.
- **Pagination**: large datasets split into pages (`?page=1&page_size=100`).

### 4.5 Retries and exponential backoff

Networks fail. Instead of crashing, **retry** failed requests:

- **Exponential backoff**: wait 0.5s, then 1s, then 2s, then 4s... gives the server time to recover and avoids hammering it.
- **Retryable errors**: timeouts, connection errors, 429, 5xx.
- **Non-retryable**: 400 (bad request), 404 (not found) — retrying won't help.

### 4.6 Environment-based configuration

Secrets (API keys) and environment-specific values (URLs, timeouts) must **never** be hardcoded. `pydantic-settings` reads them from environment variables:

```
ATLAS_REST_BASE_URL=https://api.example.com
ATLAS_REST_API_KEY=sk-secret
```

`SecretStr` wraps secrets so they don't appear in logs or `repr()`.

### 4.7 Data-quality checks

After loading, run checks on the merged corpus:

- **Duplicate IDs** — two records claiming the same identity = error.
- **Empty required-ish fields** — a ticket with no description is suspicious = warning.

Quality checks turn "garbage in" into "visible problems out" — you can't fix what you can't see.

---

## 5. Syntax and Code Examples

### 5.1 `SourceResult` — the loader return type

```python
@dataclass
class SourceResult[T]:
    source: str
    items: list[T] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def skipped(self) -> int:
        return len(self.errors)
```

- `SourceResult[T]` — PEP 695 generic: works for `SourceResult[Document]` or `SourceResult[Ticket]`.
- `items` — successfully loaded records.
- `errors` — human-readable strings describing skipped/failed records.
- `skipped` — convenience property = number of errors.

Every loader returns this — uniform interface regardless of source.

### 5.2 Front-matter parsing

```python
def _parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text

    lines = text.splitlines()
    end = next(
        (i for i in range(1, len(lines)) if lines[i].strip() == "---"),
        None,
    )
    if end is None:
        raise ValueError("unterminated front matter")

    meta: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        if ":" not in line:
            raise ValueError(f"invalid front-matter line: {line!r}")
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()

    body = "\n".join(lines[end + 1 :]).strip()
    return meta, body
```

Key parts:

- `text.startswith("---")` — only parse if front matter exists.
- `next((i for i in ...), None)` — find the closing `---` line index, or `None`.
- `line.partition(":")` — splits `"id: vpn"` into `("id", ":", "vpn")` — safer than `split(":")` which breaks on values containing colons.
- Returns `(meta_dict, body_text)`.

### 5.3 Markdown loader

```python
def load_markdown_dir(directory: str | Path) -> SourceResult[Document]:
    result = SourceResult[Document](source="markdown")
    root = Path(directory)

    if not root.is_dir():
        result.errors.append(f"directory not found: {root}")
        return result

    for path in sorted(root.rglob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
            meta, body = _parse_front_matter(text)
            doc_id = meta.get("id") or path.stem
            title = meta.get("title") or _title_from_body(body, path.stem)
            result.items.append(
                Document(
                    id=doc_id,
                    title=title,
                    source_uri=path.as_uri(),
                    content=body or text,
                )
            )
        except (OSError, ValueError, PydanticValidationError) as exc:
            result.errors.append(f"{path.name}: {exc}")

    return result
```

- `root.rglob("*.md")` — recursively find all `.md` files.
- `path.stem` — filename without extension (`vpn-setup` from `vpn-setup.md`).
- `path.as_uri()` — converts to `file:///D:/...` URI for `source_uri`.
- `meta.get("id") or path.stem` — front matter wins; filename is fallback.
- `except (...)` — catches file errors, parse errors, validation errors → records error, continues to next file.

### 5.4 CSV loader

```python
def load_tickets_csv(path: str | Path) -> SourceResult[Ticket]:
    result = SourceResult[Ticket](source="csv")
    csv_path = Path(path)

    if not csv_path.is_file():
        result.errors.append(f"file not found: {csv_path}")
        return result

    with csv_path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        missing = _EXPECTED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            result.errors.append(f"missing columns: {sorted(missing)}")
            return result

        for row_num, row in enumerate(reader, start=2):
            try:
                result.items.append(
                    Ticket(
                        id=row["id"].strip(),
                        title=row["title"].strip(),
                        requester=row["requester"].strip(),
                        description=(row.get("description") or "").strip(),
                        priority=TicketPriority((row.get("priority") or "medium").strip().lower()),
                        status=TicketStatus((row.get("status") or "open").strip().lower()),
                    )
                )
            except (ValueError, PydanticValidationError) as exc:
                result.errors.append(f"row {row_num}: {exc}")

    return result
```

- `csv.DictReader` — each row → dict keyed by header names.
- `enumerate(reader, start=2)` — row numbers for error messages (row 1 is the header).
- `row.get("description") or ""` — missing column → empty string, not crash.
- `.strip().lower()` — normalize whitespace and case before enum lookup.
- `TicketPriority(...)` / `TicketStatus(...)` — raises `ValueError` on bad values → caught, row skipped.

### 5.5 REST loader with retries

```python
def _request_with_retry(
    client: httpx.Client,
    url: str,
    params: dict[str, int | str],
    settings: Settings,
) -> httpx.Response:
    headers = {}
    if settings.rest_api_key is not None:
        headers["Authorization"] = f"Bearer {settings.rest_api_key.get_secret_value()}"

    last_exc: Exception | None = None
    for attempt in range(settings.rest_max_retries + 1):
        try:
            response = client.get(
                url, params=params, headers=headers, timeout=settings.rest_timeout_seconds
            )
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
        else:
            if response.status_code not in _RETRYABLE_STATUSES:
                response.raise_for_status()
                return response
            last_exc = httpx.HTTPStatusError(...)

        if attempt < settings.rest_max_retries:
            delay = settings.rest_backoff_base_seconds * (2**attempt)
            time.sleep(delay)

    raise httpx.HTTPError(f"request failed after {settings.rest_max_retries + 1} attempts")
```

- `for attempt in range(max_retries + 1)` — `+1` because attempt 0 is the first try.
- `except (TimeoutException, TransportError)` — network-level failures.
- `response.status_code not in _RETRYABLE_STATUSES` — 200/400/404 return immediately; 429/5xx retry.
- `2**attempt` — exponential backoff: 1×, 2×, 4× base delay.
- `time.sleep(delay)` — actually wait between retries.

### 5.6 Pagination loop

```python
page = 1
while True:
    response = _request_with_retry(
        client, "/tickets", {"page": page, "page_size": settings.rest_page_size}, settings
    )
    payload = response.json()
    items = payload.get("items") if isinstance(payload, dict) else payload
    # ... validate each record ...
    has_more = bool(payload.get("has_more")) if isinstance(payload, dict) else False
    if not has_more or not items:
        break
    page += 1
```

- `while True` + `break` — keep fetching until `has_more` is false or a page is empty (safety against infinite loops).
- `payload.get("items")` — API contract: `{"items": [...], "has_more": bool}`.

### 5.7 Settings via environment

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ATLAS_",
        env_file=".env",
        extra="ignore",
    )
    rest_base_url: str = "https://api.example.com"
    rest_api_key: SecretStr | None = None
    rest_timeout_seconds: float = Field(default=10.0, gt=0)
    rest_max_retries: int = Field(default=3, ge=0)
    rest_backoff_base_seconds: float = Field(default=0.5, ge=0)
    rest_page_size: int = Field(default=100, ge=1, le=1000)
```

- `env_prefix="ATLAS_"` — `rest_base_url` reads `ATLAS_REST_BASE_URL`.
- `SecretStr` — secret values are masked in logs/repr.
- `Field(gt=0)` — validation: timeout must be positive.

### 5.8 Quality checks

```python
def check_corpus(corpus: Corpus) -> list[QualityIssue]:
    issues: list[QualityIssue] = []
    for label, items in (("document", corpus.documents), ("ticket", corpus.tickets)):
        seen: set[str] = set()
        for item in items:
            if item.id in seen:
                issues.append(QualityIssue("error", label, f"duplicate id: {item.id}"))
            seen.add(item.id)
    for ticket in corpus.tickets:
        if not ticket.description.strip():
            issues.append(
                QualityIssue("warning", "ticket", f"ticket {ticket.id} has an empty description")
            )
    return issues
```

- `seen: set[str]` — O(1) duplicate detection.
- Severity `"error"` vs `"warning"` — errors are blocking, warnings are suspicious.

---

## 6. Practical Implementation

### Project structure

```
src/atlas_copilot/ingest/
├── __init__.py       # exports: Settings, run_pipeline, check_corpus, Corpus
├── types.py          # SourceResult[T] generic
├── settings.py       # pydantic-settings config
├── markdown.py       # load_markdown_dir()
├── csv_source.py     # load_tickets_csv()
├── rest.py           # load_tickets_rest() + _request_with_retry()
├── pipeline.py       # run_pipeline() orchestrator
└── quality.py        # check_corpus()
```

Plus `src/atlas_copilot/models/corpus.py` — the `Corpus` model.

### Step-by-step

1. `uv add httpx pydantic-settings`
2. Create `ingest/` package files (above).
3. Add `Corpus` model to `models/`.
4. Write `tests/test_ingest.py` — ~19 tests covering all loaders, retries, quality, pipeline, settings.
5. Run gates: `ruff check`, `ruff format`, `mypy`, `pytest`.

### Testing the REST loader without a real server

```python
def mock_client(handler) -> httpx.Client:
    return httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://api.test",
    )


def handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"items": [ticket_payload()], "has_more": False})


result = load_tickets_rest(make_settings(), client=mock_client(handler))
```

`MockTransport` intercepts HTTP calls and routes them to your Python function — no network needed. This is how you test retries, timeouts, and pagination deterministically.

### Common mistakes and solutions

| Mistake | Symptom | Fix |
|---|---|---|
| `requests` instead of `httpx` | Works but inconsistent with async later | Use `httpx` — async-ready |
| No timeout on HTTP call | Pipeline hangs forever | Always pass `timeout=` |
| Retrying 400 errors | Wasted calls, slower | Only retry 429/5xx/timeouts |
| `sleep(1)` fixed delay | Thundering herd | Exponential backoff `base * 2**attempt` |
| Crash on first bad CSV row | Whole file lost | try/except per row, collect errors |
| Hardcoded API key | Secret in git | `SecretStr` + env var + `.env` gitignored |
| Infinite pagination loop | `while True` never breaks | Break on `not has_more` OR empty page |
| `csv.reader` instead of `DictReader` | Manual index juggling | `DictReader` gives named access |

---

## 7. Real-World Use Cases

- **Airbyte/Fivetran**: ETL connectors that extract from APIs/DBs and load to warehouses — same pattern.
- **Stripe/Twilio webhooks**: retry logic with exponential backoff is standard for payment APIs.
- **GitHub API clients**: handle rate limits (429) with backoff — exactly what we built.
- **Data lakes**: raw CSV/JSON lands first, validation/quality checks run before downstream use.
- **Microservices**: each service exposes paginated REST APIs; clients must handle partial pages and retries.

---

## 8. Hands-on Exercises

### Beginner

1. Run `load_markdown_dir` on a folder with two `.md` files — one with front matter, one without. Print the resulting Documents.
2. Create a CSV with 5 rows, one having an invalid `priority`. Run `load_tickets_csv` and check `result.skipped`.
3. Explain what `SourceResult.errors` contains after a run with 2 bad rows.

### Intermediate

4. Add a `load_documents_csv` loader for a documents CSV (columns: `id,title,source_uri,content`).
5. Modify the REST loader to also handle a `Link` header-based pagination (instead of `has_more`).
6. Add a `max_pages` safety limit to the REST loader and test it.
7. Write a test where the REST API returns a 429 twice then 200 — verify 3 calls were made.

### Advanced

8. Add async support: make `load_tickets_rest` use `httpx.AsyncClient` and `asyncio.gather` for concurrent page fetches.
9. Implement a `--source` CLI flag so `atlas ingest --source markdown --source csv` runs selected loaders.
10. Add a `corpus_stats()` function returning counts by source, skip rate, and quality issue severity.
11. Write a property-based test (hypothesis) generating random CSV rows and asserting no crashes.

---

## 9. Mini Project / Daily Assignment

**Assignment: Atlas Copilot Ingestion Pipeline**

**Requirements:**

- `atlas_copilot.ingest` package with loaders for Markdown, CSV, REST.
- All records validated into `Ticket`/`Document`/`Corpus` models.
- REST loader: pagination, retries with exponential backoff, timeouts, auth header.
- Malformed records skipped with errors logged; source failures don't crash the run.
- `Settings` via `ATLAS_*` env vars; secrets as `SecretStr`.
- `check_corpus()` data-quality checks (duplicates, empty fields).
- `run_pipeline()` orchestrates all sources into one `Corpus` + `IngestReport`.
- Tests covering: valid loads, malformed rows, missing files, HTTP 500/429/timeout retries, pagination, quality issues, env config.

**Expected input/output:**

```python
report = run_pipeline(Settings(), markdown_dir="kb/", csv_path="tickets.csv")
# report.loaded == 15, report.skipped == 2, report.errors == [...],
# report.quality_issues == [QualityIssue("error", "ticket", "duplicate id: T-1"), ...]
```

**Acceptance criteria:**

- [ ] Three sources load and merge into one `Corpus`.
- [ ] Bad rows/records are skipped, not fatal.
- [ ] REST retries on 500/429/timeout with backoff (verified by tests).
- [ ] No secrets in code; config via env vars.
- [ ] `uv run pytest` → all pass, coverage ≥ 80%.
- [ ] `uv run mypy` → clean.

---

## 10. Interview Preparation

**Q1: What is ETL and how does it apply here?**
A: Extract (load from sources), Transform (validate/normalize into models), Load (merge into Corpus). Our loaders extract, pydantic transforms, `run_pipeline` loads.

**Q2: Why exponential backoff instead of fixed delay?**
A: Fixed delays can hammer a struggling server (thundering herd). Exponential backoff gives it progressively more time to recover and spreads retry load.

**Q3: Which HTTP status codes should you retry?**
A: 429 (rate limit), 500/502/503/504 (server errors), timeouts, connection errors. Never retry 400/404 — the request itself is wrong.

**Q4: How do you handle pagination?**
A: Loop requesting `?page=N` until `has_more` is false or a page returns empty. Always include a safety limit to prevent infinite loops.

**Q5: Why `SecretStr` for API keys?**
A: It prevents accidental logging — `str(secret)` shows `**********` instead of the real value. Real value only via `.get_secret_value()`.

**Q6: Scenario — the REST API returns 200 but with malformed JSON records. What happens?**
A: Each record fails `Ticket.model_validate`, gets caught, appended to `errors`, and skipped. Valid records still load. The run completes with `skipped > 0`.

**Q7: What's the difference between `csv.reader` and `csv.DictReader`?**
A: `reader` yields lists (positional access); `DictReader` yields dicts keyed by header (named access). DictReader is safer for wide/variable CSVs.

---

## 11. Common Mistakes and Best Practices

**Mistakes:**

- Letting one bad record kill the whole load — always isolate failures per record.
- No timeout on HTTP calls — pipelines hang indefinitely.
- Retrying non-retryable errors (400/404) — wastes time, masks bugs.
- Hardcoding URLs/keys — use env config.
- Ignoring partial pages — a page with 0 valid items but `has_more=true` can loop forever; break on empty.
- Not logging which row/record failed — errors must be actionable.

**Best practices:**

- Return a `SourceResult` from every loader — uniform interface.
- Validate at the boundary (loader) — trust internal code downstream.
- Normalize early: strip whitespace, lowercase enums, parse dates at load time.
- Test with `MockTransport` — deterministic, no network, fast.
- Run quality checks after merge — catch cross-source issues (duplicate IDs).
- Keep `errors` human-readable: include file name, row number, or page number.

---

## 12. Daily Revision

**Key takeaways:**

- ETL: Extract → Transform → Load; loaders extract, pydantic transforms, pipeline loads.
- `SourceResult[T]` gives every loader the same return shape: items + errors + skipped.
- Front matter = metadata block at top of Markdown; parse `key: value` lines.
- `csv.DictReader` → dicts per row; skip bad rows with try/except.
- `httpx` + retries + exponential backoff + timeout = resilient REST client.
- Pagination: loop until `has_more` false or empty page; always have a safety break.
- `pydantic-settings` + `SecretStr` = secure env-based config.
- Quality checks surface problems: duplicate IDs (error), empty fields (warning).

**One-line summary:** *Day 3 is about trust — the pipeline turns messy reality into a clean corpus, and tells you exactly what it couldn't handle.*

---

## 13. Self-Assessment

### MCQs

1. `csv.DictReader` returns:
   - a) Lists of values  b) Dicts keyed by header  c) Strings  d) Tuples

2. Exponential backoff means delays of:
   - a) 1s, 1s, 1s  b) 0.5s, 1s, 2s, 4s  c) 4s, 2s, 1s  d) Random

3. Which status code should NOT be retried?
   - a) 429  b) 500  c) 404  d) 503

4. `SourceResult.skipped` equals:
   - a) len(items)  b) len(errors)  c) total rows  d) 0

5. `SecretStr` prevents:
   - a) Network calls  b) Accidental secret leakage in logs  c) Validation  d) Pagination

### Conceptual questions

6. Why skip bad records instead of failing the whole load?
7. Explain the difference between a "source-level" error and a "record-level" error. Give examples.
8. Why is `has_more` OR empty-page check needed for pagination safety?

### Coding questions

9. Write a function that reads a `.md` file and returns `(front_matter_dict, body)`.
10. Write the retry loop for an HTTP GET that retries on 500 up to 3 times.
11. Add a quality check that flags tickets with `priority=URGENT` but `status=OPEN` for more than 7 days.

### Practical problem-solving

12. Your CSV has a column `Priority` (capital P) but code expects `priority`. What happens and how do you fix it?
13. The REST API returns `{"data": [...], "next": "..."}` instead of `{"items": [...], "has_more": bool}`. How do you adapt?
14. Coverage shows `rest.py` at 92% — which lines are likely uncovered and how do you test them?

### Answer Key

1. **b** — DictReader yields dicts keyed by column names.
2. **b** — base × 2^attempt: 0.5, 1, 2, 4...
3. **c** — 404 means the resource doesn't exist; retrying won't help.
4. **b** — skipped = number of errors recorded.
5. **b** — masks the secret value in repr/logs.
6. One bad record shouldn't lose thousands of good ones. Skipping + logging lets the pipeline complete and surfaces issues for review.
7. Source-level: file missing, API down, bad columns — affects whole source. Record-level: one bad row/JSON object — affects one item. Source errors → `errors` list; record errors → also `errors` but per-record.
8. If API returns `has_more=true` but empty items repeatedly, you loop forever. Breaking on empty page is a safety net.
9. See `_parse_front_matter` in §5.2.
10. See `_request_with_retry` in §5.5.
11. Add to `check_corpus`: `if t.priority == URGENT and t.status == OPEN and (now - t.created_at).days > 7: issues.append(...)`.
12. `row.get("priority")` returns `None` → defaults to "medium". Fix: normalize headers (`reader.fieldnames` → lowercase) or use `csv.DictReader(fh)` with a header-mapping step.
13. Change `payload.get("items")` → `payload.get("data")`, and derive `has_more` from `payload.get("next") is not None`.
14. Likely the final `raise httpx.HTTPError` (retries exhausted) and the `owns_client` close path. Test with `rest_max_retries=0` and always-failing handler; test without passing a client.

---

## 14. End-of-Day Completion Checklist

- [ ] I can explain ETL and map it to our loaders.
- [ ] I implemented all three loaders (markdown, csv, rest).
- [ ] REST loader has retries, backoff, timeout, auth, pagination.
- [ ] Malformed records are skipped with errors, not crashes.
- [ ] `Settings` reads env vars; no secrets in code.
- [ ] `check_corpus` flags duplicates and empty fields.
- [ ] `run_pipeline` merges all sources into one `Corpus`.
- [ ] Tests cover failure paths (missing files, bad rows, HTTP errors, timeouts).
- [ ] `uv run pytest` → all pass, coverage ≥ 80%; `uv run mypy` → clean.
- [ ] I scored ≥10/14 on self-assessment.
- [ ] **Topics needing more practice:** async HTTP, hypothesis property tests, CSV edge cases (quoted fields, BOM).

---

*Next: [Day 4 — The Async API Service](day-04-async-api.md) — wrapping the pipeline in FastAPI with Docker.*

---

## 15. Machine-Independent Development & Reproducibility

> Goal: recreate Day 3 on any fresh machine. Day 3 adds `httpx` + `pydantic-settings` via uv; tests use `httpx.MockTransport` so no real API key or network is needed.

### A. Environment Setup from Scratch

| Tool | Version | Install |
|---|---|---|
| uv | latest | https://docs.astral.sh/uv/getting-started/installation/ |
| Git | 2.x | https://git-scm.com/downloads |
| Python 3.12 | auto via uv | — |

**OS:** Windows/macOS/Linux — same uv install commands as Day 1.

**Verify:** `uv --version`, `git --version`.

**Day 3 specific:** no extra tools needed. The REST loader is tested with `httpx.MockTransport` — you do NOT need a real API key or network access to run tests. For real REST calls you'd set `ATLAS_REST_BASE_URL` + `ATLAS_REST_API_KEY` env vars (see §E).

**Troubleshooting:** `uv: command not found` → PATH/restart. Tests hitting real network → you're not using `MockTransport`; check `tests/test_ingest.py` passes `client=mock_client(handler)`.

### B. Project Creation from Scratch

Clone the Day 2 repo (or continue locally). Day 3 adds:

```
src/atlas_copilot/
├── ingest/                 # NEW package
│   ├── __init__.py         # exports Settings, run_pipeline, check_corpus, Corpus
│   ├── types.py            # SourceResult[T] generic
│   ├── settings.py         # pydantic-settings env config
│   ├── markdown.py         # load_markdown_dir()
│   ├── csv_source.py       # load_tickets_csv()
│   ├── rest.py             # load_tickets_rest() + retries
│   ├── pipeline.py         # run_pipeline() orchestrator
│   └── quality.py          # check_corpus()
└── models/
    └── corpus.py           # NEW — Corpus model
    └── __init__.py         # updated to export Corpus
tests/
└── test_ingest.py          # NEW — ~19 tests
```

Delete `src/atlas_copilot/ingestion.py` (Day 1 placeholder) — superseded by `ingest/`.

### C. Step-by-Step Development Instructions

1. Terminal at project root (`git clone <url> && cd atlas_copilot-project` if new machine).
2. `uv add httpx pydantic-settings`.
3. Create `src/atlas_copilot/ingest/` folder + 8 files (contents in §5).
4. Create `src/atlas_copilot/models/corpus.py`; update `models/__init__.py` to export `Corpus`.
5. Delete `src/atlas_copilot/ingestion.py`.
6. Create `tests/test_ingest.py` (§5/§6).
7. `uv sync`.
8. `uv run ruff check . && uv run ruff format .` → clean.
9. `uv run mypy` → clean.
10. `uv run pytest` → all pass, coverage ≥ 80%.
11. `git add -A && git commit -m "Day 3: ingestion pipeline" && git push`.

### D. IDE and Terminal Instructions

**Terminal:** `uv`/`git` commands from project root.

**VS Code/Windsurf:** same interpreter setup as Day 2. For REST testing, no server needed — `MockTransport` fakes HTTP inside pytest.

**File types:** `.py` loaders; `settings.py` reads env vars; test fixtures `tmp_path` create temp dirs/files automatically.

### E. Dependencies and Version Management

- **New deps**: `httpx` (HTTP client), `pydantic-settings` (env config) — via `uv add`, locked in `uv.lock`.
- **Env vars** (never commit secrets): `ATLAS_REST_BASE_URL`, `ATLAS_REST_API_KEY`, `ATLAS_REST_TIMEOUT_SECONDS`, `ATLAS_REST_MAX_RETRIES`, `ATLAS_REST_BACKOFF_BASE_SECONDS`, `ATLAS_REST_PAGE_SIZE`.
- **Local `.env` file**: create `.env` in project root (gitignored) with `ATLAS_REST_API_KEY=...` for real runs; `Settings` auto-loads it.
- **Windows env var (session)**: `$env:ATLAS_REST_BASE_URL="https://api.example.com"`; persistent: System Properties → Environment Variables. mac/Linux: `export ATLAS_REST_BASE_URL=...` in `~/.zshrc`.

### F. Testing and Verification

```powershell
uv run pytest          # expect: 37 passed, coverage ≥ 80%
uv run mypy            # clean
uv run ruff check .    # clean
```

**Verify a real load (optional, needs API):**

```powershell
$env:ATLAS_REST_BASE_URL="https://your-api.example.com"
uv run python -c "from atlas_copilot.ingest import Settings, run_pipeline; r=run_pipeline(Settings(), markdown_dir='kb', csv_path='tickets.csv'); print(r.loaded, r.skipped)"
```

**Debug failures:**

- `ModuleNotFoundError: atlas_copilot.ingest` → `uv sync` after creating package; check `ingest/__init__.py` exists.
- REST tests slow → `rest_backoff_base_seconds=0.0` in `make_settings` (already set in tests).
- `missing columns` error → CSV header must include `id,title,requester`.
- Real API 401 → check `ATLAS_REST_API_KEY` env var is set.

### G. Machine-to-Machine Migration

Clone → `uv sync` → `uv run pytest`. All deps in `uv.lock`. `.env` is NOT transferred (gitignored) — recreate it on the new machine with your API key if doing real REST calls; tests don't need it.

### H. Git and Project Management

```powershell
git add -A
git commit -m "Day 3: ingestion pipeline"
git push
```

Verify `.env` is NOT staged (`git status` should not list it). `uv.lock` updated — commit it.

### I. Final Reproducibility Checklist

- [ ] uv + Git installed; `uv sync` installs httpx + pydantic-settings.
- [ ] `ingest/` package + `models/corpus.py` created per §B.
- [ ] `ingestion.py` placeholder deleted.
- [ ] `uv run pytest` → all pass ≥80% coverage; `uv run mypy` clean.
- [ ] `.env` gitignored; secrets via `ATLAS_*` env vars only.
- [ ] Tests run offline via `MockTransport` — no API key needed.
- [ ] Another beginner can recreate loaders + tests from §5 code.

---

## 16. Complete Source Code Listing

> Every file Day 3 adds, verbatim. Start from the Day 2 project.

### Step 0: dependencies

```powershell
uv add httpx pydantic-settings
```

`pyproject.toml` `dependencies` becomes:

```toml
dependencies = [
    "httpx>=0.28.1",
    "pydantic>=2.14.4",
    "pydantic-settings>=2.15.0",
]
```

### File: `src/atlas_copilot/models/corpus.py`

```python
"""Normalized corpus: the single schema all sources merge into."""

from pydantic import BaseModel, Field

from atlas_copilot.models.document import Document
from atlas_copilot.models.ticket import Ticket


class Corpus(BaseModel):
    """The clean, validated collection Atlas Copilot reasons over."""

    documents: list[Document] = Field(default_factory=list)
    tickets: list[Ticket] = Field(default_factory=list)
```

### File: `src/atlas_copilot/models/__init__.py` (updated)

```python
"""Typed domain models for Atlas Copilot."""

from atlas_copilot.models.agent_run import AgentRun, AgentRunStatus
from atlas_copilot.models.answer import Answer
from atlas_copilot.models.corpus import Corpus
from atlas_copilot.models.document import Document
from atlas_copilot.models.ticket import Ticket, TicketPriority, TicketStatus

__all__ = [
    "AgentRun",
    "AgentRunStatus",
    "Answer",
    "Corpus",
    "Document",
    "Ticket",
    "TicketPriority",
    "TicketStatus",
]
```

### File: `src/atlas_copilot/ingest/__init__.py`

```python
"""Ingestion pipeline: load heterogeneous sources into one clean corpus."""

from atlas_copilot.ingest.pipeline import IngestReport, run_pipeline
from atlas_copilot.ingest.quality import QualityIssue, check_corpus
from atlas_copilot.ingest.settings import Settings
from atlas_copilot.models import Corpus

__all__ = [
    "Corpus",
    "IngestReport",
    "QualityIssue",
    "Settings",
    "check_corpus",
    "run_pipeline",
]
```

### File: `src/atlas_copilot/ingest/types.py`

```python
"""Shared result type for source loaders."""

from dataclasses import dataclass, field


@dataclass
class SourceResult[T]:
    """Outcome of loading one source.

    Malformed records are skipped and recorded in ``errors`` rather than
    aborting the whole run.
    """

    source: str
    items: list[T] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def skipped(self) -> int:
        return len(self.errors)
```

### File: `src/atlas_copilot/ingest/settings.py`

```python
"""Environment-driven configuration for the ingestion pipeline.

All settings come from environment variables prefixed with ``ATLAS_``
(or a local ``.env`` file, which is gitignored). Secrets are held as
``SecretStr`` so they never leak into logs or reprs.
"""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for Atlas Copilot."""

    model_config = SettingsConfigDict(
        env_prefix="ATLAS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # REST source
    rest_base_url: str = "https://api.example.com"
    rest_api_key: SecretStr | None = None
    rest_timeout_seconds: float = Field(default=10.0, gt=0)
    rest_max_retries: int = Field(default=3, ge=0)
    rest_backoff_base_seconds: float = Field(default=0.5, ge=0)
    rest_page_size: int = Field(default=100, ge=1, le=1000)
```

### File: `src/atlas_copilot/ingest/markdown.py`

```python
"""Loader for Markdown knowledge documents.

Each ``*.md`` file becomes a :class:`Document`. Optional YAML-style front
matter supplies ``id`` and ``title``; when absent they are derived from the
filename and the first heading. Files with a malformed front-matter block
are skipped and reported.
"""

from pathlib import Path

from pydantic import ValidationError as PydanticValidationError

from atlas_copilot.ingest.types import SourceResult
from atlas_copilot.models import Document

_FRONT_MATTER_DELIMITER = "---"


def _parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    """Split ``text`` into (front_matter dict, body).

    Raises:
        ValueError: If the front-matter block is unterminated or a line is
            not a ``key: value`` pair.
    """
    if not text.startswith(_FRONT_MATTER_DELIMITER):
        return {}, text

    lines = text.splitlines()
    end = next(
        (i for i in range(1, len(lines)) if lines[i].strip() == _FRONT_MATTER_DELIMITER),
        None,
    )
    if end is None:
        msg = "unterminated front matter"
        raise ValueError(msg)

    meta: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        if ":" not in line:
            msg = f"invalid front-matter line: {line!r}"
            raise ValueError(msg)
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()

    body = "\n".join(lines[end + 1 :]).strip()
    return meta, body


def _title_from_body(body: str, fallback: str) -> str:
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def load_markdown_dir(directory: str | Path) -> SourceResult[Document]:
    """Load every ``*.md`` file under ``directory`` into Documents."""
    result = SourceResult[Document](source="markdown")
    root = Path(directory)

    if not root.is_dir():
        result.errors.append(f"directory not found: {root}")
        return result

    for path in sorted(root.rglob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
            meta, body = _parse_front_matter(text)
            doc_id = meta.get("id") or path.stem
            title = meta.get("title") or _title_from_body(body, path.stem)
            content = body or text
            result.items.append(
                Document(
                    id=doc_id,
                    title=title,
                    source_uri=path.as_uri(),
                    content=content,
                )
            )
        except (OSError, ValueError, PydanticValidationError) as exc:
            result.errors.append(f"{path.name}: {exc}")

    return result
```

### File: `src/atlas_copilot/ingest/csv_source.py`

```python
"""Loader for CSV exports of support tickets.

Expected columns: ``id,title,requester,description,priority,status``.
Rows that fail validation are skipped and reported; the run continues.
"""

import csv
from pathlib import Path

from pydantic import ValidationError as PydanticValidationError

from atlas_copilot.ingest.types import SourceResult
from atlas_copilot.models import Ticket, TicketPriority, TicketStatus

_EXPECTED_COLUMNS = {"id", "title", "requester"}


def load_tickets_csv(path: str | Path) -> SourceResult[Ticket]:
    """Load tickets from a CSV file."""
    result = SourceResult[Ticket](source="csv")
    csv_path = Path(path)

    if not csv_path.is_file():
        result.errors.append(f"file not found: {csv_path}")
        return result

    with csv_path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        missing = _EXPECTED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            result.errors.append(f"missing columns: {sorted(missing)}")
            return result

        for row_num, row in enumerate(reader, start=2):  # header is row 1
            try:
                result.items.append(
                    Ticket(
                        id=row["id"].strip(),
                        title=row["title"].strip(),
                        requester=row["requester"].strip(),
                        description=(row.get("description") or "").strip(),
                        priority=TicketPriority((row.get("priority") or "medium").strip().lower()),
                        status=TicketStatus((row.get("status") or "open").strip().lower()),
                    )
                )
            except (ValueError, PydanticValidationError) as exc:
                result.errors.append(f"row {row_num}: {exc}")

    return result
```

### File: `src/atlas_copilot/ingest/rest.py`

```python
"""Loader for a paginated REST ticket source.

Handles flaky behaviour: timeouts, connection errors, HTTP 429 and 5xx are
retried with exponential backoff. Records that fail validation are skipped.
A source-level failure (retries exhausted, bad payload) is reported in
``errors`` rather than raised, so one bad source doesn't kill the run.
"""

import time

import httpx
from pydantic import ValidationError as PydanticValidationError

from atlas_copilot.ingest.settings import Settings
from atlas_copilot.ingest.types import SourceResult
from atlas_copilot.models import Ticket

_RETRYABLE_STATUSES = {429, 500, 502, 503, 504}


def _request_with_retry(
    client: httpx.Client,
    url: str,
    params: dict[str, int | str],
    settings: Settings,
) -> httpx.Response:
    """GET ``url`` with retries and exponential backoff."""
    headers = {}
    if settings.rest_api_key is not None:
        headers["Authorization"] = f"Bearer {settings.rest_api_key.get_secret_value()}"

    last_exc: Exception | None = None
    for attempt in range(settings.rest_max_retries + 1):
        try:
            response = client.get(
                url,
                params=params,
                headers=headers,
                timeout=settings.rest_timeout_seconds,
            )
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
        else:
            if response.status_code not in _RETRYABLE_STATUSES:
                response.raise_for_status()
                return response
            last_exc = httpx.HTTPStatusError(
                f"retryable status {response.status_code}",
                request=response.request,
                response=response,
            )

        if attempt < settings.rest_max_retries:
            delay = settings.rest_backoff_base_seconds * (2**attempt)
            time.sleep(delay)

    msg = f"request failed after {settings.rest_max_retries + 1} attempts: {last_exc}"
    raise httpx.HTTPError(msg) from last_exc


def load_tickets_rest(
    settings: Settings,
    client: httpx.Client | None = None,
) -> SourceResult[Ticket]:
    """Page through ``{rest_base_url}/tickets`` and validate each record."""
    result = SourceResult[Ticket](source="rest")
    owns_client = client is None
    client = client or httpx.Client(base_url=settings.rest_base_url)

    try:
        page = 1
        while True:
            response = _request_with_retry(
                client,
                "/tickets",
                {"page": page, "page_size": settings.rest_page_size},
                settings,
            )
            payload = response.json()
            items = payload.get("items") if isinstance(payload, dict) else payload
            if not isinstance(items, list):
                result.errors.append("unexpected payload: missing 'items' list")
                break

            for record in items:
                try:
                    result.items.append(Ticket.model_validate(record))
                except (PydanticValidationError, TypeError, ValueError) as exc:
                    result.errors.append(f"page {page}: {exc}")

            has_more = bool(payload.get("has_more")) if isinstance(payload, dict) else False
            if not has_more or not items:
                break
            page += 1
    except (httpx.HTTPError, ValueError) as exc:
        result.errors.append(str(exc))
    finally:
        if owns_client:
            client.close()

    return result
```

### File: `src/atlas_copilot/ingest/pipeline.py`

```python
"""Orchestrate the ingestion pipeline.

Loads all configured sources, normalizes records into the shared domain
models, merges them into one :class:`Corpus`, and reports what happened.
"""

from dataclasses import dataclass, field
from pathlib import Path

import httpx

from atlas_copilot.ingest.csv_source import load_tickets_csv
from atlas_copilot.ingest.markdown import load_markdown_dir
from atlas_copilot.ingest.quality import QualityIssue, check_corpus
from atlas_copilot.ingest.rest import load_tickets_rest
from atlas_copilot.ingest.settings import Settings
from atlas_copilot.models import Corpus, Document, Ticket


@dataclass
class IngestReport:
    """Summary of a pipeline run."""

    corpus: Corpus
    loaded: int
    skipped: int
    errors: list[str] = field(default_factory=list)
    quality_issues: list[QualityIssue] = field(default_factory=list)


def run_pipeline(
    settings: Settings,
    markdown_dir: str | Path | None = None,
    csv_path: str | Path | None = None,
    rest_client: httpx.Client | None = None,
    include_rest: bool = True,
) -> IngestReport:
    """Run all enabled sources and return a merged, quality-checked corpus."""
    documents: list[Document] = []
    tickets: list[Ticket] = []
    errors: list[str] = []
    skipped = 0

    if markdown_dir is not None:
        md_result = load_markdown_dir(markdown_dir)
        documents.extend(md_result.items)
        errors.extend(md_result.errors)
        skipped += md_result.skipped

    if csv_path is not None:
        csv_result = load_tickets_csv(csv_path)
        tickets.extend(csv_result.items)
        errors.extend(csv_result.errors)
        skipped += csv_result.skipped

    if include_rest:
        rest_result = load_tickets_rest(settings, client=rest_client)
        tickets.extend(rest_result.items)
        errors.extend(rest_result.errors)
        skipped += rest_result.skipped

    corpus = Corpus(documents=documents, tickets=tickets)
    return IngestReport(
        corpus=corpus,
        loaded=len(documents) + len(tickets),
        skipped=skipped,
        errors=errors,
        quality_issues=check_corpus(corpus),
    )
```

### File: `src/atlas_copilot/ingest/quality.py`

```python
"""Data-quality checks run over the normalized corpus."""

from dataclasses import dataclass

from atlas_copilot.models import Corpus


@dataclass(frozen=True)
class QualityIssue:
    """A single data-quality finding."""

    severity: str  # "error" | "warning"
    source: str
    message: str


def check_corpus(corpus: Corpus) -> list[QualityIssue]:
    """Validate the merged corpus and return any quality issues.

    Checks: duplicate ids within each collection, and tickets with empty
    descriptions (allowed by the model but suspicious for downstream QA).
    """
    issues: list[QualityIssue] = []

    for label, items in (
        ("document", corpus.documents),
        ("ticket", corpus.tickets),
    ):
        seen: set[str] = set()
        for item in items:
            if item.id in seen:
                issues.append(
                    QualityIssue(
                        severity="error",
                        source=label,
                        message=f"duplicate id: {item.id}",
                    )
                )
            seen.add(item.id)

    for ticket in corpus.tickets:
        if not ticket.description.strip():
            issues.append(
                QualityIssue(
                    severity="warning",
                    source="ticket",
                    message=f"ticket {ticket.id} has an empty description",
                )
            )

    return issues
```

Delete the Day 1 placeholder `src/atlas_copilot/ingestion.py`.

### File: `tests/test_ingest.py`

```python
"""Tests for the ingestion pipeline: loaders, retries, quality checks."""

from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from atlas_copilot.ingest import Settings, check_corpus, run_pipeline
from atlas_copilot.ingest.csv_source import load_tickets_csv
from atlas_copilot.ingest.markdown import load_markdown_dir
from atlas_copilot.ingest.rest import load_tickets_rest
from atlas_copilot.models import Corpus, Ticket


def make_settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "rest_base_url": "https://api.test",
        "rest_timeout_seconds": 1.0,
        "rest_max_retries": 2,
        "rest_backoff_base_seconds": 0.0,
        "rest_page_size": 2,
    }
    return Settings(**(defaults | overrides))  # type: ignore[arg-type]


def ticket_payload(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "T-1",
        "title": "Login fails",
        "requester": "jane@example.com",
        "description": "Cannot log in",
        "priority": "high",
        "status": "open",
    }
    return base | overrides


def mock_client(
    handler: Callable[[httpx.Request], httpx.Response],
) -> httpx.Client:
    return httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://api.test",
    )


# --- Markdown loader ---


def test_markdown_loads_front_matter(tmp_path: Path) -> None:
    (tmp_path / "vpn.md").write_text(
        "---\nid: vpn-setup\ntitle: VPN Setup Guide\n---\n# VPN Setup\n\nSteps...\n",
        encoding="utf-8",
    )
    result = load_markdown_dir(tmp_path)
    assert result.skipped == 0
    assert result.items[0].id == "vpn-setup"
    assert result.items[0].title == "VPN Setup Guide"
    assert "Steps..." in result.items[0].content


def test_markdown_derives_id_and_title_without_front_matter(tmp_path: Path) -> None:
    (tmp_path / "password-reset.md").write_text(
        "# Password Reset\n\nHow to reset.\n", encoding="utf-8"
    )
    result = load_markdown_dir(tmp_path)
    assert result.items[0].id == "password-reset"
    assert result.items[0].title == "Password Reset"


def test_markdown_skips_malformed_front_matter(tmp_path: Path) -> None:
    (tmp_path / "bad.md").write_text("---\nno-colon-line\n---\nbody\n", encoding="utf-8")
    result = load_markdown_dir(tmp_path)
    assert result.items == []
    assert result.skipped == 1
    assert "bad.md" in result.errors[0]


def test_markdown_missing_directory_reports_error(tmp_path: Path) -> None:
    result = load_markdown_dir(tmp_path / "nope")
    assert result.items == []
    assert result.skipped == 1


# --- CSV loader ---


def test_csv_loads_valid_rows(tmp_path: Path) -> None:
    csv_file = tmp_path / "tickets.csv"
    csv_file.write_text(
        "id,title,requester,description,priority,status\n"
        "T-1,Login fails,jane@x.com,Cannot log in,high,open\n"
        "T-2,Slow report, bob@x.com ,,low,in_progress\n",
        encoding="utf-8",
    )
    result = load_tickets_csv(csv_file)
    assert result.skipped == 0
    assert len(result.items) == 2
    assert result.items[1].priority.value == "low"


def test_csv_skips_malformed_row(tmp_path: Path) -> None:
    csv_file = tmp_path / "tickets.csv"
    csv_file.write_text(
        "id,title,requester,description,priority,status\n"
        "T-1,Login fails,jane@x.com,desc,high,open\n"
        ",, , ,bogus,bogus\n",
        encoding="utf-8",
    )
    result = load_tickets_csv(csv_file)
    assert len(result.items) == 1
    assert result.skipped == 1
    assert "row 3" in result.errors[0]


def test_csv_missing_file_reports_error(tmp_path: Path) -> None:
    result = load_tickets_csv(tmp_path / "missing.csv")
    assert result.items == []
    assert result.skipped == 1


def test_csv_missing_columns_reports_error(tmp_path: Path) -> None:
    csv_file = tmp_path / "tickets.csv"
    csv_file.write_text("id,title\nT-1,X\n", encoding="utf-8")
    result = load_tickets_csv(csv_file)
    assert result.items == []
    assert "missing columns" in result.errors[0]


# --- REST loader ---


def test_rest_single_page() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"items": [ticket_payload()], "has_more": False})

    result = load_tickets_rest(make_settings(), client=mock_client(handler))
    assert result.skipped == 0
    assert len(result.items) == 1
    assert result.items[0].id == "T-1"


def test_rest_paginates() -> None:
    pages = {
        1: {"items": [ticket_payload(id="T-1")], "has_more": True},
        2: {"items": [ticket_payload(id="T-2")], "has_more": False},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        return httpx.Response(200, json=pages[page])

    result = load_tickets_rest(make_settings(), client=mock_client(handler))
    assert {t.id for t in result.items} == {"T-1", "T-2"}


def test_rest_retries_on_500_then_succeeds() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(500, json={"error": "boom"})
        return httpx.Response(200, json={"items": [ticket_payload()], "has_more": False})

    result = load_tickets_rest(make_settings(), client=mock_client(handler))
    assert calls["n"] == 2
    assert len(result.items) == 1


def test_rest_retries_exhausted_records_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "down"})

    result = load_tickets_rest(make_settings(), client=mock_client(handler))
    assert result.items == []
    assert result.skipped == 1
    assert "failed after" in result.errors[0]


def test_rest_skips_invalid_record() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "items": [ticket_payload(), ticket_payload(id="  ", title="")],
                "has_more": False,
            },
        )

    result = load_tickets_rest(make_settings(), client=mock_client(handler))
    assert len(result.items) == 1
    assert result.skipped == 1


def test_rest_timeout_retries() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.TimeoutException("slow", request=request)
        return httpx.Response(200, json={"items": [], "has_more": False})

    result = load_tickets_rest(make_settings(), client=mock_client(handler))
    assert calls["n"] == 3
    assert result.skipped == 0


# --- Quality checks ---


def test_quality_flags_duplicate_ids() -> None:
    corpus = Corpus(
        tickets=[
            Ticket(id="T-1", title="a", requester="r"),
            Ticket(id="T-1", title="b", requester="r"),
        ]
    )
    issues = check_corpus(corpus)
    assert any(i.severity == "error" and "duplicate" in i.message for i in issues)


def test_quality_warns_on_empty_description() -> None:
    corpus = Corpus(tickets=[Ticket(id="T-1", title="a", requester="r")])
    issues = check_corpus(corpus)
    assert any(i.severity == "warning" for i in issues)


def test_quality_clean_corpus() -> None:
    corpus = Corpus(tickets=[Ticket(id="T-1", title="a", requester="r", description="d")])
    assert check_corpus(corpus) == []


# --- Pipeline + settings ---


def test_run_pipeline_merges_sources(tmp_path: Path) -> None:
    (tmp_path / "doc.md").write_text("# Guide\n\nContent.\n", encoding="utf-8")
    csv_file = tmp_path / "tickets.csv"
    csv_file.write_text(
        "id,title,requester,description\nT-9,Issue,jane@x.com,desc\n",
        encoding="utf-8",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"items": [], "has_more": False})

    report = run_pipeline(
        make_settings(),
        markdown_dir=tmp_path,
        csv_path=csv_file,
        rest_client=mock_client(handler),
    )
    assert report.loaded == 2
    assert len(report.corpus.documents) == 1
    assert len(report.corpus.tickets) == 1
    assert report.quality_issues == []


def test_settings_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ATLAS_REST_BASE_URL", "https://env.example.com")
    monkeypatch.setenv("ATLAS_REST_API_KEY", "secret-token")
    settings = Settings()
    assert settings.rest_base_url == "https://env.example.com"
    assert settings.rest_api_key is not None
    assert settings.rest_api_key.get_secret_value() == "secret-token"
```

### Build & verify commands

```powershell
uv sync
uv run ruff check . && uv run ruff format .
uv run mypy          # → Success: no issues found
uv run pytest        # → 37 passed, coverage ≥ 80%
```

### Line-by-line highlights

- `SourceResult[T]` — PEP 695 generic dataclass: `items` = good records, `errors` = strings describing skips, `skipped` = `len(errors)`.
- `_parse_front_matter` — returns `(meta_dict, body)`; `line.partition(":")` splits on the FIRST colon only (safe for values containing `:`).
- `root.rglob("*.md")` — recursive glob: finds `.md` files in subdirectories too.
- `csv.DictReader` — each row becomes a dict keyed by header names; `row.get("description") or ""` handles missing optional columns.
- `enumerate(reader, start=2)` — row numbers in errors match the file (row 1 = header).
- `_RETRYABLE_STATUSES = {429, 500, 502, 503, 504}` — only transient failures retry; 400/404 return immediately.
- `2**attempt` — exponential backoff: delays of `base`, `2×base`, `4×base`.
- `owns_client` — if caller passed a client, don't close it; only close clients we created.
- `while True` + `break` on `not has_more or not items` — pagination loop with an empty-page safety break.
- `Ticket.model_validate(record)` — validates a raw dict into a `Ticket`; raises `ValidationError` on bad data → caught per-record.
