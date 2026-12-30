# ADR 0001: Polyglot Toolchain Sourcing Policy & Upstream-vs-Decouple Governance

- **Status:** Accepted (implemented across PRs #147, #148, #149, and Issue #146)
- **Date:** 2026-12-29
- **Tracking Issues:** #136 (research & policy), #135 (upstream-blocked tracker & Pixi cooldown), #143 (PR 1), #144 (PR 2), #145 (PR 3), #146 (PR 4)
- **Target Platforms:** `linux-64` (`ubuntu-latest`), `linux-aarch64` (`ubuntu-24.04-arm`), `osx-arm64` (`macos-latest`)

## 1. Context & Problem Statement

Relying exclusively on `conda-forge` for fast-moving developer toolchains and CLI utilities repeatedly blocked upgrades and degraded CI latency across this
multi-language repository (`C++23`, `ISO C23`, `Python 3.15`, `Rust Edition 2024`, `Crubit`, and `SPARK Ada 2022`):

1. **Stalled Rust CLI feedstocks:** `cargo-audit` `0.23.0` shipped on `2026-11-10`, while `conda-forge/cargo-audit-feedstock` remained stalled at `0.22.1`
   for 10 months due to `rustsec/rustsec` multi-tag monorepo autotick breakage (`cargo-audit/v*`).
2. **Transient single-platform upload outages & multi-feedstock compiler lag:** `cmake` `4.5.2` timed out uploading `linux-64` from `cf-staging`
   (`conda-forge/cmake-feedstock#281`), and LLVM/Clang/`libcxx` `23.1.8` stalled across 5 interdependent feedstocks (`llvmdev`, `clangdev`, `lld`, `libcxx`,
   `compiler-rt`).
3. **Hidden cross-toolchain coverage hijacking:** Exporting global `LLVM_COV` and `LLVM_PROFDATA` in Pixi activation forced `cargo-llvm-cov` to use
   `conda-forge` `llvm-tools` (`23.1.7`) instead of `rustc 1.101.0`'s bundled `llvm-tools-preview` (`23.1.8`), risking a hard break on LLVM major skew.
4. **Heavy sdist builds inside monolithic CI environments:** Resolving a single `default` Pixi environment forced `nutpie-0.16.11.tar.gz` (fat-LTO Rust
   sdist blocked on `pymc-devs/nutpie#380` / `h5py#2993` `cp315` wheels) to compile across non-Python CI jobs and `CodeQL (c-cpp)`.
5. **Unpinned Alire index & broken CI cache paths:** `spark-katas` cached a nonexistent `~/.cache/alire` directory (Alire 2.1.1 stores state in
   `~/.local/share/alire` and `~/.config/alire`) and evaluated a floating `community` index vulnerable to mutable `/refs/heads/` origins (as seen in
   `aunit-27.0.0`, `AdaCore/aunit#57`).

The goal is a reproducible, SHA-256-verified, 3-platform polyglot toolchain architecture that eliminates chronic `conda-forge` CLI lag without breaking C/C++
or OpenBLAS native ABI boundaries, single-command local onboarding (`pixi install`), `.envrc` (`direnv` `layout pixi`), or OpenSSF Scorecard / `zizmor`
hygiene.

## 2. Decision Summary: Pixi-First 3-Tier Hybrid + Hardened Alire Boundary

We retain **Pixi** (`requires-pixi = ">=0.86.0"`) as the single top-level workspace orchestrator and task runner, layered into three explicit sourcing tiers
plus an orthogonal first-party layer for SPARK Ada and specialized Rust sysroots:

| Layer | Sourcing Mechanism | Lockfile / Integrity Anchor | Owned Packages / Tools |
| :--- | :--- | :--- | :--- |
| **Tier 1: Native ABI & Compilers** | `conda-forge` (`pixi.toml` `[feature.*.dependencies]`) | `pixi.lock` (SHA-256) | `python`, `numpy`, `scipy`, `gtest`, `benchmark`, 10 LLVM/Clang/`libcxx*` pkgs, `cmake`, `ninja`, `ccache`, `actionlint`, `rust`, `rust-src`, `mise` |
| **Tier 2: Official PyPI Wheels** | Pixi `[feature.*.pypi-dependencies]` & `pyproject.toml` | `pixi.lock` (SHA-256) + `check_pyproject_pixi_parity()` | Pure-Python & self-contained Rust/PyO3 libs (`cyclopts`, `httpx`, `structlog`, `polars`, `pydantic`, `pyyaml`, `mcp`, `plotly`, `markdownify`, `pymc`, `arviz-*`, `nutpie`) and `py3-none-*` / `cp315` CLIs (`tombi`, `zizmor`, `gersemi`, `ruff`, `rumdl`, `prek`, `ty`, `basedpyright`, `deptry`, `pip-audit`, `marimo`, `pytest*`) |
| **Tier 3: Non-PyPI Static CLIs** | Pixi-hosted MIT `mise` (`aqua:` backend, `mise.toml`) | `mise.lock` v5 (3-platform SHA-256 + GitHub Artifact Attestations) | `cargo-audit` (`0.23.0`), `cargo-deny` (`0.22.3`), `cargo-llvm-cov` (`0.9.4`) |
| **Orthogonal First-Party Layer** | `scripts/lib/rust_dist.py` (`static.rust-lang.org`) & `scripts/ci/setup_alire.py` (`alr`) | Committed SHA-256 digests + 40-char `ALIRE_INDEX_COMMIT` + fail-closed `alire.lock` audit | Crubit `rustc-dev` + `1.101.0` sysroot, nightly Miri (`2026-12-30`), SPARK Ada 2022 (`gnat_native`, `gprbuild`, `gnatprove`, `sparklib`, `aunit`, `gnatformat_bin`) |

## 3. Architectural Rationale by Research Scope (Issue #136)

### 3.1 Scope Item 1: Rust Toolchain Sourcing & Contingency Trigger

- **Decision:** Keep stable `rust` (`>=1.101.0`) and `rust-src` (`>=1.101.0`) on `conda-forge` inside `[feature.rust.dependencies]` for now; unify Crubit
  (`scripts/crubit/bootstrap_crubit.py`) and Miri (`scripts/ci/run_miri.py`) downloads on shared `scripts/lib/rust_dist.py`.
- **Why stable Rust remains on `conda-forge` today:**
  1. **Cooldown absorption:** `conda-forge/rust-feedstock` ships on a 1–4 day lag on Rust's 6-week cadence (e.g., `1.101.0` released `2026-12-24`, landed
     `2026-12-28`). Against our 3-day release-age cooldown, net steady-state lag is ~1 day.
  2. **Single-tool onboarding & `conda-forge/rustup` absence:** No `conda-forge/rustup` feedstock exists (HTTP 404). Keeping `rust` in Pixi preserves
     zero-global-install onboarding (`pixi install`), `.envrc` (`layout pixi`), bundled `llvm-tools-preview` (`LLVM 23.1.8-rust-1.101.0-stable`), and the
     conda Linux linker configuration.
  3. **`nutpie` sdist build coupling:** Until `pymc-devs/nutpie#380` / `h5py#2993` deliver `cp315` wheels, `nutpie-0.16.11.tar.gz` compiles Rust via
     `maturin` during `pixi install` in the `default` environment and requires `cargo`/`rustc` inside Pixi.
  4. **Hermetic separation for Crubit & Miri:** `scripts/lib/rust_dist.py` centralizes target-triple detection, HTTPS-only streaming downloads with retries,
     fail-closed SHA-256 verification, zip-slip/symlink-safe tar extraction, atomic JSON stamps, and `channel-rust-<version>.toml` manifest parsing for both
     Crubit (`1.101.0` + `rustc-dev`, scoped `RUSTC_BOOTSTRAP=1` under `build/crubit/`) and Miri (pinned nightly `2026-12-30` under `build/miri/`).
