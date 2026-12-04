# Day 9 — Production Front End & Full-Stack Packaging

> **Evolving Project:** Atlas Copilot.
> **Module:** M2 — React & Full-Stack Integration.
> **Goal:** Turn the Day 8 demo into a shippable product slice: routed, auth-guarded, lazy-loaded, tested, accessible, budget-enforced — and packaged so client + API deploy as one unit.
> **Prerequisites:** [Day 8 — Full-Stack Integration & Streaming UI](day-08-full-stack-streaming.md)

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

- **Routing** — React Router nested routes, a `RequireAuth` guard, and lazy-loaded heavy routes.
- **Auth** — bearer-token storage, `AuthProvider`/`useAuth`, token injection into the typed client and SSE stream.
- **Quality gates** — vitest coverage thresholds, axe accessibility audits, and a bundle-budget script enforced in `npm run check`.
- **Packaging** — FastAPI serving `web/dist` with an SPA fallback; a multi-stage Dockerfile; a single-service `docker-compose.yml`.

### Why is this topic important?

A dev-server demo is not a deliverable. Today the app gets the four things every production front end needs: **structure** (routes + auth), **confidence** (tests + a11y + coverage), **performance discipline** (bundle budget + code splitting), and **deployability** (one command, one container).

### Where is it used in real-world applications?

- React Router + route guards: every authenticated SPA.
- `React.lazy` + `Suspense`: code splitting for heavy routes.
- axe-core audits: accessibility CI gates.
- Multi-stage Dockerfiles + compose: the standard "build once, run anywhere" pattern.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| React Router | Declarative routing, nested routes, guards | Yes |
| `React.lazy` / `Suspense` | Code splitting | Yes |
| Context + custom hooks | `AuthProvider` / `useAuth` | Yes |
| Bearer tokens | `Authorization: Bearer <token>` | Yes |
| Vitest coverage (v8) | Thresholds in config | Yes |
| axe-core / vitest-axe | Accessibility audits | Yes |
| FastAPI `StaticFiles` | Serving built assets | Yes |
| Multi-stage Docker builds | node stage → python stage | Yes |
| Docker Compose | One-service orchestration | Yes |

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Define nested routes with React Router and protect them with a guard component.
2. Implement bearer-token auth (storage, context, injection into fetch calls).
3. Lazy-load a route and explain the bundle impact.
4. Enforce coverage, accessibility, and bundle-budget gates in the build.
5. Serve a built SPA from FastAPI with a fallback route.
6. Write a multi-stage Dockerfile and a compose file that deploys client + API as one unit.

---

## 4. Concept-by-Concept Explanation

### 4.1 Routing with React Router

`App.tsx` is now a router, not a layout. Routes nest: `RequireAuth` (guard) → `Layout` (shell) → pages. The guard renders `<Outlet />` when authenticated or `<Navigate to="/login">` otherwise — the intended path is preserved in `location.state.from` so login can return the user.

```
/login                 → LoginPage (public)
RequireAuth
└── Layout             → header nav + sidebar + <Outlet/>
    ├── /              → HomePage
    ├── /chat          → ChatPage (lazy)
    ├── /documents     → DocumentsPage
    └── *              → NotFoundPage
```

### 4.2 Bearer-token auth

`src/auth/token.ts` wraps localStorage (`getToken`/`setToken`/`clearToken`). `AuthContext.tsx` holds the token in state; `context.ts` exposes `useAuth`. The token is injected at the **transport layer**, not per-call:

- `api/client.ts` passes a custom `fetch` to `openapi-fetch` that adds `Authorization: Bearer …` to every request.
- `api/stream.ts` adds the same header to the SSE POST.

This is demo auth — any non-empty token works; the API doesn't validate it yet. Real auth (JWT verification, refresh) is a later day.

### 4.3 Lazy loading

`ChatPage` is loaded via `React.lazy(() => import("./pages/ChatPage"))` inside `<Suspense fallback={<Skeleton/>}>`. Vite splits it into a separate chunk (`ChatPage-*.js`, ~2.8 kB gzip) so the main bundle stays small. The chat route is the heaviest (streaming UI), so it's the natural split point.

### 4.4 Quality gates

Three enforced gates, all in `npm run check`:

- **Lint** — oxlint, 0 warnings/errors.
- **Tests + coverage** — vitest (53 tests) with v8 coverage thresholds in `vitest.config.ts` (70% lines/functions/statements, 60% branches). `npm run test:coverage` fails below them.
- **Bundle budget** — `scripts/check-bundle.mjs` gzips every `dist/assets/*.{js,css}` and fails if JS > 160 kB or CSS > 30 kB. Budgets are enforced, not just measured.

Accessibility is gated by **axe audits** (`vitest-axe`): `src/__tests__/a11y.test.tsx` runs `axe()` on `StreamingChatPanel` (the live streaming region) and `LoginPage`, asserting zero violations.

### 4.5 Serving the SPA from FastAPI

When `web/dist` exists, `api.py` mounts `/assets` via `StaticFiles` and adds a catch-all `GET /{full_path:path}` that returns `index.html` for client routes. API routes are registered **before** the catch-all, so they always win; `include_in_schema=False` keeps it out of OpenAPI. This means one process serves both — no separate static server or proxy in production.

### 4.6 Packaging: multi-stage Dockerfile + compose

The Dockerfile has two stages:

1. `node:22-alpine` — `npm ci` + `npm run build` → `web/dist`.
2. `python:3.12-slim` — `uv sync`, copy `src/` + `web/dist`, run uvicorn.

`docker-compose.yml` defines a single `atlas` service building that image and mapping port 8000 — `docker compose up --build` is the entire deployment.

---

## 5. Syntax and Code Examples

### 5.1 Route guard

```tsx
export function RequireAuth() {
  const { isAuthenticated } = useAuth();
  const location = useLocation();
  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}
```

### 5.2 Lazy route

```tsx
const LazyChatPage = lazy(() =>
  import("./pages/ChatPage").then((m) => ({ default: m.ChatPage })),
);
// ...
<Route path="chat" element={
  <Suspense fallback={<Skeleton className="h-64 w-full" />}>
    <LazyChatPage />
  </Suspense>
} />
```

### 5.3 Token injection (typed client)

```ts
const authedFetch: typeof fetch = (input, init) => {
  const token = getToken();
  const headers = new Headers(init?.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return fetch(input, { ...init, headers });
};
export const api = createClient<paths>({ baseUrl: API_BASE_URL, fetch: authedFetch });
```

### 5.4 Coverage thresholds

```ts
coverage: {
  provider: "v8",
  thresholds: { lines: 70, functions: 70, branches: 60, statements: 70 },
}
```

### 5.5 SPA fallback (FastAPI)

```python
_WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"
if _WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=_WEB_DIST / "assets"), name="web-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str) -> FileResponse:
        candidate = _WEB_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_WEB_DIST / "index.html")
```

### 5.6 Multi-stage Dockerfile

```dockerfile
FROM node:22-alpine AS web-build
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY src/ ./src/
COPY --from=web-build /web/dist ./web/dist
CMD ["uvicorn", "atlas_copilot.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 6. Practical Implementation

### Project structure (additions)

```
web/src/
├── auth/{token.ts, context.ts, AuthContext.tsx}
├── components/{RequireAuth.tsx, Layout.tsx}
├── pages/{HomePage, ChatPage, DocumentsPage, LoginPage, NotFoundPage}.tsx
├── pages/__tests__/DocumentsPage.test.tsx
├── __tests__/{App.test.tsx, a11y.test.tsx}
└── App.tsx                     # router
web/scripts/check-bundle.mjs    # bundle budget gate
web/vitest.config.ts            # + coverage thresholds
Dockerfile                      # multi-stage
 docker-compose.yml             # single service
```

Backend: `api.py` (+static serving), `Dockerfile`, `docker-compose.yml`.

### Step-by-step

1. **Auth**: `token.ts` (localStorage), `context.ts` (`useAuth`), `AuthContext.tsx` (`AuthProvider`); inject token in `client.ts` (custom fetch) and `stream.ts`.
2. **Routing**: `RequireAuth`, `Layout`, five pages; rewrite `App.tsx` as `BrowserRouter` + nested routes + lazy `ChatPage`.
3. **Tests**: `App.test.tsx` (guard redirect, login, protected chat, not-found, sign-out), `DocumentsPage.test.tsx` (list/empty/error), `a11y.test.tsx` (axe on panel + login).
4. **Gates**: coverage thresholds in `vitest.config.ts`; `check-bundle.mjs`; `check` script.
5. **Packaging**: static serving in `api.py`; multi-stage `Dockerfile`; `docker-compose.yml`.
6. **Gates run**: Python (ruff/mypy/pytest) + web (`npm run check`, `test:coverage`).

### Build & verify commands

```powershell
# frontend gate
cd web; npm run check            # lint + 53 tests + build + bundle budget
npm run test:coverage            # v8 thresholds enforced

