"""Curated free LeetCode problem registry mapped to Nebius Round 1 & Round 2."""

import hashlib

from nebius_prep.models import (
    Difficulty,
    InterviewRound,
    MockPairRecommendation,
    ProblemCategory,
    ProblemEntry,
    TargetLanguage,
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
        "Go 1.24+ is supported immediately in nebius-coding-proctor live browser-style drills "
        "and nebius-prep katas; /leetcode-setup currently scaffolds cpp, python, and rust until "
        "the repository Go LeetCode track is added."
    ),
}

NEBIUS_PROBLEM_CATALOG: tuple[ProblemEntry, ...] = (
    # 1. in-place-buffers (6 free problems)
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
    # 2. sliding-window (6 free problems)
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
        rounds=(1,),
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
    # 3. trees-graphs-dfs (6 free problems)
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
    # 4. intervals-scheduling (6 free problems)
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
        nebius_rationale="Free LeetCode concurrency peak tracker analogous to minimum GPU/room allocation.",
        production_constraints=_COMMON_PRODUCTION_CONSTRAINTS,
        systems_followup_anchor="Sizing standby GB200 compute-tray pools for overlapping tenant reservations.",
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
    # 5. systems-design-ds (6 free problems)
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
    # 6. binary-search-bitmask (6 free problems)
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
) -> tuple[ProblemEntry, ...]:
    """Filters the curated free Nebius LeetCode catalog.

    Args:
        interview_round: Optional round filter (``1`` or ``2``).
        category: Optional Nebius pattern category filter.
        difficulty: Optional LeetCode difficulty filter.

    Returns:
        Tuple of matching ``ProblemEntry`` records in catalog order.
    """
    results: list[ProblemEntry] = []
    for entry in NEBIUS_PROBLEM_CATALOG:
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


def recommend_problems(
    *,
    interview_round: InterviewRound | None = None,
    category: ProblemCategory | None = None,
    difficulty: Difficulty | None = None,
    count: int = 1,
    seed: int | None = None,
) -> tuple[ProblemEntry, ...]:
    """Recommends non-premium Nebius LeetCode problems matching filter criteria.

    Args:
        interview_round: Optional round filter (``1`` or ``2``).
        category: Optional Nebius pattern category filter.
        difficulty: Optional LeetCode difficulty filter.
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
    )
    if not candidates:
        msg = (
            "No free Nebius problems matched "
            f"round={interview_round!r}, category={category!r}, difficulty={difficulty!r}."
        )
        raise ValueError(msg)

    ordered = _deterministic_order(candidates, seed)
    return ordered[:count]


def build_mock_pair(
    *,
    language: TargetLanguage = "python",
    category: ProblemCategory | None = None,
    seed: int | None = None,
) -> MockPairRecommendation:
    """Selects a 90-minute Round 2 mock pair (1 Medium + 1 Hard) without spoilers.

    Args:
        language: Target implementation language (`cpp`, `python`, `rust`, `go`).
        category: Optional category constraint for Problem 1.
        seed: Optional deterministic seed for reproducible pair generation.

    Returns:
        ``MockPairRecommendation`` containing Problem 1 (Medium) and Problem 2 (Hard).

    Raises:
        ValueError: If no matching Medium or Hard Round 2 problems exist.
    """
    medium_pool = list_problems(
        interview_round=2,
        category=category,
        difficulty="Medium",
    )
    if not medium_pool:
        msg = f"No Round 2 Medium problems available for category={category!r}."
        raise ValueError(msg)

    seed_one = seed
    seed_two = None if seed is None else seed + 10_007
    problem_one = _deterministic_order(medium_pool, seed_one)[0]

    cross_category_hards = tuple(
        item
        for item in list_problems(interview_round=2, difficulty="Hard")
        if item.category != problem_one.category and item.slug != problem_one.slug
    )
    fallback_hards = list_problems(
        interview_round=2,
        category=category,
        difficulty="Hard",
    )
    hard_pool = cross_category_hards if category is None else fallback_hards
    if not hard_pool:
        msg = f"No Round 2 Hard problems available for category={category!r}."
        raise ValueError(msg)

    problem_two = _deterministic_order(hard_pool, seed_two)[0]
    return MockPairRecommendation(
        language=language,
        problem_one=problem_one,
        problem_two=problem_two,
        language_support_note=language_support_note(language),
    )
