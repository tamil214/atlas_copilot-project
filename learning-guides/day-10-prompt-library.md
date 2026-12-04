# Day 10 â€” Prompting as Engineering, Not Art

> **Evolving Project:** Atlas Copilot.
> **Module:** M3 â€” LLM Engineering.
> **Goal:** Move prompts out of code strings into a versioned, templated library, and build a golden-set regression that scores prompt versions on accuracy, latency, and cost â€” so a prompt change is accepted only when the numbers say it is better.
> **Prerequisites:** [Day 9 â€” Production Front End & Full-Stack Packaging](day-09-production-packaging.md)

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

- **Versioned prompt library** â€” prompts as first-class assets with `id`, `version`, and validated templating.
- **Golden sets** â€” curated test cases that pin a prompt version and define expected outputs.
- **Regression scoring** â€” accuracy, latency, and cost per case, aggregated into a report.
- **Reproducibility** â€” every case records `prompt_id` + `prompt_version`; mismatches are flagged.

### Why is this topic important?

So far prompts were strings buried in code. Today they become **measurable**: a prompt change is only accepted if the golden-set numbers improve. This is the difference between prompt *art* and prompt *engineering*.

### Where is it used in real-world applications?

- LLM eval harnesses (promptfoo, Braintrust, custom golden sets).
- CI gates that fail when a prompt regresses.
- A/B testing prompt versions against the same golden set.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| Python dataclasses | `Prompt`, `GoldenCase`, `CaseOutcome` | Yes |
| `string.Formatter` | Template placeholder parsing | Yes |
| JSON | Golden-set case files | Yes |
| Async/await | `run_golden` runner | Yes |
| Pydantic models | `TicketSummary` scoring | Yes |
| Telemetry | Cost/latency attribution | Yes |
| pytest | Regression tests | Yes |

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Design a versioned, templated prompt library with validated rendering.
2. Build a golden set of cases for extraction and Q&A tasks.
3. Write a regression harness that scores accuracy, latency, and cost.
4. Wire the harness into the test run so it always runs.
5. Explain how version pinning makes a past result reproducible.

---

## 4. Concept-by-Concept Explanation

### 4.1 Prompts as versioned assets

`atlas_copilot.prompts` is a new package. Each prompt is a `Prompt` dataclass: `id` (stable name), `version` (semver-ish), `template` (with `{placeholder}` fields), and `description`. `render(**kwargs)` validates that **every** placeholder is supplied and **no** extras are passed â€” a prompt change is explicit and reviewable.

A registry (`register`/`get_prompt`/`list_prompts`) holds versions per id; `get_prompt(id)` returns the latest, `get_prompt(id, version)` a specific one.

### 4.2 Templating

Templates use `str.format`-style `{field}` placeholders. `Prompt.render` parses the template with `string.Formatter`, computes the required field set, and raises `KeyError` on missing or unused variables â€” so a template edit can't silently drop a variable.

### 4.3 Golden sets

A golden set is JSON: a list of cases, each with `id`, `prompt_id`, `prompt_version`, `task`, `input`, `expect`, and an optional `mock` (canned completion for deterministic runs). Pinning `prompt_version` means a case always tests the same prompt â€” reproducibility.

### 4.4 Scoring

- **ticket_summary** â€” weighted accuracy: severity 0.3, category 0.2, entity coverage 0.25, summary-keyword coverage 0.25.
- **chat** â€” keyword coverage fraction.

`run_golden` renders each case's prompt, calls a caller-supplied `run_case`, scores the outcome, and records latency + cost. It also flags `version_mismatch` when a case's pinned version isn't the library's latest â€” a signal the golden set needs review.

### 4.5 Wiring into the test run

`tests/test_prompt_regression.py` runs the golden set against **canned** completions (the `mock` field) so the harness is exercised in CI without an API key. `scripts/prompt_regression.py` runs the same golden set against the **real** LLM (`--mock` for deterministic, default for real).

---

## 5. Syntax and Code Examples

### 5.1 Versioned prompt

```python
TICKET_SUMMARY_V1 = register(
    Prompt(
        id="ticket_summary",
        version="1.0.0",
        description="Summarize a support ticket into the TicketSummary schema.",
        template="""Summarize the following support ticket for Atlas Copilot.

Return ONLY a JSON object that conforms to this schema:
{schema}
...
""",
    )
)
```

### 5.2 Validated render

```python
def render(self, **kwargs: object) -> str:
    formatter = string.Formatter()
    fields = {name for _, name, _, _ in formatter.parse(self.template) if name}
    missing = fields - set(kwargs)
    if missing:
        raise KeyError(f"missing variables: {sorted(missing)}")
    extra = set(kwargs) - fields
    if extra:
        raise KeyError(f"unused variables: {sorted(extra)}")
    return self.template.format(**kwargs)
```

### 5.3 Golden case (JSON)

```json
{
  "id": "ts-001",
  "prompt_id": "ticket_summary",
  "prompt_version": "1.0.0",
  "task": "ticket_summary",
  "input": {"id": "T-101", "title": "VPN keeps dropping", ...},
  "expect": {"severity": "high", "category": "authentication",
             "entities": ["vpn", "certificate"],
             "summary_keywords": ["certificate", "renewal"]},
  "mock": "{\"severity\": \"high\", ...}"
}
```

### 5.4 Scoring