# backend gate
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q

# packaging
npm run build                    # → web/dist (served by the API)
docker compose up --build        # → http://localhost:8000 (client + API)
```

---

## 7. Real-World Use Cases

- **Authenticated SPAs** — route guards + token injection is the standard pattern.
- **Code splitting** — lazy routes keep initial bundles small.
- **Accessibility CI** — axe audits catch regressions before users do.
- **Bundle budgets** — prevent silent performance regressions.
- **Single-container deploys** — multi-stage builds + compose for demos, POCs, and small prod services.

---

## 8. Hands-on Exercises

1. **Real auth** — replace demo token with a JWT: verify signature on the API (`/auth/login` endpoint), check expiry, add refresh.
2. **Route-based code splitting everywhere** — lazy-load `DocumentsPage` too; measure the main bundle before/after.
3. **A11y for the streaming region** — add `aria-live="polite"` assertions and a test that tokens announced don't spam screen readers (throttle announcements).
4. **Bundle budget CI** — wire `check:bundle` into a GitHub Action; fail PRs that exceed budget.
5. **Compose with API + worker** — split ingestion into a background worker service; add a `worker` service to compose.
6. **SPA fallback edge cases** — test that `/assets/*` 404s correctly and that API 404s aren't swallowed by the fallback.

---

## 9. Mini Project / Daily Assignment

**Deliverable:** the production front end + packaging as implemented in §16 — routed, auth-guarded, lazy-loaded, tested, accessible, budget-enforced client served with the API from one compose file.

**Acceptance criteria:**

- `npm run check` passes: lint clean, 53 tests, build clean, bundle budget OK.
- `npm run test:coverage` passes v8 thresholds (70/70/60/70).
- axe audits on `StreamingChatPanel` + `LoginPage` report zero violations.
- `/chat` is lazy-loaded (separate chunk); guard redirects unauthenticated users to `/login`.
- Bearer token is attached to typed API calls and the SSE stream.
- `docker compose up --build` serves client + API on :8000.
- Python gates green (66 tests, ≥80% coverage); docs updated.

---

## 10. Interview Preparation

**Q: How do you protect routes in React?**
A: A guard component (`RequireAuth`) wrapping protected routes via `<Outlet />`; it checks auth state and `<Navigate>`s to login otherwise, preserving the intended path.

**Q: How do you attach auth to API calls?**
A: At the transport layer — a custom `fetch` wrapper for `openapi-fetch` and a header on the SSE POST — so no call site forgets it.

**Q: What does lazy loading buy you?**
A: Smaller initial bundle; the heavy route's code downloads only when visited. Vite emits a separate chunk.

**Q: How do you enforce a bundle budget?**
A: A script that gzips `dist/assets` and fails the build over budget — enforced in `npm run check`, not just measured.

**Q: How do you test accessibility?**
A: axe-core audits (`vitest-axe`) on key components, asserting zero violations — including the live streaming region.

**Q: How do you serve a SPA from a backend?**
A: Static assets + a catch-all returning `index.html` for client routes, with API routes registered first so they win.

**Q: Why a multi-stage Dockerfile?**
A: Build tooling (node) and runtime (python) differ; stages keep the final image small and free of build deps.

**Q: What does `docker compose up` deploy here?**
A: One service — the multi-stage image serving API + client on :8000.

---

## 11. Common Mistakes and Best Practices

| Mistake | Why it hurts | Fix |
|---|---|---|
| Auth checked per-call | Easy to forget | Inject at transport layer (custom fetch) |
| Catch-all route before API routes | API 404s swallowed by SPA fallback | Register API routes first; catch-all last |
| No coverage thresholds | Coverage drifts down silently | Set thresholds in vitest config |
| Measuring bundle size but not enforcing | Budgets are advisory | `check-bundle.mjs` fails the build |
| Single-stage Dockerfile | Huge image with build deps | Multi-stage: node build → python runtime |
| Lazy-loading everything | Over-splitting hurts | Split only heavy routes (chat) |
| axe only on static pages | Streaming region untested | Audit the live `aria-live` region too |

**Best practices:**

- Keep the guard thin — auth logic in context, routing in the guard.
- Put quality gates in one `check` script so CI runs exactly what you run.
- Commit `package-lock.json`; use `npm ci` in Docker for reproducible builds.
- Serve the SPA from the API in production — one process, one port.

---

## 12. Daily Revision

- [ ] I can explain the route tree and where the guard sits.
- [ ] I can explain how the token reaches every API call.
- [ ] I can name the three enforced gates and what each checks.
- [ ] I can explain why the chat route is lazy-loaded.
- [ ] I can explain the SPA fallback and why API routes win.
- [ ] I can describe the two Docker stages.
- [ ] All gates green: `npm run check`, `test:coverage`, Python suite.

---

## 13. Self-Assessment

| Question | Confidence (1–5) |
|---|---|
| React Router nested routes + guards | |
| Bearer-token auth + injection | |
| Lazy loading / code splitting | |
| Coverage + a11y + bundle gates | |
| SPA serving from FastAPI | |
| Multi-stage Docker + compose | |

**If any score is ≤ 3:** re-read §4 of this guide, then redo the matching exercise in §8.

---

## 14. End-of-Day Completion Checklist

- [ ] `src/auth/` (token, context, provider) + token injection in client/stream.
- [ ] `RequireAuth`, `Layout`, five pages, router `App.tsx`, lazy `ChatPage`.
- [ ] Tests: `App.test.tsx` (5), `DocumentsPage.test.tsx` (3), `a11y.test.tsx` (2) → 53 total.
- [ ] Coverage thresholds in `vitest.config.ts`; `check-bundle.mjs`; `check` script.
- [ ] `api.py` static serving + SPA fallback; multi-stage `Dockerfile`; `docker-compose.yml`.
- [ ] `npm run check` green; `test:coverage` green; Python gates green.
- [ ] `README.md` + `web/README.md` updated.
- [ ] This guide's §16 source listing matches the code.
- [ ] Assignment zip created; changes committed and pushed.

---

## 15. Machine-Independent Development & Reproducibility

- **New deps** (in `package.json`/`package-lock.json`): `react-router-dom` (runtime); `vitest-axe`, `@vitest/coverage-v8` (dev).
- **`npm run check`** is the single frontend gate — same command locally and in CI.
- **`web/dist` is gitignored** — built by `npm run build` or inside Docker; the API serves it only when present (dev unaffected).
- **Docker**: multi-stage build needs only the repo + Docker; `docker compose up --build` is self-contained.
- **No new env vars** — auth token is client-side demo state; `VITE_ATLAS_API_URL` still applies.
- **Tests are offline** — routing/a11y/coverage all run without the API or a key.

**New-machine setup:**

```powershell
git clone https://github.com/tamil214/atlas_copilot-project.git
cd atlas_copilot-project
uv sync
cd web; npm install; npm run check
# optional: docker compose up --build
```

---

## 16. Complete Source Code Listing

### File: `web/src/auth/token.ts`

```ts
/** Bearer-token storage for the demo auth guard. */

