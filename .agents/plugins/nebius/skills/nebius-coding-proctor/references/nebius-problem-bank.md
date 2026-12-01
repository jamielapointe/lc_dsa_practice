# Nebius Curated LeetCode Problem Bank (Free & LeetCode Premium)

Research-grounded catalog of **64 curated LeetCode problems (48 Free + 16 LeetCode Premium)** tailored to Nebius **Software Engineer - GPUaaS / AI Infra** and
**Software Engineer - GPUaaS / Networks** interviews across **Python 3.15**, **Go 1.27+** (`1.27.4`), **C++23**, **ISO C23**, and **Rust 1.100+**.

Both Free (`is_paid_only: false`) and **LeetCode Premium** (`is_paid_only: true`) problems are supported first-class by `/leetcode-setup`, `leetcode` MCP
`get_problem`, and `pixi run nebius-prep`. Standard algorithmic and design entries ship official starter snippets across all five target languages (`cpp`,
`python3`, `rust`, `golang`, and `c`); LeetCode's multithreaded concurrency entries (`#1117 building-h2o`, `#1188 design-bounded-blocking-queue`, and
`#1242 web-crawler-multithreaded`) ship concurrency-specific language subsets on LeetCode (`cpp` / `python3` / `golang` / `c`; pair Rust or Go concurrency
drills with Mode 2 signatures, `src/rust/systems/`, or `pixi run nebius-prep generate-kata`).

## LeetCode Premium Authentication (`leetcode-mcp` Hot-Reload) & `--free-only` Fallback

`leetcode-mcp` fetches both Free and **LeetCode Premium** problem statements and code snippets automatically by resolving `LEETCODE_SESSION` and
`LEETCODE_CSRFTOKEN` from `os.environ`, `~/.config/leetcode/credentials.env`, or `~/.env` on every request with **live hot-reload** (zero Antigravity or MCP
restart required).

To save or refresh session cookies safely without echoing secrets to terminal history or chat:

```bash
umask 077
read -rsp "LEETCODE_SESSION: " lc_sess && echo
read -rsp "LEETCODE_CSRFTOKEN: " lc_csrf && echo
printf 'LEETCODE_SESSION="%s"\nLEETCODE_CSRFTOKEN="%s"\n' "$lc_sess" "$lc_csrf" >> ~/.env
chmod 600 ~/.env
unset lc_sess lc_csrf
```

Premium problems are included by default across `pixi run nebius-prep list-problems`, `recommend`, and `mock-pair`. Pass `--free-only` only as an opt-in
fallback flag when practicing on a machine without an authenticated LeetCode Premium session.

## Nebius Round Calibration & Difficulty Mix

| Interview Stage | Duration & Environment | Typical Problem Profile | Primary Signal Audited |
| --- | --- | --- | --- |
| **Round 1: Preliminary SWE Screen** | 60 min total (~20-25 min coding + ~35 min Linux/network/systems Q&A), plain browser editor, no AI | 1 crisp `Easy` or foundational `Medium` (`R1`) | Fast translation of requirements to clean runnable code, explicit Big-O, zero off-by-one bugs, boundary discipline |
| **Round 2: Technical Live Coding** | 90 min total, plain browser editor, autocomplete off, strict no-AI rule | **2 problems** (~80% `Medium`, ~20% `Hard`): Problem 1 (`R2-P1`, 35-40 min) + Problem 2 (`R2-P2`, 45-50 min) | Pre-code invariant planning, optimal auxiliary space, descriptive production identifiers, dry-run self-debugging, test rigor |

---

## 1. In-Place String/Buffer & Two-Pointer Compaction (`in-place-buffers`)

Nebius interviewers heavily favor in-place buffer compaction, wire framing, and string tokenization tasks because they immediately expose sloppy off-by-one
index math, unnecessary heap allocations, and poor variable naming (`i`, `j`, `tmp`).

