# Day 2 — Typed, Testable, Reviewable Python

> **Evolving Project:** Atlas Copilot.
> **Module:** M1 — Python Foundations for AI Engineers.
> **Goal:** Give Atlas Copilot its vocabulary — typed domain models, a custom error hierarchy, a real test suite, and quality gates (mypy + coverage).
> **Prerequisite:** [Day 1 — Reproducible Environments](day-01-reproducible-environments.md)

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

Today Atlas Copilot gets its **vocabulary** — the shared words every future feature will use:

- **Domain models**: `Ticket`, `Document`, `Answer`, `AgentRun` — typed Python objects representing real things.
- **Validation**: rules that make invalid states impossible to construct.
- **Error hierarchy**: custom exceptions so callers can tell recoverable problems from fatal ones.
- **mypy**: a static type checker that catches bugs before the code runs.
- **Coverage gate**: an automated minimum (80%) for how much code your tests exercise.

### Why is this topic important?

On Day 3, the ingestion pipeline will produce thousands of records. On Day 5, an LLM will generate answers. If the data shapes aren't nailed down today, every later day inherits chaos. **Typed models are the contract** between ingestion, API, and agents.

### Where is it used in real-world applications?

- Every backend API validates request/response shapes — pydantic is the industry standard.
- "Fail fast" validation prevents bad data from silently corrupting a database.
- Coverage gates are standard in CI/CD (e.g., Codecov, SonarQube).

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| Python classes & `__init__` | Objects with attributes | Yes — models are classes |
| Type hints (`x: int`) | Labels on variables | Yes — you'll read/write them |
| `pytest` basics | `assert`, `pytest.raises` | Yes — you'll write ~15 tests |
| `uv run` | Running commands in the project env | Yes |
| Enums | Named constants (`OPEN`, `CLOSED`) | Helpful — used in models |

**Quick refresher on type hints:**

```python
def greet(name: str) -> str:
    return f"Hello, {name}"
```

`name: str` says the input must be a string; `-> str` says the function returns a string. Type hints don't enforce anything at runtime by themselves — tools like **mypy** check them statically.

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Explain what a **domain model** is and why it differs from a database table.
2. Write a pydantic `BaseModel` with field constraints (`min_length`, `ge`, `le`).
3. Use `field_validator` and `model_validator` for custom rules.
4. Design an exception hierarchy where callers can distinguish error types.
5. Run `mypy --strict` and fix what it reports.
6. Enforce an 80% coverage gate in pytest.
7. Write tests for both **valid** and **invalid** inputs.

---

## 4. Concept-by-Concept Explanation

### 4.1 What is a domain model?

A **domain model** is a Python class that represents a *concept in the business* — not a database row, not a JSON blob, but the idea itself.

- `Ticket` = "a customer asked for help"
- `Document` = "a knowledge-base article"
- `Answer` = "the copilot's reply with citations"
- `AgentRun` = "one execution of an AI agent"

**Analogy:** If Atlas Copilot were a hospital, domain models are the patient chart — standardized forms that everyone (nurses, doctors, billing) fills in the same way. Without standard forms, chaos.

### 4.2 Why pydantic?

Plain Python classes don't validate anything:

```python
class Ticket:
    def __init__(self, id, title):
        self.id = id
        self.title = title


Ticket(id="", title=None)  # silently accepted — bad!
```

**Pydantic** turns the class into a contract: declare types and constraints, and pydantic validates on construction, raising a clear error for bad input.

### 4.3 Field constraints

Pydantic's `Field()` adds rules:

| Constraint | Meaning | Example |
|---|---|---|
| `min_length=1` | string can't be empty | `id: str = Field(min_length=1)` |
| `max_length=200` | string can't be huge | prevents abuse |
| `ge=0.0, le=1.0` | number in range | `confidence: float` between 0 and 1 |
| `default_factory=...` | computed default | `created_at` = now |

### 4.4 Validators — rules beyond types

Sometimes a field is the right *type* but wrong *value* — e.g., a string of only spaces. `@field_validator` runs custom logic per field; `@model_validator` checks the whole object (e.g., "failed runs must have an error").

### 4.5 Enums — restricting choices

```python
class TicketStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
```

An enum makes invalid states **unrepresentable**: `TicketStatus("bogus")` raises immediately. `StrEnum` means the values are also strings, so they serialize cleanly to JSON.

### 4.6 The error hierarchy

```python
class AtlasError(Exception): ...  # base


class ValidationError(AtlasError, ValueError): ...  # recoverable


class NotFoundError(AtlasError): ...  # recoverable


class InvalidStateTransitionError(AtlasError): ...  # recoverable


class AtlasInternalError(AtlasError): ...  # fatal
```

