# Atlas Copilot — Web Client

React + TypeScript front end for Atlas Copilot, scaffolded with Vite and styled
with Tailwind CSS design tokens.

## Commands

```powershell
npm install      # install dependencies (package-lock.json is committed)
npm run dev      # dev server → http://localhost:5173
npm test         # vitest component tests
npm run lint     # oxlint
npm run build    # tsc type-check + production bundle → dist/
npm run preview  # preview the production build
```

## Structure

- `src/tokens.ts` — design tokens (colors, spacing, radius, fonts); the single
  source of truth consumed by `tailwind.config.ts`.
- `src/components/` — typed, composable component library: `Button`, `Badge`,
  `Card`, `MessageBubble`, `Skeleton`, `Toast`, `Modal`, `EmptyState`,
  `ChatPanel`.
- `src/hooks/useChat.ts` — UI-independent chat state hook: controlled input,
  validation, optimistic send with rollback on failure, loading/error states.
  `ChatPanel` consumes it via a `sendMessage` function (mock today, API later).
- `src/App.tsx` — layout shell (header, sidebar, main) composing the library.
- `src/components/__tests__/`, `src/hooks/__tests__/` — vitest + Testing
  Library specs.

Days 6–7 of the Evolving Project — see
`../learning-guides/day-06-react-foundations.md` and
`../learning-guides/day-07-state-effects-forms-hooks.md`.