| ID | Exact Slug | Difficulty | Access | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- | --- |
| `88` | `merge-sorted-array` | Easy | Free | `R1` | `O(m + n)` / `O(1)` | Reverse write-cursor discipline preventing unread tail overwrite in pre-allocated buffers. |
| `443` | `string-compression` | Medium | Free | `R1`, `R2-P1` | `O(n)` / `O(1)` | Canonical read/write two-pointer run-length encoding directly into a caller-owned byte/char slice; tests multi-digit count serialization without extra buffers. |
| `151` | `reverse-words-in-a-string` | Medium | Free | `R1`, `R2-P1` | `O(n)` / `O(1)` mutable (`O(n)` immutable) | Tests whitespace compaction + full/range reversal in mutable C++23/Rust/C23/Go buffers and clean ASCII vs UTF-8 assumptions. |
| `186` | `reverse-words-in-a-string-ii` | Medium | Premium | `R1`, `R2-P1` | `O(n)` / `O(1)` | Strict in-place mutable `char[]` / `[]byte` full-buffer reverse + word-span reverse with zero heap allocation; exposes off-by-one errors on the final word boundary. |
| `271` | `encode-and-decode-strings` | Medium | Premium | `R1`, `R2-P1` | `O(n)` / `O(1)` beyond output | Length-prefixed binary/text wire framing (`<byte_len>#<payload>`) handling arbitrary embedded delimiters, empty strings, and UTF-8 bytes without escaping ambiguity. |
| `80` | `remove-duplicates-from-sorted-array-ii` | Medium | Free | `R2-P1` | `O(n)` / `O(1)` | Generalizes `k`-multiplicity compaction over sorted telemetry/event arrays using a single invariant (`nums[write_idx - 2]`). |
| `189` | `rotate-array` | Medium | Free | `R1` | `O(n)` / `O(1)` | Three-reversal in-place ring rotation (`k % n` normalization) modeling circular NIC RX/TX descriptor wrap-around math. |
| `75` | `sort-colors` | Medium | Free | `R1`, `R2-P1` | `O(n)` / `O(1)` | Single-pass 3-way Dutch National Flag partition (analogous to partitioning `healthy` / `suspicious` / `hardware_problem` node slices in place). |
| `42` | `trapping-rain-water` | Hard | Free | `R2-P2` | `O(n)` / `O(1)` | Converging two-pointer prefix/suffix watermark invariant reducing `O(n)` auxiliary arrays to `O(1)` space when bounding burst queue depths. |
| `68` | `text-justification` | Hard | Free | `R2-P2` | `O(n)` / `O(1)` beyond output | Classic Round 2 Hard engineering test: zero-trickery modular arithmetic, exact last-line vs single-word padding rules, and clean helper decomposition without `tmp` spaghetti. |

---

## 2. Sliding Window & Telemetry Streams (`sliding-window`)

Directly mirrors Nebius's Backend Interview Guide priorities and fast-loop observability pipelines (`100 ms` gNMI PFC/FEC counters, `1 Hz` DCGM Xid/ECC streams,
and burst rate-limiting).

