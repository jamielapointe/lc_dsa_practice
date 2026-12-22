# Pure SPARK Ada 2022 Robotics & AV Safety Curriculum (Modules 01–08 & 13–14)

An intensive, OS-agnostic progression across the **10 pure-SPARK (`track="spark"`) modules** of the 14-module
`lc_dsa_practice` safety curriculum, calibrated for experienced C23, C++23, Rust 2024, and Python 3.15 robotics and
autonomous vehicle engineers mastering Ada 2022 and deductive `gnatprove` verification (`Stone -> Bronze -> Silver AoRTE
-> Gold`, **100% pure SPARK 2014 Gold with zero TLA+ and zero JVM**;
[SPARK UG 8.1](https://docs.adacore.com/spark2014-docs/html/ug/en/usage_scenarios.html#software-assurance-with-spark),
[ACAA Ada 2022 + 2025 Amd. 1 LRM](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html) — plain `http://` port
80 only, never `https://`).

For the 4 polyglot C23/C++23 FFI modules (`09`..`12`) and checked-in `lc_dsa_practice` repository tracks, see
[curriculum_polyglot_ffi_katas.md](./curriculum_polyglot_ffi_katas.md).

---

## 1. Complete 14-Module Curriculum Topology

| ID | Module Slug | Track | Unit Name | Prefix | Robotics / AV Safety Supervisor Focus |
| :-- | :--- | :--- | :--- | :--- | :--- |
| **01** | `01_strong_types_nan_shield` | `spark` | `Av_Telemetry_Shield` | `NAN` | AV chassis `Float`/`IEEE_Float_64` `NaN`/`±Inf` shield, fixed-point brake & `mod 2**16` |
| **02** | `02_flow_contracts_state_latch` | `spark` | `Estop_State_Latch` | `LATCH` | Monotonic E-Stop fault latch with `Global`, `Depends`, `@`, and `with delta` |
| **03** | `03_bounded_arrays_loop_invariants` | `spark` | `Joint_Power_Limiter` | `PWR` | 6-DOF manipulator torque clamping & power-budget `Loop_Invariant` |
| **04** | `04_contract_cases_watchdog_ttc` | `spark` | `Watchdog_Ttc_Gate` | `TTC` | Windowed 64-bit heartbeat watchdog & Time-To-Collision brake `Contract_Cases` |
| **05** | `05_ring_buffer_modular_ghost` | `spark` | `Sensor_Ring_Buffer` | `RING` | Fixed-capacity IMU ring buffer with `mod 16`, `Type_Invariant` & `Ghost => Static` |
| **06** | `06_redundant_sensor_voter_sparklib` | `spark` | `Tmr_Sensor_Voter` | `TMR` | Triple-Modular Redundancy odometry voter with `SPARK.Lemmas` |
| **07** | `07_mmio_volatile_register_hal` | `spark` | `Mmio_Register_Hal` | `MMIO` | Bit-exact 32-bit actuator MMIO HAL with `Full_Access_Only` & 5 volatile properties |
| **08** | `08_jorvik_protected_command_bus` | `spark` | `Protected_Command_Bus` | `BUS` | Ceiling-priority `Jorvik` `protected` actuator mailbox proving race/deadlock freedom |
| **09** | `09_c23_to_spark_abi_gate` | `spark-c23` | `Actuation_Abi_Gate` | `ABI` | ISO C23 planner calling exported SPARK actuation gate with `'Valid_Scalars` |
| **10** | `10_spark_calling_c23_crc_driver` | `spark-c23` | `Frame_Crc_Verifier` | `CRC` | `SPARK_Mode => On` spec wrapping thin `SPARK_Mode => Off` ISO C23 CRC-32C leaf |
| **11** | `11_cpp23_raii_expected_spark_bridge` | `spark-cpp23` | `Trajectory_Gate` | `TRAJ` | `-fno-exceptions` C++23 `std::expected` & `std::span` controller over SPARK SAL |
| **12** | `12_tri_language_zero_copy_pipeline` | `spark-c23-cpp23` | `Braking_Envelope_Gate` | `PIPE` | `alignas(64)` C23 ring -> Gold SPARK stopping supervisor -> C++23 GTest executive |
| **13** | `13_ieee754_cbf_float_hygiene` | `spark` | `Cbf_Float_Hygiene` | `CBF64` | IEEE-754 `binary64` (`Long_Float`, `-ffp-contract=off`) discrete-time CBF margin, finiteness & rounding-slack $\delta_{\text{fp}}$ lemmas |
| **14** | `14_variant_simplex_hsm_contracts` | `spark` | `Simplex_Variant_Hsm` | `SHSM` | Discriminated variant-record Simplex HSM (`Nominal \| Fallback \| Recovery_Dwell \| Fault_Estop`, `Dynamic_Predicate`, disjoint `Contract_Cases`) |

---

## 2. Pure-SPARK Module Specifications (`01`..`08` & `13`..`14`)

### Module 01: Strong Nominal Types & IEEE-754 `NaN` Shield (`01_strong_types_nan_shield`)

- **Scenario**: Autonomous vehicle chassis ingress sanitizer (`Av_Telemetry_Shield`) validating untrusted CAN/Ethernet
  wheel speed (`Float`), steering angle (`Float`), hydraulic brake centibars (`Integer` -> fixed-point
  `Brake_Pressure_Bar` with `delta 0.01`, `Small => 0.01`), and `mod 2**16` sequence counter readings (plus `binary64`
  `IEEE_Float_64` finiteness shielding).
- **Focus & Invariants**: `Potentially_Invalid => Pkt` + `Pkt'Valid_Scalars` checked **before** physical range tests
  (`Wheel_Speed_Mps`, `Steer_Angle_Rad`), deterministic fixed-point scaling `Brake_Pressure_Bar'(0.01) * Pkt.Raw_Brake_Cbar`,
  and fail-safe `Zero_Safe_State` output on every non-`Telemetry_Ok` path.
- **Common Trap**: Testing `Pkt.Raw_Speed_Mps in Wheel_Speed_Mps` before `Pkt'Valid_Scalars`, or omits dedicated AUnit
  negative bit-injection tests for quiet `NaN`, negative `NaN`, `+Inf`, and `-Inf`.

### Module 02: Flow Contracts & Monotonic E-Stop Fault Latch (`02_flow_contracts_state_latch`)

- **Scenario**: Industrial manipulator safety state latch (`Estop_State_Latch`) across `Mode_Standby`, `Mode_Armed`,
  `Mode_Active`, and `Mode_Fault_Estop` with authenticated `16#5AFE_C1EA#` operator reset.
- **Focus & Invariants**: Bronze `Global` & `Depends` flow matrices, Ada 2022 target-name `@` saturating fault counter,
  `(Latch'Old with delta ...)` frame postconditions, and `Torque_Perm = (Mode = Mode_Active)`.
- **Common Trap**: Omitting control-only branch inputs from `Depends`, triggering Bronze `missing dependency`.

### Module 03: Bounded Arrays & Inductive Loop Invariants (`03_bounded_arrays_loop_invariants`)

- **Scenario**: 6-DOF collaborative robot actuation limiter (`Joint_Power_Limiter`) clamping per-joint torque commands
  and enforcing total mechanical power $\sum_{i=0}^{5} |\tau_i \cdot \omega_i| \le P_{\max}$.
- **Focus & Invariants**: `[others => 0.0]` array aggregates, quantified `for all J in Dof_Index`, scaled accumulator
  loop bound `0.0 <= Accum_Watts and then Accum_Watts <= Float (I + 1) * Max_Joint_Watts`, and unvisited suffix frame
  preservation.
- **Common Trap**: Leaving off the iteration-scaled upper bound on `Accum_Watts`, causing `float_overflow_check` failure.

### Module 04: `Contract_Cases`, Monotonic Watchdog & TTC Brake Gate (`04_contract_cases_watchdog_ttc`)

- **Scenario**: Autonomous haul-truck longitudinal supervisor (`Watchdog_Ttc_Gate`) combining a 64-bit nanosecond
  heartbeat watchdog (catching clock rewind and stale planner starvation) with a radar Time-To-Collision brake override.
- **Focus & Invariants**: Partitioned, disjoint, complete `Contract_Cases`, `.ads` expression functions, `declare`
  expressions, and multiplication-form TTC check (`Distance_M < Closing_Speed_Mps * Min_Ttc_Sec`) avoiding division by
  zero when `Closing_Speed_Mps = 0.0`.
- **Common Trap**: Overlapping `Contract_Cases` guards failing `disjoint contract cases`.

### Module 05: Modular Ring Buffer, `Type_Invariant` & `Ghost => Static` (`05_ring_buffer_modular_ghost`)

- **Scenario**: Zero-allocation `Capacity = 16` inertial packet FIFO (`Sensor_Ring_Buffer`) with `mod 16` slot indices.
- **Focus & Invariants**: `private` record `Type_Invariant` (`Count <= Capacity` and `Tail = Head + Slot_Index (Count mod Capacity)`)
  paired with `Ghost => Static` logical length/element observers (`0` residual `___ghost_` symbols in binaries).
- **Common Trap**: Calling a public `Type_Invariant`-checked function mid-mutation before both `Tail` and `Count` update.

### Module 06: Redundant Sensor Voter & `SPARKlib` Arithmetic Lemmas (`06_redundant_sensor_voter_sparklib`)

- **Scenario**: Triple-Modular Redundancy (TMR) mobile-robot odometry voter (`Tmr_Sensor_Voter`, `uses_sparklib = True`)
  isolating a single divergent sensor channel or latching fault on 3-way disagreement.
- **Focus & Invariants**: Overflow-safe midpoint `A + (B - A) / 2` and `SPARK.Lemmas` proving consensus lies strictly
  within `[Min (Healthy), Max (Healthy)]`.
- **Common Trap**: Computing `(Ch_A + Ch_B) / 2` directly where `Ch_A + Ch_B` overflows signed 32-bit bounds.

### Module 07: Bit-Exact MMIO Registers, `Full_Access_Only` & 5 Volatile Properties (`07_mmio_volatile_register_hal`)

- **Scenario**: OS-agnostic RAM-backed 32-bit actuator register bank (`Mmio_Register_Hal`: `Hw_Status_Reg`,
  clear-on-read `Hw_Diag_Fifo_Reg`, and `Hw_Control_Reg`).
- **Focus & Invariants**: `at 0 range ...` layout (`Low_Order_First`, `Size => 32`, `Object_Size => 32`), Ada 2022
  `Full_Access_Only`, and SPARK's 5 volatile properties (`Async_Writers`, `Async_Readers`, `Effective_Reads`,
  `Effective_Writes`, `No_Caching`).
