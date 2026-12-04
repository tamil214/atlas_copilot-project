# Day 7 — State, Effects, Forms & Custom Hooks: The Chat Panel

> **Evolving Project:** Atlas Copilot.
> **Module:** M2 — React & Full-Stack Integration.
> **Goal:** Build the Atlas Copilot chat panel — controlled input, validation, optimistic send with rollback, loading/error states — with the logic extracted into a reusable `useChat` custom hook.
> **Prerequisites:** [Day 6 — React Foundations](day-06-react-foundations.md) (component library this panel is built from)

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

Day 6 gave Atlas Copilot a face — a component library and layout shell. Day 7 makes it **interactive**:

- **Local state modelling** — what the chat panel knows (`messages`, `input`, `isSending`, `error`) and what it derives.
- **Controlled inputs & forms** — the input's value lives in state; submission is validated before anything is sent.
- **Optimistic UI** — the user's message appears instantly, before the (simulated) backend responds.
- **Rollback on failure** — if the send fails, the optimistic message is removed, the draft is restored, and an error is shown.
- **Custom hooks** — extracting all of that behaviour into `useChat`, independent of any UI, so it can be tested and reused.
- **Effects & cleanup** — the one effect the panel really needs (auto-scroll) and why most chat logic needs none.

### Why is this topic important?

Chat is the heart of a copilot. The difference between a toy and a product is **how state behaves under failure**: does the user's message vanish? Does the input clear before the send succeeds? Does a slow network leave the UI stuck? Today you answer those questions deliberately, in one reusable hook, before the real API makes everything more complicated.

### Where is it used in real-world applications?

- Every chat product (ChatGPT, Slack, Intercom) uses optimistic send + rollback.
- Custom hooks are the standard way to share stateful logic in React (data fetching, forms, websockets).
- "Derive, don't store" is the core React state principle — storing derived values causes bugs.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| React components & props | Day 6 | Yes — `ChatPanel` composes Day 6 components |
| `useState` | State in a component | Yes — the hook is built on it |
| TypeScript interfaces | Day 6 | Yes — `ChatMessage`, `UseChatOptions` |
| Async/await & Promises | Day 5 (`httpx`, async FastAPI) | Yes — `sendMessage` returns `Promise<string>` |
| Controlled vs uncontrolled inputs | New — explained below | Yes |
| Custom hooks (`useX`) | New — explained below | Yes |
| `useEffect` & cleanup | New — explained below | Yes |
| Optimistic UI / rollback | New — explained below | Yes |

**Quick refresher — what is state?**

State is data that, when it changes, causes React to re-render the component. `const [messages, setMessages] = useState<ChatMessage[]>([])` — `messages` is the current value, `setMessages` updates it.

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Model the minimum state a chat panel needs and identify what can be derived.
2. Build a controlled input with validation and submission states.
3. Implement optimistic send and rollback on failure.
4. Extract the behaviour into a reusable `useChat` custom hook.
5. Explain which effects the panel needs and what must be cleaned up on unmount.
6. Write behaviour-focused tests (send, loading, failure) with `renderHook`.
7. Explain why `useChat` takes a `sendMessage` function instead of calling the API itself.

---

## 4. Concept-by-Concept Explanation

### 4.1 Minimum state vs derived state

The guiding question: **what is the minimum state the chat panel needs, and what can be derived rather than stored?**

The panel needs exactly four pieces of state:

| State | Type | Purpose |
|---|---|---|
| `messages` | `ChatMessage[]` | The conversation history |
| `input` | `string` | The current draft in the text box |
| `isSending` | `boolean` | Whether a send is in flight |
| `error` | `string \| null` | The last failure/validation message |

Everything else is **derived**:

- "Is the send button disabled?" → derived from `input.trim()` and `isSending` — not stored.
- "How many messages?" → `messages.length` — not stored.
- "Is this message still sending?" → `message.status === "sending"` — stored per message, because each message has its own lifecycle.

**Rule:** if you can compute a value from existing state during render, compute it. Storing derived values creates two sources of truth that can disagree.

### 4.2 Controlled inputs

A **controlled input** is one whose value is owned by React state:

```tsx
const [input, setInput] = useState("");
<input value={input} onChange={(e) => setInput(e.target.value)} />
```

React is the single source of truth: every keystroke flows state → input. This lets you validate, transform, or block input before it ever reaches the DOM. An **uncontrolled** input lets the DOM own the value (`defaultValue`, refs) — fine for simple cases, wrong for forms with validation.

