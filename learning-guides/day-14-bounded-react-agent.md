# Day 14 — Agents and Tool Use: Bounded ReAct

> **Evolving Project:** Atlas Copilot.
> **Module:** M3 — LLM Engineering.
> **Goal:** Build a hand-written, bounded ReAct agent with three tools (knowledge search, ticket lookup, calculator), a step budget, termination rules, a cost guard, and a full decision log — streamed live into the React client.
> **Prerequisites:** [Day 13 — LangChain Core and Orchestration Primitives](day-13-lcel-memory-tracing.md)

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

- **ReAct** — reason → act → observe, written by hand.
- **Tool design** — named tools with JSON-schema parameters.
- **Safe calculator** — AST-whitelisted arithmetic, no `eval`.
- **Bounds** — step budget, cost guard, termination reasons.
- **Decision log** — every step recorded and streamed.
- **Live trace UI** — the reasoning trace rendered in React.

### Why is this topic important?

Agents are where LLMs start acting, not just answering. A bounded, observable loop is the difference between a demo and something you can ship — you must see every step, cap the cost, and stop cleanly.

### Where is it used in real-world applications?

- Support copilots that look up tickets and knowledge before answering.
- Any LLM feature that needs multi-step tool use with auditability.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| RAG pipeline (Day 11–13) | `knowledge_search` tool source | Yes |
| LLM client + telemetry (Day 5) | cost guard source | Yes |
| SSE streaming (Day 8, 13) | live trace delivery | Yes |
| ReAct pattern | reason → act → observe | Yes |
| AST parsing | safe calculator | Yes |

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Write a ReAct loop with explicit reason/act/observe steps.
2. Design tools with names, descriptions, and JSON-schema parameters.
3. Implement a safe calculator without `eval`.
4. Enforce a step budget and a cost guard.
5. Record and stream a full decision log.
6. Render the reasoning trace live in React.

---

## 4. Concept-by-Concept Explanation

### 4.1 ReAct

Each turn the LLM emits `Thought / Action / Action Input` or `Final Answer`. The loop parses the action, executes the tool, appends the observation, and repeats — until a final answer, the step budget, or the cost guard stops it.

### 4.2 Tools

A `Tool` is a name + description + JSON-schema parameters + async function. The system prompt advertises them; the loop dispatches by name. Tools never raise — errors become observations so the agent can recover.

### 4.3 Safe calculator

`ast.parse` + a whitelist of `BinOp`/`UnaryOp`/`Constant` nodes. No `eval`, no attribute access, exponent capped — `__import__('os')` and `open('x')` are rejected.

### 4.4 Bounds

- **Step budget** — `max_steps` (default 6, max 20) caps LLM calls.
- **Cost guard** — before each LLM call, if telemetry spend since run start ≥ `max_cost_usd`, terminate with `cost_cap`.
- **Termination reasons** — `final_answer`, `max_steps`, `cost_cap`, `llm_error`.

### 4.5 Decision log

Every step is an `AgentStep` (thought, action, input, observation, error). The log is returned by `/agent`, streamed as `step` events by `/agent/stream`, and rendered live by `AgentPanel`.

### 4.6 Live trace UI

`useAgent` accumulates `step` events per run; `AgentPanel` renders each step's thought/action/observation, then the answer with termination reason, LLM calls, and cost.

---

## 5. Syntax and Code Examples

### 5.1 The loop

```python
for step_no in range(1, self._max_steps + 1):
    if self._max_cost_usd is not None and self._total_cost() - cost_before >= self._max_cost_usd:
        yield self._done("...cost budget...", steps, "cost_cap", llm_calls, cost_before)
        return
    raw = await self._llm.complete_text(self._build_prompt(question, observations))
    llm_calls += 1
    final = _FINAL_RE.search(raw)
    if final:
        yield self._done(final.group(1).strip(), steps, "final_answer", llm_calls, cost_before)
        return
    action_match = _ACTION_RE.search(raw)
    # ... parse, execute tool, append observation, yield step event ...
yield self._done("...maximum number of steps...", steps, "max_steps", llm_calls, cost_before)
```

### 5.2 Safe calculator

```python
def _safe_eval(expression: str) -> float:
    tree = ast.parse(expression, mode="eval")
    return float(_eval_node(tree.body))


# _eval_node only accepts Constant numbers, whitelisted BinOp/UnaryOp,
# and caps ** at _MAX_POW — everything else raises ValueError.
```

### 5.3 SSE step events

```python
if event["type"] == "step":
    yield _sse("step", event["data"])
elif event["type"] == "done":
    yield _sse("done", _agent_response(event["result"]).model_dump())
```

---

## 6. Practical Implementation

### Project structure (additions)

```
src/atlas_copilot/agent/
├── __init__.py        # exports
├── models.py          # AgentStep, AgentResult
├── react.py           # ReActAgent loop
└── tools.py           # AgentTools + safe calculator
tests/test_agent.py    # tools, loop, bounds, endpoints
web/src/hooks/useAgent.ts
web/src/components/AgentPanel.tsx
web/src/pages/AgentPage.tsx
```

Modified: `api.py` (`/agent`, `/agent/stream`, `AgentTools` state), `App.tsx` (lazy `/agent` route), `Layout.tsx` (Agent nav), `stream.ts` (`streamAgent`).