- **Common Trap**: Reading `Effective_Reads => True` or `Async_Writers => True` registers directly inside compound `if`
  expressions instead of snapshotting once into local variables.

### Module 08: `Jorvik` Ceiling-Priority Protected Command Bus (`08_jorvik_protected_command_bus`)

- **Scenario**: Multi-rate safety-island command mailbox (`Protected_Command_Bus`) arbitrating 200 Hz trajectory
  setpoints and sticky emergency-stop overrides for a 1 kHz servo loop.
- **Focus & Invariants**: `pragma Profile (Jorvik);`, `Partition_Elaboration_Policy (Sequential)`, ceiling-priority
  `protected type Command_Mailbox`, static race/deadlock freedom, and monotonic E-Stop override dominance.
- **Common Trap**: Accessing unprotected package globals inside a `protected` body.

### Module 13: IEEE-754 `binary64` CBF Float-Hygiene Lemmas (`13_ieee754_cbf_float_hygiene`)

- **Track**: `spark` (`Cbf_Float_Hygiene`, prefix `CBF64`, **100% pure SPARK Gold, `-ffp-contract=off`**)
- **Robotics / AV Safety Scenario**: A 1 kHz manipulator / mobile-robot discrete-time **Control Barrier Function (CBF)**
  safety filter evaluates a 1-DOF affine barrier margin in IEEE-754 `binary64` (`Long_Float` / `Interfaces.IEEE_Float_64`):
  $$h_{\text{next\_lb}}(x_k, u) = h_k + \Delta t \cdot (a_v \cdot v_k + b_u \cdot u) - \delta_{\text{fp}} \ge (1 - \alpha) \cdot h_k$$
  where $\delta_{\text{fp}} > 0$ (`Rounding_Slack_M`) conservatively bounds IEEE-754 `binary64` rounding drift under
  `-ffp-contract=off`. When an untrusted VLA command violates the discrete-time CBF inequality (or contains `NaN`/`±Inf`
  at `Potentially_Invalid` ingress), the filter projects/clamps actuation or triggers backup braking safely.
