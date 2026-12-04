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
15. [Machine-Independent Development & Reproducibility](#15-machine-independent-development--reproducibility)
16. [Complete Source Code Listing](#16-complete-source-code-listing)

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

Don't call a vendor SDK directly throughout your code. Define an interface that returns raw text plus token usage:

```python
class LLMProvider(Protocol):
    model: str

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion: ...
```

`LLMCompletion` carries `text`, `LLMUsage`, and `model`. `OpenAICompatibleProvider` implements it for any OpenAI-style `/chat/completions` endpoint; `FakeProvider` implements it for tests. Swapping vendors = swap one class.

### 4.4 Retry-on-invalid

If the model returns malformed or schema-invalid output, retry with the same prompt. Bound it: `llm_max_retries=2` means 3 total attempts. Provider errors and timeouts are **not** retried — they fail fast so a broken upstream doesn't multiply cost. More retries = more cost; too few = flaky failures.

### 4.5 Timeout and cost cap

- **Timeout**: max seconds per provider call via `asyncio.wait_for` — a hung model call shouldn't hang your endpoint.
- **Cost cap**: estimate cost per call from prompt/completion tokens × configured per-1K prices; if a call exceeds `llm_max_cost_usd`, the request fails and telemetry records the failure.
- **Max tokens**: `llm_max_tokens` limits output length — shorter = cheaper.

### 4.6 Telemetry

Record per request: `ticket_id`, `model`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `cost_usd`, `latency_ms`, `attempts`, `success`, `error`, `created_at`. Token/cost totals include every retry attempt. This is how you detect cost spikes, slow models, and failure rates.

---

## 5. Syntax and Code Examples

### 5.1 The output schema

```python
from pydantic import BaseModel, Field


class TicketSummary(BaseModel):
    severity: Literal["low", "medium", "high", "critical"]
    category: str = Field(min_length=1, max_length=50)
    entities: list[str] = Field(default_factory=list, max_length=20)
    summary: str = Field(min_length=1, max_length=500)
```

- `Literal[...]` — severity must be exactly one of those strings.
- `entities` — list of named things extracted (e.g., `["VPN", "Acme Corp"]`); blank entries are stripped.
- `summary` — one-paragraph plain-English summary.
- `field_validator`s reject blank `category`/`summary` values.

### 5.2 Provider-abstracted client

```python
from dataclasses import dataclass
from typing import Protocol

from atlas_copilot.llm.schemas import LLMUsage


@dataclass(frozen=True)
class LLMCompletion:
    text: str
    usage: LLMUsage
    model: str


class LLMProvider(Protocol):
    """Interface every model provider implements."""

    model: str

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        """Return a raw text completion for ``prompt``."""
        ...
```

`Protocol` = structural typing — any class with a matching `complete` method and `model` attribute satisfies it, no inheritance needed. The provider returns **raw text**; `LLMClient` owns parsing, validation, retries, and telemetry.

### 5.3 OpenAI-compatible provider

```python
import httpx
from pydantic import SecretStr

from atlas_copilot.errors import LLMProviderError
from atlas_copilot.llm.provider import LLMCompletion
from atlas_copilot.llm.schemas import LLMUsage


class OpenAICompatibleProvider:
    """LLM provider for OpenAI-compatible ``/chat/completions`` APIs."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        api_key: SecretStr | None,
        model: str,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self.model = model

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        headers = (
            {"Authorization": f"Bearer {self._api_key.get_secret_value()}"}
            if self._api_key is not None
            else {}
        )
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are Atlas Copilot. Respond ONLY with valid JSON.",
                },
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": max_tokens,
            "temperature": 0,
        }
        response = await self._client.post("/chat/completions", json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        # Defensive parsing -> LLMCompletion(text, LLMUsage, model)
        # See §16 for the full parser.
```

The provider returns **raw text**; `LLMClient` parses and validates it. `ATLAS_LLM_BASE_URL` can point at OpenAI, Ollama, vLLM, LiteLLM, or any compatible server. `ATLAS_LLM_API_KEY` is optional for servers that need no auth.

### 5.4 Reliable client (retry-on-invalid)

```python
class LLMClient:
    async def complete_structured(
        self, prompt: str, response_model: type[T], *, ticket_id: str | None = None
    ) -> T:
        for attempt in range(1, self._settings.llm_max_retries + 2):
            completion = await asyncio.wait_for(
                self._provider.complete(prompt, max_tokens=self._settings.llm_max_tokens),
                timeout=self._settings.llm_timeout_seconds,
            )
            # accumulate usage, enforce per-call cost cap, then:
            try:
                data = json.loads(completion.text)
                result = response_model.model_validate(data)
            except (json.JSONDecodeError, ValidationError):
                if attempt == self._settings.llm_max_retries + 1:
                    self._record(..., success=False, error="invalid output")
                    raise LLMInvalidOutputError("LLM output failed schema validation")
                continue  # retry invalid output
            self._record(..., success=True)
            return result
```

Provider errors and timeouts fail fast; only malformed/schema-invalid output is retried.

### 5.5 Cost cap

```python
def _estimate_cost(self, usage: LLMUsage) -> float:
    return (usage.prompt_tokens / 1000) * self._settings.llm_input_cost_per_1k_tokens + (
        usage.completion_tokens / 1000
    ) * self._settings.llm_output_cost_per_1k_tokens


# After each provider call:
call_cost = self._estimate_cost(completion.usage)
if call_cost > self._settings.llm_max_cost_usd:
    self._record(..., success=False, error="cost cap exceeded")
    raise LLMCostCapExceededError("LLM call cost ... exceeded cap ...")
```

Defaults are configurable via `ATLAS_LLM_INPUT_COST_PER_1K_TOKENS`, `ATLAS_LLM_OUTPUT_COST_PER_1K_TOKENS`, and `ATLAS_LLM_MAX_COST_USD`. `llm_max_tokens` bounds output length, which bounds worst-case completion cost.

### 5.6 Telemetry record

```python
class LLMCallRecord(BaseModel):
    ticket_id: str | None = None
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    attempts: int = 1
    success: bool
    error: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
```

`TelemetryStore` keeps records in memory and optionally appends JSONL when `ATLAS_LLM_TELEMETRY_PATH` is set. `GET /telemetry` exposes the in-memory records.

### 5.7 The `/summarize` endpoint

```python
class SummarizeRequest(BaseModel):
    ticket_id: str = Field(min_length=1, max_length=64)


class SummarizeResponse(BaseModel):
    ticket_id: str
    summary: TicketSummary


@app.post("/summarize", response_model=SummarizeResponse)
async def summarize(req: SummarizeRequest) -> SummarizeResponse:
    ticket = next((t for t in state.corpus.tickets if t.id == req.ticket_id), None)
    if ticket is None:
        raise HTTPException(status_code=404, detail="ticket not found")
    if state.llm_client is None:
        raise HTTPException(status_code=503, detail="LLM provider is not configured")
    try:
        summary = await state.llm_client.complete_structured(
            ticket_summary_prompt(ticket), TicketSummary, ticket_id=ticket.id
        )
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc))
    except LLMCostCapExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return SummarizeResponse(ticket_id=ticket.id, summary=summary)
```

---

## 6. Practical Implementation

### Step-by-step

1. No new dependency is required — `httpx` is already installed. (Optional: `uv add openai` only if you later want an SDK-based provider.)
2. Add the `ATLAS_LLM_*` fields to `Settings` in `ingest/settings.py`.
3. Create `src/atlas_copilot/llm/` package: `schemas.py` (`TicketSummary`, `LLMUsage`), `provider.py` (`LLMProvider` Protocol + `OpenAICompatibleProvider`), `prompts.py`, `telemetry.py`, `client.py` (`LLMClient`), `__init__.py`.
4. Update `errors.py` with the `LLMError` hierarchy and `api.py` with `POST /summarize` + `GET /telemetry`.
5. Write `tests/test_llm.py` with a `FakeProvider` returning canned valid/invalid outputs — no real API calls in tests.
6. Test failure paths: malformed JSON, missing field, invalid enum, timeout, provider error, cost cap.

### Testing without a real API

```python
class FakeProvider:
    model = "fake-model"

    def __init__(self, outputs: list[str | Exception]):
        self._outputs = outputs
        self.calls = 0

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        self.calls += 1
        output = self._outputs[self.calls - 1]
        if isinstance(output, Exception):
            raise output
        return LLMCompletion(
            text=output,
            usage=LLMUsage(prompt_tokens=10, completion_tokens=20),
            model=self.model,
        )
```

Feed it `['{"severity":"high",...}', 'not json', '{"severity":"high",...}']` to test retry-on-invalid deterministically. Use `httpx.MockTransport` to test `OpenAICompatibleProvider`'s request/response parsing without network access.

### Common mistakes and solutions

| Mistake | Symptom | Fix |
|---|---|---|
| Parsing LLM text without validation | Crashes on malformed JSON | `json.loads` + `model_validate` in try/except |
| Unlimited retries | Cost explosion, slow failures | `llm_max_retries` hard cap |
| No timeout | Endpoint hangs forever | `asyncio.wait_for` + `llm_timeout_seconds` |
| No cost cap | Runaway spend | `llm_max_cost_usd` + per-1K price settings |
| Hardcoding model name everywhere | Vendor lock-in | `Settings.llm_model` + provider abstraction |
| Not recording tokens | Can't track cost | `TelemetryStore` + `GET /telemetry` |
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

4. Implement `LLMClient.complete_structured` with `llm_max_retries=2` and a `FakeProvider` that fails twice then succeeds — verify 3 calls.
5. Add a cost estimate function and test that a call exceeding `llm_max_cost_usd` is flagged.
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
- Token/cost telemetry recorded per request (in-memory + optional JSONL) and exposed via `GET /telemetry`.
- Tests with `FakeProvider` covering: valid output, malformed JSON, missing fields, retries exhausted, timeout, provider error, cost cap.

**Expected input/output:**

```bash
curl -X POST http://localhost:8000/summarize -H "Content-Type: application/json" \
  -d '{"ticket_id": "T-1"}'
# → {"ticket_id":"T-1","summary":{"severity":"high","category":"authentication","entities":["VPN"],"summary":"User cannot log in..."}}
```

Telemetry record:

```python
LLMCallRecord(
    ticket_id="T-1",
    model="gpt-4o-mini",
    prompt_tokens=412,
    completion_tokens=87,
    total_tokens=499,
    latency_ms=1234.5,
    cost_usd=0.000075,
    attempts=1,
    success=True,
)
```

**Acceptance criteria:**

- [ ] `/summarize` returns valid `TicketSummary` JSON inside `SummarizeResponse`.
- [ ] Malformed model output triggers retry, not crash.
- [ ] Retries bounded (`llm_max_retries` + 1 total attempts).
- [ ] Timeout enforced per call (`llm_timeout_seconds`).
- [ ] Cost cap enforced (`llm_max_cost_usd`); telemetry recorded per request and visible via `GET /telemetry`.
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
A: `Literal[...]` validation fails → pydantic `ValidationError` → retry-on-invalid triggers → after `llm_max_retries` attempts, `LLMInvalidOutputError` → endpoint returns 502.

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

2. `llm_max_retries=2` means total attempts =:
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
8. After max attempts, raise `LLMInvalidOutputError` → endpoint returns 502 (bad gateway) — the upstream model failed.
9. See §5.1.
10. See §5.4.
11. ```python
    class FakeProvider:
        model = "fake-model"
        async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
            data = {"severity":"high","category":"auth","entities":[],"summary":"Test"}
            return LLMCompletion(
                text=json.dumps(data),
                usage=LLMUsage(prompt_tokens=10, completion_tokens=20),
                model=self.model,
            )
    ```
12. Model is returning invalid `severity` values (e.g., "catastrophic" not in Literal). Check prompt clarity, add few-shot examples, or expand allowed values if legitimate.
13. Check `cost_usd` and `total_tokens` per call — likely prompt grew (more context), model changed to expensive tier, or retry rate increased.
14. Vendor lock-in — every endpoint change requires SDK-specific code. Provider abstraction lets you swap models, test with fakes, and centralize retry/telemetry logic.

---

## 14. End-of-Day Completion Checklist

- [ ] I can explain why LLM output is untrusted.
- [ ] I implemented a provider-abstracted LLM client.
- [ ] `/summarize` returns schema-validated `TicketSummary` inside `SummarizeResponse`.
- [ ] Retry-on-invalid is bounded; timeout enforced.
- [ ] Cost cap and token telemetry implemented; `GET /telemetry` returns records.
- [ ] Tests use `FakeProvider` — all failure paths covered.
- [ ] `uv run pytest` coverage ≥ 80%; `uv run mypy` clean.
- [ ] I scored ≥10/14 on self-assessment.
- [ ] **Topics needing more practice:** streaming, function/tool calling, prompt versioning, eval frameworks.

---

*Next: [Day 6 — React Foundations](day-06-react-foundations.md) — typed, composable components for the Atlas Copilot web client.*

---

## 15. Machine-Independent Development & Reproducibility

> Goal: recreate Day 5 on any fresh machine. Day 5 adds the `atlas_copilot.llm` package and `/summarize` + `/telemetry` endpoints. It uses the already-installed `httpx` for an OpenAI-compatible provider — **no new dependency is required**. Tests never call the real API — `FakeProvider`/`httpx.MockTransport` make everything deterministic and free.

### A. Environment Setup from Scratch

| Tool | Version | Install |
|---|---|---|
| uv | latest | https://docs.astral.sh/uv/getting-started/installation/ |
| Git | 2.x | https://git-scm.com/downloads |
| Python 3.12 | auto via uv | — |

**OS:** Windows/macOS/Linux — same uv install as Day 1.

**Verify:** `uv --version`, `git --version`.

**Day 5 specific — provider config:** real calls need an OpenAI-compatible endpoint. Defaults target OpenAI (`https://api.openai.com/v1`); set `ATLAS_LLM_BASE_URL` for local/OpenAI-compatible servers (Ollama, vLLM, LiteLLM). Store keys as `ATLAS_LLM_API_KEY` env var or gitignored `.env` — NEVER commit them. `ATLAS_LLM_API_KEY` is optional when `ATLAS_LLM_BASE_URL` points to a server that needs no auth. Tests use `FakeProvider`/`MockTransport` and need no key.

**Troubleshooting:** `401 Unauthorized`/`403` → bad/missing `ATLAS_LLM_API_KEY` or wrong `ATLAS_LLM_BASE_URL`. `404` on `/chat/completions` → base URL should include `/v1` for OpenAI-style APIs. Tests hitting real API → you're not injecting `FakeProvider`; check `tests/test_llm.py` constructs `LLMClient` with a fake.

### B. Project Creation from Scratch

Clone Day 4 repo. Day 5 adds:

```
src/atlas_copilot/
├── llm/                   # NEW package
│   ├── __init__.py        # exports
│   ├── schemas.py         # TicketSummary + LLMUsage
│   ├── provider.py        # LLMProvider Protocol + OpenAICompatibleProvider
│   ├── prompts.py         # ticket_summary_prompt builder
│   ├── telemetry.py       # LLMCallRecord + TelemetryStore (JSONL optional)
│   └── client.py          # LLMClient: retry/timeout/cost-cap/telemetry
├── errors.py              # updated — LLMError hierarchy
├── ingest/settings.py     # updated — ATLAS_LLM_* settings
└── api.py                 # updated — POST /summarize, GET /telemetry
tests/
└── test_llm.py            # NEW — FakeProvider + MockTransport tests
```

`Settings` gains `llm_provider`, `llm_base_url`, `llm_api_key`, `llm_model`, `llm_timeout_seconds`, `llm_max_retries`, `llm_max_tokens`, `llm_max_cost_usd`, `llm_input_cost_per_1k_tokens`, `llm_output_cost_per_1k_tokens`, and `llm_telemetry_path` (env prefix `ATLAS_`).

### C. Step-by-Step Development Instructions

1. Terminal at project root (`git clone <url> && cd atlas_copilot-project`).
2. No new dependency is required — `httpx` is already installed. (Optional: `uv add openai` only if you later want an SDK-based provider.)
3. Add the `ATLAS_LLM_*` fields to `Settings` in `ingest/settings.py` (§16).
4. Create `src/atlas_copilot/llm/` package — `schemas.py`, `provider.py`, `prompts.py`, `telemetry.py`, `client.py`, `__init__.py` (§16).
5. Update `errors.py` with the `LLMError` hierarchy and `api.py` with `/summarize` + `/telemetry` (§16).
6. Create `tests/test_llm.py` with `FakeProvider` + `httpx.MockTransport` tests (§16).
7. `uv sync`.
8. `uv run ruff check . && uv run ruff format .` → clean.
9. `uv run mypy` → clean.
10. `uv run pytest` → all pass, coverage ≥ 80% (no real API calls).
11. Optional real test: set `ATLAS_LLM_API_KEY`/`ATLAS_LLM_BASE_URL`, ingest a ticket, then `uv run uvicorn atlas_copilot.api:app` → POST `/summarize`.
12. `git add -A && git commit -m "Day 5: reliable LLM calls" && git push`.

### D. IDE and Terminal Instructions

**Terminal:** `uv`/`git` from project root. Set env var per-session: Windows `$env:ATLAS_LLM_API_KEY="sk-..."`; mac/Linux `export ATLAS_LLM_API_KEY="sk-..."`.

**VS Code/Windsurf:** Python interpreter = `.venv` python. `.env` file auto-loaded by `pydantic-settings` — create it in project root (gitignored) with `ATLAS_LLM_API_KEY=sk-...`.

**File types:** `llm/*.py` = provider/schemas/client; `test_llm.py` = fake-provider tests.

### E. Dependencies and Version Management

- **New deps**: none — the provider uses `httpx` (already a dependency). If you prefer an SDK, `uv add openai`/`uv add anthropic` is optional and locked in `uv.lock`.
- **Secrets**: `ATLAS_LLM_API_KEY` via env var or `.env` (gitignored). `Settings` uses `SecretStr` — never logged.
- **Cost control**: `ATLAS_LLM_MAX_COST_USD`, `ATLAS_LLM_MAX_RETRIES`, `ATLAS_LLM_TIMEOUT_SECONDS`, `ATLAS_LLM_MAX_TOKENS`, and per-1K input/output prices.
- **Telemetry**: `ATLAS_LLM_TELEMETRY_PATH` optionally appends JSONL records; otherwise telemetry is in-memory and exposed via `GET /telemetry`.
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

Verify `.env` NOT staged. Commit `llm/` package, `test_llm.py`, updated `api.py`, `errors.py`, `settings.py`, `pyproject.toml`, `uv.lock` (only if dependencies changed).

### I. Final Reproducibility Checklist

- [ ] uv + Git installed; `uv sync` reproduces the environment (no new deps required).
- [ ] `llm/` package + `test_llm.py` created per §B/§16.
- [ ] `FakeProvider`/`MockTransport` used in all tests — zero real API calls, zero cost.
- [ ] `ATLAS_LLM_API_KEY`/`ATLAS_LLM_BASE_URL` via env/`.env` only — never committed.
- [ ] `uv run pytest` → all pass ≥80% coverage; `uv run mypy` clean.
- [ ] `/summarize` returns schema-validated output; retries/cost-cap/telemetry work; `/telemetry` returns records.
- [ ] Another beginner can recreate the client from §5/§16 code + FakeProvider pattern.

---

## 16. Complete Source Code Listing

> Every file Day 5 adds or changes, verbatim. Start from the Day 4 project.

### Step 0: dependencies

No new dependency is required — the provider uses `httpx`, which is already installed. If you prefer an SDK-based provider later, `uv add openai` (or `uv add anthropic`) is optional.

### File: `src/atlas_copilot/errors.py`

```python
"""Custom error hierarchy for Atlas Copilot.

The hierarchy lets callers distinguish recoverable problems (bad input,
invalid state transitions) from fatal/internal ones:

- ``ValidationError`` / ``InvalidStateTransitionError`` are recoverable —
  the caller can fix the input or retry with a different state.
- ``AtlasInternalError`` signals an unexpected failure that should not be
  swallowed.
"""


class AtlasError(Exception):
    """Base class for all Atlas Copilot errors."""


class ValidationError(AtlasError, ValueError):
    """Recoverable: input failed domain validation."""


class NotFoundError(AtlasError):
    """Recoverable: a referenced entity does not exist."""


class InvalidStateTransitionError(AtlasError):
    """Recoverable: an operation is not allowed in the current state."""


class AtlasInternalError(AtlasError):
    """Fatal: an unexpected internal failure."""


class LLMError(AtlasError):
    """Base class for LLM call failures."""


class LLMProviderError(LLMError):
    """The model provider call failed or returned an unusable response."""


class LLMTimeoutError(LLMError):
    """The model provider call exceeded the configured timeout."""


class LLMInvalidOutputError(LLMError):
    """The model output failed schema validation after all retries."""


class LLMCostCapExceededError(LLMError):
    """A model call exceeded the configured per-call cost cap."""
```

### File: `src/atlas_copilot/ingest/settings.py`

```python
"""Environment-driven configuration for the ingestion pipeline.

All settings come from environment variables prefixed with ``ATLAS_``
(or a local ``.env`` file, which is gitignored). Secrets are held as
``SecretStr`` so they never leak into logs or reprs.
"""

from typing import Literal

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

    # LLM provider (OpenAI-compatible chat completions)
    llm_provider: Literal["openai-compatible", "disabled"] = "openai-compatible"
    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = None
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = Field(default=30.0, gt=0)
    llm_max_retries: int = Field(default=2, ge=0)
    llm_max_tokens: int = Field(default=500, ge=1)
    llm_max_cost_usd: float = Field(default=0.01, ge=0)
    llm_input_cost_per_1k_tokens: float = Field(default=0.00015, ge=0)
    llm_output_cost_per_1k_tokens: float = Field(default=0.0006, ge=0)
    llm_telemetry_path: str | None = None
```

### File: `src/atlas_copilot/llm/__init__.py`

```python
"""LLM integration: providers, schemas, reliable client, telemetry."""

from atlas_copilot.llm.client import LLMClient
from atlas_copilot.llm.prompts import ticket_summary_prompt
from atlas_copilot.llm.provider import LLMCompletion, LLMProvider, OpenAICompatibleProvider
from atlas_copilot.llm.schemas import LLMUsage, TicketSummary
from atlas_copilot.llm.telemetry import LLMCallRecord, TelemetryStore

__all__ = [
    "LLMCallRecord",
    "LLMClient",
    "LLMCompletion",
    "LLMProvider",
    "LLMUsage",
    "OpenAICompatibleProvider",
    "TelemetryStore",
    "TicketSummary",
    "ticket_summary_prompt",
]
```

### File: `src/atlas_copilot/llm/schemas.py`

```python
"""Schemas for structured LLM output."""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class TicketSummary(BaseModel):
    """Structured summary extracted from a support ticket."""

    severity: Literal["low", "medium", "high", "critical"]
    category: str = Field(min_length=1, max_length=50)
    entities: list[str] = Field(default_factory=list, max_length=20)
    summary: str = Field(min_length=1, max_length=500)

    @field_validator("category", "summary")
    @classmethod
    def _reject_blank(cls, value: str) -> str:
        if not value.strip():
            msg = "value must not be blank"
            raise ValueError(msg)
        return value

    @field_validator("entities")
    @classmethod
    def _clean_entities(cls, value: list[str]) -> list[str]:
        cleaned = [entity.strip() for entity in value if entity.strip()]
        if len(cleaned) != len(value):
            return cleaned
        return value


@dataclass(frozen=True)
class LLMUsage:
    """Token usage reported by a provider."""

    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens
```

### File: `src/atlas_copilot/llm/provider.py`

```python
"""Provider-abstracted LLM transport."""

from dataclasses import dataclass
from typing import Protocol

import httpx
from pydantic import SecretStr

from atlas_copilot.errors import LLMProviderError
from atlas_copilot.llm.schemas import LLMUsage


@dataclass(frozen=True)
class LLMCompletion:
    """Raw text completion returned by a provider."""

    text: str
    usage: LLMUsage
    model: str


class LLMProvider(Protocol):
    """Interface every model provider implements."""

    model: str

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        """Return a raw text completion for ``prompt``."""
        ...


class OpenAICompatibleProvider:
    """LLM provider for OpenAI-compatible ``/chat/completions`` APIs."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        api_key: SecretStr | None,
        model: str,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self.model = model

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        headers = (
            {"Authorization": f"Bearer {self._api_key.get_secret_value()}"}
            if self._api_key is not None
            else {}
        )
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are Atlas Copilot. Respond ONLY with valid JSON. "
                        "Do not include markdown fences or commentary."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": max_tokens,
            "temperature": 0,
        }
        response = await self._client.post("/chat/completions", json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return self._parse_completion(data)

    def _parse_completion(self, data: object) -> LLMCompletion:
        if not isinstance(data, dict):
            msg = "provider response was not a JSON object"
            raise LLMProviderError(msg)

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            msg = "provider response did not include choices"
            raise LLMProviderError(msg)

        first = choices[0]
        if not isinstance(first, dict):
            msg = "provider choice was not an object"
            raise LLMProviderError(msg)

        message = first.get("message")
        if not isinstance(message, dict):
            msg = "provider message was not an object"
            raise LLMProviderError(msg)

        text = message.get("content")
        if not isinstance(text, str) or not text.strip():
            msg = "provider returned empty content"
            raise LLMProviderError(msg)

        usage_data = data.get("usage")
        prompt_tokens = 0
        completion_tokens = 0
        if isinstance(usage_data, dict):
            prompt_tokens = _as_int(usage_data.get("prompt_tokens"))
            completion_tokens = _as_int(usage_data.get("completion_tokens"))

        model = data.get("model")
        return LLMCompletion(
            text=text,
            usage=LLMUsage(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
            model=model if isinstance(model, str) and model else self.model,
        )


def _as_int(value: object) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    return 0
```

### File: `src/atlas_copilot/llm/prompts.py`

```python
"""Prompt construction for Atlas Copilot LLM calls."""

import json

from atlas_copilot.llm.schemas import TicketSummary
from atlas_copilot.models import Ticket


def ticket_summary_prompt(ticket: Ticket) -> str:
    """Build the prompt used to summarize a support ticket."""
    schema = json.dumps(TicketSummary.model_json_schema(), indent=2)
    return f"""Summarize the following support ticket for Atlas Copilot.

Return ONLY a JSON object that conforms to this schema:
{schema}

Rules:
- severity must be one of: low, medium, high, critical.
- category must be a short lowercase label such as "authentication" or "billing".
- entities must be a list of named things mentioned in the ticket.
- summary must be one concise paragraph.

Ticket:
ID: {ticket.id}
Title: {ticket.title}
Requester: {ticket.requester}
Priority: {ticket.priority.value}
Status: {ticket.status.value}
Description:
{ticket.description}
"""
```

### File: `src/atlas_copilot/llm/telemetry.py`

```python
"""Token and cost telemetry for LLM calls."""

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field


class LLMCallRecord(BaseModel):
    """Telemetry for one structured LLM request."""

    ticket_id: str | None = None
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    attempts: int = 1
    success: bool
    error: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TelemetryStore:
    """In-memory telemetry with optional JSONL persistence."""

    def __init__(self, path: str | Path | None = None) -> None:
        self._path = Path(path) if path is not None else None
        if self._path is not None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
        self._records: list[LLMCallRecord] = []

    def record(self, record: LLMCallRecord) -> None:
        self._records.append(record)
        if self._path is not None:
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(record.model_dump_json() + "\n")

    @property
    def records(self) -> list[LLMCallRecord]:
        return list(self._records)
```

### File: `src/atlas_copilot/llm/client.py`

```python
"""Reliable structured LLM calls with retries, bounds, and telemetry."""

import asyncio
import json
import time
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from atlas_copilot.errors import (
    LLMCostCapExceededError,
    LLMError,
    LLMInvalidOutputError,
    LLMProviderError,
    LLMTimeoutError,
)
from atlas_copilot.ingest.settings import Settings
from atlas_copilot.llm.provider import LLMProvider
from atlas_copilot.llm.schemas import LLMUsage
from atlas_copilot.llm.telemetry import LLMCallRecord, TelemetryStore

T = TypeVar("T", bound=BaseModel)


class LLMClient:
    """Wraps an LLM provider with validation, retries, and cost controls."""

    def __init__(
        self,
        provider: LLMProvider,
        settings: Settings,
        telemetry: TelemetryStore,
    ) -> None:
        self._provider = provider
        self._settings = settings
        self._telemetry = telemetry

    async def complete_structured(
        self,
        prompt: str,
        response_model: type[T],
        *,
        ticket_id: str | None = None,
    ) -> T:
        """Call the provider until ``response_model`` validates or retries run out."""
        started = time.perf_counter()
        prompt_tokens = 0
        completion_tokens = 0
        attempts = 0
        max_attempts = self._settings.llm_max_retries + 1

        for attempt in range(1, max_attempts + 1):
            attempts = attempt
            try:
                completion = await asyncio.wait_for(
                    self._provider.complete(
                        prompt,
                        max_tokens=self._settings.llm_max_tokens,
                    ),
                    timeout=self._settings.llm_timeout_seconds,
                )
            except LLMError:
                self._record(
                    ticket_id=ticket_id,
                    model=self._provider.model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=_elapsed_ms(started),
                    attempts=attempts,
                    success=False,
                    error="provider error",
                )
                raise
            except TimeoutError as exc:
                self._record(
                    ticket_id=ticket_id,
                    model=self._provider.model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=_elapsed_ms(started),
                    attempts=attempts,
                    success=False,
                    error="timeout",
                )
                raise LLMTimeoutError(
                    f"LLM call timed out after {self._settings.llm_timeout_seconds}s"
                ) from exc
            except Exception as exc:
                self._record(
                    ticket_id=ticket_id,
                    model=self._provider.model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=_elapsed_ms(started),
                    attempts=attempts,
                    success=False,
                    error=str(exc),
                )
                raise LLMProviderError(f"LLM provider call failed: {exc}") from exc

            prompt_tokens += completion.usage.prompt_tokens
            completion_tokens += completion.usage.completion_tokens
            call_cost = self._estimate_cost(completion.usage)
            if call_cost > self._settings.llm_max_cost_usd:
                self._record(
                    ticket_id=ticket_id,
                    model=completion.model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=_elapsed_ms(started),
                    attempts=attempts,
                    success=False,
                    error="cost cap exceeded",
                )
                raise LLMCostCapExceededError(
                    f"LLM call cost {call_cost:.6f} USD exceeded cap "
                    f"{self._settings.llm_max_cost_usd:.6f} USD"
                )

            try:
                data = json.loads(completion.text)
                result = response_model.model_validate(data)
            except (json.JSONDecodeError, ValidationError) as exc:
                if attempt == max_attempts:
                    self._record(
                        ticket_id=ticket_id,
                        model=completion.model,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        latency_ms=_elapsed_ms(started),
                        attempts=attempts,
                        success=False,
                        error=str(exc),
                    )
                    raise LLMInvalidOutputError(
                        f"LLM output failed schema validation after {attempts} attempt(s)"
                    ) from exc
                continue

            self._record(
                ticket_id=ticket_id,
                model=completion.model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                latency_ms=_elapsed_ms(started),
                attempts=attempts,
                success=True,
            )
            return result

        raise LLMInvalidOutputError("LLM call failed unexpectedly")

    def _estimate_cost(self, usage: LLMUsage) -> float:
        return (usage.prompt_tokens / 1000) * self._settings.llm_input_cost_per_1k_tokens + (
            usage.completion_tokens / 1000
        ) * self._settings.llm_output_cost_per_1k_tokens

    def _record(
        self,
        *,
        ticket_id: str | None,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: float,
        attempts: int,
        success: bool,
        error: str | None = None,
    ) -> None:
        usage = LLMUsage(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens)
        self._telemetry.record(
            LLMCallRecord(
                ticket_id=ticket_id,
                model=model,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
                total_tokens=usage.total_tokens,
                cost_usd=self._estimate_cost(usage),
                latency_ms=latency_ms,
                attempts=attempts,
                success=success,
                error=error,
            )
        )


def _elapsed_ms(started: float) -> float:
    return (time.perf_counter() - started) * 1000
```

### File: `src/atlas_copilot/api.py`

```python
"""Async FastAPI service exposing the Atlas Copilot ingestion pipeline.

Endpoints:
- ``GET  /health``      — liveness probe, always cheap.
- ``POST /ingest``      — run the pipeline over the requested sources.
- ``GET  /documents``   — list documents from the most recent corpus.
- ``POST /summarize``   — schema-validated LLM ticket summary.
- ``GET  /telemetry``   — recorded LLM token/cost telemetry.

Concurrency is bounded by ``_ingest_semaphore`` so a burst of requests
cannot overwhelm the rate-limited upstream REST source.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from atlas_copilot.errors import LLMCostCapExceededError, LLMError, LLMTimeoutError
from atlas_copilot.ingest import Settings, run_pipeline
from atlas_copilot.llm import (
    LLMCallRecord,
    LLMClient,
    OpenAICompatibleProvider,
    TelemetryStore,
    TicketSummary,
    ticket_summary_prompt,
)
from atlas_copilot.models import Corpus


class _State:
    """Mutable service state: settings, clients, corpus, LLM, telemetry."""

    def __init__(self) -> None:
        self.settings = Settings()
        self.rest_client = httpx.Client(base_url=self.settings.rest_base_url)
        self.corpus = Corpus()
        self.telemetry = TelemetryStore(self.settings.llm_telemetry_path)
        self.llm_http_client: httpx.AsyncClient | None = None
        self.llm_client: LLMClient | None = None
        self._configure_llm()

    def _configure_llm(self) -> None:
        if self.settings.llm_provider == "disabled":
            return
        if self.settings.llm_api_key is None and self.settings.llm_base_url is None:
            return
        base_url = self.settings.llm_base_url or "https://api.openai.com/v1"
        self.llm_http_client = httpx.AsyncClient(
            base_url=base_url,
            timeout=self.settings.llm_timeout_seconds,
        )
        provider = OpenAICompatibleProvider(
            self.llm_http_client,
            api_key=self.settings.llm_api_key,
            model=self.settings.llm_model,
        )
        self.llm_client = LLMClient(provider, self.settings, self.telemetry)

    async def aclose(self) -> None:
        self.rest_client.close()
        if self.llm_http_client is not None:
            await self.llm_http_client.aclose()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.atlas = _State()
    yield
    await app.state.atlas.aclose()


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


class SummarizeRequest(BaseModel):
    ticket_id: str = Field(min_length=1, max_length=64)


class SummarizeResponse(BaseModel):
    ticket_id: str
    summary: TicketSummary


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


@app.post("/summarize", response_model=SummarizeResponse)
async def summarize(req: SummarizeRequest) -> SummarizeResponse:
    """Summarize a ticket with schema-validated, cost-bounded LLM output."""
    state: _State = app.state.atlas
    ticket = next((t for t in state.corpus.tickets if t.id == req.ticket_id), None)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"ticket {req.ticket_id!r} not found")
    if state.llm_client is None:
        raise HTTPException(status_code=503, detail="LLM provider is not configured")

    try:
        summary = await state.llm_client.complete_structured(
            ticket_summary_prompt(ticket),
            TicketSummary,
            ticket_id=ticket.id,
        )
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except LLMCostCapExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return SummarizeResponse(ticket_id=ticket.id, summary=summary)


@app.get("/telemetry", response_model=list[LLMCallRecord])
def list_telemetry() -> list[LLMCallRecord]:
    """Return recorded LLM token/cost telemetry."""
    state: _State = app.state.atlas
    return state.telemetry.records
```

### File: `tests/test_llm.py`

```python
"""Tests for reliable LLM calls: validation, retries, bounds, telemetry."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from atlas_copilot.api import app
from atlas_copilot.errors import (
    LLMCostCapExceededError,
    LLMInvalidOutputError,
    LLMProviderError,
    LLMTimeoutError,
)
from atlas_copilot.ingest import Settings
from atlas_copilot.llm import (
    LLMClient,
    LLMCompletion,
    LLMUsage,
    OpenAICompatibleProvider,
    TelemetryStore,
    TicketSummary,
)
from atlas_copilot.models import Corpus, Ticket


def make_settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "llm_max_retries": 2,
        "llm_timeout_seconds": 1.0,
        "llm_max_tokens": 100,
        "llm_max_cost_usd": 1.0,
        "llm_input_cost_per_1k_tokens": 0.001,
        "llm_output_cost_per_1k_tokens": 0.002,
    }
    return Settings(**(defaults | overrides))  # type: ignore[arg-type]


def valid_summary_json(**overrides: object) -> str:
    data: dict[str, object] = {
        "severity": "high",
        "category": "authentication",
        "entities": ["VPN", "Acme Corp"],
        "summary": "User cannot log in after VPN changes.",
    }
    return json.dumps(data | overrides)


class FakeProvider:
    """Deterministic LLM provider for tests — never calls a real API."""

    model = "fake-model"

    def __init__(
        self,
        outputs: list[str | Exception],
        *,
        prompt_tokens: int = 10,
        completion_tokens: int = 20,
    ) -> None:
        self._outputs = outputs
        self._usage = LLMUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )
        self.calls = 0
        self.prompts: list[str] = []

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        self.calls += 1
        self.prompts.append(prompt)
        output = self._outputs[self.calls - 1]
        if isinstance(output, Exception):
            raise output
        return LLMCompletion(text=output, usage=self._usage, model=self.model)


def make_client(
    outputs: list[str | Exception],
    *,
    settings: Settings | None = None,
    telemetry: TelemetryStore | None = None,
    **provider_kwargs: object,
) -> tuple[LLMClient, TelemetryStore, FakeProvider]:
    telemetry = telemetry or TelemetryStore()
    provider = FakeProvider(outputs, **provider_kwargs)  # type: ignore[arg-type]
    client = LLMClient(provider, settings or make_settings(), telemetry)
    return client, telemetry, provider


# --- Schema validation ---


def test_ticket_summary_schema_accepts_valid_payload() -> None:
    summary = TicketSummary.model_validate(json.loads(valid_summary_json()))
    assert summary.severity == "high"
    assert summary.category == "authentication"
    assert summary.entities == ["VPN", "Acme Corp"]


def test_ticket_summary_schema_rejects_invalid_severity() -> None:
    with pytest.raises(ValidationError):
        TicketSummary.model_validate(json.loads(valid_summary_json(severity="catastrophic")))


# --- Reliable client ---


def test_complete_structured_returns_valid_model() -> None:
    client, telemetry, provider = make_client([valid_summary_json()])
    result = asyncio.run(client.complete_structured("prompt", TicketSummary, ticket_id="T-1"))

    assert isinstance(result, TicketSummary)
    assert result.severity == "high"
    assert provider.calls == 1
    assert len(telemetry.records) == 1
    record = telemetry.records[0]
    assert record.success is True
    assert record.attempts == 1
    assert record.ticket_id == "T-1"
    assert record.prompt_tokens == 10
    assert record.completion_tokens == 20
    assert record.total_tokens == 30
    assert record.cost_usd > 0


def test_complete_structured_retries_malformed_json() -> None:
    client, telemetry, provider = make_client(
        ["not json", valid_summary_json()],
        settings=make_settings(llm_max_retries=1),
    )
    result = asyncio.run(client.complete_structured("prompt", TicketSummary))

    assert isinstance(result, TicketSummary)
    assert provider.calls == 2
    record = telemetry.records[0]
    assert record.success is True
    assert record.attempts == 2
    assert record.prompt_tokens == 20
    assert record.completion_tokens == 40


def test_complete_structured_retries_missing_field() -> None:
    missing_summary = json.dumps({"severity": "low", "category": "billing", "entities": []})
    client, telemetry, provider = make_client(
        [missing_summary, valid_summary_json(severity="low")],
        settings=make_settings(llm_max_retries=1),
    )
    result = asyncio.run(client.complete_structured("prompt", TicketSummary))

    assert result.severity == "low"
    assert provider.calls == 2
    assert telemetry.records[0].success is True


def test_complete_structured_raises_after_retries_exhausted() -> None:
    client, telemetry, provider = make_client(
        ["bad", "still bad"],
        settings=make_settings(llm_max_retries=1),
    )
    with pytest.raises(LLMInvalidOutputError):
        asyncio.run(client.complete_structured("prompt", TicketSummary))

    assert provider.calls == 2
    record = telemetry.records[0]
    assert record.success is False
    assert record.attempts == 2
    assert record.error is not None


def test_complete_structured_enforces_timeout() -> None:
    client, telemetry, _ = make_client([TimeoutError("slow")])
    with pytest.raises(LLMTimeoutError):
        asyncio.run(client.complete_structured("prompt", TicketSummary))

    record = telemetry.records[0]
    assert record.success is False
    assert record.error == "timeout"


def test_complete_structured_wraps_provider_errors() -> None:
    client, telemetry, _ = make_client([RuntimeError("boom")])
    with pytest.raises(LLMProviderError):
        asyncio.run(client.complete_structured("prompt", TicketSummary))

    record = telemetry.records[0]
    assert record.success is False
    assert "boom" in (record.error or "")


def test_complete_structured_enforces_cost_cap() -> None:
    client, telemetry, _ = make_client(
        [valid_summary_json()],
        settings=make_settings(
            llm_max_cost_usd=0.000001,
            llm_input_cost_per_1k_tokens=1.0,
            llm_output_cost_per_1k_tokens=1.0,
        ),
    )
    with pytest.raises(LLMCostCapExceededError):
        asyncio.run(client.complete_structured("prompt", TicketSummary))

    record = telemetry.records[0]
    assert record.success is False
    assert record.error == "cost cap exceeded"


def test_openai_compatible_provider_posts_json_request() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["authorization"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": "fake-model",
                "choices": [{"message": {"content": valid_summary_json()}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 7},
            },
        )

    async def run() -> LLMCompletion:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="https://llm.test",
        ) as client:
            provider = OpenAICompatibleProvider(
                client,
                api_key=SecretStr("sk-test"),
                model="fake-model",
            )
            return await provider.complete("prompt", max_tokens=50)

    completion = asyncio.run(run())

    assert json.loads(completion.text)["severity"] == "high"
    assert completion.usage == LLMUsage(prompt_tokens=5, completion_tokens=7)
    assert completion.model == "fake-model"
    assert captured["authorization"] == "Bearer sk-test"
    body = captured["body"]
    assert isinstance(body, dict)
    assert body["response_format"] == {"type": "json_object"}
    assert body["max_tokens"] == 50


def test_openai_compatible_provider_rejects_malformed_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": True})

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="https://llm.test",
        ) as client:
            provider = OpenAICompatibleProvider(client, api_key=None, model="fake-model")
            await provider.complete("prompt", max_tokens=50)

    with pytest.raises(LLMProviderError):
        asyncio.run(run())


def test_telemetry_store_persists_jsonl(tmp_path: Path) -> None:
    path = tmp_path / "telemetry.jsonl"
    telemetry = TelemetryStore(path)
    client, _, _ = make_client([valid_summary_json()], telemetry=telemetry)
    asyncio.run(client.complete_structured("prompt", TicketSummary, ticket_id="T-9"))

    lines = path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["ticket_id"] == "T-9"
    assert payload["success"] is True
    assert payload["model"] == "fake-model"


# --- API endpoint ---


def setup_fake_llm(
    outputs: list[str | Exception],
    *,
    settings: Settings | None = None,
) -> TelemetryStore:
    state = app.state.atlas
    telemetry = TelemetryStore()
    state.telemetry = telemetry
    state.llm_client = LLMClient(FakeProvider(outputs), settings or make_settings(), telemetry)
    state.corpus = Corpus(
        tickets=[
            Ticket(
                id="T-1",
                title="Login fails",
                requester="jane@example.com",
                description="Cannot log in after VPN changes.",
            )
        ]
    )
    return telemetry


def test_summarize_endpoint_returns_schema_validated_summary() -> None:
    with TestClient(app) as client:
        setup_fake_llm([valid_summary_json()])
        resp = client.post("/summarize", json={"ticket_id": "T-1"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["ticket_id"] == "T-1"
    assert body["summary"]["severity"] == "high"
    assert body["summary"]["category"] == "authentication"


def test_summarize_endpoint_records_telemetry() -> None:
    with TestClient(app) as client:
        setup_fake_llm([valid_summary_json()])
        resp = client.post("/summarize", json={"ticket_id": "T-1"})
        assert resp.status_code == 200
        telemetry_resp = client.get("/telemetry")

    assert telemetry_resp.status_code == 200
    records = telemetry_resp.json()
    assert len(records) == 1
    assert records[0]["success"] is True
    assert records[0]["ticket_id"] == "T-1"
    assert records[0]["total_tokens"] == 30


def test_summarize_endpoint_returns_404_for_unknown_ticket() -> None:
    with TestClient(app) as client:
        setup_fake_llm([valid_summary_json()])
        resp = client.post("/summarize", json={"ticket_id": "missing"})

    assert resp.status_code == 404


def test_summarize_endpoint_returns_503_when_llm_not_configured() -> None:
    with TestClient(app) as client:
        state = app.state.atlas
        state.llm_client = None
        state.corpus = Corpus(
            tickets=[Ticket(id="T-1", title="Login fails", requester="jane@example.com")]
        )
        resp = client.post("/summarize", json={"ticket_id": "T-1"})

    assert resp.status_code == 503


def test_summarize_endpoint_returns_502_after_invalid_output_retries() -> None:
    with TestClient(app) as client:
        setup_fake_llm(
            ["bad", "still bad"],
            settings=make_settings(llm_max_retries=1),
        )
        resp = client.post("/summarize", json={"ticket_id": "T-1"})

    assert resp.status_code == 502
```

### Build & verify commands

```powershell
uv sync
uv run ruff check . && uv run ruff format .
uv run mypy          # → Success: no issues found
uv run pytest        # → 59 passed, coverage ≥ 80%
```

### Line-by-line highlights

- `LLMProvider(Protocol)` — structural interface: any class with `model` + `async complete(prompt, *, max_tokens) -> LLMCompletion` satisfies it; no inheritance needed.
- `LLMCompletion` — provider returns **raw text** + `LLMUsage` + model name; parsing/validation lives in `LLMClient`, not the provider.
- `OpenAICompatibleProvider` — uses `httpx.AsyncClient` (already a dependency) to POST `/chat/completions` with `response_format={"type": "json_object"}`; works with OpenAI, Ollama, vLLM, LiteLLM, etc. via `ATLAS_LLM_BASE_URL`.
- `SecretStr` — `llm_api_key` never appears in logs/reprs; `get_secret_value()` is used only when building the `Authorization` header.
- `asyncio.wait_for(..., timeout=llm_timeout_seconds)` — bounds each provider call; `TimeoutError` → `LLMTimeoutError` → HTTP 504.
- `json.loads` + `response_model.model_validate` — LLM text is untrusted; only `JSONDecodeError`/`ValidationError` trigger retry. Provider errors/timeouts fail fast.
- `llm_max_retries + 1` — total attempts; token/cost totals accumulate across retries so telemetry reflects real spend.
- `_estimate_cost` — per-call cost from prompt/completion tokens × configured per-1K prices; exceeding `llm_max_cost_usd` → `LLMCostCapExceededError` → HTTP 429.
- `TelemetryStore` — in-memory records + optional JSONL append when `ATLAS_LLM_TELEMETRY_PATH` is set; `GET /telemetry` exposes records.
- `FakeProvider` — returns `LLMCompletion` objects from a scripted list (strings or exceptions); `httpx.MockTransport` tests the real provider's HTTP/parsing path without network.
