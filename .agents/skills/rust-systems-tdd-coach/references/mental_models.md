# Mental Models & Systems Delta Guide (C++20/23, ISO C23 & Python 3.15)

An architectural guide for senior systems architects, kernel engineers, and C/C++ veterans transitioning to modern Rust. This document bypasses introductory
programming concepts and maps Rust's memory management, type system, vtables, pinning, and error handling directly to C++20/23, ISO C23, Python 3.15 internals,
LLVM IR, and hardware execution models. For Rust 1.100+ and Edition 2024 syntactic/compiler invariants, see [edition_2024.md](edition_2024.md).

---

## 1. High-Level Systems Comparison Matrix

| Mechanic | Rust 1.100+ & Edition 2024 | C++20/23 Mental Model | Python 3.15 Mental Model | Low-Level Systems & Hardware Reality |
| :--- | :--- | :--- | :--- | :--- |
| **Move Semantics** | Bitwise `memcpy` destructive move. Source statically dead in compiler CFG. | Non-destructive `std::move`. Source left in valid-but-unspecified state; destructor `~T()` still runs. | Name rebinding (`y = x`). Increments `ob_refcnt`. No byte moving. | Register copy or stack `memcpy(sizeof(T))`. Caller skips destructor invocation for source binding. |
| **Aliasing & Borrows** | Compile-time aliasing XOR mutability: `(&mut T)` XOR `(&T, &T, ...)`. | Unrestricted pointer aliasing. Requires manual `__restrict__` qualifiers. | Pervasive reference aliasing. All mutable bindings alias identical heap `PyObject`. | `&T` emits LLVM `readonly`. `&mut T` emits LLVM `noalias`, allowing CPU register caching across calls. |
| **Lifetimes & Regions** | Generic region parameters in compiler CFG. Erased before code generation. | Unchecked reference lifetimes. Dangling references produce undefined behavior. | Dynamic garbage collection (reference counting + cyclic garbage collector). | Zero runtime overhead, zero memory footprint. Statically validated scope lifetimes. |
| **Dynamic Dispatch** | Trait object (`&dyn Trait`, `Box<dyn Trait>`). Fat pointer (16 bytes). | Virtual table dispatch. Fat object (`_vptr` stored inside object instance). | Dynamic method resolution on `PyTypeObject` via dictionary/MRO lookup. | Trait object contains 8B data ptr + 8B vtable ptr. Object payload has zero layout overhead. |
| **Address Invariance** | `Pin<P>` wrapping pointer to address-sensitive or `!Unpin` type. | Address identity via `this`. Types disable moves via `= delete` on move constructor. | Immutable object memory address (`id(obj)` invariant throughout lifetime). | Guarantees pointee memory will not be relocated via `memcpy` or reclaimed before drop. |
| **Error Handling** | Algebraic enum `Result<T, E>` with `?` propagation. Zero heap allocation. | `std::expected<T, E>` in C++23. Legacy code relies on Itanium C++ ABI exceptions. | Runtime exceptions (`try...except`). Stack frame allocation and traceback unwinding. | Discriminant niche optimization allows register returns without heap overhead or DWARF tables. |

---

## 2. Destructive Moves vs. C++ Move Semantics vs. Python Rebinding

### 2.1 Mechanics of Destructive Moves

In C++20/23, moving an object is non-destructive: `std::move(src)` is an explicit cast to an rvalue reference `T&&`, invoking a user-defined or
compiler-generated move constructor `T(T&&)`. The moved-from object remains alive in the current scope, and its destructor `~T()` is guaranteed to execute when
exiting the scope. Consequently, C++ class authors must defensively leave the moved-from instance in a "valid but unspecified" state (e.g. setting internal
pointers to `nullptr`).

```text
C++20/23 Move Construction:
[Source Object (ptr=0xDEAD)] ----(Move Constructor)----> [Dest Object (ptr=0xDEAD)]
      |                                                        |
      +--> Sets source ptr = nullptr                           +--> ~T() executes at scope exit
      +--> ~T() STILL RUNS at scope exit! (checks if nullptr)

Rust Destructive Move (Bitwise memcpy):
[Source Binding (ptr=0xDEAD)] ---(Bitwise memcpy of T)---> [Dest Binding (ptr=0xDEAD)]
      |
      +--> Statically marked DEAD in compiler CFG.
      +--> NO Drop runs for source binding!
      +--> Only Dest Binding runs Drop at scope exit.
```

In Rust 1.100+, moves are **destructive by default**:

