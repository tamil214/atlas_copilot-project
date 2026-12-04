import { useCallback, useState } from "react";

import { askQuestion } from "../api/ask";
import type { AskResponse, CitationOut } from "../api/schema-types";

export interface AskMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: CitationOut[];
  grounded: boolean;
}

export interface UseAskResult {
  messages: AskMessage[];
  input: string;
  setInput: (value: string) => void;
  isLoading: boolean;
  error: string | null;
  send: () => Promise<void>;
  clearError: () => void;
}

let nextId = 0;
function messageId(): string {
  nextId += 1;
  return `m${nextId}`;
}

/**
 * Grounded Q&A state hook: sends questions to POST /ask and keeps the
 * conversation with citations. Errors are surfaced, not thrown.
 */
export function useAsk(): UseAskResult {
  const [messages, setMessages] = useState<AskMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const send = useCallback(async () => {
    const question = input.trim();
    if (!question || isLoading) {
      return;
    }
    setError(null);
    setIsLoading(true);
    setInput("");
    setMessages((prev) => [
      ...prev,
      { id: messageId(), role: "user", content: question, citations: [], grounded: false },
    ]);
    try {
      const result: AskResponse = await askQuestion(question);
      setMessages((prev) => [
        ...prev,
        {
          id: messageId(),
          role: "assistant",
          content: result.answer,
          citations: result.citations,
          grounded: result.grounded,
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ask failed");
      setMessages((prev) => prev.slice(0, -1)); // roll back the optimistic user message
      setInput(question);
    } finally {
      setIsLoading(false);
    }
  }, [input, isLoading]);

  const clearError = useCallback(() => setError(null), []);

  return { messages, input, setInput, isLoading, error, send, clearError };
}
