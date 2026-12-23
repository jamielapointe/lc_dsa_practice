# `spark-practice` — SPARK Ada 2022 Robotics & AV TDD Practice Plugin

`spark-practice` is an Antigravity workspace plugin for `lc_dsa_practice` (registered exclusively via `plugin.json` with
zero duplicate `.agents/skills.json` entries) providing an interactive, test- and deductive-proof-driven crash course in
**SPARK Ada 2022** formal verification and zero-copy **ISO C23 / ISO C++23** FFI interoperability.

Manage this plugin in Antigravity Customizations via `[spark-practice](customization://spark-practice)` and invoke its
bundled coaching skill with `/spark-tdd-coach`.

---

## Key Capabilities

- **Calibrated for Experienced Systems Engineers**: Bridges ISO C23, ISO C++23, Rust 2024, and Python 3.15 mental models
  directly into Ada 2022 syntax (`:=`, nominal range/modular/fixed-point types, `@`, `[]`, `with delta`, `declare`
  expressions, discriminated variant records with `Dynamic_Predicate`, `Jorvik` protected objects) and deductive
  `gnatprove` verification (`Stone -> Bronze -> Silver AoRTE -> Gold`, 100% SPARK 2014 Gold with **zero TLA+ and zero
  JVM dependencies**).
- **OS-Agnostic Physical Robotics & Autonomous Vehicle Domain**: Models decoupled safety-island supervisors, IEEE-754
  `NaN` ingress shields, discrete-time `binary64` Control Barrier Function (CBF) float-hygiene filters, discriminated
  variant-record Simplex HSM arbiters, Time-To-Collision (TTC) braking gates, Triple-Modular Redundancy (TMR) voters,
  and 5-property volatile MMIO (`Full_Access_Only`) hardware abstractions portable across macOS (`osx-arm64`,
  `gnat_native=16.2.0-pre0+` on macOS `27.0+`), Linux (`x86_64`, `aarch64`, `gnat_native=16.1.0+`), and bare-metal ARM64
  targets (`gnat_aarch64_elf >= 16.1.0`).
- **Four Practice Tracks**:
  - `spark`: Pure SPARK Ada 2022 (`pragma Ada_2022;`, `SPARK_Mode => On`, `-ffp-contract=off`, `pragma Profile (Jorvik)`).
  - `spark-c23`: Bidirectional zero-copy SPARK Ada 2022 <-> ISO C23 (`-std=c23`, `static_assert`, `<stdckdint.h>`).
  - `spark-cpp23`: Stand-Alone SPARK static libraries wrapped by `-std=c++23 -fno-exceptions -fno-rtti` RAII facades
    using `std::expected<T, E>`, `std::span`, and GoogleTest.
  - `spark-c23-cpp23`: Tri-language `alignas(64)` C23 telemetry frames -> Gold-proved SPARK safety kernel -> C++23
    `std::expected` executive and fault-injection test harness.
- **Strict Red-Green-Gold Anti-Spoiler Protocol**: Practice exercises scaffold into gitignored
  `.agents/scratch/spark_practice/<slug>/` with complete `.ads` contracts and clean red-phase stubs so active katas
  never pollute `src/spark/`, `test/aunit/`, or `examples/ada/baremetal_uart_mmio/`.

---

## Quick Start

### 1. Interactive Coaching with `/spark-tdd-coach`

- **Autonomous 14-Module Curriculum**: `"Start the autonomous 14-module SPARK Ada 2022 curriculum with /spark-tdd-coach"`
- **Simplex CBF & Variant HSM Katas**:
  `"Scaffold Module 13 (binary64 CBF float hygiene) or Module 14 (variant-record Simplex HSM) with /spark-tdd-coach"`
- **Zero-Copy C23 / C++23 FFI Kata**:
  `"Set up a zero-copy SPARK Ada 2022 + ISO C23 and C++23 std::expected command-interceptor kata with /spark-tdd-coach"`

### 2. CLI Commands (`pixi run spark-practice`)

```bash
# List all 14 built-in robotics & AV curriculum modules (optionally filtered by track)
pixi run spark-practice list [--track spark|spark-c23|spark-cpp23|spark-c23-cpp23] [--json]

# Show the next recommended curriculum module based on scratch progress
pixi run spark-practice next [--track <track>] [--json]

# Scaffold a built-in module (01..14) into .agents/scratch/spark_practice/<slug>/
pixi run spark-practice scaffold <id-or-slug> [--output-dir <dir>] [--force] [--json]

# Scaffold a custom OS-agnostic robotics/AV scenario on any of the 4 tracks
pixi run spark-practice scaffold-custom <slug> --track <track> [--title "<Title>"] [--prefix <PREFIX>] [--output-dir <dir>] [--force] [--json]

# Verify strict TDD Red state (clean compile + anti-spoiler test failure)
pixi run spark-practice verify <slug-or-dir> --phase red [--json]

# Verify TDD Green + Silver/Gold gnatprove formal proof (--level 2 or --level 4)
pixi run spark-practice verify <slug-or-dir> --phase green [--level 2|4] [--json]

# Inspect completion and proof status across scaffolded exercises
pixi run spark-practice status [--output-dir <dir>] [--json]
```

---

## 14-Module Physical Robotics & Autonomous Vehicle Curriculum

