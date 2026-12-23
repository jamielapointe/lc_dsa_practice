# Polyglot Zero-Copy FFI Katas (Modules 09–12) & Checked-In Repo Track Guide

Detailed specifications for the **4 polyglot SPARK <-> ISO C23 / ISO C++23 FFI modules (`09`..`12`)** and their
relationship to `lc_dsa_practice`'s checked-in SPARK Ada 2022 and bare-metal ARM64 MMIO directories.

For pure-SPARK Modules `01`..`08` and `13`..`14`, see
[curriculum_pure_spark_katas.md](./curriculum_pure_spark_katas.md). For FFI binary layout and CMake integration details,
see [c23_spark_abi_and_ingress.md](./c23_spark_abi_and_ingress.md) and
[cpp23_sal_cmake_and_sanitizers.md](./cpp23_sal_cmake_and_sanitizers.md).

---

## 1. Polyglot FFI Module Specifications (`09`..`12`)

### Module 09: ISO C23 Planner Calling Gold SPARK ABI Gate (`09_c23_to_spark_abi_gate`)

- **Track**: `spark-c23` (`Actuation_Abi_Gate`, prefix `ABI`)
- **Robotics / AV Safety Scenario**: An untrusted ISO C23 trajectory planner (`-std=c23`) computes joint torque/velocity
  commands and passes them zero-copy across an `extern "C"` boundary into an exported Gold-proved SPARK safety
  interceptor (`Export => True, Convention => C`).
- **Ada/SPARK & C23 Syntax & Proof Focus**:
  - `Interfaces.C` (`C_float`, `int`), fixed-width enums (`with Convention => C, Size => 32;` <-> C23
    `enum gate_status : int32_t`), and `Convention => C` record layout parity verified by C23
    `static_assert(sizeof(...))` and `offsetof(...)`.
  - **2-Layer Zero-Trust Ingress Pattern**: Raw C ABI boundary procedure validating `Potentially_Invalid` +
    `'Valid_Scalars` before delegating to the pure Gold SPARK core, paired with C23 `<stdckdint.h>`, `nullptr`,
    `[[nodiscard]]`, and `= {}` zero-initialization.
- **Key Invariants to Prove**:
  1. Byte-for-byte binary layout parity (`sizeof`, `alignof`, `offsetof`, enum values) between SPARK `.ads` and C23 `.h`.
  2. Injecting `NAN`, `±INFINITY`, stale timestamps, or out-of-range cast enum integers from C23 is caught
     deterministically by the SPARK ingress wrapper, latching fault and zeroing output torques without raising an
     unhandled Ada `Constraint_Error` across C stack frames.
- **Common Trap**: Declaring constrained `Safe_Torque_Scalar` directly on an `Export => True` C parameter without
  `Potentially_Invalid` + `'Valid_Scalars`—causing `gnatprove` to assume C never passes `NaN` while `-gnatVa` raises an
  exception across C frames at runtime!

---

### Module 10: SPARK Calling ISO C23 CRC-32C Leaf Driver (`10_spark_calling_c23_crc_driver`)

- **Track**: `spark-c23` (`Frame_Crc_Verifier`, prefix `CRC`)
- **Robotics / AV Safety Scenario**: A Gold-proved SPARK telemetry verifier validates incoming sensor command packets
  before actuation, delegating the inner Castagnoli CRC-32C calculation to a deterministic, zero-heap ISO C23 leaf
  primitive.
