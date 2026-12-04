import { StreamingChatPanel } from "../components/StreamingChatPanel";

/** Chat route — lazy-loaded so the streaming UI stays out of the main bundle. */
export function ChatPage() {
  return (
    <div className="space-y-2">
      <h2 className="text-lg font-semibold text-text">Chat</h2>
      <StreamingChatPanel title="Atlas Copilot" />
    </div>
  );
}
