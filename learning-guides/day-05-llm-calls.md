# Day 5 — First Contact with LLMs: Reliable Model Calls

> **Evolving Project:** Atlas Copilot.
> **Module:** M1 — Python Foundations for AI Engineers.
> **Goal:** Add a production-safe `/summarize` endpoint that calls an LLM and returns schema-validated structured output — with retries, timeouts, cost caps, and telemetry.
> **Prerequisites:** [Day 4 — Async API](day-04-async-api.md)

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

Today Atlas Copilot has its **first conversation with a language model**. The goal isn't clever output — it's **reliable** output:

- **Provider-abstracted LLM client** — swap OpenAI/Anthropic/local models without changing callers.
- **`POST /summarize`** — turns a ticket into structured data: `{severity, category, entities, summary}`.
- **Schema validation** — the model's text output is parsed and validated against a pydantic schema; invalid output triggers retry.
- **Timeouts & cost caps** — bound every call so a runaway model can't hang or bankrupt you.
- **Telemetry** — record tokens and cost per request for observability.

### Why is this topic important?

LLMs return **text**, and text fails creatively: malformed JSON, missing fields, hallucinated values, refusals. Production AI systems must treat model output as **untrusted input** — validate it like you validate user input. Cost control is equally critical: a single unbounded loop can burn thousands of dollars.

### Where is it used in real-world applications?

- Every AI product (ChatGPT wrappers, support copilots, code assistants) validates LLM output.
- "Structured output" / "JSON mode" is how agents extract usable data from models.
- Token/cost telemetry is standard in any LLM-powered production system.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| Day 4 FastAPI endpoints | Where `/summarize` lives | Yes |
| Pydantic models | Schema validation | Yes |
| `async`/`await`, `asyncio.to_thread` | Async LLM calls | Yes |
| Environment config (`Settings`) | API keys via env vars | Yes |
| Retry/backoff (Day 3) | Same pattern for LLM calls | Yes |
| What an LLM is | Text-in/text-out model | Conceptual — explained below |

**Quick refresher — what is an LLM?**

A **Large Language Model** (LLM) is a neural network trained on vast text that predicts the next token. You send it a **prompt** (instructions + input), it returns **text**. It doesn't "know" your schema — you must ask for JSON and validate the result.

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Explain why LLM output must be treated as untrusted.
2. Design a provider-abstracted client interface.
3. Request structured JSON output and validate it with pydantic.
4. Implement retry-on-invalid with a bounded attempt count.
5. Enforce per-call timeout and cost cap.
6. Record token/cost telemetry per request.
7. Test failure paths: malformed JSON, missing fields, timeouts, cost cap hit.

---

## 4. Concept-by-Concept Explanation

### 4.1 Why LLM output is untrusted

An LLM is a probabilistic text generator. Ask for JSON and it might return:

```json
{"severity": "high", "category": "auth", ...}        // good
{"severity": "high", "category": "auth"               // truncated — bad
Here's the summary you asked for: {...}               // wrapped in prose — bad
{"severity": "extreme", ...}                          // invalid enum — bad
```

All four are "valid text" but only the first is usable. **Schema validation** is the gate: parse → validate → retry or fail.

### 4.2 Structured output / JSON mode

Most providers offer a way to constrain output:

- **JSON mode**: "respond only with valid JSON."
- **Structured outputs / tool calling**: provide a JSON schema; the model must conform.
- **Prompt engineering**: "Return ONLY a JSON object with keys severity, category, entities, summary."

Even with these, you still validate — models can be confidently wrong.

### 4.3 Provider abstraction

Don't call `openai.chat.completions.create()` directly throughout your code. Define an interface:

```python
class LLMProvider(Protocol):
    async def complete(self, prompt: str, schema: type[BaseModel]) -> BaseModel: ...
```

Then `OpenAIProvider`, `AnthropicProvider`, `FakeProvider` (for tests) all implement it. Swapping vendors = swap one class.

### 4.4 Retry-on-invalid

If the model returns malformed output, retry with the same prompt (or a "fix this JSON" follow-up). Bound it: `max_retries=2` means 3 total attempts. More retries = more cost; too few = flaky failures.

### 4.5 Timeout and cost cap

- **Timeout**: max seconds per call — a hung model call shouldn't hang your endpoint.
- **Cost cap**: estimate cost from token counts × price-per-token; if a call would exceed the cap, abort before sending or after receiving.
- **Max tokens**: limit output length — shorter = cheaper.

