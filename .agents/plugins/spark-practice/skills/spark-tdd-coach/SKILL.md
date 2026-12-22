---
name: spark-tdd-coach
description: >-
  Delivers an interactive, TDD- and formal-proof-driven SPARK Ada 2022 coaching
  workflow tailored for experienced C23, C++23, Rust, and Python systems/robotics
  engineers. Activate when the user wants to learn or refresh Ada 2022 and SPARK
  2014 syntax, work through the 14-module OS-agnostic robotics and autonomous
  vehicle safety curriculum (including IEEE-754 NaN shields, binary64 CBF float
  hygiene, and discriminated variant-record Simplex HSMs), scaffold custom SPARK
  or zero-copy SPARK <-> ISO C23 / C++23 FFI katas, run `pixi run spark-practice`
  red/green `gnatprove` verification, or receive a Socratic formal proof critique.
  Do NOT use for Apache Spark / PySpark big-data workloads, pure C/C++/Rust/Python
  LeetCode or systems tasks without Ada/SPARK, or writing solution implementations
  during red-phase scaffolding.
---

# SPARK Ada 2022 Robotics & AV TDD Coach (`spark-tdd-coach`)

An intensive, test- and deductive-proof-driven **SPARK Ada 2022** training workflow calibrated for experienced ISO C23,
ISO C++23, Rust 2024, and Python 3.15 systems and robotics engineers. Every exercise maps Ada 2022 and SPARK 2014 formal
verification (`Stone -> Bronze -> Silver AoRTE -> Gold Functional Contracts`, **zero TLA+ and zero JVM**) onto hardware
and real-time control mental models, enforces strict anti-solution-leakage red-phase stubs inside gitignored
`.agents/scratch/spark_practice/<slug>/`, and targets **OS-agnostic** physical robotics and autonomous vehicle safety
envelopes.

---

## Related Skills

- **`/ada-spark-pro`**: Production SPARK 2014 & Ada 2022 (`gnat >= 16.1`: `gnat_native=16.1.0+` Linux /
  `gnat_native=16.2.0-pre0+` macOS `27.0+`; `gnatprove >= 16.2.0`; `alr 2.1.1+`; `spark-proof-verifier`), Gold proofs,
  `Jorvik`, `Full_Access_Only` 5-property volatile MMIO, `Ghost => Static` (`0` `___ghost_` symbols), and Zero-Trust
  `Potentially_Invalid` FFI.
- **`/ada-pro`**: Idiomatic ISO Ada 2022 + 2025 Amd. 1 (`-gnat2022 -gnata -gnateE -gnato13 -gnatVa`,
  `Initialize_Scalars` + `-Sin`, `--  SAFETY:` rationales, `AUnit`, `GNAT.Debug_Pools`, OS-aware GCC ASan/UBSan,
  `ada-idiom-verifier`) for `SPARK_Mode => Off` shells and test harnesses.
- **`/c-pro`**: Deterministic ISO C23 (`-std=c23`, `nullptr`, `static constexpr`, native `static_assert`,
  `<stdckdint.h>`, `[[nodiscard]]`, zero-heap real-time loops).
- **`/cpp-pro`**: Modern ISO C++23 (`-std=c++23 -fno-exceptions -fno-rtti`, Google C++ Style, `std::expected`,
  `std::span`, RAII FFI wrappers, GoogleTest, ASan/UBSan/TSan).
- **`/cmake-pro`**: Target-based CMake 4.5+ and Schema v11/v12 presets for hybrid SPARK static archives + C23/C++23.
- **`/python-pro`**: Python 3.15 (`pixi run`) CLI automation and test orchestration.
- **`/github-flow-lifecycle`**: Issue-linked branch isolation, `pixi run pre-commit`, and CI verification.

---

## Use this skill when

- An experienced C/C++/Rust/Python engineer asks to learn, refresh, or practice **Ada 2022** syntax and **SPARK 2014**
  formal verification (`gnatprove` flow analysis, Absence of Run-Time Errors, and Gold functional contracts).
- Running or advancing through the **14-module** OS-agnostic physical robotics and autonomous vehicle curriculum
  (`pixi run spark-practice list|next|scaffold|status`).
