# Day 1 — Reproducible Environments & Idiomatic Python

> **Evolving Project:** Atlas Copilot — an enterprise support-and-knowledge copilot.
> **Module:** M1 — Python Foundations for AI Engineers.
> **Goal:** Turn an empty folder into a professional, reproducible Python project that any teammate can clone and run in minutes.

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

Today you build the **foundation** of Atlas Copilot. Before any AI feature exists, you will:

- Design a **package layout** — deciding where each future piece of code will live.
- Set up a **reproducible environment** using `uv`, so anyone can recreate your exact setup.
- Configure **Ruff** (a code-quality tool) and **pytest** (a testing tool) as automated "gates".
- Create a working command-line entrypoint: `atlas --version`.
- Write a **README** that explains the project to a stranger.

### Why is this topic important?

Imagine you build an amazing app on your laptop, but when your teammate clones the repo it crashes immediately — wrong Python version, missing libraries, different folder structure. That is the #1 reason projects fail in teams. **Reproducibility** means: *clone → run → it works*, every time, on any machine.

### Where is it used in real-world applications?

- Every professional Python project on GitHub uses a `pyproject.toml` + lockfile.
- Companies like Anthropic, OpenAI, and Netflix require lint + test gates before any code merges.
- "It works on my machine" is the most expensive sentence in software engineering.

---

## 2. Prerequisites

You need only basic computer skills. Specifically:

| Concept | What it means | Do you need it today? |
|---|---|---|
| **Terminal / command line** | A text window where you type commands instead of clicking | Yes — you will run commands like `uv sync` |
| **Python basics** | Variables, functions, `print()` | Helpful but not required — today's code is simple |
| **Git basics** | Saving snapshots of code (commit/push) | Helpful — Day 1 ends with a commit |
| **Folder structure** | Knowing that files live inside folders | Yes |

**If you've never used a terminal:** On Windows, open **PowerShell** (search "PowerShell" in the Start menu). Commands look like `uv sync`. Press `Enter` to run them.

---

## 3. Learning Objectives

By the end of today you should be able to:

1. Explain what a **package** is and why projects use `src/` layout.
2. Explain what `pyproject.toml` does and what each section means.
3. Run `uv sync` and explain what it created (`.venv`, `uv.lock`).
4. Explain what a **linter** and a **test runner** are and why they matter.
5. Write a `main()` function and expose it as a command-line tool.
6. Write a README that lets a stranger set up your project.
7. Run `ruff check`, `ruff format`, `pytest`, and `atlas --version` successfully.

---

## 4. Concept-by-Concept Explanation

### 4.1 What is a "project" vs a "script"?

- A **script** is one `.py` file you run once: `python hello.py`.
- A **project** is a folder with many files, dependencies, tests, and tooling — something that grows over weeks.

Atlas Copilot is a project. It will have dozens of files by Day 20. Today we give it a skeleton that can grow.

**Analogy:** A script is a single sheet of paper with a recipe. A project is a commercial kitchen — it has stations (folders), recipes (modules), quality checks (tests), and a head chef (the README).

### 4.2 Package layout — where does code live?

Python organizes code into **packages**: folders containing `.py` files plus an `__init__.py` file that marks the folder as a package.

We use the **`src/` layout**:

```
project/
├── src/
│   └── atlas_copilot/      ← the actual package
│       ├── __init__.py
│       └── cli.py
├── tests/                  ← all tests live here
├── pyproject.toml          ← project config
└── README.md
```

**Why `src/`?** It prevents a classic bug: Python accidentally importing your *source* files instead of the *installed* package. With `src/`, the only way to import `atlas_copilot` is through the installed package — which is what real users get.

### 4.3 `pyproject.toml` — the project's ID card

This single file tells tools everything about the project:

- `[project]` — name, version, description, Python version requirement.
- `[project.scripts]` — creates a command you can type in the terminal (`atlas`).
- `[dependency-groups]` — dev-only tools (pytest, ruff) that users don't need.
- `[build-system]` — how the package is built into an installable unit.
- `[tool.ruff]` / `[tool.pytest.ini_options]` — tool-specific settings.

**Analogy:** `pyproject.toml` is like the label on a medicine bottle — ingredients (dependencies), dosage (version), and warnings (requirements) all in one place.

### 4.4 What is `uv`?

`uv` is a modern Python **package manager** — a tool that installs libraries and manages the Python environment. Think of it as an app store for Python code, but faster and reproducible.

Key commands:

| Command | What it does |
|---|---|
| `uv sync` | Read `pyproject.toml` + `uv.lock`, create `.venv`, install everything |
| `uv run <cmd>` | Run a command inside the project environment |
| `uv add <pkg>` | Add a dependency and update the lockfile |
| `uv add --dev <pkg>` | Add a dev-only dependency |

**`.venv`** is a private folder containing its own Python + libraries, so your project never pollutes (or gets polluted by) the system Python.

**`uv.lock`** is a frozen snapshot of *exact* versions of every dependency. Commit it to git — it's what makes builds reproducible.

### 4.5 What is a linter? (Ruff)

A **linter** is a tool that automatically checks code style and catches bugs — like a spell-checker for code. Ruff is extremely fast and combines many checks:

- `E` — style errors (line too long, bad spacing)
- `F` — real bugs (unused imports, undefined names)
- `I` — import sorting
- `UP` — modern Python syntax suggestions
- `B` — bug-prone patterns
- `SIM` — overly complicated code that can be simplified

`ruff format` is the auto-formatter — it rewrites code to a consistent style, like `black` but faster.

### 4.6 What is pytest?

**pytest** is a **test runner**: you write small functions that check your code works, and pytest runs them all and reports pass/fail.

```python
def test_add():
    assert 1 + 1 == 2   # if this is False, the test fails
```

Tests are your safety net. When you change code on Day 10, tests tell you instantly if you broke something.

### 4.7 What is a CLI entrypoint?

A **CLI** (Command-Line Interface) is how users interact with your program by typing commands. `atlas --version` prints the version — the simplest possible CLI.

Python's `argparse` module builds CLIs: you describe arguments, it parses `sys.argv` (the words typed after the command), and calls your code.

### 4.8 What is a README?

The README is the front page of your project. A good README answers: *What is this? How do I install it? How do I run it? How do I test it?* It's the first thing a reviewer or teammate reads.

---

## 5. Syntax and Code Examples

### 5.1 `__init__.py` — marking a package

```python
"""Atlas Copilot - enterprise support-and-knowledge copilot."""

__version__ = "0.1.0"
```

Line by line:

- `"""..."""` — a **docstring**: a string literal that documents the module. Tools and humans read it.
- `__version__ = "0.1.0"` — a module-level constant. Dunder names (double underscores) are conventions Python recognizes.

### 5.2 `cli.py` — the command-line entrypoint

```python
"""Command-line interface for Atlas Copilot."""

import argparse

from atlas_copilot import __version__


def main() -> None:
    """Entry point for the ``atlas`` command."""
    parser = argparse.ArgumentParser(
        prog="atlas",
        description="Atlas Copilot - enterprise support-and-knowledge copilot.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"atlas-copilot {__version__}",
    )
    parser.parse_args()
```

Line by line:

- `import argparse` — load the argument-parsing library.
- `from atlas_copilot import __version__` — import the version string from our package.
- `def main() -> None:` — defines a function named `main`. `-> None` is a **type hint** saying it returns nothing.
- `argparse.ArgumentParser(...)` — creates the parser. `prog="atlas"` sets the program name shown in help text.
- `parser.add_argument("--version", ...)` — declares a flag. `action="version"` means: when this flag appears, print the version and exit.
- `parser.parse_args()` — reads `sys.argv`, matches flags, and either calls actions or errors out.

