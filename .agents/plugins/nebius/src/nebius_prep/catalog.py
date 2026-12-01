"""Curated Free and LeetCode Premium problem registry mapped to Nebius Round 1 & Round 2."""

import hashlib

from nebius_prep.models import (
    Difficulty,
    InterviewRound,
    MockPairRecommendation,
    ProblemCategory,
    ProblemEntry,
    TargetLanguage,
)


PREMIUM_AUTH_NOTE: str = (
    "LeetCode Premium problem: ensure LEETCODE_SESSION (and optional "
    "LEETCODE_CSRFTOKEN) is set in ~/.env so leetcode-mcp authenticates "
    "automatically."
)

_COMMON_PRODUCTION_CONSTRAINTS: tuple[str, ...] = (
    "State step-by-step plan, time/auxiliary space Big-O, and boundary cases before coding.",
    "Use descriptive domain identifiers (forbid throwaway names such as tmp, arr2, res1).",
    "Eliminate redundant passes and unnecessary intermediate heap allocations.",
)

_LANGUAGE_SUPPORT_NOTES: dict[TargetLanguage, str] = {
    "cpp": "Supported natively by /leetcode-setup (ISO C++23 + GoogleTest under src/cpp/leet_code/).",
    "python": "Supported natively by /leetcode-setup (Python 3.15 + pytest 9+ under src/python/leet_code/).",
    "rust": "Supported natively by /leetcode-setup (Rust 1.100+ Ed. 2024 under src/rust/leet_code/).",
    "go": (
        "Go 1.27+ (1.27.4) is supported immediately in nebius-coding-proctor live "
        "browser-style drills and nebius-prep katas; /leetcode-setup currently "
        "scaffolds cpp, python, and rust until the repository Go LeetCode track "
        "is added."
    ),
}

