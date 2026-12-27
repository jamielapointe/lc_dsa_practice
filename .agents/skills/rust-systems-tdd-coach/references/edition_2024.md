# Rust Edition 2024 Compiler Invariants

Companion reference to [mental_models.md](mental_models.md). To maintain strict alignment with this repository's pinned Rust toolchain (`Cargo.toml`,
`edition = "2024"`, `resolver = "3"`), all scaffolded and reviewed code must adhere to the syntactic and semantic invariants below.

---

## 1. `unsafe extern "C"` Blocks

In Edition 2024, declaring foreign function interfaces requires explicit `unsafe` qualification on the extern block:

```rust
// CORRECT (Edition 2024):
unsafe extern "C" {
    pub fn mmap(
        addr: *mut libc::c_void,
        len: libc::size_t,
        prot: libc::c_int,
        flags: libc::c_int,
        fd: libc::c_int,
        offset: libc::off_t,
    ) -> *mut libc::c_void;

    pub fn munmap(addr: *mut libc::c_void, len: libc::size_t) -> libc::c_int;
}
```

## 2. `#[unsafe(no_mangle)]` Attributes

Exporting symbols to the foreign linker without name mangling is an unsafe operation that requires the `#[unsafe(...)]` attribute wrapper:

```rust
// CORRECT (Edition 2024):
#[unsafe(no_mangle)]
pub unsafe extern "C" fn packet_engine_status(engine: *const HardwareEngine) -> i32 {
    if engine.is_null() {
        return -1;
    }
    // SAFETY: Verified non-null above and caller contract guarantees valid engine pointer.
    unsafe { (*engine).status_flags }
}
```

## 3. `#![deny(unsafe_op_in_unsafe_fn)]`

Inside an `unsafe fn`, performing an unsafe operation strictly requires an inner `unsafe {}` block and a detailed `// SAFETY:` rationale:

```rust
#![deny(unsafe_op_in_unsafe_fn)]

/// Reads a 64-bit hardware register.
///
/// # Safety
///
/// `reg_addr` must be 8-byte aligned and map to valid MMIO address space.
pub unsafe fn read_mmio_reg(reg_addr: *const u64) -> u64 {
    // Inside an unsafe function, calling an unsafe operation STILL requires unsafe {}!
    // SAFETY: Caller guarantees reg_addr is 8-byte aligned and within MMIO space.
    unsafe { core::ptr::read_volatile(reg_addr) }
}
```

## 4. Precise Capturing in `impl Trait` (`use<..>`)

Edition 2024 introduces the `use<..>` lifetime capture syntax for return-position opaque types. This resolves lifetime over-capturing, allowing callers to drop
or mutably borrow parameters that are not captured by the returned iterator or future:

```rust
/// Returns an iterator borrowing strictly from `packet_buffer`.
/// The lifetime `'ctx` is intentionally omitted from `use<'buf>`, allowing `_ctx` to be dropped immediately.
pub fn parse_packets<'buf, 'ctx>(
    packet_buffer: &'buf [u8],
    _ctx: &'ctx ExecutionContext,
) -> impl Iterator<Item = &'buf [u8]> + use<'buf> {
    packet_buffer.chunks(64)
}
```

## 5. Standard Concurrency Primitives (`std::sync::LazyLock`)

Replace external dependencies (`lazy_static`, `once_cell`) with standard library `LazyLock`:

```rust
use std::sync::LazyLock;

pub static HARDWARE_TOPOLOGY: LazyLock<CpuTopology> = LazyLock::new(|| {
    CpuTopology::query_sysfs().unwrap_or_default()
});
```

## 6. Raw Address-of Syntax (`&raw const` and `&raw mut`)

In place of `core::ptr::addr_of!` and `addr_of_mut!`, Edition 2024 provides native language syntax to inspect the address of a field without creating an
intermediate reference (which would trigger undefined behavior if the field is unaligned or uninitialized):

```rust
#[repr(C, packed)]
pub struct PackedNetworkHeader {
    pub flags: u8,
    pub timestamp_ns: u64, // Unaligned!
}

pub fn get_timestamp_unaligned(header: &PackedNetworkHeader) -> u64 {
    // &header.timestamp_ns would be INSTANT UNDEFINED BEHAVIOR because it is unaligned!
    let raw_addr: *const u64 = &raw const header.timestamp_ns;
    // SAFETY: read_unaligned safely reads byte-by-byte into a CPU register.
    unsafe { raw_addr.read_unaligned() }
}
```

