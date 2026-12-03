# Day 6 — React Foundations: Typed, Composable Components

> **Evolving Project:** Atlas Copilot.
> **Module:** M2 — React & Full-Stack Integration.
> **Goal:** Scaffold the Atlas Copilot web client — Vite + React + TypeScript, design tokens, layout shell, and a reusable typed component library.
> **Prerequisites:** [Day 5 — Reliable Model Calls](day-05-llm-calls.md) (the API this client will consume)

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

Week 2 builds Atlas Copilot's face — a real web front end for the Week 1 back end. Today you create the foundation:

- **Vite + React + TypeScript** — the modern front-end toolchain.
- **Design tokens** — centralized color/spacing/type values for consistency.
- **Tailwind CSS** — utility-first styling driven by tokens.
- **Component library** — reusable typed building blocks: `Button`, `Badge`, `Card`, `MessageBubble`, `Skeleton`, `Toast`, `Modal`, `EmptyState`.
- **Composition** — building UIs from small, well-typed pieces instead of copying markup.

### Why is this topic important?

A copilot nobody can use isn't a product. But a UI built by copy-pasting markup becomes unmaintainable by Day 10. **Composable, typed components** are how professional front ends scale — each piece is tested, reusable, and consistent.

### Where is it used in real-world applications?

- Every modern web app (Vercel, Linear, Stripe Dashboard) is built from component libraries.
- Design systems (Material, Chakra, shadcn/ui) are exactly this: tokens + reusable components.
- TypeScript is the industry standard for React — catches bugs before runtime.

---

## 2. Prerequisites

| Concept | Explanation | Needed today? |
|---|---|---|
| HTML/CSS basics | Tags, classes, flexbox | Helpful — components render HTML |
| JavaScript basics | Variables, functions, objects | Helpful |
| What an API returns (JSON) | Day 4/5 back end | Conceptual — client will call it |
| npm/node | Package manager for JS | Yes — Vite uses it |
| TypeScript types | `string`, `number`, interfaces | New — explained below |
| React components | Functions returning JSX | New — explained below |

**Quick refresher — what is React?**

React is a JavaScript library for building user interfaces as **components** — reusable functions that return UI descriptions (JSX). When data changes, React re-renders the affected components automatically.

**Quick refresher — what is TypeScript?**

TypeScript is JavaScript + **type annotations**. It catches type errors at compile time (before the browser runs it). `const name: string = "Atlas"` — the `: string` is a type.

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Scaffold a Vite + React + TypeScript app.
2. Explain what JSX is and how components compose.
3. Define TypeScript interfaces/types for component props.
4. Create design tokens and apply them via Tailwind CSS.
5. Build a layout shell (header, sidebar, main content area).
6. Implement reusable components: `Button`, `Badge`, `Card`, `MessageBubble`, `Skeleton`, `Toast`, `Modal`, `EmptyState`.
7. Write basic tests for shared components.
8. Distinguish presentational vs logic-owning components.

---

## 4. Concept-by-Concept Explanation

### 4.1 What is Vite?

**Vite** is a build tool/dev server for front-end apps. It gives you:

- Instant dev server with hot reload (changes appear without refresh).
- Fast production builds (bundles your code for browsers).
- TypeScript support out of the box.

`npm create vite@latest` scaffolds a new app.

### 4.2 What is JSX?

**JSX** lets you write HTML-like syntax inside JavaScript:

```tsx
const element = <h1 className="title">Hello</h1>;
```

It compiles to `React.createElement(...)` calls. `className` (not `class`) because `class` is a reserved word in JS.

### 4.3 Components and props

A **component** is a function that returns JSX. **Props** are inputs passed to it:

```tsx
function Button({ label, onClick }: ButtonProps) {
  return <button onClick={onClick}>{label}</button>;
}

<Button label="Save" onClick={handleSave} />
```

- `ButtonProps` — TypeScript interface defining what props are allowed.
- `{ label, onClick }` — destructuring the props object.
- `<Button ... />` — using the component like an HTML tag.

### 4.4 Composition over copy-paste

Instead of duplicating markup, compose small components:

```tsx
<Card>
  <Badge variant="success">Active</Badge>
  <h3>VPN Setup</h3>
  <p>Configure your VPN client...</p>
</Card>
```

`Card` provides the container; `Badge`, `h3`, `p` are children. Change `Card`'s style once → every card updates.

### 4.5 Design tokens

**Design tokens** are named values for visual properties — the single source of truth for the look:

```ts
// tokens.ts
export const colors = {
  primary: "#2563eb",
  surface: "#ffffff",
  text: "#1f2937",
  danger: "#dc2626",
};
export const spacing = { sm: "0.5rem", md: "1rem", lg: "2rem" };
export const radius = { sm: "0.25rem", md: "0.5rem", lg: "1rem" };
```

Tailwind CSS consumes these via `tailwind.config.ts` — change `primary` once, every `bg-primary` updates.

### 4.6 Presentational vs logic components

- **Presentational**: only renders UI from props — `Button`, `Badge`, `Card`. Easy to test, reusable anywhere.
- **Logic-owning**: fetches data, manages state — `TicketList`, `ChatPanel`. Composes presentational components.

Keep them separate: presentational components stay pure and testable.

### 4.7 Tailwind CSS

**Tailwind** is utility-first CSS: instead of writing `.card { ... }`, you apply utility classes:

```tsx
<div className="bg-white rounded-lg shadow p-4">
```

- `bg-white` → `background-color: white`
- `rounded-lg` → `border-radius: large`
- `shadow` → box-shadow
- `p-4` → padding

Tokens map to Tailwind's theme so `bg-primary` uses your `colors.primary`.

---

## 5. Syntax and Code Examples

### 5.1 Scaffolding

```powershell
npm create vite@latest web -- --template react-ts
cd web
npm install
npm install -D tailwindcss postcss autoprefixer
npx tailwindcss init -p
npm run dev
```

### 5.2 A typed component — `Button`

```tsx
// components/Button.tsx
import { ButtonHTMLAttributes, ReactNode } from "react";

type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";
type ButtonSize = "sm" | "md" | "lg";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  children: ReactNode;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary: "bg-primary text-white hover:bg-primary-dark",
  secondary: "bg-surface text-text border border-gray-300",
  danger: "bg-danger text-white",
  ghost: "bg-transparent text-primary hover:bg-primary/10",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-sm",
  md: "px-4 py-2 text-base",
  lg: "px-6 py-3 text-lg",
};

export function Button({
  variant = "primary",
  size = "md",
  isLoading = false,
  disabled,
  children,
  className = "",
  ...rest
}: ButtonProps) {
  return (
    <button
      className={`rounded-md font-medium transition
        ${variantClasses[variant]}
        ${sizeClasses[size]}
        ${isLoading || disabled ? "opacity-50 cursor-not-allowed" : ""}
        ${className}`}
      disabled={isLoading || disabled}
      {...rest}
    >
      {isLoading ? "Loading..." : children}
    </button>
  );
}
```