### Build & verify commands

```powershell
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
cd web; npm.cmd run check; npm.cmd run test:coverage
```

---

## 7. Real-World Use Cases

- **Support copilots** — look up tickets + knowledge, then answer with citations.
- **Auditable automation** — every step logged; cost and step budgets enforced.
- **Tool ecosystems** — add tools (HTTP APIs, databases) behind the same `Tool` interface.

---

## 8. Hands-on Exercises

1. **Add a tool** — a `ticket_create` tool that files a ticket from the conversation.
2. **Tune budgets** — try `max_steps=3` vs `10` on a multi-hop question.
3. **Cost guard** — set `max_cost_usd` and watch `cost_cap` terminate mid-run.
4. **Retry on tool error** — make the prompt instruct the model to retry once.
5. **Parallel tools** — run two independent tool calls per turn.
6. **Trace replay** — persist decision logs and replay them offline.

---

## 9. Mini Project / Daily Assignment

**Deliverable:** the bounded ReAct agent as implemented in §16 — `agent/` package, `/agent` + `/agent/stream`, `AgentPanel` + `useAgent`, and `tests/test_agent.py`.

**Acceptance criteria:**

- `agent/react.py` loop with Thought/Action/Final Answer parsing.
- `agent/tools.py` with 3 tools + safe calculator.
- Step budget + cost guard + termination reasons.
- Decision log returned and streamed.
- `/agent` + `/agent/stream` endpoints.
- `/agent` page with live trace.
- Python + web gates green; docs updated.

---

## 10. Interview Preparation

**Q: What is ReAct?**
A: Reason → Act → Observe: the LLM thinks, calls a tool, reads the result, and repeats until it can answer.

**Q: Why bound an agent?**
A: Unbounded loops burn cost and can loop forever; a step budget + cost guard + termination rules make it shippable.

**Q: How do you make a calculator safe?**
A: Parse with `ast` and whitelist node types — never `eval`.

**Q: What is a decision log?**
A: The full record of every thought/action/observation — essential for debugging and audit.

**Q: How do you stream an agent's trace?**
A: SSE `step` events as each observation completes, then a `done` event with the answer + log.

---

## 11. Common Mistakes and Best Practices

| Mistake | Why it hurts | Fix |
|---|---|---|
| `eval` for calculator | Arbitrary code execution | AST whitelist |
| No step budget | Infinite loops, runaway cost | `max_steps` |
| No cost guard | Silent overspend | telemetry-based `max_cost_usd` |
| Tools raise exceptions | Agent crashes | Return errors as observations |
| No decision log | Undebuggable | Record every step |
| Unbounded memory | Prompt grows forever | Cap observations per run |

**Best practices:**

- Write the loop by hand first; adopt a framework only when you need its features.
- Bound everything: steps, cost, observation size.
- Stream the trace — observability is a feature, not a luxury.
- Test termination paths, not just the happy path.

---

## 12. Daily Revision

- [ ] I can explain ReAct and write the loop.
- [ ] I can explain tool design (name/description/parameters).
- [ ] I can explain the safe calculator.
- [ ] I can explain step budget + cost guard + termination reasons.
- [ ] I can explain the decision log and live trace.
- [ ] All gates green; 120 py + 60 web tests.

---

## 13. Self-Assessment

| Question | Confidence (1–5) |
|---|---|
| ReAct loop | |
| Tool design | |
| Safe calculator | |
| Bounds (steps/cost) | |
| Decision log | |
| Live trace UI | |

**If any score is ≤ 3:** re-read §4, redo the matching exercise in §8.

---

## 14. End-of-Day Completion Checklist

- [ ] `agent/models.py`, `agent/tools.py`, `agent/react.py`.
- [ ] `/agent` + `/agent/stream` endpoints.
- [ ] `useAgent` + `AgentPanel` + `AgentPage` + route + nav.
- [ ] `tests/test_agent.py` (tools, loop, bounds, endpoints).
- [ ] Python + web gates green.
- [ ] `README.md` updated; this guide's §16 matches the code.
- [ ] Assignment zip created; changes committed and pushed.

---

## 15. Machine-Independent Development & Reproducibility

- **No real LLM in tests** — `FakeProvider` scripts the ReAct outputs.
- **Hash embeddings** keep `knowledge_search` deterministic.
- **Cost guard** reads telemetry, which `FakeProvider` populates deterministically.
- **Calculator** is pure Python — no external deps.

**New-machine setup:** `uv sync` + `npm install`; nothing else.

---

## 16. Complete Source Code Listing

### File: `src/atlas_copilot/agent/models.py`

```python
"""Data models for the ReAct agent's decision log and result."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class AgentStep:
    """One reason → act → observe cycle, recorded for diagnosis."""

    step: int
    thought: str
    action: str
    action_input: str
    observation: str
    error: str | None = None


@dataclass(frozen=True)
class AgentResult:
    """The agent's final answer plus its full decision log."""

    answer: str
    steps: list[AgentStep] = field(default_factory=list)
    terminated_reason: str = "final_answer"
    llm_calls: int = 0
    total_cost_usd: float = 0.0
```