| ID | Exact Slug | Difficulty | Access | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- | --- |
| `3` | `longest-substring-without-repeating-characters` | Medium | Free | `R1`, `R2-P1` | `O(n)` / `O(min(n, sigma))` | Tests jump-ahead index tracking (`last_seen[byte] >= window_start`) and prompts explicit clarification of 128-ASCII fixed arrays vs arbitrary UTF-8 maps. |
| `340` | `longest-substring-with-at-most-k-distinct-characters` | Medium | Premium | `R1`, `R2-P1` | `O(n)` / `O(k)` | Bounded-cardinality sliding window (`distinct_count <= k` with zero-drop eviction); models tracking active tenant/VLAN/Xid cardinality inside bounded telemetry windows. |
| `362` | `design-hit-counter` | Medium | Premium | `R1`, `R2-P1` | `O(1)` amortized / `O(W)` (`W = 300` buckets) | Fixed-size circular timestamp/count ring (`timestamp % 300`) handling concurrent multi-hit bursts at identical timestamps in `O(1)` space rather than unbounded event queues. |
| `424` | `longest-repeating-character-replacement` | Medium | Free | `R2-P1` | `O(n)` / `O(sigma)` | Non-shrinking / monotonic sliding window under a bounded error budget (`k` tolerated bit/symbol flips in a window). |
| `567` | `permutation-in-string` | Medium | Free | `R2-P1` | `O(n)` / `O(1)` (26-slot array) | Fixed-width rolling frequency-delta matching (`matches == 26` in `O(1)` per step rather than `O(26)` map comparison). |
| `1004` | `max-consecutive-ones-iii` | Medium | Free | `R1`, `R2-P1` | `O(n)` / `O(1)` | Longest contiguous healthy link/heartbeat window tolerating at most `k` transient packet/probe drops. |
| `76` | `minimum-window-substring` | Hard | Free | `R2-P2` | `O(n + m)` / `O(sigma)` | Tests exact `formed == required` contraction invariants to isolate the shortest log/trace span containing a full multi-signal fault signature. |
| `239` | `sliding-window-maximum` | Hard | Free | `R2-P2` | `O(n)` / `O(k)` | Monotonic index deque computing rolling peak PFC pause watermarks or PCIe latency spikes in `O(1)` amortized time per sample. |

---

## 3. Constrained Binary-Tree & Graph DFS/BFS / Topological Dependencies (`trees-graphs-dfs`)

Nebius's Backend Guide explicitly calls out graph/tree traversals, cycle detection, and hierarchical topology analysis (3-tier Leaf/Spine/Root Clos fabrics,
NVLink compute domains, and boot/rollout dependency DAGs).

| ID | Exact Slug | Difficulty | Access | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- | --- |
| `207` | `course-schedule` | Medium | Free | `R1`, `R2-P1` | `O(V + E)` / `O(V + E)` | Directed cycle detection (Kahn BFS in-degree or 3-color iterative DFS) modeling `systemd` unit, Terraform/IaC, or switch rollout deadlocks. |
| `210` | `course-schedule-ii` | Medium | Free | `R2-P1` | `O(V + E)` / `O(V + E)` | Emits deterministic valid execution order for multi-stage bare-metal firmware/driver/KubeVirt bring-up DAGs. |
| `261` | `graph-valid-tree` | Medium | Premium | `R1`, `R2-P1` | `O(V + E)` / `O(V)` | Necessary-and-sufficient tree invariant (`edges.len() == n - 1` plus single connected component via Union-Find or iterative BFS); models loop-free OOB/spanning-tree topology audits. |
| `323` | `number-of-connected-components-in-an-undirected-graph` | Medium | Premium | `R1` | `O(V + E * alpha(V))` / `O(V)` | Union-Find with path compression and union-by-rank isolating partitioned InfiniBand subnet / RoCEv2 POD islands after spine link cuts. |
| `1136` | `parallel-courses` | Medium | Premium | `R2-P1`, `R2-P2` | `O(V + E)` / `O(V + E)` | Level-synchronous Kahn topological BFS computing critical-path wave count (minimum staged canary waves to roll firmware across dependent switch/BMC tiers) while detecting cycles. |
| `236` | `lowest-common-ancestor-of-a-binary-tree` | Medium | Free | `R1`, `R2-P1` | `O(n)` / `O(h)` | Isolates the smallest shared blast-radius ancestor (compute tray -> rack Leaf -> POD Spine) above two simultaneously failing GPU endpoints. |
| `98` | `validate-binary-search-tree` | Medium | Free | `R1` | `O(n)` / `O(h)` | Catches candidates who only check parent-child pairs instead of propagating `(min_exclusive, max_exclusive)` widened `int64` / `Option<i64>` bounds; exposes `INT32_MIN`/`INT32_MAX` and duplicate-key traps. |
| `652` | `find-duplicate-subtrees` | Medium | Free | `R2-P1`, `R2-P2` | `O(n)` / `O(n)` | Post-order canonical subtree interning (assigning integer structural IDs `(left_id, val, right_id)` for `O(n)` vs naive `O(n^2)` string serialization); tests duplicate leaf/topology equivalence. |
| `399` | `evaluate-division` | Medium | Free | `R2-P1` | `O((E + Q) * V)` DFS or `O((E + Q) * alpha(V))` UF | Weighted ratio graph / Union-Find with path compression, testing clean handling of unknown nodes, self-queries, and disconnected components. |
| `787` | `cheapest-flights-within-k-stops` | Medium | Free | `R2-P1`, `R2-P2` | `O(k * E)` / `O(V)` | Hop-bounded Bellman-Ford / pruned Dijkstra routing across SRv6 uSID or multi-tier Clos paths with strict hop-count budgets. |
| `269` | `alien-dictionary` | Hard | Premium | `R2-P2` | `O(C + U + min(U^2, N))` / `O(U + min(U^2, N))` | High-bar Round 2 Hard: extracts ordering constraints from adjacent sequences, catches the invalid-prefix trap (`"abc"` before `"ab"` -> `""`), deduplicates edges, and runs cycle-safe topological sort. |
| `124` | `binary-tree-maximum-path-sum` | Hard | Free | `R2-P2` | `O(n)` / `O(h)` | Constrained post-order tree DP separating "best path splitting at current node" from "single-branch gain returned to parent", including all-negative weight trees. |