**Why a hierarchy?** A caller can do:

```python
try:
    ticket.transition_to(TicketStatus.CLOSED)
except InvalidStateTransitionError:
    # user tried an illegal move — show a friendly message
except AtlasError:
    # something else went wrong
```

One `except AtlasError` catches everything; specific subclasses let you handle cases differently. `ValidationError` also inherits `ValueError` so it works with code that already catches `ValueError`.

### 4.7 What is mypy?

**mypy** reads your type hints and checks them *without running the code*. It catches bugs like passing a `str` where an `int` is expected, before runtime.

`strict = true` turns on the maximum level of checking — no shortcuts.

### 4.8 What is coverage?

**Coverage** measures what fraction of your code lines were executed during tests. 80% coverage means tests touched 80% of the lines. It's a *floor*, not a guarantee of correctness — but it catches "completely untested" code.

`--cov-fail-under=80` makes pytest **fail** if coverage drops below 80% — an automated gate.

---

## 5. Syntax and Code Examples

### 5.1 A pydantic model

```python
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class TicketStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class Ticket(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=10_000)
    status: TicketStatus = TicketStatus.OPEN
    requester: str = Field(min_length=1, max_length=200)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("id", "title", "requester")
    @classmethod
    def _reject_blank(cls, value: str) -> str:
        if not value.strip():
            msg = "value must not be blank"
            raise ValueError(msg)
        return value
```

Line by line:

- `class Ticket(BaseModel)` — inherits pydantic's base; gets validation free.
- `id: str = Field(min_length=1, max_length=64)` — must be a string, 1–64 chars.
- `status: TicketStatus = TicketStatus.OPEN` — must be one of the enum values; defaults to OPEN.
- `default_factory=lambda: datetime.now(UTC)` — calls the function each time a new Ticket is created (so each gets its own timestamp).
- `@field_validator("id", "title", "requester")` — runs `_reject_blank` on those three fields after type validation.
- `@classmethod` — the validator is a class method, not an instance method.
- `value.strip()` — removes whitespace; if nothing remains, the string was effectively blank.
- `raise ValueError(msg)` — pydantic catches this and wraps it in its own `ValidationError`.

**Valid:**

```python
t = Ticket(id="T-1", title="Login fails", requester="jane@x.com")
print(t.status)  # open
print(t.created_at)  # 2026-12-01 21:00:00+00:00
```

**Invalid:**

```python
Ticket(id="   ", title="X", requester="r")
# pydantic.ValidationError: value must not be blank
```

### 5.2 A model validator (cross-field rule)

```python
@model_validator(mode="after")
def _check_timestamps(self) -> "AgentRun":
    if (
        self.finished_at is not None
        and self.started_at is not None
        and self.finished_at < self.started_at
    ):
        msg = "finished_at must not be before started_at"
        raise ValueError(msg)
    if self.status == AgentRunStatus.FAILED and not self.error:
        msg = "a failed run must record an error"
        raise ValueError(msg)
    return self
```

`mode="after"` means it runs *after* all fields are validated — so `self` is a complete object. It returns `self` (possibly modified) or raises.

### 5.3 The error hierarchy

```python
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
```

Note `ValidationError(AtlasError, ValueError)` — **multiple inheritance**: it's both an `AtlasError` and a `ValueError`, so `except ValueError` and `except AtlasError` both catch it.

### 5.4 mypy configuration

```toml
[tool.mypy]
python_version = "3.12"
mypy_path = "src"
files = ["src", "tests"]
strict = true
warn_unreachable = true
```

`strict = true` enables: disallow untyped defs, disallow untyped calls, warn on unused ignores, strict optional, etc.