### File: `src/atlas_copilot/agent/tools.py`

```python
"""The three tools available to Atlas Agent v1 (Day 14).

Each tool is a plain async function with a name, description, and JSON-schema
parameters so the ReAct prompt can advertise them. Tools never raise — errors
are returned as observations so the agent can recover or terminate.
"""

import ast
import asyncio
import operator
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any

from atlas_copilot.models import Corpus
from atlas_copilot.rag.store import VectorStore


@dataclass(frozen=True)
class Tool:
    """A named tool the agent can call."""

    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable[[dict[str, Any]], Coroutine[Any, Any, str]]


class AgentTools:
    """Knowledge search, ticket lookup, and a safe calculator."""

    def __init__(self, store: VectorStore, corpus: Corpus) -> None:
        self._store = store
        self._corpus = corpus
        self._tools: dict[str, Tool] = {
            "knowledge_search": Tool(
                name="knowledge_search",
                description="Search the knowledge base for relevant document passages.",
                parameters={
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
                func=self._knowledge_search,
            ),
            "ticket_lookup": Tool(
                name="ticket_lookup",
                description="Look up a support ticket by its ID.",
                parameters={
                    "type": "object",
                    "properties": {"ticket_id": {"type": "string"}},
                    "required": ["ticket_id"],
                },
                func=self._ticket_lookup,
            ),
            "calculator": Tool(
                name="calculator",
                description="Evaluate an arithmetic expression (e.g. '12 * 3 + 5').",
                parameters={
                    "type": "object",
                    "properties": {"expression": {"type": "string"}},
                    "required": ["expression"],
                },
                func=self._calculator,
            ),
        }

    def get(self, name: str) -> Tool | None:
        """Return a tool by name, or None."""
        return self._tools.get(name)

    def list_tools(self) -> list[Tool]:
        """All available tools."""
        return list(self._tools.values())

    def describe(self) -> str:
        """Prompt-ready tool descriptions."""
        lines = []
        for tool in self._tools.values():
            lines.append(f"- {tool.name}: {tool.description}")
        return "\n".join(lines)

    # -- tool implementations ----------------------------------------------

    async def _knowledge_search(self, args: dict[str, Any]) -> str:
        query = str(args.get("query", "")).strip()
        if not query:
            return "Error: empty query."
        results = await asyncio.to_thread(self._store.search, query, k=3)
        if not results:
            return "No relevant passages found."
        return "\n\n".join(
            f"[{r.document_id}] {r.document_title}: {r.text.strip()}" for r in results
        )

    async def _ticket_lookup(self, args: dict[str, Any]) -> str:
        ticket_id = str(args.get("ticket_id", "")).strip()
        ticket = next((t for t in self._corpus.tickets if t.id == ticket_id), None)
        if ticket is None:
            return f"Error: ticket {ticket_id!r} not found."
        return (
            f"Ticket {ticket.id}: {ticket.title}\n"
            f"Status: {ticket.status.value}\n"
            f"Priority: {ticket.priority.value}\n"
            f"Requester: {ticket.requester}\n"
            f"Description: {ticket.description}"
        )

    async def _calculator(self, args: dict[str, Any]) -> str:
        expression = str(args.get("expression", "")).strip()
        try:
            value = _safe_eval(expression)
        except (ValueError, ZeroDivisionError, SyntaxError) as exc:
            return f"Error: {exc}"
        return str(value)


# -- safe arithmetic evaluator ---------------------------------------------

_BIN_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_MAX_POW = 1000


def _safe_eval(expression: str) -> float:
    """Evaluate a numeric expression with only + - * / % ** and parentheses."""
    tree = ast.parse(expression, mode="eval")
    return float(_eval_node(tree.body))


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_POW:
            raise ValueError("exponent too large")
        return float(_BIN_OPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return float(_UNARY_OPS[type(node.op)](_eval_node(node.operand)))
    raise ValueError(f"unsupported expression element: {type(node).__name__}")
```

### File: `src/atlas_copilot/agent/react.py`