Line by line:

- `interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>` — inherits all native `<button>` attributes (onClick, type, etc.) plus our custom props.
- `variant?: ButtonVariant` — optional prop with a union type (only those 4 strings allowed).
- `Record<ButtonVariant, string>` — a map type: every variant key must have a class string.
- `...rest` — collects remaining props and spreads them onto `<button>` via `{...rest}`.
- `isLoading || disabled` — disables button and shows "Loading...".

**Usage:**

```tsx
<Button variant="danger" size="lg" onClick={deleteTicket}>
  Delete Ticket
</Button>
<Button variant="ghost" isLoading={saving}>Save</Button>
```

### 5.3 `Badge` component

```tsx
interface BadgeProps {
  variant?: "success" | "warning" | "error" | "info" | "neutral";
  children: ReactNode;
}

export function Badge({ variant = "neutral", children }: BadgeProps) {
  const classes = {
    success: "bg-green-100 text-green-800",
    warning: "bg-yellow-100 text-yellow-800",
    error: "bg-red-100 text-red-800",
    info: "bg-blue-100 text-blue-800",
    neutral: "bg-gray-100 text-gray-800",
  }[variant];
  return (
    <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${classes}`}>
      {children}
    </span>
  );
}
```

### 5.4 `Card` component

```tsx
interface CardProps {
  title?: string;
  children: ReactNode;
  className?: string;
}

export function Card({ title, children, className = "" }: CardProps) {
  return (
    <div className={`bg-surface rounded-lg shadow p-4 ${className}`}>
      {title && <h3 className="text-lg font-semibold mb-2">{title}</h3>}
      {children}
    </div>
  );
}
```

### 5.5 `MessageBubble` (for chat/copilot UI)

```tsx
interface MessageBubbleProps {
  role: "user" | "assistant";
  content: string;
  citations?: string[];
}

export function MessageBubble({ role, content, citations = [] }: MessageBubbleProps) {
  const isUser = role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"} mb-3`}>
      <div className={`max-w-[75%] rounded-lg px-4 py-2
        ${isUser ? "bg-primary text-white" : "bg-surface border"}`}>
        <p className="text-sm whitespace-pre-wrap">{content}</p>
        {citations.length > 0 && (
          <div className="mt-2 flex gap-1 flex-wrap">
            {citations.map((c) => <Badge key={c} variant="info">{c}</Badge>)}
          </div>
        )}
      </div>
    </div>
  );
}
```

### 5.6 `Skeleton` (loading placeholder)

```tsx
export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse bg-gray-200 rounded ${className}`} />;
}
```

`animate-pulse` — Tailwind's built-in pulsing animation for loading states.

### 5.7 `EmptyState`

```tsx
interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
}

export function EmptyState({ icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      {icon && <div className="mb-4 text-4xl">{icon}</div>}
      <h3 className="text-lg font-semibold text-text">{title}</h3>
      {description && <p className="text-sm text-gray-500 mt-1">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
```

### 5.8 Design tokens + Tailwind config

Tokens live in `src/tokens.ts` — the single source of truth — and
`tailwind.config.ts` maps them into Tailwind's theme:

```ts
// src/tokens.ts
export const colors = {
  primary: { DEFAULT: "#2563eb", dark: "#1d4ed8", light: "#3b82f6" },
  surface: "#ffffff",
  "surface-muted": "#f9fafb",
  text: "#1f2937",
  danger: "#dc2626",
} as const;

export const spacing = { xs: "0.25rem", sm: "0.5rem", md: "1rem", lg: "2rem", xl: "3rem" } as const;
export const radius = { sm: "0.25rem", md: "0.5rem", lg: "1rem" } as const;
export const fontFamily = { sans: ["Inter", "system-ui", "-apple-system", "sans-serif"] } as const;
```

```ts
// tailwind.config.ts
import type { Config } from "tailwindcss";
import { colors, fontFamily, radius, spacing } from "./src/tokens";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: { extend: { colors, spacing, borderRadius: radius, fontFamily } },
  plugins: [],
} satisfies Config;
```

Now `bg-primary`, `text-text`, `rounded-md`, `p-md` all resolve from tokens — change a value once in `tokens.ts` and every utility updates.

### 5.9 Layout shell

```tsx
// App.tsx
export default function App() {
  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      <header className="bg-surface border-b px-6 py-4 flex items-center justify-between">
        <h1 className="text-xl font-bold text-primary">Atlas Copilot</h1>
        <nav className="flex gap-4 text-sm">
          <a href="#" className="text-text hover:text-primary">Tickets</a>
          <a href="#" className="text-text hover:text-primary">Documents</a>
        </nav>
      </header>
      <div className="flex flex-1">
        <aside className="w-64 bg-surface border-r p-4 hidden md:block">
          <p className="text-sm text-gray-500">Filters & Navigation</p>
        </aside>
        <main className="flex-1 p-6">
          <EmptyState
            title="No tickets yet"
            description="Ingest tickets to get started."
            action={<Button>Ingest Now</Button>}
          />
        </main>
      </div>
    </div>
  );
}
```

---

## 6. Practical Implementation

### Project structure

```
web/
├── index.html
├── package.json            # scripts: dev, build, lint, test, preview
├── package-lock.json       # committed for reproducible installs
├── tailwind.config.ts      # maps src/tokens.ts into Tailwind theme
├── postcss.config.js       # tailwindcss + autoprefixer (ESM)
├── vite.config.ts
├── vitest.config.ts        # jsdom environment + setup file
├── tsconfig.json / tsconfig.app.json / tsconfig.node.json
└── src/
    ├── main.tsx
    ├── App.tsx             # layout shell composing the library
    ├── tokens.ts           # design tokens (single source of truth)
    ├── index.css           # @tailwind directives + base layer
    ├── test/setup.ts       # jest-dom matchers + RTL cleanup
    └── components/
        ├── index.ts        # barrel exports
        ├── Button.tsx
        ├── Badge.tsx
        ├── Card.tsx
        ├── MessageBubble.tsx
        ├── Skeleton.tsx
        ├── Toast.tsx
        ├── Modal.tsx
        ├── EmptyState.tsx
        └── __tests__/      # vitest + Testing Library specs
```

