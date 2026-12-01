# Nebius Curated LeetCode Problem Bank (`is_paid_only: false`)

Research-grounded catalog of **38 verified free (non-premium) LeetCode problems** tailored to Nebius **Software Engineer - GPUaaS / AI Infra** and **Software
Engineer - GPUaaS / Networks** interviews.

Every entry below has been verified against LeetCode's public GraphQL schema (`isPaidOnly: false`) so `leetcode` MCP `get_problem` and `/leetcode-setup`
succeed without paid-wall failures. Problems #1 through #37 ship official starter snippets across all five target languages (`cpp`, `python3`, `rust`,
`golang`, and `c`); problem #38 (`#1117 building-h2o`) ships official `cpp`, `python3`, `golang`, and `c` concurrency snippets (pair Rust concurrency drills
with `src/rust/systems/` or `pixi run nebius-prep generate-kata`).

## Nebius Round Calibration & Difficulty Mix

| Interview Stage | Duration & Environment | Typical Problem Profile | Primary Signal Audited |
| --- | --- | --- | --- |
| **Round 1: Preliminary SWE Screen** | 60 min total (~20-25 min coding + ~35 min Linux/network/systems Q&A), plain browser editor, no AI | 1 crisp `Easy` or foundational `Medium` (`R1`) | Fast translation of requirements to clean runnable code, explicit Big-O, zero off-by-one bugs, boundary discipline |
| **Round 2: Technical Live Coding** | 90 min total, plain browser editor, autocomplete off, strict no-AI rule | **2 problems** (~80% `Medium`, ~20% `Hard`): Problem 1 (`R2-P1`, 35-40 min) + Problem 2 (`R2-P2`, 45-50 min) | Pre-code invariant planning, optimal auxiliary space, descriptive production identifiers, dry-run self-debugging, test rigor |

---

## 1. In-Place String/Buffer & Two-Pointer Compaction (`in-place-buffers`)

Nebius interviewers heavily favor in-place buffer compaction and string tokenization tasks because they immediately expose sloppy off-by-one index math,
unnecessary heap allocations, and poor variable naming (`i`, `j`, `tmp`).

| ID | Exact Slug | Difficulty | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- |
| `88` | `merge-sorted-array` | Easy | `R1` | `O(m + n)` / `O(1)` | Reverse write-cursor discipline preventing unread tail overwrite in pre-allocated buffers. |
| `443` | `string-compression` | Medium | `R1`, `R2-P1` | `O(n)` / `O(1)` | Canonical read/write two-pointer run-length encoding directly into a caller-owned byte/char slice; tests multi-digit count serialization without extra buffers. |
| `151` | `reverse-words-in-a-string` | Medium | `R1`, `R2-P1` | `O(n)` / `O(1)` mutable (`O(n)` immutable) | Tests whitespace compaction + full/range reversal in mutable C++23/Rust/C23/Go buffers and clean ASCII vs UTF-8 assumptions. |
| `80` | `remove-duplicates-from-sorted-array-ii` | Medium | `R2-P1` | `O(n)` / `O(1)` | Generalizes `k`-multiplicity compaction over sorted telemetry/event arrays using a single invariant (`nums[write_idx - 2]`). |
| `75` | `sort-colors` | Medium | `R1`, `R2-P1` | `O(n)` / `O(1)` | Single-pass 3-way Dutch National Flag partition (analogous to partitioning `healthy` / `suspicious` / `hardware_problem` node slices in place). |
| `68` | `text-justification` | Hard | `R2-P2` | `O(n)` / `O(1)` beyond output | Classic Round 2 Hard engineering test: zero-trickery modular arithmetic, exact last-line vs single-word padding rules, and clean helper decomposition without `tmp` spaghetti. |

---

## 2. Sliding Window & Telemetry Streams (`sliding-window`)

Directly mirrors Nebius's Backend Interview Guide priorities and fast-loop observability pipelines (`100 ms` gNMI PFC/FEC counters, `1 Hz` DCGM Xid/ECC streams,
and burst rate-limiting).