---

## 4. Interval Merging, Slurm/GPU Scheduling & Heap Allocation (`intervals-scheduling`)

Models Soperator/Slurm GPU reservation windows, maintenance drain coalescing, hot-spare rack concurrency sizing, and priority-queue job dispatch.

| ID | Exact Slug | Difficulty | Access | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- | --- |
| `252` | `meeting-rooms` | Easy | Premium | `R1` | `O(n log n)` / `O(1)` aux | Crisp Round 1 warm-up verifying half-open `[start, end)` boundary discipline (`prev_end <= curr_start` vs `<`) for exclusive single-rack maintenance leases. |
| `56` | `merge-intervals` | Medium | Free | `R1`, `R2-P1` | `O(n log n)` / `O(1)` aux | Coalesces overlapping rack maintenance or BGP `breakglass_lease` windows; tests sort-by-start and inclusive endpoint touching (`a.end == b.start`). |
| `57` | `insert-interval` | Medium | Free | `R2-P1` | `O(n)` / `O(1)` aux | Single-pass insertion into pre-sorted reservations without redundant `O(n log n)` re-sorting. |
| `253` | `meeting-rooms-ii` | Medium | Premium | `R1`, `R2-P1` | `O(n log n)` / `O(n)` | Canonical min-heap of active end times / sweep-line peak concurrency counter sizing minimum GPU trays, Redfish worker slots, or burn-in benches required. |
| `435` | `non-overlapping-intervals` | Medium | Free | `R2-P1` | `O(n log n)` / `O(1)` aux | Greedy sort-by-earliest-end proof maximizing non-conflicting burn-in / diagnostic reservations on a scarce test bench. |
| `2406` | `divide-intervals-into-minimum-number-of-groups` | Medium | Free | `R2-P1`, `R2-P2` | `O(n log n)` / `O(n)` | Inclusive-endpoint (`[left, right]`) counterpart to `#253`: sweep-line or min-heap computing peak concurrent GPU racks/rails required when touching endpoints conflict. |
| `1834` | `single-threaded-cpu` | Medium | Free | `R2-P1`, `R2-P2` | `O(n log n)` / `O(n)` | Dual-stage arrival sorting + `(processing_time, index)` min-heap dispatcher; catches idle-gap clock jumps (`cur_time = max(cur_time, next_enqueue)`) and `int64` time accumulation overflow. |
| `621` | `task-scheduler` | Medium | Free | `R2-P1` | `O(n)` / `O(1)` | Cooldown-spaced command scheduling (analogous to spacing rate-limited BMC Redfish resets or switch gNMI commits across targets). |
| `759` | `employee-free-time` | Hard | Premium | `R2-P2` | `O(N log K)` / `O(K)` | `K`-way min-heap merge across `K` already-sorted per-node/per-rail busy schedules to emit cluster-wide synchronized maintenance / collective checkpoint windows without flattening `O(N log N)`. |
| `1235` | `maximum-profit-in-job-scheduling` | Hard | Free | `R2-P2` | `O(n log n)` / `O(n)` | Sort-by-end DP paired with `upper_bound` binary search maximizing weighted Slurm reserved vs spot GPU batch utilization. |
| `1606` | `find-servers-that-handled-most-number-of-requests` | Hard | Free | `R2-P2` | `O(n log k)` / `O(k)` | Min-heap of `(free_time, server_id)` + ordered set (`BTreeSet` / `std::set` / dual-heap wraparound) routing `i % k` requests onto healthy capacity rings. |