### Step-by-step

1. Scaffold: `npm create vite@latest web -- --template react-ts`
2. `cd web && npm install`
3. Add Tailwind: `npm install -D tailwindcss postcss autoprefixer && npx tailwindcss init -p`
4. Configure `tailwind.config.ts` with design tokens.
5. Add `@tailwind base/components/utilities` to `src/index.css`.
6. Build each component in `src/components/` with typed props.
7. Compose them in `App.tsx` layout shell.
8. Add tests: `npm install -D vitest @testing-library/react @testing-library/jest-dom @testing-library/user-event jsdom`, add `"test": "vitest run"` to `package.json`, create `vitest.config.ts` + `src/test/setup.ts` (§16).

### Testing a component

```tsx
// components/__tests__/Button.test.tsx
import { render, screen, fireEvent } from "@testing-library/react";
import { Button } from "../Button";

test("renders label and calls onClick", () => {
  const onClick = vi.fn();
  render(<Button onClick={onClick}>Save</Button>);
  fireEvent.click(screen.getByText("Save"));
  expect(onClick).toHaveBeenCalledOnce();
});

test("shows Loading when isLoading", () => {
  render(<Button isLoading>Save</Button>);
  expect(screen.getByText("Loading...")).toBeInTheDocument();
});
```

### Common mistakes and solutions

| Mistake | Symptom | Fix |
|---|---|---|
| Using `class` instead of `className` | Class not applied, React warning | Always `className` in JSX |
| Inline styles everywhere | Inconsistent, unmaintainable | Use Tailwind utilities + tokens |
| Props typed as `any` | No type safety | Define `interface Props` |
| Giant components doing everything | Untestable, hard to reuse | Split presentational vs logic |
| Hardcoding colors (`#2563eb`) | Inconsistent theme | Use token-based classes (`bg-primary`) |
| Not handling loading/empty states | Blank UI during fetch | `Skeleton`, `EmptyState` components |
| Forgetting `key` in `.map()` | React warnings, bugs | `key={item.id}` unique stable id |
| Mutating state directly | UI doesn't update | `setState` / immutable updates |

---

## 7. Real-World Use Cases

- **Design systems**: Material UI, Chakra, shadcn/ui — tokens + component libraries exactly like this.
- **Dashboards**: cards, badges, tables, skeletons — the same components reused everywhere.
- **Chat UIs**: message bubbles, typing indicators, citation badges — Atlas Copilot's core UI.
- **Atomic design**: atoms (Button) → molecules (Card) → organisms (TicketList) → templates (App shell).
- **Storybook**: component libraries are showcased in isolation for design/dev alignment.

---

## 8. Hands-on Exercises

### Beginner

1. Scaffold the Vite app and run `npm run dev` — see the default page.
2. Add Tailwind and change the background color via a utility class.
3. Create a `Badge` component and render three variants.

### Intermediate

4. Build `Button` with `variant`, `size`, `isLoading` props — test all combinations.
5. Build `Card` and compose it with `Badge` + text inside `App.tsx`.
6. Add a `Toast` component that appears for 3 seconds then auto-dismisses (use `useEffect` + `setTimeout`).
7. Write tests for `Badge` and `EmptyState`.

### Advanced

8. Build a `Modal` component using React Portal and focus trapping.
9. Create a `TicketList` logic component that fetches from `/documents` (Day 4 API) and renders `Card`s — handle loading (`Skeleton`) and empty (`EmptyState`) states.
10. Add a dark-mode toggle that switches Tailwind's `dark:` classes via a `dark` class on `<html>`.
11. Extract a `useToast()` hook for managing toast state across components.
12. Write a Storybook story for each component (if time permits).

---

## 9. Mini Project / Daily Assignment

**Assignment: Atlas Copilot Web Client Scaffold**

**Requirements:**

- Vite + React + TypeScript app inside the repository (`web/` folder).
- Tailwind CSS configured with design tokens (colors, spacing, radius).
- Layout shell: header with app name + nav, sidebar, main content area.
- Reusable typed component library: `Button`, `Badge`, `Card`, `MessageBubble`, `Skeleton`, `Toast`, `Modal`, `EmptyState`.
- Every component has typed props (no `any`).
- Basic tests for shared components (Button, Badge, EmptyState at minimum).
- `npm run dev` starts the app; `npm run build` produces a production bundle.

**Expected input/output:**

```tsx
// App.tsx renders the shell with components composed:
<EmptyState
  title="No conversations yet"
  description="Ask Atlas Copilot anything."
  action={<Button variant="primary">New Chat</Button>}
/>
```

**Acceptance criteria:**

- [ ] `npm create vite` scaffold works; `npm run dev` serves the app.
- [ ] Tailwind tokens configured; components use token classes.
- [ ] All 8 components exist with typed props and variants.
- [ ] Layout shell renders header/sidebar/main.
- [ ] Tests pass for at least Button, Badge, EmptyState.
- [ ] `npm run build` completes without TypeScript errors.
- [ ] No `any` types in component props.

---

## 10. Interview Preparation

**Q1: What is JSX and why `className` not `class`?**
A: JSX is HTML-like syntax in JS compiled to `React.createElement`. `class` is a reserved word in JS/TS, so React uses `className`.

**Q2: What are props and how do you type them?**
A: Props are inputs to a component. Type them with a `interface`/`type`: `interface ButtonProps { label: string; onClick?: () => void }`. Optional props use `?`.

**Q3: Explain composition with an example.**
A: Building UIs from small components: `<Card><Badge>New</Badge><h3>Title</h3></Card>` — Card provides container, children fill it. Change Card once → all usages update.

**Q4: What are design tokens and why use them?**
A: Named values for colors/spacing/type (single source of truth). Change `primary` once → every `bg-primary` updates. Ensures consistency, enables theming.

**Q5: Presentational vs container components?**
A: Presentational = pure UI from props (Button, Card) — easy to test. Container/logic = fetches data, manages state (TicketList) — composes presentational components.

**Q6: What does `...rest` do in a component?**
A: Collects remaining props into an object, spread onto the underlying element via `{...rest}` — forwards native attributes like `onClick`, `disabled`, `aria-*`.

**Q7: Scenario — a Button looks different on two pages. Diagnose.**
A: Probably inline styles or hardcoded classes overriding the component. Fix: use the shared `Button` component with `variant` prop everywhere; remove ad-hoc styling.