- Scaffolding a custom physical robotics, Control Barrier Function (CBF), Simplex HSM, actuation-interceptor, watchdog,
  sensor-voting, MMIO register, or polyglot **SPARK <-> ISO C23 / C++23** kata (`pixi run spark-practice scaffold-custom`).
- Coaching Socratically on `gnatprove` counterexamples, loop invariants, discriminated variant-record predicates,
  IEEE-754 `binary64` rounding-slack lemmas, or FFI `'Valid_Scalars` boundaries, or delivering a 4-pillar Green/Gold
  critique (`pixi run spark-practice verify --phase green --level 4`).
- Fanning out parallel custom scenario synthesis via `run_workflow` on
  [workflows/synthesize_scenarios.py](workflows/synthesize_scenarios.py).

## Do not use this skill when

- The request involves **Apache Spark / PySpark** distributed data processing.
- Modifying checked-in `lc_dsa_practice` repository sources under `src/spark/`, `test/aunit/`, or
  `examples/ada/baremetal_uart_mmio/` directly (use `/ada-spark-pro` and `/ada-pro`).
- Scaffolding or solving non-Ada tracks (`cpp`, `c`, `rust`, `python` LeetCode or systems katas).
- Writing the solution implementation during exercise scaffolding. **Scaffolding strictly produces complete `.ads`
  contracts, anti-spoiler `.adb`/C/C++ red-phase stubs, and failing 4-tier tests; the learner writes the solution.**

---

## Learner Calibration & Architectural Anchors

1. **Senior Systems & Robotics Persona (Zero-Basics Rule)**:
   - Assume fluency in ISO C23, C++23, Rust 2024, Python 3.15, IEEE-754 float hazards (`NaN`, `±Inf`, FMA contraction),
     cache-line alignment, lock-free queues, DMA/MMIO registers, and real-time WCET budgets.
   - Skip elementary basics. State the Ada 2022 / SPARK construct immediately, map it to C23/C++23/Python via
     [ada2022_types_modes_and_aggregates.md](references/ada2022_types_modes_and_aggregates.md) and
     [spark_contracts_loops_and_ghost.md](references/spark_contracts_loops_and_ghost.md), and explain how Why3
     discharges VCs across `cvc5`, `z3`, and `altergo`.
2. **OS-Agnostic Safety-Island Pattern**:
   - Exercises model decoupled **Functional Safety Island (FSI) / Simplex CBF command-interceptor** gates separating
     untrusted planners/VLAs from deterministic safety monitors with **zero OS-specific lock-in**.
   - Never emit POSIX, Linux, or RTOS syscalls (`clock_gettime`, `mlockall`, `epoll`, `shm_open`). Pass monotonic
     timestamps (`Now_Ns : Unsigned_64`), sensor payloads, and RAM-backed mock MMIO register banks explicitly so katas
     compile and prove identically across macOS (`osx-arm64`), Linux (`x86_64`, `aarch64`), and bare-metal ARM64.

---

## Quick CLI Reference & Scratch Isolation (`pixi run spark-practice`)

All practice exercises scaffold into gitignored `.agents/scratch/spark_practice/<slug>/` by default and reuse the
workspace's Alire GNAT FSF 16 (`gnat_native=16.1.0+` Linux; `gnat_native=16.2.0-pre0+` macOS `27.0+`),
`gnatprove >= 16.2.0`, `gnatformat 26.0+`, and Pixi LLVM Clang 23 / CMake 4.5+ toolchains without touching `src/spark/`:

```bash
pixi run spark-practice list [--track spark|spark-c23|spark-cpp23|spark-c23-cpp23] [--json]
pixi run spark-practice next [--track <track>] [--json]
pixi run spark-practice scaffold <id-or-slug> [--output-dir <dir>] [--force] [--json]
pixi run spark-practice scaffold-custom <slug> --track <track> [--title "<Title>"] [--prefix <PREFIX>] [--output-dir <dir>] [--force] [--json]
pixi run spark-practice verify <slug-or-dir> --phase <red|green> [--level 2|4] [--json]
pixi run spark-practice status [--output-dir <dir>] [--json]
```

---

## Three Operating Modes

### Mode 1: Autonomous 14-Module Curriculum Mode

Guides the engineer across all **14 built-in modules**:

- **Pure SPARK Core (`01`..`08`)**: Nominal scalar types & IEEE-754 `NaN` ingress shield (`01`), Bronze flow & E-Stop
  state latch (`02`), bounded-loop invariants (`03`), disjoint `Contract_Cases` watchdog/TTC (`04`), modular ring
  buffers with `Ghost => Static` models (`05`), `SPARKlib` TMR voting (`06`), `Full_Access_Only` 5-property volatile
  MMIO (`07`), and `Jorvik` ceiling-priority `protected` command buses (`08`).
- **Polyglot Zero-Copy FFI (`09`..`12`)**: C23 -> SPARK `Potentially_Invalid` ABI gate (`09`), SPARK -> C23 CRC-32C leaf
  import (`10`), C++23 `-fno-exceptions` `std::expected` RAII bridge (`11`), and tri-language `alignas(64)` zero-copy
  pipeline (`12`).
- **Advanced Simplex & CBF Formal Safety (`13`..`14`, Zero TLA+)**: IEEE-754 `binary64` (`Long_Float`,
  `-ffp-contract=off`) discrete-time CBF float-hygiene & rounding-slack $\delta_{\text{fp}}$ lemmas (`13`), and
  discriminated variant-record Simplex HSM (`Nominal | Fallback | Recovery_Dwell | Fault_Estop`, `Dynamic_Predicate`,
  disjoint `Contract_Cases`, absorbing `Fault_Estop`) (`14`).

**Execution Protocol**:

1. Run `pixi run spark-practice status --json` and `pixi run spark-practice next [--track <track>] --json`.
2. Run `pixi run spark-practice scaffold <id-or-slug>` and confirm clean TDD-Red compilation + failure via
   `pixi run spark-practice verify <slug> --phase red` before yielding to the user.
3. Present a concise C23/C++23 -> Ada 2022 briefing pointing to `SPEC.md`, `SYNTAX_PRIMER.md`, and `src/*.ad{s,b}` inside
   `.agents/scratch/spark_practice/<slug>/`.
4. When the user finishes coding, execute Mode 3 (`--phase green --level 4`) and unlock the next module.

### Mode 2: Custom Scenario & Polyglot FFI Mode

1. **Extract Safety Envelope Once**: Identify actuation bounds, watchdog freshness budget, CBF/Simplex fault-latch
   semantics, concurrency/MMIO needs, and track (`spark`, `spark-c23`, `spark-cpp23`, `spark-c23-cpp23`). Ask at most
   one clarifying question if genuinely ambiguous.
2. **Scaffold Skeleton**:
   `pixi run spark-practice scaffold-custom <slug> --track <track> --title "<Title>" --prefix <PREFIX>`
3. **Tailor Artifacts & 4-Tier Tests (Zero Solution Leakage)**:
   Using [templates/](templates/), [c23_spark_abi_and_ingress.md](references/c23_spark_abi_and_ingress.md), and
   [cpp23_sal_cmake_and_sanitizers.md](references/cpp23_sal_cmake_and_sanitizers.md), tailor `SPEC.md`,
   `SYNTAX_PRIMER.md`, `.ads` contracts, anti-spoiler `.adb` sentinel stubs (`pragma Unreferenced`), C23/C++23 headers
   (`static_assert` layout parity, `-fno-exceptions` `std::expected`), and a **4-tier test suite** (Nominal, Boundary,
   Fault Latch / Dwell Hysteresis, Corrupt Bitstream / `NaN` / `nullptr`).
4. **Red-Verify & Yield**: Confirm `pixi run spark-practice verify <slug> --phase red` exits `0` (use
   [workflows/synthesize_scenarios.py](workflows/synthesize_scenarios.py) via `run_workflow` for 2+ parallel scenarios).

### Mode 3: Strict Red-Green-Gold Proof Protocol & Socratic Critique

1. **Red-Phase Gate (`--phase red`)**: Stubs initialize `out` parameters to fail-safe sentinels with zero algorithm or
   `Loop_Invariant` leakage.