### 4.6 Telemetry

Record per request: `prompt_tokens`, `completion_tokens`, `total_tokens`, `estimated_cost_usd`, `latency_ms`, `model`, `success/failure`. This is how you detect cost spikes, slow models, and failure rates.

---

## 5. Syntax and Code Examples

### 5.1 The output schema

```python
from pydantic import BaseModel, Field


class TicketSummary(BaseModel):
    severity: Literal["low", "medium", "high", "critical"]
    category: str = Field(min_length=1, max_length=50)
    entities: list[str] = Field(default_factory=list)
    summary: str = Field(min_length=1, max_length=500)
```

- `Literal[...]` — severity must be exactly one of those strings.
- `entities` — list of named things extracted (e.g., `["VPN", "Acme Corp"]`).
- `summary` — one-paragraph plain-English summary.

### 5.2 Provider-abstracted client

```python
from typing import Protocol
from pydantic import BaseModel


class LLMProvider(Protocol):
    """Interface every model provider implements."""

    async def complete(
        self, prompt: str, response_model: type[BaseModel]
    ) -> tuple[BaseModel, dict[str, int]]:
        """Return (validated_model, token_usage)."""
        ...
```

`Protocol` = structural typing — any class with a matching `complete` method satisfies it, no inheritance needed.

### 5.3 OpenAI provider (example)

```python
import openai
from pydantic import BaseModel, ValidationError


class OpenAIProvider:
    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        self._client = openai.AsyncOpenAI(api_key=api_key)
        self._model = model

    async def complete(
        self, prompt: str, response_model: type[BaseModel]
    ) -> tuple[BaseModel, dict[str, int]]:
        # Ask for JSON matching the schema
        schema_json = response_model.model_json_schema()
        messages = [
            {
                "role": "system",
                "content": "Respond ONLY with valid JSON matching this schema: "
                + json.dumps(schema_json),
            },
            {"role": "user", "content": prompt},
        ]
        resp = await self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            response_format={"type": "json_object"},
            timeout=30.0,
        )
        text = resp.choices[0].message.content
        data = json.loads(text)  # may raise
        model = response_model.model_validate(data)  # may raise
        usage = {
            "prompt_tokens": resp.usage.prompt_tokens,
            "completion_tokens": resp.usage.completion_tokens,
        }
        return model, usage
```

### 5.4 Retry-on-invalid wrapper

```python
async def summarize_ticket(
    provider: LLMProvider,
    ticket_text: str,
    max_retries: int = 2,
) -> tuple[TicketSummary, dict]:
    prompt = f"Summarize this support ticket as JSON:\n\n{ticket_text}"
    last_error: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            summary, usage = await provider.complete(prompt, TicketSummary)
            return summary, usage
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            last_error = exc
            # Optionally append "Your previous output was invalid: ..." to prompt

    raise AtlasInternalError(f"LLM failed after {max_retries + 1} attempts: {last_error}")
```

### 5.5 Cost cap

```python
PRICE_PER_1K_TOKENS = 0.00015  # example for gpt-4o-mini
MAX_COST_PER_CALL_USD = 0.01


def estimate_cost(usage: dict[str, int]) -> float:
    total_tokens = usage["prompt_tokens"] + usage["completion_tokens"]
    return (total_tokens / 1000) * PRICE_PER_1K_TOKENS


# After the call:
cost = estimate_cost(usage)
if cost > MAX_COST_PER_CALL_USD:
    logger.warning("cost cap exceeded: %s", cost)
    # alert / refuse / truncate next time
```

Better: estimate *before* sending using `max_tokens` to bound worst-case cost.

### 5.6 Telemetry record

```python
@dataclass
class LLMCallRecord:
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    cost_usd: float
    success: bool
    error: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
```

Persist these to a list, database, or logging pipeline — every call leaves a trace.

### 5.7 The `/summarize` endpoint

```python
@app.post("/summarize")
async def summarize(req: SummarizeRequest) -> SummarizeResponse:
    ticket = get_ticket(req.ticket_id)          # from corpus/store
    start = time.perf_counter()
    try:
        summary, usage = await summarize_ticket(provider, ticket_text(ticket))
        record = LLMCallRecord(..., latency_ms=(time.perf_counter()-start)*1000, ...)
        telemetry_store.append(record)
        return SummarizeResponse(summary=summary.model_dump())
    except AtlasInternalError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
```

---

## 6. Practical Implementation

### Step-by-step