---

## 11. Common Mistakes and Best Practices

**Mistakes:**

- `class` instead of `className` — silently fails.
- `any` props — defeats TypeScript's purpose.
- Copy-pasting markup instead of composing components.
- Hardcoding colors/spacing — breaks design consistency.
- Giant components mixing UI + data fetching + business logic.
- Forgetting `key` in lists — React reconciliation bugs.
- Not handling loading/empty/error states — blank screens.
- Inline styles for everything — unmaintainable.

**Best practices:**

- Type every prop; use union types for variants (`"primary" | "secondary"`).
- Compose small presentational components; isolate logic in container components.
- Centralize visual values in tokens/Tailwind config.
- Handle all states: loading (Skeleton), empty (EmptyState), error (Toast/alert).
- Test presentational components in isolation — they're pure functions of props.
- Use `ReactNode` for `children` prop typing.
- Keep components small: one responsibility each.
- Name variants semantically (`primary`, `danger`) not by color (`blue`, `red`).

---

## 12. Daily Revision

**Key takeaways:**

- Vite + React + TS = modern front-end scaffold; `npm run dev` for dev, `npm run build` for prod.
- Components = functions returning JSX; props = typed inputs.
- Composition > copy-paste: build UIs from reusable pieces.
- Design tokens = single source of truth for colors/spacing/type.
- Tailwind = utility classes mapped to tokens (`bg-primary`, `rounded-md`).
- Presentational components (pure UI) vs logic components (data/state) — keep separate.
- Handle loading/empty/error states explicitly.
- Type everything — no `any` in props.

**One-line summary:** *Day 6 gives Atlas Copilot a face — a typed, composable component foundation that scales.*

---

## 13. Self-Assessment

### MCQs

1. `className` is used instead of `class` because:
   - a) It's faster  b) `class` is reserved in JS  c) React requires it  d) HTML5 spec

2. Design tokens provide:
   - a) Faster rendering  b) Single source of truth for visual values  c) Type safety  d) Routing

3. A presentational component:
   - a) Fetches data  b) Only renders UI from props  c) Manages global state  d) Calls APIs

4. `...rest` in props is used to:
   - a) Delete props  b) Forward remaining attributes to the element  c) Fetch data  d) Type check

5. `Skeleton` component is for:
   - a) Errors  b) Loading placeholders  c) Empty states  d) Forms

### Conceptual questions

6. Explain composition vs copy-paste with a Card/Badge example.
7. Why separate presentational and logic components?
8. What problem do design tokens solve that hardcoded values don't?

### Coding questions

9. Write a `Badge` component with `variant` prop typed as a union.
10. Write a `Card` component accepting `title` and `children`.
11. Write a test asserting `Button` calls `onClick` when clicked.

### Practical problem-solving

12. Your `Button` renders but `onClick` doesn't fire. Diagnose.
13. Two pages show different button colors. What's the likely cause and fix?
14. `npm run build` fails with "Cannot find module './tokens'". Diagnose.

### Answer Key

1. **b** — `class` is a reserved word in JavaScript.
2. **b** — centralized visual values, change once update everywhere.
3. **b** — pure UI rendering from props.
4. **b** — spreads remaining props onto the underlying element.
5. **b** — loading placeholder with pulse animation.
6. `<Card><Badge>New</Badge><h3>Title</h3></Card>` — Card is container, Badge/h3 are children. Update Card's padding once → all cards consistent. Copy-paste would require editing every instance.
7. Presentational components are pure/testable/reusable; logic components handle data/state. Mixing them makes testing hard and reuse impossible.
8. Hardcoded values drift out of sync; tokens ensure every usage references the same named value, enabling consistent theming and easy global changes.
9. See §5.3.
10. See §5.4.
11. See §6 testing example.
12. `onClick` not passed or prop name mismatch. Check `ButtonProps` includes `onClick` (via `ButtonHTMLAttributes`), and parent passes `onClick={handler}` not `onclick`.
13. Ad-hoc styling overriding the component. Fix: use `<Button variant="primary">` everywhere; remove inline/hardcoded classes.
14. Import path wrong or file missing. Check `src/tokens.ts` exists and import is `./tokens` not `./tokens.ts` or wrong relative path.

---

## 14. End-of-Day Completion Checklist

- [ ] I scaffolded a Vite + React + TS app.
- [ ] Tailwind configured with design tokens.
- [ ] Layout shell renders (header, sidebar, main).
- [ ] All 8 components built with typed props.
- [ ] Components compose correctly in `App.tsx`.
- [ ] Tests pass for Button, Badge, EmptyState.
- [ ] `npm run build` completes without TS errors.
- [ ] No `any` types in props.
- [ ] I scored ≥10/14 on self-assessment.
- [ ] **Topics needing more practice:** React hooks (`useState`, `useEffect`), React Router, API integration, Tailwind dark mode.

---

*Next: Day 7+ — wiring the UI to the Day 4/5 API, adding interaction, and connecting components to real data.*

---

## 15. Machine-Independent Development & Reproducibility

> Goal: recreate Day 6 on any fresh machine. Day 6 switches toolchains — **Node.js + npm** instead of Python/uv. The web client lives in `web/` inside the same repo.

### A. Environment Setup from Scratch

| Tool | Version | Install |
|---|---|---|
| Node.js | 20 LTS or 22 LTS | https://nodejs.org/ (download installer) |
| npm | bundled with Node | comes with Node.js |
| Git | 2.x | https://git-scm.com/downloads |
| uv + Python 3.12 | for the back end (Days 1–5) | https://docs.astral.sh/uv/ |

**OS:** Windows/macOS/Linux — Node.js installer works on all three.

**Install Node.js:** download the **LTS** installer from nodejs.org → run it → accept defaults (adds to PATH automatically). Verify `node --version` (v20+/v22+) and `npm --version` (v10+).

**PATH:** Windows installer adds Node to PATH; if `node: command not found`, restart terminal. macOS alternative: `brew install node`. Linux: `curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt install nodejs`.

**Verify:**

```powershell
node --version    # v20.x or v22.x
npm --version     # 10.x+
npm create vite@latest --help   # confirms npm works
```

**Troubleshooting:**