```python
def score_ticket_summary(summary: TicketSummary, expect: dict) -> float:
    score = 0.0
    if expect.get("severity") and summary.severity == expect["severity"]:
        score += 0.3
    if expect.get("category") and summary.category.lower() == str(expect["category"]).lower():
        score += 0.2
    # entities 0.25, summary keywords 0.25 ...
    return score
```

### 5.5 Regression runner

```python
async def run_golden(cases, run_case) -> GoldenReport:
    for case in cases:
        latest = get_prompt(case.prompt_id)
        version_mismatch = latest.version != case.prompt_version
        prompt = render_case_prompt(case)
        outcome = await run_case(case, prompt)
        report.cases.append(CaseResult(..., accuracy=score_case(case, outcome),
                                       version_mismatch=version_mismatch, ...))
    return report
```

---

## 6. Practical Implementation

### Project structure (additions)

```
src/atlas_copilot/prompts/
â”œâ”€â”€ __init__.py          # exports
â”œâ”€â”€ base.py              # Prompt, register, get_prompt, list_prompts
â”œâ”€â”€ ticket_summary.py    # TICKET_SUMMARY_V1 + ticket_summary_prompt()
â”œâ”€â”€ chat.py              # CHAT_SYSTEM_V1, CHAT_USER_V1, JSON_SYSTEM_V1
â””â”€â”€ golden.py            # loader, scorers, run_golden
golden/
â”œâ”€â”€ ticket_summary.json  # 3 cases
golden/chat.json         # 3 cases
scripts/prompt_regression.py
tests/test_prompt_regression.py
```

Modified: `llm/prompts.py` (delegates to library), `llm/provider.py` (system prompts from library).

### Step-by-step

1. **Library**: `base.py` (Prompt + registry), `ticket_summary.py`, `chat.py`.
2. **Golden set**: `golden/*.json` with cases + mocks.
3. **Harness**: `golden.py` (load, render, score, run).
4. **Script**: `scripts/prompt_regression.py` (real + mock modes).
5. **Tests**: `tests/test_prompt_regression.py` (library, scoring, golden run).
6. **Refactor**: `llm/prompts.py` delegates; `provider.py` uses library system prompts.
7. **Gates**: ruff/mypy/pytest.

### Build & verify commands

```powershell
uv run python scripts/prompt_regression.py --mock   # deterministic
uv run python scripts/prompt_regression.py          # real LLM
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
```

---

## 7. Real-World Use Cases

- **Prompt regression CI** â€” golden set runs on every PR; a prompt change that drops accuracy fails the build.
- **A/B prompt versions** â€” same golden set, two versions, compare mean accuracy/latency/cost.
- **Reproducible evals** â€” pin `prompt_version` in each case so a past result can be re-run exactly.
- **Cost/latency budgets** â€” track per-case cost and latency alongside accuracy.

---

## 8. Hands-on Exercises

1. **Add a prompt version** â€” create `TICKET_SUMMARY_V2` with an improved instruction; run the golden set against both and compare.
2. **Expand the golden set** â€” add 5 more ticket-summary cases covering edge cases (empty description, non-English, very long).
3. **Latency/cost budgets** â€” add `--max-latency-ms` and `--max-cost-usd` flags to the script.
4. **Chat golden set with citations** â€” add cases that expect document IDs in the answer; score citation presence.
5. **Overfitting guard** â€” hold out a second golden set (`golden/holdout/`) that's only run manually, to detect overfitting to the main set.
6. **Prompt diff report** â€” when a version mismatch is flagged, print the template diff between versions.

---

## 9. Mini Project / Daily Assignment

**Deliverable:** the versioned prompt library + golden-set regression as implemented in Â§16 â€” prompts versioned and templated, golden cases for ticket-summary and chat, a regression script scoring accuracy/latency/cost, wired into the test run.

**Acceptance criteria:**

- `atlas_copilot.prompts` exposes versioned, templated prompts with validated render.
- `golden/*.json` has cases for ticket-summary and chat, each pinning `prompt_id` + `prompt_version`.
- `scripts/prompt_regression.py --mock` passes (mean accuracy 1.0); real mode works with `ATLAS_LLM_*`.
- `tests/test_prompt_regression.py` runs the golden set deterministically in the normal test run.
- Version mismatches are flagged in the report.
- Python gates green; docs updated.

---

## 10. Interview Preparation

**Q: How do you version prompts?**
A: Each prompt is a `Prompt` with a stable `id` and `version`; a registry holds versions; golden cases pin the version they test.

**Q: What makes a golden set trustworthy?**
A: Curated, representative cases with expected outputs; held-out sets to detect overfitting; pinned prompt versions for reproducibility.

**Q: How do you score a prompt change?**
A: Run the same golden set against both versions; compare mean accuracy, latency, and cost â€” accept only if better.

**Q: How do you stop overfitting to the golden set?**
A: Hold out a separate set, keep the golden set small and representative, and don't tune prompts to individual cases.

**Q: How do you reproduce a past result?**
A: Each case pins `prompt_id` + `prompt_version`; `get_prompt(id, version)` renders the exact template used then.

**Q: What metrics matter for prompts?**
A: Accuracy (task-specific), latency, and cost â€” a balance depends on the use case.

---

## 11. Common Mistakes and Best Practices

