# Contributing to lc_dsa_practice

This guide covers the development workflow, security policies, dependency maintenance, and [`MIT` licensing](LICENSE).

## Development workflow

1. **Environment setup**: install [Pixi](https://pixi.sh), then:

   ```bash
   pixi install
   pixi run test
   ```

   For optional shell auto-activation, install [direnv](https://direnv.net) `>= 2.38.2` (`pixi global install direnv`) and run `direnv allow` against the
   tracked `.envrc` (re-run after reviewing `pixi.toml` or `pixi.lock` changes); place machine-local overrides in gitignored `.envrc.local`.

2. **Pre-commit verification**: `prek` hooks enforce formatting, static analysis, secret scanning, and workflow security:

   ```bash
   pixi run install-hooks   # install prek Git pre-commit hook shim and prepare hook envs
   pixi run pre-commit      # runs prek over the full repository
   ```

3. **Targeted checks**:

   ```bash
   pixi run test-cpp        # GoogleTest via the dev-debug workflow preset (ASan, UBSan, clang-tidy)
   pixi run cpp-ci-debug    # GoogleTest via ci-debug workflow preset (ASan, UBSan, clang-tidy)
   pixi run cpp-systems-no-rtti # systems & examples compiled with -fno-exceptions -fno-rtti (systems-no-rtti)
   pixi run test-python     # pytest 9+ (hypothesis, pytest-randomly)
   pixi run test-rust       # cargo test --workspace --all-targets
   pixi run miri-systems    # hermetic Rust nightly Miri strict-provenance check on systems crate
   pixi run clippy          # cargo clippy --workspace --all-targets -- -D warnings
   pixi run cov-python      # Python coverage, >= 85%
   pixi run cov-cpp         # C++ coverage, >= 85%
   pixi run cov-rust        # Rust line coverage (cargo-llvm-cov via mise), >= 85%
   pixi run tools-bootstrap # install locked non-PyPI Rust CLIs into build/mise (mise install --locked)
   pixi run tools-lock-check # verify mise.lock consistency against mise.toml (mise lock --check)
   pixi run cpp-tsan        # ThreadSanitizer, required for anything in src/cpp/systems
   pixi run cpp-benchmark   # Google Benchmark suite workflow (local only, never on CI)
   pixi run cpp-benchmark-build # build benchmark executable
   pixi run shm-pubsub-example  # run multi-process SPMC shared-memory camera example + verifier
   pixi run crubit-bootstrap    # clone pinned Crubit, verify Rust 1.101.0 sysroot, build generators
   pixi run test-interop        # build and test Crubit C++23 <-> Rust 2024 interop suite (Debug)
   pixi run interop-release     # build and test Crubit C++23 <-> Rust 2024 interop suite (Release/LTO)
   pixi run examples-interop    # build C++23 and Rust 2024 Crubit showcase demo executables
   pixi run clippy-interop      # run cargo clippy (-D warnings) across interop Rust crates
   pixi run alire-setup         # pin immutable alire-index SHA, select GNAT/GPRbuild & audit crate origins
   pixi run prove-katas         # prove all 14 SPARK Ada 2022 modules at Gold level 4 (cvc5, z3, altergo)
   pixi run ada-format-check    # gnatformat --no-subprojects --check across all 3 Ada/SPARK GPR projects
   pixi run test-aunit          # build & run 60-test AUnit + GNAT.Debug_Pools suite under ASan + UBSan
   pixi run test-baremetal-mmio # prove & cross-build freestanding ARM64 PL011 MMIO ELF (+ QEMU smoke test)
   pixi run spark-practice      # 14-module TDD SPARK Ada 2022 & C23/C++23 FFI practice CLI
   pixi run check-traceability  # systems specs (docs/systems) <-> GoogleTest RecordProperty / Rust // requirements: IDs
   pixi run typecheck           # basedpyright (strict) && ty check
   pixi run audit               # deptry, pip-audit, and Cargo supply-chain audit (workspace + interop)
   pixi run notebook-check      # marimo check --strict notebooks/
   pixi run format-toml-check   # tombi format --check
   pixi run lint
   pixi run format-check
   ```

4. **Polyglot toolchain sourcing & split TOML configuration**: See
   [`docs/adr/0001-polyglot-toolchain-sourcing-policy.md`](docs/adr/0001-polyglot-toolchain-sourcing-policy.md) for the full 3-tier Pixi-First + hardened
   Alire architecture and Upstream-vs-Decouple policy:
   - `pixi.toml` (`requires-pixi = ">=0.86.0"`) owns `conda-forge` native ABI libs/compilers (`python`, `numpy`, `scipy`, `gtest`, `benchmark`, LLVM/Clang/
     `libcxx`, `cmake`, `ninja`, `ccache`, `actionlint`, `rust`, `rust-src`, `mise`), 4 Pixi environments (full local `default` plus lean CI environments
     `ci-cpp`, `ci-rust`, `ci-spark` enforcing `[feature.no-sdist.pypi-options] no-build = true`), and workspace tasks.
   - `pyproject.toml` owns PEP 621/735 package metadata (`uv_build`), pure-Python / self-contained Rust PyPI wheels (including `tombi`, `zizmor`, `gersemi`),
     and tool config (`ruff`, `basedpyright`, `ty`, `pytest`, `deptry`, `coverage`, `rumdl`, `tombi`), kept in lockstep with `pixi.toml` and PEP 723 scripts
     by `test/python/scripts/test_pep723_parity.py`.
   - `mise.toml` + 3-platform `mise.lock` (driven by Pixi-hosted `mise` isolated in `build/mise/`) pin non-PyPI Rust CLIs (`cargo-audit`, `cargo-deny`,
     `cargo-llvm-cov`) with SHA-256 checksums and lock-time GitHub Artifact Attestations (`pixi run tools-lock-check`).
   - Run `pixi run format-toml` (`tombi`) after TOML edits; CI and `prek` fail if TOML files are unformatted or if `pixi.lock`/`mise.lock` drift.

## Code conventions

- All repository code and manifests are licensed under the root [`MIT` `LICENSE`](LICENSE) (`SPDX_LICENSE "MIT"` in `CMakeLists.txt`, CPS `PACKAGE_INFO`,
  and SPDX 3.0.1 `SBOM`; `license = "MIT"` in `Cargo.toml` and `pyproject.toml`).
- C++23 and ISO C23 (`-std=c23`) with CMake 4.5+ (`CMD_NON_TARGET_DIRECTIVE SEND_ERROR`, `FILE_SET HEADERS` and `FILE_SET sources TYPE SOURCES`,
  CPS `PACKAGE_INFO`, SPDX 3.0.1 `SBOM`), LLVM/Clang 23.1.5+, Google style (`.clang-format`, enforced via the local `pixi run clang-format -i` pre-commit
  hook), and strict `.clang-tidy`. Drive CMake only via
  `CMakePresets.json` Schema v11 (`pixi run cmake --workflow --preset <name>` for `dev-debug`, `ci-debug`, `dev-release`, `systems-no-rtti`, `asan`,
  `ubsan`, `tsan`, `coverage`, `benchmark`, `interop-*`; plus `sysroot-release`, `cross-aarch64`, and `cross-riscv64` configure/build presets), never an ad hoc
  configure.
- Rust crates target Rust (Edition 2024, `resolver = "3"`, `rust-version = "1.101"`; Crubit's hermetic sysroot pins `1.101.0`).
  `pixi run miri-systems` verifies `src/rust/systems` under strict-provenance Miri (caching the nightly toolchain/sysroot in `build/miri/` and isolating
  ephemeral artifacts in `build/miri-target/`), and `pixi run audit` audits both root `Cargo.lock` and standalone interop crates alongside Python dependencies.
- Python 3.15 (`PEP 649` native annotations; `TID251` bans `from __future__ import annotations`; `PEP 810` `lazy import`, `PEP 814` `frozendict`,
  `PEP 661`, `PEP 750`), double quotes, 88 columns, grouped imports, Google-style docstrings, 23 Ruff families (`RUF201` full rule names), strict
  typing via `basedpyright` + `ty`, and >= 85% branch coverage (`pixi run cov-python`) across `src/python/leet_code`, `leetcode_mcp`, and `scripts/tools`.
- SPARK Ada 2022 (`pragma Ada_2022;`, `SPARK_Mode => On`, `-ffp-contract=off` in `spark_katas.gpr`, `test/aunit/spark_katas_tests.gpr`, and
  `examples/ada/baremetal_uart_mmio/baremetal_uart_mmio.gpr`), initialized via `pixi run alire-setup` (`scripts/ci/setup_alire.py` pinning an immutable
  40-char `alire-index` commit SHA and rejecting mutable `/refs/heads/` crate origins), formatted via `pixi run ada-format` (`gnatformat`), proved to 100%
  Gold VCs via `pixi run prove-katas`, and strictly free of tracked FSF `GPL-3.0-or-later` GNAT runtime sources (bare-metal ARM64 ZFP RTS files synthesize
  out-of-tree under gitignored `build/baremetal_uart_mmio/rts/`).
- Workspace plugins live in `.agents/plugins/{leetcode,spark-practice,systems}` (supporting both Free and LeetCode Premium problems via user-local `~/.env`
  `LEETCODE_SESSION`, never committed to git).
- Shared C++23 header-only utilities live in `src/include/common/*.hpp` (`namespace common`, CMake interface target `common::common`, linked across all C++
  tracks); C++ LeetCode code lives in namespace `leet_code`; C++ systems code lives in namespace `systems`; ISO C23 systems code lives in `src/c/systems` with
  public headers in `src/include/systems/*.h`.
- Crubit C++23 <-> Rust 2024 interop code lives under `src/{include,cpp,rust}/interop/crubit`, `examples/interop/crubit`, and `test/{cpp,rust}/interop/crubit`
  (see [`docs/interop/crubit.md`](docs/interop/crubit.md) for `-stdlib=libc++` isolation and public-header purity rules).
- New problems start in a TDD-red state: stubs compile and tests assert the correct answers.
- Systems code follows `.agents/plugins/systems/skills/systems-setup/references/safety.md`: no heap after initialization,
  `noexcept` APIs returning `std::expected` (or `[[nodiscard]] enum <name>_error` in C23), no RTTI, OS calls isolated in an adapter, POSIX portability.
- Benchmarks in `benchmarks/{cpp,c}/systems` are local-only and must never run in CI. Benchmark telemetry in `data/` is strictly
  gitignored and must never be committed. Performance improvements require Bayesian BEST verification ($P(\text{better}) \ge 0.95$ with ROPE)
  with zero unit test regressions; explore runs interactively via `pixi run marimo edit notebooks/benchmark_telemetry_explorer.py`.

## Commits and pull requests

- Create a feature branch and open a pull request against `main`; CI must be green on every matrix job.
- Keep commits focused. Update `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, and `.agents/rules/*.md` whenever layout, tasks, or conventions change.

## GitHub Actions and security pinning

1. **Immutable commit SHAs**: every `uses:` directive specifies a 40-character commit SHA followed by a version comment:

   ```yaml
   uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
   ```

2. **Least privilege**: workflows declare the minimum `permissions:`.

3. **Pre-commit freezing**: remote hooks in `.pre-commit-config.yaml` (run via `prek`) are pinned to commit SHAs with `# frozen: vX.Y.Z`.

4. **Security linters**: workflows are validated by `actionlint` and `zizmor` locally and in CI.

5. **Branch ruleset, lean CI environments & isolated CI caching**: `.github/workflows/ci.yml` runs the 20 required ruleset check runs across pull requests
   targeting `main`, `feat/**`, and `fix/**` (enabling stacked PR CI). `lint-and-hygiene` and `python-tests` use the full `default` Pixi environment, while
   16/20 CI jobs plus `CodeQL (c-cpp)` run lean sdist-free environments (`ci-cpp`, `ci-rust`, `ci-spark` with `no-build = true`). `actions/cache` keys
   strictly isolate `build/.ccache` per build/sanitizer flavor (`release`, `coverage`, `asan`, `ubsan`, `tsan`, `crubit` with `CCACHE_BASEDIR` and
   `CCACHE_NOHASHDIR=true`), separate `cargo-test-` vs. `cargo-cov-` `build/cargo` caches, and cache `build/miri`, `build/crubit`, `build/mise`, and Alire
   (`~/.local/share/alire` + `~/.config/alire`) independently.

## Automated dependency maintenance

Renovate (`renovate.json5`) enforces a 3-day global release-age cooldown (`minimumReleaseAge: "3 days"`) plus a 4-day safety buffer
(`minimumReleaseAge: "4 days"` on `pixi`, `pep621`, `pep723`, and `mise`) to eliminate 72-hour timestamp-skew races against native solver cutoffs, and opens
grouped pull requests before 6:00 AM on Mondays (Pacific): `github-actions`, `pre-commit-hooks` (with `renovatebot/pre-commit-hooks` split to monthly
`renovate-pre-commit-hook`), `pixi-dependencies` (including PEP 723 scripts), `cargo-dependencies`, `mise-cli-tools` (updating `mise.toml` and `mise.lock`
natively via `MISE_SAFE=1`, including the `rustsec/rustsec` `cargo-audit/v*` override), Alire custom managers (`alire-project/alire`, pinned `alire-index`
SHA, `GNAT-FSF-builds`, and `AdaCore/aunit`), and weekly `lockFileMaintenance` (`pixi.lock`, keeping `minimumReleaseAge: null`). Native 3-day release-age
enforcement is live in both `pixi.toml` (`[workspace.exclude-newer]` and `[workspace.pypi-exclude-newer]`, `cutoff = "3d"`) and `mise.toml`
(`minimum_release_age = "3d"`); temporary exemptions for Dec 27–30 packages are prunable after `2027-01-02 09:00Z` via `pixi workspace exclude-newer prune`
and `pixi workspace exclude-newer unexempt --pypi annotated-types gersemi httpcore2 httpx2 rumdl sse-starlette tombi types-pyyaml zizmor` (tracked in
Issue #135). See
[`docs/adr/0001-polyglot-toolchain-sourcing-policy.md`](docs/adr/0001-polyglot-toolchain-sourcing-policy.md) for the Upstream `conda-forge` PR vs. Local
Decoupling decision policy. Check the Dependency Dashboard issue for pending updates and verify all CI matrix jobs before merging.