### 5.5 Coverage gate

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q --cov=atlas_copilot --cov-report=term-missing --cov-fail-under=80"
```

Every `pytest` run now measures coverage of `atlas_copilot` and fails below 80%.

---

## 6. Practical Implementation

### Step-by-step: building `atlas_copilot.models`

**Step 1 — Install pydantic**

```powershell
uv add pydantic
uv add --dev mypy pytest-cov
```

**Step 2 — Delete the placeholder `models.py`, create `models/` package**

```
src/atlas_copilot/models/
├── __init__.py      # re-exports everything
├── ticket.py        # Ticket, TicketStatus, TicketPriority
├── document.py      # Document
├── answer.py        # Answer
└── agent_run.py     # AgentRun, AgentRunStatus
```

**Step 3 — Create `errors.py`** at the package root (errors aren't models — they're shared).

**Step 4 — Write each model** with constraints and validators (see §5).

**Step 5 — Write `tests/test_models.py`** — ~16 tests covering:

- Valid construction with defaults
- Blank/empty field rejection
- Enum validation
- `transition_to()` allowed and blocked transitions
- Cross-field rules (failed run needs error; finished ≥ started)
- Confidence range 0–1
- Error hierarchy catchability

**Step 6 — Configure gates** in `pyproject.toml` (§5.4, §5.5).

**Step 7 — Run all gates**

```powershell
uv run ruff check .
uv run ruff format .
uv run mypy
uv run pytest
```

### Common mistakes and solutions

| Mistake | Symptom | Fix |
|---|---|---|
| `Ticket(id="")` accepted | Empty string passes `min_length`? No — it fails. But `"   "` passes | Add `_reject_blank` validator using `.strip()` |
| `datetime.now()` without timezone | Naive datetime comparisons fail later | Use `datetime.now(UTC)` |
| Mutable default `[]` in pydantic | Shared list across instances | Use `Field(default_factory=list)` |
| `except Exception` everywhere | Can't distinguish errors | Catch specific subclasses |
| Tests only cover happy path | Coverage gate fails / bugs ship | Test invalid inputs explicitly |
| mypy errors on `**overrides` | Untyped dict unpacking | Add `# type: ignore[arg-type]` or type the dict |

---

## 7. Real-World Use Cases

- **FastAPI request bodies** are pydantic models — invalid JSON → automatic 422 response.
- **Database ORMs** (SQLAlchemy, Django) use similar validation patterns.
- **LLM structured output** (Day 5) validates model responses against pydantic schemas.
- **Error hierarchies** appear in every large codebase: `requests` has `RequestException` → `ConnectionError`, `Timeout`, etc.
- **Coverage gates** are enforced in CI at companies like Google, Meta, and startups alike.

---

## 8. Hands-on Exercises

### Beginner

1. Construct a `Ticket` with valid data and print all fields.
2. Try `Ticket(id="", title="x", requester="r")` — what error do you get?
3. List the four models and one field each that must never be blank.

### Intermediate

4. Add a `tags: list[str]` field to `Document` with `default_factory=list`. Write a test proving two Documents don't share the same list.
5. Add a `Ticket.priority` validator that rejects `URGENT` tickets with empty descriptions.
6. Make `Answer.citations` require at least one citation when `confidence < 0.5` (use `model_validator`).

### Advanced

7. Add a `Ticket.assign_to(agent: str)` method that raises `InvalidStateTransitionError` if the ticket is CLOSED.
8. Configure mypy `disallow_any_generics` and fix any fallout.
9. Write a test that asserts `ValidationError` is catchable as both `AtlasError` and `ValueError`.
10. Add a `severity` field to `Answer` using a new `Severity` StrEnum, and test invalid values.

---

## 9. Mini Project / Daily Assignment

**Assignment: Atlas Copilot Domain Models**

**Requirements:**

- `atlas_copilot.models` package with `Ticket`, `Document`, `Answer`, `AgentRun`.
- All fields typed; constraints enforced (non-blank strings, ranges, enums).
- Custom error hierarchy in `errors.py` distinguishing recoverable vs fatal.
- `Ticket.transition_to()` guards terminal states.
- `AgentRun` validates timestamp ordering and failed-run errors.
- ~15 unit tests covering valid + invalid cases.
- `mypy` strict passes; coverage ≥ 80%; ruff green.

**Expected input/output:**

```python
Ticket(id="T-1", title="Login fails", requester="jane@x.com")
# → Ticket(status=<TicketStatus.OPEN>, priority=<TicketPriority.MEDIUM>, ...)

Ticket(id="  ", title="x", requester="r")
# → pydantic.ValidationError

ticket.transition_to(TicketStatus.RESOLVED).transition_to(TicketStatus.CLOSED)
# → InvalidStateTransitionError (RESOLVED is terminal)
```

**Acceptance criteria:**

- [ ] All four models importable from `atlas_copilot.models`.
- [ ] Invalid states raise errors, not silent acceptance.
- [ ] `uv run mypy` → `Success: no issues found`.
- [ ] `uv run pytest` → all pass, coverage ≥ 80%.
- [ ] `uv run ruff check .` → clean.

---

## 10. Interview Preparation

**Q1: What is the difference between `dataclass` and pydantic `BaseModel`?**
A: Dataclasses are lightweight but don't validate. Pydantic validates types and constraints at runtime, parses JSON/dicts, and generates JSON schema. Use pydantic when input comes from outside (APIs, files, LLMs).

**Q2: What is `Field(default_factory=list)` and why not `Field(default=[])`?**
A: `default=[]` creates ONE list shared by all instances — mutating it in one object affects all. `default_factory=list` calls `list()` fresh for each instance.