### 4.3 Forms and submission

A chat panel is a form. Submission goes through `onSubmit` on a `<form>`, which:

1. Calls `event.preventDefault()` — stops the browser's default page reload.
2. Validates the draft (non-empty, length cap).
3. Only then sends.

Validation errors are **state** (`error`), shown in the UI, and the send is aborted. The send button is also disabled when the draft is empty — but the hook still validates, because the button is not the only way to submit (Enter key, programmatic calls).

### 4.4 Optimistic UI

Users expect a message to appear **the moment they hit send** — not after a network round-trip. **Optimistic UI** renders the expected result immediately and reconciles when the real response arrives:

1. Append the user message with `status: "sending"`.
2. Clear the input, set `isSending = true`.
3. Await `sendMessage(content)`.
4. On success: mark the user message `"sent"`, append the assistant reply.
5. On failure: **rollback** (see below).

The `status` field on each message is what lets the UI show "Sending…" under the optimistic bubble.

### 4.5 Rollback on failure

If the send fails, the optimistic message was a lie — the server never saw it. **Rollback** undoes it:

- Remove the optimistic user message from `messages`.
- Restore the draft into `input` so the user doesn't lose what they typed.
- Set `error` so the UI can show what happened.
- Reset `isSending` in a `finally` block so the UI never gets stuck.

The alternative — keeping the failed message with a "Failed" badge and a retry button — is also valid (Slack does this). Rollback is simpler and was chosen here; the guide's exercises ask you to implement the badge variant.

### 4.6 Custom hooks

A **custom hook** is a function whose name starts with `use` that calls other hooks. It lets you extract stateful logic from components:

```ts
export function useChat({ sendMessage }: UseChatOptions): UseChatResult {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  // ... all the send/rollback logic ...
  return { messages, input, setInput, isSending, error, send, clearError };
}
```

Rules of hooks apply: hooks are called at the top level of the custom hook, in the same order every render. The payoff: `useChat` contains **zero JSX** — it can be tested with `renderHook` and reused by any UI (panel, modal, voice interface).

### 4.7 Dependency injection via `sendMessage`

`useChat` does **not** call the API. It receives a `sendMessage: (content: string) => Promise<string>` function. Today `App.tsx` passes a mock that echoes after 800 ms; tomorrow it will pass a function that calls `POST /summarize` or a chat endpoint. This is **dependency injection**: the hook owns the *state machine*, the caller owns the *transport*. It also makes failure testing trivial — inject a function that throws.

### 4.8 Effects and cleanup

An **effect** (`useEffect`) runs after render, for things that must synchronize with the outside world: subscriptions, timers, DOM measurements, scrolling.

The chat panel needs exactly **one** effect: auto-scroll to the newest message when `messages.length` or `isSending` changes:

```tsx
useEffect(() => {
  bottomRef.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
}, [messages.length, isSending]);
```

- **Dependency array** `[messages.length, isSending]` — the effect re-runs only when those change, not on every render.
- **Cleanup**: this effect needs none — scrolling is idempotent. Cleanup matters for subscriptions/timers (`return () => clearInterval(id)`). The hook itself needs **no effects at all** — a good sign that the state logic is pure.
- `scrollIntoView?.()` uses optional call because jsdom (the test environment) doesn't implement it.

### 4.9 The `sendMessageRef` pattern

`send` is a `useCallback` that depends on `input`. If it also depended on `sendMessage`, every new function identity from the parent would recreate `send`. Instead the hook keeps the latest `sendMessage` in a ref, updated by an effect:

```ts
const sendMessageRef = useRef(sendMessage);
useEffect(() => {
  sendMessageRef.current = sendMessage;
}, [sendMessage]);
```

`send` then reads `sendMessageRef.current(...)` — always the latest transport, never a stale closure.

---

## 5. Syntax and Code Examples

### 5.1 The `ChatMessage` type

```ts
export interface ChatMessage {
  id: string;
  role: MessageRole;        // "user" | "assistant" (from MessageBubble)
  content: string;
  status: "sending" | "sent";
  createdAt: number;
}
```

### 5.2 The hook's public API

```ts
export interface UseChatOptions {
  sendMessage: (content: string) => Promise<string>;
}

export interface UseChatResult {
  messages: ChatMessage[];
  input: string;
  setInput: (value: string) => void;
  isSending: boolean;
  error: string | null;
  send: () => Promise<void>;
  clearError: () => void;
}
```

### 5.3 The send flow (annotated)