1. `uv add openai` (or `anthropic` — provider-abstracted so either works).
2. Add `ATLAS_LLM_API_KEY`, `ATLAS_LLM_MODEL`, `ATLAS_LLM_MAX_COST_USD` to `Settings`.
3. Create `src/atlas_copilot/llm/` package: `provider.py` (Protocol + OpenAI impl), `schemas.py` (`TicketSummary`), `client.py` (retry/cost/telemetry wrapper).
4. Add `POST /summarize` to `api.py`.
5. Write `tests/test_llm.py` with a `FakeProvider` returning canned valid/invalid outputs — no real API calls in tests.
6. Test failure paths: malformed JSON, missing field, timeout, cost cap.

### Testing without a real API

```python
class FakeProvider:
    def __init__(self, outputs: list[str]):
        self._outputs = outputs
        self.calls = 0

    async def complete(self, prompt, response_model):
        text = self._outputs[self.calls]
        self.calls += 1
        return response_model.model_validate(json.loads(text)), {
            "prompt_tokens": 10,
            "completion_tokens": 20,
        }
```

Feed it `['{"severity":"high",...}', 'not json', '{"severity":"high",...}']` to test retry-on-invalid deterministically.

### Common mistakes and solutions

| Mistake | Symptom | Fix |
|---|---|---|
| Parsing LLM text without validation | Crashes on malformed JSON | `json.loads` + `model_validate` in try/except |
| Unlimited retries | Cost explosion, slow failures | `max_retries=2` hard cap |
| No timeout | Endpoint hangs forever | `timeout=30` on the API call |
| Hardcoding model name everywhere | Vendor lock-in | `Settings.llm_model` + provider abstraction |
| Not recording tokens | Can't track cost | Telemetry record per call |
| Trusting `severity` values | Invalid enum downstream | `Literal[...]` in schema |
| Real API calls in tests | Slow, flaky, costs money | `FakeProvider` / `MockTransport` |
| Logging the API key | Secret leak | `SecretStr`, never log headers |

---

## 7. Real-World Use Cases

- **Support ticket triage**: severity/category/entities extraction — exactly this assignment.
- **RAG pipelines**: LLM answers questions using retrieved documents; output validated before display.
- **Structured extraction**: invoices, resumes, forms → JSON via LLM + schema.
- **Agent tool-calling**: models emit structured "tool calls" validated against schemas.
- **Cost governance**: every AI product tracks tokens/cost per request for billing and abuse prevention.

---

## 8. Hands-on Exercises

### Beginner

1. Write a `TicketSummary` schema and validate a sample JSON dict into it.
2. Feed `FakeProvider` a malformed JSON string — what exception do you get?
3. Explain why `response_format={"type": "json_object"}` helps but isn't sufficient.

### Intermediate

4. Implement `summarize_ticket` with `max_retries=2` and a `FakeProvider` that fails twice then succeeds — verify 3 calls.
5. Add a cost estimate function and test that a call exceeding `MAX_COST_PER_CALL_USD` is flagged.
6. Record telemetry for 5 calls and compute total cost.
7. Test that `severity="extreme"` (invalid enum) triggers a retry.

### Advanced

8. Add a second provider (`AnthropicProvider`) implementing the same `Protocol` and swap via config.
9. Implement "self-correction": on invalid output, send a follow-up prompt with the error message.
10. Add a per-day budget: track cumulative cost and refuse calls once exceeded.
11. Write a property test: any valid `TicketSummary` JSON round-trips through `model_validate`.
12. Add streaming support (`async for chunk in ...`) and measure time-to-first-token.

---

## 9. Mini Project / Daily Assignment

**Assignment: Atlas Copilot Reliable Summarizer**

**Requirements:**

- Provider-abstracted `LLMProvider` protocol + at least one real implementation.
- `POST /summarize` returning schema-validated `{severity, category, entities, summary}`.
- Retry-on-invalid (bounded), timeout, and per-call cost cap.
- Token/cost telemetry persisted per request.
- Tests with `FakeProvider` covering: valid output, malformed JSON, missing fields, retries exhausted, cost cap.

**Expected input/output:**

```bash
curl -X POST http://localhost:8000/summarize -H "Content-Type: application/json" \
  -d '{"ticket_id": "T-1"}'
# → {"severity":"high","category":"authentication","entities":["VPN"],"summary":"User cannot log in..."}
```

Telemetry record:

```python
LLMCallRecord(
    model="gpt-4o-mini",
    prompt_tokens=412,
    completion_tokens=87,
    latency_ms=1234.5,
    cost_usd=0.000075,
    success=True,
)
```

**Acceptance criteria:**

- [ ] `/summarize` returns valid `TicketSummary` JSON.
- [ ] Malformed model output triggers retry, not crash.
- [ ] Retries bounded (max 3 attempts total).
- [ ] Timeout enforced per call.
- [ ] Cost cap enforced; telemetry recorded per request.
- [ ] Tests use `FakeProvider` — no real API calls, all pass.
- [ ] `uv run pytest` coverage ≥ 80%; `uv run mypy` clean.

---

## 10. Interview Preparation

**Q1: Why validate LLM output with pydantic instead of trusting it?**
A: LLMs return probabilistic text — malformed JSON, missing fields, invalid values. Validation catches these before they corrupt downstream logic.

**Q2: What's the difference between JSON mode and structured outputs?**
A: JSON mode asks for "valid JSON" (any shape). Structured outputs/tool-calling provide a schema the model must conform to — stronger guarantee, still validate.

**Q3: How do you bound LLM cost?**
A: Max tokens limit, per-call cost cap, per-day budget, token telemetry to detect spikes. Estimate cost before/after each call.

**Q4: Why abstract the provider?**
A: Vendor lock-in, pricing changes, model deprecations. A `Protocol` interface lets you swap OpenAI↔Anthropic↔local without touching callers.

**Q5: Scenario — model returns `{"severity": "catastrophic"}`. What happens?**
A: `Literal[...]` validation fails → `ValidationError` → retry-on-invalid triggers → after max retries, `AtlasInternalError` → endpoint returns 502.

**Q6: What's a reasonable retry count for LLM calls?**
A: 2 retries (3 total attempts) — balances transient failures vs cost. LLM calls are expensive; don't retry 10 times.

**Q7: How do you test LLM-dependent code without calling the real API?**
A: Provider abstraction + `FakeProvider` returning canned outputs. Test valid, malformed, timeout, and retry paths deterministically.

---

## 11. Common Mistakes and Best Practices

**Mistakes:**

- Treating LLM output as trusted — always validate.
- No retry bound — infinite loops burn money.
- No timeout — a hung call stalls the endpoint.
- Hardcoding provider SDK calls everywhere — vendor lock-in.
- Not tracking tokens — can't detect cost anomalies.
- Real API calls in unit tests — slow, flaky, expensive.
- Logging full prompts/responses — may contain PII/secrets.

**Best practices:**

- Validate at the boundary: LLM output → pydantic schema → internal code.
- Bound everything: retries, timeout, max_tokens, cost cap.
- Record telemetry: tokens, cost, latency, success/failure per call.
- Abstract providers behind a `Protocol`.
- Test with fakes; reserve real API calls for integration tests (marked separately).
- Use `response_format`/JSON mode where available, but still validate.
- Version your prompts and schemas — changes affect output quality.

---

## 12. Daily Revision

**Key takeaways:**

- LLM output is untrusted text — validate with pydantic schemas always.
- `Literal[...]` enums constrain categorical fields (severity, category).
- Provider abstraction (`Protocol`) decouples vendor from business logic.
- Retry-on-invalid: bounded attempts (2 retries = 3 total), then fail.
- Timeout + max_tokens + cost cap bound every call's worst case.
- Telemetry per call: tokens, cost, latency, success — essential for production.
- Test with `FakeProvider` — deterministic, free, fast.

**One-line summary:** *Day 5 is about trust and money — reliable LLM calls are validated, bounded, and measured.*

---

## 13. Self-Assessment

### MCQs

1. LLM output should be treated as:
   - a) Trusted  b) Untrusted — validate before use  c) Optional  d) Encrypted

2. `max_retries=2` means total attempts =:
   - a) 2  b) 3  c) 4  d) Unlimited

3. `Literal["low","high"]` enforces:
   - a) Any string  b) Only those exact values  c) Numbers  d) Booleans

4. Provider abstraction via `Protocol` enables:
   - a) Faster calls  b) Swapping vendors without changing callers  c) Free API  d) Auto-retry

5. Token telemetry is used for:
   - a) Debugging only  b) Cost tracking and anomaly detection  c) Validation  d) Caching

### Conceptual questions

6. Why is JSON mode alone insufficient for reliable LLM output?
7. Explain the difference between a timeout and a cost cap.
8. What happens when retries are exhausted?

### Coding questions