- `node: command not found` → restart terminal; check PATH includes Node install dir.
- `npm ERR! code EACCES` on Linux/macOS → don't use `sudo npm install`; fix npm prefix or use nvm.
- Version mismatch → use **nvm** (https://github.com/nvm-sh/nvm) to manage Node versions per project.
- Vite scaffold fails → ensure Node ≥ 18; upgrade if needed.

### B. Project Creation from Scratch

The web client is a **separate npm project** inside the repo:

```powershell
cd atlas_copilot-project          # repo root (clone first if new machine)
npm create vite@latest web -- --template react-ts
cd web
npm install
npm install -D tailwindcss postcss autoprefixer
npx tailwindcss init -p
```

**Structure:**

```
atlas_copilot-project/
├── src/atlas_copilot/     # Python back end (Days 1–5)
├── tests/                 # pytest tests
├── web/                   # NEW — React front end (Day 6)
│   ├── package.json       # npm deps + scripts
│   ├── package-lock.json  # generated — commit it
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── index.css      # @tailwind directives
│       └── components/    # Button, Badge, Card, ...
└── pyproject.toml         # Python back end (unchanged)
```

`package.json` = npm equivalent of `pyproject.toml`; `package-lock.json` = equivalent of `uv.lock` — **commit both** for reproducibility.

### C. Step-by-Step Development Instructions

1. Terminal at repo root (`git clone <url> && cd atlas_copilot-project`).
2. `npm create vite@latest web -- --template react-ts` → creates `web/`.
3. `cd web && npm install` → installs base deps.
4. `npm install -D tailwindcss postcss autoprefixer` → Tailwind dev deps.
5. `npx tailwindcss init -p` → creates `tailwind.config.js` + `postcss.config.js` (replace the config with the TS version from §5.8).
6. Create `src/tokens.ts` with design tokens (colors, spacing, radius, font) per §5.8, then point `tailwind.config.ts` at it.
7. Add `@tailwind base; @tailwind components; @tailwind utilities;` to `src/index.css`.
8. Create `src/components/` files: `Button.tsx`, `Badge.tsx`, `Card.tsx`, `MessageBubble.tsx`, `Skeleton.tsx`, `Toast.tsx`, `Modal.tsx`, `EmptyState.tsx` (§5 code).
9. Update `src/App.tsx` — layout shell composing the components (§5.9).
10. `npm install -D vitest @testing-library/react @testing-library/jest-dom @testing-library/user-event jsdom` → test deps; add `"test": "vitest run"` to `package.json`.
11. Write `src/components/__tests__/Button.test.tsx` etc.
12. `npm run dev` → open `http://localhost:5173`.
13. `npm run build` → verify production build succeeds.
14. `npm test` → component tests pass.
15. `git add -A && git commit -m "Day 6: React client scaffold" && git push` (from repo root — `web/` is inside the repo).

### D. IDE and Terminal Instructions

**Terminal:** `npm`/`npx`/`git` commands. Note: `npm` commands run inside `web/`; `uv`/`pytest` commands run at repo root. Two toolchains, two directories.

**VS Code/Windsurf:** open the **repo root** (not just `web/`). Install extensions: **ES7+ React snippets**, **Tailwind CSS IntelliSense**, **Prettier**. The Python interpreter setting (for back end) and npm scripts (for front end) coexist — run `npm run dev` in the integrated terminal with `cd web` first.

**File types:** `.tsx` = React components; `.ts` = TypeScript logic/config; `package.json` = npm manifest; `tailwind.config.ts` = design tokens.

### E. Dependencies and Version Management

- **Dependency file**: `web/package.json` — deps + scripts (`dev`, `build`, `preview`, `test`).
- **Lockfile**: `web/package-lock.json` — exact resolved versions; **commit it** (like `uv.lock`).
- **Install from scratch**: `cd web && npm install` — reads `package.json` + `package-lock.json`, recreates `node_modules/`.
- **Add a dep**: `npm install <pkg>` (runtime) or `npm install -D <pkg>` (dev).
- **Isolated**: `web/node_modules/` is gitignored — never commit it; regenerated by `npm install`.
- **Two ecosystems**: Python deps via `uv`/`pyproject.toml` at root; JS deps via `npm`/`package.json` in `web/`. They don't mix.

### F. Testing and Verification

```powershell
cd web
npm run dev        # dev server → http://localhost:5173
npm run build      # production build → dist/
npm test           # vitest component tests
npm run preview    # preview production build
```

**Verify components render:** open `http://localhost:5173` — you should see the layout shell with `EmptyState` ("No conversations yet") and a `Button`.

**Debug failures:**

- `npm: command not found` → Node not installed/PATH; reinstall or restart terminal.
- `Module not found` → run `npm install` in `web/`; check import paths (`./components/Button`).
- Tailwind classes not applying → check `tailwind.config.ts` `content` includes `./src/**/*.{ts,tsx}` and `index.css` has `@tailwind` directives.
- TypeScript errors in build → check prop types; `npm run build` runs `tsc` first.
- Tests fail → ensure `vitest` config/setup imports `@testing-library/jest-dom`.

### G. Machine-to-Machine Migration

Clone repo → two environments to rebuild:

```powershell
# Back end (repo root)
uv sync
uv run pytest

# Front end (web/)
cd web
npm install
npm run dev
```

**Transfer:** everything in git — `web/package.json`, `package-lock.json`, `src/`, configs. **Do NOT transfer:** `web/node_modules/` (gitignored, huge, machine-specific), `web/dist/` (build output), `.venv/`, caches.

### H. Git and Project Management

`.gitignore` must include (add if missing):

```gitignore
# Node / front end
node_modules/
web/dist/
web/.vite/
*.local
```

```powershell
git add -A
git commit -m "Day 6: React client scaffold"
git push
```

Commit `web/package.json`, `web/package-lock.json`, `web/src/`, `web/*.config.*`, `web/index.html`, `web/tailwind.config.ts`, `web/tsconfig.json`. Verify `node_modules/` NOT staged.

### I. Final Reproducibility Checklist

- [ ] Node.js LTS + npm installed from scratch (`node --version`, `npm --version` work).
- [ ] `npm create vite` scaffold works on the new machine.
- [ ] `web/package.json` + `package-lock.json` committed; `npm install` recreates `node_modules/`.
- [ ] Tailwind tokens configured; components use token classes.
- [ ] `npm run dev` serves the app at `localhost:5173`.
- [ ] `npm run build` completes without TypeScript errors.
- [ ] Component tests pass (`npm test`).
- [ ] `node_modules/`/`dist/` gitignored — not transferred.
- [ ] Python back end still works (`uv run pytest` at repo root).
- [ ] Another beginner can recreate the client from §5 code + scaffold commands.

---

## 16. Complete Source Code Listing

> Exact files as implemented in `web/`. `package-lock.json` is committed but not listed (generated, ~200 KB). `node_modules/` and `dist/` are gitignored build artifacts.

### File: `web/package.json`

```json
{
  "name": "web",
  "private": true,
  "version": "0.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "lint": "oxlint",
    "test": "vitest run",
    "test:watch": "vitest",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^19.3.1",
    "react-dom": "^19.3.1"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "^8.0.0",
    "@testing-library/react": "^16.3.3",
    "@testing-library/user-event": "^14.6.14",
    "@types/node": "^26.6.6",
    "@types/react": "^19.3.0",
    "@types/react-dom": "^19.3.0",
    "@vitejs/plugin-react": "^6.3.0",
    "autoprefixer": "^10.7.1",
    "jsdom": "^31.0.1",
    "oxlint": "^1.94.0",
    "postcss": "^8.5.34",
    "tailwindcss": "3.4",
    "typescript": "~7.0.2",
    "vite": "^8.4.0",
    "vitest": "^5.1.2"
  }
}
```

### File: `web/index.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Atlas Copilot</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

### File: `web/vite.config.ts`

```ts
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
})
```

### File: `web/vitest.config.ts`

```ts
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    css: false,
  },
});
```

### File: `web/tailwind.config.ts`

```ts
import type { Config } from "tailwindcss";

import { colors, fontFamily, radius, spacing } from "./src/tokens";

// Design tokens live in src/tokens.ts — this config only maps them
// into Tailwind's theme so utilities like `bg-primary` resolve.
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors,
      spacing,
      borderRadius: radius,
      fontFamily,
    },
  },
  plugins: [],
} satisfies Config;
```

### File: `web/postcss.config.js`

```js
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
}
```

### File: `web/tsconfig.json`

```json
{
  "files": [],
  "references": [
    { "path": "./tsconfig.app.json" },
    { "path": "./tsconfig.node.json" }
  ]
}
```

### File: `web/tsconfig.app.json`

```json
{
  "compilerOptions": {
    "tsBuildInfoFile": "./node_modules/.tmp/tsconfig.app.tsbuildinfo",
    "target": "es2023",
    "lib": ["ES2023", "DOM"],
    "module": "esnext",
    "types": ["vite/client"],
    "allowArbitraryExtensions": true,
    "skipLibCheck": true,

    /* Bundler mode */
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "verbatimModuleSyntax": true,
    "moduleDetection": "force",
    "noEmit": true,
    "jsx": "react-jsx",

    /* Linting */
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "erasableSyntaxOnly": true,
    "noFallthroughCasesInSwitch": true
  },
  "include": ["src"]
}
```

### File: `web/tsconfig.node.json`

```json
{
  "compilerOptions": {
    "tsBuildInfoFile": "./node_modules/.tmp/tsconfig.node.tsbuildinfo",
    "target": "es2023",
    "lib": ["ES2023"],
    "types": ["node"],
    "skipLibCheck": true,

    /* Bundler mode */
    "module": "nodenext",
    "allowImportingTsExtensions": true,
    "verbatimModuleSyntax": true,
    "moduleDetection": "force",
    "noEmit": true,

    /* Linting */
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "erasableSyntaxOnly": true,
    "noFallthroughCasesInSwitch": true
  },
  "include": ["vite.config.ts"]
}
```

### File: `web/src/main.tsx`

```tsx
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
```

### File: `web/src/App.tsx`

```tsx
import { useState } from "react";

import {
  Badge,
  Button,
  Card,
  EmptyState,
  MessageBubble,
  Modal,
  Skeleton,
  Toast,
} from "./components";

export default function App() {
  const [showModal, setShowModal] = useState(false);
  const [showToast, setShowToast] = useState(false);

  return (
    <div className="min-h-screen bg-surface-muted flex flex-col">
      <header className="bg-surface border-b border-gray-200 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-bold text-primary">Atlas Copilot</h1>
          <Badge variant="info">Day 6</Badge>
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

          <EmptyState
            title="No conversations yet"
            description="Ask Atlas Copilot anything about your tickets and documents."
            action={<Button variant="primary">New Chat</Button>}
          />

          <Button variant="secondary" onClick={() => setShowModal(true)}>
            Open modal
          </Button>
        </main>
      </div>

      <Modal isOpen={showModal} onClose={() => setShowModal(false)} title="About Atlas Copilot">
        <p className="text-sm text-gray-600">
          Day 6 component library demo — typed, composable, token-driven UI.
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

### File: `web/src/index.css`

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  body {
    @apply bg-surface-muted text-text font-sans antialiased;
  }
}
```

### File: `web/src/tokens.ts`

```ts
// Design tokens — single source of truth for Atlas Copilot's visual language.
// tailwind.config.ts maps these into utility classes (bg-primary, p-md, ...).

export const colors = {
  primary: {
    DEFAULT: "#2563eb",
    dark: "#1d4ed8",
    light: "#3b82f6",
  },
  surface: "#ffffff",
  "surface-muted": "#f9fafb",
  text: "#1f2937",
  danger: "#dc2626",
} as const;

export const spacing = {
  xs: "0.25rem",
  sm: "0.5rem",
  md: "1rem",
  lg: "2rem",
  xl: "3rem",
} as const;

export const radius = {
  sm: "0.25rem",
  md: "0.5rem",
  lg: "1rem",
} as const;

export const fontFamily = {
  sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
} as const;
```

### File: `web/src/test/setup.ts`

```ts
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => {
  cleanup();
});
```

### File: `web/src/components/index.ts`

```ts
export { Badge } from "./Badge";
export type { BadgeProps, BadgeVariant } from "./Badge";
export { Button } from "./Button";
export type { ButtonProps, ButtonSize, ButtonVariant } from "./Button";
export { Card } from "./Card";
export type { CardProps } from "./Card";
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

### File: `web/src/components/Button.tsx`

```tsx
import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";
export type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  children: ReactNode;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary: "bg-primary text-white hover:bg-primary-dark",
  secondary: "bg-surface text-text border border-gray-300 hover:bg-surface-muted",
  danger: "bg-danger text-white hover:bg-red-700",
  ghost: "bg-transparent text-primary hover:bg-primary/10",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-sm",
  md: "px-4 py-2 text-base",
  lg: "px-6 py-3 text-lg",
};