**Q3: Explain `@field_validator` vs `@model_validator`.**
A: `field_validator` checks a single field's value. `model_validator(mode="after")` checks the whole object after all fields are set — for cross-field rules like "finished_at ≥ started_at".

**Q4: Why inherit from both `AtlasError` and `ValueError`?**
A: Multiple inheritance lets the error be caught by generic `except ValueError` handlers AND by domain-specific `except AtlasError` handlers — backward compatible and expressive.

**Q5: What does mypy `strict = true` actually check?**
A: Disallows untyped function defs, untyped calls, implicit Optional, unused ignores, and more. It's the strictest practical setting.

**Q6: Scenario — coverage is 79%. What do you do?**
A: Find uncovered lines (`--cov-report=term-missing`), write tests for meaningful branches (not just to hit lines), or justify excluding dead code. Never lower the gate to pass.

**Q7: Why make invalid states unrepresentable instead of checking at runtime?**
A: If `TicketStatus` is an enum, `TicketStatus("bogus")` fails at construction — the invalid state can never exist in memory, so downstream code doesn't need defensive checks everywhere.

---

## 11. Common Mistakes and Best Practices

**Mistakes:**

- Using `Optional[str]` without a default — mypy strict flags it; always give `= None`.
- Validating in `__init__` manually instead of pydantic — reinventing the wheel.
- Catching `Exception` instead of specific errors — hides bugs.
- Writing tests that only check happy paths — invalid inputs are where bugs live.
- Letting coverage gate drop "just this once" — gates only work if never bypassed.

**Best practices:**

- Validate at the boundary (API input, file input, LLM output) — trust internal code.
- Keep models immutable where possible (`model_config = ConfigDict(frozen=True)`).
- Name validators descriptively: `_reject_blank`, `_check_timestamps`.
- One model per file; `__init__.py` re-exports for clean imports.
- Run all four gates before committing: ruff check, ruff format, mypy, pytest.

---

## 12. Daily Revision

**Key takeaways:**

- Domain models = the shared vocabulary; pydantic makes them self-validating.
- Enums make invalid states unrepresentable.
- `field_validator` for single fields; `model_validator` for cross-field rules.
- Error hierarchy: `AtlasError` base → specific recoverable/fatal subclasses.
- mypy strict catches type bugs statically; coverage gate catches untested code.
- Test both valid AND invalid inputs — invalid paths are where bugs hide.

**One-line summary:** *Day 2 is about contracts — typed models and clear errors mean every later day can trust the data it receives.*

---

## 13. Self-Assessment

### MCQs

1. What does `Field(min_length=1)` enforce?
   - a) Type is int  b) String has ≥1 char  c) List has ≥1 item  d) Value is truthy

2. `default_factory=list` is used instead of `default=[]` because:
   - a) It's faster  b) `[]` is shared across instances  c) Pydantic requires it  d) It's more readable

3. `@model_validator(mode="after")` runs:
   - a) Before field validation  b) After all fields validated  c) On every attribute access  d) Only on serialization

4. `class ValidationError(AtlasError, ValueError)` means:
   - a) It can't be caught  b) It's catchable as both AtlasError and ValueError  c) It's a syntax error  d) It inherits twice

5. `--cov-fail-under=80` does what?
   - a) Fails tests if coverage < 80%  b) Skips tests below 80%  c) Prints coverage  d) Installs coverage

### Conceptual questions

6. Why is `TicketStatus` an enum instead of a plain string field?
7. Explain the difference between recoverable and fatal errors in the hierarchy. Give an example of each.
8. What does mypy check that ruff doesn't?

### Coding questions

9. Write a `Document` model with `id`, `title`, `content` — all required non-blank strings.
10. Add a validator to `Answer` that rejects empty `text`.
11. Write a test asserting `InvalidStateTransitionError` is raised when transitioning a CLOSED ticket.

### Practical problem-solving

12. Coverage reports 78% and CI fails. Your new code is fully tested. What could cause this?
13. A teammate writes `Ticket(id=123, title="x", requester="r")` — what happens and why?

### Answer Key

1. **b** — min_length applies to string length.
2. **b** — mutable defaults are shared; factory creates fresh instances.
3. **b** — "after" mode runs post field-validation.
4. **b** — multiple inheritance allows both catch types.
5. **a** — pytest fails if coverage drops below threshold.
6. Enum restricts values to a fixed set — invalid statuses can't be constructed, catching typos at creation time.
7. Recoverable (ValidationError, NotFoundError) = caller can fix input/retry. Fatal (AtlasInternalError) = unexpected, should propagate. Example: bad ticket ID → NotFoundError (recoverable); database connection lost → AtlasInternalError (fatal).
8. mypy checks type correctness statically (wrong types passed, missing returns); ruff checks style and bug patterns.
9. ```python
   class Document(BaseModel):
       id: str = Field(min_length=1)
       title: str = Field(min_length=1)
       content: str = Field(min_length=1)
   ```
