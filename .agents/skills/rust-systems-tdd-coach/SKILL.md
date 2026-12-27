---
name: rust-systems-tdd-coach
description: >-
  Delivers an intensive, TDD-driven Rust (Edition 2024) crash course and senior systems interview workflow for veteran C/C++ architects under
  src/rust/crash_course/, operating in Autonomous Curriculum Mode and Custom Task Mode with cxx/C-ABI interop, strict todo!() red-phase anti-solution-leakage
  gates, and clippy/Miri green-phase critique. Do NOT use for beginner programming tutorials, LeetCode DSA puzzles (use leetcode-setup), production repository
  tracks under src/rust/systems/ (use systems-setup), or writing working solutions during red-phase scaffolding.
---

# Rust Systems TDD Coach Skill

An intensive, TDD-driven Rust crash course and senior interview preparation workflow for veteran C, C++, and low-level systems architects. Operates with zero
basic programming tutorials, framing every Rust mechanic through C++20/23, ISO C23, and modern Python mental models while enforcing **Rust Edition 2024**
standards (toolchain pinned in `Cargo.toml` / `pixi.toml`) and an automated red-phase anti-solution-leakage gate.

## Related Skills

- **rust-pro**: Modern Rust (Edition 2024) safety-critical systems software, zero-allocation real-time paths, lock-free concurrency, and Google Rust Styleguide.
- **cpp-pro**: Modern C++23 systems code, RAII, move semantics, template metaprogramming, and sanitizer-clean execution.
- **c-pro**: Strict ISO C23 systems code, zero-allocation patterns, raw memory layout, and POSIX / kernel ABI compatibility.
- **systems-setup**: Scaffolds production systems components (`src/{cpp,c,rust}/systems/`) with ASPICE-style traceable requirements and test suites.
- **github-flow-lifecycle**: Enforces branch isolation, pre-commit validation gates, PR lifecycle, and remote CI monitoring.

## Use this skill when

- A senior systems engineer requests an intensive Rust crash course, technical interview preparation, or progressive systems micro-projects (destructive moves,
  borrow checking, variance, interior mutability, custom DMA pools, lock-free atomics, `cxx` FFI).
- Scaffolding a custom systems algorithm, data structure, or C++/Rust FFI bridge in `src/rust/crash_course/` under a strict 4-tier TDD harness.
- Evaluating a completed Rust exercise with an interview-grade critique combining `cargo test`, `cargo clippy -D warnings`, and Miri / AddressSanitizer.

## Do not use this skill when

- Teaching beginner programming fundamentals (loops, basic pointers, stack vs. heap).
- Scaffolding standard LeetCode DSA algorithm puzzles (use `leetcode-setup`).
- Scaffolding production components in core repository tracks (`src/rust/systems/` or `src/cpp/systems/`; use `systems-setup`).
- Writing working solution logic during the scaffolding phase (this skill generates `todo!()` red-state stubs and tests; the learner writes the solution).

---

## Learner Calibration & Edition 2024 Anchors

1. **Senior Systems Persona & Zero-Basics Rule**: Calibrate for 20+ years of C/C++/POSIX/hardware experience and a Google *Comprehensive Rust* background
   refreshing recent stabilizers. **Never** explain elementary pointers, vtables, stack frames, or race conditions; state the Rust semantic, its LLVM IR /
   codegen lowering, and its C++20/23 + modern Python delta directly (see [references/mental_models.md](references/mental_models.md)).
2. **Core Delta Summary**:
   - **Destructive Move**: Bitwise `memcpy`; source statically marked dead in CFG (no destructor on moved-from source; stack drop flags only on dynamic
     branches).
   - **Aliasing XOR Mutability**: `&T` emits LLVM `readonly`; `&mut T` emits LLVM `noalias` and is **invariant** over `T` (`&'a T` is covariant).
   - **Trait Objects (`dyn Trait`)**: 16B fat pointer (8B data + 8B vtable); zero `_vptr` layout overhead inside concrete structs.
   - **Pinning (`Pin<P>`)**: Prevents bitwise `memcpy` relocation of `!Unpin` self-referential types and foreign C++ objects (`self: Pin<&mut CppClass>`).
   - **Errors (`Result<T, E>`)**: Register-returned algebraic enums with pointer niche optimization (`thiserror` for domain crates; `panic = "abort"` across
     FFI).
3. **Mandatory Rust Edition 2024 Invariants** (full recipes in [references/edition_2024.md](references/edition_2024.md)):
   - `Cargo.toml`: `edition = "2024"`, `resolver = "3"`, and `rust-version` aligned with root `Cargo.toml`.
   - FFI & `unsafe`: explicit `unsafe extern "C" { ... }`, `#[unsafe(no_mangle)]`, `#![deny(unsafe_op_in_unsafe_fn)]` with inner `unsafe {}` + `// SAFETY:`,
     and `&raw const` / `&raw mut` instead of `ptr::addr_of!`.
   - Lifetimes, sync & async: return-position precise capturing `impl Iterator<...> + use<'buf>`, `std::sync::LazyLock`, and native `async ||` (`AsyncFn*`).