- **Why `mise` `core:rust` was NOT adopted for Rust:** Upstream `jdx/mise` delegates `core:rust` to `rustup` (`RUSTUP_HOME`) and does not record per-platform
  tarball SHA-256 digests in `mise.lock`.
- **Explicit Stable-Rust Contingency Trigger:** Migrate stable Rust off `conda-forge` onto `scripts/lib/rust_dist.py` (`channel-rust-<version>.toml`,
  exporting `CARGO_TARGET_<TRIPLE>_LINKER="$CONDA_PREFIX/bin/clang"` on Linux) **if and only if BOTH conditions hold**:
  1. `default` no longer builds Rust sdists during `pixi install` (`nutpie 0.17.0+` ships 3-platform `cp315` wheels or is isolated out of `default`), **AND**
  2. `conda-forge/rust-feedstock` stalls `> 7–10 days` on a stable release or drops support for `linux-64`, `linux-aarch64`, or `osx-arm64`.

### 3.2 Scope Item 2: Rust CLI Tools & Non-PyPI Static Binaries

- **Decision:** Provision `cargo-audit` (`0.23.0`), `cargo-deny` (`0.22.3`), and `cargo-llvm-cov` (`0.9.4`) through **Pixi-hosted MIT-licensed `mise`**
  (`mise >= 2026.12.21` in `[feature.rust.dependencies]`, 0-day lag on `conda-forge` across all 3 platforms) backed by `mise.toml` (`aqua:` backend) and a
  committed 3-platform `mise.lock`. Migrate `tombi` (`>=1.12.10`) and `zizmor` (`>=1.33.1`) to `[feature.py-dev.pypi-dependencies]` (official `py3-none-*`
  wheels; note PyPI `cargo-deny` is an abandoned `0.14.2` trap and must never be used).