export function Button({
  variant = "primary",
  size = "md",
  isLoading = false,
  disabled,
  children,
  className = "",
  type = "button",
  ...rest
}: ButtonProps) {
  const inactive = isLoading || disabled;
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center rounded-md font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-primary/40 ${variantClasses[variant]} ${sizeClasses[size]} ${inactive ? "opacity-50 cursor-not-allowed" : ""} ${className}`}
      disabled={inactive}
      aria-busy={isLoading || undefined}
      {...rest}
    >
      {isLoading ? "Loading..." : children}
    </button>
  );
}
```

### File: `web/src/components/Badge.tsx`

```tsx
import type { ReactNode } from "react";

export type BadgeVariant = "success" | "warning" | "error" | "info" | "neutral";

export interface BadgeProps {
  variant?: BadgeVariant;
  className?: string;
  children: ReactNode;
}

const variantClasses: Record<BadgeVariant, string> = {
  success: "bg-green-100 text-green-800",
  warning: "bg-yellow-100 text-yellow-800",
  error: "bg-red-100 text-red-800",
  info: "bg-blue-100 text-blue-800",
  neutral: "bg-gray-100 text-gray-800",
};

export function Badge({ variant = "neutral", className = "", children }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${variantClasses[variant]} ${className}`}
    >
      {children}
    </span>
  );
}
```

### File: `web/src/components/Card.tsx`

```tsx
import type { ReactNode } from "react";