**Expected output** of `atlas --version`:

```
atlas-copilot 0.1.0
```

### 5.3 `pyproject.toml` — annotated

```toml
[project]
name = "atlas-copilot"          # package name (pip install atlas-copilot)
version = "0.1.0"               # semantic version
description = "Enterprise support-and-knowledge copilot"
requires-python = ">=3.12"      # minimum Python version
dependencies = []               # runtime libraries (none yet)

[project.scripts]
atlas = "atlas_copilot.cli:main"  # creates `atlas` command → calls main()

[dependency-groups]
dev = ["pytest>=8.0", "ruff>=0.6"]  # tools only needed for development

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/atlas_copilot"]   # tell hatchling where the code is

[tool.ruff]
target-version = "py312"
line-length = 100
src = ["src", "tests"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM", "TID"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q"
```

### 5.4 A pytest test

```python
import pytest

from atlas_copilot import __version__
from atlas_copilot.cli import main


def test_no_args_runs_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["atlas"])
    main()


def test_version_output(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["atlas", "--version"])
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code == 0
    out = capsys.readouterr().out
    assert f"atlas-copilot {__version__}" in out
```

Key pytest fixtures used:

- `monkeypatch` — temporarily replaces things (here, `sys.argv`) and restores them after the test.
- `capsys` — captures printed output so tests can assert on it.
- `pytest.raises(SystemExit)` — asserts that the code inside `with` raises `SystemExit` (which `--version` does, with code 0).

**Expected output:** `2 passed`

---

## 6. Practical Implementation

### Step-by-step: building the scaffold

**Step 1 — Create the folder structure**

```
mkdir src\atlas_copilot
mkdir tests
```

**Step 2 — Write `pyproject.toml`** (see §5.3)

**Step 3 — Write the package files**

- `src/atlas_copilot/__init__.py`
- `src/atlas_copilot/cli.py`
- Placeholder modules: `models.py`, `ingestion.py`, `api.py`, `agents.py` — empty files with a docstring, so future days have an obvious home.

**Step 4 — Install uv** (one-time, per machine)

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Step 5 — Sync the environment**

```powershell
uv sync
```

