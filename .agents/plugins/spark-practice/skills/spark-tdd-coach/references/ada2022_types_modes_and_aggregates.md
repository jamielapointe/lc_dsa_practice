# Ada 2022 Types, Parameter Modes, Aggregates & Discriminated Variant Records

An authoritative syntax and verification delta shard for senior ISO C23, ISO C++23, Rust 2024, and Python 3.15 systems
architects building deterministic robotics and autonomous vehicle safety supervisors under **GNAT FSF 16 (`SPARK 25 +
SPARK 26`)** and [ACAA Consolidated Ada 2022 + 2025 Amd. 1 LRM](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html)
(plain `http://` port 80 only — never `https://`).

See companion shards: [spark_contracts_loops_and_ghost.md](./spark_contracts_loops_and_ghost.md),
[jorvik_mmio_and_standards_index.md](./jorvik_mmio_and_standards_index.md),
[c23_spark_abi_and_ingress.md](./c23_spark_abi_and_ingress.md), and
[tdd_proof_protocol_and_rubric.md](./tdd_proof_protocol_and_rubric.md).

---

## 1. High-Level Systems Comparison & Lowering Matrix

| Systems Dimension | ISO C23 / ISO C++23 | Python 3.15 | SPARK Ada 2022 (`-gnat2022`, `SPARK_Mode => On`) |
| :--- | :--- | :--- | :--- |
| **Unit Separation** | `.h`/`.hpp` header (textual `#include`) + `.c`/`.cpp` TU | Single `.py` module evaluated at import | Semantic `.ads` package spec + `.adb` body; callers prove strictly against `.ads` contracts |
| **Assignment vs. Equality** | `x = y;` / `x == y` / `x != y` | `x = y` (rebinding) / `x == y` / `x != y` | `X := Y;` (assignment), `X = Y` (equality), `X /= Y` (inequality) |
| **Short-Circuit Logic** | `&&` and `\|\|` always short-circuit | `and` and `or` always short-circuit | `and` / `or` evaluate BOTH sides; `and then` / `or else` short-circuit |
| **Type Equivalence** | `typedef` / `using` are transparent structural aliases | Duck typing + static PEP 649 hints (`basedpyright` / `ty`) | Strict nominal types (`type Torque_Nm is new Float ...`); zero implicit cross-domain casts |
| **IEEE-754 `NaN` / `±Inf`** | Valid `float`/`double` bit patterns; silent propagation unless `isfinite()` checked | `float("nan")`, `float("inf")` propagate at runtime | Statically excluded from constrained `Float`/`Long_Float range L .. H`; proved finite at Silver AoRTE |
| **Tagged State Machines** | `union` (unchecked) or `std::variant` (exception/visitor boilerplate) | `match` over `@dataclass` unions | Stack-allocated discriminated variant records (`case Mode is ...`) + `Dynamic_Predicate`; illegal fields cannot exist |
| **Parameter Passing & Aliasing** | `const T*`, `T* restrict`, `const T&`, `T&`; manual aliasing discipline | Mutable object reference sharing (`PyObject*`) | Logical modes `in`, `out`, `in out`; overlapping mutable arguments statically rejected |
| **Deductive Verification** | `static_assert` on constants and `sizeof`/`offsetof` | Static type checking + Hypothesis sampling | Deductive SMT proofs (`Why3` + `cvc5`, `z3`, `altergo`) over 100% of reachable inputs |

---

## 2. Compilation Units, Operators & Short-Circuit Control Flow

### 2.1 `.ads` Specification vs. `.adb` Body Separation