export interface CardProps {
  title?: string;
  className?: string;
  children: ReactNode;
}

export function Card({ title, className = "", children }: CardProps) {
  return (
    <div className={`bg-surface rounded-lg shadow p-4 ${className}`}>
      {title ? <h3 className="text-lg font-semibold text-text mb-2">{title}</h3> : null}
      {children}
    </div>
  );
}
```

### File: `web/src/components/MessageBubble.tsx`

```tsx
import { Badge } from "./Badge";

export type MessageRole = "user" | "assistant";

export interface MessageBubbleProps {
  role: MessageRole;
  content: string;
  citations?: string[];
  className?: string;
}

export function MessageBubble({
  role,
  content,
  citations = [],
  className = "",
}: MessageBubbleProps) {
  const isUser = role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"} mb-3 ${className}`}>
      <div
        className={`max-w-[75%] rounded-lg px-4 py-2 ${
          isUser ? "bg-primary text-white" : "bg-surface border border-gray-200 text-text"
        }`}
      >
        <p className="text-sm whitespace-pre-wrap">{content}</p>
        {citations.length > 0 ? (
          <div className="mt-2 flex gap-1 flex-wrap">
            {citations.map((citation) => (
              <Badge key={citation} variant="info">
                {citation}
              </Badge>
            ))}
          </div>
        ) : null}
      </div>
    </div>
  );
}
```

### File: `web/src/components/Skeleton.tsx`

```tsx
export interface SkeletonProps {
  className?: string;
}

export function Skeleton({ className = "" }: SkeletonProps) {
  return <div aria-hidden="true" className={`animate-pulse bg-gray-200 rounded ${className}`} />;
}
```

### File: `web/src/components/Toast.tsx`

```tsx
import { useEffect } from "react";

export type ToastVariant = "success" | "error" | "info";

export interface ToastProps {
  message: string;
  variant?: ToastVariant;
  durationMs?: number;
  onDismiss?: () => void;
}

const variantClasses: Record<ToastVariant, string> = {
  success: "bg-green-600 text-white",
  error: "bg-red-600 text-white",
  info: "bg-primary text-white",
};

export function Toast({
  message,
  variant = "info",
  durationMs = 4000,
  onDismiss,
}: ToastProps) {
  useEffect(() => {
    if (!onDismiss || durationMs <= 0) {
      return;
    }
    const timer = setTimeout(onDismiss, durationMs);
    return () => clearTimeout(timer);
  }, [durationMs, onDismiss]);

  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={`fixed bottom-4 right-4 z-50 rounded-md px-4 py-3 text-sm font-medium shadow-lg ${variantClasses[variant]}`}
    >
      {message}
    </div>
  );
}
```

### File: `web/src/components/Modal.tsx`

```tsx
import { useEffect, type ReactNode } from "react";
import { createPortal } from "react-dom";

export interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  children: ReactNode;
  className?: string;
}

export function Modal({ isOpen, onClose, title, children, className = "" }: ModalProps) {
  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) {
    return null;
  }

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} aria-hidden="true" />
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`relative bg-surface rounded-lg shadow-xl p-6 max-w-md w-full ${className}`}
      >
        {title ? <h2 className="text-lg font-semibold text-text mb-3">{title}</h2> : null}
        {children}
        <div className="mt-4 flex justify-end">
          <button type="button" onClick={onClose} className="text-sm text-primary hover:underline">
            Close
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
```

### File: `web/src/components/EmptyState.tsx`

```tsx
import type { ReactNode } from "react";

export interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
}

export function EmptyState({ icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      {icon ? <div className="mb-4 text-4xl">{icon}</div> : null}
      <h3 className="text-lg font-semibold text-text">{title}</h3>
      {description ? <p className="text-sm text-gray-500 mt-1">{description}</p> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
```

### File: `web/src/components/__tests__/Button.test.tsx`

```tsx
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

import { Button } from "../Button";

describe("Button", () => {
  test("renders children and calls onClick", () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Save</Button>);
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onClick).toHaveBeenCalledOnce();
  });

  test("shows Loading and disables when isLoading", () => {
    render(<Button isLoading>Save</Button>);
    const button = screen.getByRole("button");
    expect(button).toBeDisabled();
    expect(button).toHaveTextContent("Loading...");
  });

  test("applies variant and size classes", () => {
    render(
      <Button variant="danger" size="lg">
        Delete
      </Button>,
    );
    const button = screen.getByRole("button");
    expect(button).toHaveClass("bg-danger");
    expect(button).toHaveClass("px-6");
  });

  test("respects disabled prop", () => {
    render(<Button disabled>Save</Button>);
    expect(screen.getByRole("button")).toBeDisabled();
  });
});
```

### File: `web/src/components/__tests__/Badge.test.tsx`

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { Badge } from "../Badge";

describe("Badge", () => {
  test("renders children", () => {
    render(<Badge>Active</Badge>);
    expect(screen.getByText("Active")).toBeInTheDocument();
  });

  test("applies variant class", () => {
    render(<Badge variant="success">OK</Badge>);
    expect(screen.getByText("OK")).toHaveClass("bg-green-100");
  });

  test("defaults to neutral variant", () => {
    render(<Badge>Neutral</Badge>);
    expect(screen.getByText("Neutral")).toHaveClass("bg-gray-100");
  });
});
```

