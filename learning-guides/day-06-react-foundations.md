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

```ts
// tailwind.config.ts
import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: "#2563eb", dark: "#1d4ed8" },
        surface: "#ffffff",
        text: "#1f2937",
        danger: "#dc2626",
      },
      borderRadius: { sm: "0.25rem", md: "0.5rem", lg: "1rem" },
    },
  },
  plugins: [],
} satisfies Config;
```

Now `bg-primary`, `text-text`, `rounded-md` use your tokens.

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
├── package.json
├── tailwind.config.ts
├── vite.config.ts
└── src/
    ├── main.tsx
    ├── App.tsx
    ├── tokens.ts           # design tokens (optional TS mirror)
    ├── index.css           # @tailwind directives
    └── components/
        ├── Button.tsx
        ├── Badge.tsx
        ├── Card.tsx
        ├── MessageBubble.tsx
        ├── Skeleton.tsx
        ├── Toast.tsx
        ├── Modal.tsx
        └── EmptyState.tsx
```

### Step-by-step

1. Scaffold: `npm create vite@latest web -- --template react-ts`
2. `cd web && npm install`
3. Add Tailwind: `npm install -D tailwindcss postcss autoprefixer && npx tailwindcss init -p`
4. Configure `tailwind.config.ts` with design tokens.
5. Add `@tailwind base/components/utilities` to `src/index.css`.
6. Build each component in `src/components/` with typed props.
7. Compose them in `App.tsx` layout shell.
8. Add tests: `npm install -D vitest @testing-library/react @testing-library/jest-dom`.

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
5. `npx tailwindcss init -p` → creates `tailwind.config.ts` + `postcss.config.js`.
6. Edit `tailwind.config.ts` — add design tokens (colors, radius) per §5.8.
7. Add `@tailwind base; @tailwind components; @tailwind utilities;` to `src/index.css`.
8. Create `src/components/` files: `Button.tsx`, `Badge.tsx`, `Card.tsx`, `MessageBubble.tsx`, `Skeleton.tsx`, `Toast.tsx`, `Modal.tsx`, `EmptyState.tsx` (§5 code).
9. Update `src/App.tsx` — layout shell composing the components (§5.9).
10. `npm install -D vitest @testing-library/react @testing-library/jest-dom jsdom` → test deps.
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
