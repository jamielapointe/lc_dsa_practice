# Strict 4-Phase Red-Green-Gold Proof Protocol & Safety Critique Rubric

The operational verification protocol, anti-solution-leakage standard, and principal-level safety review rubric
governing every `spark-tdd-coach` exercise across all four tracks (`spark`, `spark-c23`, `spark-cpp23`,
`spark-c23-cpp23`) and all **14 curriculum modules** (**100% SPARK 2014 Gold, zero TLA+, zero JVM**).

This protocol fuses **4-Tier Fault-Injection Testing** with **Deductive Formal Verification**
(`gnatprove --mode=all --level=4 --prover=cvc5,z3,altergo --checks-as-errors=on --proof-warnings=on --warnings=error --report=all`;
[SPARK UG 7.1](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_run_gnatprove.html))
to prove safety invariants across **100% of reachable inputs** under the **GNAT FSF 16 (`SPARK 25 + SPARK 26`)**
language boundary.

---

## 1. The 4-Phase Red-Green-Gold Verification Lifecycle

1. **Phase 1 — Spec & Contract First**: Author `SPEC.md` (`<PREFIX>-REQ-001..004`), `SYNTAX_PRIMER.md`, `practice.gpr`,
   `gnat_practice.adc`, complete `.ads` Silver/Gold contracts, and a 4-tier test suite inside gitignored
   `.agents/scratch/spark_practice/<slug>/`.
2. **Phase 2 — Anti-Spoiler Stubs**: Author compiler-clean `.adb` / `.c` / `.cpp` sentinel stubs (`-gnat2022 -gnatwa
   -gnatwe` and `-Wall -Wextra -Wpedantic -Werror` clean) with **zero algorithm, branching, or `Loop_Invariant`
   leakage**.
3. **Phase 3 — `--phase red` Oracle**: Run `pixi run spark-practice verify <slug> --phase red` to confirm `0` compile or
   `gnatformat` warnings, `0` leaked `_*___ghost_*` symbols, and deterministic non-crash test failure on the sentinel
   stubs before handing off to the learner.
4. **Phase 4 — `--phase green --level 4` & Critique**: Run `pixi run spark-practice verify <slug> --phase green --level 4`
   to enforce `0` unproved VCs (`gnatprove.sarif` + `gnatprove.out`), `0` unjustified `pragma Annotate` / `pragma Assume`
   directives, and `100%` 4-tier test pass, followed by the 4-Pillar Robotics & AV Safety Critique.

### Scratch-Workspace Isolation Invariant

All curriculum and custom exercises scaffold into gitignored `.agents/scratch/spark_practice/<slug>/` and execute
`alr --non-interactive exec --` against the workspace's Alire GNAT FSF 16 toolchain without per-kata network downloads
or polluting `src/spark/`, `test/aunit/`, or `examples/ada/baremetal_uart_mmio/`.

---

## 2. Compiler-Clean Anti-Spoiler Stubs & Socratic Coaching Rules

High-integrity Ada 2022 compiled under `-gnatwa -gnatwe` and `No_Exception_Propagation` forbids raising ad-hoc
"unimplemented" exceptions and treats unused `in` parameters or uninitialized `out` parameters as hard compile errors.

### 2.1 Canonical Red-Phase Stub Patterns

```ada
--  SPARK Ada 2022 Red-Phase Stub (src/safety_unit.adb)
pragma Ada_2022;

package body Safety_Unit with SPARK_Mode => On is
   procedure Evaluate_Gate
     (Env      : in out Safety_Envelope;
      Cmd      :        Joint_Command;
      Now_Ns   :        Unsigned_64;
      Safe_Out :    out Safe_Torque_Array;
      Status   :    out Gate_Status)
   is
      pragma Unreferenced (Cmd, Now_Ns);
   begin
      Env.State := State_Init;
      Safe_Out  := [others => 0.0];
      Status    := Gate_Err_Not_Implemented;
   end Evaluate_Gate;
end Safety_Unit;
```

```c
// ISO C23 Red-Phase Stub (-std=c23 -Wall -Wextra -Wpedantic -Werror)
#include "c23_driver.h"

[[nodiscard]] uint32_t fsi_c23_crc32c_compute(
    [[maybe_unused]] const uint8_t* restrict buf,
    [[maybe_unused]] size_t len) {
  return 0U;
}
```

```cpp
// ISO C++23 Red-Phase Stub (-std=c++23 -fno-exceptions -fno-rtti -Werror)
[[nodiscard]] inline std::expected<ValidatedCommand, BridgeFault>
InterceptTrajectory(
    [[maybe_unused]] uint64_t timestamp_ns,
    [[maybe_unused]] std::span<const float, kDofCount> desired) noexcept {
  return std::unexpected(BridgeFault::kNotImplemented);
}
```

### 2.2 Prohibited Solution-Leakage & Socratic Discipline

- **Never** pre-populate partial branching formulas, watchdog subtractions, CBF margin equations, variant-record
  transitions, `pragma Loop_Invariant`, or `SPARK.Lemmas` calls inside red-phase bodies.