| # | Slug | Track | Target Tier | Safety Scenario & Formal Verification Focus |
| :--- | :--- | :--- | :--- | :--- |
| 01 | `01_strong_types_nan_shield` | `spark` | Gold | AV wheel-speed & steering sanitizer; nominal ranges, `Float range` `NaN`/`±Inf` ban, `Potentially_Invalid` + `'Valid_Scalars` ingress |
| 02 | `02_flow_contracts_state_latch` | `spark` | Bronze/Gold | Monotonic E-Stop fault latch; `in`/`out`/`in out`, `Global`, `Depends`, Ada 2022 `@` & `with delta` |
| 03 | `03_bounded_arrays_loop_invariants` | `spark` | Gold | 6-DOF joint torque clamping & power budget; `[others => ...]`, `Loop_Invariant` frame clauses, `Loop_Variant` |
| 04 | `04_contract_cases_watchdog_ttc` | `spark` | Gold | 64-bit monotonic watchdog & TTC brake gate; disjoint `Contract_Cases`, expression functions, `declare` |
| 05 | `05_ring_buffer_modular_ghost` | `spark` | Gold | Fixed-capacity sensor ring buffer; `mod 2**N`, `Type_Invariant`, `Ghost => Static` model functions |
| 06 | `06_redundant_sensor_voter_sparklib` | `spark` | Gold | Triple-Modular Redundancy (TMR) IMU/odometry voter; saturating math & `SPARKlib` arithmetic lemmas |
| 07 | `07_mmio_volatile_register_hal` | `spark` | Bronze/Gold | 32-bit record representation clauses (`Low_Order_First`), `Full_Access_Only` + 5 SPARK volatile MMIO properties |
| 08 | `08_jorvik_protected_command_bus` | `spark` | Bronze/Gold | `pragma Profile (Jorvik)` ceiling-priority `protected` actuator mailbox proving race/deadlock freedom |
| 09 | `09_c23_to_spark_abi_gate` | `spark-c23` | Gold | ISO C23 planner -> `Convention => C` SPARK actuation gate with `Potentially_Invalid` / `'Valid` ingress |
| 10 | `10_spark_calling_c23_crc_driver` | `spark-c23` | Silver/Gold | Thin `SPARK_Mode => Off` body importing ISO C23 CRC-32C primitive behind a `SPARK_Mode => On` contract spec |
| 11 | `11_cpp23_raii_expected_spark_bridge` | `spark-cpp23` | Gold | C++23 (`-fno-exceptions -fno-rtti`, `std::expected`, `std::span`) controller over Stand-Alone SPARK library |
| 12 | `12_tri_language_zero_copy_pipeline` | `spark-c23-cpp23` | Gold | `alignas(64)` C23 telemetry frame -> Gold SPARK kinematic/braking supervisor -> C++23 GoogleTest harness |
| 13 | `13_ieee754_cbf_float_hygiene` | `spark` | Gold | IEEE-754 `binary64` (`Long_Float`, `-ffp-contract=off`) discrete-time Control Barrier Function (CBF) margin, finiteness & rounding-slack $\delta_{\text{fp}}$ lemmas |
| 14 | `14_variant_simplex_hsm_contracts` | `spark` | Gold | Discriminated variant-record Simplex HSM (`Nominal \| Fallback \| Recovery_Dwell \| Fault_Estop`, `Dynamic_Predicate`, disjoint `Contract_Cases`, absorbing `Fault_Estop`) |

---

## Checked-In Repository SPARK Tracks (`lc_dsa_practice`)

Alongside ephemeral scratch practice under `.agents/scratch/spark_practice/`, `lc_dsa_practice` ships checked-in Gold
reference implementations verified in CI (`pixi run prove-katas`, `pixi run test-aunit`, `pixi run test-baremetal-mmio`):

- **`src/spark/` & `test/aunit/`**: Checked-in pure SPARK 2014 Gold reference modules (`01`..`14`) plus
  `GNAT.Debug_Pools` memory-safety AUnit tests (`ASAN_OPTIONS=detect_leaks=0` on macOS / `1` on Linux).
- **`examples/ada/baremetal_uart_mmio/`**: ARM64 PL011 5-property volatile MMIO & `boot.S` startup kata synthesizing its
  minimal `aarch64-elf` RTS overlay strictly out-of-tree under gitignored `build/` from installed Alire
  `gnat_aarch64_elf` (zero FSF GPL-3.0 runtime files tracked in git).

---

## Plugin Bundle Structure

```text
.agents/plugins/spark-practice/
├── plugin.json
├── README.md
├── assets/
│   └── logo.svg
└── skills/
    └── spark-tdd-coach/
        ├── SKILL.md
        ├── references/
        │   ├── ada2022_types_modes_and_aggregates.md
        │   ├── spark_contracts_loops_and_ghost.md
        │   ├── jorvik_mmio_and_standards_index.md
        │   ├── curriculum_pure_spark_katas.md
        │   ├── curriculum_polyglot_ffi_katas.md
        │   ├── c23_spark_abi_and_ingress.md
        │   ├── cpp23_sal_cmake_and_sanitizers.md
        │   └── tdd_proof_protocol_and_rubric.md
        ├── templates/
        │   ├── alire.toml.template
        │   ├── practice.gpr.template
        │   ├── gnat_practice.adc.template
        │   ├── safety_unit.ads.template
        │   ├── safety_unit.adb.template
        │   ├── c23_ffi_bridge.h.template
        │   └── cpp23_expected_facade.hpp.template
        └── workflows/
            └── synthesize_scenarios.py
```