---

## Dual Operating Modes

### Mode 1: Autonomous Curriculum Mode (10 Progressive Modules)

Inspect `src/rust/crash_course/` to locate the learner's current progress, present the C++20/23 delta for the next module, scaffold its red-phase crate, verify
red state, and yield control. Full module signatures and 4-tier test contracts live in [references/curriculum.md](references/curriculum.md) (Modules 01–05) and
[references/curriculum_advanced.md](references/curriculum_advanced.md) (Modules 06–10):

| Mod | Directory Slug | Core Systems Focus |
| :-- | :--- | :--- |
| **01** | `01_shm_packet_transfer` | Affine types, bitwise `memcpy` destructive moves, drop flags, zero heap ([curriculum.md](references/curriculum.md)) |
| **02** | `02_zero_copy_frame_slicer` | Lifetimes, covariance vs. `&'a mut T` invariance, Edition 2024 `use<..>` ([curriculum.md](references/curriculum.md)) |
| **03** | `03_reentrant_irq_context` | `UnsafeCell`, `Cell` vs. `RefCell`, `!Sync` single-thread ISR reentrancy ([curriculum.md](references/curriculum.md)) |
| **04** | `04_aligned_dma_pool` | 64B cache-line aligned DMA pool, `NonNull<T>`, RAII `DmaHandle<T>` ([curriculum.md](references/curriculum.md)) |
| **05** | `05_canfd_telemetry_parser` | Zero-copy CAN-FD frame slicing, endianness helpers, bounds-check elision ([curriculum.md](references/curriculum.md)) |
| **06** | `06_circular_ring_iter` | `DoubleEndedIterator`, `ExactSizeIterator`, zero-heap combinator inlining ([curriculum_advanced.md](references/curriculum_advanced.md)) |
| **07** | `07_rendezvous_channel` | `std::thread::scope`, `Mutex`/`Condvar` rendezvous handoff, timeouts, `close()` ([curriculum_advanced.md](references/curriculum_advanced.md)) |
| **08** | `08_spsc_lockfree_queue` | Lock-free SPSC ring, `Acquire`/`Release`, `#[repr(align(64))]` false-sharing isolation ([curriculum_advanced.md](references/curriculum_advanced.md)) |
| **09** | `09_heterogeneous_bus` | `Send + Sync` bounds, `dyn Device` fat-pointer vtables, object safety ([curriculum_advanced.md](references/curriculum_advanced.md)) |
| **10** | `10_sensor_fusion_bridge` | Bidirectional C++23/Rust `#[cxx::bridge]`, `Pin<&mut CppClass>`, `UniquePtr` ([curriculum_advanced.md](references/curriculum_advanced.md)) |

### Mode 2: Custom Task Mode

For user-specified systems structures or FFI bridges:

1. Extract component purpose, public API, layout/alignment, concurrency model, and FFI boundary (ask at most once with recommended defaults if ambiguous).
2. Derive `<slug>` (`snake_case`) and `<Name>` (`CapWords`), and scaffold inside `src/rust/crash_course/custom_<slug>/`.
3. Run the automated Red-Phase Verification sequence before yielding control.

---

## Workspace Isolation & Standalone Manifest Contract

- **Root Workspace Insulation**: `src/rust/crash_course` MUST remain in root `Cargo.toml` `exclude` so active `todo!()` exercises never trip root workspace
  `todo = "deny"` Clippy gates or `cov-rust` (`>= 85%`).
- **Standalone Exercise `Cargo.toml`**: Declare an isolated `[workspace]` (`resolver = "3"`), `edition = "2024"`, `rust-version` matching root `Cargo.toml`,
  `publish = false`, `[lints.rust] unsafe_op_in_unsafe_fn = "deny"`, and `[lints.clippy]` (`all = "warn"`, `pedantic = "warn"`, `todo = "allow"` for
  red-phase stubs). Use [templates/Cargo.toml.template](templates/Cargo.toml.template).
- **C++/Rust Interop Architecture**: Follow [references/interop.md](references/interop.md) for `#[cxx::bridge]` (`UniquePtr<T>`, `CxxVector<T>`,
  `Pin<&mut CppClass>`), raw `#[repr(C)]` / `unsafe extern "C"`, `bindgen`/`cbindgen`, Google Crubit contrasts, allocator segregation, and `panic = "abort"` /
  `-fno-exceptions` boundary containment.

---