| ID | Exact Slug | Difficulty | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- |
| `3` | `longest-substring-without-repeating-characters` | Medium | `R1`, `R2-P1` | `O(n)` / `O(min(n, sigma))` | Tests jump-ahead index tracking (`last_seen[byte] >= window_start`) and prompts explicit clarification of 128-ASCII fixed arrays vs arbitrary UTF-8 maps. |
| `424` | `longest-repeating-character-replacement` | Medium | `R2-P1` | `O(n)` / `O(sigma)` | Non-shrinking / monotonic sliding window under a bounded error budget (`k` tolerated bit/symbol flips in a window). |
| `567` | `permutation-in-string` | Medium | `R2-P1` | `O(n)` / `O(1)` (26-slot array) | Fixed-width rolling frequency-delta matching (`matches == 26` in `O(1)` per step rather than `O(26)` map comparison). |
| `1004` | `max-consecutive-ones-iii` | Medium | `R1`, `R2-P1` | `O(n)` / `O(1)` | Longest contiguous healthy link/heartbeat window tolerating at most `k` transient packet/probe drops. |
| `76` | `minimum-window-substring` | Hard | `R2-P2` | `O(n + m)` / `O(sigma)` | Tests exact `formed == required` contraction invariants to isolate the shortest log/trace span containing a full multi-signal fault signature. |
| `239` | `sliding-window-maximum` | Hard | `R2-P2` | `O(n)` / `O(k)` | Monotonic index deque computing rolling peak PFC pause watermarks or PCIe latency spikes in `O(1)` amortized time per sample. |

---

## 3. Constrained Binary-Tree & Graph DFS/BFS / Topological Dependencies (`trees-graphs-dfs`)

Nebius's Backend Guide explicitly calls out graph/tree traversals, cycle detection, and hierarchical topology analysis (3-tier Leaf/Spine/Root Clos fabrics,
NVLink compute domains, and boot/rollout dependency DAGs).

| ID | Exact Slug | Difficulty | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- |
| `207` | `course-schedule` | Medium | `R1`, `R2-P1` | `O(V + E)` / `O(V + E)` | Directed cycle detection (Kahn BFS in-degree or 3-color iterative DFS) modeling `systemd` unit, Terraform/IaC, or switch rollout deadlocks. |
| `210` | `course-schedule-ii` | Medium | `R2-P1` | `O(V + E)` / `O(V + E)` | Emits deterministic valid execution order for multi-stage bare-metal firmware/driver/KubeVirt bring-up DAGs. |
| `236` | `lowest-common-ancestor-of-a-binary-tree` | Medium | `R1`, `R2-P1` | `O(n)` / `O(h)` | Isolates the smallest shared blast-radius ancestor ( compute tray -> rack Leaf -> POD Spine ) above two simultaneously failing GPU endpoints. |
| `98` | `validate-binary-search-tree` | Medium | `R1` | `O(n)` / `O(h)` | Catches candidates who only check parent-child pairs instead of propagating `(min_exclusive, max_exclusive)` widened `int64` / `Option<i64>` bounds; exposes `INT32_MIN`/`INT32_MAX` and duplicate-key traps. |
| `652` | `find-duplicate-subtrees` | Medium | `R2-P1`, `R2-P2` | `O(n)` / `O(n)` | Post-order canonical subtree interning ( assigning integer structural IDs `(left_id, val, right_id)` for `O(n)` vs naive `O(n^2)` string serialization ); tests duplicate leaf/topology equivalence. |
| `399` | `evaluate-division` | Medium | `R2-P1` | `O((E + Q) * V)` DFS or `O((E + Q) * alpha(V))` UF | Weighted ratio graph / Union-Find with path compression, testing clean handling of unknown nodes, self-queries, and disconnected components. |
| `787` | `cheapest-flights-within-k-stops` | Medium | `R2-P1`, `R2-P2` | `O(k * E)` / `O(V)` | Hop-bounded Bellman-Ford / pruned Dijkstra routing across SRv6 uSID or multi-tier Clos paths with strict hop-count budgets. |
| `124` | `binary-tree-maximum-path-sum` | Hard | `R2-P2` | `O(n)` / `O(h)` | Constrained post-order tree DP separating "best path splitting at current node" from "single-branch gain returned to parent", including all-negative weight trees. |

---

## 4. Interval Merging, Slurm/GPU Scheduling & Heap Allocation (`intervals-scheduling`)

Models Soperator/Slurm GPU reservation windows, maintenance drain coalescing, hot-spare rack concurrency sizing, and priority-queue job dispatch.

