# Day 15 — LangGraph: Stateful, Resumable Agents

> **Evolving Project:** Atlas Copilot.
> **Module:** M4 — Agentic AI.
> **Goal:** Convert the hand-written ReAct agent into a LangGraph state machine with explicit state, nodes and conditional edges; add a retry branch; persist checkpoints so a run survives interruption; stream graph events into React.
> **Prerequisites:** [Day 14 — Bounded ReAct Agent](day-14-bounded-react-agent.md)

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

- **State graphs** — state, nodes, conditional edges as first-class structure.
- **Retry branch** — failed tool steps route through a dedicated node.
- **Checkpoints** — `MemorySaver` persists state after every node.
- **Interrupts** — `interrupt()` pauses a run; `Command(resume=...)` continues it.
- **Node-event streaming** — `astream(stream_mode="updates")` → SSE → React.

### Why is this topic important?

A loop hides its structure; a graph shows it. Explicit state + checkpoints + interrupts are what make an agent inspectable, resumable, and safe to run in production.

### Where is it used in real-world applications?

- Human-in-the-loop approvals (our `confirm` node).
- Long-running agents that must survive crashes/restarts.
- Multi-agent orchestration (Day 16+ builds on this).

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| ReAct loop (Day 14) | The logic being graphed | Yes |
| LangGraph `StateGraph` | Nodes + edges + state schema | Yes |
| `MemorySaver` checkpointer | Per-thread state persistence | Yes |
| `interrupt()` / `Command(resume=)` | Pause + resume | Yes |
| SSE streaming (Day 8, 13) | Node events → React | Yes |

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Model an agent as a `StateGraph` with explicit state.
2. Add conditional edges for branching (action vs final vs retry).
3. Add a retry branch for failed tool steps.
4. Persist checkpoints and resume an interrupted run.
5. Stream node-level events to the client.

---

## 4. Concept-by-Concept Explanation

### 4.1 State

`AgentState` (TypedDict) holds everything the graph needs: question, observations, steps, llm_calls, cost_before, pending_action, consecutive_failures, answer, terminated_reason. Nodes return partial updates; LangGraph merges them.

### 4.2 Nodes

- **`think`** — budget guards, LLM call, parse Thought/Action/Final Answer. Sets `pending_action` or `answer` or `terminated_reason`.
- **`act`** — executes `pending_action`, appends observation, sets `_tool_ok`.
- **`retry`** — increments `consecutive_failures`; terminates after 2.
- **`confirm`** — `interrupt()` for human approval; approve → finish, reject → back to think.
- **`finish`** — terminal no-op.

### 4.3 Conditional edges

`think → act | confirm | think | finish`, `act → think | retry`, `retry → think | finish`. Routing functions read the post-node state.

### 4.4 Checkpointer + interrupt

`MemorySaver` saves state after every node, keyed by `thread_id`. `interrupt()` inside `confirm` pauses the graph; `graph.ainvoke(Command(resume="approve"), config)` resumes from the checkpoint — no re-run of earlier nodes.

### 4.5 Streaming

`graph.astream(initial, config, stream_mode="updates")` yields `{node_name: state_delta}` per completed node; `__interrupt__` chunks signal pauses. Mapped to SSE `node`/`interrupt`/`done` events.

---

## 5. Syntax and Code Examples

### 5.1 The graph

```python
graph = StateGraph(AgentState)
graph.add_node("think", think)
graph.add_node("act", act)
graph.add_node("retry", retry)
graph.add_node("confirm", confirm)
graph.add_node("finish", finish)
graph.add_edge(START, "think")
graph.add_conditional_edges("think", route_after_think)
graph.add_conditional_edges("act", route_after_act)
graph.add_conditional_edges("retry", route_after_retry)
graph.add_conditional_edges("confirm", lambda s: "finish" if s.get("terminated_reason") else "think")
return graph.compile(checkpointer=checkpointer)
```

### 5.2 Interrupt + resume

```python
# inside confirm node
decision = interrupt({"type": "approval", "answer": state.get("answer")})
if decision == "approve":
    return {"terminated_reason": "final_answer"}
return {"terminated_reason": None, "answer": None, "observations": [...]}

# API resume
final = await graph.ainvoke(Command(resume=req.decision), config)
```

### 5.3 Streaming

```python
async for chunk in graph.astream(initial, config, stream_mode="updates"):
    for node_name, delta in chunk.items():
        if node_name == "__interrupt__":
            yield {"type": "interrupt", ...}
        else:
            yield {"type": "node", "node": node_name, "data": delta}
```

---

## 6. Practical Implementation

### Project structure (additions)

```
src/atlas_copilot/agent/graph.py   # StateGraph, nodes, edges, stream_graph_events
tests/test_agent_graph.py          # run, retry, interrupt/resume, streaming, endpoints
web/src/hooks/useGraphAgent.ts     # node events + approval state
web/src/components/GraphAgentPanel.tsx
web/src/api/stream.ts              # streamGraphAgent + resumeGraphAgent
```

Modified: `api.py` (`/agent/graph`, `/agent/graph/resume`, `/agent/graph/stream`, `MemorySaver` state), `AgentPage.tsx` (tabs), `pyproject.toml` (`langgraph`).