10. ```python
    @field_validator("text")
    @classmethod
    def _reject_blank(cls, v: str) -> str:
        if not v.strip(): raise ValueError("text must not be blank")
        return v
    ```
11. ```python
    t = Ticket(...).transition_to(TicketStatus.CLOSED)
    with pytest.raises(InvalidStateTransitionError):
        t.transition_to(TicketStatus.OPEN)
    ```
12. Existing code lost coverage (refactored/deleted tests), or new untested branches were added elsewhere. Check `--cov-report=term-missing` for uncovered lines.
13. Pydantic raises `ValidationError` — `id` must be `str`, `123` is `int`. Pydantic may coerce in non-strict mode, but `min_length` on int fails or coerces to "123" depending on config; either way it's caught at construction.

---

## 14. End-of-Day Completion Checklist

- [ ] I can explain domain models vs database tables.
- [ ] I wrote all four models with constraints and validators.
- [ ] I designed and used the error hierarchy in `transition_to`.
- [ ] `uv run mypy` passes with strict mode.
- [ ] `uv run pytest` passes with ≥80% coverage.
- [ ] I completed Beginner + Intermediate exercises.
- [ ] I scored ≥9/13 on self-assessment.
- [ ] **Topics needing more practice:** `model_validator` edge cases, mypy strict flags, coverage branch vs line.

---

*Next: [Day 3 — The Ingestion Pipeline](day-03-ingestion-pipeline.md) — loading Markdown, CSV, and REST sources into one clean corpus.*

---

## 15. Machine-Independent Development & Reproducibility

> Goal: recreate Day 2 on any fresh machine. Day 2 adds `pydantic`, `mypy`, `pytest-cov` on top of the Day 1 base — all installed via `uv`, so the same `uv sync` flow works everywhere.

### A. Environment Setup from Scratch

**Required software** (same base as Day 1 + nothing extra — deps come via uv):

| Tool | Version | Install |
|---|---|---|
| uv | latest | https://docs.astral.sh/uv/getting-started/installation/ |
| Git | 2.x | https://git-scm.com/downloads |
| Python 3.12 | auto-provisioned by uv | not needed manually |

**OS support:** Windows 10/11, macOS 12+, Linux (Ubuntu/Debian/Fedora).

**Install uv:** Windows `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`; mac/Linux `curl -LsSf https://astral.sh/uv/install.sh | sh`.

**PATH:** Windows adds `C:\Users\<you>\.local\bin`; mac/Linux adds `~/.local/bin`. Restart terminal if `uv` isn't found.

**Verify:** `uv --version`, `git --version`. Python is fetched automatically by `uv sync` — do NOT install Python manually unless you want to.

**Troubleshooting:** `uv: command not found` → restart terminal / fix PATH. `git clone` auth fails → sign in via Git Credential Manager popup.

### B. Project Creation from Scratch

Start from the Day 1 scaffold (or clone the repo). Day 2 adds:

```
src/atlas_copilot/
├── errors.py              # NEW — error hierarchy
└── models/                # NEW package (replaces models.py)
    ├── __init__.py        # re-exports
    ├── ticket.py          # Ticket, TicketStatus, TicketPriority
    ├── document.py        # Document
    ├── answer.py          # Answer
    └── agent_run.py       # AgentRun, AgentRunStatus
tests/
└── test_models.py         # NEW — ~16 tests
```

Delete `src/atlas_copilot/models.py` (the Day 1 placeholder) before creating `models/` — a file and folder can't share the name.

**File responsibilities:** `errors.py` = exception hierarchy; each `models/*.py` = one domain model; `models/__init__.py` = clean re-exports; `test_models.py` = valid+invalid case tests.

### C. Step-by-Step Development Instructions

1. Open terminal at project root (clone repo first if new machine: `git clone <url> && cd atlas_copilot-project`).
2. `uv add pydantic` — adds runtime dep.
3. `uv add --dev mypy pytest-cov` — adds dev deps.
4. Delete `src/atlas_copilot/models.py`; create `src/atlas_copilot/models/` folder.
5. Create `errors.py`, `models/__init__.py`, `models/ticket.py`, `models/document.py`, `models/answer.py`, `models/agent_run.py` — contents in §5.
6. Create `tests/test_models.py` — contents in §5/§6.
7. Add `[tool.mypy]` and coverage `addopts` to `pyproject.toml` (§5.4–5.5).
8. `uv sync` — installs new deps.
9. `uv run ruff check . && uv run ruff format .` → clean.
10. `uv run mypy` → `Success: no issues found`.
11. `uv run pytest` → all pass, coverage ≥ 80%.
12. `git add -A && git commit -m "Day 2: domain models" && git push`.