An Ada package specification (`.ads`) is a semantic contract boundary
([SPARK RM 7.1](https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#package-specifications-and-declarations),
[SPARK UG 4.1](https://docs.adacore.com/spark2014-docs/html/ug/en/spark_mode.html#mixing-spark-code-and-ada-code)).
When `gnatprove` verifies a caller, it inspects **only** the callee's `.ads` specification (`Global`, `Depends`, `Pre`,
`Post`, `Contract_Cases`, and expression functions) without reading the `.adb` body.

```ada
pragma Ada_2022;

package Steer_Limiter
   with SPARK_Mode => On
is
   Max_Mechanical_Steer : constant := 0.85;
   subtype Steer_Angle_Rad is Float range -Max_Mechanical_Steer .. Max_Mechanical_Steer;
   subtype Positive_Limit_Rad is Float range 0.01 .. Max_Mechanical_Steer;

   procedure Clamp_Steer
     (Desired_Rad :     Steer_Angle_Rad;
      Limit_Rad   :     Positive_Limit_Rad;
      Clamped_Rad : out Steer_Angle_Rad)
      with Global            => null,
           Depends           => (Clamped_Rad => (Desired_Rad, Limit_Rad)),
           Always_Terminates,
           Post              => abs (Clamped_Rad) <= Limit_Rad;
end Steer_Limiter;
```

### 2.2 `:=` vs. `=`, `/=`, Membership `in`, and the `and then` / `or else` Proof Trap

- **Mutation vs. Proposition**: `State := State_Active;` mutates `State`. `State = State_Active` is relational (`if (x = y)` typos are syntax errors).
- **Inequality & Discrete Set Membership**: Written `/=` (never `!=`) and `in` / `not in`:
  `if Mode in Nominal | Recovery_Dwell then ... end if;`.
- **Short-Circuit Mandatory Guarding (`and then` / `or else`)**: Eager `A and B` and `A or B` permit evaluating **both**
  operands in any order, so `gnatprove` checks `B` **without** assuming `A`! Whenever `B` depends on `A` (array bounds,
  non-zero divisor, unsigned subtraction non-underflow, or variant-record field existence), you **must** write
  `and then` or `or else`:

```ada
--  CORRECT: `and then` injects `Idx in Wheel_Rps'Range` as a hypothesis for RHS
if Idx in Wheel_Rps'Range and then Wheel_Rps (Idx) > Max_Rps then
   Fault_Latched := True;
end if;

--  CORRECT: `or else` proves `Now_Ns >= Last_Ns` before `Now_Ns - Last_Ns`
if Now_Ns < Last_Ns or else Now_Ns - Last_Ns > Max_Age_Ns then
   Fault_Latched := True;
end if;
```

---

## 3. Strong Nominal Types, Static IEEE-754 `NaN` Elimination & `binary64` Determinism

### 3.1 Nominal Range, Modular (`mod 2**N`), and Fixed-Point Types

```ada
--  1. Signed Range Integer Type (bounds proved on every op)
type Joint_Id is range 0 .. 5;

--  2. Modular Unsigned Type (well-defined mod 2**N wrap-around + bitwise masks/shifts)
type Frame_Seq_Id is mod 2**16;
type Ring_Slot_Idx is mod 16;  --  `Slot + 1` wraps 15 -> 0 without overflow

--  3. Ordinary / Binary Fixed-Point Type (exact deterministic quantum without FPU drift)
type Brake_Pressure_Bar is delta 0.01 range 0.0 .. 250.0 with Small => 0.01;

--  4. Distinct Nominal Floating-Point Types (passing Vel to Torque is a compile error)
type Torque_Nm is new Long_Float range -500.0 .. 500.0;
type Velocity_Rad_S is new Long_Float range -12.0 .. 12.0;
```

### 3.2 Constrained Floats Banning `NaN`/`±Inf` & `-ffp-contract=off` (`binary64` CBF Hygiene)

In SPARK
([SPARK UG Appendix I](https://docs.adacore.com/spark2014-docs/html/ug/en/appendix/semantics_of_floating_point_operations.html)),
**every constrained floating-point type or subtype (`Float range L .. H`, `Long_Float range L .. H`,
`Interfaces.IEEE_Float_64 range L .. H`) statically excludes `NaN`, `+Inf`, and `-Inf`**:

1. **Silver AoRTE Proof**: Every `+`, `-`, `*`, `/`, or subtype conversion generates `float_overflow_check`,
   `division_check`, and `range_check` VCs. Passing Silver proves **no reachable path ever produces `NaN` or `±Inf`**.
2. **Disable Fused Multiply-Add Contraction (`-ffp-contract=off`)**: On ARM64 (`fmadd`) and x86-64 (`vfmadd`),
   contracted FMA computes $\mathrm{rn}(a \cdot b + c)$ with a single rounding instead of IEEE-754's two roundings
   $\mathrm{rn}(\mathrm{rn}(a \cdot b) + c)$ modeled by `Why3` SMT bit-vector float theories (`cvc5`, `z3`). Always
   compile SPARK floating-point safety kernels (such as Module 13's `binary64` CBF margin evaluator) with
   **`-ffp-contract=off`** so machine instructions match SMT proof semantics bit-for-bit across all 3 OS targets!
3. **Conservative Rounding Slack ($\delta_{\text{fp}} > 0$)**: Because IEEE-754 `binary64` operations incur up to
   $\frac{1}{2}\mathrm{ulp}$ rounding error per elementary op, discrete-time Control Barrier Function filters subtract
   an explicit positive margin $\delta_{\text{fp}}$ (`Rounding_Slack_M`) from the evaluated barrier lower bound before
   certifying $h_{\text{next}} \ge (1 - \alpha) h_k$.

---

## 4. Essential SPARK & Ada 2022 Attributes & `Potentially_Invalid`

| Attribute | Context | Systems & Proof Semantics | Canonical Citation |
| :--- | :--- | :--- | :--- |
| `X'Valid` / `R'Valid_Scalars` | Untrusted ingress | `True` iff scalar `X` (or all scalar fields of composite `R`) holds finite, in-range representation bits (rejects `NaN`, `±Inf`, and bad enum bits). | [SPARK UG 5.5.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid), [RM 13.9.1](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity) |
| `X'Old` | `Post`, `Contract_Cases` | Pre-call snapshot of `in out` or global variable `X`. | [SPARK UG 5.5.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#attribute-old) |
| `X'Loop_Entry` | `Loop_Invariant` | Snapshot of `X` upon entering the enclosing loop. | [SPARK UG 5.5.6](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#attribute-loop-entry) |
| `Fn'Result` | Function `Post` | Value returned by function `Fn`. | [SPARK UG 5.5.9](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#attribute-result) |
| `A'First`, `A'Last`, `A'Range` | Arrays & scalars | Lower/upper bounds and index iteration range (`for I in A'Range loop`). | [SPARK RM 3.5–3.6](https://docs.adacore.com/spark2014-docs/html/lrm/declarations-and-types.html#scalar-types) |

> [!IMPORTANT]
> In SPARK 26 (`gnatprove >= 16.2.0`), initialized SPARK objects are assumed valid unless the declaration or formal
> parameter carries **`with Potentially_Invalid`** (preceded within 3 lines by a `--  SAFETY:` rationale). Always test
> `if not Pkt'Valid_Scalars then` **before** evaluating relational comparisons (`<`, `>`, `in Subtype`), or `gnatprove`
> will reject the unvalidated read!

---

## 5. Parameter Modes (`in`, `out`, `in out`) & Strict Anti-Aliasing

- **`in`** (default): Read-only constant (`const T` / `const T&`). Pure SPARK `function`s take `in` parameters only.
- **`out`**: Write-only output (`T* restrict out`). Bronze `--mode=flow` proves 100% of fields/elements are initialized
  on every return path.
- **`in out`**: Read-modify-write state (`T&` / `T* restrict inout`).
- **Compile-Time Anti-Aliasing ([SPARK RM 6.4.2](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#anti-aliasing))**:
  Two mutable (`out` / `in out`) parameters—or a mutable parameter and an `in`/global object—may **never** overlap at a
  call site. Design in-place updates with a single `in out` parameter so Why3 models calls without heap separation logic.

---

## 6. Ada 2022 `@`, `[]`, `with delta`, `declare` & Discriminated Variant Records

### 6.1 Target-Name `@`, Square Brackets `[...]`, `with delta` & `declare` Expressions

```ada
--  Target-name `@` & `[...]` array aggregates (ACAA LRM 5.2.1, 4.3.3)
Env.Joints (J).Cmd_Torque_Nm := Torque_Nm'Min (Limit, Torque_Nm'Max (-Limit, @ + Delta_T));
Safe_Torque_Out := [others => 0.0];

--  Record delta aggregate + `declare` expression in Gold Post contract (SPARK RM 4.3.4, UG 5.5.13)
--  Proves modified fields AND unmodified frame fields in one concise equation:
Post =>
  (declare
     Next_Seq : constant Frame_Seq_Id := Ctx'Old.Seq + 1;
   begin
     Ctx = (Ctx'Old with delta Seq => Next_Seq, Mode => Mode_Active));
```

### 6.2 Discriminated Variant Records + `Dynamic_Predicate` (Module 14 Simplex HSM Idiom)

Instead of flat structs with meaningless "zombie" fields (e.g., an integer `recovery_dwell_count` sitting around while in
`Fault_Estop`), Ada 2022 models Hierarchical State Machines with **defaulted discriminated (variant) records** paired
with a **`Dynamic_Predicate`**
([SPARK UG 5.4.2](https://docs.adacore.com/spark2014-docs/html/ug/en/source/type_contracts.html#type-predicates),
[ACAA LRM 3.8.1](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-3-8-1.html)):

```ada
Max_Recovery_Ticks : constant := 1_000;
subtype Dwell_Target_Count is Positive range 1 .. Max_Recovery_Ticks;

type Simplex_Mode is (Nominal, Fallback, Recovery_Dwell, Fault_Estop);
type Fault_Reason is
  (Fault_None, Fault_Invalid_Envelope, Fault_Plant_NaN_Or_Invalid,
   Fault_Clock_Non_Monotonic, Fault_Hard_Envelope_Breach);

type Simplex_Hsm_State (Mode : Simplex_Mode := Nominal) is record
   Last_Plant_Ns : Interfaces.Unsigned_64 := 0;
   Dwell_Target  : Dwell_Target_Count     := 10;
   case Mode is
      when Nominal | Fallback =>
         null;
      when Recovery_Dwell =>
         Dwell_Remaining : Dwell_Target_Count := 10;
      when Fault_Estop =>
         Latch_Reason : Fault_Reason := Fault_Plant_NaN_Or_Invalid;
   end case;
end record
  with Dynamic_Predicate =>
    (if Simplex_Hsm_State.Mode = Fault_Estop
     then Simplex_Hsm_State.Latch_Reason /= Fault_None)
    and then
    (if Simplex_Hsm_State.Mode = Recovery_Dwell
     then Simplex_Hsm_State.Dwell_Remaining <= Simplex_Hsm_State.Dwell_Target);
```

- **Discriminant Check (`discriminant_check`)**: Reading `State.Dwell_Remaining` without first proving
  `State.Mode = Recovery_Dwell` is statically rejected by `gnatprove`!
- **Whole-Record Variant Transitions**: Because `Mode` has a default (`:= Nominal`), an `in out` unconstrained
  `State : in out Simplex_Hsm_State` variable can switch variants cleanly on the stack via a whole-record aggregate
  assignment (`State := (Mode => Fault_Estop, Last_Plant_Ns => ..., Dwell_Target => ..., Latch_Reason => ...);`) with
  **zero heap allocation** and automatic `predicate_check` verification!
