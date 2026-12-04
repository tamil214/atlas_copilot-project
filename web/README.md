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
npm run check    # lint + test + build + bundle budget (the quality gate)
npm run test:coverage  # vitest with v8 coverage thresholds
npm run gen:api  # regenerate openapi.json + src/api/schema.d.ts from the FastAPI app
```

## Production front end (Day 9)

- **Routing** — React Router (`src/App.tsx`): `/` home, `/chat` (lazy-loaded),
  `/documents`, `/login`, `*` not-found; nested under `Layout`.
- **Auth** — `src/auth/` (token storage, `AuthProvider`, `useAuth`);
  `RequireAuth` redirects to `/login`; the bearer token is attached to every
  API call (`api/client.ts`) and the SSE stream (`api/stream.ts`).
- **Quality gates** — `npm run check`: oxlint, 53 vitest tests (incl. streamed
  SSE responses and axe accessibility audits), build, and a bundle budget
  (`scripts/check-bundle.mjs`: JS ≤ 160 kB gzip, CSS ≤ 30 kB gzip).
  `npm run test:coverage` enforces v8 thresholds.
- **Packaging** — the root multi-stage `Dockerfile` builds `dist/` and the
  FastAPI service serves it; `docker compose up --build` deploys both.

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
- `src/App.tsx` — router: `AuthProvider` + `BrowserRouter` + nested routes
  under `RequireAuth`/`Layout`, lazy `ChatPage`.
- `src/auth/` — bearer-token auth: `token.ts` (localStorage), `context.ts`
  (`useAuth`), `AuthContext.tsx` (`AuthProvider`).
- `src/pages/` — routed screens: `HomePage`, `ChatPage`, `DocumentsPage`,
  `LoginPage`, `NotFoundPage`.
- `src/components/RequireAuth.tsx`, `Layout.tsx` — route guard + app shell.
- `src/components/__tests__/`, `src/hooks/__tests__/`, `src/api/__tests__/`,
  `src/pages/__tests__/`, `src/__tests__/` (routing + axe a11y) — vitest +
  Testing Library specs.

Days 6–9 of the Evolving Project — see
`../learning-guides/day-06-react-foundations.md`,
`../learning-guides/day-07-state-effects-forms-hooks.md`,
`../learning-guides/day-08-full-stack-streaming.md`, and
`../learning-guides/day-09-production-packaging.md`.
