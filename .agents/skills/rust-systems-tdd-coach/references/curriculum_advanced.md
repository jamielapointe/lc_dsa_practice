# Autonomous Curriculum Roadmap: Modules 06–10 (Iterators, Concurrency, Lock-Free & C++ FFI)

Continuation of [curriculum.md](curriculum.md) (Modules 01–05). Covers detailed specifications, API signatures, 4-tier TDD test contracts, and interview
evaluation criteria for **Modules 06–10**.

---

## Detailed Module Specifications (Modules 06–10)

### Module 06: Custom Iterators & Pipelines (`06_circular_ring_iter`)

- **Systems Challenge**: Write a custom bidirectional, exact-size iterator over an in-memory circular ring buffer supporting forward and reverse traversal
  without allocating heap collections.

- **Core Mechanics**: `Iterator`, `DoubleEndedIterator`, `ExactSizeIterator`, `size_hint`, fused iterator contract, functional combinator composition (`map`,
  `filter`, `fold`).

- **Code Snippets & Signatures**:

  ```rust
  pub struct CircularBuffer<T, const CAP: usize> {
      buffer: [Option<T>; CAP],
      head: usize,
      tail: usize,
      len: usize,
  }

  pub struct CircularIter<'a, T, const CAP: usize> {
      buffer: &'a [Option<T>; CAP],
      head: usize,
      remaining: usize,
  }

  impl<'a, T, const CAP: usize> Iterator for CircularIter<'a, T, CAP> {
      type Item = &'a T;
      fn next(&mut self) -> Option<Self::Item> {
          todo!("Implement CircularIter::next")
      }
      fn size_hint(&self) -> (usize, Option<usize>) {
          todo!("Implement CircularIter::size_hint")
      }
  }

  impl<'a, T, const CAP: usize> DoubleEndedIterator for CircularIter<'a, T, CAP> {
      fn next_back(&mut self) -> Option<Self::Item> {
          todo!("Implement CircularIter::next_back")
      }
  }

  impl<'a, T, const CAP: usize> ExactSizeIterator for CircularIter<'a, T, CAP> {}
  ```

- **TDD Test Suite Requirements**:
  - *Tier 1 (Canonical)*: Forward iteration over wrapped circular buffer yields items in insertion order.
  - *Tier 2 (Boundary)*: Empty buffer; completely full buffer; single element.
  - *Tier 3 (Double-Ended Invariant)*: Alternating `next()` and `next_back()` meets in the middle without duplicate yields.
  - *Tier 4 (Combinator Inlining)*: Compose with `.filter().map().sum()`; verify zero heap overhead.

- **Interview Criteria**:
  - Explains the exact semantics of `size_hint()` and why `ExactSizeIterator` requires exact length tracking.
  - Demonstrates how Rust iterator monomorphization compares to C++20 `std::ranges::views`.

---

### Module 07: Fearless Concurrency & Synchronization (`07_rendezvous_channel`)

- **Systems Challenge**: Construct a synchronous 1-to-1 rendezvous thread handoff channel where sender and receiver threads must meet at a synchronization
  point, supporting timeouts and clean shutdown.

- **Core Mechanics**: `std::thread::scope` (eliminating `'static` lifetime bounds), `std::sync::Mutex`, `Condvar`, `atomic::AtomicBool`, spurious wakeup
  guards, timeout bounds.

- **Code Snippets & Signatures**:

  ```rust
  use std::time::Duration;

  pub struct RendezvousChannel<T> {
      // Internal synchronization primitives
      _marker: core::marker::PhantomData<T>,
  }

  impl<T> RendezvousChannel<T> {
      #[must_use]
      pub fn new() -> Self {
          todo!("Implement RendezvousChannel::new")
      }

      pub fn send(&self, value: T, timeout: Duration) -> Result<(), ChannelError> {
          todo!("Implement RendezvousChannel::send")
      }

      pub fn receive(&self, timeout: Duration) -> Result<T, ChannelError> {
          todo!("Implement RendezvousChannel::receive")
      }

      pub fn close(&self) {
          todo!("Implement RendezvousChannel::close")
      }
  }
  ```

- **TDD Test Suite Requirements**:
  - *Tier 1 (Canonical)*: Sender handoffs value to receiver; both threads rendezvous cleanly.
  - *Tier 2 (Boundary & Timeout)*: Sender times out when no receiver arrives; receiver times out when no sender arrives.
  - *Tier 3 (Shutdown Invariant)*: Calling `close()` unblocks all parked threads with `ChannelError::Closed`.
  - *Tier 4 (Scoped Thread Contention)*: 10,000 sequential handoffs inside `std::thread::scope` with zero data races.

- **Interview Criteria**:
  - Explains why `std::thread::scope` allows borrowing local stack variables into spawned threads safely.
  - Demonstrates correct handling of condition variable spurious wakeups via `wait_timeout_while`.

---

### Module 08: Lock-Free Ring Buffers & Memory Ordering (`08_spsc_lockfree_queue`)

- **Systems Challenge**: Implement a high-throughput single-producer single-consumer (SPSC) lock-free ring buffer with separated, cache-line padded head and
  tail indices to eliminate false sharing.

- **Core Mechanics**: Hardware memory models (x86 TSO vs. ARM/RISC-V weak ordering), `AtomicUsize`, `Ordering::Acquire`, `Ordering::Release`,
  `Ordering::Relaxed`, `#[repr(align(64))]` cache-line isolation.