1. **Bitwise Bit Copy**: The compiler emits a bitwise copy (`memcpy` of `size_of::<T>()` bytes) from the source memory slot to the destination memory slot.
2. **Static Invalidation**: The borrow checker statically marks the source identifier as uninitialized/dead in the control-flow graph (CFG). Any subsequent
   access to the source produces compile error `E0382: use of moved value`.
3. **Drop Elimination**: Because the source is statically dead, the compiler omits the drop glue for the source variable entirely. `Drop::drop` runs exactly
   once—when the new owner goes out of scope.
4. **No Custom Move Constructors**: Rust does not support custom move constructors or move assignment operators. Custom cleanup logic is strictly confined to
   the `Drop` trait.

### 2.2 Stack Drop Flags & Conditional Moves

When an ownership transfer occurs inside a dynamic branch (e.g. an `if` condition), the compiler cannot determine at compile time whether the source variable
was moved:

```rust
pub fn process_packet(condition: bool, packet: HardwarePacket) {
    if condition {
        consume_packet(packet); // Destructive move occurs here conditionally
    }
    // Did packet get dropped?
}
```

In this scenario, the Rust compiler allocates a hidden 1-byte **drop flag** on the local stack frame:

- The drop flag is initialized to `1` (active).
- Upon taking the conditional branch that executes `consume_packet(packet)`, the compiler inserts code to set the drop flag to `0`.
- At function epilogue, the compiler generates **drop glue** that inspects the drop flag: if the flag is still `1`, `Drop::drop(&mut packet)` is invoked; if
  `0`, drop execution is skipped.
- When moves are unconditional, drop flags are fully optimized away by LLVM dead-code elimination.

### 2.3 Contrast with Python Rebinding

Python does not feature moves. An assignment `y = x` merely binds a second name in the local namespace dictionary to the identical heap-allocated `PyObject*`,
incrementing its reference counter `ob_refcnt`. Destruction occurs unpredictably when `ob_refcnt` drops to zero or during cyclic garbage collection sweeps.

---

## 3. Borrow Checker, Lifetimes & Variance

### 3.1 Aliasing XOR Mutability (LLVM `noalias` Optimization)

Rust enforces the core systems invariant: **Aliasing XOR Mutability**. At any point in execution, a resource may have either:

- Any number of shared references (`&T`), OR
- Exactly one exclusive reference (`&mut T`).

This is not merely a memory safety guarantee—it is an aggressive optimization contract for the compiler backend:

- In C/C++, the compiler must conservatively assume that two pointers `int* a` and `int* b` may alias the same memory address, preventing register caching of
  `*a` across writes to `*b` unless annotated with `__restrict__`.
- In Rust, `&mut T` is lowered directly to LLVM IR with the `noalias` parameter attribute. This guarantees to LLVM that no other pointer within the function
  scope accesses the same memory, permitting aggressive loop vectorization, dead-store elimination, and register-allocated caching.
- `&T` references are decorated with LLVM `readonly` (and `noalias` when dereferenced without interior mutability), allowing the CPU memory controller to
  exploit read-only cache lines.

### 3.2 Lifetimes as Control-Flow Regions

Lifetimes are not runtime timestamps; they are compile-time generic region labels in the compiler's intermediate representation. The compiler constructs a
directed graph of borrow constraints and solves them via Non-Lexical Lifetimes (NLL). Once validated, lifetime annotations are completely erased: they occupy
zero bytes in binary memory and produce zero runtime instructions.

### 3.3 Formal Variance Rules