### Build & verify commands

```powershell
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
cd web; npm.cmd run check; npm.cmd run test:coverage
```

---

## 7. Real-World Use Cases

- **Human-in-the-loop** — approve/reject before the agent's answer ships.
- **Resumable jobs** — a crashed run continues from the last checkpoint.
- **Observable agents** — node-level events power live UIs and debugging.

---

## 8. Hands-on Exercises

1. **Add a node** — a `reflect` node that critiques the answer before `confirm`.
2. **Persist checkpoints** — swap `MemorySaver` for `SqliteSaver` and restart the server mid-run.
3. **Retry with backoff** — make `retry` sleep briefly before looping.
4. **Stream token-level** — use `stream_mode="messages"` for LLM tokens inside `think`.
5. **Reject loop** — cap reject→think cycles to avoid infinite rejection.
6. **Multi-agent** — split `think` into planner + executor nodes.

---

## 9. Mini Project / Daily Assignment

**Deliverable:** the LangGraph agent as implemented in §16 — `agent/graph.py`, `/agent/graph*` endpoints, `useGraphAgent` + `GraphAgentPanel`, tabs on `/agent`, and `tests/test_agent_graph.py`.

**Acceptance criteria:**

- `StateGraph` with explicit state, 5 nodes, conditional edges.
- Retry branch terminating after 2 consecutive failures.
- `MemorySaver` checkpointer + `interrupt()`/`Command(resume=)`.
- `/agent/graph`, `/agent/graph/resume`, `/agent/graph/stream`.
- React tab with live node events + Approve/Reject.
- Python + web gates green; docs updated.

---

## 10. Interview Preparation

**Q: What does a checkpointer do?**
A: Persists graph state after every node so a run can resume from the last checkpoint — survives crashes and enables human-in-the-loop.

**Q: How does `interrupt()` work?**
A: It pauses the graph inside a node; the run resumes with `Command(resume=value)` and the node re-executes with that value.

**Q: StateGraph vs a hand-written loop?**
A: The graph makes state, nodes, and edges explicit and inspectable; the loop hides them.

**Q: How do you stream a graph?**
A: `astream(stream_mode="updates")` yields per-node state deltas; map to SSE.

**Q: What is a conditional edge?**
A: A routing function that picks the next node based on the post-node state.

---

## 11. Common Mistakes and Best Practices

| Mistake | Why it hurts | Fix |
|---|---|---|
| Undeclared state keys | LangGraph strips them — routing breaks silently | Declare every key in the TypedDict |
| No checkpointer | Interrupts can't resume | Always compile with a saver |
| Blocking in nodes | Kills concurrency | Keep nodes async |
| Unbounded reject loop | Infinite LLM spend | Cap reject cycles |
| Streaming raw state | Leaks internals | Project to safe event shapes |

**Best practices:**

- Declare all state keys in the TypedDict — undeclared keys are dropped.
- Keep nodes small and single-purpose.
- Use `thread_id` to isolate concurrent runs.
- Test interrupt/resume explicitly, not just the happy path.

---

## 12. Daily Revision

- [ ] I can explain StateGraph, nodes, conditional edges.
- [ ] I can explain the retry branch.
- [ ] I can explain checkpointer + interrupt/resume.
- [ ] I can explain node-event streaming.
- [ ] All gates green; 129 py + 64 web tests.

---

## 13. Self-Assessment

| Question | Confidence (1–5) |
|---|---|
| StateGraph structure | |
| Conditional edges | |
| Checkpointer + interrupt | |
| Retry branch | |
| Node-event streaming | |
| React approval UI | |

**If any score is ≤ 3:** re-read §4, redo the matching exercise in §8.

---

## 14. End-of-Day Completion Checklist

- [ ] `agent/graph.py` with StateGraph + 5 nodes + conditional edges.
- [ ] Retry branch + checkpointer + interrupt/resume.
- [ ] `/agent/graph`, `/agent/graph/resume`, `/agent/graph/stream`.
- [ ] `useGraphAgent` + `GraphAgentPanel` + AgentPage tabs.
- [ ] `tests/test_agent_graph.py` (run, retry, interrupt/resume, streaming, endpoints).
- [ ] Python + web gates green.
- [ ] `README.md` updated; this guide's §16 matches the code.
- [ ] Assignment zip created; changes committed and pushed.

---

## 15. Machine-Independent Development & Reproducibility

- **No real LLM in tests** — `FakeProvider` scripts graph outputs.
- **`MemorySaver`** is in-process — deterministic, no external DB.
- **Hash embeddings** keep `knowledge_search` deterministic.
- **`langgraph`** is a pinned PyPI dep — `uv sync` reproduces it.

**New-machine setup:** `uv sync` + `npm install`; nothing else.

---

## 16. Complete Source Code Listing

### File: `src/atlas_copilot/agent/graph.py`

