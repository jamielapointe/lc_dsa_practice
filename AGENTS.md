# lc_dsa_practice Agent Instructions

> **Mission:** Multi-language LeetCode/DSA, embedded/safety-critical systems, Google Crubit C++23 <-> Rust Edition 2024 interop, and pure SPARK Ada 2022 Gold
> katas under root `MIT` `LICENSE`. Humans: see [README.md](README.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## 1. Commands & Verification Gates

Run all tools from repo root via `pixi run` (versions pinned in `pixi.toml`, `pyproject.toml`, `Cargo.toml`, `CMakePresets.json`, `alire.toml`, `pixi.lock`;
never hand-edit `pixi.lock` or run `pip install`, `uv`, or global `cmake`/`cargo`):

- **Environment:** `pixi install` (CMake presets build in `build/<preset>`; Cargo builds in `build/cargo/`)
- **Tests & Proofs:** `pixi run test`, `test-cpp`, `cpp-ci-debug`, `cpp-release`, `cpp-systems-no-rtti`, `cpp-asan`, `cpp-ubsan`, `cpp-tsan`, `test-python`,
  `test-rust`, `miri-systems`, `prove-katas`, `test-aunit`, `ada-format-check`, `test-baremetal-mmio`, `spark-practice`, `crubit-bootstrap`, `test-interop`,
  `interop-release`, `examples-interop`, `clippy-interop`
- **Quality & Benchmarks:** `pixi run cov-cpp`, `cov-python`, `cov-rust` (>= 85%), `check-traceability`, `typecheck`, `audit`, `notebook-check`, `clippy`,
  `lint`, `lint-md`, `format-toml`, `format-cmake`, `format-cpp`, `format-rust`, `cpp-benchmark`, `cpp-benchmark-build` (local-only Google Benchmark)
- **Pre-Commit Local CI:** `pixi run check-agentic-hygiene && pixi run pre-commit && pixi run test` (add `cpp-tsan`, `cpp-systems-no-rtti`, `miri-systems`,
  `check-traceability` for systems/concurrency; run `pixi run format-toml` after TOML edits).

## 2. Operational Boundaries

- **Always:** Work on an isolated `<type>/<issue-number>-<slug>` branch off `main`; run targeted checks first and full local CI before committing; keep
  `.agents/` portable (zero host-local paths or user-only plugin assumptions for `/swarm` and Remote Agents); fix root causes and preserve untouched comments.
- **Ask First:** Destructive remote/data/schema actions, new dependencies, governance/ruleset changes, or missing language (`cpp`, `python`, `rust`) when
  scaffolding problems.
- **Never:** Commit directly to `main`, pass `--no-verify`, merge PRs autonomously without explicit user instruction, commit secrets/scratch/`data/` telemetry,
  weaken assertions, use remote MCP file-mutation tools, or push local TDD-red stubs from `/leetcode-setup` or `/systems-setup`.
- **Git & GitHub:** `github-mcp-server` (`mimir-agent-kit_github`) is primary for remote GitHub ops. `gh` CLI (`--body-file -` heredocs) is a permitted partner
  for unmodeled REST/GraphQL endpoints (rulesets, merge settings, releases) or when plugins/MCP are absent (`/swarm`). Local `git` handles working-tree edits,
  commits, and pushes.

## 3. Non-Discoverable Architectural & Domain Invariants

- **Tracks & Bans:** Active tracks: Common C++23 (`common`), C++23/ISO C23/Python/Rust Ed. 2024 LeetCode (`leet_code`, `leet_code_c`), systems (`systems`,
  `systems_c`), Crubit FFI (`interop::crubit`), and 14 SPARK Ada 2022 Gold katas (`spark_katas`). Never recreate legacy `include/` or `tests/` paths, `lc_dsa`,
  or retired Go/Nebius tracks.
- **Split TOML & Cargo Exclusions:** `pixi.toml` owns Pixi workspace/deps/tasks; `pyproject.toml` owns PEP 621/735 (`uv_build`) and Python/lint config. Keep
  `src/rust/crash_course`, `src/rust/interop`, `examples/interop`, and `test/rust/interop` excluded from root `Cargo.toml`.
- **Local-Only Benchmarks:** `BUILD_BENCHMARKS` defaults to `OFF` in `CMakeLists.txt`; benchmarks MUST NEVER run on GitHub Actions CI
  (`.github/workflows/ci.yml`), and `data/` telemetry stays gitignored.
- **MIT Zero-Copyleft & Pure SPARK:** Root `LICENSE` (`MIT`) forbids committing GPLv3 GNAT RTS sources; bare-metal ARM64 MMIO synthesizes its minimal RTS
  out-of-tree under `build/`. Pure SPARK katas forbid TLA+ and JVM dependencies.
- **CI & Agentic Budgets:** `.github/workflows/ci.yml` gates `main`, `feat/**`, `fix/**` (pin Actions/hooks to verified 40-char SHAs). Keep `AGENTS.md` plain
  Markdown (no frontmatter/BOM, `< 6,500 B` target / `< 10,000 B` cap), `.agents/rules/*.md` `< 7,600 B`, `SKILL.md` `< 14,000 B` with `"Do NOT use for..."` /
  `"Don't use for..."` negative triggers, and `references/*.md` `< 20,000 B` (`pixi run check-agentic-hygiene`,
  `pixi run pytest test/python/scripts/test_agent_rules.py`).

## 4. Progressive-Disclosure Index

- **Scoped Rules (`.agents/rules/`):**
  - `.agents/rules/cpp-and-c23.md` (`glob`) — Common C++23, C++23/ISO C23 LeetCode, CMake presets, Clang style/tidy.
  - `.agents/rules/python.md` (`glob`) — Typed Python, Ruff, `basedpyright`/`ty`, LeetCode contracts, pytest, coverage, Marimo.
  - `.agents/rules/rust.md` (`glob`) — Rust Ed. 2024 workspace, Clippy/rustfmt, LeetCode & Systems Rust, Cargo exclusions.
  - `.agents/rules/systems-engineering.md` (`glob`) — Fixed-capacity embedded/safety invariants, OS adapters, `test_support`, TSan, ASPICE.
  - `.agents/rules/crubit-interop.md` (`glob`) — Hermetic Crubit bootstrap, `-stdlib=libc++`, STL-free headers, single-`staticlib` rule.
  - `.agents/rules/spark-katas.md` (`glob`) — Pure SPARK Ada 2022 Gold katas, AUnit ASan/UBSan, ARM64 PL011 MMIO, `spark-practice` isolation.
  - `.agents/rules/benchmarks.md` (`model_decision`) — Local Google Benchmark suites, Bayesian BEST + ROPE promotion, telemetry hygiene.
- **Plugins, Skills & Docs:** `.agents/plugins/leetcode/plugin.json` (`leetcode-setup`, `leetcode` MCP via `pixi run --quiet leetcode-mcp`; `~/.env`
  `LEETCODE_SESSION`), `.agents/plugins/spark-practice/plugin.json` (`spark-tdd-coach`), `.agents/plugins/systems/plugin.json` (`systems-setup`),
  `.agents/skills/optimization-loop/SKILL.md`, `.agents/skills/rust-systems-tdd-coach/SKILL.md`, `docs/systems/`, `docs/interop/crubit.md`,
  `notebooks/benchmark_telemetry_explorer.py`, `CMakePresets.json`, `pixi.toml`, `pyproject.toml`.
