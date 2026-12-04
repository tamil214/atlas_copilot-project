# Atlas Copilot — Web Client

React + TypeScript front end for Atlas Copilot, scaffolded with Vite and styled
with Tailwind CSS design tokens.

## Commands

```powershell
npm install      # install dependencies (package-lock.json is committed)
npm run dev      # dev server → http://localhost:5173
npm test         # vitest component + hook tests
npm run lint     # oxlint
npm run build    # tsc type-check + production bundle → dist/
npm run preview  # preview the production build
npm run gen:api  # regenerate openapi.json + src/api/schema.d.ts from the FastAPI app
```

## Full-stack slice (Day 8)

The client talks to the FastAPI service on `http://localhost:8000` by default
(override with `VITE_ATLAS_API_URL` in a gitignored `web/.env`). Run both:

```powershell
# terminal 1 (repo root)
uv run uvicorn atlas_copilot.api:app --reload

# terminal 2 (web/)
npm run dev
```

## Structure

- `src/tokens.ts` — design tokens (colors, spacing, radius, fonts); the single
  source of truth consumed by `tailwind.config.ts`.
- `src/components/` — typed, composable component library: `Button`, `Badge`,
  `Card`, `MessageBubble`, `Skeleton`, `Toast`, `Modal`, `EmptyState`,
  `ChatPanel`, `StreamingChatPanel`.
- `src/hooks/useChat.ts` — UI-independent chat state hook (Day 7): controlled
  input, validation, optimistic send with rollback.
- `src/hooks/useStreamingChat.ts` — SSE streaming chat hook (Day 8): token-by-
  token answers, stop/retry, status line, mid-stream failure handling.
- `src/api/` — typed API layer: `schema.d.ts` (generated from the backend's
  OpenAPI schema via `npm run gen:api`), `client.ts` (`openapi-fetch` +
  `ApiError`), `stream.ts` (SSE parser for `/chat/stream`), `queries.ts`
  (TanStack Query hooks).
- `src/App.tsx` — layout shell (header, sidebar, main) composing the library,
  the documents query, and the streaming chat panel.
- `src/components/__tests__/`, `src/hooks/__tests__/`, `src/api/__tests__/` —
  vitest + Testing Library specs.

Days 6–8 of the Evolving Project — see
`../learning-guides/day-06-react-foundations.md`,
`../learning-guides/day-07-state-effects-forms-hooks.md`, and
`../learning-guides/day-08-full-stack-streaming.md`.