- When coaching on a `gnatprove` counterexample or flow error, explain the underlying Why3/hardware mechanism and cite
  exact sections in [SPARK 2014 UG](https://docs.adacore.com/spark2014-docs/html/ug/index.html),
  [SPARK 2014 RM](https://docs.adacore.com/spark2014-docs/html/lrm/index.html), and port-80 ACAA
  [Ada 2022 + 2025 Amd. 1 LRM](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html) (plain `http://` port 80
  only — never `https://`, skip `RM-0-4.html`/`AA-0-4.html`, never follow `class="Honey"` links).
- Output a complete reference solution **only** when the learner explicitly says:
  **`"Show me the reference solution"`** (or *"I surrender, show me how to implement this"*).

---

## 3. Automated `--phase red` & `--phase green --level 4` Gates

### 3.1 Red Oracle (`pixi run spark-practice verify <slug> --phase red`)

Exits `0` **if and only if**:

1. `hygiene` passes (`pragma Ada_2022;`, `.ads` `SPARK_Mode => On`, zero forbidden `Annotate`/`Assume`).
2. `gnatformat --no-subprojects --check` exits `0`.
3. `gprbuild` (plus CMake 4.5+ / Clang 23 on FFI tracks) compiles with `0` warnings and `0` leaked `_*___ghost_*`
   symbols.
4. The 4-tier test runner **fails cleanly** (`0 < rc < 128`, no segfault/signal crash). If tests pass in `--phase red`,
   the verifier flags an **`ANTI-SPOILER VIOLATION`** (`exit 1`).

### 3.2 Green & Gold Proof Gate (`pixi run spark-practice verify <slug> --phase green --level 4`)

1. **Deductive Proof (`gnatprove --mode=all --level=4 --prover=cvc5,z3,altergo`)**: Requires **`0` unproved VCs** and
   **`0` proof warnings** verified across both `gnatprove.sarif` (SARIF v2.1.0) and `gnatprove.out`.
2. **4-Tier Dynamic Suite (`AUnit` or `GoogleTest`)**:
   - **Tier 1 (Nominal)**: Valid in-envelope commands, fresh timestamps, safe CBF margins, consensus sensors.
   - **Tier 2 (Boundaries)**: Exact range endpoints, `0.0` closing speed, exact $\delta_{\text{fp}}$ CBF threshold,
     modular wrap-around, `Dwell_Target` boundary ticks.
   - **Tier 3 (State, Dwell Hysteresis & Fault Latching)**: Mid-dwell chatter reset (`Recovery_Dwell -> Fallback`) and
     permanent absorbing `Fault_Estop`.
   - **Tier 4 (Adversarial Ingress / Hardware)**: Raw IEEE-754 `NaN` / `±Inf` bit patterns (`Float` & `IEEE_Float_64`),
     invalid enum bit casts, clock rewind (`Now_Ns < Last_Ns`), clear-on-read volatile FIFOs, and `nullptr`.

---

## 4. Strict Ban on Unjustified `pragma Annotate` & `pragma Assume`

1. **Strictly Forbidden**: Silencing any unproved VC via `pragma Annotate (GNATprove, False_Positive, ...)`,
   3-argument `Intentional` waivers, or `pragma Assume (...);`
   ([SPARK UG 7.3.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_use_gnatprove_in_a_team.html#justifying-check-messages)).
2. **Sole Exception**: Hardware MMIO `Address` clause aliasing annotations inside dedicated HAL register packages carrying
   a 4th rationale argument documenting non-overlapping peripheral register addresses.
3. **Automated Enforcement**: `check_exercise_hygiene` scans all `.ads`/`.adb` sources and fails verification immediately
   if forbidden waivers or assumptions appear.

---

## 5. The 4-Pillar Robotics & AV Safety Critique Rubric

Deliver every Phase 4 Green review using four structured sections (**1. Formal Proof & Architectural Strengths**, **2.
Safety Hazards & Contract Gaps**, **3. Robotics / FSI Trade-offs & WCET Deep Dive**, **4. Idiomatic Refactoring Diffs**)
evaluated across these pillars:

1. **Pillar 1 — Ada 2022 Type Safety, Float Hygiene & Variant Idioms**: Constrained nominal types banning `NaN`/`±Inf`,
   `-ffp-contract=off` `binary64` determinism with $\delta_{\text{fp}}$ slack, discriminated variant records with
   `Dynamic_Predicate`, `@`, `[]`, `with delta`, `declare`, and short-circuit `and then` / `or else`.
2. **Pillar 2 — Silver AoRTE & Gold Functional Completeness**: Truthful `Global`/`Depends`, disjoint/complete
   `Contract_Cases`, explicit frame conditions (`Env.Limit = Env'Old.Limit`), scaled inductive `Loop_Invariant`s + suffix
   frames, `Always_Terminates`, and `Ghost => Static` lemmas (`0` `___ghost_` symbols).
3. **Pillar 3 — Zero-Heap, Bounded-Stack & WCET Determinism**: Full `gnat_practice.adc` compliance (`Jorvik`,
   `No_Allocators`, `No_Implicit_Heap_Allocations`, `No_Secondary_Stack`, `No_Finalization`, `No_Exception_Propagation`,
   `No_Recursion`, `-gnato11` + `Assertions => Minimized`) and static stack frames (`-Wstack-usage=4096`).
4. **Pillar 4 — Cross-Language C23 / C++23 FFI Integrity**: 2-layer `Potentially_Invalid` + `'Valid_Scalars` ingress,
   thin `SPARK_Mode => Off` C23 leaf bodies behind `SPARK_Mode => On` specs, C23 `static_assert(sizeof/alignof/offsetof)`,
   `<stdckdint.h>`, and `-fno-exceptions -fno-rtti` C++23 `std::expected` facades.
