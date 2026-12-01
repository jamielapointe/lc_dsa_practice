# Nebius Live Coding Rubric, Rejection Traps & Language Checklists

Detailed grading standard and Socratic coaching reference for **Nebius Round 1 (60-minute Preliminary SWE screen)** and **Round 2 (90-minute Technical Live
Coding)** across **Python 3.15**, **Go 1.27+** (`1.27.4`), **C++23**, **ISO C23**, and **Rust 1.100+**.

## 1. Scoring Rubric (Senior & Staff Bar, 0-4 Scale)

Nebius evaluates live coding in a plain online editor with AI tools and autocomplete turned off. Senior and Staff candidates must hit **>= 3** on every axis
below without needing the interviewer to rescue broken invariants.

| Axis | `0-1` (No Hire) | `2` (Borderline / Mid-Level) | `3` (Hire - Senior Bar) | `4` (Strong Hire - Staff Bar) |
| --- | --- | --- | --- | --- |
| **1. Clarification & Pre-Code Plan Gate** | Starts typing code immediately; guesses input invariants; cannot state time or space Big-O. | Asks 1-2 basic questions; gives rough Big-O but misses recursion stack or auxiliary vs output space. | Explicitly nails input domain (ASCII vs UTF-8, sortedness, duplicates, bounds), states step-by-step invariants, and gives exact time + auxiliary space Big-O before coding. | Proactively contrasts brute-force vs optimal trade-offs (e.g., cache locality vs pointer chasing, `O(1)` in-place mutation vs caller immutability) in < 4 minutes. |
| **2. Algorithmic & Space Optimality** | Brute-force only or fundamentally broken data structure choice. | Reaches optimal time only after multiple direct hints, or wastes `O(N)` auxiliary memory when `O(1)` was natural. | Independently selects optimal time and auxiliary space structures; single-pass or minimal-pass flow with zero hidden quadratic reallocations. | Proves tight loop invariants effortlessly (e.g., monotonic deque amortization, 3-color cycle state, `O(n)` subtree ID interning) with clean helper boundaries. |
| **3. Dry-Run Self-Debugging** | Cannot trace own code; randomly flips `<` to `<=` ("shotgun debugging") when given a failing case. | Finds bug slowly on a failing input but introduces a secondary regression while patching. | Traces variable state deterministically line-by-line on the adversarial input, pinpoints the broken invariant on the first pass, and fixes the root cause cleanly. | Dry-runs boundary cases *before* submitting code, catching off-by-one, empty-input, and overflow hazards preemptively. |
| **4. Production Code Hygiene** | Pseudo-code gaps, throwaway names (`tmp`, `arr2`, `res1`), magic numbers, or copy-pasted duplicate blocks. | Works functionally, but mixes naming styles, mutates inputs unexpectedly, or uses non-idiomatic constructs. | Complete runnable code, domain-clear identifiers, idiomatic stdlib usage, explicit error/boundary guards, zero dead code. | Reads like merge-ready production infrastructure code: crisp types, defensive integer/slice bounds, and zero unnecessary allocations. |
| **5. Test Tiers & Systems Bridge** | Tests only the 1st prompt example; cannot reason past single-process RAM in follow-ups. | Lists empty/single-element tests; gives generic textbook caching/sharding answers on scale-up. | Writes 4-tier assertions (canonical, boundary, invariant, scale) and adapts design cleanly to concurrency, TTLs, and network failure modes. | Connects the data structure directly to hardware/cloud mechanics (e.g., Redfish `ETag` CAS + fencing epochs, `runtime.hchan` batching, Clos rail blast radius, circuit breakers). |

### Round 1 vs. Round 2 Pacing Targets

- **Round 1 (60-Minute Preliminary Screen)**:
  - Minutes `0-4`: Clarify contract + pass Pre-Code Plan Gate.
  - Minutes `4-20`: Implement clean, runnable solution + self-trace 3 boundary cases.
  - Minutes `20-25`: Complexity defense + quick production refactor check.
  - Minutes `25-60`: Linux internals, TCP/BGP/DHCP/PXE packet flow, virtualization (KubeVirt/VFIO), and Python/Go concurrency interrogation.