```python
"""Hand-written ReAct reason → act → observe loop (Day 14).

No framework: the loop is explicit so every failure mode is visible and
guarded — a step budget, termination rules, a cost guard, and a full decision
log. The LLM is asked for a structured block each turn:

    Thought: <reasoning>
    Action: <tool_name>
    Action Input: <json-or-text>

or, when done:

    Thought: <reasoning>
    Final Answer: <answer>
"""

import json
import re
from collections.abc import AsyncIterator
from typing import Any

from atlas_copilot.agent.models import AgentResult, AgentStep
from atlas_copilot.agent.tools import AgentTools
from atlas_copilot.ingest.settings import Settings
from atlas_copilot.llm import LLMClient
from atlas_copilot.llm.telemetry import TelemetryStore

_ACTION_RE = re.compile(r"Action:\s*([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE)
_ACTION_INPUT_RE = re.compile(r"Action Input:\s*(.+)", re.IGNORECASE | re.DOTALL)
_FINAL_RE = re.compile(r"Final Answer:\s*(.+)", re.IGNORECASE | re.DOTALL)
_THOUGHT_RE = re.compile(
    r"Thought:\s*(.+?)(?=\n\s*(?:Action|Final Answer)\s*:|\Z)", re.IGNORECASE | re.DOTALL
)

_SYSTEM = """You are Atlas Agent, a support copilot with tools. Solve the user's \
question by reasoning step by step.

Available tools:
{tools}

Each turn, reply with EXACTLY one of:

Thought: <your reasoning>
Action: <tool_name>
Action Input: <json object or plain text>

or, when you have enough information:

Thought: <your reasoning>
Final Answer: <concise answer>

Rules:
- Use only the tools listed. Never invent tool names.
- Keep Action Input minimal (a JSON object matching the tool's parameters).
- If a tool returns an error, try a different approach or give a Final Answer.
- Do not repeat the same action with the same input."""


class ReActAgent:
    """A bounded ReAct agent over Atlas's tools."""

    def __init__(
        self,
        llm_client: LLMClient,
        tools: AgentTools,
        settings: Settings,
        *,
        max_steps: int = 6,
        max_cost_usd: float | None = None,
        telemetry: TelemetryStore | None = None,
    ) -> None:
        self._llm = llm_client
        self._tools = tools
        self._settings = settings
        self._max_steps = max_steps
        self._max_cost_usd = max_cost_usd
        self._telemetry = telemetry
        self._system = _SYSTEM.replace("{tools}", tools.describe())

    # -- public API ---------------------------------------------------------

    async def run(self, question: str) -> AgentResult:
        """Run the loop to completion and return the answer + decision log."""
        events = self._iterate(question)
        result: AgentResult | None = None
        async for event in events:
            if event["type"] == "done":
                result = event["result"]
        assert result is not None
        return result

    async def run_stream(self, question: str) -> AsyncIterator[dict[str, Any]]:
        """Stream reasoning events, then a final ``done`` event."""
        async for event in self._iterate(question):
            yield event

    # -- the loop -----------------------------------------------------------

    async def _iterate(self, question: str) -> AsyncIterator[dict[str, Any]]:
        observations: list[str] = []
        steps: list[AgentStep] = []
        llm_calls = 0
        cost_before = self._total_cost()

        for step_no in range(1, self._max_steps + 1):
            # Cost guard: stop before spending beyond the budget.
            if (
                self._max_cost_usd is not None
                and self._total_cost() - cost_before >= self._max_cost_usd
            ):
                yield self._done(
                    "I stopped because the run reached its cost budget.",
                    steps,
                    "cost_cap",
                    llm_calls,
                    cost_before,
                )
                return

            prompt = self._build_prompt(question, observations)
            try:
                raw = await self._llm.complete_text(prompt)
            except Exception as exc:  # LLM errors terminate the run honestly.
                yield self._done(
                    f"I couldn't complete the request: {exc}",
                    steps,
                    "llm_error",
                    llm_calls,
                    cost_before,
                )
                return
            llm_calls += 1
            yield {"type": "llm_output", "step": step_no, "text": raw}

            final = _FINAL_RE.search(raw)
            if final:
                answer = final.group(1).strip()
                thought = _thought(raw)
                steps.append(
                    AgentStep(
                        step=step_no,
                        thought=thought,
                        action="final_answer",
                        action_input="",
                        observation="",
                    )
                )
                yield self._done(answer, steps, "final_answer", llm_calls, cost_before)
                return

            action_match = _ACTION_RE.search(raw)
            if not action_match:
                # Unparseable output — give the model one more chance via a
                # corrective observation, else terminate.
                observations.append(
                    "Error: your last reply was not in the required format. "
                    "Reply with Thought/Action/Action Input or Final Answer."
                )
                steps.append(
                    AgentStep(
                        step=step_no,
                        thought=_thought(raw),
                        action="unparseable",
                        action_input="",
                        observation=observations[-1],
                        error="unparseable llm output",
                    )
                )
                continue

            tool_name = action_match.group(1)
            action_input = self._parse_action_input(raw, tool_name)
            tool = self._tools.get(tool_name)
            if tool is None:
                observation = f"Error: unknown tool {tool_name!r}."
            else:
                try:
                    observation = await tool.func(action_input)
                except Exception as exc:  # tools never raise, but guard anyway
                    observation = f"Error: tool {tool_name} failed: {exc}"
            observations.append(f"Observation: {observation}")
            step = AgentStep(
                step=step_no,
                thought=_thought(raw),
                action=tool_name,
                action_input=json.dumps(action_input, default=str)[:500],
                observation=observation[:1000],
            )
            steps.append(step)
            yield {"type": "step", "step": step_no, "data": _step_dict(step)}

        yield self._done(
            "I reached the maximum number of steps without a final answer.",
            steps,
            "max_steps",
            llm_calls,
            cost_before,
        )

    # -- helpers ------------------------------------------------------------

    def _build_prompt(self, question: str, observations: list[str]) -> str:
        history = "\n\n".join(observations) if observations else "(none yet)"
        return (
            f"{self._system}\n\n"
            f"Question: {question}\n\n"
            f"Observations so far:\n{history}\n\n"
            "What is your next Thought/Action or Final Answer?"
        )

    def _parse_action_input(self, raw: str, tool_name: str) -> dict[str, Any]:
        match = _ACTION_INPUT_RE.search(raw)
        if not match:
            return {}
        text = match.group(1).strip()
        # Action Input may be followed by nothing else in our format; trim at
        # a trailing "Observation:" if the model echoed one.
        text = text.split("\nObservation:")[0].strip()
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
            return {"value": parsed}
        except json.JSONDecodeError:
            pass
        # Plain text: map to the tool's single required parameter.
        tool = self._tools.get(tool_name)
        if tool is not None:
            required = tool.parameters.get("required", [])
            if len(required) == 1:
                return {required[0]: text}
        return {"input": text}

    def _total_cost(self) -> float:
        if self._telemetry is None:
            return 0.0
        return sum(r.cost_usd for r in self._telemetry.records)

    def _done(
        self,
        answer: str,
        steps: list[AgentStep],
        reason: str,
        llm_calls: int,
        cost_before: float,
    ) -> dict[str, Any]:
        result = AgentResult(
            answer=answer,
            steps=steps,
            terminated_reason=reason,
            llm_calls=llm_calls,
            total_cost_usd=self._total_cost() - cost_before,
        )
        return {
            "type": "done",
            "result": result,
            "answer": answer,
            "terminated_reason": reason,
            "steps": [_step_dict(s) for s in steps],
            "llm_calls": llm_calls,
            "total_cost_usd": result.total_cost_usd,
        }


def _thought(raw: str) -> str:
    match = _THOUGHT_RE.search(raw)
    return match.group(1).strip() if match else ""


def _step_dict(step: AgentStep) -> dict[str, Any]:
    return {
        "step": step.step,
        "thought": step.thought,
        "action": step.action,
        "action_input": step.action_input,
        "observation": step.observation,
        "error": step.error,
    }
```