NEBIUS_PROBLEM_CATALOG: tuple[ProblemEntry, ...] = (
    # 1. in-place-buffers (2 Premium + 8 Free = 10 problems)
    ProblemEntry(
        frontend_id=186,
        slug="reverse-words-in-a-string-ii",
        title="Reverse Words in a String II",
        difficulty="Medium",
        category="in-place-buffers",
        rounds=(1, 2),
        is_paid_only=True,
        nebius_rationale="Tests strict O(1) auxiliary space two-phase slice reversal on mutable byte buffers.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="In-place tokenization of pre-allocated ring-buffer frames without heap copies.",
    ),
    ProblemEntry(
        frontend_id=271,
        slug="encode-and-decode-strings",
        title="Encode and Decode Strings",
        difficulty="Medium",
        category="in-place-buffers",
        rounds=(1, 2),
        is_paid_only=True,
        nebius_rationale="Evaluates binary-safe length-prefixed wire framing immune to embedded delimiter bytes.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Framing arbitrary UTF-8/binary Redfish and gNMI metadata payloads over byte streams.",
    ),
    ProblemEntry(
        frontend_id=443,
        slug="string-compression",
        title="String Compression",
        difficulty="Medium",
        category="in-place-buffers",
        rounds=(1, 2),
        nebius_rationale="Tests O(1) auxiliary space read/write cursor discipline on wire/log buffers.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Serial-over-LAN (SoL) ring-buffer compaction without per-line heap churn.",
    ),
    ProblemEntry(
        frontend_id=151,
        slug="reverse-words-in-a-string",
        title="Reverse Words in a String",
        difficulty="Medium",
        category="in-place-buffers",
        rounds=(1, 2),
        nebius_rationale="Evaluates whitespace normalization and mutable byte-slice compaction discipline.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Zero-copy kernel command-line and iPXE parameter normalization.",
    ),
    ProblemEntry(
        frontend_id=80,
        slug="remove-duplicates-from-sorted-array-ii",
        title="Remove Duplicates from Sorted Array II",
        difficulty="Medium",
        category="in-place-buffers",
        rounds=(1,),
        nebius_rationale="Probes clean loop invariants without off-by-one overwrites in bounded arrays.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Deduplicating sorted telemetry sample bursts in fixed-size host rings.",
    ),
    ProblemEntry(
        frontend_id=189,
        slug="rotate-array",
        title="Rotate Array",
        difficulty="Medium",
        category="in-place-buffers",
        rounds=(1,),
        nebius_rationale="Checks modular arithmetic edge cases and O(1) auxiliary memory mutation.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Circular descriptor ring wrap-around math in NIC RX/TX queues.",
    ),
    ProblemEntry(
        frontend_id=75,
        slug="sort-colors",
        title="Sort Colors",
        difficulty="Medium",
        category="in-place-buffers",
        rounds=(1,),
        nebius_rationale="Validates single-pass multi-pointer partitioning under tight pointer bounds.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Partitioning GPU nodes into healthy, suspicious, and hardware_problem pools.",
    ),
    ProblemEntry(
        frontend_id=88,
        slug="merge-sorted-array",
        title="Merge Sorted Array",
        difficulty="Easy",
        category="in-place-buffers",
        rounds=(1,),
        nebius_rationale="Tests reverse write-cursor discipline preventing unread tail overwrite in pre-allocated buffers.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Merging sorted per-core telemetry batches in place without scratch heap allocations.",
    ),
    ProblemEntry(
        frontend_id=42,
        slug="trapping-rain-water",
        title="Trapping Rain Water",
        difficulty="Hard",
        category="in-place-buffers",
        rounds=(2,),
        nebius_rationale="Round 2 stretch test for reducing O(N) auxiliary prefix arrays to O(1) space.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Bounding burst queue depth across uneven egress link capacities.",
    ),
    ProblemEntry(
        frontend_id=68,
        slug="text-justification",
        title="Text Justification",
        difficulty="Hard",
        category="in-place-buffers",
        rounds=(2,),
        nebius_rationale="Classic Round 2 Hard testing exact modular padding rules, last-line edge cases, and helper clarity.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Formatting fixed-column serial console and Redfish diagnostic tables without buffer overruns.",
    ),
    # 2. sliding-window (2 Premium + 6 Free = 8 problems)
    ProblemEntry(
        frontend_id=362,
        slug="design-hit-counter",
        title="Design Hit Counter",
        difficulty="Medium",
        category="sliding-window",
        rounds=(1, 2),
        is_paid_only=True,
        nebius_rationale="Probes fixed-bucket circular timestamp aggregation vs unbounded event queues.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="300-second rolling Xid/PFC burst counters under high-concurrency telemetry ingestion.",
    ),
    ProblemEntry(
        frontend_id=340,
        slug="longest-substring-with-at-most-k-distinct-characters",
        title="Longest Substring with At Most K Distinct Characters",
        difficulty="Medium",
        category="sliding-window",
        rounds=(1, 2),
        is_paid_only=True,
        nebius_rationale="Tests exact zero-count map eviction invariants including k=0 boundary discipline.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Bounding distinct active flow/tenant labels in fixed-SRAM telemetry windows.",
    ),
    ProblemEntry(
        frontend_id=3,
        slug="longest-substring-without-repeating-characters",
        title="Longest Substring Without Repeating Characters",
        difficulty="Medium",
        category="sliding-window",
        rounds=(1, 2),
        nebius_rationale="Core Round 1/2 window state maintenance with ASCII vs UTF-8 boundary awareness.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Streaming Xid and SXid fault correlation windows per GPU tray.",
    ),
    ProblemEntry(
        frontend_id=424,
        slug="longest-repeating-character-replacement",
        title="Longest Repeating Character Replacement",
        difficulty="Medium",
        category="sliding-window",
        rounds=(1, 2),
        nebius_rationale="Tests monotonic window invariants and avoiding O(alphabet) inner rescans.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Tolerating transient optical FEC symbol bursts before tripping link drain.",
    ),
    ProblemEntry(
        frontend_id=567,
        slug="permutation-in-string",
        title="Permutation in String",
        difficulty="Medium",
        category="sliding-window",
        rounds=(1, 2),
        nebius_rationale="Measures fixed-width frequency accounting with incremental delta updates.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Matching packet-header signature sequences in user-space telemetry taps.",
    ),
    ProblemEntry(
        frontend_id=1004,
        slug="max-consecutive-ones-iii",
        title="Max Consecutive Ones III",
        difficulty="Medium",
        category="sliding-window",
        rounds=(1, 2),
        nebius_rationale="Cleanly tests error-budget window shrinking on binary health probe streams.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Evaluating ClusterMAX node uptime windows under bounded probe error budgets.",
    ),
    ProblemEntry(
        frontend_id=76,
        slug="minimum-window-substring",
        title="Minimum Window Substring",
        difficulty="Hard",
        category="sliding-window",
        rounds=(2,),
        nebius_rationale="Classic Round 2 Hard testing exact deficit counters and minimal span tracking.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Pinpointing minimal log spans containing all multi-rail failure symptoms.",
    ),
    ProblemEntry(
        frontend_id=239,
        slug="sliding-window-maximum",
        title="Sliding Window Maximum",
        difficulty="Hard",
        category="sliding-window",
        rounds=(2,),
        nebius_rationale="Evaluates amortized O(1) deque invariants over high-rate metric streams.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Tracking rolling peak GPU junction temperature and 50V shelf power spikes.",
    ),
    # 3. trees-graphs-dfs (4 Premium + 8 Free = 12 problems)
    ProblemEntry(
        frontend_id=261,
        slug="graph-valid-tree",
        title="Graph Valid Tree",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(1, 2),
        is_paid_only=True,
        nebius_rationale="Tests E == V - 1 short-circuit invariant combined with Union-Find or iterative BFS/DFS.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Verifying loop-free management spanning trees and OOB BMC switch topologies.",
    ),
    ProblemEntry(
        frontend_id=323,
        slug="number-of-connected-components-in-an-undirected-graph",
        title="Number of Connected Components in an Undirected Graph",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(1,),
        is_paid_only=True,
        nebius_rationale="Evaluates Union-Find path compression + union-by-rank vs iterative graph traversal.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Counting isolated NVLink / InfiniBand rail partitions after spine link flaps.",
    ),
    ProblemEntry(
        frontend_id=1136,
        slug="parallel-courses",
        title="Parallel Courses",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(2,),
        is_paid_only=True,
        nebius_rationale="Measures critical-path depth across level-synchronous Kahn topological waves with cycle detection.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Computing minimum staged firmware/SONiC rollout waves across dependent switch tiers.",
    ),
    ProblemEntry(
        frontend_id=269,
        slug="alien-dictionary",
        title="Alien Dictionary",
        difficulty="Hard",
        category="trees-graphs-dfs",
        rounds=(2,),
        is_paid_only=True,
        nebius_rationale="High-signal Round 2 Hard catching invalid prefix-length ordering and cycle traps.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Inferring strict hardware bring-up precedence constraints from ordered trace logs.",
    ),
    ProblemEntry(
        frontend_id=207,
        slug="course-schedule",
        title="Course Schedule",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(1, 2),
        nebius_rationale="Tests directed cycle detection across dependency DAGs without recursion overflow.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Validating systemd/firmware staging DAGs (HMC -> SBIOS -> BMC) without deadlocks.",
    ),
    ProblemEntry(
        frontend_id=210,
        slug="course-schedule-ii",
        title="Course Schedule II",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(1, 2),
        nebius_rationale="Validates deterministic topological ordering and disconnected component handling.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Sequencing rack power-up and NVSwitch -> IMEX -> KubeVirt readiness order.",
    ),
    ProblemEntry(
        frontend_id=236,
        slug="lowest-common-ancestor-of-a-binary-tree",
        title="Lowest Common Ancestor of a Binary Tree",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(1, 2),
        nebius_rationale="Probes post-order traversal clarity and handling missing/identical node edge cases.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Finding shared blast-radius switch ancestors (SU Leaf vs POD Core) in fat-trees.",
    ),
    ProblemEntry(
        frontend_id=98,
        slug="validate-binary-search-tree",
        title="Validate Binary Search Tree",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(1,),
        nebius_rationale="Catches 32-bit/64-bit integer boundary overflow traps during range propagation.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Auditing YDB DataShard key-range split boundaries for non-overlapping invariants.",
    ),
    ProblemEntry(
        frontend_id=652,
        slug="find-duplicate-subtrees",
        title="Find Duplicate Subtrees",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(2,),
        nebius_rationale="Tests O(N) post-order integer structural ID interning vs naive O(N^2) string serialization.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Deduplicating identical Leaf/Pod subtree device topologies across NetBox inventories.",
    ),
    ProblemEntry(
        frontend_id=399,
        slug="evaluate-division",
        title="Evaluate Division",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(2,),
        nebius_rationale="Tests weighted graph construction, unknown-node queries, and visited-set hygiene.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Computing relative link oversubscription ratios across multi-tier CLOS fabrics.",
    ),
    ProblemEntry(
        frontend_id=787,
        slug="cheapest-flights-within-k-stops",
        title="Cheapest Flights Within K Stops",
        difficulty="Medium",
        category="trees-graphs-dfs",
        rounds=(2,),
        nebius_rationale="Evaluates hop-bounded Bellman-Ford / pruned Dijkstra routing under strict hop budgets.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Computing lowest-cost SRv6 uSID failover paths within bounded Clos hop ceilings.",
    ),
    ProblemEntry(
        frontend_id=124,
        slug="binary-tree-maximum-path-sum",
        title="Binary Tree Maximum Path Sum",
        difficulty="Hard",
        category="trees-graphs-dfs",
        rounds=(2,),
        nebius_rationale="High-signal Round 2 DFS distinguishing upward return gain from local fork optimum.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Scoring worst-case latency paths across PCIe Gen5 retimers and NVLink switches.",
    ),
    # 4. intervals-scheduling (3 Premium + 8 Free = 11 problems)
    ProblemEntry(
        frontend_id=253,
        slug="meeting-rooms-ii",
        title="Meeting Rooms II",
        difficulty="Medium",
        category="intervals-scheduling",
        rounds=(1, 2),
        is_paid_only=True,
        nebius_rationale="Canonical sweep-line / min-heap peak concurrency sizing with half-open endpoint discipline.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Computing minimum NVL72 compute-tray racks required for overlapping Slurm reservations.",
    ),
    ProblemEntry(
        frontend_id=252,
        slug="meeting-rooms",
        title="Meeting Rooms",
        difficulty="Easy",
        category="intervals-scheduling",
        rounds=(1,),
        is_paid_only=True,
        nebius_rationale="Fast Round 1 check for sort-by-start and adjacent boundary (end == next_start) clarity.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Detecting conflicting single-rack maintenance or BMC firmware flash leases.",
    ),
    ProblemEntry(
        frontend_id=759,
        slug="employee-free-time",
        title="Employee Free Time",
        difficulty="Hard",
        category="intervals-scheduling",
        rounds=(2,),
        is_paid_only=True,
        nebius_rationale="Tests k-way sorted interval merge via min-heap in O(N log K) vs full O(N log N) flatten.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Finding cluster-wide quiet windows across K multi-tenant Slurm/Soperator queues for fabric upgrades.",
    ),
    ProblemEntry(
        frontend_id=56,
        slug="merge-intervals",
        title="Merge Intervals",
        difficulty="Medium",
        category="intervals-scheduling",
        rounds=(1, 2),
        nebius_rationale="Foundational interval coalescing with inclusive-endpoint and unsorted input checks.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Coalescing rack maintenance windows and Slurm Soperator drain reservations.",
    ),
    ProblemEntry(
        frontend_id=57,
        slug="insert-interval",
        title="Insert Interval",
        difficulty="Medium",
        category="intervals-scheduling",
        rounds=(1, 2),
        nebius_rationale="Tests clean linear-scan boundary logic without re-sorting an already sorted schedule.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Splicing emergency Day-N hardware burn-in reservations into active GPU calendars.",
    ),
    ProblemEntry(
        frontend_id=435,
        slug="non-overlapping-intervals",
        title="Non-Overlapping Intervals",
        difficulty="Medium",
        category="intervals-scheduling",
        rounds=(1, 2),
        nebius_rationale="Checks greedy ordering correctness and tie-breaking on back-to-back leases.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Maximizing non-conflicting firmware canary rollouts under rack power budgets.",
    ),
    ProblemEntry(
        frontend_id=2406,
        slug="divide-intervals-into-minimum-number-of-groups",
        title="Divide Intervals Into Minimum Number of Groups",
        difficulty="Medium",
        category="intervals-scheduling",
        rounds=(2,),
        nebius_rationale="Inclusive-endpoint concurrency peak tracker complementing half-open Meeting Rooms II.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Sizing standby GB200 compute-tray pools for overlapping tenant reservations.",
    ),
    ProblemEntry(
        frontend_id=1834,
        slug="single-threaded-cpu",
        title="Single-Threaded CPU",
        difficulty="Medium",
        category="intervals-scheduling",
        rounds=(2,),
        nebius_rationale="Tests arrival-sorted min-heap dispatch, idle-gap clock jumps, and 64-bit timestamp overflow hygiene.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Dispatching non-preemptive BMC firmware flash jobs by shortest duration with deterministic tie-breaking.",
    ),
    ProblemEntry(
        frontend_id=621,
        slug="task-scheduler",
        title="Task Scheduler",
        difficulty="Medium",
        category="intervals-scheduling",
        rounds=(2,),
        nebius_rationale="Tests cooldown-constrained scheduling math and priority-queue vs closed-form tradeoffs.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Pacing per-BMC Redfish firmware queries under strict cooldown intervals.",
    ),
    ProblemEntry(
        frontend_id=1235,
        slug="maximum-profit-in-job-scheduling",
        title="Maximum Profit in Job Scheduling",
        difficulty="Hard",
        category="intervals-scheduling",
        rounds=(2,),
        nebius_rationale="Round 2 Hard combining interval sorting, binary search, and DP state transitions.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Scheduling spot vs reserved multi-GPU Slurm batch jobs for maximum utilization.",
    ),
    ProblemEntry(
        frontend_id=1606,
        slug="find-servers-that-handled-most-number-of-requests",
        title="Find Servers That Handled Most Number of Requests",
        difficulty="Hard",
        category="intervals-scheduling",
        rounds=(2,),
        nebius_rationale="Evaluates busy-heap + ordered-ring wrap-around routing onto healthy server pools.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Routing Regional Provisioning API RPCs across modulo-ring workers during node drains.",
    ),
    # 5. systems-design-ds (4 Premium + 8 Free = 12 problems)
    ProblemEntry(
        frontend_id=1242,
        slug="web-crawler-multithreaded",
        title="Web Crawler Multithreaded",
        difficulty="Medium",
        category="systems-design-ds",
        rounds=(2,),
        is_paid_only=True,
        nebius_rationale="Tests bounded worker pools, atomic deduplication before enqueue, and deadlock-free termination.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Concurrent fleet-wide Redfish / gNMI topology discovery across 50,000 endpoints.",
    ),
    ProblemEntry(
        frontend_id=1188,
        slug="design-bounded-blocking-queue",
        title="Design Bounded Blocking Queue",
        difficulty="Medium",
        category="systems-design-ds",
        rounds=(2,),
        is_paid_only=True,
        nebius_rationale="Probes condition-variable `while` predicate loops and spurious-wakeup-safe ring buffers.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Backpressure-bounded producer/consumer telemetry rings between NIC pollers and exporters.",
    ),
    ProblemEntry(
        frontend_id=359,
        slug="logger-rate-limiter",
        title="Logger Rate Limiter",
        difficulty="Easy",
        category="systems-design-ds",
        rounds=(1,),
        is_paid_only=True,
        nebius_rationale="Tests TTL deduplication state and memory eviction when unique message keys grow unboundedly.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Suppressing flapping optical transceiver and Xid alert storms in NOC pipelines.",
    ),
    ProblemEntry(
        frontend_id=588,
        slug="design-in-memory-file-system",
        title="Design In-Memory File System",
        difficulty="Hard",
        category="systems-design-ds",
        rounds=(2,),
        is_paid_only=True,
        nebius_rationale="Round 2 Hard testing clean trie/inode hierarchy separation and lexicographical directory views.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Modeling tmpfs / squashfs initramfs overlay trees and hierarchical NetBox device paths.",
    ),
    ProblemEntry(
        frontend_id=146,
        slug="lru-cache",
        title="LRU Cache",
        difficulty="Medium",
        category="systems-design-ds",
        rounds=(1, 2),
        nebius_rationale="Signature systems coding test for O(1) pointer manipulation and sentinel node safety.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Bounding Rack Redfish Proxy X-Auth-Token pools to avoid 8-16 BMC slot exhaustion.",
    ),
    ProblemEntry(
        frontend_id=981,
        slug="time-based-key-value-store",
        title="Time Based Key-Value Store",
        difficulty="Medium",
        category="systems-design-ds",
        rounds=(1, 2),
        nebius_rationale="Evaluates MVCC-style timestamped lookups and exact upper-bound binary search.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Point-in-time YDB MVCC snapshot reads for historical GPU health auditing.",
    ),
    ProblemEntry(
        frontend_id=1146,
        slug="snapshot-array",
        title="Snapshot Array",
        difficulty="Medium",
        category="systems-design-ds",
        rounds=(2,),
        nebius_rationale="Tests copy-on-write delta storage vs naive O(N) full-array cloning per snapshot.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Compacting Golden PCR / FirmwareInventory catalog revisions across 50k servers.",
    ),
    ProblemEntry(
        frontend_id=380,
        slug="insert-delete-getrandom-o1",
        title="Insert Delete GetRandom O(1)",
        difficulty="Medium",
        category="systems-design-ds",
        rounds=(1, 2),
        nebius_rationale="Checks swap-with-tail index map consistency especially when deleting the last slot.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Sampling healthy standby servers in O(1) from READY_POOL for instant boot.",
    ),
    ProblemEntry(
        frontend_id=622,
        slug="design-circular-queue",
        title="Design Circular Queue",
        difficulty="Medium",
        category="systems-design-ds",
        rounds=(1, 2),
        nebius_rationale="Validates fixed-capacity head/length modulo arithmetic distinguishing empty vs full rings.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Pre-allocated Linux NAPI, eBPF ringbuf, and NVMe FAIL_STATIC telemetry queues.",
    ),
    ProblemEntry(
        frontend_id=1797,
        slug="design-authentication-manager",
        title="Design Authentication Manager",
        difficulty="Medium",
        category="systems-design-ds",
        rounds=(1, 2),
        nebius_rationale="Tests lazy expiry queue + hash map amortized O(1) TTL lease renewals without full-map scans.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Managing OpenBMC X-Auth-Token session TTLs and breakglass_lease renewals at scale.",
    ),
    ProblemEntry(
        frontend_id=460,
        slug="lfu-cache",
        title="LFU Cache",
        difficulty="Hard",
        category="systems-design-ds",
        rounds=(2,),
        nebius_rationale="High-bar Round 2 Hard testing multi-index invariant maintenance at capacity=0/1.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="POD-local HTTP caching proxy eviction for 3.5 GiB OCI squashfs boot images.",
    ),
    ProblemEntry(
        frontend_id=295,
        slug="find-median-from-data-stream",
        title="Find Median from Data Stream",
        difficulty="Hard",
        category="systems-design-ds",
        rounds=(2,),
        nebius_rationale="Tests dual-heap balancing invariants for streaming quantile observability.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Online median/MAD baseline tracking for NCCL latency and GPU power telemetry.",
    ),
    # 6. binary-search-bitmask (1 Premium + 10 Free = 11 problems)
    ProblemEntry(
        frontend_id=1060,
        slug="missing-element-in-sorted-array",
        title="Missing Element in Sorted Array",
        difficulty="Medium",
        category="binary-search-bitmask",
        rounds=(1, 2),
        is_paid_only=True,
        nebius_rationale="Tests monotonic missing-count predicate `nums[idx] - nums[0] - idx` binary search in O(log N).",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Locating the k-th dropped packet/fencing sequence number across sparse monotonic logs.",
    ),
    ProblemEntry(
        frontend_id=875,
        slug="koko-eating-bananas",
        title="Koko Eating Bananas",
        difficulty="Medium",
        category="binary-search-bitmask",
        rounds=(1, 2),
        nebius_rationale="Canonical monotonic predicate binary search over throughput rates with ceiling division.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Sizing YDB SchemeShard background compaction rate limits to finish within SLA.",
    ),
    ProblemEntry(
        frontend_id=1011,
        slug="capacity-to-ship-packages-within-d-days",
        title="Capacity To Ship Packages Within D Days",
        difficulty="Medium",
        category="binary-search-bitmask",
        rounds=(1, 2),
        nebius_rationale="Tests tight lower/upper search bounds on sequential batching capacity.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Sizing regional link bandwidth to stream cold-boot squashfs images within 30s.",
    ),
    ProblemEntry(
        frontend_id=33,
        slug="search-in-rotated-sorted-array",
        title="Search in Rotated Sorted Array",
        difficulty="Medium",
        category="binary-search-bitmask",
        rounds=(1,),
        nebius_rationale="Tests exact <= vs < boundary discipline in half-sorted ring structures.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Binary-searching wrapped monotonic epoch logs in fixed-capacity SoL ring files.",
    ),
    ProblemEntry(
        frontend_id=137,
        slug="single-number-ii",
        title="Single Number II",
        difficulty="Medium",
        category="binary-search-bitmask",
        rounds=(1, 2),
        nebius_rationale="Evaluates O(1)-space bitwise state machines and signed two's-complement handling.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="3-node Ring Replay SDC tensor-fingerprint triangulation bitmasks.",
    ),
    ProblemEntry(
        frontend_id=187,
        slug="repeated-dna-sequences",
        title="Repeated DNA Sequences",
        difficulty="Medium",
        category="binary-search-bitmask",
        rounds=(2,),
        nebius_rationale="Tests 20-bit rolling bitmask windowing to avoid per-step substring heap allocations.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Rolling compact bit-packed optical FEC / PCIe AER error-burst signatures.",
    ),
    ProblemEntry(
        frontend_id=260,
        slug="single-number-iii",
        title="Single Number III",
        difficulty="Medium",
        category="binary-search-bitmask",
        rounds=(2,),
        nebius_rationale="Tests unsigned lowest-set-bit XOR partitioning (`diff & (~diff + 1)`) avoiding INT32_MIN UB.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Isolating two unpaired faulty lane/rank IDs from streaming parity checksums in O(1) space.",
    ),
    ProblemEntry(
        frontend_id=1117,
        slug="building-h2o",
        title="Building H2O",
        difficulty="Medium",
        category="binary-search-bitmask",
        rounds=(2,),
        nebius_rationale="Evaluates barrier + counting-semaphore multi-thread rendezvous without busy-spinning or deadlocks.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Synchronizing multi-rail NIC + GPU + NVSwitch readiness barriers before collective launch.",
    ),
    ProblemEntry(
        frontend_id=410,
        slug="split-array-largest-sum",
        title="Split Array Largest Sum",
        difficulty="Hard",
        category="binary-search-bitmask",
        rounds=(2,),
        nebius_rationale="Round 2 Hard testing parametric binary search over worst-case shard load.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Balancing pipeline-parallel (PP) layer partitions across heterogeneous racks.",
    ),
    ProblemEntry(
        frontend_id=2141,
        slug="maximum-running-time-of-n-computers",
        title="Maximum Running Time of N Computers",
        difficulty="Hard",
        category="binary-search-bitmask",
        rounds=(2,),
        nebius_rationale="Tests parametric binary search (`sum(min(b, T)) >= n * T`) with 64-bit overflow protection.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Sizing sustained cluster runtime under pooled rack UPS and hot-spare compute-tray budgets.",
    ),
    ProblemEntry(
        frontend_id=847,
        slug="shortest-path-visiting-all-nodes",
        title="Shortest Path Visiting All Nodes",
        difficulty="Hard",
        category="binary-search-bitmask",
        rounds=(2,),
        nebius_rationale="Tests compact `(node, bitmask)` BFS state encoding for small topology graphs.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Generating minimal multi-hop RDMA loopback probe tours across 8-rail switches.",
    ),
)