```python
"""Atlas Agent v2: a LangGraph state machine (Day 15).

The hand-written ReAct loop becomes an explicit graph: state, nodes, and
conditional edges are all visible. A ``MemorySaver`` checkpointer persists
state after every node so a run can be interrupted and resumed from the last
checkpoint — demonstrated by the ``confirm`` node, which pauses for human
approval of the proposed answer.
"""

import json
import re
from collections.abc import AsyncIterator
from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from atlas_copilot.agent.models import AgentStep
from atlas_copilot.agent.react import _ACTION_INPUT_RE, _ACTION_RE, _FINAL_RE, _THOUGHT_RE, _thought
from atlas_copilot.agent.tools import AgentTools
from atlas_copilot.ingest.settings import Settings
from atlas_copilot.llm import LLMClient
from atlas_copilot.llm.telemetry import TelemetryStore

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

_MAX_CONSECUTIVE_FAILURES = 2


class AgentState(TypedDict, total=False):
    """The graph's shared state — every node reads and updates parts of it."""

    question: str
    observations: list[str]
    steps: list[dict[str, Any]]
    llm_calls: int
    cost_before: float
    pending_action: dict[str, Any] | None
    consecutive_failures: int
    answer: str | None
    terminated_reason: str | None
    thread_id: str
    _tool_ok: bool


def _step_dict(step: AgentStep) -> dict[str, Any]:
    return {
        "step": step.step,
        "thought": step.thought,
        "action": step.action,
        "action_input": step.action_input,
        "observation": step.observation,
        "error": step.error,
    }


def build_agent_graph(
    llm_client: LLMClient,
    tools: AgentTools,
    settings: Settings,
    *,
    max_steps: int = 6,
    max_cost_usd: float | None = None,
    telemetry: TelemetryStore | None = None,
    checkpointer: MemorySaver | None = None,
) -> Any:
    """Compile the agent state graph.

    Nodes: ``think`` (LLM → parse), ``act`` (tool exec), ``retry`` (failure
    branch), ``confirm`` (interrupt for approval), ``finish`` (terminate).
    Edges: think → act | confirm | think(retry) | finish; act → think |
    retry; retry → think | finish.
    """
    system = _SYSTEM.replace("{tools}", tools.describe())

    def total_cost() -> float:
        if telemetry is None:
            return 0.0
        return sum(r.cost_usd for r in telemetry.records)

    def build_prompt(state: AgentState) -> str:
        observations = state.get("observations") or []
        history = "\n\n".join(observations) if observations else "(none yet)"
        return (
            f"{system}\n\n"
            f"Question: {state['question']}\n\n"
            f"Observations so far:\n{history}\n\n"
            "What is your next Thought/Action or Final Answer?"
        )

    # -- nodes ---------------------------------------------------------------

    async def think(state: AgentState) -> dict[str, Any]:
        """Call the LLM and parse its Thought/Action or Final Answer."""
        llm_calls = state.get("llm_calls", 0)
        cost_before = state.get("cost_before", 0.0)
        # Budget guards — terminate before spending more.
        if llm_calls >= max_steps:
            return {
                "terminated_reason": "max_steps",
                "answer": "I reached the maximum number of steps without a final answer.",
            }
        if max_cost_usd is not None and total_cost() - cost_before >= max_cost_usd:
            return {
                "terminated_reason": "cost_cap",
                "answer": "I stopped because the run reached its cost budget.",
            }
        try:
            raw = await llm_client.complete_text(build_prompt(state))
        except Exception as exc:
            return {
                "terminated_reason": "llm_error",
                "answer": f"I couldn't complete the request: {exc}",
            }
        llm_calls += 1
        step_no = llm_calls
        thought = _thought(raw)

        final = _FINAL_RE.search(raw)
        if final:
            answer = final.group(1).strip()
            steps = list(state.get("steps") or [])
            steps.append(
                _step_dict(
                    AgentStep(
                        step=step_no,
                        thought=thought,
                        action="final_answer",
                        action_input="",
                        observation="",
                    )
                )
            )
            return {
                "llm_calls": llm_calls,
                "steps": steps,
                "answer": answer,
                "pending_action": None,
            }

        action_match = _ACTION_RE.search(raw)
        if not action_match:
            observations = list(state.get("observations") or [])
            observations.append(
                "Error: your last reply was not in the required format. "
                "Reply with Thought/Action/Action Input or Final Answer."
            )
            steps = list(state.get("steps") or [])
            steps.append(
                _step_dict(
                    AgentStep(
                        step=step_no,
                        thought=thought,
                        action="unparseable",
                        action_input="",
                        observation=observations[-1],
                        error="unparseable llm output",
                    )
                )
            )
            return {
                "llm_calls": llm_calls,
                "steps": steps,
                "observations": observations,
                "pending_action": None,
            }

        tool_name = action_match.group(1)
        action_input = _parse_action_input(raw, tool_name, tools)
        steps = list(state.get("steps") or [])
        steps.append(
            _step_dict(
                AgentStep(
                    step=step_no,
                    thought=thought,
                    action=tool_name,
                    action_input=json.dumps(action_input, default=str)[:500],
                    observation="",  # filled in by act/retry
                )
            )
        )
        return {
            "llm_calls": llm_calls,
            "steps": steps,
            "pending_action": {"name": tool_name, "input": action_input},
        }

    async def act(state: AgentState) -> dict[str, Any]:
        """Execute the pending tool call and record the observation."""
        pending = state.get("pending_action") or {}
        name = str(pending.get("name", ""))
        args = pending.get("input") or {}
        tool = tools.get(name)
        if tool is None:
            observation = f"Error: unknown tool {name!r}."
            ok = False
        else:
            try:
                observation = await tool.func(args)
                ok = True
            except Exception as exc:  # tools never raise, but guard anyway
                observation = f"Error: tool {name} failed: {exc}"
                ok = False
        observations = list(state.get("observations") or [])
        observations.append(f"Observation: {observation}")
        steps = list(state.get("steps") or [])
        if steps:
            last = dict(steps[-1])
            last["observation"] = observation[:1000]
            if not ok:
                last["error"] = observation[:200]
            steps[-1] = last
        return {
            "observations": observations,
            "steps": steps,
            "pending_action": None,
            "_tool_ok": ok,
        }

    async def retry(state: AgentState) -> dict[str, Any]:
        """Failure branch: count consecutive failures; terminate if stuck."""
        failures = state.get("consecutive_failures", 0) + 1
        if failures >= _MAX_CONSECUTIVE_FAILURES:
            return {
                "consecutive_failures": failures,
                "terminated_reason": "tool_failures",
                "answer": "I couldn't complete the request after repeated tool failures.",
            }
        return {"consecutive_failures": failures}

    async def confirm(state: AgentState) -> dict[str, Any]:
        """Interrupt for human approval of the proposed answer (resumable)."""
        decision = interrupt(
            {
                "type": "approval",
                "answer": state.get("answer"),
                "steps": state.get("steps") or [],
            }
        )
        if decision == "approve":
            return {"terminated_reason": "final_answer"}
        # Rejected — send the agent back to think with feedback.
        observations = list(state.get("observations") or [])
        observations.append("Observation: the user rejected your proposed answer. Try again.")
        return {
            "terminated_reason": None,
            "answer": None,
            "observations": observations,
        }

    def finish(state: AgentState) -> dict[str, Any]:
        """Terminal node — nothing to do; state already holds the result."""
        return {}

    # -- routing -------------------------------------------------------------

    def route_after_think(state: AgentState) -> str:
        if state.get("terminated_reason"):
            return "finish"
        if state.get("answer") is not None:
            return "confirm"
        if state.get("pending_action"):
            return "act"
        return "think"  # unparseable → retry the LLM call

    def route_after_act(state: AgentState) -> str:
        return "think" if state.get("_tool_ok", True) else "retry"

    def route_after_retry(state: AgentState) -> str:
        return "finish" if state.get("terminated_reason") else "think"

    # -- graph ----------------------------------------------------------------

    graph = StateGraph(AgentState)
    graph.add_node("think", think)
    graph.add_node("act", act)
    graph.add_node("retry", retry)
    graph.add_node("confirm", confirm)
    graph.add_node("finish", finish)

    graph.add_edge(START, "think")
    graph.add_conditional_edges("think", route_after_think)
    graph.add_conditional_edges("act", route_after_act)
    graph.add_conditional_edges("retry", route_after_retry)
    # confirm routes via interrupt resume: approve → finish, reject → think.
    graph.add_conditional_edges(
        "confirm",
        lambda s: "finish" if s.get("terminated_reason") else "think",
    )

    return graph.compile(checkpointer=checkpointer)


def _parse_action_input(raw: str, tool_name: str, tools: AgentTools) -> dict[str, Any]:
    match = _ACTION_INPUT_RE.search(raw)
    if not match:
        return {}
    text = match.group(1).strip()
    text = text.split("\nObservation:")[0].strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
        return {"value": parsed}
    except json.JSONDecodeError:
        pass
    tool = tools.get(tool_name)
    if tool is not None:
        required = tool.parameters.get("required", [])
        if len(required) == 1:
            return {required[0]: text}
    return {"input": text}


async def stream_graph_events(
    graph: Any,
    question: str,
    *,
    thread_id: str,
    max_steps: int = 6,
    telemetry: TelemetryStore | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Stream node-level updates from the graph as they happen.

    Yields ``{"type": "node", "node": name, "data": state_delta}`` for each
    completed node, ``{"type": "interrupt", ...}`` when the graph pauses for
    approval, and a final ``{"type": "done", "result": {...}}``.
    """
    config = {"configurable": {"thread_id": thread_id}}
    cost_before = (
        sum(r.cost_usd for r in telemetry.records) if telemetry is not None else 0.0
    )
    initial: AgentState = {
        "question": question,
        "observations": [],
        "steps": [],
        "llm_calls": 0,
        "cost_before": cost_before,
        "pending_action": None,
        "consecutive_failures": 0,
        "answer": None,
        "terminated_reason": None,
        "thread_id": thread_id,
    }
    final_state: AgentState | None = None
    interrupted = False
    async for chunk in graph.astream(initial, config, stream_mode="updates"):
        for node_name, delta in chunk.items():
            if node_name == "__interrupt__":
                interrupted = True
                items = delta if isinstance(delta, (list, tuple)) else [delta]
                for item in items:
                    yield {
                        "type": "interrupt",
                        "thread_id": thread_id,
                        "payload": getattr(item, "value", item),
                    }
                continue
            yield {"type": "node", "node": node_name, "data": delta}
            final_state = {**(final_state or {}), **delta}
    if interrupted:
        return
    state = final_state or {}
    steps = state.get("steps") or []
    reason = state.get("terminated_reason") or "final_answer"
    total_cost = (
        sum(r.cost_usd for r in telemetry.records) - cost_before
        if telemetry is not None
        else 0.0
    )
    yield {
        "type": "done",
        "result": {
            "answer": state.get("answer") or "",
            "steps": steps,
            "terminated_reason": reason,
            "llm_calls": state.get("llm_calls", 0),
            "total_cost_usd": total_cost,
        },
    }
```

