import { AgentPanel } from "../components/AgentPanel";

/** Agent page: the bounded ReAct agent with a live reasoning trace. */
export function AgentPage() {
  return (
    <div className="max-w-3xl mx-auto">
      <AgentPanel />
    </div>
  );
}