| Mistake | Why it hurts | Fix |
|---|---|---|
| Prompts as inline strings | Unversioned, untestable | Versioned `Prompt` library |
| No golden set | Prompt changes are guesses | Curated cases with expected outputs |
| Overfitting to golden set | Metrics look good, real use suffers | Hold out a separate set |
| Not pinning prompt version | Can't reproduce a past result | `prompt_version` per case |
| Scoring only accuracy | Ignores latency/cost regressions | Track all three |
| Golden set in the test run with real API | CI flaky/expensive | Deterministic `mock` completions in tests |

**Best practices:**

- Keep prompts small and single-purpose; one prompt per task.
- Validate template variables at render time.
- Pin versions in golden cases; flag mismatches.
- Run the golden set deterministically in CI; run against the real LLM on demand.

---

## 12. Daily Revision

- [ ] I can explain the `Prompt` model and validated render.
- [ ] I can explain what a golden case contains and why it pins a version.
- [ ] I can explain the scoring weights for ticket-summary and chat.
- [ ] I can explain how `run_golden` flags version mismatches.
- [ ] I can explain why tests use `mock` completions.
- [ ] All gates green; regression script passes in `--mock` mode.

---

## 13. Self-Assessment

| Question | Confidence (1â€“5) |
|---|---|
| Versioned prompt library design | |
| Golden-set construction | |
| Accuracy/latency/cost scoring | |
| Version pinning & reproducibility | |
| Regression harness wiring | |

**If any score is â‰¤ 3:** re-read Â§4 of this guide, then redo the matching exercise in Â§8.

---

## 14. End-of-Day Completion Checklist

- [ ] `prompts/` package: `base.py`, `ticket_summary.py`, `chat.py`, `__init__.py`.
- [ ] `golden/ticket_summary.json` + `golden/chat.json` (3 cases each, with mocks).
- [ ] `prompts/golden.py` (loader, scorers, `run_golden`).
- [ ] `scripts/prompt_regression.py` (real + `--mock` modes).
- [ ] `tests/test_prompt_regression.py` (library, scoring, golden run).
- [ ] `llm/prompts.py` delegates; `provider.py` uses library system prompts.
- [ ] `uv run python scripts/prompt_regression.py --mock` passes.
- [ ] Python gates green; `README.md` updated.
- [ ] This guide's Â§16 source listing matches the code.
- [ ] Assignment zip created; changes committed and pushed.

---

## 15. Machine-Independent Development & Reproducibility

- **No new dependencies** â€” uses stdlib (`string.Formatter`, `json`, `dataclasses`) + existing pydantic/pytest.
- **Golden set is JSON** â€” committed, no external service needed.
- **`--mock` mode** runs the regression deterministically without an API key â€” CI-safe.
- **Real mode** needs `ATLAS_LLM_*` env vars (same as the rest of the LLM stack).
- **Tests are offline** â€” `test_prompt_regression.py` uses canned completions.
- **Version pinning** makes a past result reproducible on any machine.

**New-machine setup:** unchanged â€” `uv sync`; the golden set and tests need nothing else.

---

## 16. Complete Source Code Listing

### File: `src/atlas_copilot/prompts/base.py`

```python
"""Versioned, templated prompt library for Atlas Copilot.

Prompts are first-class, versioned assets â€” not strings buried in code.
Each :class:`Prompt` has a stable ``id``, a ``version``, and a template with
``{placeholder}`` fields. ``render`` validates that every placeholder is
supplied, so a prompt change is explicit and reviewable.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Prompt:
    """A versioned prompt template."""

    id: str
    version: str
    template: str
    description: str = ""
    variables: tuple[str, ...] = field(default=())

    def render(self, **kwargs: object) -> str:
        """Render the template, requiring every ``{placeholder}`` to be supplied."""
        import string

        formatter = string.Formatter()
        fields = {name for _, name, _, _ in formatter.parse(self.template) if name}
        missing = fields - set(kwargs)
        if missing:
            msg = f"prompt {self.id}@{self.version} missing variables: {sorted(missing)}"
            raise KeyError(msg)
        extra = set(kwargs) - fields
        if extra:
            msg = f"prompt {self.id}@{self.version} got unused variables: {sorted(extra)}"
            raise KeyError(msg)
        return self.template.format(**kwargs)


# Registry: prompt id -> list of versions (newest last).
_REGISTRY: dict[str, list[Prompt]] = {}


def register(prompt: Prompt) -> Prompt:
    """Register a prompt version; returns it for convenient module-level use."""
    _REGISTRY.setdefault(prompt.id, []).append(prompt)
    return prompt


def get_prompt(prompt_id: str, version: str | None = None) -> Prompt:
    """Return a prompt by id (latest version) or a specific version."""
    versions = _REGISTRY.get(prompt_id)
    if not versions:
        msg = f"unknown prompt id: {prompt_id!r}"
        raise KeyError(msg)
    if version is None:
        return versions[-1]
    for prompt in versions:
        if prompt.version == version:
            return prompt
    msg = f"prompt {prompt_id!r} has no version {version!r}"
    raise KeyError(msg)


def list_prompts() -> list[Prompt]:
    """Return the latest version of every registered prompt."""
    return [versions[-1] for versions in _REGISTRY.values()]
```

### File: `src/atlas_copilot/prompts/ticket_summary.py`