### D. IDE and Terminal Instructions

**Terminal:** all `uv`/`git` commands run from project root in PowerShell/Terminal.

**VS Code/Windsurf:** interpreter = `.venv/Scripts/python.exe` (Win) or `.venv/bin/python` (mac/Linux) — set via `Python: Select Interpreter` or committed `.vscode/settings.json`. mypy errors appear inline if the **mypy** extension is installed; pytest tests appear in the Testing panel.

**File types:** `.py` = code; `pyproject.toml` = config; test files = `test_*.py`.

### E. Dependencies and Version Management

- **New deps Day 2**: `pydantic` (runtime), `mypy` + `pytest-cov` (dev) — all via `uv add`, recorded in `pyproject.toml` + `uv.lock`.
- **Install from scratch**: `uv sync` — no global installs.
- **Versions**: Python 3.12 (`.python-version`); mypy strict mode configured in `pyproject.toml`.
- **Never** `pip install` globally — always `uv add` inside the project.

### F. Testing and Verification

```powershell
uv run pytest          # expect: 18+ passed, coverage ≥ 80%
uv run mypy            # expect: Success: no issues found
uv run ruff check .    # expect: All checks passed!
```

**Debug failures:**

- `pydantic.ValidationError` in tests → check field constraints (`min_length`, enums).
- mypy `no-untyped-def` → add `-> None` / type annotations to test functions.
- Coverage < 80% → run `uv run pytest --cov-report=term-missing` to see uncovered lines.
- `ModuleNotFoundError: atlas_copilot.models` → old `models.py` still exists alongside `models/` — delete the `.py` file.

### G. Machine-to-Machine Migration

Same as Day 1 — clone repo, `uv sync` (installs pydantic/mypy/pytest-cov automatically from `uv.lock`), run gates. No extra steps; all deps are declared.

### H. Git and Project Management

```powershell
git add -A
git commit -m "Day 2: typed domain models, error hierarchy, mypy, coverage gate"
git push
```

Ensure `uv.lock` is committed (it changed when deps were added). `.gitignore` already covers `.venv`, caches, `.mypy_cache`, `.coverage`.

### I. Final Reproducibility Checklist

- [ ] uv + Git installed from scratch on the new machine.
- [ ] `git clone` + `uv sync` reproduces the full environment (pydantic, mypy, pytest-cov included).
- [ ] `models/` package and `errors.py` created per §B structure.
- [ ] `uv run mypy` passes strict; `uv run pytest` passes with ≥80% coverage.
- [ ] No `.venv`/caches/`.env` transferred — all regenerated locally.
- [ ] Another beginner can recreate models + tests from §5/§6 code alone.
- [ ] Commit includes updated `pyproject.toml` + `uv.lock`.

---

## 16. Complete Source Code Listing

> Every file Day 2 adds or changes, verbatim. Start from the Day 1 project.

### Step 0: dependencies

```powershell
uv add pydantic
uv add --dev mypy pytest-cov
```

### File: `pyproject.toml` (updated — Day 2 state)

Only these sections change vs Day 1:

```toml
[project]
# ... name/version/description unchanged ...
dependencies = [
    "pydantic>=2.14.4",
]

[dependency-groups]
dev = [
    "mypy>=1.13",
    "pytest>=8.0",
    "pytest-cov>=6.0",
    "ruff>=0.6",
]

# ... build-system / hatch / ruff sections unchanged ...

[tool.mypy]
python_version = "3.12"
mypy_path = "src"
files = ["src", "tests"]
strict = true
warn_unreachable = true

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q --cov=atlas_copilot --cov-report=term-missing --cov-fail-under=80"
```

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
```

### File: `src/atlas_copilot/models/__init__.py`

```python
"""Typed domain models for Atlas Copilot."""

from atlas_copilot.models.agent_run import AgentRun, AgentRunStatus
from atlas_copilot.models.answer import Answer
from atlas_copilot.models.document import Document
from atlas_copilot.models.ticket import Ticket, TicketPriority, TicketStatus