CURATED_MOCK_PAIRS: tuple[tuple[str, int, int], ...] = (
    ("R2-P1", 443, 146),
    ("R2-P2", 1004, 239),
    ("R2-P3", 210, 1606),
    ("R2-P4", 2406, 2141),
    ("R2-P5", 652, 460),
    ("R2-P6", 981, 124),
    ("R2-P7", 186, 269),
    ("R2-P8", 362, 588),
    ("R2-P9", 253, 759),
    ("R2-P10", 271, 1242),
)

_PROBLEM_BY_ID: dict[int, ProblemEntry] = {
    entry.frontend_id: entry for entry in NEBIUS_PROBLEM_CATALOG
}
_CURATED_PAIR_BY_ID: dict[str, tuple[int, int]] = {
    pair_key: (id_one, id_two) for pair_key, id_one, id_two in CURATED_MOCK_PAIRS
}


def language_support_note(language: TargetLanguage) -> str:
    """Returns toolchain integration details for the requested target language.

    Args:
        language: Selected implementation language.

    Returns:
        Human-readable note describing ``/leetcode-setup`` and proctor support.
    """
    return _LANGUAGE_SUPPORT_NOTES[language]


def list_problems(
    *,
    interview_round: InterviewRound | None = None,
    category: ProblemCategory | None = None,
    difficulty: Difficulty | None = None,
    include_paid: bool = True,
) -> tuple[ProblemEntry, ...]:
    """Filters the curated Free + LeetCode Premium Nebius problem catalog.

    Args:
        interview_round: Optional round filter (``1`` or ``2``).
        category: Optional Nebius pattern category filter.
        difficulty: Optional LeetCode difficulty filter.
        include_paid: Include LeetCode Premium (``is_paid_only=True``) problems
            by default; pass ``False`` to restrict to public problems only.

    Returns:
        Tuple of matching ``ProblemEntry`` records in catalog order.
    """
    results: list[ProblemEntry] = []
    for entry in NEBIUS_PROBLEM_CATALOG:
        if not include_paid and entry.is_paid_only:
            continue
        if interview_round is not None and interview_round not in entry.rounds:
            continue
        if category is not None and entry.category != category:
            continue
        if difficulty is not None and entry.difficulty != difficulty:
            continue
        results.append(entry)
    return tuple(results)