- **Hermeticity, verification, and Renovate properties:**
  - **Offline-safe integrity (`mise.toml` + `mise.lock` v5):** `github_attestations = true` and `[settings.aqua] github_attestations = true` verify GitHub
    Artifact Attestations at `mise lock` time (recording `provenance = "github-attestations"` for `taiki-e/cargo-llvm-cov` alongside per-platform SHA-256
    checksums for all 9 artifacts). `locked_require_checksum = true` and `locked_verify_provenance = false` ensure `mise install --locked` (`pixi run
    tools-bootstrap`) validates SHA-256 checksums without making extra attestation API calls or breaking offline/cached runs.
  - **Zero `.envrc` / host-config leakage:** `[feature.rust.activation.env]` pins all 7 `MISE_*` isolation variables under repo-local `build/mise`
    (`MISE_DATA_DIR`, `MISE_CACHE_DIR`, `MISE_STATE_DIR`, `MISE_TRUSTED_CONFIG_PATHS`, `MISE_GLOBAL_CONFIG_FILE`, `MISE_SYSTEM_CONFIG_FILE`,
    `MISE_IGNORED_CONFIG_PATHS`). Global `mise activate` is never enabled, avoiding the officially unsupported `mise activate` vs. `direnv` (`layout pixi`)
    `PATH` conflict while keeping `.envrc` and `test/python/scripts/test_envrc.py` untouched.
  - **Native Renovate automation:** Renovate v45+ natively runs `MISE_SAFE=1 mise lock` (requiring `mise >= 2026.7.12`, needing zero `allowedUnsafeExecutions`
    on Mend Renovate Cloud) to update `mise.toml` and `mise.lock` atomically, paired with a `packageRules` override (`overrideDatasource: "github-releases"`,
    `overridePackageName: "rustsec/rustsec"`, `extractVersion: "^cargo-audit/v(?<version>.*)$"`) for the `rustsec/rustsec` monorepo tags and CI/pre-commit
    enforcement via `pixi run tools-lock-check` (`mise lock --check`).
- **Rejected Alternatives:**

| Candidate | Why Rejected for Non-PyPI Rust CLIs |
| :--- | :--- |
| **`cargo install`** | Compiles from source on every runner/machine; no binary SHA-256 lockfile; unhermetic `~/.cargo/bin`. |
| **Cargo `-Z bindeps`** | Unstable nightly-only Cargo feature; compiles from source; incompatible with stable root workspace. |
| **`cargo-binstall`** | GPL-3.0 licensing scrutiny; no `linux-aarch64` `conda-forge` package; no multi-platform binary checksum lockfile. |
| **`aquaproj/aqua`** | Strictly dominated by `mise`'s built-in `aqua:` registry engine; lacks a native Renovate manager and requires a PR-mutating bot with `contents: write` to refresh `aqua-checksums.json`. |
| **`taiki-e/install-action`** | GitHub Actions only — creates severe local-dev vs. CI version and verification drift. |
| **Standalone `mise` / `jdx/mise-action`** | Adds a second global onboarding CLI, introduces extra third-party GitHub Action surface, and conflicts with `direnv` `layout pixi`. |
| **Private `rattler-build` / `prefix.dev` channel** | Disproportionate 3-platform feedstock maintenance overhead for public binaries that already ship signed upstream releases. |
| **Nix Flakes** | High rewrite cost; dynamic-linker friction with Alire GNAT FSF binaries, macOS arm64 SDK churn, and Crubit `-stdlib=libc++`. |