This creates `.venv\`, installs Python 3.12 if needed, installs pytest + ruff, and builds `atlas-copilot` itself.

**Step 6 — Run the gates**

```powershell
uv run ruff check .          # lint
uv run ruff format --check . # formatting
uv run pytest                # tests
uv run atlas --version       # the CLI
```

**Step 7 — Write the README** with setup, usage, dev commands, architecture placeholder, and a status table.

### Common mistakes and solutions

| Mistake | Symptom | Fix |
|---|---|---|
| Running `pytest` instead of `uv run pytest` | `pytest: command not found` | Always use `uv run` so the project venv is used |
| Forgetting `__init__.py` | `ModuleNotFoundError` | Every package folder needs `__init__.py` |
| Editing files but tests still fail | Stale install | Re-run `uv sync` after changing `pyproject.toml` |
| Committing `.venv/` | Huge repo, broken clones | `.venv` is in `.gitignore` — never commit it |
| Line longer than 100 chars | `E501` ruff error | Run `uv run ruff format .` |

---

## 7. Real-World Use Cases

- **Open-source libraries** (e.g., `httpx`, `pydantic`) all use `pyproject.toml` + lockfiles so contributors get identical environments.
- **CI/CD pipelines** run `ruff check` + `pytest` on every pull request — the same gates you set up today.
- **Docker images** are built from a lockfile so the container has exact dependency versions.
- **`src/` layout** is the standard recommended by the Python Packaging Authority (PyPA).

---

## 8. Hands-on Exercises

### Beginner

1. Run `uv run atlas --version` and write down the output.
2. Run `uv run ruff check .` — what does "All checks passed!" mean?
3. Open `pyproject.toml` and find: the package name, the Python version requirement, and the dev dependencies.

### Intermediate

4. Add a second CLI flag `--help`-style greeting: modify `cli.py` so `atlas hello` prints `Hello from Atlas Copilot`. Write a test for it.
5. Change `line-length` in `pyproject.toml` to 88, run `uv run ruff format .`, and observe what changes.
6. Run `uv run python -c "import atlas_copilot; print(atlas_copilot.__version__)"` and explain why it works.

### Advanced

7. Add a dependency (`uv add httpx`), inspect how `pyproject.toml` and `uv.lock` change, then remove it (`uv remove httpx`).
8. Configure ruff to also select the `C90` (complexity) rules and see if your code passes.
9. Write a `conftest.py` in `tests/` that prints the Python version at session start.

---

## 9. Mini Project / Daily Assignment

**Assignment: Atlas Copilot Day 1 Scaffold**

**Requirements:**

- Repository scaffolded with `src/atlas_copilot/` package layout.
- `uv`-managed environment (`pyproject.toml` + `uv.lock`).
- Ruff configured and passing; pytest configured and passing.
- Working `atlas --version` CLI entrypoint.
- README covering: prerequisites, setup (`uv sync`), usage, lint/test commands, architecture placeholder, project status.
- Submitted via git: branch → commit → pull request → review.

**Expected input/output:**

| Command | Expected output |
|---|---|
| `uv sync` | Creates `.venv`, installs deps, no errors |
| `uv run ruff check .` | `All checks passed!` |
| `uv run pytest` | `2 passed` |
| `uv run atlas --version` | `atlas-copilot 0.1.0` |

**Acceptance criteria:**

- [ ] A teammate can clone the repo and run `uv sync && uv run pytest` successfully.
- [ ] No `.venv`, `__pycache__`, or `.pytest_cache` committed.
- [ ] README lets a stranger set up the project without asking questions.
- [ ] `atlas --version` works from a fresh clone.

---

## 10. Interview Preparation

**Q1: What is the difference between `pip` and `uv`?**
A: Both install Python packages. `uv` is faster (written in Rust), manages Python versions itself, and uses a universal lockfile format. `pip` is the older standard tool.

**Q2: Why use a `src/` layout?**
A: It prevents Python from importing your source directory directly instead of the installed package, which hides packaging bugs until production.

**Q3: What is a lockfile and why commit it?**
A: `uv.lock` pins the exact version of every dependency (including transitive ones). Committing it guarantees every machine and CI run gets identical code.

**Q4: What does `requires-python = ">=3.12"` mean?**
A: The project needs Python 3.12 or newer. Tools like `uv` will auto-download the right version.

**Q5: Scenario — a teammate says "it works on my machine." What do you check?**
A: Did they run `uv sync`? Are they using `uv run` vs system Python? Is `uv.lock` committed? Is `.python-version` present?

**Q6: What is the difference between dependencies and dev-dependencies?**
A: `dependencies` ship with the package (users need them). `dependency-groups.dev` are tools for development only (pytest, ruff) — end users never install them.

---

## 11. Common Mistakes and Best Practices

**Mistakes:**

- Installing packages globally (`pip install`) instead of using `uv add` — pollutes your system and isn't reproducible.
- Forgetting `uv run` — commands fail or use the wrong environment.
- Committing `.venv/` or `__pycache__/` — bloats the repo; `.gitignore` prevents this.
- Writing a README that only says "install and run" — a good README teaches.

**Best practices:**

- Run the three gates before every commit: `ruff check`, `ruff format --check`, `pytest`.
- Keep `uv.lock` committed; update it only via `uv add`/`uv remove`/`uv sync`.
- Use semantic versioning: `0.1.0` → `0.2.0` for features, `0.1.1` for fixes.
- Small commits with clear messages: `Day 1: scaffold Atlas Copilot`.

---

## 12. Daily Revision

**Key takeaways:**

- A **project** ≠ a script — it has structure, tooling, and tests.
- `src/` layout + `pyproject.toml` + `uv.lock` = reproducible environment.
- `uv sync` creates `.venv`; `uv run` executes inside it.
- Ruff = lint + format; pytest = tests; both are gates.
- `atlas --version` proves the CLI entrypoint works end-to-end.
- README is part of the deliverable, not an afterthought.

**One-line summary:** *Day 1 is about discipline — set up the project so correctly that every future day builds on solid ground.*

---

## 13. Self-Assessment

### MCQs

1. What does `uv sync` create?
   - a) A Git repository  b) A `.venv` folder with dependencies  c) A Docker image  d) A test file

2. Which file pins exact dependency versions?
   - a) `README.md`  b) `uv.lock`  c) `.python-version`  d) `cli.py`

3. What does `action="version"` do in argparse?
   - a) Prints help  b) Prints version and exits  c) Runs the program  d) Saves version to file

4. Why is `.venv` gitignored?
   - a) It's too small  b) It's machine-specific and huge  c) It's secret  d) It's auto-generated docs

5. Which ruff rule catches unused imports?
   - a) E501  b) F401  c) B008  d) SIM108

### Conceptual questions

6. Explain why `src/` layout prevents a class of bugs. Give an example.
7. What happens if a teammate clones your repo but doesn't have Python 3.12? How does `uv` help?
8. Why are dev dependencies separated from runtime dependencies?

### Coding questions

9. Write a `main()` function that prints `Atlas Copilot v0.1.0` when called with no arguments.
10. Add a `--name` argument to the CLI that prints `Hello, <name>!`.

### Practical problem-solving

11. Your teammate runs `pytest` and gets "command not found." Diagnose and fix.
12. `ruff check` reports `E501 line too long` on line 42 of `cli.py`. Describe two ways to fix it.

### Answer Key

1. **b** — `uv sync` creates `.venv` and installs all deps.
2. **b** — `uv.lock` pins exact versions.
3. **b** — prints version and exits with code 0.
4. **b** — `.venv` is machine-specific, huge, and auto-generated.
5. **b** — F401 = unused import.
6. Without `src/`, Python can import files directly from the source folder, hiding the fact that the package isn't properly installed. With `src/`, imports only work through the installed package — bugs surface immediately.
7. `uv` reads `.python-version` / `requires-python` and auto-downloads the correct Python version, so the teammate doesn't need to install it manually.
8. Dev tools (pytest, ruff) are only needed by developers, not end users. Separating them keeps installs small and avoids leaking dev tools into production.
9. ```python
   def main() -> None:
       print("Atlas Copilot v0.1.0")
   ```
10. ```python
    parser.add_argument("--name", default="world")
    args = parser.parse_args()
    print(f"Hello, {args.name}!")
    ```
11. They're running system `pytest`, not the project one. Fix: `uv run pytest`.
12. Either shorten the line (break it up) or run `uv run ruff format .` to auto-format, or increase `line-length` in `pyproject.toml` (not recommended).

---

## 14. End-of-Day Completion Checklist

- [ ] I can explain what `pyproject.toml`, `uv.lock`, and `.venv` each do.
- [ ] I ran `uv sync`, `uv run ruff check .`, `uv run pytest`, and `uv run atlas --version` successfully.
- [ ] I understand the `src/` layout and why `__init__.py` matters.
- [ ] I completed the Beginner and Intermediate exercises.
- [ ] I wrote the README with setup, usage, and architecture sections.
- [ ] I committed and pushed the Day 1 scaffold to GitHub.
- [ ] I scored at least 8/12 on the self-assessment.
- [ ] **Topics needing more practice:** argparse advanced usage, semantic versioning, git branching for PRs.

---

*Next: [Day 2 — Typed, Testable, Reviewable Python](day-02-typed-models.md) — domain models, error hierarchies, mypy, and coverage gates.*