- **Code Snippets & Signatures**:

  ```rust
  use core::sync::atomic::{AtomicUsize, Ordering};

  #[repr(align(64))]
  struct CachePadded<T>(T);

  pub struct SpscQueue<T, const CAP: usize> {
      head: CachePadded<AtomicUsize>, // Producer writes, consumer reads
      tail: CachePadded<AtomicUsize>, // Consumer writes, producer reads
      // Ring storage
  }

  impl<T, const CAP: usize> SpscQueue<T, CAP> {
      #[must_use]
      pub fn new() -> Self {
          todo!("Implement SpscQueue::new")
      }

      pub fn push(&self, value: T) -> Result<(), T> {
          todo!("Implement SpscQueue::push")
      }

      pub fn pop(&self) -> Option<T> {
          todo!("Implement SpscQueue::pop")
      }
  }
  ```

- **TDD Test Suite Requirements**:
  - *Tier 1 (Canonical)*: Single-threaded push and pop FIFO sequence.
  - *Tier 2 (Boundary)*: Queue full condition; queue empty condition; capacity power-of-two wrap.
  - *Tier 3 (False Sharing Verification)*: Static assertion: `align_of::<CachePadded<AtomicUsize>>() == 64` and addresses differ by at least 64 bytes.
  - *Tier 4 (High-Contention SPSC Stress)*: 10,000,000 items transferred between dedicated producer and consumer threads; verify 0 dropped items, 0 corruption.

- **Interview Criteria**:
  - Justifies why `Acquire`/`Release` ordering is sufficient on SPSC ring buffers without requiring expensive `SeqCst` full memory barriers.
  - Explains false sharing at the L1/L2 cache coherency protocol level (MESI/MOESI) and how 64-byte padding prevents cache line bouncing.

---

### Module 09: Advanced Traits, Send/Sync & Subtyping (`09_heterogeneous_bus`)

- **Systems Challenge**: Design a type-safe peripheral device bus registry capable of managing heterogeneous devices either via monomorphized static drivers
  or dynamic trait objects (`dyn Device`), enforcing `Send + Sync` thread-safety bounds.

- **Core Mechanics**: Auto traits `Send` and `Sync`, `PhantomData`, trait object fat pointer vtables, object safety constraints, downcasting with `Any`.

- **Code Snippets & Signatures**:

  ```rust
  pub trait Device: Send + Sync {
      fn device_id(&self) -> u32;
      fn read_status(&self) -> u32;
      fn reset(&self) -> Result<(), DeviceError>;
  }

  pub struct DeviceBus {
      devices: Vec<Box<dyn Device>>,
  }

  impl DeviceBus {
      #[must_use]
      pub fn new() -> Self {
          todo!("Implement DeviceBus::new")
      }

      pub fn register(&mut self, device: Box<dyn Device>) {
          todo!("Implement DeviceBus::register")
      }

      pub fn broadcast_reset(&self) -> Result<(), DeviceError> {
          todo!("Implement DeviceBus::broadcast_reset")
      }
  }
  ```

- **TDD Test Suite Requirements**:
  - *Tier 1 (Canonical)*: Register 3 heterogeneous mock devices; dispatch broadcast reset across all devices.
  - *Tier 2 (Boundary)*: Empty bus broadcast; handling devices that report hardware timeout on reset.
  - *Tier 3 (Thread-Safety Bounds)*: Verify that `DeviceBus` is statically proven `Send` and `Sync`.
  - *Tier 4 (Vtable Layout Assertions)*: Assert size and alignment of `&dyn Device` fat pointers (16 bytes).

- **Interview Criteria**:
  - Explains the mathematical relationship: `T: Sync` if and only if `&T: Send`.
  - Analyzes why methods returning `Self` or containing generic parameters break trait object safety.

---

### Module 10: Bidirectional C++/Rust Interoperability & FFI (`10_sensor_fusion_bridge`)

- **Systems Challenge**: Implement a bidirectional bridge connecting a modern C++23 Kalman filter state machine with a Rust sensor telemetry ingestion engine
  via `cxx` and raw C ABI hooks.

- **Core Mechanics**: `#[cxx::bridge]`, `cxx::UniquePtr`, `Pin<&mut CppClass>`, `#[repr(C)]`, `unsafe extern "C"`, `panic = "abort"`, `build.rs` compilation
  via `cxx_build`.

- **Code Snippets & Signatures**:

  ```rust
  #[cxx::bridge(namespace = "systems::fusion")]
  pub mod ffi {
      unsafe extern "C++" {
          include!("cxx_bridge.hpp");
          type KalmanEstimator;

          fn create_estimator(initial_variance: f64) -> UniquePtr<KalmanEstimator>;
          fn update(self: Pin<&mut KalmanEstimator>, measurement: f64) -> f64;
          fn current_estimate(&self) -> f64;
      }

      #[derive(Debug, Clone, Copy)]
      struct FusionPacket {
          timestamp_ns: u64,
          raw_sensor: f64,
          filtered_state: f64,
      }

      extern "Rust" {
          type FusionPipeline;
          fn process_measurement(self: &mut FusionPipeline, raw: f64) -> FusionPacket;
      }
  }
  ```

- **TDD Test Suite Requirements**:
  - *Tier 1 (Canonical)*: Rust calls C++ `create_estimator` and `update`; state estimation converges to expected value.
  - *Tier 2 (Boundary)*: Zero measurement inputs; extreme variance bounds (`f64::MAX`).
  - *Tier 3 (Address Invariance under Pin)*: Proof that C++ mutating methods cannot be invoked on unpinned instances.
  - *Tier 4 (Destructor Verification)*: Dropping `UniquePtr<KalmanEstimator>` invokes C++ destructor without leaking memory.

- **Interview Criteria**:
  - Explains why `Pin<&mut CppClass>` is strictly required when mutating foreign C++ classes across FFI.
  - Discusses allocator segregation and why Rust `Box` must never be deallocated with C++ `free`/`delete`.