### 3.3 Scope Item 3: C/C++ Toolchain & Build Tools

- **All 10 LLVM/Clang/`libcxx*` packages stay on `conda-forge`:**
  - Live release inspection of `llvm/llvm-project` confirmed `llvmorg-23.1.6`, `23.1.7`, and `23.1.8` ship **zero `macOS-ARM64` binary tarballs** (hard
    3-platform disqualifier; last `macOS-ARM64` asset was `llvmorg-23.1.5`).
  - Upstream Linux archives (1.05–1.92 GB) lack conda-forge's `clang++.cfg`, conda sysroot, GCC `libstdc++` ABI alignment (`gtest`, `benchmark`), and macOS
    `libcxx` parity (27 `osx-arm64` packages in `pixi.lock` link `libcxx`, and Crubit depends on `-stdlib=libc++` isolation).
- **Build tools (`cmake`, `ninja`, `ccache`, `gersemi`) & `actionlint`:**

| Tool | Sourcing Verdict | Empirical Latency & Provenance Evidence |
| :--- | :--- | :--- |
| **`cmake`** | **Keep on `conda-forge`** | Normal `conda-forge` latency is **+3–11 hours** (`4.5.2` `linux-64` was a transient `cf-staging` timeout). PyPI `scikit-build` lagged **+9–12 days** and **skipped `4.5.0`**. Moving `cmake` to `mise` hits a 19-job CI/CodeQL/`spark-katas`/`python-tests`/`.envrc`/IDE CMake Tools blast radius. |
| **`ninja`** | **Keep on `conda-forge`** | `conda-forge` shipped `1.13.2` in **+8.5 hours**; PyPI `scikit-build` lagged **283 days (9 months)** and skipped `1.13.1`. |
| **`ccache`** | **Keep on `conda-forge`** | `conda-forge` shipped `4.14.4` in **+10 hours**; PyPI `ccache-bin` is a third-party repackage (`cpp-linter/ccache-wheel`). |
| **`actionlint`** | **Keep on `conda-forge`** | Already at latest `1.7.12` on `conda-forge`; no official PyPI package (`actionlint-py` is third-party). |
| **`gersemi`** | **Keep in `[pypi-dependencies]`** | Official Day-0 3-platform `cp315` wheels (`0.30.1`). |