- **Ada/SPARK Syntax & Proof Focus**:
  - Constrained `Long_Float` physical subtypes (`Barrier_Value_M`, `Velocity_Mps`, `Control_Gain`, `Cbf_Alpha`,
    `Rounding_Slack_M`, `Torque_Nm`) statically excluding `NaN` and `±Inf`.
  - `Potentially_Invalid` raw `IEEE_Float_64` ingress sanitizer rejecting `NaN`/`±Inf` bit patterns before conversion.
  - Pure `Ghost => Static` float-hygiene lemmas (`Lemma_Affine_Drift_Bounded`, `Lemma_Conservative_Slack_Sound`) proving
    absence of `float_overflow_check`, finiteness preservation, and conservative barrier lower-bound soundness at
    `gnatprove --level=4` (`cvc5`, `z3`, `altergo`) with **zero `pragma Assume`**.
- **Common Trap**: Allowing compiler FMA contraction (omitting `-ffp-contract=off`), dividing by near-zero actuation
  authority $b_u$ without a bounded authority guard, or testing barrier satisfaction without subtracting $\delta_{\text{fp}}$.

### Module 14: Discriminated Variant-Record Simplex HSM `Contract_Cases` (`14_variant_simplex_hsm_contracts`)

- **Track**: `spark` (`Simplex_Variant_Hsm`, prefix `SHSM`, **100% pure SPARK Gold — ZERO TLA+ & ZERO JVM**)
- **Robotics / AV Safety Scenario**: A VLA Simplex safety arbiter transitions an idiomatic **discriminated
  (variant-record) Hierarchical State Machine** across four modes:
  - `Nominal`: Untrusted VLA actuation permitted while plant telemetry is valid, monotonic, and CBF-safe.
  - `Fallback`: Gravity-compensated dissipative backup controller active during soft VLA TTL or CBF margin violations.
  - `Recovery_Dwell`: Hysteresis countdown (`Dwell_Remaining : Dwell_Target_Count`) requiring $N_{\text{recover}}$
    consecutive healthy ticks before returning to `Nominal` (resetting back to `Fallback` immediately on mid-dwell
    chatter!).
  - `Fault_Estop`: **Absorbing** terminal hardware-brake latch carrying `Latch_Reason /= Fault_None` upon invalid/NaN
    plant state, non-monotonic plant clock rewind, or hard safety-envelope breach.
- **Ada/SPARK Syntax & Proof Focus**:
  - Defaulted discriminated variant record `Simplex_Hsm_State (Mode : Simplex_Mode := Nominal)` where `Dwell_Remaining`
    exists **strictly** when `Mode = Recovery_Dwell` and `Latch_Reason` exists **strictly** when `Mode = Fault_Estop`.
  - `Dynamic_Predicate` enforcing `(if Mode = Fault_Estop then Latch_Reason /= Fault_None)` and
    `(if Mode = Recovery_Dwell then Dwell_Remaining <= Dwell_Target)`.
  - Mutually exclusive, complete Gold `Contract_Cases` proving absorbing `Fault_Estop`, hard-fault latching, soft-fault
    `Nominal / Recovery_Dwell -> Fallback` chatter reset, and exact $N_{\text{recover}}$ dwell countdown to `Nominal`.
- **Common Trap**: Accessing `State.Dwell_Remaining` or `State.Latch_Reason` in a contract guard without short-circuit
  `State.Mode = Recovery_Dwell and then ...` (failing `discriminant_check`), or mutating `State.Mode` piecemeal instead
  of assigning a complete variant aggregate satisfying `Dynamic_Predicate`.