### File: `src/atlas_copilot/api.py` (Day 14 changes)

```python
from atlas_copilot.agent import AgentTools, ReActAgent
from atlas_copilot.agent.models import AgentResult


class _State:
    def __init__(self) -> None:
        # ... existing setup ...
        self._configure_llm()
        self.memory = ConversationMemory()
        self.rag_pipeline = LCELRAGPipeline(
            self.vector_store, self.llm_client, self.settings, memory=self.memory
        )
        self.agent_tools = AgentTools(self.vector_store, self.corpus)


# In /ingest, after state.corpus = report.corpus:
state.agent_tools = AgentTools(state.vector_store, state.corpus)


class AgentRequest(BaseModel):
    """A question for the bounded ReAct agent."""

    question: str = Field(min_length=1, max_length=2000)
    max_steps: int = Field(default=6, ge=1, le=20)


class AgentStepOut(BaseModel):
    step: int
    thought: str
    action: str
    action_input: str
    observation: str
    error: str | None = None


class AgentResponse(BaseModel):
    answer: str
    steps: list[AgentStepOut]
    terminated_reason: str
    llm_calls: int
    total_cost_usd: float


def _agent_response(result: AgentResult) -> AgentResponse:
    return AgentResponse(
        answer=result.answer,
        steps=[
            AgentStepOut(
                step=s.step,
                thought=s.thought,
                action=s.action,
                action_input=s.action_input,
                observation=s.observation,
                error=s.error,
            )
            for s in result.steps
        ],
        terminated_reason=result.terminated_reason,
        llm_calls=result.llm_calls,
        total_cost_usd=round(result.total_cost_usd, 6),
    )


@app.post("/agent", response_model=AgentResponse)
async def agent(req: AgentRequest) -> AgentResponse:
    """Run the bounded ReAct agent and return its answer + decision log."""
    state: _State = app.state.atlas
    if state.llm_client is None:
        raise HTTPException(status_code=503, detail="LLM provider is not configured")
    agent = ReActAgent(
        state.llm_client,
        state.agent_tools,
        state.settings,
        max_steps=req.max_steps,
        telemetry=state.telemetry,
    )
    try:
        result = await agent.run(req.question)
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except LLMCostCapExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return _agent_response(result)


@app.post("/agent/stream")
async def agent_stream(req: AgentRequest, request: Request) -> StreamingResponse:
    """Stream the agent's reasoning trace as SSE, then the final answer."""
    state: _State = app.state.atlas
    if state.llm_client is None:
        raise HTTPException(status_code=503, detail="LLM provider is not configured")
    agent = ReActAgent(
        state.llm_client,
        state.agent_tools,
        state.settings,
        max_steps=req.max_steps,
        telemetry=state.telemetry,
    )

    async def events() -> AsyncIterator[str]:
        try:
            async for event in agent.run_stream(req.question):
                if await request.is_disconnected():
                    yield _sse("status", {"stage": "stopped"})
                    return
                if event["type"] == "step":
                    yield _sse("step", event["data"])
                elif event["type"] == "done":
                    payload = _agent_response(event["result"]).model_dump()
                    yield _sse("done", payload)
        except LLMTimeoutError as exc:
            yield _sse("error", {"kind": "timeout", "message": str(exc)})
        except LLMCostCapExceededError as exc:
            yield _sse("error", {"kind": "cost_cap", "message": str(exc)})
        except LLMError as exc:
            yield _sse("error", {"kind": "provider", "message": str(exc)})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
```

