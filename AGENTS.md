# AGENTS.md

Guidance for AI agents in `lc_dsa_practice` (root `MIT` `LICENSE`). Humans: see [README.md](README.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## Project overview & tracks

| Track | Purpose | Sources | Tests | Namespace / Crate / Pkg |
| :--- | :--- | :--- | :--- | :--- |
| Common C++23 | Shared header-only C++23 utilities (`common::common`) | `src/cpp/common/`, `src/include/common/` | `test/cpp/common/` | `common` |
| C++ LeetCode | DSA problems in modern C++23 | `src/cpp/leet_code/`, `src/include/leet_code/` | `test/cpp/leet_code/` | `leet_code` |
| C LeetCode | ISO C23 LeetCode (scaffolded; 0 problems) | `src/c/leet_code/`, `src/include/leet_code/` | `test/c/leet_code/` | `leet_code_c` |
| Python LeetCode | DSA problems in typed Python 3.15 | `src/python/leet_code/` | `test/python/leet_code/` | `leet_code` |
| Rust LeetCode | DSA problems in Rust 1.100+ (Ed. 2024) | `src/rust/leet_code/` | `test/rust/leet_code/` | `leet_code` |
| Systems C++, C23 & Rust | Low-level/embedded components (fixed capacity, zero steady-state heap) | `src/{cpp,c,rust}/systems/`, `src/include/systems/` | `test/{cpp,c,rust}/systems/` | `systems` / `systems_c` / `systems` |
| Rust Crash Course | Isolated TDD sub-workspaces (excluded from root `Cargo.toml`) | `src/rust/crash_course/` | per-exercise | standalone |
| Crubit Interop | Bidirectional C++23 <-> Rust 2024 FFI via Google Crubit | `src/{include,cpp,rust}/interop/crubit/`, `examples/interop/crubit/` | `test/{cpp,rust}/interop/crubit/` | `interop::crubit` / `rs_*` / `cc_*` |
| SPARK Ada 2022 & MMIO | 14-module pure SPARK 2014 Gold katas & ARM64 PL011 MMIO | `src/spark/`, `examples/ada/baremetal_uart_mmio/` | `test/aunit/` | `spark_katas` (`alire.toml`) |

Top-level layout:

- Build & env: `LICENSE` (`MIT`, `SPDX_LICENSE "MIT"`), `CMakeLists.txt` (`BUILD_{LEET_CODE,SYSTEMS,INTEROP,EXAMPLES,BENCHMARKS}`, `INSTALL_LC_DSA`),
  `CMakePresets.json` (v11), `cmake/`, `Cargo.toml` (`resolver = "3"`, Ed. 2024, `rust-version = "1.100"`), `rustfmt.toml`, `clippy.toml`, `.cargo/config.toml`,
  `alire.toml`, `gnat.adc`, `spark_katas.gpr`, `pixi.toml`, `pyproject.toml`, `pixi.lock`, `.envrc` (`direnv >= 2.38.2` `layout pixi`).
- Code, docs & tooling: `src/`, `test/`, `examples/{cpp,c}/systems/`, `examples/interop/crubit/`, `examples/ada/baremetal_uart_mmio/`,
  `benchmarks/{cpp,c}/systems/`, `docs/{systems/,interop/crubit.md}`, `notebooks/benchmark_telemetry_explorer.py` (Marimo `0.26+`),
  `scripts/{benchmarks,ci,crubit,examples,tools}/`.
- Automation: `.agents/{rules/,plugins/{leetcode,spark-practice,systems}/,skills/{optimization-loop,rust-systems-tdd-coach}/}`,
  `.github/workflows/{ci,scorecard}.yml`.

Never recreate legacy `include/`, `src/*.cpp`, or `tests/` paths, never use the `lc_dsa` namespace, and never reintroduce retired Go (`src/go/`, `go.mod`,
`.agents/rules/go.md`) or Nebius (`.agents/plugins/nebius/`) tracks.

## Toolchain rules (Pixi only)

- Run every tool via `pixi run` (`pixi.toml`, `requires-pixi = ">=0.84.2"`). Never run `pip install`, `uv`, global `cmake`/`cargo`, or system compilers. Clang
  23.1.5+, CMake 4.5+, Ninja, GoogleTest, Rust 1.100+, Python 3.15, ruff, basedpyright, ty, pytest 9+, marimo, tombi, deptry, pip-audit, prek, gersemi, and
  rumdl pin in `pixi.lock` (never hand-edit).
- Drive CMake strictly via presets (`build/<preset>`): `pixi run cmake --workflow --preset <name>`. Cargo artifacts isolate to `build/cargo/`
  (`CARGO_TARGET_DIR`).
- Split TOML: Pixi workspace/deps/tasks live in `pixi.toml`; PEP 621/735 (`uv_build`) and Python/lint configs live in `pyproject.toml`. Run
  `pixi run format-toml` after TOML edits.

```bash
pixi run test                                # C++ (dev-debug) + Python + Rust
pixi run test-cpp | cpp-ci-debug | cpp-release | cpp-systems-no-rtti | cpp-asan | cpp-ubsan | cpp-tsan
pixi run test-python                         # pytest 9+ (live-network tests deselected)
pixi run test-rust | miri-systems | clippy | format-rust # Rust tests, Miri (systems), Clippy, rustfmt
pixi run cov-cpp | cov-python | cov-rust     # coverage gates (>= 85%)
pixi run crubit-bootstrap | test-interop | interop-release | examples-interop | clippy-interop
pixi run prove-katas | test-aunit | ada-format-check | test-baremetal-mmio | spark-practice
pixi run cpp-benchmark | cpp-benchmark-build # local-only Google Benchmark suite
pixi run check-traceability                  # docs/systems <-> C++/C/Rust test traceability
pixi run typecheck | audit | notebook-check  # basedpyright+ty, deptry+pip-audit+Cargo audit, marimo --strict
pixi run format-toml | format-toml-check | format-cmake | format-cpp | lint | format | lint-md
pixi run pre-commit                          # full prek gate; run before every commit
```

## Scoped rules, plugins & cross-cutting guardrails

Flat `.agents/rules/*.md` index (Antigravity does not auto-load subfolder `AGENTS.md` below workspace root):

| Rule file | Trigger | Scope |
| :--- | :--- | :--- |
| `.agents/rules/cpp-and-c23.md` | `glob` | Common C++23, C++23/C23 LeetCode, CMake 4.5+, Clang 23.1.5+ |
| `.agents/rules/python.md` | `glob` | Python 3.15, Ruff 23 families, basedpyright/ty, LeetCode, Marimo, coverage |
| `.agents/rules/rust.md` | `glob` | Rust 1.100+ Ed. 2024, Clippy denied lints, LeetCode, Systems Rust, exclusions |
| `.agents/rules/systems-engineering.md` | `glob` | Embedded/safety invariants, `BoundedFifo`, OS adapters, `test_support`, ASPICE, TSan |
| `.agents/rules/crubit-interop.md` | `glob` | Hermetic Crubit bootstrap, `-stdlib=libc++`, STL-free headers, 1-staticlib rule |
| `.agents/rules/spark-katas.md` | `glob` | SPARK Ada 2022 Gold katas, AUnit ASan/UBSan, ARM64 PL011 MMIO, `spark-practice` |
| `.agents/rules/benchmarks.md` | `model_decision` | Local Google Benchmark suites, Bayesian BEST + ROPE, telemetry hygiene |

Workspace plugins & skills:

- **`.agents/plugins/leetcode`** (`leetcode-setup` + `leetcode` MCP via `pixi run --quiet leetcode-mcp`): scaffolds Free and **LeetCode Premium** problems
  (`LEETCODE_SESSION` hot-reloaded from `~/.env`); **user MUST specify language (`cpp`, `python`, or `rust`); ask if missing.**
- **`.agents/plugins/spark-practice`** (`spark-tdd-coach`, no MCP): 14-module TDD SPARK Ada 2022 Gold & polyglot FFI curriculum (`pixi run spark-practice`).
- **`.agents/plugins/systems`** (`systems-setup`, no MCP): scaffolds traceable specs (`docs/systems/<name>.md`), outline/stubs, and red tests (`cpp`, `c`, or
  `rust`).
- **`.agents/skills/optimization-loop`**: C++23 systems benchmarking + Bayesian BEST + ROPE optimization loop.
- **`.agents/skills/rust-systems-tdd-coach`**: TDD Rust 1.100+ Ed. 2024 crash course under `src/rust/crash_course/`.

Cross-cutting guardrails:

- **Local-only benchmarks**: `BUILD_BENCHMARKS` defaults to `OFF`; benchmarks MUST NEVER run on GitHub Actions CI, and `data/` telemetry is gitignored.
- **Root Cargo exclusions**: `src/rust/crash_course`, `src/rust/interop`, `examples/interop`, and `test/rust/interop` remain excluded from root `Cargo.toml`.
- **Scaffolding push ban**: `/leetcode-setup` and `/systems-setup` forbid `git push` so TDD-red stubs remain local.

## Quality gates & definition of done

| Area | Gate |
| :--- | :--- |
| C++23 & ISO C23 | `clang-format` (Google), `clang-tidy` (`WarningsAsErrors: "*"`), Google Integer Types, `-std=c23`, `-fno-exceptions -fno-rtti` (`cpp-systems-no-rtti`), ASan/UBSan/TSan, >= 85% (`cov-cpp`) |
| Rust 1.100+ | `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --workspace`, Miri (`miri-systems`), Cargo audit (`audit`), >= 85% (`cov-rust`) |
| Python 3.15 | `ruff` (23 preview families, `RUF201`), `basedpyright` strict + `ty`, pytest 9+ (`hypothesis`, `pytest-randomly`), `audit`, >= 85% (`src/python/leet_code`, `leetcode_mcp`, `scripts/tools`) |
| SPARK Ada 2022 | `gnatprove --level=4` (100% Gold, `-ffp-contract=off`), `gnatformat --check`, AUnit ASan/UBSan (`test-aunit`), out-of-tree ARM64 MMIO (`test-baremetal-mmio`, zero GPLv3 RTS) |
| Notebooks & Hygiene | Marimo `0.26+` (`notebook-check`), `gersemi` (100c), `rumdl` (160c GFM), `prek`, `tombi`, `gitleaks`, `actionlint`, `zizmor`, Renovate validator |

Done means `pixi run pre-commit` and `pixi run test` pass (plus `cpp-tsan`, `cpp-systems-no-rtti`, `miri-systems`, and `check-traceability` for
systems/concurrency changes). Fix root causes instead of suppressing; preserve untouched comments and docstrings.

## Git, GitHub & maintenance rules

- **Tooling boundary**: `github-mcp-server` (`mimir-agent-kit_github`) is primary for remote GitHub operations (issues, branches, PRs, reviews, check runs).
  `gh` CLI (`--body-file -` single-quoted heredocs) is a permitted partner for REST/GraphQL endpoints not modeled by MCP (ruleset updates, merge settings,
  release assets). Local `git` handles all working-tree edits, staging, commits (never `--no-verify`), and pushes (never use remote MCP file-mutation tools).
  Work on isolated `<type>/<issue-number>-<slug>` branches under `/github-flow-lifecycle`, never `main`.
- **CI**: `.github/workflows/ci.yml` runs the required ruleset checks on `main`, `feat/**`, and `fix/**` (`lint-and-hygiene`, `python-tests`, `cpp-tests`,
  `rust-tests`, `spark-katas` on Linux x86-64/arm64 + macOS; `cpp-coverage`, `sanitizers`, `rust-coverage`; `crubit-interop` on Linux x86-64 + macOS). Pin
  Actions/hooks to 40-char SHAs verified via GitHub MCP.
- **Antigravity 2.42.0 limits**: keep `AGENTS.md` (`< 10,000 B` / `< 2,200` tokens inside `20,000`-token `defaultRulesBudget`), every `.agents/rules/*.md`, and
  every `.agents/**/SKILL.md` strictly `< 24,000 B` post-include-expansion (every `SKILL.md < 14,000 B`, every `references/*.md` shard `< 20,000 B`), require
  explicit `"Do NOT use for..."` negative triggers in `100%` of `SKILL.md` YAML `description` fields, and verify via
  `pixi run pytest test/python/scripts/test_agent_rules.py`.