```ts
const send = useCallback(async () => {
  const content = input.trim();
  if (!content) { setError("Message cannot be empty."); return; }        // 1. validate
  if (content.length > CHAT_MAX_LENGTH) { setError("..."); return; }    // 2. validate

  const userMessage: ChatMessage = { id: nextId(), role: "user",
    content, status: "sending", createdAt: Date.now() };
  setMessages((prev) => [...prev, userMessage]);   // 3. optimistic append
  setInput("");                                    // 4. clear draft
  setError(null);
  setIsSending(true);

  try {
    const reply = await sendMessageRef.current(content);   // 5. await transport
    setMessages((prev) => [                               // 6. reconcile
      ...prev.map((m) => (m.id === userMessage.id ? { ...m, status: "sent" as const } : m)),
      { id: nextId(), role: "assistant", content: reply, status: "sent", createdAt: Date.now() },
    ]);
  } catch (err) {
    setMessages((prev) => prev.filter((m) => m.id !== userMessage.id));  // 7. rollback
    setInput(content);                                                   // 8. restore draft
    setError(err instanceof Error ? err.message : "Failed to send message. Please try again.");
  } finally {
    setIsSending(false);                                  // 9. always reset
  }
}, [input]);
```

### 5.4 Testing a hook with `renderHook`

```ts
import { act, renderHook } from "@testing-library/react";

const { result } = renderHook(() => useChat({ sendMessage: async (c) => `reply:${c}` }));

act(() => result.current.setInput("hello"));
await act(async () => {
  await result.current.send();
});

expect(result.current.messages).toHaveLength(2);
```

`renderHook` mounts the hook in a real React component; `act` flushes state updates; `result.current` is the hook's return value after each render.

---

## 6. Practical Implementation

### Project structure (additions)

```
web/src/
├── hooks/
│   ├── useChat.ts              # the custom hook (UI-independent)
│   ├── index.ts                # barrel export
│   └── __tests__/
│       └── useChat.test.ts     # behaviour tests via renderHook
├── components/
│   ├── ChatPanel.tsx           # the chat UI (consumes useChat)
│   └── __tests__/
│       └── ChatPanel.test.tsx  # component tests
└── App.tsx                     # wires ChatPanel with a mock sendMessage
```

### Step-by-step

1. **Define the types** — `ChatMessage`, `UseChatOptions`, `UseChatResult` in `useChat.ts`.
2. **Implement `useChat`** — four `useState`s, the `sendMessageRef` effect, `send` (`useCallback`), `clearError`.
3. **Build `ChatPanel`** — header, scrollable message log (`role="log"`, `aria-live="polite"`), error banner (`role="alert"`), form with controlled input + `Button isLoading`.
4. **Add the auto-scroll effect** — `useEffect` on `[messages.length, isSending]`, guarded `scrollIntoView?.()`.
5. **Wire `App.tsx`** — `mockSendMessage` (`useCallback`, 800 ms delay, `simulateFailure` toggle), pass to `<ChatPanel sendMessage={...} />`.
6. **Test the hook** — send, in-flight state, empty validation, rollback, clearError.
7. **Test the panel** — send flow, failure rollback, disabled button, empty state.
8. **Run gates** — `npm run lint`, `npm test`, `npm run build`.

### Build & verify commands

```powershell
cd web
npm run lint      # oxlint → 0 warnings, 0 errors
npm test          # vitest → 31 passed (10 files)
npm run build     # tsc -b && vite build → dist/
npm run dev       # → http://localhost:5173 (try the "Simulate send failure" toggle)
```

---

## 7. Real-World Use Cases

