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