- **Ada/SPARK & C23 Syntax & Proof Focus**:
  - Architectural FFI isolation: keeping `frame_crc_verifier.ads` (or helper spec) in **`SPARK_Mode => On`** with
    explicit `Global => null` and `Always_Terminates` contracts
    ([SPARK UG 7.4.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_subprogram_contracts.html#writing-contracts-on-imported-subprograms)),
    while isolating `Import => True, Convention => C` inside a minimal **`SPARK_Mode => Off`** `.adb` body documented
    with `--  SAFETY:` rationales.
  - Passing fixed-size `Convention => C` byte arrays zero-copy to a C23 `const uint8_t* restrict` leaf function.
- **Key Invariants to Prove**:
  1. Zero heap allocation, zero global state mutation, and bounded loop execution in the C23 leaf primitive.
  2. SPARK packet verifier accepts a packet and updates actuator state **if and only if** computed CRC-32C matches the
     header digest, sequence ID advances, and payload fields pass finite bounds checks.
- **Common Trap**: Marking the `.ads` specification `SPARK_Mode => Off` instead of only the thin `.adb` wrapper body,
  blinding `gnatprove` to every upstream SPARK caller!

---

### Module 11: ISO C++23 RAII & `std::expected` SPARK Bridge (`11_cpp23_raii_expected_spark_bridge`)

- **Track**: `spark-cpp23` (`Trajectory_Gate`, prefix `TRAJ`)
- **Robotics / AV Safety Scenario**: An autonomous vehicle C++23 trajectory executive
  (`-std=c++23 -fno-exceptions -fno-rtti`) wraps a Stand-Alone SPARK Ada 2022 static safety library
  (`Library_Kind => "static"`, `Library_Auto_Init => "True"`) in a zero-overhead RAII facade returning
  `std::expected<HorizonSummary, TrajectoryError>` over `std::span<const spark_raw_waypoint>`.
- **Ada/SPARK & C++23 Syntax & Proof Focus**:
  - Stand-Alone SPARK static library encapsulation (`Library_Interface`, `Library_Auto_Init`) linked into C++23
    `GTest::gtest_main`.
  - Google C++ Style + `-fno-exceptions -fno-rtti` idioms: `<cstdint>` fixed-width integers, `extern "C"` ABI header,
    RAII lifecycle management, `std::expected<T, E>` without throwing `.value()`, and `std::span`.
- **Key Invariants to Prove**:
  1. SPARK proves centripetal lateral acceleration bound $v^2 \cdot |\kappa| \le a_{\text{lat,max}}$ and latches fault
     on non-finite or excessive curvature commands.
  2. C++23 facade maps every SPARK status code deterministically to `std::unexpected(...)` with zero exceptions and zero
     post-init heap allocation.
- **Common Trap**: Calling throwing `res.value()` on `std::expected` under `-fno-exceptions` instead of `if (res)` and
  `*res`, or omitting `extern "C"` around SPARK symbols.

---

### Module 12: Tri-Language Zero-Copy Safety Pipeline (`12_tri_language_zero_copy_pipeline`)

- **Track**: `spark-c23-cpp23` (`Braking_Envelope_Gate`, prefix `PIPE`)
- **Robotics / AV Safety Scenario**: End-to-end Functional Safety Island pipeline:
  1. **ISO C23 Ring Buffer (`telemetry_ring.c`)**: Enqueues/peeks `alignas(64)` 64-byte cache-line chassis & obstacle
     frames with `<stdckdint.h>` checked arithmetic and zero heap allocation.
  2. **Gold-Proved SPARK Braking Supervisor (`braking_envelope_gate.ad{s,b}`)**: Validates `Frame'Valid_Scalars`,
     enforces 10 ms monotonic watchdog freshness and kinematic stopping envelope
     $v^2 \le 2 \cdot a_{\text{max}} \cdot d_{\text{gap}}$, and latches E-Stop monotonically.
  3. **ISO C++23 Executive & GoogleTest Harness (`pipeline_executive.cpp`)**: Steps the C23 ring -> SPARK gate via
     `std::expected<ActuationDecision, pipe_status>` under `-fno-exceptions -fno-rtti` and exercises nominal, ring
     saturation, stopping-distance breach, and `quiet_NaN()` fault injection.
- **Common Trap**: Implicit tail-padding mismatch on a 64-byte `alignas(64)` struct in C23 vs. SPARK record without
  explicit padding fields and `Size => 512, Alignment => 64`, or forgetting `pipe_ring_pop_commit` on faulted frames.

---

## 2. Scratch Katas vs. Checked-In `lc_dsa_practice` SPARK Tracks

| Workspace Location | Lifecycle & Git Policy | Verification Command | Purpose |
| :--- | :--- | :--- | :--- |
| `.agents/scratch/spark_practice/<slug>/` | **Gitignored ephemeral scratch** | `pixi run spark-practice verify <slug> --phase <red\|green> --level 4` | Interactive TDD-red scaffolding and Socratic learner exercises (`01`..`14` + custom FFI katas) |
| `src/spark/` & `test/aunit/` | **Checked-in MIT source** (`spark_katas.gpr`, `spark_katas_tests.gpr`) | `pixi run prove-katas && pixi run ada-format-check && pixi run test-aunit` | Reference Gold-proved pure SPARK Ada 2022 modules (`01`..`14`) + `GNAT.Debug_Pools` & ASan/UBSan AUnit suites |
| `examples/ada/baremetal_uart_mmio/` | **Checked-in MIT source** (RTS generated out-of-tree under `build/`) | `pixi run test-baremetal-mmio` | ARM64 PL011 5-property volatile MMIO (`uart0_mmio.ad{s,b}`) + `boot.S` / `virt.ld` bare-metal ELF & QEMU kata (zero FSF GPLv3 runtime files in git) |