### File: `src/atlas_copilot/api.py` (Day 15 changes)

```python
import uuid
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from atlas_copilot.agent.graph import build_agent_graph, stream_graph_events
from atlas_copilot.agent.models import AgentResult, AgentStep


class _State:
    def __init__(self) -> None:
        # ... existing setup ...
        self.agent_tools = AgentTools(self.vector_store, self.corpus)
        self.agent_checkpointer = MemorySaver()


class AgentResumeRequest(BaseModel):
    """Resume an interrupted graph run with an approval decision."""

    thread_id: str = Field(min_length=1, max_length=200)
    decision: str = Field(pattern="^(approve|reject)$")


class GraphRunResponse(BaseModel):
    """Result of a graph run — either finished or paused for approval."""

    status: str  # "done" | "interrupted"
    thread_id: str
    result: AgentResponse | None = None
    interrupt: dict[str, Any] | None = None


@app.post("/agent/graph", response_model=GraphRunResponse)
async def agent_graph(req: AgentRequest) -> GraphRunResponse:
    """Run the LangGraph agent; returns the answer or an approval interrupt."""
    state: _State = app.state.atlas
    if state.llm_client is None:
        raise HTTPException(status_code=503, detail="LLM provider is not configured")
    thread_id = uuid.uuid4().hex
    graph = build_agent_graph(
        state.llm_client,
        state.agent_tools,
        state.settings,
        max_steps=req.max_steps,
        telemetry=state.telemetry,
        checkpointer=state.agent_checkpointer,
    )
    config = {"configurable": {"thread_id": thread_id}}
    initial: dict[str, Any] = {
        "question": req.question,
        "observations": [],
        "steps": [],
        "llm_calls": 0,
        "cost_before": sum(r.cost_usd for r in state.telemetry.records),
        "pending_action": None,
        "consecutive_failures": 0,
        "answer": None,
        "terminated_reason": None,
        "thread_id": thread_id,
    }
    try:
        final = await graph.ainvoke(initial, config)
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except LLMCostCapExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    interrupts = final.get("__interrupt__") or []
    if interrupts:
        payload = getattr(interrupts[0], "value", interrupts[0])
        return GraphRunResponse(
            status="interrupted",
            thread_id=thread_id,
            interrupt=payload if isinstance(payload, dict) else {"value": payload},
        )
    result = AgentResult(
        answer=final.get("answer") or "",
        steps=[AgentStep(**s) for s in final.get("steps") or []],
        terminated_reason=final.get("terminated_reason") or "final_answer",
        llm_calls=final.get("llm_calls", 0),
        total_cost_usd=sum(r.cost_usd for r in state.telemetry.records)
        - initial["cost_before"],
    )
    return GraphRunResponse(status="done", thread_id=thread_id, result=_agent_response(result))


@app.post("/agent/graph/resume", response_model=GraphRunResponse)
async def agent_graph_resume(req: AgentResumeRequest) -> GraphRunResponse:
    """Resume an interrupted graph run from its last checkpoint."""
    state: _State = app.state.atlas
    if state.llm_client is None:
        raise HTTPException(status_code=503, detail="LLM provider is not configured")
    graph = build_agent_graph(
        state.llm_client,
        state.agent_tools,
        state.settings,
        telemetry=state.telemetry,
        checkpointer=state.agent_checkpointer,
    )
    config = {"configurable": {"thread_id": req.thread_id}}
    try:
        final = await graph.ainvoke(Command(resume=req.decision), config)
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except LLMCostCapExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    interrupts = final.get("__interrupt__") or []
    if interrupts:
        payload = getattr(interrupts[0], "value", interrupts[0])
        return GraphRunResponse(
            status="interrupted",
            thread_id=req.thread_id,
            interrupt=payload if isinstance(payload, dict) else {"value": payload},
        )
    result = AgentResult(
        answer=final.get("answer") or "",
        steps=[AgentStep(**s) for s in final.get("steps") or []],
        terminated_reason=final.get("terminated_reason") or "final_answer",
        llm_calls=final.get("llm_calls", 0),
        total_cost_usd=0.0,
    )
    return GraphRunResponse(status="done", thread_id=req.thread_id, result=_agent_response(result))


@app.post("/agent/graph/stream")
async def agent_graph_stream(req: AgentRequest, request: Request) -> StreamingResponse:
    """Stream LangGraph node events as SSE, including interrupts."""
    state: _State = app.state.atlas
    if state.llm_client is None:
        raise HTTPException(status_code=503, detail="LLM provider is not configured")
    thread_id = uuid.uuid4().hex
    graph = build_agent_graph(
        state.llm_client,
        state.agent_tools,
        state.settings,
        max_steps=req.max_steps,
        telemetry=state.telemetry,
        checkpointer=state.agent_checkpointer,
    )

    async def events() -> AsyncIterator[str]:
        try:
            async for event in stream_graph_events(
                graph,
                req.question,
                thread_id=thread_id,
                max_steps=req.max_steps,
                telemetry=state.telemetry,
            ):
                if await request.is_disconnected():
                    yield _sse("status", {"stage": "stopped"})
                    return
                if event["type"] == "node":
                    yield _sse("node", {"node": event["node"], "data": event["data"]})
                elif event["type"] == "interrupt":
                    yield _sse(
                        "interrupt",
                        {"thread_id": event["thread_id"], "payload": event["payload"]},
                    )
                elif event["type"] == "done":
                    yield _sse("done", event["result"])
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

### File: `web/src/hooks/useGraphAgent.ts`

```typescript
import { useCallback, useRef, useState } from "react";

