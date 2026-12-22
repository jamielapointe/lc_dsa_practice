# SPARK Contracts (`Global`, `Contract_Cases`), Loop Invariants & `Ghost` Lemmas

Deductive specification, loop-cutting, and lemma-guidance patterns for **SPARK 2014 (`GNAT FSF 16: SPARK 25 + SPARK 26`)**
across `cvc5`, `z3`, and `altergo`
([SPARK UG Ch. 5 & Ch. 7](https://docs.adacore.com/spark2014-docs/html/ug/index.html),
[SPARK RM Ch. 5 & Ch. 6](https://docs.adacore.com/spark2014-docs/html/lrm/index.html)).

See companion shards: [ada2022_types_modes_and_aggregates.md](./ada2022_types_modes_and_aggregates.md),
[jorvik_mmio_and_standards_index.md](./jorvik_mmio_and_standards_index.md), and
[tdd_proof_protocol_and_rubric.md](./tdd_proof_protocol_and_rubric.md).

---

## 1. Bronze Flow Contracts (`Global`, `Depends`)

At the **Bronze** tier (`--mode=flow`), `gnatprove` verifies 100% initialization before read, absence of dead stores,
and exact dataflow coupling
([SPARK UG 5.2.4–5.2.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html#data-dependencies),
[RM 6.1.4–6.1.5](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#global-aspects)):

- **`Global => null`**: Certifies the subprogram reads or writes zero package-level state (pure re-entrant context handle
  pattern).
- **`Global => (Input => Config, In_Out => Latch, Output => Tx_Reg, Proof_In => Ghost_Log)`**: Partitioned access modes
  (`Proof_In` marks variables referenced solely inside contracts/assertions).
- **`Depends => (Safe_Out => (Cmd_In, Config, Latch), Latch =>+ Cmd_In)`**: Exact bipartite input-to-output dependency
  matrix (`Latch =>+ Cmd_In` is shorthand for `Latch => (Latch, Cmd_In)`).
  - **Control-Dependency Rule**: Even if an input only appears in an `if` condition (`if Joints_At_Rest then ...`)
    without being copied into an output, any output modified inside that branch **depends** on `Joints_At_Rest`!
  - Explicitly unused inputs map to `null => Unused_Param`.

---

## 2. Silver AoRTE & Gold Functional Contracts (`Pre`, `Post`, `Contract_Cases`)

### 2.1 Expression Functions in `.ads` Specifications

Declare pure specification predicates as `.ads` **expression functions**
([SPARK UG 5.5.14](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#expression-functions)).
`gnatprove` automatically unfolds `Fn'Result = <expr>` at every call site and inside `Pre`, `Post`, and
`Contract_Cases`—preventing opaque-callee proof failures without exposing `.adb` internals.

### 2.2 Partitioning Multi-Regime Safety Logic with `Contract_Cases`

Safety supervisors with distinct regimes (e.g., absorbing `Fault_Estop`, hard fault trip, soft CBF/watchdog fallback,
recovery dwell countdown, or nominal pass-through) should use **`Contract_Cases`**
([SPARK UG 5.2.3](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html#contract-cases),
[RM 6.1.3](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#contract-cases)):

```ada
procedure Evaluate_Ttc_Gate
  (State          : in out Brake_State;
   Distance_M     :        Valid_Distance_M;
   Closing_Mps    :        Valid_Speed_Mps;
   Min_Ttc_Sec    :        Positive_Seconds;
   Brake_Cmd_Mps2 :    out Decel_Command_Mps2)
   with Global            => null,
        Always_Terminates,
        Contract_Cases    =>
          --  Case 1: Absorbing E-Stop latch -> stay latched & apply max decel
          (State = State_Fault_Estop =>
             State = State_Fault_Estop
             and then Brake_Cmd_Mps2 = Decel_Command_Mps2'Last,

           --  Case 2: Active collision threat (multiply form avoids Closing_Mps = 0 div-by-zero!)
           State /= State_Fault_Estop
           and then Distance_M < Closing_Mps * Min_Ttc_Sec =>
             State = State_Emergency_Brake
             and then Brake_Cmd_Mps2 = Decel_Command_Mps2'Last,

           --  Case 3: Safe separation and non-faulted
           State /= State_Fault_Estop
           and then Distance_M >= Closing_Mps * Min_Ttc_Sec =>
             State = State_Nominal
             and then Brake_Cmd_Mps2 = 0.0);
```

`gnatprove` proves **two mandatory meta-VCs** across your `Contract_Cases` guards under `Pre`:

1. **Disjointness (`disjoint contract cases`)**: No input state can satisfy two case guards simultaneously. Always
   negate higher-priority guards (e.g., `State /= State_Fault_Estop and then ...`) in subsequent cases!
2. **Completeness (`complete contract cases`)**: Every input satisfying `Pre` matches at least one guard (`others =>`
   denotes the strict logical complement of all preceding guards).

---

## 3. Inductive Loop Verification (`Loop_Invariant`, `Loop_Variant`) & Termination

### 3.1 How Why3 Cuts Loops Inductively

Aside from tiny static `for` loops with no `Loop_Invariant` and trivial control flow
([SPARK UG 7.7.1](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_loop_invariants.html#automatic-unrolling-of-simple-for-loops)),
**`gnatprove` cuts loops at `pragma Loop_Invariant`**
([SPARK UG 7.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_loop_invariants.html)):

1. **Havoc**: Forget prior values of **every** variable modified anywhere in the loop body (including entire arrays!).
2. **Assume**: Only loop index bounds (`I in Arr'Range`), unmodified inputs, and `pragma Loop_Invariant (P)`.
3. **Prove Four Obligations**: Initialization ($P(1)$), Preservation ($P(I) \implies P(I+1)$), Loop AoRTE Safety, and
   Exit Sufficiency ($P(\text{Last}) \implies \text{Post}$).

### 3.2 Scaled Accumulator Bounds & Unvisited-Suffix Frame Conditions

Two omissions account for >80% of loop proof failures:

1. **Missing Scaled Upper Bound on Float/Int Accumulators**: Writing `pragma Loop_Invariant (Accum >= 0.0);` lets Why3
   pick `Accum = Float'Last` on iteration `I`, failing `float_overflow_check` on `Accum := @ + Term;`. Bound `Accum` by
   the completed iteration count:
   `0.0 <= Accum and then Accum <= Float (I - Dof_Index'First + 1) * Max_Joint_Watts`.
2. **Missing Suffix Frame Condition on In-Place Array Updates**: Because assigning `Torques (I) := ...` havocs the
   entire `Torques` array, assert that unvisited indices `K > I` still equal `Torques'Loop_Entry (K)`:

```ada
for I in Dof_Index loop
   if Torques (I) > Limit then
      Torques (I) := Limit;
   elsif Torques (I) < -Limit then
      Torques (I) := -Limit;
   end if;

   pragma Loop_Invariant
     ((for all K in Dof_Index'First .. I =>
         abs (Torques (K)) <= Limit
         and then (if abs (Torques'Loop_Entry (K)) <= Limit
                   then Torques (K) = Torques'Loop_Entry (K)))
      and then
      (for all K in Dof_Index =>
         (if K > I then Torques (K) = Torques'Loop_Entry (K))));
end loop;
```

### 3.3 `Loop_Variant` & `Always_Terminates`

- Every `while` loop requires `pragma Loop_Variant (Increases => Cursor);` or
  `pragma Loop_Variant (Decreases => Retries_Left);`
  ([SPARK UG 5.6.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/assertion_pragmas.html#loop-variants)).
- Annotate every safety procedure with `Always_Terminates`
  ([SPARK UG 5.2.10](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html#contracts-for-termination))
  so FSI control ticks can never hang hardware watchdogs.

---

## 4. `Ghost => Static`, `Type_Invariant` & Arithmetic / CBF Float-Hygiene Lemmas

### 4.1 Zero-Overhead Static Ghost Code (`0` Leaked `___ghost_` Symbols)

Mark proof-only model functions, predicates, and lemma procedures **`with Ghost => Static`** (`SPARK 26` multi-level
`Assertion_Level`;
[SPARK UG 5.5.15](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#ghost-code),
[RM 6.9](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#ghost-entities)):

- `gnatprove` proves strict non-interference (ghost entities never affect runtime state or control flow).
- The GNAT frontend erases `Ghost => Static` entities prior to codegen in **both** `-gnata` validation and release
  builds, leaving **zero machine instructions, zero RAM, and zero `_*___ghost_*` ELF/Mach-O symbols** (audited via `nm`
  by `spark-practice verify`).

### 4.2 `Type_Invariant` on `private` Encapsulated Containers

Attach `with Type_Invariant => ...` to `private` record types (e.g., Module 05's modular ring buffer proving
`Count <= Capacity and then Tail = Head + Slot_Index (Count mod Capacity)`;
[SPARK UG 5.4.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/type_contracts.html#type-invariants)).
`gnatprove` assumes the invariant on public entry and proves it at every public exit—never call a public invariant-gated
observer mid-mutation before all coupled fields are updated!

### 4.3 `SPARK.Lemmas` & IEEE-754 `binary64` CBF Float-Hygiene Lemmas

When SMT bit-vector float or non-linear integer VCs stall at `--level=2` / `--level=4`, **never** insert `pragma Assume`
or `pragma Annotate (..., False_Positive, ...)`:

1. **Standard `SPARKlib` Lemmas (`uses_sparklib = True`)**: Call `SPARK.Lemmas.Integer_Arithmetic`,
   `SPARK.Lemmas.Mod_Arithmetic`, or `SPARK.Lemmas.Long_Float_Arithmetic` (`Lemma_Mult_Is_Monotonic`,
   `Lemma_Add_Is_Monotonic`;
   [SPARK UG 5.11.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/spark_libraries.html#spark-lemma-library)).
2. **Self-Contained Ghost Float-Hygiene Lemmas (Module 13 Pattern)**: Author pure `Ghost => Static` lemma procedures
   with tight physical `Pre` envelopes (`Position in -10.0 .. 10.0`, `Dt in 1.0e-4 .. 0.05`,
   `Slack >= 1.0e-9`) and step-by-step `pragma Assert (...)` intermediate cuts (`By` / `So` decomposition) guiding
   `cvc5` and `z3` through IEEE-754 `binary64` (`Long_Float`, `-ffp-contract=off`) affine barrier monotonicity and
   clamped-projection bounds without external library bloat!