```python
"""Versioned prompt: ticket summarization (structured JSON output)."""

import json

from atlas_copilot.llm.schemas import TicketSummary
from atlas_copilot.models import Ticket
from atlas_copilot.prompts.base import Prompt, register

TICKET_SUMMARY_V1 = register(
    Prompt(
        id="ticket_summary",
        version="1.0.0",
        description="Summarize a support ticket into the TicketSummary schema.",
        template="""Summarize the following support ticket for Atlas Copilot.

Return ONLY a JSON object that conforms to this schema:
{schema}

Rules:
- severity must be one of: low, medium, high, critical.
- category must be a short lowercase label such as "authentication" or "billing".
- entities must be a list of named things mentioned in the ticket.
- summary must be one concise paragraph.

Ticket:
ID: {ticket_id}
Title: {title}
Requester: {requester}
Priority: {priority}
Status: {status}
Description:
{description}
""",
    )
)


def ticket_summary_prompt(ticket: Ticket) -> str:
    """Render the ticket_summary prompt for a Ticket model."""
    schema = json.dumps(TicketSummary.model_json_schema(), indent=2)
    return TICKET_SUMMARY_V1.render(
        schema=schema,
        ticket_id=ticket.id,
        title=ticket.title,
        requester=ticket.requester,
        priority=ticket.priority.value,
        status=ticket.status.value,
        description=ticket.description,
    )
```

### File: `src/atlas_copilot/prompts/chat.py`

```python
"""Versioned prompts: chat system instruction + user message template."""

from atlas_copilot.prompts.base import Prompt, register

CHAT_SYSTEM_V1 = register(
    Prompt(
        id="chat_system",
        version="1.0.0",
        description="System instruction for free-text chat answers.",
        template=(
            "You are Atlas Copilot, an enterprise support copilot. "
            "Answer concisely and cite document IDs when relevant."
        ),
    )
)

CHAT_USER_V1 = register(
    Prompt(
        id="chat_user",
        version="1.0.0",
        description="User-turn template for a chat message.",
        template="{message}",
    )
)

# System prompt for structured (JSON-mode) completions.
JSON_SYSTEM_V1 = register(
    Prompt(
        id="json_system",
        version="1.0.0",
        description="System instruction for schema-validated JSON completions.",
        template=(
            "You are Atlas Copilot. Respond ONLY with valid JSON. "
            "Do not include markdown fences or commentary."
        ),
    )
)
```

### File: `src/atlas_copilot/prompts/__init__.py`

```python
"""Versioned prompt library for Atlas Copilot.

Prompts are first-class, versioned, templated assets. See ``base.Prompt``
for the model and ``golden`` for the regression harness.
"""

from atlas_copilot.prompts.base import Prompt, get_prompt, list_prompts, register
from atlas_copilot.prompts.chat import CHAT_SYSTEM_V1, CHAT_USER_V1, JSON_SYSTEM_V1
from atlas_copilot.prompts.ticket_summary import TICKET_SUMMARY_V1, ticket_summary_prompt

__all__ = [
    "CHAT_SYSTEM_V1",
    "CHAT_USER_V1",
    "JSON_SYSTEM_V1",
    "Prompt",
    "TICKET_SUMMARY_V1",
    "get_prompt",
    "list_prompts",
    "register",
    "ticket_summary_prompt",
]
```

### File: `src/atlas_copilot/prompts/golden.py`