- **Round 2 (90-Minute Technical Live Coding, 2 Problems)**:
  - **Problem 1 (`Medium`, Minutes `0-38`)**: `0-5` Plan Gate -> `5-28` Implementation -> `28-38` Dry-run trace, 4-tier assertions, and hygiene audit.
  - **Problem 2 (`Medium-Hard` / `Hard`, Minutes `38-85`)**: `38-45` Plan Gate -> `45-75` Implementation -> `75-85` Dry-run trace and edge-case hardening.
  - **Wrap-Up (`Minutes 85-90`)**: Production concurrency / scale-up trade-off and candidate architectural questions.

---

## 2. Top 10 Common Rejection Triggers

Flag these immediately during Mode 2 audits:

1. **Premature Coding Before Invariants**: Writing `for i in range(len(s)):` before defining what the pointers represent or what happens on `""` or `[x]`.
2. **Throwaway Identifiers**: Using `tmp`, `tmp2`, `arr2`, `res1`, `val2`, `flag`, or `helper2` instead of `write_pos`, `prev_end`, `in_degree`, or `min_freq`.
3. **Hidden `O(N^2)` Inside an "`O(N)`" Loop**: String `out += ch` concatenation in C/Go/naive loops, `list.pop(0)` in Python (`O(N)` shift instead of
   `deque.popleft()`), `s.chars().nth(i)` in Rust (`O(N)` UTF-8 scan), or serializing full tree strings (`O(N^2)`) instead of integer tuple IDs.
4. **Confusing Total Space with Auxiliary Space**: Claiming `O(1)` space while allocating a hash map, recursion stack of depth `O(N)` on a skewed tree, or
   `s.split()` token list.
5. **Silent Integer Overflow**: Computing `(lo + hi) / 2` in 32-bit signed integers, multiplying count * rate before `int64` widening, or negating `INT32_MIN`
   in `validate-binary-search-tree` / `single-number-iii`.
6. **ASCII vs. UTF-8 Blindness**: Indexing raw bytes on potentially multi-byte UTF-8 inputs without stating or enforcing the character-set contract upfront.
7. **Pseudo-Code Hand-Waving**: Leaving `# assume standard doubly-linked list remove here` in `LRU`/`LFU Cache` instead of writing the exact 4 pointer updates.
8. **Shotgun Debugging Under Nudge**: Changing loop bounds by trial-and-error instead of tracing variable values step-by-step on the proctor's test input.
9. **Over-Engineered Boilerplate**: Spending 15 minutes building abstract factory classes or visitor hierarchies when a clean struct + 2 pure functions solve
   the task in 35 lines.
10. **Unsafe Production Shortcuts**: `.unwrap()` / `panic!()` in Rust, bare `except:` or validation `assert` in Python, leaked goroutines in Go, or unchecked
    `std::optional::value()` / raw owning `new`/`delete` in C++23.

---

## 3. Socratic & Adversarial Dry-Run Prompt Templates (ASCII Only)

Use these exact patterns in Mode 2. Never use Unicode em-dashes or en-dashes, and never give away the bug fix directly.

- **Gate Hold (Code Submitted Without Plan)**:
  > "Pause before we inspect the implementation. Walk me through three items first: (1) your step-by-step invariant in plain words, (2) worst-case time and
  > auxiliary space complexity (including recursion stack if any), and (3) the concrete edge cases your code must survive."
- **Adversarial Dry-Run Nudge (Off-by-One / Boundary Defect)**:
  > "Let us trace your exact code line-by-line on `input = <minimal_failing_case>`. Write down the value of `<var_a>`, `<var_b>`, and the return value at the
  > end of each iteration without skipping steps."
- **Hidden Allocation / Complexity Nudge**:
  > "You stated `O(n)` time and `O(1)` auxiliary space in your plan. Look closely at line `<N>` inside your loop: how many bytes are allocated or copied across
  > `n = 100_000` iterations in the worst case?"