9. Write a `TicketSummary` schema with `severity` (Literal), `category` (str), `summary` (str).
10. Implement a retry loop that calls `provider.complete` up to 3 times on `ValidationError`.
11. Write a `FakeProvider` that returns a valid `TicketSummary` JSON on first call.

### Practical problem-solving

12. Your `/summarize` endpoint occasionally returns 502. Logs show `ValidationError` on `severity`. Diagnose.
13. Costs doubled this week. What telemetry would you check first?
14. A teammate wants to call the LLM directly in the endpoint without a provider class. What's the risk?

### Answer Key

1. **b** — untrusted, validate always.
2. **b** — 2 retries + 1 initial = 3 attempts.
3. **b** — Literal restricts to exact values.
4. **b** — structural interface, swap implementations freely.
5. **b** — cost tracking, anomaly detection, billing.
6. JSON mode guarantees valid JSON syntax but not schema conformance — wrong keys, missing fields, invalid values still possible. Schema validation is still required.
7. Timeout = max wall-clock time per call (latency bound). Cost cap = max estimated spend per call/day (money bound). Different resources.
8. After max attempts, raise `AtlasInternalError` → endpoint returns 502 (bad gateway) — the upstream model failed.
9. See §5.1.
10. See §5.4.
11. ```python
    class FakeProvider:
        async def complete(self, prompt, response_model):
            data = {"severity":"high","category":"auth","entities":[],"summary":"Test"}
            return response_model.model_validate(data), {"prompt_tokens":10,"completion_tokens":20}
    ```
12. Model is returning invalid `severity` values (e.g., "catastrophic" not in Literal). Check prompt clarity, add few-shot examples, or expand allowed values if legitimate.
13. Check `cost_usd` and `total_tokens` per call — likely prompt grew (more context), model changed to expensive tier, or retry rate increased.
14. Vendor lock-in — every endpoint change requires SDK-specific code. Provider abstraction lets you swap models, test with fakes, and centralize retry/telemetry logic.

---

## 14. End-of-Day Completion Checklist

- [ ] I can explain why LLM output is untrusted.
- [ ] I implemented a provider-abstracted LLM client.
- [ ] `/summarize` returns schema-validated `TicketSummary`.
- [ ] Retry-on-invalid is bounded; timeout enforced.
- [ ] Cost cap and token telemetry implemented.
- [ ] Tests use `FakeProvider` — all failure paths covered.
- [ ] `uv run pytest` coverage ≥ 80%; `uv run mypy` clean.
- [ ] I scored ≥10/14 on self-assessment.
- [ ] **Topics needing more practice:** streaming, function/tool calling, prompt versioning, eval frameworks.

---

*Next: [Day 6 — React Foundations](day-06-react-foundations.md) — typed, composable components for the Atlas Copilot web client.*

---

## 15. Machine-Independent Development & Reproducibility

> Goal: recreate Day 5 on any fresh machine. Day 5 adds an LLM provider SDK (`openai` or `anthropic`) via uv. **Tests never call the real API** — `FakeProvider` makes everything deterministic and free.

### A. Environment Setup from Scratch

| Tool | Version | Install |
|---|---|---|
| uv | latest | https://docs.astral.sh/uv/getting-started/installation/ |
| Git | 2.x | https://git-scm.com/downloads |
| Python 3.12 | auto via uv | — |

**OS:** Windows/macOS/Linux — same uv install as Day 1.

**Verify:** `uv --version`, `git --version`.

**Day 5 specific — API key:** you need an LLM provider key ONLY for real calls. Get one from https://platform.openai.com/api-keys (or Anthropic console). Store it as `ATLAS_LLM_API_KEY` env var or in gitignored `.env` — NEVER commit it. Tests use `FakeProvider` and need no key.

**Troubleshooting:** `401 Unauthorized` from provider → key missing/wrong; check `ATLAS_LLM_API_KEY`. Tests hitting real API → you're not injecting `FakeProvider`; check `tests/test_llm.py` constructs the client with a fake.

### B. Project Creation from Scratch

Clone Day 4 repo. Day 5 adds:

```
src/atlas_copilot/
├── llm/                   # NEW package
│   ├── __init__.py
│   ├── provider.py        # LLMProvider Protocol + OpenAIProvider
│   ├── schemas.py         # TicketSummary pydantic schema
│   └── client.py          # retry/cost-cap/telemetry wrapper
└── api.py                 # updated — POST /summarize endpoint
tests/
└── test_llm.py            # NEW — FakeProvider tests
```