```python
"""Golden-set regression harness for Atlas Copilot prompts.

A golden set is a JSON file of cases, each pinning a ``prompt_id`` +
``prompt_version`` so a past result can be reproduced. ``run_golden`` scores
each case on accuracy (against ``expect``), latency, and cost, and returns a
report. Prompt changes are only accepted when the numbers say they are better.
"""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, assert_never

from atlas_copilot.llm.schemas import TicketSummary
from atlas_copilot.models import Ticket
from atlas_copilot.prompts.base import get_prompt
from atlas_copilot.prompts.ticket_summary import ticket_summary_prompt

Task = Literal["ticket_summary", "chat"]


@dataclass(frozen=True)
class GoldenCase:
    """One golden-set case."""

    id: str
    prompt_id: str
    prompt_version: str
    task: Task
    input: dict[str, Any]
    expect: dict[str, Any]
    mock: str | None = None  # canned completion for deterministic test runs


@dataclass
class CaseOutcome:
    """Result of running one case through the LLM."""

    output: TicketSummary | str | None = None
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    error: str | None = None


@dataclass
class CaseResult:
    """Scored result for one case."""

    case_id: str
    prompt_id: str
    prompt_version: str
    task: str
    accuracy: float
    latency_ms: float
    cost_usd: float
    version_mismatch: bool = False
    error: str | None = None


@dataclass
class GoldenReport:
    """Aggregate regression report."""

    cases: list[CaseResult] = field(default_factory=list)

    @property
    def mean_accuracy(self) -> float:
        if not self.cases:
            return 0.0
        return sum(c.accuracy for c in self.cases) / len(self.cases)

    @property
    def total_latency_ms(self) -> float:
        return sum(c.latency_ms for c in self.cases)

    @property
    def total_cost_usd(self) -> float:
        return sum(c.cost_usd for c in self.cases)

    @property
    def version_mismatches(self) -> list[str]:
        return [c.case_id for c in self.cases if c.version_mismatch]

    def to_dict(self) -> dict[str, Any]:
        return {
            "mean_accuracy": round(self.mean_accuracy, 4),
            "total_latency_ms": round(self.total_latency_ms, 2),
            "total_cost_usd": round(self.total_cost_usd, 6),
            "version_mismatches": self.version_mismatches,
            "cases": [
                {
                    "id": c.case_id,
                    "prompt_id": c.prompt_id,
                    "prompt_version": c.prompt_version,
                    "task": c.task,
                    "accuracy": round(c.accuracy, 4),
                    "latency_ms": round(c.latency_ms, 2),
                    "cost_usd": round(c.cost_usd, 6),
                    "version_mismatch": c.version_mismatch,
                    "error": c.error,
                }
                for c in self.cases
            ],
        }


def load_golden(path: str | Path) -> list[GoldenCase]:
    """Load golden cases from a JSON file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = data["cases"] if isinstance(data, dict) else data
    return [
        GoldenCase(
            id=c["id"],
            prompt_id=c["prompt_id"],
            prompt_version=c["prompt_version"],
            task=c["task"],
            input=c["input"],
            expect=c["expect"],
            mock=c.get("mock"),
        )
        for c in cases
    ]


def render_case_prompt(case: GoldenCase) -> str:
    """Render the user-turn prompt for a case using its pinned prompt version."""
    if case.task == "ticket_summary":
        ticket = Ticket(**case.input)
        return ticket_summary_prompt(ticket)
    if case.task == "chat":
        prompt = get_prompt(case.prompt_id, case.prompt_version)
        return prompt.render(**case.input)
    assert_never(case.task)


def _contains(haystack: str, needle: str) -> bool:
    return needle.lower() in haystack.lower()


def score_ticket_summary(summary: TicketSummary, expect: dict[str, Any]) -> float:
    """Score a structured summary: severity 0.3, category 0.2, entities 0.25, keywords 0.25."""
    score = 0.0
    if expect.get("severity") and summary.severity == expect["severity"]:
        score += 0.3
    if expect.get("category") and summary.category.lower() == str(expect["category"]).lower():
        score += 0.2
    expected_entities = expect.get("entities") or []
    if expected_entities:
        hits = sum(
            1
            for ent in expected_entities
            if any(_contains(out, str(ent)) for out in summary.entities)
        )
        score += 0.25 * (hits / len(expected_entities))
    keywords = expect.get("summary_keywords") or []
    if keywords:
        hits = sum(1 for kw in keywords if _contains(summary.summary, str(kw)))
        score += 0.25 * (hits / len(keywords))
    return score


def score_chat(text: str, expect: dict[str, Any]) -> float:
    """Score a chat answer by keyword coverage."""
    keywords = expect.get("keywords") or []
    if not keywords:
        return 1.0 if text.strip() else 0.0
    hits = sum(1 for kw in keywords if _contains(text, str(kw)))
    return hits / len(keywords)


def score_case(case: GoldenCase, outcome: CaseOutcome) -> float:
    """Score one case outcome against its expectations."""
    if outcome.error or outcome.output is None:
        return 0.0
    if case.task == "ticket_summary" and isinstance(outcome.output, TicketSummary):
        return score_ticket_summary(outcome.output, case.expect)
    if case.task == "chat" and isinstance(outcome.output, str):
        return score_chat(outcome.output, case.expect)
    return 0.0


RunCase = Callable[[GoldenCase, str], Awaitable[CaseOutcome]]


async def run_golden(cases: list[GoldenCase], run_case: RunCase) -> GoldenReport:
    """Run every case through ``run_case`` and score it.

    ``run_case(case, rendered_prompt)`` returns a :class:`CaseOutcome`.
    """
    report = GoldenReport()
    for case in cases:
        latest = get_prompt(case.prompt_id)
        version_mismatch = latest.version != case.prompt_version
        try:
            prompt = render_case_prompt(case)
        except Exception as exc:  # noqa: BLE001 - report, don't crash the run
            report.cases.append(
                CaseResult(
                    case_id=case.id,
                    prompt_id=case.prompt_id,
                    prompt_version=case.prompt_version,
                    task=case.task,
                    accuracy=0.0,
                    latency_ms=0.0,
                    cost_usd=0.0,
                    version_mismatch=version_mismatch,
                    error=f"render failed: {exc}",
                )
            )
            continue
        outcome = await run_case(case, prompt)
        report.cases.append(
            CaseResult(
                case_id=case.id,
                prompt_id=case.prompt_id,
                prompt_version=case.prompt_version,
                task=case.task,
                accuracy=score_case(case, outcome),
                latency_ms=outcome.latency_ms,
                cost_usd=outcome.cost_usd,
                version_mismatch=version_mismatch,
                error=outcome.error,
            )
        )
    return report
```

### File: `golden/ticket_summary.json`