- **ChatGPT / Copilot panels** — optimistic send is why messages feel instant.
- **Slack / Teams** — keep the failed message with a retry badge instead of rollback; same state machine, different failure UX.
- **E-commerce checkout** — optimistic quantity updates with rollback on payment failure.
- **Offline-first apps** — queue sends locally, reconcile when the network returns (a later-day extension of today's hook).
- **Reusable data hooks** — `useChat` is the same pattern as `useQuery`/`useMutation`: state machine in a hook, transport injected.

---

## 8. Hands-on Exercises

1. **Failed-message badge** — instead of rollback, keep the user message with `status: "failed"`, show a "Failed — retry" badge, and add a `retry(messageId)` function to `useChat`. Update tests.
2. **Character counter** — show `input.length / CHAT_MAX_LENGTH` under the input and block typing beyond the cap.
3. **Multiple conversations** — add a `conversationId` to `useChat` options and key messages by it, so switching chats doesn't mix history.
4. **Typing indicator** — simulate the assistant "typing" for 500 ms before the reply arrives; add `isTyping` derived from `isSending` and message count.
5. **Persist to localStorage** — add an effect that saves `messages` to `localStorage` and a cleanup-free load on mount; discuss why this effect needs no cleanup but a `beforeunload` handler would.
6. **Wire the real API** — replace `mockSendMessage` with a `fetch` to `POST /summarize` (Day 5) and handle 4xx/5xx as failures.

---

## 9. Mini Project / Daily Assignment

**Deliverable:** the chat panel + `useChat` hook as implemented in §16, with all gates green.

**Acceptance criteria:**

- Controlled input with validation (empty + max length).
- Optimistic send: user message appears immediately with a "Sending…" indicator.
- Success: assistant reply appended, user message marked sent.
- Failure: optimistic message rolled back, draft restored, error shown, `isSending` reset.
- `useChat` contains no JSX and is tested via `renderHook`.
- `ChatPanel` tested via Testing Library (behaviour, not structure).
- `npm run lint`, `npm test` (31 tests), `npm run build` all pass.

---

## 10. Interview Preparation

**Q: What is the minimum state for a chat panel?**
A: `messages`, `input`, `isSending`, `error`. Everything else (button disabled state, message count, per-message sending status) is derived or stored per message.

**Q: What is optimistic UI and why use it?**
A: Render the expected result immediately, reconcile on response. It makes the UI feel instant; the cost is you must handle rollback on failure.

**Q: What happens to an optimistic message when the send fails?**
A: Two valid designs: rollback (remove it, restore the draft, show an error) or keep it with a failed badge + retry. We chose rollback; Slack chooses the badge.

**Q: Why a custom hook instead of putting logic in the component?**
A: Reusability and testability. `useChat` has no JSX, so it can be tested with `renderHook` and reused by any UI. Components own rendering; hooks own behaviour.

**Q: Why does `useChat` take `sendMessage` instead of calling the API?**
A: Dependency injection — the hook owns the state machine, the caller owns the transport. It makes the hook UI- and backend-agnostic and makes failure testing trivial.

**Q: Which effects does the panel need, and what needs cleanup?**
A: One: auto-scroll on new messages. No cleanup needed (scrolling is idempotent). Cleanup is required for subscriptions/timers. The hook itself needs no effects.

**Q: What is a controlled input?**
A: An input whose value is owned by React state (`value={input} onChange={...}`), making React the single source of truth and enabling validation before submission.

**Q: What is the `sendMessageRef` pattern for?**
A: Keeps the latest `sendMessage` in a ref so `send` (a `useCallback` depending only on `input`) never calls a stale closure, without recreating `send` on every parent render.

---

## 11. Common Mistakes and Best Practices

| Mistake | Why it hurts | Fix |
|---|---|---|
| Storing derived state (e.g. `isEmpty`, `messageCount`) | Two sources of truth; they drift | Compute during render |
| Clearing the input only after success | User sees their text vanish on failure | Clear optimistically; restore on rollback |
| Not resetting `isSending` on failure | UI stuck in "sending" forever | `finally { setIsSending(false) }` |
| Calling the API inside the hook | Hook becomes backend-coupled, untestable | Inject `sendMessage` |
| Missing `event.preventDefault()` in `onSubmit` | Page reloads on every send | Always prevent default in form submit |
| Putting logic in the component | Can't reuse or test in isolation | Extract to `useChat` |
| Forgetting cleanup for timers/subscriptions | Memory leaks, state updates after unmount | Return cleanup from `useEffect` |
| Testing component structure (class names, DOM depth) | Brittle tests | Test behaviour: roles, text, user events |

**Best practices:**

- Validate in the hook, not only in the UI — the button is not the only submit path.
- Use functional updates (`setMessages((prev) => ...)`) when the new state depends on the old.
- Give every message a stable `id` (never use array index as key).
- Use `role="log"` + `aria-live="polite"` for the message list and `role="alert"` for errors.

---

## 12. Daily Revision

- [ ] I can list the four pieces of state the chat panel needs and three things that are derived.
- [ ] I can explain optimistic send and rollback in one sentence each.
- [ ] I can explain why `useChat` takes `sendMessage` instead of calling the API.
- [ ] I can explain the `sendMessageRef` pattern and when it matters.
- [ ] I can name the one effect the panel needs and why it needs no cleanup.
- [ ] I can write a `renderHook` test for a custom hook.
- [ ] I know the difference between controlled and uncontrolled inputs.
- [ ] I ran `npm run lint`, `npm test`, `npm run build` and all passed.

---

## 13. Self-Assessment

| Question | Confidence (1–5) |
|---|---|
| Minimum state vs derived state | |
| Controlled inputs & form validation | |
| Optimistic UI & rollback | |
| Custom hooks & rules of hooks | |
| Effects, dependency arrays & cleanup | |
| Dependency injection (`sendMessage`) | |
| Testing hooks with `renderHook` | |

**If any score is ≤ 3:** re-read §4 of this guide, then redo the matching exercise in §8.

---

## 14. End-of-Day Completion Checklist

- [ ] `web/src/hooks/useChat.ts` implemented (no JSX).
- [ ] `web/src/components/ChatPanel.tsx` implemented.
- [ ] `web/src/App.tsx` wires `ChatPanel` with a mock `sendMessage` + failure toggle.
- [ ] `web/src/hooks/__tests__/useChat.test.ts` — 5 tests.
- [ ] `web/src/components/__tests__/ChatPanel.test.tsx` — 4 tests.
- [ ] `npm run lint` → 0 warnings, 0 errors.
- [ ] `npm test` → 31 passed (10 files).
- [ ] `npm run build` → clean.
- [ ] Python gates unchanged: ruff/mypy clean, 59 passed, ≥ 80% coverage.
- [ ] `README.md` + `web/README.md` updated.
- [ ] This guide's §16 source listing matches the code.
- [ ] Assignment zip created; changes committed and pushed.

---

## 15. Machine-Independent Development & Reproducibility

Day 7 adds **no new dependencies** — everything uses packages installed on Day 6 (`react`, `@testing-library/react`, `@testing-library/user-event`, `vitest`). Reproducibility is unchanged:

- `web/package.json` + `web/package-lock.json` are committed; `npm install` reproduces the exact toolchain.
- `node_modules/` and `web/dist/` remain gitignored.
- No environment variables, no API keys, no network calls in tests — the mock `sendMessage` is deterministic.
- The hook is transport-agnostic, so wiring the real API later requires no changes to `useChat` or its tests.

**New-machine setup (unchanged from Day 6):**

```powershell
git clone https://github.com/tamil214/atlas_copilot-project.git
cd atlas_copilot-project
uv sync
cd web; npm install; npm test; npm run build
```

---

## 16. Complete Source Code Listing

### File: `web/src/hooks/useChat.ts`

```ts
import { useCallback, useEffect, useRef, useState } from "react";

import type { MessageRole } from "../components/MessageBubble";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  status: "sending" | "sent";
  createdAt: number;
}

export const CHAT_MAX_LENGTH = 2000;

let idCounter = 0;

function nextId(): string {
  idCounter += 1;
  return `msg-${Date.now()}-${idCounter}`;
}

export interface UseChatOptions {
  sendMessage: (content: string) => Promise<string>;
}

export interface UseChatResult {
  messages: ChatMessage[];
  input: string;
  setInput: (value: string) => void;
  isSending: boolean;
  error: string | null;
  send: () => Promise<void>;
  clearError: () => void;
}

export function useChat({ sendMessage }: UseChatOptions): UseChatResult {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sendMessageRef = useRef(sendMessage);

  useEffect(() => {
    sendMessageRef.current = sendMessage;
  }, [sendMessage]);

  const send = useCallback(async () => {
    const content = input.trim();
    if (!content) {
      setError("Message cannot be empty.");
      return;
    }
    if (content.length > CHAT_MAX_LENGTH) {
      setError(`Message must be ${CHAT_MAX_LENGTH} characters or fewer.`);
      return;
    }

    const userMessage: ChatMessage = {
      id: nextId(),
      role: "user",
      content,
      status: "sending",
      createdAt: Date.now(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setError(null);
    setIsSending(true);

    try {
      const reply = await sendMessageRef.current(content);
      setMessages((prev) => [
        ...prev.map((m) => (m.id === userMessage.id ? { ...m, status: "sent" as const } : m)),
        {
          id: nextId(),
          role: "assistant",
          content: reply,
          status: "sent",
          createdAt: Date.now(),
        },
      ]);
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== userMessage.id));
      setInput(content);
      setError(err instanceof Error ? err.message : "Failed to send message. Please try again.");
    } finally {
      setIsSending(false);
    }
  }, [input]);

  const clearError = useCallback(() => setError(null), []);

  return { messages, input, setInput, isSending, error, send, clearError };
}
```

### File: `web/src/hooks/index.ts`

```ts
export { CHAT_MAX_LENGTH, useChat } from "./useChat";
export type { ChatMessage, UseChatOptions, UseChatResult } from "./useChat";
```

### File: `web/src/components/ChatPanel.tsx`

```tsx
import { useEffect, useRef, type FormEvent } from "react";

import { useChat, type UseChatOptions } from "../hooks/useChat";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { MessageBubble } from "./MessageBubble";
import { Skeleton } from "./Skeleton";

export interface ChatPanelProps extends UseChatOptions {
  title?: string;
  className?: string;
}

export function ChatPanel({ sendMessage, title = "Chat", className = "" }: ChatPanelProps) {
  const { messages, input, setInput, isSending, error, send, clearError } = useChat({ sendMessage });
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [messages.length, isSending]);

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void send();
  };

  return (
    <section
      aria-label={title}
      className={`bg-surface rounded-lg shadow flex flex-col max-h-[32rem] ${className}`}
    >
      <header className="px-4 py-3 border-b border-gray-200 flex items-center justify-between">
        <h2 className="text-lg font-semibold text-text">{title}</h2>
        <Badge variant="info">{messages.length} messages</Badge>
      </header>

      <div className="flex-1 overflow-y-auto p-4" role="log" aria-live="polite">
        {messages.length === 0 ? (
          <p className="text-sm text-gray-500 text-center py-8">No messages yet. Say hello!</p>
        ) : (
          messages.map((message) => (
            <div key={message.id}>
              <MessageBubble role={message.role} content={message.content} />
              {message.status === "sending" ? (
                <p className="text-xs text-gray-400 -mt-2 mb-3">Sending…</p>
              ) : null}
            </div>
          ))
        )}
        {isSending ? <Skeleton className="h-10 w-2/3" /> : null}
        <div ref={bottomRef} />
      </div>

      {error ? (
        <div
          role="alert"
          className="mx-4 mb-2 rounded-md bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700 flex items-center justify-between"
        >
          <span>{error}</span>
          <button type="button" onClick={clearError} className="text-xs text-red-700 hover:underline">
            Dismiss
          </button>
        </div>
      ) : null}

      <form onSubmit={onSubmit} className="border-t border-gray-200 p-3 flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Ask Atlas Copilot…"
          aria-label="Chat message"
          className="flex-1 rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/40"
        />
        <Button type="submit" isLoading={isSending} disabled={!input.trim()}>
          Send
        </Button>
      </form>
    </section>
  );
}
```

### File: `web/src/components/index.ts`

```ts
export { Badge } from "./Badge";
export type { BadgeProps, BadgeVariant } from "./Badge";
export { Button } from "./Button";
export type { ButtonProps, ButtonSize, ButtonVariant } from "./Button";
export { Card } from "./Card";
export type { CardProps } from "./Card";
export { ChatPanel } from "./ChatPanel";
export type { ChatPanelProps } from "./ChatPanel";
export { EmptyState } from "./EmptyState";
export type { EmptyStateProps } from "./EmptyState";
export { MessageBubble } from "./MessageBubble";
export type { MessageBubbleProps, MessageRole } from "./MessageBubble";
export { Modal } from "./Modal";
export type { ModalProps } from "./Modal";
export { Skeleton } from "./Skeleton";
export type { SkeletonProps } from "./Skeleton";
export { Toast } from "./Toast";
export type { ToastProps, ToastVariant } from "./Toast";
```

### File: `web/src/App.tsx`

```tsx
import { useCallback, useState } from "react";

import {
  Badge,
  Button,
  Card,
  ChatPanel,
  MessageBubble,
  Modal,
  Skeleton,
  Toast,
} from "./components";

export default function App() {
  const [showModal, setShowModal] = useState(false);
  const [showToast, setShowToast] = useState(false);
  const [simulateFailure, setSimulateFailure] = useState(false);

  const mockSendMessage = useCallback(
    async (content: string) => {
      await new Promise((resolve) => setTimeout(resolve, 800));
      if (simulateFailure) {
        throw new Error("Simulated send failure — the message was rolled back.");
      }
      return `Atlas (mock reply): "${content}" — backend wiring arrives in a later day.`;
    },
    [simulateFailure],
  );

  return (
    <div className="min-h-screen bg-surface-muted flex flex-col">
      <header className="bg-surface border-b border-gray-200 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-bold text-primary">Atlas Copilot</h1>
          <Badge variant="info">Day 7</Badge>
        </div>
        <nav className="flex gap-4 text-sm">
          <a href="#tickets" className="text-text hover:text-primary">
            Tickets
          </a>
          <a href="#documents" className="text-text hover:text-primary">
            Documents
          </a>
          <a href="#chat" className="text-text hover:text-primary">
            Chat
          </a>
        </nav>
      </header>

      <div className="flex flex-1">
        <aside className="w-64 bg-surface border-r border-gray-200 p-4 hidden md:block">
          <p className="text-sm font-semibold text-text mb-2">Filters</p>
          <ul className="text-sm text-gray-500 space-y-1">
            <li>• Open tickets</li>
            <li>• High severity</li>
            <li>• This week</li>
          </ul>
        </aside>

        <main className="flex-1 p-6 space-y-6">
          <Card title="Component showcase">
            <div className="flex flex-wrap gap-2 mb-4">
              <Button variant="primary" onClick={() => setShowToast(true)}>
                Show toast
              </Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="danger">Danger</Button>
              <Button variant="ghost">Ghost</Button>
            </div>
            <div className="flex gap-2 mb-4">
              <Badge variant="success">Active</Badge>
              <Badge variant="warning">Pending</Badge>
              <Badge variant="error">Failed</Badge>
              <Badge variant="info">New</Badge>
            </div>
            <MessageBubble role="user" content="Why is my VPN dropping?" />
            <MessageBubble
              role="assistant"
              content="Check the gateway logs and recent certificate renewals."
              citations={["DOC-1042"]}
            />
            <div className="mt-4">
              <Skeleton className="h-4 w-1/2" />
            </div>
          </Card>

          <div id="chat" className="space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-text">Chat</h2>
              <label className="flex items-center gap-2 text-sm text-gray-600">
                <input
                  type="checkbox"
                  checked={simulateFailure}
                  onChange={(event) => setSimulateFailure(event.target.checked)}
                />
                Simulate send failure
              </label>
            </div>
            <ChatPanel sendMessage={mockSendMessage} title="Atlas Copilot" />
          </div>

          <Button variant="secondary" onClick={() => setShowModal(true)}>
            Open modal
          </Button>
        </main>
      </div>

      <Modal isOpen={showModal} onClose={() => setShowModal(false)} title="About Atlas Copilot">
        <p className="text-sm text-gray-600">
          Day 7 chat panel demo — useChat hook with optimistic send and rollback on failure.
        </p>
      </Modal>

      {showToast ? (
        <Toast
          message="Ticket ingested successfully"
          variant="success"
          durationMs={4000}
          onDismiss={() => setShowToast(false)}
        />
      ) : null}
    </div>
  );
}
```

### File: `web/src/hooks/__tests__/useChat.test.ts`

```ts
import { act, renderHook } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

import { useChat } from "../useChat";

describe("useChat", () => {
  test("send appends user message optimistically, then the assistant reply", async () => {
    const sendMessage = vi.fn(async (content: string) => `reply:${content}`);
    const { result } = renderHook(() => useChat({ sendMessage }));

    act(() => result.current.setInput("hello"));
    await act(async () => {
      await result.current.send();
    });

    expect(sendMessage).toHaveBeenCalledWith("hello");
    expect(result.current.messages).toHaveLength(2);
    expect(result.current.messages[0]).toMatchObject({
      role: "user",
      content: "hello",
      status: "sent",
    });
    expect(result.current.messages[1]).toMatchObject({
      role: "assistant",
      content: "reply:hello",
      status: "sent",
    });
    expect(result.current.input).toBe("");
    expect(result.current.isSending).toBe(false);
    expect(result.current.error).toBeNull();
  });

  test("shows sending state while the request is in flight", async () => {
    let resolveReply!: (value: string) => void;
    const sendMessage = vi.fn(
      () =>
        new Promise<string>((resolve) => {
          resolveReply = resolve;
        }),
    );
    const { result } = renderHook(() => useChat({ sendMessage }));

    act(() => result.current.setInput("hi"));
    let sendPromise!: Promise<void>;
    act(() => {
      sendPromise = result.current.send();
    });

    expect(result.current.isSending).toBe(true);
    expect(result.current.messages).toHaveLength(1);
    expect(result.current.messages[0]?.status).toBe("sending");

    await act(async () => {
      resolveReply("done");
      await sendPromise;
    });

    expect(result.current.isSending).toBe(false);
    expect(result.current.messages).toHaveLength(2);
    expect(result.current.messages[0]?.status).toBe("sent");
  });

  test("rejects empty input with a validation error and no send", async () => {
    const sendMessage = vi.fn(async () => "unused");
    const { result } = renderHook(() => useChat({ sendMessage }));

    act(() => result.current.setInput("   "));
    await act(async () => {
      await result.current.send();
    });

    expect(sendMessage).not.toHaveBeenCalled();
    expect(result.current.error).toBe("Message cannot be empty.");
    expect(result.current.messages).toHaveLength(0);
    expect(result.current.isSending).toBe(false);
  });

  test("rolls back the optimistic message and restores input on failure", async () => {
    const sendMessage = vi.fn(async () => {
      throw new Error("network down");
    });
    const { result } = renderHook(() => useChat({ sendMessage }));

    act(() => result.current.setInput("doomed"));
    await act(async () => {
      await result.current.send();
    });

    expect(result.current.messages).toHaveLength(0);
    expect(result.current.input).toBe("doomed");
    expect(result.current.error).toBe("network down");
    expect(result.current.isSending).toBe(false);
  });

  test("clearError resets the error state", async () => {
    const sendMessage = vi.fn(async () => {
      throw new Error("boom");
    });
    const { result } = renderHook(() => useChat({ sendMessage }));

    act(() => result.current.setInput("x"));
    await act(async () => {
      await result.current.send();
    });
    expect(result.current.error).toBe("boom");

    act(() => result.current.clearError());
    expect(result.current.error).toBeNull();
  });
});
```

### File: `web/src/components/__tests__/ChatPanel.test.tsx`

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";

import { ChatPanel } from "../ChatPanel";

const echo = async (content: string) => `Echo: ${content}`;

describe("ChatPanel", () => {
  test("sends a message and shows user and assistant bubbles", async () => {
    const user = userEvent.setup();
    render(<ChatPanel sendMessage={echo} />);

    await user.type(screen.getByLabelText("Chat message"), "hello");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("hello")).toBeInTheDocument();
    expect(await screen.findByText("Echo: hello")).toBeInTheDocument();
    expect(screen.getByLabelText("Chat message")).toHaveValue("");
  });

  test("shows an error and rolls back the message on failure", async () => {
    const user = userEvent.setup();
    const failing = async () => {
      throw new Error("boom");
    };
    render(<ChatPanel sendMessage={failing} />);

    await user.type(screen.getByLabelText("Chat message"), "hi");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("boom");
    expect(screen.queryByText("hi")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Chat message")).toHaveValue("hi");
  });

  test("send button is disabled while the input is empty", () => {
    render(<ChatPanel sendMessage={echo} />);
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  });

  test("shows the empty state before any message is sent", () => {
    render(<ChatPanel sendMessage={echo} />);
    expect(screen.getByText("No messages yet. Say hello!")).toBeInTheDocument();
  });
});
```

### Build & verify commands

```powershell
# Front end (web/)
cd web
npm run lint      # oxlint → 0 warnings, 0 errors
npm test          # vitest → 31 passed (10 files)
npm run build     # tsc -b && vite build → dist/
npm run dev       # → http://localhost:5173

# Back end (repo root — unchanged)
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest     # → 59 passed, coverage ≥ 80%
```

### Line-by-line highlights

- `useChat` returns `{ messages, input, setInput, isSending, error, send, clearError }` — the component never touches `setMessages` directly; all state transitions live in the hook.
- `send` is a `useCallback` depending only on `[input]` — it reads the latest transport via `sendMessageRef.current`, so it never calls a stale closure.
- Optimistic append uses a functional update `setMessages((prev) => [...prev, userMessage])` — safe even if other updates are queued.
- Rollback is three steps: filter out the optimistic message, restore `input`, set `error` — and `finally` guarantees `isSending` resets on both paths.
- `ChatPanel` owns exactly one effect (auto-scroll) with a tight dependency array `[messages.length, isSending]`; `scrollIntoView?.()` is optional-called because jsdom doesn't implement it.
- `role="log"` + `aria-live="polite"` on the message list and `role="alert"` on the error banner make the panel screen-reader friendly; tests query by role, not by class.
- `renderHook` + `act` test the hook's behaviour directly; the in-flight test uses a manually-resolved promise to assert the `"sending"` status mid-flight.
- `App.tsx`'s `mockSendMessage` is the only place that knows about the "backend" — swapping it for a real `fetch` to `/summarize` changes nothing in `useChat` or its tests.