import type { AgentDone, AgentStep } from "../api/stream";
import { resumeGraphAgent, streamGraphAgent, type GraphStreamEvent } from "../api/stream";
import { ApiError } from "../api/client";

export interface GraphRun {
  id: string;
  question: string;
  steps: AgentStep[];
  answer: string | null;
  terminatedReason: string | null;
  llmCalls: number;
  totalCostUsd: number;
  status: "running" | "awaiting_approval" | "done" | "error";
  threadId: string | null;
  proposedAnswer: string | null;
}

export interface UseGraphAgentResult {
  runs: GraphRun[];
  input: string;
  setInput: (value: string) => void;
  isLoading: boolean;
  error: string | null;
  send: () => Promise<void>;
  decide: (runId: string, decision: "approve" | "reject") => Promise<void>;
  clearError: () => void;
}

let nextId = 0;
function runId(): string {
  nextId += 1;
  return `grun-${nextId}`;
}

function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    return err.message;
  }
  return err instanceof Error ? err.message : "Graph agent request failed";
}

function stepsFrom(data: Record<string, unknown>): AgentStep[] {
  const steps = data.steps;
  return Array.isArray(steps) ? (steps as AgentStep[]) : [];
}

/**
 * Graph agent state hook: streams ``POST /agent/graph/stream`` node events,
 * handles approval interrupts, and resumes via ``/agent/graph/resume``.
 */