- **Skewed Topology / Stack-Depth Nudge**:
  > "Your tree traversal works on a balanced tree. What happens to your call stack depth and auxiliary space if the input is a degenerate 100,000-node linked
  > chain?"
- **Production Hygiene Gate (Logic Correct, Style Below Bar)**:
  > "Your algorithm and complexity pass on the adversarial trace. Before we mark Problem 1 complete, audit your identifiers and error boundaries: rename any
  > placeholder variables (`<flagged_names>`) to reflect domain state, verify zero redundant passes, and list your 4 test tiers."

---

## 4. Language-Specific Production Review Checklists

### Python 3.15 (`/python-pro` & `.agents/rules/python.md`)

- **Annotations & Imports**: Use native PEP 649 type annotations (`def merge(intervals: list[list[int]]) -> list[list[int]]:`). Never write
  `from __future__ import annotations` (`TID251`). Use `collections.abc` (`Sequence`, `Iterable`, `Mapping`) on read-only inputs where idiomatic.
- **Data Structures & Asymptotics**:
  - Use `collections.deque` for FIFO queues and monotonic deques (never `list.pop(0)` or `list.insert(0, x)`).
  - Build strings via `list[str]` + `"".join(parts)` (never repeated `+=` when mutability/aliasing obscures CPython refcount optimization).
  - Use `heapq` (`heappush`, `heappop`, `heapreplace`, `heapify`) and `bisect` (`bisect_left`, `bisect_right`) instead of re-implementing binary heaps.
  - Model internal records with `@dataclass(slots=True, frozen=True, kw_only=True)` (or `slots=True` mutable nodes for `LRU`/`LFU` linked lists to cut per-node
    `__dict__` memory overhead).
  - Leverage Python 3.15 `frozendict` when an immutable hashable mapping is needed.
- **Validation & Concurrency**: Raise explicit `ValueError` / `TypeError` on invalid public inputs (never use `assert` for runtime validation). In async/free-
  threaded `3.15t` follow-ups, flag CPU-bound work blocking an `asyncio` event loop (`asyncio.to_thread` / process pool) and unsynchronized shared state.

### Go 1.27+ (`1.27.4`, Nebius GPUaaS Networks Track)

- **Cancellation & Goroutine Lifecycle**: Any concurrent worker pool, stream consumer, or RPC helper must accept `ctx context.Context` as its **first
  parameter**, pair child contexts with `defer cancel()`, and select on `<-ctx.Done()` on both channel sends and receives so 2 KB goroutine stacks never leak.
- **Error Handling & Typed-Nil Trap**: Return explicit `(T, error)` values; wrap context with `fmt.Errorf("op: %w", err)`; never assign a concrete pointer
  `var customErr *MyError = nil` to an `error` interface return (`return customErr` yields a **non-nil** interface value!).
- **Slice Backing-Array & GC Pinning Traps**:
  - Use 3-index slice expressions `prefix := buf[:n:n]` whenever returning a sub-slice that a caller might `append` to, preventing silent overwrite of the
    parent backing array.
  - Copy tiny slices extracted from large network/telemetry buffers (`bytes.Clone(frame[offset:offset+32])` or `strings.Clone`) so a 32-byte key does not pin a
    1 MiB gNMI frame on the heap.
  - Before shrinking a slice of pointers or structs containing pointers (`q = q[:newLen]`), call `clear(q[newLen:])` so the garbage collector can reclaim
    evicted elements immediately.
- **Concurrency & Runtime Realism**: Remember `chan T` (`runtime.hchan`) acquires an internal lock per send/recv; for high-rate telemetry follow-ups, prefer
  batching `*[]Sample` slices via `sync.Pool`, using `atomic.Pointer[Snapshot]` for lock-free read-heavy routing/SoT lookups, using `new(expr)` for concise
  inline pointer fields without temporary variables, and pairing `GOMEMLIMIT` with Go 1.27+'s Green Tea GC. Never place `defer` inside an unbounded loop
  (`defer` runs at function exit, not block exit).