## 7. Native Async Closures (`async ||` and `AsyncFn`)

Rust Edition 2024 stabilizes native async closures (`async || { ... }` and `async move || { ... }`) alongside the `AsyncFn`, `AsyncFnMut`, and `AsyncFnOnce`
trait hierarchy in `core::ops`. This eliminates a longstanding limitation in prior editions where closures returning async blocks could not borrow from closure
arguments across `.await` points without resorting to heap-allocated `Box<dyn Future>` or impossible lifetime contortions.

### 7.1 The Argument-Borrowing Limitation of Legacy `|| async { ... }`

In prior editions, attempting to create an "async closure" required writing a synchronous closure that returned an `impl Future`:

```rust
// Legacy pattern (pre-Edition 2024):
fn process_packets_legacy<F>(packets: &[Packet], mut handler: F)
where
    F: FnMut(&Packet) -> Pin<Box<dyn Future<Output = ()> + '_>>, // Boxing and lifetime contortions required!
{
    // ...
}
```

Because `Output` is an associated type on `Fn`, its lifetime cannot be parameterized by the ephemeral lifetime of `args` passed into an individual invocation of
`call()`. If the returned async block attempts to borrow from a parameter across an `.await` point (`|pkt: &Packet| async { pkt.handle().await }`), the compiler
rejects the code with `lifetime may not live long enough`.

### 7.2 Native Async Closures in Edition 2024

Native async closures (`async |arg| { ... }`) are first-class compiler primitives whose returned futures are higher-ranked over the argument lifetimes:

```rust
use core::ops::AsyncFnMut;

/// Higher-order async stream processor accepting a native async closure.
pub async fn dispatch_stream<F>(batch: &[Packet], mut callback: F)
where
    F: AsyncFnMut(&Packet) -> bool,
{
    for packet in batch {
        let continue_processing: bool = callback(packet).await;
        if !continue_processing {
            break;
        }
    }
}

pub async fn run_hardware_pipeline(packets: &[Packet]) {
    let mut processed_count: usize = 0;

    let handler = async |pkt: &Packet| -> bool {
        pkt.dispatch_dma_async().await;
        processed_count += 1;
        true
    };

    dispatch_stream(packets, handler).await;
}
```

### 7.3 The `core::ops` Trait Hierarchy & Systems Comparison

1. **`AsyncFnOnce<Args>`**: Invoked at most once, consuming its captured environment (`async_call_once`).
2. **`AsyncFnMut<Args>: AsyncFnOnce<Args>`**: Invoked repeatedly, mutably modifying its captured environment (`async_call_mut`).
3. **`AsyncFn<Args>: AsyncFnMut<Args>`**: Invoked concurrently across threads, immutably borrowing its environment (`async_call`).

| Dimension | Rust Edition 2024 (`async \|\|`) | C++20 Coroutine Lambda | Modern Python Async Callable |
| :--- | :--- | :--- | :--- |
| **Syntax** | `async \|arg: &T\| { ... }` | `[capture](const T& arg) -> Task<R> { ... }` | `async def handler(arg): ...` (no `async lambda`) |
| **Argument Lifetime Across Await** | **Statically Verified**: Borrow checker guarantees `arg` outlives the future's completion before caller drops it. | **Unchecked Dangling Hazard**: If lambda takes `const T&`, reference dangles if caller awaits after temporary is destroyed. | **Garbage Collected**: `PyObject*` refcount incremented; no dangling pointer hazard, but GC overhead. |
| **State Machine Allocation** | **Zero-Heap**: Unboxed, stack-allocated state machine of compile-time known `sizeof` (zero allocation). | **Heap Allocated**: Coroutine frame allocated via `operator new` unless elided by HALO/ELID compiler optimizations. | **Heap Allocated**: Every coroutine is a heap-allocated `PyGenObject` on the Python heap. |
| **Thread-Safety Proof** | Enforced at compile time via `Send` / `Sync` bounds on the closure and its returned future. | Developer-audited; data races and use-after-free across resumption points trigger undefined behavior. | GIL-dependent (free-threaded Python builds require explicit locks for shared mutable state). |
