---
name: leetcode-setup
description: Sets up LeetCode DSA practice problems in modern C++23 (CMake + Google Test), Python 3.15 (pytest 9+), Rust 1.100+ (cargo test), or Go 1.27.4+ (go test) in this repository. The user MUST specify the language (cpp, python, rust, or go); ask if it is missing. Fetches problem data via the leetcode MCP server (tool get_problem), then generates documented headers/modules/packages, stub implementations that build cleanly, and comprehensive 4-tier test suites that start in the TDD red state.
---

# LeetCode Setup Skill (C++23, Python, Rust, and Go)

## 🔗 Related Skills

- **cpp-pro**: Modern C++23 (LLVM/Clang 23.1.5+), RAII, memory safety, strict compiler conformance (C++ path).
- **cmake-pro**: Target-based CMake 4.5+, Presets v11, `FILE_SET` (`HEADERS`/`SOURCES`), `leet_code_add_library`, CPS `PACKAGE_INFO`, SPDX 3.0.1 `SBOM`, CTest
  (C++ path).
- **python-pro**: Python 3.15, Pixi (`>= 0.84.2`), ruff, basedpyright, ty, pytest 9+, hypothesis (Python path and MCP server).
- **rust-pro**: Modern Rust 1.100+ (Edition 2024), zero-allocation, Google Rust Styleguide, strict clippy, cargo (Rust path).
- **go-pro**: Modern Go 1.27.4+ (`go = { version = ">=1.27.4", build = "cgo_*" }`, `GOTOOLCHAIN=local`), Google Go Styleguide, `gofmt`, `go vet`,
  `go fix -diff`, `go test -race`, `for b.Loop()` (Go path).

---

## Use this skill when

- The user asks to "set up", "initialize", "add", or "scaffold" a LeetCode problem, e.g. "Set up LeetCode #2 in C++", "Scaffold LeetCode two-sum in Python",
  "Set up LeetCode #1 in Rust", or "Set up LeetCode #146 in Go".
- A developer wants to start the Test-Driven Development (TDD) cycle for a LeetCode problem in C++23, Python, Rust, or Go.

## Do not use this skill when

- Implementing the actual algorithm (this skill produces stubs that return dummy values to establish the TDD red state).
- Working on low-level / systems C++, C, or Rust (`src/{cpp,c,rust}/systems/`; use `systems-setup` to scaffold those - Go is never used for systems tracks),
  the plugin itself, or general project configuration.

---

## Step 0: Determine the language (REQUIRED)

The user MUST specify the language: **`cpp`** (also "C++", "c++23"), **`python`** (also "py", "python3"), **`rust`** (also "rs"), or **`go`** (also "golang",
"go1.27").

- If the language is missing or ambiguous, STOP and ask the user which one they want. Never guess or default.
- If the user wants multiple languages, run the whole workflow once per language, reusing the same issue/branch.

Language-specific templates and conventions live in the reference files; read the one that matches before generating files:

- C++23: [references/cpp.md](references/cpp.md)
- Python: [references/python.md](references/python.md)
- Rust: [references/rust.md](references/rust.md)
- Go 1.27.4+: [references/go.md](references/go.md)

## Repository layout (all languages)

| Purpose | C++ | Python | Rust | Go |
| --- | --- | --- | --- | --- |
| Public API | `src/include/leet_code/<slug_snake>.hpp` | `src/python/leet_code/<slug_snake>.py` | `src/rust/leet_code/src/<slug_snake>.rs` | `src/go/leet_code/<slug_snake>/<slug_snake>.go` |
| Implementation | `src/cpp/leet_code/<slug_snake>.cpp` | (same module) | (same module) | (same package) |
| Tests | `test/cpp/leet_code/<slug_snake>_test.cpp` | `test/python/leet_code/test_<slug_snake>.py` | `test/rust/leet_code/<slug_snake>_test.rs` | `src/go/leet_code/<slug_snake>/<slug_snake>_test.go` |
| Build registration | `src/cpp/leet_code/CMakeLists.txt`, `test/cpp/leet_code/CMakeLists.txt` | none (package auto-discovered via `PYTHONPATH`) | `src/rust/leet_code/src/lib.rs` (`pub mod <slug_snake>;`), `src/rust/leet_code/Cargo.toml` (`[[test]]`) | none (subpackage of root `go.mod`: `module github.com/jamielapointe/lc_dsa_practice`) |

`slug_snake` is the LeetCode slug with hyphens replaced by underscores (`add-two-numbers` -> `add_two_numbers`). For Go, each problem subpackage uses a
lowercase single-word `package <slug_without_hyphens_or_underscores>` declaration (`package addtwonumbers`, `package twosum`) per the Google Go Styleguide.

---

## Autonomous Execution Workflow

### Step 1: Verify clean Git workspace

Before doing anything, verify the git workspace is clean (`git status`). If it is not clean, stop immediately and tell the user to clean it first.