__all__ = [
    "AgentRun",
    "AgentRunStatus",
    "Answer",
    "Document",
    "Ticket",
    "TicketPriority",
    "TicketStatus",
]
```

> Day 3 adds `Corpus` to this file.

### File: `src/atlas_copilot/models/ticket.py`

```python
"""Support ticket domain model."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from atlas_copilot.errors import InvalidStateTransitionError


class TicketStatus(StrEnum):
    """Lifecycle states for a support ticket."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(StrEnum):
    """Relative urgency of a support ticket."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


_TERMINAL_STATES = {TicketStatus.RESOLVED, TicketStatus.CLOSED}


class Ticket(BaseModel):
    """A customer support ticket."""

    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=10_000)
    status: TicketStatus = TicketStatus.OPEN
    priority: TicketPriority = TicketPriority.MEDIUM
    requester: str = Field(min_length=1, max_length=200)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("id", "title", "requester")
    @classmethod
    def _reject_blank(cls, value: str) -> str:
        if not value.strip():
            msg = "value must not be blank"
            raise ValueError(msg)
        return value

    @property
    def is_terminal(self) -> bool:
        """Whether the ticket can no longer change state."""
        return self.status in _TERMINAL_STATES

    def transition_to(self, new_status: TicketStatus) -> "Ticket":
        """Return a copy of the ticket in ``new_status``.

        Raises:
            InvalidStateTransitionError: If the ticket is already in a
                terminal state.
        """
        if self.is_terminal:
            msg = f"cannot transition ticket {self.id!r} from {self.status!r}"
            raise InvalidStateTransitionError(msg)
        return self.model_copy(update={"status": new_status})
```

### File: `src/atlas_copilot/models/document.py`

```python
"""Knowledge document domain model."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field, field_validator


class Document(BaseModel):
    """A knowledge-base document that answers can cite."""

    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=300)
    source_uri: str = Field(min_length=1, max_length=2000)
    content: str = Field(min_length=1)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("id", "title", "source_uri", "content")
    @classmethod
    def _reject_blank(cls, value: str) -> str:
        if not value.strip():
            msg = "value must not be blank"
            raise ValueError(msg)
        return value
```

### File: `src/atlas_copilot/models/answer.py`

```python
"""Generated answer domain model."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field, field_validator


class Answer(BaseModel):
    """A generated answer to a support question, with citations."""

    id: str = Field(min_length=1, max_length=64)
    ticket_id: str = Field(min_length=1, max_length=64)
    question: str = Field(min_length=1, max_length=10_000)
    text: str = Field(min_length=1)
    citations: list[str] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("id", "ticket_id", "question", "text")
    @classmethod
    def _reject_blank(cls, value: str) -> str:
        if not value.strip():
            msg = "value must not be blank"
            raise ValueError(msg)
        return value
```

### File: `src/atlas_copilot/models/agent_run.py`

```python
"""Agent run domain model."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator, model_validator


class AgentRunStatus(StrEnum):
    """Lifecycle states for an agent run."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AgentRun(BaseModel):
    """A single execution of an agent."""

    id: str = Field(min_length=1, max_length=64)
    agent_name: str = Field(min_length=1, max_length=100)
    status: AgentRunStatus = AgentRunStatus.PENDING
    input_summary: str = Field(default="", max_length=2000)
    output_summary: str = Field(default="", max_length=2000)
    error: str | None = Field(default=None, max_length=2000)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("id", "agent_name")
    @classmethod
    def _reject_blank(cls, value: str) -> str:
        if not value.strip():
            msg = "value must not be blank"
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def _check_timestamps(self) -> "AgentRun":
        if (
            self.finished_at is not None
            and self.started_at is not None
            and self.finished_at < self.started_at
        ):
            msg = "finished_at must not be before started_at"
            raise ValueError(msg)
        if self.status == AgentRunStatus.FAILED and not self.error:
            msg = "a failed run must record an error"
            raise ValueError(msg)
        return self
```

### File: `tests/test_models.py`

```python
"""Tests for Atlas Copilot domain models and error hierarchy."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError as PydanticValidationError

from atlas_copilot.errors import (
    AtlasError,
    AtlasInternalError,
    InvalidStateTransitionError,
    NotFoundError,
    ValidationError,
)
from atlas_copilot.models import (
    AgentRun,
    AgentRunStatus,
    Answer,
    Document,
    Ticket,
    TicketPriority,
    TicketStatus,
)


def make_ticket(**overrides: object) -> Ticket:
    defaults: dict[str, object] = {
        "id": "T-1",
        "title": "Login fails",
        "requester": "jane@example.com",
    }
    return Ticket(**(defaults | overrides))  # type: ignore[arg-type]


# --- Ticket ---