export const TOKEN_KEY = "atlas_auth_token";

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  try {
    localStorage.setItem(TOKEN_KEY, token);
  } catch {
    // Storage unavailable (private mode) — auth simply won't persist.
  }
}

export function clearToken(): void {
  try {
    localStorage.removeItem(TOKEN_KEY);
  } catch {
    // ignore
  }
}
```

### File: `web/src/auth/context.ts`

```ts
import { createContext, useContext } from "react";

export interface AuthContextValue {
  token: string | null;
  isAuthenticated: boolean;
  login: (token: string) => void;
  logout: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
```

### File: `web/src/auth/AuthContext.tsx`

```tsx
import { useCallback, useMemo, useState, type ReactNode } from "react";

import { AuthContext, type AuthContextValue } from "./context";
import { clearToken, getToken, setToken } from "./token";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTokenState] = useState<string | null>(() => getToken());

  const login = useCallback((value: string) => {
    setToken(value);
    setTokenState(value);
  }, []);

  const logout = useCallback(() => {
    clearToken();
    setTokenState(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ token, isAuthenticated: token !== null, login, logout }),
    [token, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
```

### File: `web/src/components/RequireAuth.tsx`

```tsx
import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../auth/context";

/**
 * Route guard: redirects unauthenticated users to /login, preserving the
 * intended destination so login can send them back.
 */
export function RequireAuth() {
  const { isAuthenticated } = useAuth();
  const location = useLocation();

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}
```

### File: `web/src/components/Layout.tsx`

```tsx
import { NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../auth/context";
import { Badge } from "./Badge";
import { Button } from "./Button";

/** Authenticated app shell: header nav + sidebar + routed content. */
export function Layout() {
  const { logout } = useAuth();

  return (
    <div className="min-h-screen bg-surface-muted flex flex-col">
      <header className="bg-surface border-b border-gray-200 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-bold text-primary">Atlas Copilot</h1>
          <Badge variant="info">Day 9</Badge>
        </div>
        <nav className="flex items-center gap-4 text-sm" aria-label="Main">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              isActive ? "text-primary font-medium" : "text-text hover:text-primary"
            }
          >
            Home
          </NavLink>
          <NavLink
            to="/chat"
            className={({ isActive }) =>
              isActive ? "text-primary font-medium" : "text-text hover:text-primary"
            }
          >
            Chat
          </NavLink>
          <NavLink
            to="/documents"
            className={({ isActive }) =>
              isActive ? "text-primary font-medium" : "text-text hover:text-primary"
            }
          >
            Documents
          </NavLink>
          <Button variant="ghost" onClick={logout}>
            Sign out
          </Button>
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

        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
```

### File: `web/src/pages/HomePage.tsx`

```tsx
import { Link } from "react-router-dom";

import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { MessageBubble } from "../components/MessageBubble";
import { Skeleton } from "../components/Skeleton";

/** Landing page: component showcase + quick links. */
export function HomePage() {
  return (
    <div className="space-y-6">
      <Card title="Component showcase">
        <div className="flex flex-wrap gap-2 mb-4">
          <Button variant="primary">Primary</Button>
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

      <Card title="Get started">
        <div className="flex gap-3">
          <Link to="/chat">
            <Button variant="primary">Open chat</Button>
          </Link>
          <Link to="/documents">
            <Button variant="secondary">Browse documents</Button>
          </Link>
        </div>
      </Card>
    </div>
  );
}
```

### File: `web/src/pages/ChatPage.tsx`

```tsx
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
```

### File: `web/src/pages/DocumentsPage.tsx`

```tsx
import { useDocuments } from "../api/queries";
import { Card } from "../components/Card";
import { EmptyState } from "../components/EmptyState";
import { Skeleton } from "../components/Skeleton";

/** Documents route: TanStack Query-backed list from GET /documents. */
export function DocumentsPage() {
  const documents = useDocuments();

  return (
    <Card title="Documents">
      {documents.isPending ? (
        <div className="space-y-2">
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-4 w-1/2" />
        </div>
      ) : documents.isError ? (
        <EmptyState
          title="Could not load documents"
          description={documents.error.message}
        />
      ) : documents.data.length === 0 ? (
        <EmptyState
          title="No documents yet"
          description="Run POST /ingest on the API to load the corpus."
        />
      ) : (
        <ul className="text-sm text-gray-600 space-y-1">
          {documents.data.map((doc) => (
            <li key={doc.id}>
              <span className="font-medium text-text">{doc.title}</span>{" "}
              <span className="text-gray-400">({doc.id})</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
```

### File: `web/src/pages/LoginPage.tsx`

```tsx
import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/context";
import { Button } from "../components/Button";
import { Card } from "../components/Card";

/** Demo sign-in: any non-empty token is accepted (real auth comes later). */
export function LoginPage() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [token, setToken] = useState("");
  const [error, setError] = useState<string | null>(null);

  const from = (location.state as { from?: string } | null)?.from ?? "/";

  if (isAuthenticated) {
    return <Navigate to={from} replace />;
  }

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const value = token.trim();
    if (!value) {
      setError("Token cannot be empty.");
      return;
    }
    login(value);
    navigate(from, { replace: true });
  };

  return (
    <div className="min-h-screen bg-surface-muted flex items-center justify-center p-6">
      <Card title="Sign in to Atlas Copilot" className="w-full max-w-sm">
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label htmlFor="token" className="block text-sm font-medium text-text mb-1">
              Bearer token
            </label>
            <input
              id="token"
              type="password"
              value={token}
              onChange={(event) => setToken(event.target.value)}
              placeholder="Paste your API token"
              autoComplete="off"
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/40"
            />
            <p className="mt-1 text-xs text-gray-500">
              Demo auth — any non-empty token works. It is sent as{" "}
              <code>Authorization: Bearer</code> on API calls.
            </p>
          </div>
          {error ? (
            <p role="alert" className="text-sm text-red-600">
              {error}
            </p>
          ) : null}
          <Button type="submit" className="w-full">
            Sign in
          </Button>
        </form>
      </Card>
    </div>
  );
}
```

### File: `web/src/pages/NotFoundPage.tsx`

```tsx
import { Link } from "react-router-dom";

import { Button } from "../components/Button";
import { Card } from "../components/Card";

export function NotFoundPage() {
  return (
    <Card title="Page not found">
      <p className="text-sm text-gray-600 mb-4">The page you are looking for does not exist.</p>
      <Link to="/">
        <Button variant="secondary">Back to home</Button>
      </Link>
    </Card>
  );
}
```

### File: `web/src/App.tsx`

```tsx
import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { AuthProvider } from "./auth/AuthContext";
import { RequireAuth } from "./components/RequireAuth";
import { Layout } from "./components/Layout";
import { Skeleton } from "./components/Skeleton";
import { DocumentsPage } from "./pages/DocumentsPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";

// The chat route is lazy-loaded so the streaming UI stays out of the main bundle.
const LazyChatPage = lazy(() =>
  import("./pages/ChatPage").then((m) => ({ default: m.ChatPage })),
);

function ChatRoute() {
  return (
    <Suspense fallback={<Skeleton className="h-64 w-full" />}>
      <LazyChatPage />
    </Suspense>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<RequireAuth />}>
            <Route element={<Layout />}>
              <Route index element={<HomePage />} />
              <Route path="chat" element={<ChatRoute />} />
              <Route path="documents" element={<DocumentsPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
```

### File: `web/src/__tests__/App.test.tsx`

```tsx
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, test } from "vitest";

import App from "../App";
import { TOKEN_KEY } from "../auth/token";

afterEach(() => {
  localStorage.clear();
});

describe("App routing + auth guard", () => {
  test("redirects unauthenticated users to /login", async () => {
    render(<App />);
    expect(await screen.findByLabelText(/bearer token/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  test("signing in reveals the home page", async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.type(await screen.findByLabelText(/bearer token/i), "demo-token");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText("Component showcase")).toBeInTheDocument();
    expect(localStorage.getItem(TOKEN_KEY)).toBe("demo-token");
  });

  test("protected /chat route renders the streaming panel when authenticated", async () => {
    localStorage.setItem(TOKEN_KEY, "demo-token");
    window.history.pushState({}, "", "/chat");
    render(<App />);

    expect(await screen.findByLabelText("Chat message")).toBeInTheDocument();
    expect(screen.getAllByText("Atlas Copilot").length).toBeGreaterThan(0);
  });

  test("unknown route shows the not-found page when authenticated", async () => {
    localStorage.setItem(TOKEN_KEY, "demo-token");
    window.history.pushState({}, "", "/nope");
    render(<App />);

    expect(await screen.findByText("Page not found")).toBeInTheDocument();
  });

  test("sign out returns to the login page", async () => {
    const user = userEvent.setup();
    localStorage.setItem(TOKEN_KEY, "demo-token");
    render(<App />);

    await user.click(await screen.findByRole("button", { name: /sign out/i }));
    await waitFor(() => {
      expect(screen.getByLabelText(/bearer token/i)).toBeInTheDocument();
    });
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
  });
});
```

### File: `web/src/__tests__/a11y.test.tsx`

```tsx
import { render } from "@testing-library/react";
import { axe } from "vitest-axe";
import { describe, expect, test } from "vitest";

import { StreamingChatPanel } from "../components/StreamingChatPanel";
import { LoginPage } from "../pages/LoginPage";
import { AuthProvider } from "../auth/AuthContext";
import { MemoryRouter } from "react-router-dom";

describe("accessibility", () => {
  test("StreamingChatPanel has no axe violations", async () => {
    const { container } = render(<StreamingChatPanel title="Atlas Copilot" />);
    const results = await axe(container);
    expect(results.violations).toEqual([]);
  });

  test("LoginPage has no axe violations", async () => {
    const { container } = render(
      <MemoryRouter>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>,
    );
    const results = await axe(container);
    expect(results.violations).toEqual([]);
  });
});
```

### File: `web/src/pages/__tests__/DocumentsPage.test.tsx`

```tsx
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";

import { DocumentsPage } from "../DocumentsPage";

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <DocumentsPage />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("DocumentsPage", () => {
  test("lists documents from the API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify([{ id: "DOC-1", title: "VPN Guide", source_uri: "file:///x" }]),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    renderPage();

    expect(await screen.findByText("VPN Guide")).toBeInTheDocument();
    expect(screen.getByText("(DOC-1)")).toBeInTheDocument();
  });

  test("shows the empty state when there are no documents", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("[]", { status: 200 })),
    );
    renderPage();

    expect(await screen.findByText("No documents yet")).toBeInTheDocument();
  });

  test("shows an error state when the API fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("boom", { status: 500 })),
    );
    renderPage();

    // useDocuments retries twice — the error state appears after backoff.
    expect(await screen.findByText("Could not load documents", {}, { timeout: 8000 })).toBeInTheDocument();
  });
});
```

### File: `web/scripts/check-bundle.mjs`

```js
#!/usr/bin/env node
/**
 * Bundle budget gate: fails if any built asset exceeds its gzip budget.
 * Run after `npm run build` — checks dist/assets/*.js and *.css.
 */
import { readdirSync, readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const DIST = fileURLToPath(new URL("../dist/assets/", import.meta.url));

// Budgets in gzip bytes. JS covers the whole app incl. the lazy chat chunk;
// CSS is Tailwind output.
const BUDGETS = [
  { ext: ".js", maxGzip: 160 * 1024, label: "JavaScript" },
  { ext: ".css", maxGzip: 30 * 1024, label: "CSS" },
];

const files = readdirSync(DIST).filter((f) => f.endsWith(".js") || f.endsWith(".css"));
if (files.length === 0) {
  console.error("check-bundle: no built assets found — run `npm run build` first.");
  process.exit(1);
}

let failed = false;
for (const file of files) {
  const path = join(DIST, file);
  const raw = readFileSync(path);
  const gzip = gzipSync(raw).length;
  const budget = BUDGETS.find((b) => file.endsWith(b.ext));
  const max = budget?.maxGzip ?? Infinity;
  const ok = gzip <= max;
  if (!ok) failed = true;
  console.log(
    `${ok ? "PASS" : "FAIL"} ${file}: ${(gzip / 1024).toFixed(1)} kB gzip ` +
      `(budget ${(max / 1024).toFixed(0)} kB)`,
  );
}

if (failed) {
  console.error("\nBundle budget exceeded — split code or raise the budget deliberately.");
  process.exit(1);
}
console.log("\nBundle budget OK.");
```

### File: `Dockerfile`

```dockerfile
# Atlas Copilot — single-image full-stack build.
# Stage 1 builds the React client; stage 2 serves API + client from FastAPI.

# --- Stage 1: build the web client ---
FROM node:22-alpine AS web-build
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# --- Stage 2: API + static client ---
FROM python:3.12-slim

WORKDIR /app

# Install uv from its official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy dependency manifests first so this layer is cached across code changes
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy application source and the built client
COPY src/ ./src/
COPY --from=web-build /web/dist ./web/dist

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

CMD ["uvicorn", "atlas_copilot.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

### File: `docker-compose.yml`

```yaml
# Atlas Copilot — one-command full-stack deploy.
# A single service builds the React client and serves it with the FastAPI
# back end, so `docker compose up` is the whole deployment.
services:
  atlas:
    build: .
    ports:
      - "8000:8000"
    environment:
      # Optional overrides — copy .env.example values here or use env_file.
      ATLAS_LLM_PROVIDER: ${ATLAS_LLM_PROVIDER:-openai-compatible}
      ATLAS_LLM_BASE_URL: ${ATLAS_LLM_BASE_URL:-}
      ATLAS_LLM_API_KEY: ${ATLAS_LLM_API_KEY:-}
      ATLAS_LLM_MODEL: ${ATLAS_LLM_MODEL:-gpt-4o-mini}
      ATLAS_CORS_ORIGINS: ${ATLAS_CORS_ORIGINS:-http://localhost:8000}
    restart: unless-stopped
```

### File: `src/atlas_copilot/api.py` (Day 9 addition: static client serving)

Appended after `/telemetry`; imports add `Path`, `FileResponse`, `StaticFiles`:

```python
# --- Static client (production packaging) ---
#
# When ``web/dist`` exists (after ``npm run build`` or inside the Docker
# image), the API serves the React client itself: hashed assets under
# ``/assets`` and an SPA fallback that returns ``index.html`` for any
# unmatched GET path. API routes are registered above, so they always win.

_WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"

if _WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=_WEB_DIST / "assets"), name="web-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str) -> FileResponse:
        """Serve the React app for client-side routes (e.g. /chat)."""
        candidate = _WEB_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_WEB_DIST / "index.html")
```

### File: `web/src/api/client.ts` (Day 9 addition: `authedFetch`)

```ts
import { getToken } from "../auth/token";

/**
 * fetch wrapper that attaches the bearer token (when present) to every API
 * call. openapi-fetch accepts a custom `fetch` implementation.
 */
const authedFetch: typeof fetch = (input, init) => {
  const token = getToken();
  const headers = new Headers(init?.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  return fetch(input, { ...init, headers });
};

/** Typed client generated from the backend's OpenAPI schema. */
export const api = createClient<paths>({ baseUrl: API_BASE_URL, fetch: authedFetch });
```

### File: `web/src/api/stream.ts` (Day 9 addition: auth header)

```ts
import { getToken } from "../auth/token";

// inside streamChat(), before fetch:
const token = getToken();
// ...
headers: {
  "Content-Type": "application/json",
  Accept: "text/event-stream",
  ...(token ? { Authorization: `Bearer ${token}` } : {}),
},
```

### File: `web/vitest.config.ts` (Day 9 addition: coverage)

```ts
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    css: false,
    coverage: {
      provider: "v8",
      reporter: ["text", "html"],
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/api/schema.d.ts", "src/test/**", "src/**/*.test.*"],
      thresholds: {
        lines: 70,
        functions: 70,
        branches: 60,
        statements: 70,
      },
    },
  },
});
```

### File: `web/package.json` (Day 9 dependencies + scripts)

```json
{
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "lint": "oxlint",
    "test": "vitest run",
    "test:watch": "vitest",
    "test:coverage": "vitest run --coverage",
    "check:bundle": "node scripts/check-bundle.mjs",
    "check": "npm run lint && npm test && npm run build && npm run check:bundle",
    "preview": "vite preview",
    "gen:api": "cd .. && uv run python scripts/export_openapi.py && cd web && openapi-typescript openapi.json -o src/api/schema.d.ts"
  },
  "dependencies": {
    "@tanstack/react-query": "^5.108.4",
    "openapi-fetch": "^0.17.0",
    "react": "^19.3.1",
    "react-dom": "^19.3.1",
    "react-router-dom": "^7.18.7"
  },
  "devDependencies": {
    "@vitest/coverage-v8": "^5.1.2",
    "vitest-axe": "^0.1.0"
  }
}
```

> (Other devDependencies unchanged from Day 8 — see `day-08-full-stack-streaming.md` §16.)

### Build & verify commands

```powershell
# Frontend gate
cd web
npm run check            # oxlint + 53 tests + build + bundle budget
npm run test:coverage    # v8 thresholds (70/70/60/70)

# Backend gate
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest -q         # → 66 passed, coverage ≥ 80%

# Packaging
docker compose up --build   # → http://localhost:8000 (client + API)
```

### Line-by-line highlights

- `RequireAuth` renders `<Outlet />` or `<Navigate>` — the guard is a route element, not a wrapper component, so it composes with nested routes.
- `LoginPage` reads `location.state.from` (set by the guard) and navigates back after login — the intended destination survives the redirect.
- `authedFetch` wraps `fetch` once; every `api.GET/POST` inherits the header — no call site can forget auth.
- `spa_fallback` checks `candidate.is_file()` before serving — real files under `web/dist` (e.g. `favicon`) are served directly, everything else gets `index.html`.
- The catch-all is registered **after** all API routes, so `/health`, `/documents`, etc. always win; `include_in_schema=False` keeps it out of the OpenAPI schema (and thus out of the generated client).
- `check-bundle.mjs` gzips each asset — gzip size is what users actually download, so that's what the budget measures.
- The Dockerfile's `npm ci` (not `npm install`) uses the committed lockfile for reproducible builds; `web/dist` is copied from the node stage into the python stage.
- `docker-compose.yml` passes `ATLAS_*` env vars through with defaults — one service, one port, whole app.