---

## 5. Systems Data Structures (`systems-design-ds`)

Evaluates clean API/struct design, pointer/index invariants, `O(1)` amortized state transitions, bounded concurrency, and MVCC/TTL semantics matching Nebius's
Redfish, YDB, and ring-buffer components.

| ID | Exact Slug | Difficulty | Access | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- | --- |
| `359` | `logger-rate-limiter` | Easy | Premium | `R1` | `O(1)` amortized / `O(unique_window)` | Deduplicating alert/Xid log storms per message signature within a 10-second cooldown; great Round 1 springboard into bounded-memory eviction when unique keys grow unbounded. |
| `146` | `lru-cache` | Medium | Free | `R2-P1`, `R2-P2` | `O(1)` per op / `O(capacity)` | Hash map + sentinel-headed doubly linked list (or arena indices in safe Rust/C23); direct analog to managing a bounded 16-session OpenBMC Redfish pool. |
| `460` | `lfu-cache` | Hard | Free | `R2-P2` | `O(1)` per op / `O(capacity)` | Frequency-bucketed doubly linked lists with `min_freq` tracking; tests multi-index invariant maintenance without stale dangling nodes. |
| `981` | `time-based-key-value-store` | Medium | Free | `R1`, `R2-P1` | `O(1)` set, `O(log n)` get / `O(n)` | Append-only monotonic `(timestamp, value)` slices queried with `upper_bound` binary search; models YDB/NetBox point-in-time configuration intent lookups. |
| `1146` | `snapshot-array` | Medium | Free | `R2-P1` | `O(1)` set/snap, `O(log s)` get / `O(updates)` | Per-slot delta history avoiding `O(length * snaps)` copy explosions during frequent switch/topology state snapshots. |
| `622` | `design-circular-queue` | Medium | Free | `R1`, `R2-P1` | `O(1)` per op / `O(k)` pre-allocated | Fixed-capacity ring buffer (`head` + `len` modulo `cap`, distinguishing empty vs full without dynamic resizing); foundational to Linux NAPI, eBPF, and NVMe `FAIL_STATIC` telemetry rings. |
| `1797` | `design-authentication-manager` | Medium | Free | `R1`, `R2-P1` | `O(1)` amortized / `O(active)` | Lazy expiry queue + hash map for BMC `X-Auth-Token` session leases and `breakglass_lease` TTL renewals without `O(n)` scans on every call. |
| `380` | `insert-delete-getrandom-o1` | Medium | Free | `R2-P1` | `O(1)` per op / `O(n)` | Dense vector + index map swap-remove pattern (`swap_remove` in Rust) used for `O(1)` random healthy-endpoint load balancing and pool membership. |
| `1188` | `design-bounded-blocking-queue` | Medium | Premium | `R2-P1`, `R2-P2` | `O(1)` per op / `O(capacity)` | Producer/consumer backpressure ring guarded by mutex + two condition variables (or counting semaphores) using `while` predicate loops against spurious wakeups. |
| `1242` | `web-crawler-multithreaded` | Medium | Premium | `R2-P2` | `O(V + E)` / `O(V)` | Concurrent graph/fabric topology crawler testing atomic visited-set deduplication before enqueue, bounded worker concurrency, and deadlock-free in-flight work-counter termination. |
| `588` | `design-in-memory-file-system` | Hard | Premium | `R2-P2` | `O(path_len + k log k)` / `O(nodes + bytes)` | Hierarchical inode/trie design (`mkdir -p`, lexicographic `ls` distinguishing file vs directory paths, `addContentToFile`); mirrors Virtual/OCI rootfs metadata trees and `/redfish/v1` URI routing. |
| `295` | `find-median-from-data-stream` | Hard | Free | `R2-P2` | `O(log n)` add, `O(1)` median / `O(n)` | Balanced max-heap / min-heap streaming quantile tracker for online NCCL latency and GPU power median/MAD baselines. |

