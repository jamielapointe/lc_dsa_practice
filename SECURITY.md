# Security Policy

## Supported Versions

Security fixes and dependency vulnerability patches are applied exclusively to the `main` branch.

| Branch / Scope | Supported |
| :--- | :--- |
| `main` (latest commit) | Yes |
| Older commits and feature branches | No |

## Reporting a Vulnerability

Please **do not** report suspected security vulnerabilities through public GitHub issues, pull requests, or discussions.

Instead, report vulnerabilities privately through
[GitHub Security Advisories](https://github.com/jamielapointe/lc_dsa_practice/security/advisories/new).

When submitting a vulnerability report, please include:

- The affected track, file path, workflow, or dependency (`C++23`, `ISO C23`, `Python`, `Rust`, `SPARK Ada`, `Crubit`, or GitHub Actions).
- Clear reproduction steps or a minimal proof of concept.
- Potential security impact and any suggested remediation, if known.

## Response and Disclosure Timeline

We follow coordinated vulnerability disclosure practices with the following target timelines:

- **Initial acknowledgement:** within **3 business days** of receiving a private report.
- **Triage and severity assessment:** within **7 days**, including confirmation of reproducibility and scope.
- **Remediation and coordinated disclosure:** target remediation within **30 days** for high or critical vulnerabilities, and coordinated public
  disclosure within **90 days** (or earlier once a fix has been merged to `main`).

Published security advisories, if any, are tracked on the repository
[Security Advisories page](https://github.com/jamielapointe/lc_dsa_practice/security/advisories).

## Security Controls

This repository enforces automated security, cryptographic provenance, and supply-chain checks across CI and pre-commit hooks (see
[`docs/adr/0001-polyglot-toolchain-sourcing-policy.md`](docs/adr/0001-polyglot-toolchain-sourcing-policy.md) for full toolchain provenance architecture):

- **Static Analysis & Code Scanning:** GitHub CodeQL (`actions`, `c-cpp`, `python`, `rust` with `security-extended` queries), `clang-tidy`,
  `cargo clippy`, `miri`, `gnatprove` (SPARK Gold level 4), `actionlint`, and `zizmor`.
- **Supply-Chain & Secret Scanning:** OpenSSF Scorecard SARIF uploads, Dependabot security updates, GitHub Secret Scanning with push protection,
  `gitleaks`, `pip-audit`, `cargo-deny`, `cargo-audit`, and 40-character SHA-pinned GitHub Actions (`persist-credentials: false`, least-privilege
  `permissions`).
- **Cryptographic Provenance & Hermetic Toolchains:**
  - `pixi.lock` locks SHA-256 checksums for all `conda-forge` and PyPI artifacts; lean CI environments (`ci-cpp`, `ci-rust`, `ci-spark`) enforce
    `no-build = true` (zero PyPI sdist execution across 16/20 CI jobs plus `CodeQL (c-cpp)`).
  - Pixi-hosted `mise` (`mise.toml` + 3-platform `mise.lock`, isolated under `build/mise/`) verifies SHA-256 digests (`locked_require_checksum = true`) and
    lock-time GitHub Artifact Attestations (`github_attestations = true`) for `cargo-audit`, `cargo-deny`, and `cargo-llvm-cov`, validated in CI and
    pre-commit via `pixi run tools-lock-check`.
  - `scripts/lib/rust_dist.py` enforces HTTPS-only downloads, fail-closed SHA-256 verification, and zip-slip/symlink-safe tar extraction for Crubit and
    Miri `static.rust-lang.org` toolchains.
  - `scripts/ci/setup_alire.py` (`pixi run alire-setup`) pins an immutable 40-character `alire-index` commit SHA and audits `alire/alire.lock` fail-closed
    to reject mutable `/refs/heads/` branch origins or unhashed archives while preserving the MIT zero-copyleft boundary.
- **Release-Age Cooldowns:** Native 3-day supply-chain cooldowns are enforced live in `pixi.toml` (`[workspace.exclude-newer]` and
  `[workspace.pypi-exclude-newer]`, `cutoff = "3d"`) and `mise.toml` (`minimum_release_age = "3d"`), paired with Renovate's global
  `minimumReleaseAge: "3 days"` and 4-day safety buffer (`minimumReleaseAge: "4 days"` on `pixi`, `pep621`, `pep723`, and `mise`, with
  `lockFileMaintenance.minimumReleaseAge: null`). Temporary Dec 27–30 exemptions in `pixi.toml` are prunable after `2027-01-02 09:00Z` via
  `pixi workspace exclude-newer prune` and
  `pixi workspace exclude-newer unexempt --pypi annotated-types gersemi httpcore2 httpx2 rumdl sse-starlette tombi types-pyyaml zizmor` (tracked in
  Issue #135).