### Step 2: Standard GitHub workflow

All GitHub interactions MUST use the `github-mcp-server` tools (never `gh` or `git push`). Before making code changes:

1. Update main locally: `git checkout main && git fetch --all --prune && git pull`.
2. Use `github-mcp-server` to create a GitHub issue describing the problem (include the language).
3. Use `github-mcp-server` to create a remote feature branch associated with the issue.
4. `git fetch` and check out that branch locally.

### Step 3: Query problem data via the MCP server

Invoke the `leetcode` MCP server tool `get_problem`:

```json
{ "tool": "get_problem", "arguments": { "problem_query": "<problem_number_or_slug>" } }
```

The tool accepts a numeric ID (`2`, `#2`), URL slug (`add-two-numbers`), title, or full URL, and returns a `ProblemDetails` object:

- `frontend_id`, `question_id`, `title`, `slug`, `difficulty` (`Easy` | `Medium` | `Hard`), `is_paid_only`
- `description_markdown`: clean Markdown description
- `cpp_snippet`: official C++ starter code (use for `cpp`)
- `python_snippet`: official Python 3 starter code (use for `python`; may be empty, then derive the signature from the C++ snippet and the description)
- `rust_snippet`: official Rust starter code (use for `rust`; may be empty, then derive the signature from the C++ snippet and the description)
- `go_snippet`: official Go starter code (use for `go`; may be empty, then derive the signature from the C++ snippet and the description)
- `sample_test_case`, `example_test_cases`, `constraints` (math notation preserved, e.g. `10^4`), `topic_tags`, `hints`

#### LeetCode Premium (`is_paid_only: true`) & Credential Hot-Reload

Both free and **LeetCode Premium** (`is_paid_only: true`) problems are supported. `leetcode-mcp` automatically resolves `LEETCODE_SESSION` (and optional
`LEETCODE_CSRFTOKEN` / `csrftoken`) from `os.environ`, `~/.config/leetcode/credentials.env`, or `~/.env`, and **hot-reloads** updated credentials on the next
`get_problem` call without restarting Antigravity.

If `get_problem` fails with `PremiumProblemError` (missing or expired `LEETCODE_SESSION`, or an inactive Premium subscription):

1. **Never** ask the user to paste cookies into chat.

2. Prompt the user to copy `LEETCODE_SESSION` (and optionally `csrftoken`) from their authenticated browser DevTools (`Application -> Cookies ->
   https://leetcode.com`) and run this silent (`read -rs`) command in their own terminal to save them to `~/.env` with `0600` permissions:

   ```bash
   (
     umask 077
     printf 'LEETCODE_SESSION: ' && read -rs lc_session && printf '\n'
     printf 'LEETCODE_CSRFTOKEN (optional, press Enter to skip): ' && read -rs lc_csrf && printf '\n'
     touch ~/.env && chmod 600 ~/.env
     grep -v -E '^(export[[:space:]]+)?(LEETCODE_SESSION|LEETCODE_CSRFTOKEN|CSRFTOKEN|csrftoken)=' ~/.env > ~/.env.tmp || true
     printf 'LEETCODE_SESSION="%s"\n' "$lc_session" >> ~/.env.tmp
     if [ -n "$lc_csrf" ]; then printf 'LEETCODE_CSRFTOKEN="%s"\n' "$lc_csrf" >> ~/.env.tmp; fi
     chmod 600 ~/.env.tmp && mv ~/.env.tmp ~/.env
     unset lc_session lc_csrf
   )
   ```

3. Once the user confirms `~/.env` is updated (or if they choose a different problem instead), retry `get_problem` immediately — no restart is needed.

### Step 4: Generate files for the chosen language

Follow [references/cpp.md](references/cpp.md), [references/python.md](references/python.md), [references/rust.md](references/rust.md), or
[references/go.md](references/go.md) exactly. All produce:

1. A fully documented public API with an idiomatic modern interface **and** a LeetCode compatibility wrapper that matches the official signature.
2. A stub implementation that returns clean dummy values (never crashes or panics).
3. A 4-tier test suite (canonical, boundary, invariants, stress) whose assertions check the **actual correct answers**, so tests FAIL until the user implements
   the algorithm (TDD red).

### Step 5: Verify (via Pixi only)

Always run tools through `pixi run ...` so the hermetic toolchain is used. The exact commands are in the language reference. Verify that:

- everything builds / imports and static checks pass with zero warnings (`pixi run clippy`, `pixi run lint-go`, `pixi run ruff check`, `pixi run typecheck`),
- the new tests fail cleanly on assertions (no segfaults, sanitizer reports, panics, data races, or collection errors).

### Step 6: Report

Summarize the generated files, the verification output, and remind the user the tests are intentionally red. Never run `git push`, do not implement the
algorithm, and do not open a PR unless asked.