---

## 6. Concurrency, Bitmask & Binary Search on Capacity (`binary-search-bitmask`)

Tests monotonic predicate binary search over throughput/power ceilings, index-gap arithmetic, compact bit-packing, and thread-synchronization primitives.

| ID | Exact Slug | Difficulty | Access | Round Fit | Target Time / Aux Space | Why Nebius Asks It & Production Analog |
| --- | --- | --- | --- | --- | --- | --- |
| `875` | `koko-eating-bananas` | Medium | Free | `R1`, `R2-P1` | `O(n log M)` / `O(1)` | Clean monotonic predicate `can_finish(rate)` binary search (`lo + (hi - lo) / 2`) with integer ceiling division `(p + rate - 1) / rate` (never float `ceil`). |
| `1011` | `capacity-to-ship-packages-within-d-days` | Medium | Free | `R2-P1` | `O(n log(sum))` / `O(1)` | Computes minimum per-wave NIC/NVMe bandwidth to complete ordered image/checkpoint transfers inside `D` windows (`lo = max(weights)`, `hi = sum(weights)`). |
| `1060` | `missing-element-in-sorted-array` | Medium | Premium | `R1`, `R2-P1` | `O(log n)` / `O(1)` | Binary search over monotonic gap count `missing(idx) = nums[idx] - nums[0] - idx`; models `O(log n)` sequence-gap / dropped-packet / missing-VLAN-ID lookup in sorted telemetry indices. |
| `33` | `search-in-rotated-sorted-array` | Medium | Free | `R1` | `O(log n)` / `O(1)` | Exact `<=` vs `<` half-sorted ring predicate discipline for binary-searching wrapped monotonic epoch logs in fixed-capacity SoL ring files. |
| `137` | `single-number-ii` | Medium | Free | `R1`, `R2-P1` | `O(n)` / `O(1)` | `O(1)`-space mod-3 bitwise state machine (`ones`, `twos`) with signed two's-complement discipline for 3-node Ring Replay SDC tensor-fingerprint triangulation. |
| `410` | `split-array-largest-sum` | Hard | Free | `R2-P2` | `O(n log(sum))` / `O(1)` | Minimizes maximum shard/worker load across `k` contiguous partitions via parametric binary search. |
| `2141` | `maximum-running-time-of-n-computers` | Hard | Free | `R2-P2` | `O(m log(sum / n))` / `O(1)` | Parametric binary search (`sum(min(b, T)) >= n * T`) modeling cluster runtime under pooled power/UPS/spare-tray budgets; requires `int64` overflow protection. |
| `847` | `shortest-path-visiting-all-nodes` | Hard | Free | `R2-P2` | `O(n^2 * 2^n)` / `O(n * 2^n)` | Multi-source `(node, visited_bitmask)` BFS state encoding generating minimal multi-hop RDMA loopback probe tours across 8-rail switches. |
| `187` | `repeated-dna-sequences` | Medium | Free | `R2-P1` | `O(n)` / `O(n)` | 20-bit rolling bitmask (`((mask << 2) | code) & ((1 << 20) - 1)`) avoiding 10-character substring allocations on every step. |
| `260` | `single-number-iii` | Medium | Free | `R2-P1` | `O(n)` / `O(1)` | Isolates lowest set XOR bit (`diff & (~diff + 1)` using unsigned cast in C/C++ to avoid `INT32_MIN` UB!) to partition two unpaired fault/parity IDs in `O(1)` space. |
| `1117` | `building-h2o` | Medium | Free | `R2-P1`, `R2-P2` | `O(n)` / `O(1)` sync state | Barrier + semaphore coordination (`cpp`, `python3`, `golang`, `c` snippets on LeetCode) testing deadlock-free multi-thread rendezvous without busy-spinning. |