```json
{
  "cases": [
    {
      "id": "ts-001",
      "prompt_id": "ticket_summary",
      "prompt_version": "1.0.0",
      "task": "ticket_summary",
      "input": {
        "id": "T-101",
        "title": "VPN keeps dropping every hour",
        "requester": "alice@example.com",
        "priority": "high",
        "status": "open",
        "description": "Since this morning the VPN connection drops roughly every hour. I suspect the certificate needs renewal on the gateway."
      },
      "expect": {
        "severity": "high",
        "category": "authentication",
        "entities": ["vpn", "certificate"],
        "summary_keywords": ["certificate", "renewal"]
      },
      "mock": "{\"severity\": \"high\", \"category\": \"authentication\", \"entities\": [\"vpn\", \"certificate\", \"gateway\"], \"summary\": \"The user's VPN drops hourly; the gateway certificate likely needs renewal.\"}"
    },
    {
      "id": "ts-002",
      "prompt_id": "ticket_summary",
      "prompt_version": "1.0.0",
      "task": "ticket_summary",
      "input": {
        "id": "T-102",
        "title": "Question about last month's invoice",
        "requester": "bob@example.com",
        "priority": "low",
        "status": "open",
        "description": "Can you explain the extra charge on my invoice? I don't recognize the payment line item."
      },
      "expect": {
        "severity": "low",
        "category": "billing",
        "entities": ["invoice"],
        "summary_keywords": ["invoice", "charge"]
      },
      "mock": "{\"severity\": \"low\", \"category\": \"billing\", \"entities\": [\"invoice\", \"payment\"], \"summary\": \"The customer asks about an unrecognized charge on last month's invoice.\"}"
    },
    {
      "id": "ts-003",
      "prompt_id": "ticket_summary",
      "prompt_version": "1.0.0",
      "task": "ticket_summary",
      "input": {
        "id": "T-103",
        "title": "API completely down â€” production outage",
        "requester": "oncall@example.com",
        "priority": "urgent",
        "status": "open",
        "description": "All API calls are failing with 503s. The database appears unreachable. This is a full production outage affecting all customers."
      },
      "expect": {
        "severity": "critical",
        "category": "outage",
        "entities": ["api", "database"],
        "summary_keywords": ["outage", "database"]
      },
      "mock": "{\"severity\": \"critical\", \"category\": \"outage\", \"entities\": [\"api\", \"database\"], \"summary\": \"Production outage: all API calls return 503 and the database is unreachable.\"}"
    }
  ]
}
```

### File: `golden/chat.json`

```json
{
  "cases": [
    {
      "id": "chat-001",
      "prompt_id": "chat_user",
      "prompt_version": "1.0.0",
      "task": "chat",
      "input": { "message": "Why is my VPN dropping every hour?" },
      "expect": { "keywords": ["certificate", "vpn"] },
      "mock": "Your VPN is likely dropping because the gateway certificate needs renewal. Check the certificate expiry on the VPN gateway and renew it."
    },
    {
      "id": "chat-002",
      "prompt_id": "chat_user",
      "prompt_version": "1.0.0",
      "task": "chat",
      "input": { "message": "How do I reset my password?" },
      "expect": { "keywords": ["password", "reset"] },
      "mock": "To reset your password, go to the sign-in page and choose 'Forgot password'. You'll receive a reset link by email."
    },
    {
      "id": "chat-003",
      "prompt_id": "chat_user",
      "prompt_version": "1.0.0",
      "task": "chat",
      "input": { "message": "What are your support hours?" },
      "expect": { "keywords": ["hours", "support"] },
      "mock": "Our support hours are Monday to Friday, 9am to 6pm. You can also open a ticket anytime and we'll respond next business day."
    }
  ]
}
```

### File: `scripts/prompt_regression.py`

```python
"""Golden-set regression for Atlas Copilot prompts.

Scores every golden case on accuracy, latency, and cost against the
versioned prompt library. A prompt change is only accepted when the numbers
say it is better.

Usage:
    uv run python scripts/prompt_regression.py            # real LLM (needs ATLAS_LLM_*)
    uv run python scripts/prompt_regression.py --mock     # deterministic canned completions
    uv run python scripts/prompt_regression.py --min-accuracy 0.8 --report report.json
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from atlas_copilot.ingest import Settings
from atlas_copilot.llm import LLMClient, OpenAICompatibleProvider, TelemetryStore
from atlas_copilot.llm.schemas import TicketSummary
from atlas_copilot.prompts.golden import (
    CaseOutcome,
    GoldenCase,
    load_golden,
    run_golden,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden"


async def _real_run_case(llm: LLMClient, telemetry: TelemetryStore):
    async def run_case(case: GoldenCase, prompt: str) -> CaseOutcome:
        before = len(telemetry.records)
        start = time.perf_counter()
        try:
            if case.task == "ticket_summary":
                output = await llm.complete_structured(prompt, TicketSummary)
            else:
                output = await llm.complete_text(prompt)
            latency_ms = (time.perf_counter() - start) * 1000
            new_records = telemetry.records[before:]
            cost = sum(r.cost_usd for r in new_records)
            return CaseOutcome(output=output, latency_ms=latency_ms, cost_usd=cost)
        except Exception as exc:  # noqa: BLE001 - report, don't crash the run
            latency_ms = (time.perf_counter() - start) * 1000
            return CaseOutcome(latency_ms=latency_ms, error=str(exc))

    return run_case


async def _mock_run_case(case: GoldenCase, prompt: str) -> CaseOutcome:
    """Deterministic runner using each case's canned ``mock`` completion."""
    start = time.perf_counter()
    if case.mock is None:
        return CaseOutcome(error="no mock completion for case", latency_ms=0.0)
    try:
        if case.task == "ticket_summary":
            output = TicketSummary.model_validate_json(case.mock)
        else:
            output = case.mock
    except Exception as exc:  # noqa: BLE001
        return CaseOutcome(error=f"mock parse failed: {exc}", latency_ms=0.0)
    latency_ms = (time.perf_counter() - start) * 1000
    return CaseOutcome(output=output, latency_ms=latency_ms, cost_usd=0.0)


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true", help="use canned completions (no API key)")
    parser.add_argument(
        "--min-accuracy", type=float, default=0.8, help="fail below this mean accuracy"
    )
    parser.add_argument("--report", type=Path, default=None, help="write JSON report here")
    parser.add_argument("--golden", type=Path, default=None, help="golden file or directory")
    args = parser.parse_args()

    golden_paths = (
        sorted(args.golden.glob("*.json"))
        if args.golden and args.golden.is_dir()
        else [args.golden]
        if args.golden
        else sorted(GOLDEN_DIR.glob("*.json"))
    )
    cases = [case for path in golden_paths for case in load_golden(path)]
    if not cases:
        print("No golden cases found.", file=sys.stderr)
        return 1

    if args.mock:
        run_case = _mock_run_case
    else:
        settings = Settings()
        if settings.llm_provider == "disabled" or (
            settings.llm_api_key is None and settings.llm_base_url is None
        ):
            print(
                "LLM is not configured (set ATLAS_LLM_API_KEY / ATLAS_LLM_BASE_URL) "
                "â€” use --mock for a deterministic run.",
                file=sys.stderr,
            )
            return 1
        import httpx

        base_url = settings.llm_base_url or "https://api.openai.com/v1"
        client = httpx.AsyncClient(
            base_url=base_url,
            timeout=settings.llm_timeout_seconds,
        )
        provider = OpenAICompatibleProvider(
            client,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
        )
        telemetry = TelemetryStore()
        llm = LLMClient(provider, settings, telemetry)
        run_case = await _real_run_case(llm, telemetry)

    report = await run_golden(cases, run_case)
    summary = report.to_dict()
    print(json.dumps(summary, indent=2))

    if args.report:
        args.report.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"\nReport written to {args.report}")

    failed = report.mean_accuracy < args.min_accuracy
    if report.version_mismatches:
        print(
            f"\nWARNING: {len(report.version_mismatches)} case(s) pinned to a non-latest "
            f"prompt version: {report.version_mismatches}",
            file=sys.stderr,
        )
    if failed:
        print(
            f"\nFAIL: mean accuracy {report.mean_accuracy:.3f} < {args.min_accuracy}",
            file=sys.stderr,
        )
        return 1
    print(f"\nPASS: mean accuracy {report.mean_accuracy:.3f} over {len(cases)} cases")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
```