| ID | Exact Slug | Difficulty | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- |
| `56` | `merge-intervals` | Medium | `R1`, `R2-P1` | `O(n log n)` / `O(1)` aux | Coalesces overlapping rack maintenance or BGP `breakglass_lease` windows; tests sort-by-start and inclusive endpoint touching (`a.end == b.start`). |
| `57` | `insert-interval` | Medium | `R2-P1` | `O(n)` / `O(1)` aux | Single-pass insertion into pre-sorted reservations without redundant `O(n log n)` re-sorting. |
| `435` | `non-overlapping-intervals` | Medium | `R2-P1` | `O(n log n)` / `O(1)` aux | Greedy sort-by-earliest-end proof maximizing non-conflicting burn-in / diagnostic reservations on a scarce test bench. |
| `2406` | `divide-intervals-into-minimum-number-of-groups` | Medium | `R2-P1`, `R2-P2` | `O(n log n)` / `O(n)` | **Free equivalent of Meeting Rooms II (`#253`)**: sweep-line or min-heap of active end times computing peak concurrent GPU racks/rails required. |
| `1834` | `single-threaded-cpu` | Medium | `R2-P1`, `R2-P2` | `O(n log n)` / `O(n)` | Dual-stage arrival sorting + `(processing_time, index)` min-heap dispatcher; catches idle-gap clock jumps (`cur_time = max(cur_time, next_enqueue)`) and `int64` time accumulation overflow. |
| `621` | `task-scheduler` | Medium | `R2-P1` | `O(n)` / `O(1)` | Cooldown-spaced command scheduling (analogous to spacing rate-limited BMC Redfish resets or switch gNMI commits across targets). |
| `1606` | `find-servers-that-handled-most-number-of-requests` | Hard | `R2-P2` | `O(n log k)` / `O(k)` | Min-heap of `(free_time, server_id)` + ordered set (`BTreeSet` / `std::set` / dual-heap wraparound) routing `i % k` requests onto healthy capacity rings. |

---

## 5. Systems Data Structures (`systems-design-ds`)

Evaluates clean API/struct design, pointer/index invariants, `O(1)` amortized state transitions, and MVCC/TTL semantics matching Nebius's Redfish, YDB, and
ring-buffer components.

| ID | Exact Slug | Difficulty | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- |
| `146` | `lru-cache` | Medium | `R2-P1`, `R2-P2` | `O(1)` per op / `O(capacity)` | Hash map + sentinel-headed doubly linked list (or arena indices in safe Rust/C23); direct analog to managing a bounded 16-session OpenBMC Redfish pool. |
| `460` | `lfu-cache` | Hard | `R2-P2` | `O(1)` per op / `O(capacity)` | Frequency-bucketed doubly linked lists with `min_freq` tracking; tests multi-index invariant maintenance without stale dangling nodes. |
| `981` | `time-based-key-value-store` | Medium | `R1`, `R2-P1` | `O(1)` set, `O(log n)` get / `O(n)` | Append-only monotonic `(timestamp, value)` slices queried with `upper_bound` binary search; models YDB/NetBox point-in-time configuration intent lookups. |
| `1146` | `snapshot-array` | Medium | `R2-P1` | `O(1)` set/snap, `O(log s)` get / `O(updates)` | Per-slot delta history avoiding `O(length * snaps)` copy explosions during frequent switch/topology state snapshots. |
| `622` | `design-circular-queue` | Medium | `R1`, `R2-P1` | `O(1)` per op / `O(k)` pre-allocated | Fixed-capacity ring buffer (`head` + `len` modulo `cap`, distinguishing empty vs full without dynamic resizing); foundational to Linux NAPI, eBPF, and NVMe `FAIL_STATIC` telemetry rings. |
| `1797` | `design-authentication-manager` | Medium | `R1`, `R2-P1` | `O(1)` amortized / `O(active)` | **Free TTL Lease & Session-Pool Tracker**: models lazy expiry queue + hash map for BMC session tokens and `breakglass_lease` TTLs without `O(n)` scans on every call. |
| `380` | `insert-delete-getrandom-o1` | Medium | `R2-P1` | `O(1)` per op / `O(n)` | Dense vector + index map swap-remove pattern (`swap_remove` in Rust) used for `O(1)` random healthy-endpoint load balancing and pool membership. |

---

## 6. Concurrency, Bitmask & Binary Search on Capacity (`binary-search-bitmask`)

Tests monotonic predicate binary search over throughput/power ceilings, compact bit-packing, and thread-synchronization primitives.

