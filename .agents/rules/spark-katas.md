---
trigger: glob
description: Repo-delta directory layout, scratch practice isolation, out-of-tree bare-metal ARM64 MMIO RTS rules, and Pixi commands for SPARK Ada 2022 katas.
globs: "**/*.ads, **/*.adb, **/*.gpr, alire.toml"
---

# SPARK Ada 2022 & Bare-Metal ARM64 MMIO Repo-Delta Rules

General ISO Ada 2022 and SPARK 2014 safety invariants are provided globally by `mimir-agent-kit/rules/spark-safety.md`
(`/ada-spark-pro` and `/ada-pro`). Follow these `lc_dsa_practice`-specific layout, license, and task rules whenever
touching Ada/SPARK files:

## Repository Layout & Scratch Isolation

- **Checked-In Pure SPARK 2014 Gold Katas (`src/spark/` & `test/aunit/`)**:
  - Root `alire.toml` and GPR projects build and prove all 14 pure SPARK reference modules (`01`..`14`, including Module
    01 IEEE-754 `NaN` ingress shielding, Module 13 IEEE-754 `binary64` Control Barrier Function float-hygiene lemmas
    under `-ffp-contract=off`, and Module 14 discriminated variant-record Simplex HSM `Contract_Cases`) alongside AUnit
    suites and `GNAT.Debug_Pools` memory-safety tests in `test/aunit/`.
  - Maintain **100% pure SPARK 2014 Gold (`gnatprove`)** verification: introduce **zero TLA+ (`.tla`) files** and
    **zero OpenJDK/JVM dependencies**.
- **Interactive TDD Scratch Katas (`.agents/plugins/spark-practice`)**:
  - Active learner exercises scaffolded by `/spark-tdd-coach` (`pixi run spark-practice`) MUST target gitignored
    `.agents/scratch/spark_practice/<slug>/` so red-phase anti-spoiler stubs never break root CI gates.
  - Register `spark-practice` exclusively via `.agents/plugins/spark-practice/plugin.json` (never recreate duplicate
    `skills.json` manifests or a workspace-local `spark-safety.md` rule).
- **Hardened Alire / Pixi Supply-Chain Boundary (`docs/adr/0001-polyglot-toolchain-sourcing-policy.md`)**:
  - Run `pixi run alire-setup` (`scripts/ci/setup_alire.py`) for local/CI parity: pins the `community` index to an immutable 40-char `alire-index` commit SHA,
    selects exact OS-aware `gnat_native` / `gprbuild` toolchains, and fails closed if `alire/alire.lock` contains mutable `/refs/heads/` origins or unhashed
    archives.
  - CI `spark-katas` runs in the lean `ci-spark` Pixi env (`no-build = true`) and caches `~/.local/share/alire` and `~/.config/alire`.
- **Out-of-Tree Bare-Metal ARM64 PL011 MMIO Kata (`examples/ada/baremetal_uart_mmio/`)**:
  - **MIT Zero-Copyleft Invariant**: **NEVER** check FSF `GPL-3.0-or-later` GNAT runtime sources (`rts/src/*`,
    `system.ads`, `s-*.ad*`, `a-*.ad*`) into git. The bare-metal ARM64 build script synthesizes its minimal
    `aarch64-elf` RTS overlay strictly out-of-tree under gitignored `build/` from installed Alire `gnat_aarch64_elf` at
    build time.
  - Keep `alire/`, `obj/`, `*.ali`, and `gnatprove/` build outputs gitignored and unstaged.

## Workspace `pixi run` Commands

Always invoke formal proofs, formatting, AUnit tests, bare-metal builds, and practice scaffolding via `pixi run`:

```bash
pixi run alire-setup                         # Pin immutable alire-index SHA, select GNAT/GPRbuild & audit crate origins
pixi run prove-katas                         # Gold gnatprove (--mode=all --level=4 --checks-as-errors=on, 0 unproved VCs)
pixi run ada-format                          # gnatformat across checked-in SPARK & AUnit GPR projects
pixi run ada-format-check                    # gnatformat --check gate
pixi run test-aunit                          # AUnit + GNAT.Debug_Pools + ASan/UBSan (detect_leaks=0 macOS / 1 Linux)
pixi run test-baremetal-mmio                 # Out-of-tree ARM64 PL011 MMIO build/proof (+ QEMU smoke when installed)
pixi run spark-practice list                 # List all 14 progressive robotics/AV SPARK TDD modules
pixi run spark-practice verify <slug> --phase <red|green> [--level 4]
```