export function useGraphAgent(): UseGraphAgentResult {
  const [runs, setRuns] = useState<GraphRun[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const patchRun = useCallback((id: string, patch: Partial<GraphRun>) => {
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
        threadId: null,
        proposedAnswer: null,
      },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;

    const onEvent = (event: GraphStreamEvent) => {
      switch (event.type) {
        case "node": {
          const steps = stepsFrom(event.data);
          if (steps.length > 0) {
            setRuns((prev) =>
              prev.map((r) => (r.id === id ? { ...r, steps } : r)),
            );
          }
          break;
        }
        case "interrupt":
          patchRun(id, {
            status: "awaiting_approval",
            threadId: event.threadId,
            proposedAnswer: String(event.payload.answer ?? ""),
          });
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
      await streamGraphAgent(question, { signal: controller.signal, onEvent });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        // leave status as-is (may be awaiting approval)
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

  const decide = useCallback(
    async (runIdToDecide: string, decision: "approve" | "reject") => {
      const run = runs.find((r) => r.id === runIdToDecide);
      if (!run?.threadId) {
        return;
      }
      setError(null);
      try {
        const result: AgentDone = await resumeGraphAgent(run.threadId, decision);
        patchRun(runIdToDecide, {
          answer: result.answer,
          terminatedReason: result.terminated_reason,
          llmCalls: result.llm_calls,
          totalCostUsd: result.total_cost_usd,
          steps: result.steps,
          status: "done",
          proposedAnswer: null,
        });
      } catch (err) {
        setError(errorMessage(err));
      }
    },
    [runs, patchRun],
  );

  const clearError = useCallback(() => setError(null), []);

  return { runs, input, setInput, isLoading, error, send, decide, clearError };
}
```

### File: `web/src/components/GraphAgentPanel.tsx`

```typescript
import { useEffect, useRef } from "react";

import { useGraphAgent } from "../hooks/useGraphAgent";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { Card } from "./Card";
import { EmptyState } from "./EmptyState";
import { Skeleton } from "./Skeleton";

/**
 * LangGraph agent panel (Day 15): streams node-level events, shows the
 * decision log, and pauses for human approval — resumable from checkpoint.
 */
export function GraphAgentPanel({ title = "Atlas Agent v2 (LangGraph)" }: { title?: string }) {
  const { runs, input, setInput, isLoading, error, send, decide, clearError } =
    useGraphAgent();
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
            title="Ask the graph agent to solve a task"
            description="Explicit state graph with checkpointing — approve or reject its answer."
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
                  {step.observation ? (
                    <p className="text-gray-600 whitespace-pre-wrap">
                      Observation: {step.observation}
                    </p>
                  ) : null}
                  {step.error ? <p className="text-red-600">Error: {step.error}</p> : null}
                </div>
              ))}
              {run.status === "running" && run.steps.length === 0 ? (
                <Skeleton className="h-8 w-2/3" />
              ) : null}
              {run.status === "awaiting_approval" ? (
                <div className="rounded bg-amber-50 border border-amber-200 p-2 text-sm space-y-2">
                  <p className="font-semibold text-text">Approval required</p>
                  <p className="text-text whitespace-pre-wrap">{run.proposedAnswer}</p>
                  <div className="flex gap-2">
                    <Button onClick={() => void decide(run.id, "approve")}>Approve</Button>
                    <Button variant="ghost" onClick={() => void decide(run.id, "reject")}>
                      Reject
                    </Button>
                  </div>
                </div>
              ) : null}
              {run.answer !== null && run.status === "done" ? (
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
        <label htmlFor="graph-agent-input" className="sr-only">
          Ask the graph agent
        </label>
        <input
          id="graph-agent-input"
          type="text"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Ask the graph agent to solve a task…"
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
import { useState } from "react";

import { AgentPanel } from "../components/AgentPanel";
import { GraphAgentPanel } from "../components/GraphAgentPanel";

type Tab = "react" | "graph";

/** Agent page: the hand-written ReAct agent and the LangGraph agent (Day 15). */
export function AgentPage() {
  const [tab, setTab] = useState<Tab>("react");
  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <div className="flex gap-2" role="tablist" aria-label="Agent version">
        <button
          role="tab"
          aria-selected={tab === "react"}
          onClick={() => setTab("react")}
          className={`rounded-md px-3 py-1.5 text-sm font-medium ${
            tab === "react"
              ? "bg-primary text-white"
              : "bg-surface text-text border border-gray-200"
          }`}
        >
          ReAct (v1)
        </button>
        <button
          role="tab"
          aria-selected={tab === "graph"}
          onClick={() => setTab("graph")}
          className={`rounded-md px-3 py-1.5 text-sm font-medium ${
            tab === "graph"
              ? "bg-primary text-white"
              : "bg-surface text-text border border-gray-200"
          }`}
        >
          LangGraph (v2)
        </button>
      </div>
      {tab === "react" ? <AgentPanel /> : <GraphAgentPanel />}
    </div>
  );
}
```

### File: `tests/test_agent_graph.py`

```python
"""Tests for the LangGraph agent: state graph, retry branch, checkpoint resume."""

import asyncio
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from atlas_copilot.agent import AgentTools
from atlas_copilot.agent.graph import build_agent_graph, stream_graph_events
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
    model = "fake-model"

    def __init__(self, outputs: list[str]) -> None:
        self._outputs = outputs
        self.calls = 0

    async def complete(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        return await self.complete_chat(prompt, max_tokens=max_tokens)

    async def complete_chat(self, prompt: str, *, max_tokens: int) -> LLMCompletion:
        self.calls += 1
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


def _tools(tmp_path: Path) -> AgentTools:
    store = VectorStore(tmp_path / "v", embedding_function=HashEmbeddingFunction())
    corpus = _corpus()
    from atlas_copilot.rag import chunk_corpus

    store.upsert_chunks(chunk_corpus(corpus))
    return AgentTools(store, corpus)


def _graph(
    tmp_path: Path, outputs: list[str], **kwargs: object
) -> tuple[Any, FakeProvider, MemorySaver]:
    provider = FakeProvider(outputs)
    llm = LLMClient(provider, Settings(), TelemetryStore())
    saver = MemorySaver()
    graph = build_agent_graph(
        llm,
        _tools(tmp_path),
        Settings(),
        checkpointer=saver,
        **kwargs,  # type: ignore[arg-type]
    )
    return graph, provider, saver


def _initial(question: str = "vpn renewal?") -> dict[str, Any]:
    return {
        "question": question,
        "observations": [],
        "steps": [],
        "llm_calls": 0,
        "cost_before": 0.0,
        "pending_action": None,
        "consecutive_failures": 0,
        "answer": None,
        "terminated_reason": None,
        "thread_id": "t1",
    }


class TestGraphRun:
    def test_action_then_interrupt_then_approve(self, tmp_path: Path) -> None:
        graph, provider, _ = _graph(
            tmp_path,
            [
                'Thought: search.\nAction: knowledge_search\nAction Input: {"query": "vpn"}',
                "Thought: done.\nFinal Answer: Renew monthly.",
            ],
        )
        config = {"configurable": {"thread_id": "t1"}}
        final = asyncio.run(graph.ainvoke(_initial(), config))
        # Paused at the confirm node awaiting approval.
        assert final.get("__interrupt__")
        assert final["answer"] == "Renew monthly."
        assert provider.calls == 2

        resumed = asyncio.run(graph.ainvoke(Command(resume="approve"), config))
        assert resumed["terminated_reason"] == "final_answer"
        assert resumed["answer"] == "Renew monthly."
        assert len(resumed["steps"]) == 2

    def test_reject_sends_back_to_think(self, tmp_path: Path) -> None:
        graph, provider, _ = _graph(
            tmp_path,
            [
                "Thought: first.\nFinal Answer: Wrong answer.",
                "Thought: retry.\nFinal Answer: Right answer.",
            ],
        )
        config = {"configurable": {"thread_id": "t2"}}
        asyncio.run(graph.ainvoke(_initial(), config))
        resumed = asyncio.run(graph.ainvoke(Command(resume="reject"), config))
        # Reject → back to think → second Final Answer → confirm again.
        assert resumed.get("__interrupt__")
        assert resumed["answer"] == "Right answer."
        assert provider.calls == 2
        done = asyncio.run(graph.ainvoke(Command(resume="approve"), config))
        assert done["terminated_reason"] == "final_answer"
        assert done["answer"] == "Right answer."

    def test_tool_failure_retry_branch(self, tmp_path: Path) -> None:
        graph, _, _ = _graph(
            tmp_path,
            [
                "Thought: bad tool.\nAction: nope\nAction Input: {}",
                "Thought: bad again.\nAction: nope\nAction Input: {}",
            ],
        )
        config = {"configurable": {"thread_id": "t3"}}
        final = asyncio.run(graph.ainvoke(_initial(), config))
        # Two consecutive tool failures → tool_failures termination.
        assert final["terminated_reason"] == "tool_failures"
        assert "repeated tool failures" in final["answer"]

    def test_max_steps_termination(self, tmp_path: Path) -> None:
        graph, _, _ = _graph(
            tmp_path,
            ['Thought: search.\nAction: knowledge_search\nAction Input: {"query": "vpn"}'],
            max_steps=2,
        )
        config = {"configurable": {"thread_id": "t4"}}
        final = asyncio.run(graph.ainvoke(_initial(), config))
        assert final["terminated_reason"] == "max_steps"

    def test_unparseable_retries_llm(self, tmp_path: Path) -> None:
        graph, provider, _ = _graph(
            tmp_path,
            [
                "garbage output",
                "Thought: ok.\nFinal Answer: Done.",
            ],
        )
        config = {"configurable": {"thread_id": "t5"}}
        final = asyncio.run(graph.ainvoke(_initial(), config))
        assert final.get("__interrupt__")
        assert provider.calls == 2
        assert final["steps"][0]["action"] == "unparseable"


class TestGraphStreaming:
    def test_stream_events(self, tmp_path: Path) -> None:
        graph, _, _ = _graph(
            tmp_path,
            [
                'Thought: search.\nAction: knowledge_search\nAction Input: {"query": "vpn"}',
                "Thought: done.\nFinal Answer: Renew monthly.",
            ],
        )

        async def collect() -> list[dict[str, Any]]:
            return [
                event async for event in stream_graph_events(graph, "vpn renewal?", thread_id="t6")
            ]

        events = asyncio.run(collect())
        types = [e["type"] for e in events]
        assert "node" in types
        assert "interrupt" in types
        assert "done" not in types  # paused for approval
        node_names = {e["node"] for e in events if e["type"] == "node"}
        assert {"think", "act"} <= node_names


class TestGraphEndpoints:
    def _setup(self, tmp_path: Path, outputs: list[str]) -> None:
        state = app.state.atlas
        provider = FakeProvider(outputs)
        state.llm_client = LLMClient(provider, Settings(), TelemetryStore())
        state.agent_tools = _tools(tmp_path)
        state.agent_checkpointer = MemorySaver()

    def test_graph_endpoint_interrupt_and_resume(self, tmp_path: Path) -> None:
        with TestClient(app) as client:
            self._setup(
                tmp_path,
                [
                    'Thought: search.\nAction: knowledge_search\nAction Input: {"query": "vpn"}',
                    "Thought: done.\nFinal Answer: Renew monthly.",
                ],
            )
            resp = client.post("/agent/graph", json={"question": "vpn renewal?"})
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "interrupted"
            thread_id = data["thread_id"]

            resumed = client.post(
                "/agent/graph/resume",
                json={"thread_id": thread_id, "decision": "approve"},
            )
            assert resumed.status_code == 200
            rdata = resumed.json()
            assert rdata["status"] == "done"
            assert rdata["result"]["answer"] == "Renew monthly."
            assert rdata["result"]["terminated_reason"] == "final_answer"

    def test_graph_stream_endpoint(self, tmp_path: Path) -> None:
        with TestClient(app) as client:
            self._setup(
                tmp_path,
                [
                    'Thought: search.\nAction: knowledge_search\nAction Input: {"query": "vpn"}',
                    "Thought: done.\nFinal Answer: Renew monthly.",
                ],
            )
            resp = client.post("/agent/graph/stream", json={"question": "vpn?"})
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        assert "event: node" in resp.text
        assert "event: interrupt" in resp.text

    def test_graph_no_llm_503(self) -> None:
        with TestClient(app) as client:
            state = app.state.atlas
            state.llm_client = None
            resp = client.post("/agent/graph", json={"question": "hi"})
        assert resp.status_code == 503
```