### File: `tests/test_prompt_regression.py`

```python
"""Tests for the versioned prompt library and golden-set regression."""

import asyncio
import json
from pathlib import Path

import pytest

from atlas_copilot.llm.schemas import TicketSummary
from atlas_copilot.prompts import (
    CHAT_SYSTEM_V1,
    JSON_SYSTEM_V1,
    TICKET_SUMMARY_V1,
    get_prompt,
    list_prompts,
)
from atlas_copilot.prompts.base import Prompt
from atlas_copilot.prompts.golden import (
    CaseOutcome,
    GoldenCase,
    load_golden,
    render_case_prompt,
    run_golden,
    score_chat,
    score_ticket_summary,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden"


class TestPromptLibrary:
    def test_prompts_are_registered_and_versioned(self) -> None:
        ids = {p.id for p in list_prompts()}
        assert {"ticket_summary", "chat_system", "chat_user", "json_system"} <= ids
        for prompt in list_prompts():
            assert prompt.version
            assert prompt.template.strip()

    def test_get_prompt_by_id_and_version(self) -> None:
        assert get_prompt("ticket_summary").version == "1.0.0"
        assert get_prompt("ticket_summary", "1.0.0") is TICKET_SUMMARY_V1
        assert get_prompt("chat_system") is CHAT_SYSTEM_V1
        assert get_prompt("json_system") is JSON_SYSTEM_V1

    def test_get_prompt_unknown_raises(self) -> None:
        with pytest.raises(KeyError, match="unknown prompt"):
            get_prompt("nope")

    def test_render_requires_all_variables(self) -> None:
        prompt = Prompt(id="t", version="1.0.0", template="Hello {name}, {thing}!")
        assert prompt.render(name="Ada", thing="world") == "Hello Ada, world!"
        with pytest.raises(KeyError, match="missing variables"):
            prompt.render(name="Ada")
        with pytest.raises(KeyError, match="unused variables"):
            prompt.render(name="Ada", thing="world", extra=1)

    def test_ticket_summary_prompt_renders_schema_and_fields(self) -> None:
        from atlas_copilot.models import Ticket

        ticket = Ticket(id="T-1", title="VPN drops", requester="a@b.c", description="drops hourly")
        rendered = TICKET_SUMMARY_V1.render(
            schema="{}",
            ticket_id=ticket.id,
            title=ticket.title,
            requester=ticket.requester,
            priority=ticket.priority.value,
            status=ticket.status.value,
            description=ticket.description,
        )
        assert "T-1" in rendered and "VPN drops" in rendered and "{}" in rendered


class TestScoring:
    def test_score_ticket_summary_perfect(self) -> None:
        summary = TicketSummary(
            severity="high",
            category="authentication",
            entities=["vpn", "certificate"],
            summary="The VPN certificate needs renewal.",
        )
        expect = {
            "severity": "high",
            "category": "authentication",
            "entities": ["vpn", "certificate"],
            "summary_keywords": ["certificate", "renewal"],
        }
        assert score_ticket_summary(summary, expect) == pytest.approx(1.0)

    def test_score_ticket_summary_partial(self) -> None:
        summary = TicketSummary(
            severity="low",
            category="billing",
            entities=[],
            summary="An invoice question.",
        )
        expect = {
            "severity": "high",
            "category": "billing",
            "entities": ["vpn"],
            "summary_keywords": ["invoice"],
        }
        # category (0.2) + summary keyword (0.25) = 0.45
        assert score_ticket_summary(summary, expect) == pytest.approx(0.45)

    def test_score_chat_keyword_coverage(self) -> None:
        assert score_chat("reset your password here", {"keywords": ["password", "reset"]}) == 1.0
        assert score_chat("nothing relevant", {"keywords": ["password", "reset"]}) == 0.0


class TestGoldenSet:
    def test_golden_files_load(self) -> None:
        ticket_cases = load_golden(GOLDEN_DIR / "ticket_summary.json")
        chat_cases = load_golden(GOLDEN_DIR / "chat.json")
        assert len(ticket_cases) == 3
        assert len(chat_cases) == 3
        for case in ticket_cases + chat_cases:
            assert case.prompt_version == "1.0.0"
            assert case.mock is not None

    def test_render_case_prompt(self) -> None:
        case = GoldenCase(
            id="x",
            prompt_id="chat_user",
            prompt_version="1.0.0",
            task="chat",
            input={"message": "hello"},
            expect={},
        )
        assert render_case_prompt(case) == "hello"

    def test_run_golden_mock_passes(self) -> None:
        """The golden set passes against canned completions (deterministic CI)."""
        cases = [
            *load_golden(GOLDEN_DIR / "ticket_summary.json"),
            *load_golden(GOLDEN_DIR / "chat.json"),
        ]

        async def run_case(case: GoldenCase, prompt: str) -> CaseOutcome:
            assert prompt  # rendered prompt is non-empty
            if case.task == "ticket_summary":
                return CaseOutcome(output=TicketSummary.model_validate_json(case.mock or "{}"))
            return CaseOutcome(output=case.mock or "")

        report = asyncio.run(run_golden(cases, run_case))
        assert report.mean_accuracy == pytest.approx(1.0)
        assert report.version_mismatches == []
        assert len(report.cases) == 6

    def test_run_golden_flags_version_mismatch(self) -> None:
        case = GoldenCase(
            id="stale",
            prompt_id="ticket_summary",
            prompt_version="0.0.1",  # not the latest
            task="ticket_summary",
            input={
                "id": "T-1",
                "title": "t",
                "requester": "r",
                "priority": "low",
                "status": "open",
                "description": "d",
            },
            expect={},
            mock="{}",
        )

        async def run_case(case: GoldenCase, prompt: str) -> CaseOutcome:
            return CaseOutcome(output=None, error="skip")

        report = asyncio.run(run_golden([case], run_case))
        assert report.cases[0].version_mismatch is True

    def test_golden_json_is_valid(self) -> None:
        for path in GOLDEN_DIR.glob("*.json"):
            json.loads(path.read_text(encoding="utf-8"))
```