def test_ticket_valid_defaults() -> None:
    ticket = make_ticket()
    assert ticket.status == TicketStatus.OPEN
    assert ticket.priority == TicketPriority.MEDIUM
    assert ticket.created_at.tzinfo is not None


def test_ticket_rejects_blank_id() -> None:
    with pytest.raises(PydanticValidationError):
        make_ticket(id="   ")


def test_ticket_rejects_empty_title() -> None:
    with pytest.raises(PydanticValidationError):
        make_ticket(title="")


def test_ticket_transition_open_to_in_progress() -> None:
    ticket = make_ticket().transition_to(TicketStatus.IN_PROGRESS)
    assert ticket.status == TicketStatus.IN_PROGRESS


def test_ticket_terminal_state_blocks_transition() -> None:
    ticket = make_ticket().transition_to(TicketStatus.RESOLVED)
    assert ticket.is_terminal
    with pytest.raises(InvalidStateTransitionError):
        ticket.transition_to(TicketStatus.CLOSED)


def test_ticket_invalid_status_rejected() -> None:
    with pytest.raises(PydanticValidationError):
        make_ticket(status="bogus")


# --- Document ---


def test_document_valid() -> None:
    doc = Document(
        id="D-1",
        title="VPN setup",
        source_uri="https://kb.example.com/vpn",
        content="Step 1: ...",
    )
    assert doc.id == "D-1"


def test_document_rejects_blank_content() -> None:
    with pytest.raises(PydanticValidationError):
        Document(id="D-1", title="T", source_uri="https://x", content="  ")


# --- Answer ---


def test_answer_valid_with_citations() -> None:
    answer = Answer(
        id="A-1",
        ticket_id="T-1",
        question="How do I reset my password?",
        text="Use the self-service portal.",
        citations=["D-1", "D-2"],
        confidence=0.9,
    )
    assert answer.citations == ["D-1", "D-2"]


def test_answer_rejects_confidence_out_of_range() -> None:
    with pytest.raises(PydanticValidationError):
        Answer(
            id="A-1",
            ticket_id="T-1",
            question="q",
            text="a",
            confidence=1.5,
        )


def test_answer_defaults() -> None:
    answer = Answer(id="A-1", ticket_id="T-1", question="q", text="a")
    assert answer.citations == []
    assert answer.confidence == 1.0


# --- AgentRun ---


def test_agent_run_valid_succeeded() -> None:
    start = datetime.now(UTC)
    run = AgentRun(
        id="R-1",
        agent_name="triage",
        status=AgentRunStatus.SUCCEEDED,
        started_at=start,
        finished_at=start + timedelta(seconds=5),
    )
    assert run.status == AgentRunStatus.SUCCEEDED


def test_agent_run_failed_requires_error() -> None:
    with pytest.raises(PydanticValidationError):
        AgentRun(
            id="R-1",
            agent_name="triage",
            status=AgentRunStatus.FAILED,
        )


def test_agent_run_rejects_finished_before_started() -> None:
    start = datetime.now(UTC)
    with pytest.raises(PydanticValidationError):
        AgentRun(
            id="R-1",
            agent_name="triage",
            started_at=start,
            finished_at=start - timedelta(seconds=1),
        )


# --- Error hierarchy ---


def test_error_hierarchy_is_catchable_as_atlas_error() -> None:
    for exc in (
        ValidationError("bad input"),
        NotFoundError("missing"),
        InvalidStateTransitionError("nope"),
        AtlasInternalError("boom"),
    ):
        assert isinstance(exc, AtlasError)
        assert isinstance(exc, Exception)


def test_validation_error_is_value_error() -> None:
    assert isinstance(ValidationError("x"), ValueError)
```

### Build & verify commands

```powershell
uv sync
uv run ruff check . && uv run ruff format .
uv run mypy          # → Success: no issues found
uv run pytest        # → 18 passed, coverage ≥ 80%
```

### Line-by-line highlights

- `Field(min_length=1, max_length=64)` — pydantic constraint: string length bounds, checked at construction.
- `default_factory=lambda: datetime.now(UTC)` — fresh timestamp per instance (never a shared mutable default).
- `@field_validator("id", "title", "requester")` — runs `_reject_blank` on those fields after type checks; `value.strip()` catches whitespace-only strings.
- `StrEnum` — enum whose values are strings; `TicketStatus("open")` works and serializes to JSON cleanly.
- `model_copy(update={"status": new_status})` — returns a modified copy (pydantic models are mutable but this keeps transitions explicit).
- `@model_validator(mode="after")` — runs after all fields validate; `self` is a complete object; must `return self`.
- `ValidationError(AtlasError, ValueError)` — multiple inheritance: catchable as both domain error and builtin `ValueError`.