---

## 10 Curated 90-Minute Round 2 Mock Pairs (`R2-P1` to `R2-P10`)

Use these zero-overlap pairs when running a full 90-minute Mode 2 session (Problem 1: 35-40 min `Medium`; Problem 2: 45-50 min `Medium-Hard` or `Hard`). Pairs
`R2-P1` through `R2-P6` use Free problems; pairs `R2-P7` through `R2-P10` exercise high-signal **LeetCode Premium** Nebius scenarios:

1. **`R2-P1` (AI Infra Buffer + Systems DS, Free)**: `#443 string-compression` (`Medium`) -> `#146 lru-cache` (`Medium`, strict `O(1)` intrusive list + BMC
   session pool follow-up).
2. **`R2-P2` (Networks Telemetry + Rolling Peak Deque, Free)**: `#1004 max-consecutive-ones-iii` (`Medium`) -> `#239 sliding-window-maximum` (`Hard`).
3. **`R2-P3` (Rollout DAG + Fleet Load Balancing, Free)**: `#210 course-schedule-ii` (`Medium`) -> `#1606 find-servers-that-handled-most-number-of-requests`
   (`Hard`).
4. **`R2-P4` (Slurm Reservations + Power/Capacity Budget, Free)**: `#2406 divide-intervals-into-minimum-number-of-groups` (`Medium`) ->
   `#2141 maximum-running-time-of-n-computers` (`Hard`).
5. **`R2-P5` (Tree Blast-Radius + Frequency Eviction, Free)**: `#652 find-duplicate-subtrees` (`Medium`, `O(n)` integer ID interning) -> `#460 lfu-cache`
   (`Hard`).
6. **`R2-P6` (MVCC Intent Store + Constrained Tree DP, Free)**: `#981 time-based-key-value-store` (`Medium`) -> `#124 binary-tree-maximum-path-sum` (`Hard`).
7. **`R2-P7` (Zero-Alloc Buffer Reversal + Ordering Constraint DAG, Premium)**: `#186 reverse-words-in-a-string-ii` (`Medium`, `Premium`) ->
   `#269 alien-dictionary` (`Hard`, `Premium`).
8. **`R2-P8` (Bounded Telemetry Ring Counter + In-Memory Namespace Tree, Premium)**: `#362 design-hit-counter` (`Medium`, `Premium`) ->
   `#588 design-in-memory-file-system` (`Hard`, `Premium`).
9. **`R2-P9` (Peak GPU Rack Allocation + K-Way Cluster Free-Window Merge, Premium)**: `#253 meeting-rooms-ii` (`Medium`, `Premium`) ->
   `#759 employee-free-time` (`Hard`, `Premium`).
10. **`R2-P10` (Length-Prefixed Wire Framing + Bounded Concurrent Fabric Crawler, Premium)**: `#271 encode-and-decode-strings` (`Medium`, `Premium`) ->
    `#1242 web-crawler-multithreaded` (`Medium`, `Premium`, concurrent worker termination + lock hygiene).