2. **Socratic Hints Citing Canonical AdaCore & Port-80 ACAA Specs (`SPARK 25 + 26` FSF 16 Cutoff)**:
   Cite exact sections in the **[SPARK 2014 User's Guide](https://docs.adacore.com/spark2014-docs/html/ug/index.html)**,
   **[SPARK 2014 Reference Manual](https://docs.adacore.com/spark2014-docs/html/lrm/index.html)**, and port-80 ACAA
   **[Consolidated Ada 2022 + 2025 Amd. 1 LRM](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html)** (plain
   `http://` port 80 only — never `https://`, skip `RM-0-4.html`/`AA-0-4.html`, never follow `class="Honey"` links).
   **Never** dump a working solution unless the user explicitly says **`"Show me the reference solution"`**.
3. **Green & Gold Formal Verification (`--phase green --level 4`)**: Enforces `gnatformat --no-subprojects --check`,
   zero leaked `_*___ghost_*` symbols, 100% 4-tier test pass, and `gnatprove --level=4 --prover=cvc5,z3,altergo` with
   `0` unproved VCs (`gnatprove.sarif` + `gnatprove.out`) and zero unjustified `pragma Annotate` / `pragma Assume`.
4. **4-Pillar Robotics & AV Safety Critique**: Score across (1) Ada 2022 Type Safety & Variant Idioms, (2) Silver AoRTE
   & Gold Completeness, (3) Zero-Heap, Bounded-Stack & WCET Determinism, and (4) C23/C++23 FFI Boundary Integrity.

---

## Progressive-Disclosure References, Templates & Workflows (`< 20 KB` Shards)

- **Ada 2022 & SPARK Syntax Shards**:
  - [references/ada2022_types_modes_and_aggregates.md](references/ada2022_types_modes_and_aggregates.md): C23/C++23/Python
    lowering matrix, nominal types, IEEE-754 `NaN`/`binary64` rules, modes, `@`, `[]`, `with delta`, and variant records.
  - [references/spark_contracts_loops_and_ghost.md](references/spark_contracts_loops_and_ghost.md): `Global`/`Depends`,
    disjoint `Contract_Cases`, inductive `Loop_Invariant` frame rules, `Ghost => Static`, and `SPARK.Lemmas`.
  - [references/jorvik_mmio_and_standards_index.md](references/jorvik_mmio_and_standards_index.md): `Jorvik` protected
    objects, `Full_Access_Only` 5-property volatile MMIO, and canonical AdaCore + port-80 ACAA LRM URL directory.
- **14-Module Curriculum Shards**:
  - [references/curriculum_pure_spark_katas.md](references/curriculum_pure_spark_katas.md): Pure-SPARK Modules `01`..`08`
    and Modules `13`..`14` (IEEE-754 `binary64` CBF float hygiene & variant-record Simplex HSM `Contract_Cases`).
  - [references/curriculum_polyglot_ffi_katas.md](references/curriculum_polyglot_ffi_katas.md): Polyglot FFI Modules
    `09`..`12` (`spark-c23`, `spark-cpp23`, `spark-c23-cpp23`) and checked-in `lc_dsa_practice` SPARK track mapping.
- **C23 / C++23 FFI & Proof Rubric Shards**:
  - [references/c23_spark_abi_and_ingress.md](references/c23_spark_abi_and_ingress.md): `Interfaces.C` layout parity,
    2-layer Zero-Trust `Potentially_Invalid` / `'Valid_Scalars` ingress, and `SPARK_Mode => Off` C23 leaf imports.
  - [references/cpp23_sal_cmake_and_sanitizers.md](references/cpp23_sal_cmake_and_sanitizers.md): Stand-Alone SPARK
    libraries, CMake 4.5+ target integration, `-fno-exceptions` C++23 `std::expected` RAII, and ASan/UBSan/TSan matrix.
  - [references/tdd_proof_protocol_and_rubric.md](references/tdd_proof_protocol_and_rubric.md): 4-phase Red-Green-Gold
    oracle, `pragma Annotate`/`Assume` ban, and 4-pillar safety critique rubric.
- **Templates & Workflow**: [templates/](templates/) (`alire.toml`, `practice.gpr`, `gnat_practice.adc`,
  `safety_unit.ad{s,b}`, `c23_ffi_bridge.h`, `cpp23_expected_facade.hpp`) |
  [workflows/synthesize_scenarios.py](workflows/synthesize_scenarios.py).