### File: `web/src/components/__tests__/Card.test.tsx`

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { Card } from "../Card";

describe("Card", () => {
  test("renders title and children", () => {
    render(
      <Card title="Summary">
        <p>Body content</p>
      </Card>,
    );
    expect(screen.getByText("Summary")).toBeInTheDocument();
    expect(screen.getByText("Body content")).toBeInTheDocument();
  });

  test("omits title heading when not provided", () => {
    render(
      <Card>
        <p>Only body</p>
      </Card>,
    );
    expect(screen.queryByRole("heading")).not.toBeInTheDocument();
    expect(screen.getByText("Only body")).toBeInTheDocument();
  });
});
```

### File: `web/src/components/__tests__/EmptyState.test.tsx`

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { EmptyState } from "../EmptyState";

describe("EmptyState", () => {
  test("renders title and description", () => {
    render(<EmptyState title="No tickets" description="Ingest tickets to begin." />);
    expect(screen.getByText("No tickets")).toBeInTheDocument();
    expect(screen.getByText("Ingest tickets to begin.")).toBeInTheDocument();
  });

  test("renders action slot", () => {
    render(
      <EmptyState title="Empty" action={<button type="button">Add</button>} />,
    );
    expect(screen.getByRole("button", { name: "Add" })).toBeInTheDocument();
  });
});
```

### File: `web/src/components/__tests__/MessageBubble.test.tsx`

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { MessageBubble } from "../MessageBubble";

describe("MessageBubble", () => {
  test("renders content for user role", () => {
    render(<MessageBubble role="user" content="Hello there" />);
    expect(screen.getByText("Hello there")).toBeInTheDocument();
  });

  test("renders citations as badges", () => {
    render(<MessageBubble role="assistant" content="Answer" citations={["DOC-1", "DOC-2"]} />);
    expect(screen.getByText("DOC-1")).toBeInTheDocument();
    expect(screen.getByText("DOC-2")).toBeInTheDocument();
  });

  test("aligns user messages to the end", () => {
    const { container } = render(<MessageBubble role="user" content="Hi" />);
    expect(container.firstChild).toHaveClass("justify-end");
  });
});
```

### File: `web/src/components/__tests__/Skeleton.test.tsx`

```tsx
import { render } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { Skeleton } from "../Skeleton";

describe("Skeleton", () => {
  test("renders a pulsing placeholder", () => {
    const { container } = render(<Skeleton className="h-4 w-1/2" />);
    const el = container.firstChild as HTMLElement;
    expect(el).toHaveClass("animate-pulse");
    expect(el).toHaveClass("h-4");
    expect(el).toHaveAttribute("aria-hidden", "true");
  });
});
```

### File: `web/src/components/__tests__/Modal.test.tsx`

```tsx
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

import { Modal } from "../Modal";

describe("Modal", () => {
  test("renders nothing when closed", () => {
    render(
      <Modal isOpen={false} onClose={() => {}} title="Hidden">
        <p>Secret</p>
      </Modal>,
    );
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  test("renders dialog when open", () => {
    render(
      <Modal isOpen onClose={() => {}} title="Details">
        <p>Body</p>
      </Modal>,
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("Body")).toBeInTheDocument();
  });

  test("calls onClose on Escape", () => {
    const onClose = vi.fn();
    render(
      <Modal isOpen onClose={onClose} title="Details">
        <p>Body</p>
      </Modal>,
    );
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(onClose).toHaveBeenCalledOnce();
  });

  test("calls onClose when backdrop is clicked", () => {
    const onClose = vi.fn();
    render(
      <Modal isOpen onClose={onClose} title="Details">
        <p>Body</p>
      </Modal>,
    );
    fireEvent.click(screen.getByRole("dialog").parentElement!.firstChild as Element);
    expect(onClose).toHaveBeenCalledOnce();
  });
});
```

### File: `web/src/components/__tests__/Toast.test.tsx`

```tsx
import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";

import { Toast } from "../Toast";

describe("Toast", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  test("renders message with status role", () => {
    render(<Toast message="Saved" variant="success" />);
    expect(screen.getByRole("status")).toHaveTextContent("Saved");
  });

  test("uses alert role for error variant", () => {
    render(<Toast message="Failed" variant="error" />);
    expect(screen.getByRole("alert")).toHaveTextContent("Failed");
  });

  test("auto-dismisses after durationMs", () => {
    vi.useFakeTimers();
    const onDismiss = vi.fn();
    render(<Toast message="Hi" durationMs={1000} onDismiss={onDismiss} />);
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(onDismiss).toHaveBeenCalledOnce();
  });
});
```

### Build & verify commands

```powershell
# Front end (web/)
cd web
npm install
npm run lint      # oxlint → 0 warnings, 0 errors
npm test          # vitest → 22 passed (8 files)
npm run build     # tsc -b && vite build → dist/
npm run dev       # → http://localhost:5173

# Back end (repo root — unchanged)
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest     # → 59 passed, coverage ≥ 80%
```

### Line-by-line highlights

- `src/tokens.ts` — single source of truth for colors/spacing/radius/fonts; `tailwind.config.ts` imports it, so `bg-primary`, `p-md`, `rounded-lg` all resolve from one place.
- `ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>` — inherits native `<button>` attributes; `...rest` forwards them; `type = "button"` avoids accidental form submits.
- `Record<Variant, string>` maps — every variant key must have a class string; TypeScript enforces exhaustiveness.
- `verbatimModuleSyntax` — type-only imports use `import type` (e.g. `ReactNode`, `ButtonHTMLAttributes`); the barrel `index.ts` re-exports types with `export type`.
- `Modal` uses `createPortal(..., document.body)` so it escapes stacking contexts; Escape key + backdrop click call `onClose`; `role="dialog"` + `aria-modal` for accessibility.
- `Toast` auto-dismisses via `useEffect` + `setTimeout` cleanup; `role="alert"` for errors, `role="status"` otherwise.
- `MessageBubble` is purely presentational — `role` drives alignment (`justify-end` for user), `citations` render as `Badge`s.
- `vitest.config.ts` — `environment: "jsdom"` for DOM APIs; `setupFiles` loads jest-dom matchers and explicit RTL `cleanup()` (needed because vitest globals are off).
- Tests use explicit `import { describe, expect, test, vi } from "vitest"` — no reliance on global test APIs.
