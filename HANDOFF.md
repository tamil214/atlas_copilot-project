# Atlas Copilot — Session Handoff

> Read this first in any new chat session. It captures the full project state so work can continue without prior conversation context.

## Project

- **Repo**: `atlas_copilot-project` (local: `D:\Agentic AI Learnings\atlas_copilot\atlas_copilot-project`)
- **Remote**: `https://github.com/tamil214/atlas_copilot-project.git` — branch `main`, always commit + push after each day.
- **Program**: Python to Agentic AI — Evolving Project, day-by-day handbook in `docs/` (gitignored, docx files).
- **Learning guides**: `learning-guides/day-XX-*.md` — committed, updated every day to match implementation, each ends with a full source listing (§16).

## Status — Days 1–6 COMPLETE (all committed + pushed)

| Day | Milestone | Commit |
|-----|-----------|--------|
| 1 | uv scaffold, ruff/mypy/pytest gates, `atlas --version` CLI | `78b4f9c` |
| 2 | Typed domain models, error hierarchy, 80% coverage gate | `41d7273` |
| 3 | Ingestion pipeline: md/csv/rest loaders, retries, quality checks | `53800af` |
| 4 | Async FastAPI: `/health`, `/ingest`, `/documents` + Dockerfile | `864306d` |
| 5 | Reliable LLM calls: `/summarize`, `/telemetry`, schema validation, retries, cost cap | `baf5715` |
| 6 | React web client: Vite + TS, design tokens, 8-component library, 22 tests | `2af53c4` |

Latest commit: `2af53c4` on `main`, working tree clean.

## Daily workflow (follow every day)

1. Read the day's handbook docx in `docs/` (extract text: `python -c "import zipfile,re; ..."` on `word/document.xml`).
2. Implement the day per the handbook.
3. Update `README.md` + the day's learning guide to match the code (add §16 source listing).
4. Run gates:
   - Python (repo root): `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest` (59 tests, ≥80% coverage)
   - Web (`web/`): `npm run lint && npm test && npm run build` (22 tests)
5. Create assignment zip at `D:\Agentic AI Learnings\atlas_copilot\Atlas_Copilot_DayNN.zip` — same layout as Days 1–6: project files + `web/` (exclude `node_modules/`, `dist/`, `.env`, `docs/`, `learning-guides/`).
6. `git add` only implementation files + README + that day's guide → commit → `git push`.

## Environment gotchas (important)

- **Node.js**: installed at `C:\Program Files\nodejs` (v26.14.0), now on PATH. If a shell says `node: command not found`, restart the terminal/IDE.
- **PowerShell npm**: `npm.ps1` is blocked by execution policy — use `npm.cmd` or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
- **`.env`**: exists at repo root (gitignored) with `ATLAS_LLM_*` settings — `ATLAS_LLM_API_KEY=PASTE_YOUR_API_KEY_HERE` still needs the real key pasted in. Never commit it.
- **LLM provider**: OpenAI-compatible via `httpx`; tests use `FakeProvider` — never call a real API in tests.
- **`docs/` is gitignored** — handbook docx files are never committed.
- **`web/`**: separate npm project inside the repo; `package-lock.json` IS committed, `node_modules/`/`dist/` are not.

## Next up

- **Day 7**: wire the web UI to the Day 4/5 API (per Day 6 guide closing note) — handbook docx will be in `docs/`.
- Day 6 guide advanced exercises (optional): `TicketList` fetching `/documents`, `useToast()` hook, dark mode, Storybook.