| ID | Exact Slug | Difficulty | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- |
| `875` | `koko-eating-bananas` | Medium | `R1`, `R2-P1` | `O(n log M)` / `O(1)` | Clean monotonic predicate `can_finish(rate)` binary search (`lo + (hi - lo) / 2`) with integer ceiling division `(p + rate - 1) / rate` (never float `ceil`). |
| `1011` | `capacity-to-ship-packages-within-d-days` | Medium | `R2-P1` | `O(n log(sum))` / `O(1)` | Computes minimum per-wave NIC/NVMe bandwidth to complete ordered image/checkpoint transfers inside `D` windows (`lo = max(weights)`, `hi = sum(weights)`). |
| `410` | `split-array-largest-sum` | Hard | `R2-P2` | `O(n log(sum))` / `O(1)` | Minimizes maximum shard/worker load across `k` contiguous partitions via parametric binary search. |
| `2141` | `maximum-running-time-of-n-computers` | Hard | `R2-P2` | `O(m log(sum / n))` / `O(1)` | Parametric binary search (`sum(min(b, T)) >= n * T`) modeling cluster runtime under pooled power/UPS/spare-tray budgets; requires `int64` overflow protection. |
| `187` | `repeated-dna-sequences` | Medium | `R2-P1` | `O(n)` / `O(n)` | 20-bit rolling bitmask (`((mask << 2) | code) & ((1 << 20) - 1)`) avoiding 10-character substring allocations on every step. |
| `260` | `single-number-iii` | Medium | `R2-P1` | `O(n)` / `O(1)` | Isolates lowest set XOR bit (`diff & (~diff + 1)` using unsigned cast in C/C++ to avoid `INT32_MIN` UB!) to partition two unpaired fault/parity IDs in `O(1)` space. |
| `1117` | `building-h2o` | Medium | `R2-P1`, `R2-P2` | `O(n)` / `O(1)` sync state | Barrier + semaphore coordination (`cpp`, `python3`, `golang`, `c` snippets on LeetCode) testing deadlock-free multi-thread rendezvous without busy-spinning. |

---

## Paid-Only to Free Substitution Map (For `/leetcode-setup` & `leetcode-mcp`)

Never pass LeetCode Premium (`is_paid_only: true`) slugs to `leetcode` MCP `get_problem`. Substitute the verified free equivalents below:

| Paid-Only Problem (Do NOT Pass to `get_problem`) | Verified Free Equivalent (`is_paid_only: false`) | Shared Algorithmic Core |
| --- | --- | --- |
| `#253` `meeting-rooms-ii` | `#2406` `divide-intervals-into-minimum-number-of-groups` | Sweep-line / min-heap peak interval overlap count |
| `#359` `logger-rate-limiter` / `#362` `design-hit-counter` | `#1797` `design-authentication-manager` + `#622` `design-circular-queue` | Monotonic timestamp expiry queue + bounded ring state |
| `#346` `moving-average-from-data-stream` | `#622` `design-circular-queue` + `#239` `sliding-window-maximum` | Fixed-window ring buffer & streaming window aggregates |
| `#269` `alien-dictionary` | `#210` `course-schedule-ii` | Directed dependency graph construction + cycle-safe topological sort |
| `#271` `encode-and-decode-strings` | `#443` `string-compression` + `#68` `text-justification` | Length-prefixed / in-place byte-buffer framing and boundary math |
| `#1188` `design-bounded-blocking-queue` | `#1117` `building-h2o` (or repo `systems` track `BoundedFifo`) | Condition-variable / semaphore bounded concurrency |

---

## 6 Curated 90-Minute Round 2 Mock Pairs (Zero Overlap, 80/20 Calibrated)

Use these balanced pairs when running a full 90-minute Mode 2 session (Problem 1: 35-40 min `Medium`; Problem 2: 45-50 min `Medium-Hard` or `Hard`):

1. **Pair A (AI Infra Buffer + Systems DS)**: `#443 string-compression` (`Medium`) -> `#146 lru-cache` (`Medium`, strict `O(1)` intrusive list + BMC session
   follow-up).
2. **Pair B (Networks Telemetry + Clos Topology)**: `#1004 max-consecutive-ones-iii` (`Medium`) -> `#239 sliding-window-maximum` (`Hard`).
3. **Pair C (Rollout DAG + Fleet Load Balancing)**: `#210 course-schedule-ii` (`Medium`) -> `#1606 find-servers-that-handled-most-number-of-requests` (`Hard`).
4. **Pair D (Slurm Reservations + Power/Capacity Budget)**: `#2406 divide-intervals-into-minimum-number-of-groups` (`Medium`) ->
   `#2141 maximum-running-time-of-n-computers` (`Hard`).
5. **Pair E (Tree Blast-Radius + Frequency Eviction)**: `#652 find-duplicate-subtrees` (`Medium`, `O(n)` integer ID interning) -> `#460 lfu-cache` (`Hard`).
6. **Pair F (MVCC Intent Store + Constrained Tree DP)**: `#981 time-based-key-value-store` (`Medium`) -> `#124 binary-tree-maximum-path-sum` (`Hard`).