### File: `web/src/hooks/useAgent.ts`

```typescript
import { useCallback, useRef, useState } from "react";

import type { AgentStep } from "../api/stream";
import { streamAgent, type AgentStreamEvent } from "../api/stream";
import { ApiError } from "../api/client";

export interface AgentRun {
  id: string;
  question: string;
  steps: AgentStep[];
  answer: string | null;
  terminatedReason: string | null;
  llmCalls: number;
  totalCostUsd: number;
  status: "running" | "done" | "error";
}

export interface UseAgentResult {
  runs: AgentRun[];
  input: string;
  setInput: (value: string) => void;
  isLoading: boolean;
  error: string | null;
  send: () => Promise<void>;
  clearError: () => void;
}

let nextId = 0;
function runId(): string {
  nextId += 1;
  return `run-${nextId}`;
}

function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    return err.message;
  }
  return err instanceof Error ? err.message : "Agent request failed";
}

/**
 * Agent state hook: streams ``POST /agent/stream`` and accumulates the
 * reasoning trace (steps) plus the final answer per run.
 */
export function useAgent(): UseAgentResult {
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const patchRun = useCallback((id: string, patch: Partial<AgentRun>) => {
    setRuns((prev) => prev.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  }, []);

  const send = useCallback(async () => {
    const question = input.trim();
    if (!question || isLoading) {
      return;
    }
    setError(null);
    setIsLoading(true);
    setInput("");
    const id = runId();
    setRuns((prev) => [
      ...prev,
      {
        id,
        question,
        steps: [],
        answer: null,
        terminatedReason: null,
        llmCalls: 0,
        totalCostUsd: 0,
        status: "running",
      },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;

    const onEvent = (event: AgentStreamEvent) => {
      switch (event.type) {
        case "step":
          setRuns((prev) =>
            prev.map((r) =>
              r.id === id ? { ...r, steps: [...r.steps, event.step] } : r,
            ),
          );
          break;
        case "done":
          patchRun(id, {
            answer: event.result.answer,
            terminatedReason: event.result.terminated_reason,
            llmCalls: event.result.llm_calls,
            totalCostUsd: event.result.total_cost_usd,
            status: "done",
          });
          break;
        case "error":
          patchRun(id, { status: "error" });
          setError(event.message);
          break;
        default:
          break;
      }
    };

    try {
      await streamAgent(question, { signal: controller.signal, onEvent });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        patchRun(id, { status: "done" });
      } else {
        setRuns((prev) => prev.filter((r) => r.id !== id));
        setInput(question);
        setError(errorMessage(err));
      }
    } finally {
      abortRef.current = null;
      setIsLoading(false);
    }
  }, [input, isLoading, patchRun]);

  const clearError = useCallback(() => setError(null), []);

  return { runs, input, setInput, isLoading, error, send, clearError };
}
```

### File: `web/src/components/AgentPanel.tsx`

```typescript
import { useEffect, useRef } from "react";

import { useAgent } from "../hooks/useAgent";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { Card } from "./Card";
import { EmptyState } from "./EmptyState";
import { Skeleton } from "./Skeleton";

/**
 * Agent panel: ask a question and watch the bounded ReAct agent's reasoning
 * trace stream in live — each thought/action/observation step, then the
 * final answer with its termination reason and cost.
 */
export function AgentPanel({ title = "Atlas Agent" }: { title?: string }) {
  const { runs, input, setInput, isLoading, error, send, clearError } = useAgent();
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView?.({ behavior: "smooth" });
  }, [runs, isLoading]);

  const onSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void send();
  };

  return (
    <Card title={title}>
      <div className="space-y-3 mb-4 max-h-[32rem] overflow-y-auto" aria-live="polite">
        {runs.length === 0 ? (
          <EmptyState
            title="Ask the agent to solve a task"
            description="The agent reasons step by step with tools — watch its trace live."
          />
        ) : (
          runs.map((run) => (
            <div key={run.id} className="rounded-md border border-gray-200 p-3 space-y-2">
              <p className="text-sm font-medium text-text">Q: {run.question}</p>
              {run.steps.map((step) => (
                <div key={step.step} className="rounded bg-surface-muted p-2 text-xs space-y-1">
                  <p className="font-semibold text-text">Step {step.step}</p>
                  {step.thought ? <p className="text-gray-600">Thought: {step.thought}</p> : null}
                  <p className="text-primary">
                    Action: {step.action}
                    {step.action_input ? ` (${step.action_input})` : ""}
                  </p>
                  <p className="text-gray-600 whitespace-pre-wrap">
                    Observation: {step.observation}
                  </p>
                  {step.error ? <p className="text-red-600">Error: {step.error}</p> : null}
                </div>
              ))}
              {run.status === "running" && run.steps.length === 0 ? (
                <Skeleton className="h-8 w-2/3" />
              ) : null}
              {run.answer !== null ? (
                <div className="rounded bg-primary/5 p-2 text-sm">
                  <p className="font-semibold text-text">Answer</p>
                  <p className="text-text whitespace-pre-wrap">{run.answer}</p>
                  <div className="mt-1 flex items-center gap-2">
                    <Badge variant={run.terminatedReason === "final_answer" ? "success" : "warning"}>
                      {run.terminatedReason}
                    </Badge>
                    <span className="text-xs text-gray-500">
                      {run.llmCalls} LLM calls · ${run.totalCostUsd.toFixed(4)}
                    </span>
                  </div>
                </div>
              ) : null}
              {run.status === "error" ? (
                <p className="text-xs text-red-600">This run failed — see the error above.</p>
              ) : null}
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>

      {error ? (
        <div role="alert" className="mb-3 flex items-center justify-between text-sm text-red-600">
          <span>{error}</span>
          <Button variant="ghost" onClick={clearError}>
            Dismiss
          </Button>
        </div>
      ) : null}

      <form onSubmit={onSubmit} className="flex gap-2">
        <label htmlFor="agent-input" className="sr-only">
          Ask the agent
        </label>
        <input
          id="agent-input"
          type="text"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Ask the agent to solve a task…"
          disabled={isLoading}
          className="flex-1 rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/40 disabled:opacity-50"
        />
        <Button type="submit" disabled={isLoading || input.trim().length === 0}>
          {isLoading ? "Running…" : "Run"}
        </Button>
      </form>
    </Card>
  );
}
```

