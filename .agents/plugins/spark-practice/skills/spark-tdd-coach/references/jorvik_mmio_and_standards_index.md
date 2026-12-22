# `Jorvik` Protected Concurrency, 5-Property Volatile MMIO & Standards Index

Real-time concurrency, bit-exact hardware register modeling, and authoritative AdaCore SPARK / port-80 ACAA Ada 2022
specification URLs under **GNAT FSF 16 (`SPARK 25 + SPARK 26`)**.

See companion shards: [ada2022_types_modes_and_aggregates.md](./ada2022_types_modes_and_aggregates.md),
[spark_contracts_loops_and_ghost.md](./spark_contracts_loops_and_ghost.md), and
[c23_spark_abi_and_ingress.md](./c23_spark_abi_and_ingress.md).

---

## 1. Deterministic Real-Time Concurrency (`pragma Profile (Jorvik)`)

In C23/C++23 real-time robotics (`pthread_mutex_t` / `std::mutex`), lock-ordering deadlocks, forgotten locks, and
unbounded priority inversion rely on manual review and runtime TSan sampling. Under Ada 2022's **`Jorvik`** profile
([SPARK UG 5.10](https://docs.adacore.com/spark2014-docs/html/ug/en/source/concurrency.html),
[RM 9](https://docs.adacore.com/spark2014-docs/html/lrm/tasks-and-synchronization.html),
[ACAA LRM D.13](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-D-13.html)):

```ada
pragma Ada_2022;
pragma Profile (Jorvik);
pragma Partition_Elaboration_Policy (Sequential);
pragma Restrictions (No_Implicit_Heap_Allocations);
```

> [!IMPORTANT]
> Unlike `Ravenscar`, standard `Jorvik` (`LRM D.13(6.2/5)`) relaxes `No_Implicit_Heap_Allocations` to allow bounded
> queues/multi-entries. Always re-assert `pragma Restrictions (No_Implicit_Heap_Allocations);` in `gnat_practice.adc`!

All inter-task shared state resides inside ceiling-priority **`protected`** objects (`with Priority => Ceiling`).
`gnatprove` proves **statically at compile time**:

1. **Zero Data Races**: No unsynchronized package global variable is shared across tasks.
2. **Zero Deadlocks**: Immediate Ceiling Priority Locking forbids cyclic lock acquisition and blocking inside protected
   actions.
3. **Bounded Priority Inversion**: No caller with active priority exceeding a `protected` object's static `Priority`
   ceiling may invoke its operations.

---

## 2. Bit-Exact Record Layout, `Full_Access_Only` & SPARK's 5 Volatile Properties

C's single `volatile uint32_t*` qualifier conflates asynchronous status inputs with destructive clear-on-read FIFOs and
strobe command outputs. SPARK separates physical bit layout
([SPARK RM 13.5](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#record-layout),
[ACAA LRM C.6](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-C-6.html)) from external hardware causality using
**five Boolean volatile properties** forming **exactly nine legal combinations**
([SPARK UG 5.3.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/package_contracts.html#interfaces-to-the-physical-world),
[RM 7.1.2–7.1.3](https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#external-state-variables-and-types)):

| SPARK Volatile Property | Hardware / Peripheral Register Semantics | `gnatprove` Flow & Proof Consequence |
| :--- | :--- | :--- |
| `Async_Writers => True` | Hardware/DMA updates bits asynchronously between CPU reads (e.g., PL011 `UARTFR` / brake status). | Two consecutive reads may differ; forbidden to assume `Reg = Reg` across reads! |
| `Async_Readers => True` | Hardware/DMA observes values written by CPU asynchronously (e.g., actuator enable / TX data). | Writes are externally observable outputs; never flagged as dead stores at exit. |
| `Effective_Reads => True` | Reading mutates hardware state (e.g., RX/fault FIFO pop; requires `Async_Writers => True`). | Must be read into a local variable via an assignment statement; forbidden in pure expressions; `Global => (In_Out => Reg)`! |
| `Effective_Writes => True` | Every write triggers a distinct hardware action (e.g., watchdog pet strobe / TX push; requires `Async_Readers => True`). | Consecutive writes (`Reg := A; Reg := B;`) are both preserved and never flagged as dead stores! |
| `No_Caching => True` | Glitch / fault-injection hardening (`Async_* => False`, `Effective_* => False` — 9th legal combo). | Proved as normal deterministic state while forcing GNAT not to cache values in CPU registers across double-checks. |

> [!WARNING]
> Bare `with Volatile;` defaults all four external I/O properties (`Async_Readers`, `Async_Writers`, `Effective_Reads`,
> `Effective_Writes`) to `True`! Always specify one of the **9 legal combinations** explicitly and pair MMIO registers
> with Ada 2022 **`Full_Access_Only`** (`LRM C.6(6.5/5)`) to guarantee single-instruction 32-bit bus transfers:

```ada
type UInt29 is mod 2**29 with Size => 29;

type Brake_Hw_Status_Reg is record
   Ready         : Boolean;
   Overtemp_Trip : Boolean;
   Watchdog_Trip : Boolean;
   Reserved      : UInt29;
end record
   with Size        => 32,
        Object_Size => 32,
        Alignment   => 4,
        Bit_Order   => System.Low_Order_First;

for Brake_Hw_Status_Reg use record
   Ready         at 0 range 0 .. 0;
   Overtemp_Trip at 0 range 1 .. 1;
   Watchdog_Trip at 0 range 2 .. 2;
   Reserved      at 0 range 3 .. 31;
end record;

Hw_Brake_Status : Brake_Hw_Status_Reg
   with Volatile,
        Full_Access_Only,
        Async_Writers    => True,
        Async_Readers    => False,
        Effective_Reads  => False,
        Effective_Writes => False;
```

- **Snapshot Once Per Tick**: Always copy an `Async_Writers => True` register into a local non-volatile variable first
  (`Snap := Hw_Brake_Status;`), then inspect `Snap.Ready` and `Snap.Overtemp_Trip`. Reading `Hw_Brake_Status` twice
  inside `if Hw_Brake_Status.Ready and then not Hw_Brake_Status.Overtemp_Trip` is illegal in SPARK and risks torn hardware
  state!
- **Conditional MMIO Command Writes**: If a procedure writes to an `Async_Readers => True` register only on some paths,
  model that register as **`In_Out`** (never `Output`) in `Global` and `Depends`.

---

## 3. Canonical AdaCore SPARK & Port-80 ACAA Ada 2022 Reference Index

Consult these authoritative specifications when diagnosing `gnatprove` VCs or language legality under the **GNAT FSF 16
(`SPARK 25 + SPARK 26`)** cutoff (post-FSF-16 `SPARK 27 / 28.0w` syntax is excluded):

### 3.1 ACAA ISO/IEC 8652:2023 Ada 2022 + 2025 Amd. 1 (`http://` Port 80 Only)

- [Ada 2022 + 2025 Amendment 1 Hub](http://www.ada-auth.org/standards/ada22_w_amd1.html)
- [Consolidated LRM Table of Contents](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html) (`RM-<clause>.html`)
- [Consolidated AARM Table of Contents](http://www.ada-auth.org/standards/22aarm_w_amd1/html/AA-TOC.html) (`AA-<clause>.html`)
- [Language-Defined Aspects (`RM-K-1`)](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-K-1.html) |
  [Attributes (`RM-K-2`)](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-K-2.html) |
  [Pragmas (`RM-L`)](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-L.html)
- **Strict Port-80 & Anti-Crawler Guardrail**: `www.ada-auth.org` serves plain HTTP on port `80` only (port `443` TLS is
  closed and times out; **never** auto-upgrade ACAA URLs to `https://`). Skip ~900 KB `RM-0-4.html` / `AA-0-4.html`
  master indexes and never follow `class="Honey"` anti-crawler trap links.

### 3.2 AdaCore SPARK 2014 User's Guide (`spark2014-docs/html/ug`)

- [SPARK 2014 User's Guide Root](https://docs.adacore.com/spark2014-docs/html/ug/index.html)
- [4.1. Mixing SPARK Code and Ada Code (`SPARK_Mode` Monotonicity)](https://docs.adacore.com/spark2014-docs/html/ug/en/spark_mode.html#mixing-spark-code-and-ada-code)
- [5.1.3. Data Validity (`'Valid`, `'Valid_Scalars`) & 5.1.6. Absence of Interferences](https://docs.adacore.com/spark2014-docs/html/ug/en/source/language_restrictions.html#data-validity)
- [5.2. Subprogram Contracts (`Pre`, `Post`, `Contract_Cases`, `Global`, `Depends`, `Always_Terminates`)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html)
- [5.3.4. Interfaces to the Physical World (5 Volatile Properties)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/package_contracts.html#interfaces-to-the-physical-world)
- [5.4. Type Contracts (Scalar Ranges, `Dynamic_Predicate`, `Type_Invariant`)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/type_contracts.html)
- [5.5. Specification Features (`Potentially_Invalid`, `'Loop_Entry`, `'Old`, Delta Aggregates, `declare`, `Ghost`)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html)
- [5.10. Concurrency (`Ravenscar` & Ada 2022 `Jorvik` Profile)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/concurrency.html)
- [5.11.7. SPARK Lemma Library (`SPARKlib`)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/spark_libraries.html#spark-lemma-library)
- [7.4.7. Writing Contracts on Imported Subprograms](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_subprogram_contracts.html#writing-contracts-on-imported-subprograms)
- [7.7. How to Write Loop Invariants (The Four Properties)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_loop_invariants.html)
- [8.1. Software Assurance Levels (Stone `8.1.2` .. Gold `8.1.5`)](https://docs.adacore.com/spark2014-docs/html/ug/en/usage_scenarios.html#software-assurance-with-spark)
- [Appendix A. `gnatprove` CLI & Appendix I. Floating-Point Semantics](https://docs.adacore.com/spark2014-docs/html/ug/en/appendix/command_line_invocation.html)

### 3.3 AdaCore SPARK 2014 Reference Manual (`spark2014-docs/html/lrm`)

- [SPARK 2014 Reference Manual Root](https://docs.adacore.com/spark2014-docs/html/lrm/index.html)
- [4.3.3–4.3.5. Array, Delta & Container Aggregates; 4.4. `declare` Expressions](https://docs.adacore.com/spark2014-docs/html/lrm/names-and-expressions.html#delta-aggregates)
- [5.2. Target-Name `@` Assignments; 5.5.3. Loop Invariants & Variants](https://docs.adacore.com/spark2014-docs/html/lrm/statements.html#assignment-statements)
- [6.1. Subprogram Contracts; 6.4.2. Anti-Aliasing; 6.9. Ghost Entities](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html)
- [7.1.2–7.1.3. External State & 5 Volatile Properties](https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#external-state-variables-and-types)
- [13.5. Record Layout; 13.9.1. Data Validity (`Potentially_Invalid`)](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity)
- [14.20. Annex B (`Convention => C`); 14.21.2. Annex C.6 (`Full_Access_Only`); 14.22. Annex D (`Jorvik`)](https://docs.adacore.com/spark2014-docs/html/lrm/the-standard-library.html#interface-to-other-languages-annex-b)