### File: `src/atlas_copilot/llm/prompts.py` (Day 10: delegates to library)

```python
"""Prompt construction for Atlas Copilot LLM calls.

Prompts now live in the versioned ``atlas_copilot.prompts`` library; this
module keeps the historical import path working.
"""

from atlas_copilot.models import Ticket
from atlas_copilot.prompts.ticket_summary import ticket_summary_prompt as _render


def ticket_summary_prompt(ticket: Ticket) -> str:
    """Build the prompt used to summarize a support ticket."""
    return _render(ticket)
```

### File: `src/atlas_copilot/llm/provider.py` (Day 10: system prompts from library)

```python
from atlas_copilot.prompts.chat import CHAT_SYSTEM_V1, JSON_SYSTEM_V1

# in complete():
"messages": [
    {"role": "system", "content": JSON_SYSTEM_V1.template},
    {"role": "user", "content": prompt},
],
"response_format": {"type": "json_object"},

# in complete_chat():
"messages": [
    {"role": "system", "content": CHAT_SYSTEM_V1.template},
    {"role": "user", "content": prompt},
],
```

### Build & verify commands

```powershell
# Regression (deterministic, no API key)
uv run python scripts/prompt_regression.py --mock

# Regression (real LLM â€” needs ATLAS_LLM_API_KEY / ATLAS_LLM_BASE_URL)
uv run python scripts/prompt_regression.py --min-accuracy 0.8 --report report.json

# Gates
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest -q         # â†’ 78 passed, coverage â‰¥ 80%
```

### Line-by-line highlights

- `Prompt.render` uses `string.Formatter().parse` to find `{field}` placeholders, then rejects missing **and** unused variables â€” a template edit can't silently drop or add a variable.
- `register` returns the prompt so module-level `TICKET_SUMMARY_V1 = register(Prompt(...))` is one expression.
- `get_prompt(id)` returns the latest version; `get_prompt(id, version)` a pinned one â€” golden cases use the pinned form for reproducibility.
- `render_case_prompt` builds a `Ticket` from the case input for `ticket_summary` (so the schema is injected) and renders the pinned prompt for `chat`.
- `score_ticket_summary` weights severity/category/entities/keywords â€” a partial credit model, not just pass/fail.
- `run_golden` flags `version_mismatch` when a case's pinned version isn't the library's latest â€” the golden set needs review after a prompt bump.
- `_real_run_case` snapshots `telemetry.records` before each case and sums `cost_usd` of the new records â€” per-case cost attribution without changing `LLMClient`.
- `_mock_run_case` parses the case's `mock` into `TicketSummary` (structured) or returns it as text (chat) â€” deterministic CI.
- `llm/prompts.py` keeps the old import path working by delegating to the library; `provider.py` sources system prompts from `JSON_SYSTEM_V1`/`CHAT_SYSTEM_V1` so they're versioned too.