def _deterministic_order(
    entries: tuple[ProblemEntry, ...],
    seed: int | None,
) -> tuple[ProblemEntry, ...]:
    """Orders entries deterministically using SHA-256 keying when ``seed`` is set.

    Args:
        entries: Candidate problem entries.
        seed: Optional integer seed for reproducible selection.

    Returns:
        Ordered tuple of ``ProblemEntry`` objects.
    """
    if seed is None:
        return entries
    return tuple(
        sorted(
            entries,
            key=lambda item: (
                hashlib.sha256(f"{seed}:{item.slug}".encode()).hexdigest(),
                item.frontend_id,
            ),
        )
    )


def recommend_problems(  # ruff: ignore[too-many-arguments]
    *,
    interview_round: InterviewRound | None = None,
    category: ProblemCategory | None = None,
    difficulty: Difficulty | None = None,
    include_paid: bool = True,
    count: int = 1,
    seed: int | None = None,
) -> tuple[ProblemEntry, ...]:
    """Recommends Nebius Free and LeetCode Premium problems matching filter criteria.

    Args:
        interview_round: Optional round filter (``1`` or ``2``).
        category: Optional Nebius pattern category filter.
        difficulty: Optional LeetCode difficulty filter.
        include_paid: Include LeetCode Premium problems by default; pass ``False``
            for free-only filtering.
        count: Maximum number of problems to return (must be ``>= 1``).
        seed: Optional deterministic seed for reproducible shuffling.

    Returns:
        Tuple of up to ``count`` recommended ``ProblemEntry`` items.

    Raises:
        ValueError: If ``count < 1`` or no catalog entries match the filters.
    """
    if count < 1:
        msg = f"Recommendation count must be >= 1, got {count}."
        raise ValueError(msg)

    candidates = list_problems(
        interview_round=interview_round,
        category=category,
        difficulty=difficulty,
        include_paid=include_paid,
    )
    if not candidates:
        msg = (
            "No Nebius problems matched "
            f"round={interview_round!r}, category={category!r}, "
            f"difficulty={difficulty!r}, include_paid={include_paid!r}."
        )
        raise ValueError(msg)

    ordered = _deterministic_order(candidates, seed)
    return ordered[:count]


