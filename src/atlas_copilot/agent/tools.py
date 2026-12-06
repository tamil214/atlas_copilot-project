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
