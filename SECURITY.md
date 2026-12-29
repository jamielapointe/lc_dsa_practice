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

This repository enforces automated security and supply-chain checks across CI and pre-commit hooks:

- **Static Analysis & Code Scanning:** GitHub CodeQL (`actions`, `c-cpp`, `python`, `rust` with `security-extended` queries), `clang-tidy`,
  `cargo clippy`, `miri`, `gnatprove` (SPARK Gold level 4), `actionlint`, and `zizmor`.
- **Supply-Chain & Secret Scanning:** OpenSSF Scorecard SARIF uploads, Dependabot security updates, GitHub Secret Scanning with push protection,
  `gitleaks`, `pip-audit`, `cargo-deny`, `cargo-audit`, and SHA-pinned GitHub Actions.