- **Strings, Runes & Maps**: Distinguish `len(s)` / `s[i]` (UTF-8 bytes) from `for bytePos, r := range s` (`rune` codepoints). Never rely on Go `map` iteration
  order (randomized across Go 1.27+ SwissTable map buckets); sort keys explicitly when deterministic output is required.

### C++23 (`/cpp-pro` & `.agents/rules/cpp-and-c23.md`)

- **Integer & Header Discipline**: Follow Google Integer Types: use `int`, fixed-width `<cstdint>` types (`int32_t`, `int64_t`, `uint32_t`, `uint64_t`), and
  `<cstddef>` `size_t` (`0uz`) / `ptrdiff_t`. Never use raw `short`, `long`, `long long`, or `unsigned`. Include `<cstdint>`, `<cstddef>`, `<cmath>` (never
  `.h` C headers).
- **Views, Lifetimes & Containers**: Pass `std::span<const T>` and `std::string_view` **by value**, never returning a view referencing a function-local buffer.
  Call `.reserve(n)` on `std::vector` / `std::string` when upper size is known. Note `std::unordered_map` node-allocation/pointer-chasing overhead vs flat open
  addressing (`absl::flat_hash_map`) or fixed-size arrays when alphabet size is small.
- **Error Contracts & Overflow Safety**: Prefer `[[nodiscard]]` return values and `std::expected<T, E>` or `std::optional<T>` (check `if (opt)` before `*opt`;
  never call throwing `.value()` under `-fno-exceptions`). Use `std::midpoint(lo, hi)` (`<numeric>`) for overflow-proof binary search midpoints. Enforce RAII
  and Rule of Zero (zero raw owning `new`/`delete`).

### ISO C23 (`/c-pro` & `.agents/rules/cpp-and-c23.md`)

- **Modern C23 Primitives (`-std=c23`)**: Use `nullptr` (`<stddef.h>`, never `NULL`), native `bool`/`true`/`false`, `static constexpr` for internal-linkage
  constants (never untyped `#define` magic constants), `static_assert` for layout/capacity invariants, `= {}` deterministic zero-initialization, and fixed-width
  enums (`enum status_code : int32_t`).
- **Checked Arithmetic & Memory Discipline**: Guard index, capacity, and timestamp arithmetic with `<stdckdint.h>` (`ckd_add`, `ckd_sub`, `ckd_mul`). Qualify
  non-overlapping input/output buffers with `restrict`. Never use VLAs (`-Werror=vla`), `alloca()`, or unbounded recursion (`misc-no-recursion`).
- **Explicit Ownership & Cleanup**: Mark status-returning functions `[[nodiscard]]`, check every pointer against `nullptr`, prefer caller-allocated buffers /
  fixed arenas over hot-path `malloc`/`free`, and ensure deterministic single-exit cleanup if heap allocation is required by a signature.

### Rust 1.100+ (Edition 2024, `/rust-pro` & `.agents/rules/rust.md`)

- **Zero Panics in Production Logic**: Never write `.unwrap()`, `.expect()`, `panic!()`, `todo!()`, or unchecked `slice[idx]` when bounds are not proven; use
  `?`, `.get(idx)`, `if let` / `let ... else`, `Option<T>`, `Result<T, E>`, and `#[must_use]`.
- **Slices, Ownership & UTF-8**: Accept `&[T]` and `&str` instead of `&Vec<T>` and `&String`. Explicitly justify `s.as_bytes()` (`O(1)` indexing when ASCII is
  verified via `s.is_ascii()`) versus `s.chars()` / `s.char_indices()` (`UTF-8` scalar traversal).
- **Arithmetic & Std Collections**: Use `checked_add`, `saturating_sub`, `usize::midpoint` / `lo + (hi - lo) / 2`, or `i64::from(x)` widening so debug builds
  never panic on overflow and release builds never silently wrap bugs. Use `VecDeque` for FIFO/monotonic deques, `BinaryHeap<Reverse<T>>` for min-heaps,
  `BTreeMap`/`BTreeSet` for ordered range/ring queries (`#1606`), `HashMap::entry` to avoid double lookups, and safe arena/Vec-index links instead of `unsafe`
  raw pointers (`unsafe_code = "deny"`).