Variance describes how the subtyping relationship between lifetimes translates to compound types. In Rust, lifetime subtyping states that `'a: 'b` ("`'a`
outlives `'b`") implies `'a` is a subtype of `'b` (a reference valid for longer can be safely substituted where a shorter reference is expected).

```text
Lifetime Subtyping Hierarchy:
If 'a: 'b ('a outlives 'b):
  - &'a T       is COVARIANT over 'a and T       (&'a T can be passed where &'b T is required)
  - &'a mut T   is COVARIANT over 'a, but INVARIANT over T
  - fn(T) -> U  is CONTRAVARIANT over T, and COVARIANT over U
```

| Type Constructor | Variance over `'a` | Variance over `T` | Systems Consequence |
| :--- | :--- | :--- | :--- |
| `&'a T` | Covariant | Covariant | Subtype lifetimes can be freely shortened. A long-lived read-only buffer can satisfy a shorter consumer scope. |
| `&'a mut T` | Covariant | **Invariant** | **CRITICAL**: If `&mut T` were covariant over `T`, you could write a short-lived reference into a long-lived storage location, causing a use-after-free! |
| `fn(T) -> R` | Contravariant over `T` | Covariant over `R` | A function accepting general arguments can replace a function accepting specific arguments. |
| `UnsafeCell<T>` | N/A | **Invariant** | Interior mutability primitives disable compiler variance optimizations to prevent aliasing violations. |
| `*const T` | N/A | Covariant | Raw pointers mirror reference covariance without borrow checker validation. |
| `*mut T` | N/A | **Invariant** | Raw mutable pointers cannot be substituted covariantly because they permit arbitrary writes. |

#### Why `&mut T` Must Be Invariant Over `T`

Consider the systems disaster that would occur if `&mut T` were covariant over `T`:

```rust
// Hypothetical unsound Rust if &mut T were covariant:
fn overwrite_ref<'a>(target: &mut &'a str, temporary: &'a str) {
    *target = temporary;
}

fn trigger_use_after_free() {
    let mut static_str: &'static str = "immortal";
    {
        let local_string = String::from("ephemeral");
        // If &mut &'a str were covariant over &str, &'static str could be narrowed to &'local str:
        // overwrite_ref(&mut static_str, &local_string);
    }
    // static_str now points to reclaimed stack memory!
}
```

Because `&mut T` is invariant over `T`, Rust strictly forbids lifetime coercion of the underlying referent type `T`, preventing dangling pointers at compile
time.

---

## 4. Trait Objects (`dyn Trait`) vs. C++ Virtual Dispatch

### 4.1 Fat Pointer Memory Representation

In C++, dynamic dispatch relies on **fat objects**: every class instance with virtual functions embeds a virtual table pointer (`_vptr`, 8 bytes on 64-bit
architectures) at offset 0 of its struct layout.

In Rust, dynamic dispatch relies on **fat pointers** (`&dyn Trait` or `Box<dyn Trait>`):

- The struct itself remains a thin, zero-overhead layout containing only its data fields (zero extra bytes for vtables).
- The pointer to the trait object is 16 bytes: an 8-byte data pointer and an 8-byte vtable pointer.

```text
Rust Trait Object Fat Pointer (&dyn Device):
+------------------------------------+------------------------------------+
| Data Pointer (*const DeviceStruct) | Vtable Pointer (*const DeviceVtbl) |
| (8 bytes)                          | (8 bytes)                          |
+------------------------------------+------------------------------------+
                                                        |
                                                        v
                                      +-----------------------------------+
                                      | Drop glue function pointer        | (8 bytes)
                                      | Size of concrete struct (usize)   | (8 bytes)
                                      | Alignment of struct (usize)       | (8 bytes)
                                      | Method 1 function pointer         | (8 bytes)
                                      | Method 2 function pointer         | (8 bytes)
                                      +-----------------------------------+

C++ Virtual Class Instance:
+------------------------------------+
| _vptr -> *const CppVtbl (8 bytes)  |  <-- Stored INSIDE every object instance!
+------------------------------------+
| Member Field 1                     |
| Member Field 2                     |
+------------------------------------+
```

### 4.2 Static vs. Dynamic Dispatch Trade-offs

1. **Static Dispatch (Monomorphization)**:
   - Written as `fn process<T: Device>(dev: &T)` or `fn process(dev: &impl Device)`.
   - Exactly matches C++ templates: the compiler generates specialized machine code for each concrete type.
   - Enables aggressive compiler inlining, loop unrolling, and bounds-check elimination at the cost of binary size.
2. **Dynamic Dispatch (`dyn Trait`)**:
   - Written as `fn process(dev: &dyn Device)`.
   - Exactly one copy of the function is generated in machine code.
   - Incurs an indirect call through the vtable pointer (`call *%rax`), preventing inlining across the boundary.

### 4.3 Object Safety Rules

A trait can be instantiated as a trait object (`dyn Trait`) only if it is **object-safe**:

- All associated functions must have a `self` receiver (`&self`, `&mut self`, `self: Box<Self>`, etc.). Associated constructor functions like
  `fn new() -> Self` make a trait non-object-safe.
- Methods must not return `Self` by value, because the compiler cannot determine the concrete return size when calling through a dynamic vtable.
- Methods must not have generic type parameters, as that would require an infinite number of vtable entries for every possible instantiation.

---

## 5. `Pin<&mut T>` for Address-Sensitive Types

### 5.1 The Memory Relocation Problem

Because Rust moves are bitwise `memcpy` operations, moving a struct shifts its physical memory address. This poses a fatal hazard for:

1. **Self-Referential Structs**: Structs that store pointers pointing to their own fields (such as generated state machines in async futures). A bitwise
   `memcpy` moves the struct to a new address while the internal pointer still targets the old address.
2. **C++ Classes across FFI**: C++ objects maintain address identity (`this`). If a C++ class registers itself in a callback table or maintains internal
   cross-pointers, moving the Rust wrapper via `memcpy` corrupts the C++ instance.

```text
Before Move:
[ Address 0x1000: Struct A ]
  |-- field: [ 42 ]
  +-- self_ptr: 0x1000 ----+
         ^                 |
         +-----------------+

After Bitwise memcpy Move to Address 0x2000 (WITHOUT PINNING):
[ Address 0x2000: Struct A' ]
  |-- field: [ 42 ]
  +-- self_ptr: 0x1000 ----> [ Address 0x1000: INVALID / RECLAIMED STACK ] (DANGLING POINTER!)
```

### 5.2 The Pinning Invariant

`Pin<P>` is a wrapper around a pointer type `P` (such as `&mut T` or `Box<T>`) that enforces an invariant:
**The pointee `T` will never be moved to a new memory address, nor will its storage be deallocated or repurposed, until `Drop::drop` has completed.**

- **The `Unpin` Marker Trait**: Types that do not care about address stability automatically implement the compiler auto trait `Unpin` (almost all standard
  types: primitives, `Vec`, `String`). A `Pin<&mut T>` where `T: Unpin` can be freely dereferenced to `&mut T` via `Pin::get_mut`.
- **`!Unpin` Types**: Address-sensitive types explicitly opt out of `Unpin` using `PhantomPinned`. For `!Unpin` types, safe Rust code cannot obtain an `&mut T`
  without calling `unsafe Pin::get_unchecked_mut`, demanding an explicit `// SAFETY:` proof that the object will not be moved out of its pinned location.
- **Application in `cxx` Interoperability**: Non-trivially relocatable C++ classes are represented in Rust as `!Unpin`. Mutating methods across the FFI bridge
  strictly take `self: Pin<&mut CppClass>`, preventing Rust code from executing `std::mem::swap` on foreign C++ class instances.

---

## 6. Error Handling Architecture

### 6.1 `Result<T, E>` & Niche Optimization

In systems programming, exceptions (Itanium C++ ABI) are banned due to non-deterministic latency spikes during stack unwinding and substantial binary bloat from
DWARF unwind tables.

Rust utilizes algebraic enums `Result<T, E>` returned directly through CPU registers. Rust's compiler applies **discriminant niche optimizations**:

- An enum discriminant normally requires an integer tag byte.
- However, for types with invalid bit patterns (niches)—such as references `&T`, `NonNull<T>`, or `core::num::NonZeroU64` that cannot be zero (0x0)—the
  compiler reuses the zero bit pattern to represent the `Err` variant.
- `Result<&T, ()>` occupies exactly 8 bytes (the size of a single pointer). Zero runtime space overhead.

### 6.2 Error Propagation (`?` Operator)

The `?` operator is syntactic sugar for an explicit early return:

```rust
let frame = socket.read_frame()?;
```

This mirrors C++23 `std::expected<T, E>`, providing seamless conversion via `From` and zero-cost register branching.

### 6.3 Domain vs. Application Errors (`thiserror` vs. `anyhow`)

1. **Domain / Library Errors (`thiserror`)**: Strongly-typed, zero-allocation enums used in low-level drivers, protocols, and library crates:

   ```rust
   #[derive(Debug, thiserror::Error)]
   pub enum DmaError {
       #[error("DMA allocation failed: requested {requested_bytes}B, available {available_bytes}B")]
       OutOfMemory { requested_bytes: usize, available_bytes: usize },
       #[error("Hardware buffer misalignment at physical address {0:#x}")]
       UnalignedAddress(usize),
   }
   ```

2. **Application / Orchestration Errors (`anyhow`)**: Dynamically boxed error container (`anyhow::Error`) used strictly at high-level CLI or test-runner
   boundaries.

---

See [Rust 1.100+ & Edition 2024 Compiler Invariants](edition_2024.md) for `unsafe extern "C"`, `#[unsafe(no_mangle)]`, `#![deny(unsafe_op_in_unsafe_fn)]`,
`use<..>`, `LazyLock`, `&raw const` / `&raw mut`, and native `async ||` closures.