- **Coverage & formatting decoupling (PR #147):**
  - Removed global `LLVM_COV` / `LLVM_PROFDATA` from Pixi activation so `cargo-llvm-cov` automatically selects `rustc`'s bundled `llvm-tools-preview`
    (`LLVM 23.1.8`) with zero version-mismatch warnings while `scripts/ci/cpp_coverage.py` continues finding conda-forge `llvm-cov`/`llvm-profdata` via
    `PATH`.
  - Replaced third-party `pre-commit/mirrors-clang-format` (`v23.1.8` / `ssciwr/clang-format-wheel`) with a `repo: local` `pixi run clang-format -i` hook in
    `.pre-commit-config.yaml`, eliminating `23.1.8` vs. `23.1.7` skew across local dev and CI `lint-and-hygiene` (which runs on `default`).

### 3.4 Scope Item 4: Python / Scientific Stack & Lean CI Environments

- **Hard OpenBLAS ABI boundary:** `python` (`>=3.15.3,<3.16`), `numpy` (`>=2.5.4`), and `scipy` (`>=1.18.1`) MUST remain on `conda-forge` so `numpy` and
  `scipy` dynamically share `$CONDA_PREFIX/lib/libopenblas` and `libgfortran`. PyPI wheels vendor separate `libscipy_openblas64_*.so` copies, causing dual
  OpenBLAS thread pools and broken `threadpoolctl` sharing. (`numpy 2.6.0` remains blocked by `numba 0.68.1`'s `numpy<2.6` cap via `pymc`/`pytensor`,
  tracked in #135.)
- **Pure-Python & Rust/PyO3 PyPI wheel boundary:** Pure-Python and self-contained Rust/PyO3 libraries (`cyclopts`, `httpx`, `structlog` in
  `[feature.py-base.pypi-dependencies]`; `arviz-base`, `arviz-stats`, `markdownify`, `mcp`, `nutpie`, `plotly`, `polars`, `pydantic`, `pymc`, `pyyaml` via
  editable `lc-dsa-practice` in `pyproject.toml [project.dependencies]`) and wheel-backed dev CLIs (`tombi`, `zizmor`, `gersemi`, `ruff`, `rumdl`, `prek`,
  `ty`, `basedpyright`, `deptry`, `pip-audit`, `marimo`, `pytest*`) resolve from PyPI with SHA-256 locks in `pixi.lock`.
  `test/python/scripts/test_pep723_parity.py::check_pyproject_pixi_parity()` enforces exact specifier parity across `pyproject.toml`, `pixi.toml`, and all
  PEP 723 script/notebook headers.
- **4 Pixi environments & `no-build = true` CI sdist isolation (PR #149):**
  - `default` (`py-base`, `cpp`, `rust`, `py-dev`, `py-spark-test`, `scientific`): full local dev, `lint-and-hygiene`, `python-tests`.
  - `ci-cpp` (`py-base`, `cpp`, `no-sdist`): C++ release/`systems-no-rtti`, coverage, ASan/UBSan/TSan, Crubit interop, `CodeQL (c-cpp)`.
  - `ci-rust` (`py-base`, `rust`, `no-sdist`): Rust tests, Miri, Rust coverage.
  - `ci-spark` (`py-base`, `cpp`, `py-spark-test`, `no-sdist`): SPARK proofs, `gnatformat`, AUnit, bare-metal ARM64 MMIO, `test_spark_practice.py`.
  - `[feature.no-sdist.pypi-options] no-build = true` enforces **zero PyPI sdists** across 16/20 CI jobs plus `CodeQL (c-cpp)`, isolating `nutpie-0.16.11`
    sdist builds out of non-Python CI.

#### Verified PR #149 Cold-Cache CI Wall-Clock Improvements

| CI Job | Before Lean Envs | After PR #149 (`ci-*`) | Wall-Clock Reduction |
| :--- | :--- | :--- | :--- |
| `CodeQL (c-cpp)` | ~12m 14s | **4m 40s** | **-62%** |
| `Rust Tests (ubuntu-24.04-arm)` | ~5m 10s | **56s** | **-82%** |
| `Rust Tests (macos-latest)` | ~12m 25s | **1m 39s** | **-87%** |
| `C++ Tests (ubuntu-24.04-arm)` | ~7m 25s | **1m 20s** | **-82%** |
| `C++ Tests (macos-latest)` | ~16m 22s | **3m 35s** | **-78%** |
| `Crubit Interop (macos-latest)` | ~33m 03s | **18m 41s** | **-43%** |

### 3.5 Scope Item 5: Hardened Ada/SPARK Alire Boundary & Upstream-vs-Decouple Policy

#### Hardened Ada/SPARK Alire Boundary (PR #149)

- `scripts/ci/setup_alire.py` (`pixi run alire-setup`) enforces 100% local/CI parity:
  1. Pins the Alire `community` index to an immutable 40-char commit SHA (`ALIRE_INDEX_COMMIT` on `alire-project/alire-index` `stable-1.4.0`, tracked by
     Renovate's `git-refs` custom manager).
  2. Selects exact OS-aware GNAT FSF & GPRbuild toolchains (`gnat_native=16.2.0-pre0` on macOS 27+, `16.1.0` otherwise; `gprbuild=26.0.1`) with
     `--disable-assistant`.
  3. Pins exact crate versions in `alire.toml` (`gnatprove = "=16.2.0"`, `sparklib = "=16.1.0"`, `aunit = "=26.0.0"`, `gnatformat_bin = "=26.0.0"`), tracked
     via Renovate custom managers (`alire-project/GNAT-FSF-builds`, `AdaCore/aunit` with `allowedVersions: "<27.0.0"` until `AdaCore/aunit#57` is fixed).
  4. Runs `alr --non-interactive build --stop-after=post-fetch` and audits `alire/alire.lock` fail-closed to reject mutable branch archives (`/refs/heads/`)
     or origins lacking SHA-256/SHA-512 hashes or pinned Git commits.
- `.github/workflows/ci.yml` caches the real Alire directories (`~/.local/share/alire` and `~/.config/alire`, replacing nonexistent `~/.cache/alire`) with
  `setup-alire` `cache: false`, preserving the root MIT zero-copyleft boundary (GPLv3 GNAT RTS sources are never committed; bare-metal ARM64 ZFP RTS
  synthesizes out-of-tree under `build/`).

#### 4-Tier Upstream `conda-forge` Feedstock PR vs. Local Decoupling Policy

```mermaid
flowchart TD
    Start["Dependency lags or fails on conda-forge"] --> Q1{"Q1: Shared native C/C++/Fortran ABI\nor multi-feedstock compiler stack?"}
    Q1 -- "Yes" --> T1["Tier 1: STAY on conda-forge\n(Wait <=14d non-CVE; file upstream PR\nif CVE or stall >14d)"]
    Q1 -- "No" --> Q2{"Q2: Official 3-platform PyPI wheels\n(py3-none-* or cp315, zero sdist build)?"}
    Q2 -- "Yes" --> T2["Tier 2: DECOUPLE to Pixi\n[pypi-dependencies] / pyproject.toml\n(SHA-256 locked in pixi.lock)"]
    Q2 -- "No" --> Q3{"Q3: First-party language toolchain\n(Rust, SPARK Ada/GNAT)?"}
    Q3 -- "Yes (no conda parity / license)" --> T3a["Orthogonal First-Party Layer\n(Alire alr; scripts/lib/rust_dist.py\nfor Crubit & Miri)"]
    Q3 -- "Yes (lag <= cooldown + 1d)" --> T3b["STAY on conda-forge NOW\n(rust/rust-src; decouple ONLY when\ncontingency trigger fires)"]
    Q3 -- "No" --> Q4{"Q4: Standalone static CLI with official\n3-platform GitHub Releases + SHA-256\nor GitHub Artifact Attestations?"}
    Q4 -- "Yes" --> T4["Tier 3: DECOUPLE to Pixi-hosted mise\n(mise.toml aqua: + 3-platform mise.lock;\nzero upstream feedstock PRs)"]
    Q4 -- "No" --> KeepCF["STAY on conda-forge\n(e.g. ccache, actionlint;\nupstream PR only if stalled >30d or CVE)"]
```

| Tier | Archetype | Policy Verdict | Upstream PR vs. Decouple Trigger |
| :--- | :--- | :--- | :--- |
| **1** | ABI-coupled native libs & compiler stacks (`python`, `numpy`, `scipy`, `gtest`, `benchmark`, 10 LLVM/Clang/`libcxx*` pkgs, `cmake`/`ninja`) | **Stay on `conda-forge`** | Tolerate non-CVE lag `<= 14d` (or `<= 30d` for multi-feedstock LLVM patches with 0 formatting drift). File/review upstream `conda-forge` PR on CVE, `cf-staging` outage, or stall `> 14d`. Never decouple one ABI slice. |
| **2** | Pure-Python, self-contained Rust/PyO3 libs, and `py3-none-*` / `cp315` CLI wheels (`tombi`, `zizmor`, `gersemi`, `ruff`, `polars`, `pydantic`, etc.) | **Decouple permanently to Pixi `[pypi-dependencies]`** | Zero upstream `conda-forge` PRs. Guardrail: never migrate a package that lacks 3-platform `cp315` wheels and forces sdist builds in `ci-*` envs (`no-build = true`). |
| **3** | Non-PyPI standalone static CLIs with signed 3-platform GitHub Releases (`cargo-audit`, `cargo-deny`, `cargo-llvm-cov`) | **Decouple permanently to Pixi-hosted `mise` (`aqua:`)** | Trigger immediately when security/audit CLIs lag `> 7d` or monorepo autotick breaks. Never maintain broken third-party CLI feedstocks. |
| **4** | First-party language toolchains & low-churn C/Go system tools | **Hybrid (`alr` / `rust_dist.py` / `conda-forge`)** | Ada/SPARK (`alr`) and Crubit/Miri (`rust_dist.py`) stay first-party. Stable `rust`/`rust-src` remain on `conda-forge` until both contingency triggers hold; `ccache`/`actionlint` remain on `conda-forge` unless stalled `> 30d` or CVE-impacted. |

#### Supply-Chain Cooldown & Security Posture (Live)

- **`pixi.toml` native 3-day cutoffs:** `[workspace.exclude-newer]` (`cutoff = "3d"`) and `[workspace.pypi-exclude-newer]` (`cutoff = "3d"`, supported by
  `requires-pixi = ">=0.86.0"`) enforce a 3-day release-age floor directly inside Pixi's conda and PyPI solvers, closing the transitive cooldown gap on
  `pixi.lock` during weekly `lockFileMaintenance`. Temporary exemptions for Dec 27–30 releases (`mise`, `rust`/`rust-src`/`rust-std-*` with explicit
  version+cutoff bounds; `annotated-types`, `gersemi`, `httpcore2`, `httpx2`, `rumdl`, `sse-starlette`, `tombi`, `types-pyyaml`, `zizmor` PyPI exemptions) can
  be pruned after `2027-01-02 09:00Z` via `pixi workspace exclude-newer prune` and
  `pixi workspace exclude-newer unexempt --pypi annotated-types gersemi httpcore2 httpx2 rumdl sse-starlette tombi types-pyyaml zizmor` (tracked in
  Issue #135).
- **`mise.toml` native 3-day cutoff & attestations:** Enforces native `minimum_release_age = "3d"`, exact tool version pins (preventing `mise lock --bump`
  from bypassing cooldowns), `locked_require_checksum = true`, and lock-time GitHub Artifact Attestations (`github_attestations = true`).
- **`renovate.json5` global 3-day cooldown + 4-day buffer:** Enforces global `minimumReleaseAge: "3 days"` across all managers, paired with a 24-hour safety
  buffer (`minimumReleaseAge: "4 days"` on `pixi`, `pep621`, `pep723`, and `mise`) so every Renovate PR is guaranteed satisfiable despite conda/PyPI/mise
  repodata timestamp skew (`lockFileMaintenance.minimumReleaseAge: null` remains required so weekly lockfile refresh branches do not stall awaiting a single
  package timestamp while native 3-day solver cutoffs guard transitive resolutions).
- **Workflow & contract verification:** Workflows enforce 40-char SHA-pinned Actions, least-privilege `permissions: { contents: read }`,
  `persist-credentials: false`, `actionlint`, `zizmor`, CodeQL (`security-extended`), and OpenSSF Scorecard SARIF uploads
  (`test/python/scripts/test_ci_workflow.py` locks all 20 required ruleset check-run names plus the Pixi 3-day / Renovate 4-day cooldown contract).

## 4. Consequences & Operational Guardrails

- **Positive:** Unblocked `cargo-audit 0.23.0` and `tombi 1.12.10+`; eliminated `cargo-llvm-cov` LLVM version skew and `clang-format` pre-commit skew; cut
  cold-cache CI wall-clock latency by 43–87% across 16/20 CI jobs plus `CodeQL (c-cpp)`; fixed Alire CI caching and locked immutable `alire-index` SHA
  verification; preserved single-command onboarding (`pixi install`), `.envrc`, and 0 new third-party GitHub Actions.
- **Trade-offs & Maintenance:** Adds a second lockfile (`mise.lock`, automated by Mend Renovate `MISE_SAFE=1` and verified by `pixi run tools-lock-check`)
  and 4 Pixi environment definitions in `pixi.toml` (verified by `test_pep723_parity.py`, `test_ci_workflow.py`, `test_e2e_rust_infrastructure.py`, and
  `test_setup_alire.py`). Never hand-edit `pixi.lock` or `mise.lock`, and keep `.agents/` rules evergreen (zero volatile minor/patch tool pins per `EVG003`).