def _resolve_curated_pair(
    pair_id: str,
    *,
    language: TargetLanguage,
    include_paid: bool,
) -> MockPairRecommendation:
    """Resolves one of ``R2-P1`` through ``R2-P10`` by identifier.

    Args:
        pair_id: Curated pair identifier (such as ``"R2-P7"``).
        language: Target implementation language.
        include_paid: Whether LeetCode Premium pairs are allowed.

    Returns:
        Resolved ``MockPairRecommendation``.

    Raises:
        ValueError: If ``pair_id`` is unknown or requires Premium with ``include_paid=False``.
    """
    normalized = pair_id.strip().upper()
    ids = _CURATED_PAIR_BY_ID.get(normalized)
    if ids is None:
        valid = ", ".join(key for key, _, _ in CURATED_MOCK_PAIRS)
        msg = f"Unknown pair_id {pair_id!r}. Valid curated Round 2 pairs: {valid}."
        raise ValueError(msg)

    problem_one = _PROBLEM_BY_ID[ids[0]]
    problem_two = _PROBLEM_BY_ID[ids[1]]
    if not include_paid and (problem_one.is_paid_only or problem_two.is_paid_only):
        msg = (
            f"Curated pair {normalized} includes LeetCode Premium problems "
            f"(#{problem_one.frontend_id}, #{problem_two.frontend_id}) and cannot "
            "be selected with include_paid=False (--free-only)."
        )
        raise ValueError(msg)

    return MockPairRecommendation(
        language=language,
        problem_one=problem_one,
        problem_two=problem_two,
        language_support_note=language_support_note(language),
    )