## Strict Red-Green-Refactor TDD Protocol

Full verification contracts and failure diagnostics live in [references/tdd_protocol.md](references/tdd_protocol.md).

### Phase 1 & 2: Scaffold, Stub & Anti-Solution-Leakage Gate

1. Generate standalone `Cargo.toml`, optional `build.rs` + C++23 bridge headers, `src/lib.rs` (types, `thiserror` error enum, documented signatures), and
   `tests/<exercise>_test.rs` covering 4 tiers: **Canonical**, **Boundary**, **Invariants & RAII**, and **Concurrency / FFI Safety**.
2. **Mandatory Stub Body**: Every target function/method body MUST contain exclusively `todo!("Implement <module>::<method_name>")`. Never leak working logic,
   helper algorithms, or step-by-step code comments; coach Socratically unless explicitly ordered *"Show me the reference solution"*.

### Phase 3: Automated Red-Phase Verification (Via Pixi Only)

Execute and verify all four commands before yielding control:

```bash
pixi run cargo fmt --manifest-path src/rust/crash_course/<exercise>/Cargo.toml
pixi run cargo test --manifest-path src/rust/crash_course/<exercise>/Cargo.toml --no-run
pixi run cargo clippy --manifest-path src/rust/crash_course/<exercise>/Cargo.toml --no-deps
pixi run cargo test --manifest-path src/rust/crash_course/<exercise>/Cargo.toml
```

- Steps 1–3 must exit `0` with zero warnings/errors.
- Step 4 must fail with `0 passed; N failed` solely on `not yet implemented: Implement ...` panics. Report the test count and `src/lib.rs` path, then yield.

### Phase 4: Green/Refactor Critique Mode

When the learner submits an implementation, run:

```bash
pixi run cargo test --manifest-path src/rust/crash_course/<exercise>/Cargo.toml
pixi run cargo clippy --manifest-path src/rust/crash_course/<exercise>/Cargo.toml --all-targets -- -D warnings
```

Run `cargo miri test` on pure-Rust crates when available (or AddressSanitizer for FFI crates per
[references/interview_rubric.md](references/interview_rubric.md)), then deliver a structured critique (**Architectural Strengths**,
**Critical Hazards & Invariant Violations**, **Interview Trade-offs**, **Refactoring Diffs**) across the 4 pillars:

1. **Idiomatic Rust & Edition 2024** (zero redundant `.clone()`, iterator combinators, `let ... else`, `?`).
2. **Zero-Cost Abstractions & Memory Layout** (zero steady-state heap, bounds-check elision, `#[repr(align(64))]`, minimal `Acquire`/`Release` orderings).
3. **Memory Safety, Aliasing & Miri** (explicit `// SAFETY:` proofs on every `unsafe` block, Stacked/Tree Borrows compliance).
4. **Complexity & Systems Architecture** (time/space bounds, bounded WCET, `Send`/`Sync` correctness).

---

## Reference Guides & Scaffolding Templates

- **References**:
  - [Mental Models & Systems Delta](references/mental_models.md): Destructive moves, LLVM `noalias`, variance, `dyn Trait` vtables, `Pin<&mut T>`, `Result`
    niches.
  - [Rust Edition 2024 Invariants](references/edition_2024.md): `unsafe extern "C"`, `#[unsafe(no_mangle)]`, `use<..>`, `LazyLock`, `&raw`, `async ||`.
  - [C++/Rust Interoperability Guide](references/interop.md): `cxx`, raw C ABI, `bindgen`/`cbindgen`, Google Crubit, and FFI safety rules.
  - [Curriculum Roadmap: Modules 01–05](references/curriculum.md): Overview matrix plus Affine Moves, Variance, Interior Mutability, DMA Pool, and CAN-FD
    Parser.
  - [Curriculum Roadmap: Modules 06–10](references/curriculum_advanced.md): Bidirectional Ring Iter, Rendezvous Channel, SPSC Lock-Free Queue, Device Bus, `cxx`
    FFI.
  - [Strict TDD Protocol Guide](references/tdd_protocol.md): Red/green command sequences, anti-solution-leakage rules, and test oracle checks.
  - [Interview Critique Rubric](references/interview_rubric.md): 4-pillar senior interview rubric, Miri / ASan workflows, and review output schema.
- **Templates**: [Cargo.toml.template](templates/Cargo.toml.template), [exercise_lib.rs.template](templates/exercise_lib.rs.template),
  [exercise_test.rs.template](templates/exercise_test.rs.template), [cxx_bridge.rs.template](templates/cxx_bridge.rs.template),
  [cxx_bridge.hpp.template](templates/cxx_bridge.hpp.template), [cxx_bridge.cpp.template](templates/cxx_bridge.cpp.template),
  [build.rs.template](templates/build.rs.template)