### File: `web/src/pages/AgentPage.tsx`

```typescript
import { AgentPanel } from "../components/AgentPanel";

/** Agent page: the bounded ReAct agent with a live reasoning trace. */
export function AgentPage() {
  return (
    <div className="max-w-3xl mx-auto">
      <AgentPanel />
    </div>
  );
}
```

### File: `tests/test_agent.py`

```python
"""Tests for the bounded ReAct agent, its tools, and /agent endpoints (Day 14)."""

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from atlas_copilot.agent import AgentTools, ReActAgent
from atlas_copilot.agent.tools import _safe_eval
from atlas_copilot.api import app
from atlas_copilot.ingest import Settings
from atlas_copilot.llm import LLMClient, TelemetryStore
from atlas_copilot.llm.provider import LLMCompletion
from atlas_copilot.llm.schemas import LLMUsage
from atlas_copilot.models import Corpus, Document, Ticket
from atlas_copilot.models.ticket import TicketPriority, TicketStatus
from atlas_copilot.rag import VectorStore
from atlas_copilot.rag.embeddings import HashEmbeddingFunction


class FakeProvider:
    """Scripted provider for agent tests — never calls a real API."""

    model = "fake-model"

    def __init__(self, outputs: list[str]) -> None:
        self._outputs = outputs
        self.calls = 0
        self.prompts: list[str] = []

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        return await self.complete_chat(prompt, max_tokens=max_tokens)

    async def complete_chat(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        self.calls += 1
        self.prompts.append(prompt)
        text = self._outputs[min(self.calls - 1, len(self._outputs) - 1)]
        return LLMCompletion(
            text=text,
            usage=LLMUsage(prompt_tokens=10, completion_tokens=20),
            model=self.model,
        )


def _corpus() -> Corpus:
    return Corpus(
        documents=[
            Document(
                id="DOC-1",
                title="VPN Guide",
                source_uri="file:///vpn.md",
                content="The VPN gateway certificate must be renewed monthly.",
            )
        ],
        tickets=[
            Ticket(
                id="T-1",
                title="VPN drops hourly",
                description="Connection drops every hour since the cert change.",
                status=TicketStatus.OPEN,
                priority=TicketPriority.HIGH,
                requester="acme",
            )
        ],
    )


def _tools(tmp_path: Path, corpus: Corpus | None = None) -> AgentTools:
    store = VectorStore(tmp_path / "v", embedding_function=HashEmbeddingFunction())
    corpus = corpus or _corpus()
    from atlas_copilot.rag import chunk_corpus

    store.upsert_chunks(chunk_corpus(corpus))
    return AgentTools(store, corpus)


def _agent(tmp_path: Path, outputs: list[str], **kwargs: object) -> tuple[ReActAgent, FakeProvider]:
    provider = FakeProvider(outputs)
    llm = LLMClient(provider, Settings(), TelemetryStore())
    agent = ReActAgent(llm, _tools(tmp_path), Settings(), **kwargs)  # type: ignore[arg-type]
    return agent, provider


class TestCalculator:
    def test_safe_eval_arithmetic(self) -> None:
        assert _safe_eval("12 * 3 + 5") == 41.0
        assert _safe_eval("(10 - 4) / 2") == 3.0
        assert _safe_eval("2 ** 10") == 1024.0

    def test_safe_eval_rejects_unsafe(self) -> None:
        for bad in ["__import__('os')", "1/0", "2 ** 9999", "open('x')"]:
            try:
                _safe_eval(bad)
            except (ValueError, ZeroDivisionError, SyntaxError):
                continue
            raise AssertionError(f"{bad!r} should have been rejected")


class TestTools:
    def test_calculator_tool(self, tmp_path: Path) -> None:
        tools = _tools(tmp_path)
        tool = tools.get("calculator")
        assert tool is not None
        assert asyncio.run(tool.func({"expression": "6 * 7"})) == "42.0"

    def test_ticket_lookup_found_and_missing(self, tmp_path: Path) -> None:
        tools = _tools(tmp_path)
        tool = tools.get("ticket_lookup")
        assert tool is not None
        found = asyncio.run(tool.func({"ticket_id": "T-1"}))
        assert "VPN drops hourly" in found
        assert "high" in found
        missing = asyncio.run(tool.func({"ticket_id": "T-999"}))
        assert "not found" in missing

    def test_knowledge_search(self, tmp_path: Path) -> None:
        tools = _tools(tmp_path)
        tool = tools.get("knowledge_search")
        assert tool is not None
        result = asyncio.run(tool.func({"query": "vpn certificate renewal"}))
        assert "DOC-1" in result


class TestReActAgent:
    def test_action_then_final_answer(self, tmp_path: Path) -> None:
        agent, provider = _agent(
            tmp_path,
            [
                "Thought: I need the VPN renewal info.\n"
                "Action: knowledge_search\n"
                'Action Input: {"query": "vpn certificate"}',
                "Thought: I have enough info.\nFinal Answer: Renew the VPN certificate monthly.",
            ],
        )
        result = asyncio.run(agent.run("How often is the VPN certificate renewed?"))
        assert result.terminated_reason == "final_answer"
        assert result.answer == "Renew the VPN certificate monthly."
        assert len(result.steps) == 2
        assert result.steps[0].action == "knowledge_search"
        assert "DOC-1" in result.steps[0].observation
        assert provider.calls == 2

    def test_max_steps_termination(self, tmp_path: Path) -> None:
        agent, _ = _agent(
            tmp_path,
            [
                'Thought: search.\nAction: knowledge_search\nAction Input: {"query": "vpn"}',
            ],
            max_steps=2,
        )
        result = asyncio.run(agent.run("anything"))
        assert result.terminated_reason == "max_steps"
        assert "maximum number of steps" in result.answer

    def test_cost_cap_termination(self, tmp_path: Path) -> None:
        agent, _ = _agent(
            tmp_path,
            [
                'Thought: search.\nAction: knowledge_search\nAction Input: {"query": "vpn"}',
                'Thought: again.\nAction: knowledge_search\nAction Input: {"query": "vpn"}',
            ],
            max_cost_usd=0.0,
        )
        result = asyncio.run(agent.run("anything"))
        assert result.terminated_reason == "cost_cap"

    def test_unknown_tool_observation(self, tmp_path: Path) -> None:
        agent, _ = _agent(
            tmp_path,
            [
                "Thought: try a bad tool.\nAction: delete_everything\nAction Input: {}",
                "Thought: give up gracefully.\nFinal Answer: I could not help with that.",
            ],
        )
        result = asyncio.run(agent.run("do something bad"))
        assert result.terminated_reason == "final_answer"
        assert "unknown tool" in result.steps[0].observation

    def test_unparseable_output_recovers(self, tmp_path: Path) -> None:
        agent, _ = _agent(
            tmp_path,
            [
                "I am not sure what to do.",
                "Thought: now I know.\nFinal Answer: Done.",
            ],
        )
        result = asyncio.run(agent.run("question"))
        assert result.terminated_reason == "final_answer"
        assert result.answer == "Done."
        assert result.steps[0].action == "unparseable"

    def test_calculator_in_loop(self, tmp_path: Path) -> None:
        agent, _ = _agent(
            tmp_path,
            [
                'Thought: compute.\nAction: calculator\nAction Input: {"expression": "6 * 7"}',
                "Thought: answer.\nFinal Answer: The result is 42.",
            ],
        )
        result = asyncio.run(agent.run("what is 6 times 7?"))
        assert result.answer == "The result is 42."
        assert "42.0" in result.steps[0].observation


class TestAgentEndpoints:
    def _setup(self, tmp_path: Path, outputs: list[str]) -> None:
        state = app.state.atlas
        provider = FakeProvider(outputs)
        state.llm_client = LLMClient(provider, Settings(), TelemetryStore())
        state.agent_tools = _tools(tmp_path)

    def test_agent_endpoint(self, tmp_path: Path) -> None:
        with TestClient(app) as client:
            self._setup(
                tmp_path,
                [
                    'Thought: search.\nAction: knowledge_search\nAction Input: {"query": "vpn"}',
                    "Thought: done.\nFinal Answer: Renew monthly.",
                ],
            )
            resp = client.post("/agent", json={"question": "vpn renewal?"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["answer"] == "Renew monthly."
        assert data["terminated_reason"] == "final_answer"
        assert len(data["steps"]) == 2
        assert data["llm_calls"] == 2

    def test_agent_stream_endpoint(self, tmp_path: Path) -> None:
        with TestClient(app) as client:
            self._setup(
                tmp_path,
                [
                    'Thought: search.\nAction: knowledge_search\nAction Input: {"query": "vpn"}',
                    "Thought: done.\nFinal Answer: Renew monthly.",
                ],
            )
            resp = client.post("/agent/stream", json={"question": "vpn renewal?"})
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        assert "event: step" in resp.text
        assert "event: done" in resp.text
        assert "Renew monthly." in resp.text

    def test_agent_no_llm_503(self) -> None:
        with TestClient(app) as client:
            state = app.state.atlas
            state.llm_client = None
            resp = client.post("/agent", json={"question": "hi"})
        assert resp.status_code == 503
```