def build_mock_pair(
    *,
    language: TargetLanguage = "python",
    category: ProblemCategory | None = None,
    pair_id: str | None = None,
    include_paid: bool = True,
    seed: int | None = None,
) -> MockPairRecommendation:
    """Selects a 90-minute Round 2 mock pair without algorithmic spoilers.

    Args:
        language: Target implementation language (`cpp`, `python`, `rust`, `go`).
        category: Optional category constraint for Problem 1.
        pair_id: Optional curated pair identifier (``R2-P1`` through ``R2-P10``).
        include_paid: Include LeetCode Premium problems by default; pass ``False``
            for free-only pairing.
        seed: Optional deterministic seed for reproducible pair generation.

    Returns:
        ``MockPairRecommendation`` containing Problem 1 and Problem 2.

    Raises:
        ValueError: If ``pair_id`` is invalid or no matching Round 2 problems exist.
    """
    if pair_id is not None:
        return _resolve_curated_pair(
            pair_id,
            language=language,
            include_paid=include_paid,
        )

    medium_pool = list_problems(
        interview_round=2,
        category=category,
        difficulty="Medium",
        include_paid=include_paid,
    )
    if not medium_pool:
        msg = (
            f"No Round 2 Medium problems available for category={category!r}, "
            f"include_paid={include_paid!r}."
        )
        raise ValueError(msg)

    seed_one = seed
    seed_two = None if seed is None else seed + 10_007
    problem_one = _deterministic_order(medium_pool, seed_one)[0]

    cross_category_hards = tuple(
        item
        for item in list_problems(
            interview_round=2,
            difficulty="Hard",
            include_paid=include_paid,
        )
        if item.category != problem_one.category and item.slug != problem_one.slug
    )
    fallback_hards = list_problems(
        interview_round=2,
        category=category,
        difficulty="Hard",
        include_paid=include_paid,
    )
    hard_pool = cross_category_hards if category is None else fallback_hards
    if not hard_pool:
        msg = (
            f"No Round 2 Hard problems available for category={category!r}, "
            f"include_paid={include_paid!r}."
        )
        raise ValueError(msg)

    problem_two = _deterministic_order(hard_pool, seed_two)[0]
    return MockPairRecommendation(
        language=language,
        problem_one=problem_one,
        problem_two=problem_two,
        language_support_note=language_support_note(language),
    )


def select_mock_pair(
    *,
    language: TargetLanguage = "python",
    category: ProblemCategory | None = None,
    pair_id: str | None = None,
    include_paid: bool = True,
    seed: int | None = None,
) -> MockPairRecommendation:
    """Alias for ``build_mock_pair`` supporting Free + LeetCode Premium Round 2 pairs.

    Args:
        language: Target implementation language (`cpp`, `python`, `rust`, `go`).
        category: Optional category constraint for Problem 1.
        pair_id: Optional curated pair identifier (``R2-P1`` through ``R2-P10``).
        include_paid: Include LeetCode Premium problems by default; pass ``False``
            for free-only pairing.
        seed: Optional deterministic seed for reproducible pair generation.

    Returns:
        ``MockPairRecommendation`` containing Problem 1 and Problem 2.
    """
    return build_mock_pair(
        language=language,
        category=category,
        pair_id=pair_id,
        include_paid=include_paid,
        seed=seed,
    )