`Settings` gains `llm_api_key: SecretStr`, `llm_model`, `llm_max_cost_usd`, `llm_timeout_seconds`, `llm_max_retries` fields (env prefix `ATLAS_`).

### C. Step-by-Step Development Instructions

1. Terminal at project root (`git clone <url> && cd atlas_copilot-project`).
2. `uv add openai` (or `uv add anthropic`).
3. Add LLM fields to `Settings` in `ingest/settings.py` (or a new `llm/settings.py`).
4. Create `src/atlas_copilot/llm/` package — `provider.py`, `schemas.py`, `client.py` (§5 code).
5. Add `POST /summarize` to `api.py`.
6. Create `tests/test_llm.py` with `FakeProvider` (§6).
7. `uv sync`.
8. `uv run ruff check . && uv run ruff format .` → clean.
9. `uv run mypy` → clean.
10. `uv run pytest` → all pass, coverage ≥ 80% (no real API calls).
11. Optional real test: `$env:ATLAS_LLM_API_KEY="sk-..."` then `uv run uvicorn atlas_copilot.api:app` → POST `/summarize`.
12. `git add -A && git commit -m "Day 5: reliable LLM calls" && git push`.

### D. IDE and Terminal Instructions

**Terminal:** `uv`/`git` from project root. Set env var per-session: Windows `$env:ATLAS_LLM_API_KEY="sk-..."`; mac/Linux `export ATLAS_LLM_API_KEY="sk-..."`.

**VS Code/Windsurf:** Python interpreter = `.venv` python. `.env` file auto-loaded by `pydantic-settings` — create it in project root (gitignored) with `ATLAS_LLM_API_KEY=sk-...`.

**File types:** `llm/*.py` = provider/schemas/client; `test_llm.py` = fake-provider tests.

### E. Dependencies and Version Management

- **New deps**: `openai` (or `anthropic`) — via `uv add`, locked in `uv.lock`.
- **Secrets**: `ATLAS_LLM_API_KEY` via env var or `.env` (gitignored). `Settings` uses `SecretStr` — never logged.
- **Cost control**: `ATLAS_LLM_MAX_COST_USD`, `ATLAS_LLM_MAX_RETRIES`, `ATLAS_LLM_TIMEOUT_SECONDS` env vars.
- **Never commit** `.env` or API keys — `.gitignore` covers `.env`.

### F. Testing and Verification

```powershell
uv run pytest          # FakeProvider tests — all pass, no API key needed
uv run mypy            # clean
uv run ruff check .    # clean
```

**Verify real call (optional):**

```powershell
$env:ATLAS_LLM_API_KEY="sk-your-key"
uv run uvicorn atlas_copilot.api:app --reload
curl -X POST http://localhost:8000/summarize -H "Content-Type: application/json" -d '{"ticket_id":"T-1"}'
```

**Debug failures:**

- Tests call real API → inject `FakeProvider`; check constructor wiring.
- `ValidationError` on severity → model returned invalid enum; check prompt/schema.
- `401` → bad/missing `ATLAS_LLM_API_KEY`.
- Cost cap triggered → lower `ATLAS_LLM_MAX_COST_USD` or check token usage telemetry.
- Timeout → increase `ATLAS_LLM_TIMEOUT_SECONDS` or check provider status.

### G. Machine-to-Machine Migration

Clone → `uv sync` → `uv run pytest` (works with zero API key). For real LLM calls on the new machine, set `ATLAS_LLM_API_KEY` env var or recreate `.env` — the key is NOT in the repo (by design).

### H. Git and Project Management

```powershell
git add -A
git commit -m "Day 5: reliable LLM calls"
git push
```

Verify `.env` NOT staged. Commit `llm/` package, `test_llm.py`, updated `api.py`, `settings.py`, `pyproject.toml`, `uv.lock`.

### I. Final Reproducibility Checklist

- [ ] uv + Git installed; `uv sync` installs openai/anthropic SDK.
- [ ] `llm/` package + `test_llm.py` created per §B.
- [ ] `FakeProvider` used in all tests — zero real API calls, zero cost.
- [ ] `ATLAS_LLM_API_KEY` via env/`.env` only — never committed.
- [ ] `uv run pytest` → all pass ≥80% coverage; `uv run mypy` clean.
- [ ] `/summarize` returns schema-validated output; retries/cost-cap/telemetry work.
- [ ] Another beginner can recreate the client from §5 code + FakeProvider pattern.
