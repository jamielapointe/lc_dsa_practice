"""Tests for ``leet_code.number_of_recent_calls`` (4-tier layout)."""

import bisect
import time

import pytest
from hypothesis import given
from hypothesis import strategies as st

from leet_code.number_of_recent_calls import (
    WINDOW_MS,
    RecentCallsCounter,
    RecentCounter,
)


_MAX_TIMESTAMP = 10**9
_MAX_CALLS = 10_000
_INVALID_T_PATTERN = r"(?i)t|timestamp|positive|increasing|greater|>= ?1|> ?0|invalid"
_INVALID_WINDOW_PATTERN = r"(?i)window_ms|window|greater|>= ?0|non-negative|invalid"


# ---------------------------------------------------------------------------
# Tier 1: Canonical feature coverage (official LeetCode examples)
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize(
    ("pings", "expected"),
    [
        ([1, 100, 3001, 3002], [1, 2, 3, 3]),
    ],
)
def test_canonical_example_recent_counter(
    pings: list[int],
    expected: list[int],
) -> None:
    """Official LeetCode Example 1 returns exact sliding-window request counts."""
    counter = RecentCounter()
    assert [counter.ping(t) for t in pings] == expected


@pytest.mark.unit
@pytest.mark.parametrize(
    ("pings", "expected"),
    [
        ([1, 100, 3001, 3002], [1, 2, 3, 3]),
    ],
)
def test_canonical_example_recent_calls_counter(
    pings: list[int],
    expected: list[int],
) -> None:
    """Idiomatic RecentCallsCounter defaults to WINDOW_MS and tracks len()."""
    counter = RecentCallsCounter()
    assert counter.window_ms == WINDOW_MS
    assert len(counter) == 0
    for t, expected_count in zip(pings, expected, strict=True):
        assert counter.ping(t) == expected_count
        assert len(counter) == expected_count


# ---------------------------------------------------------------------------
# Tier 2: Boundary, corner, edge, and precondition cases
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize("timestamp", [1, _MAX_TIMESTAMP])
def test_single_ping_at_constraint_extremes(timestamp: int) -> None:
    """A single ping at min (1) or max (10**9) timestamp returns 1."""
    counter = RecentCounter()
    assert counter.ping(timestamp) == 1


@pytest.mark.unit
def test_inclusive_3000ms_window_boundary() -> None:
    """Requests at exactly t - 3000 remain included while t - 3001 are evicted."""
    counter = RecentCounter()
    assert counter.ping(1) == 1
    assert counter.ping(1 + WINDOW_MS) == 2
    assert counter.ping(2 + WINDOW_MS) == 2


@pytest.mark.unit
def test_sparse_pings_evict_all_prior_requests() -> None:
    """Pings spaced more than 3000 ms apart always return 1."""
    counter = RecentCounter()
    timestamps = [1, 3002, 6003, 9004, _MAX_TIMESTAMP]
    assert [counter.ping(t) for t in timestamps] == [1, 1, 1, 1, 1]


@pytest.mark.unit
def test_dense_consecutive_pings_saturate_at_3001() -> None:
    """Consecutive millisecond pings grow to 3001 and stay capped at 3001."""
    counter = RecentCounter()
    outputs = [counter.ping(t) for t in range(1, 3010)]
    expected = [*range(1, 3002), *([3001] * 8)]
    assert outputs == expected


@pytest.mark.unit
def test_large_timestamps_near_upper_bound() -> None:
    """Timestamps near 10**9 handle window subtraction and eviction accurately."""
    counter = RecentCounter()
    timestamps = [_MAX_TIMESTAMP - 3001, _MAX_TIMESTAMP - 1, _MAX_TIMESTAMP]
    assert [counter.ping(t) for t in timestamps] == [1, 2, 2]


@pytest.mark.unit
@pytest.mark.parametrize("invalid_t", [0, -1, -3000])
def test_non_positive_timestamp_raises_value_error(invalid_t: int) -> None:
    """Timestamps less than 1 raise ValueError."""
    counter = RecentCounter()
    with pytest.raises(ValueError, match=_INVALID_T_PATTERN):
        counter.ping(invalid_t)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("first_t", "second_t"),
    [
        (10, 10),
        (10, 9),
        (5000, 1),
    ],
)
def test_non_increasing_timestamp_raises_value_error(
    first_t: int,
    second_t: int,
) -> None:
    """Equal or decreasing timestamps raise ValueError."""
    counter = RecentCounter()
    assert counter.ping(first_t) == 1
    with pytest.raises(ValueError, match=_INVALID_T_PATTERN):
        counter.ping(second_t)


@pytest.mark.unit
def test_recent_calls_counter_custom_window_and_len() -> None:
    """Custom positive window_ms exposes window_ms and updates len() on eviction."""
    counter = RecentCallsCounter(window_ms=10)
    assert counter.window_ms == 10
    assert len(counter) == 0

    schedule = [
        (5, 1),
        (10, 2),
        (15, 3),
        (16, 3),
        (27, 1),
    ]
    for timestamp, expected_count in schedule:
        assert counter.ping(timestamp) == expected_count
        assert len(counter) == expected_count


@pytest.mark.unit
def test_recent_calls_counter_zero_window_ms() -> None:
    """Custom window_ms=0 retains only the exact timestamp t and evicts all prior."""
    counter = RecentCallsCounter(window_ms=0)
    assert counter.window_ms == 0
    assert len(counter) == 0

    for timestamp in (1, 2, 3, 100, _MAX_TIMESTAMP):
        assert counter.ping(timestamp) == 1
        assert len(counter) == 1


@pytest.mark.unit
@pytest.mark.parametrize("invalid_window_ms", [-1, -10, -WINDOW_MS])
def test_recent_calls_counter_negative_window_ms_raises_value_error(
    invalid_window_ms: int,
) -> None:
    """Negative window_ms raises ValueError during initialization."""
    with pytest.raises(ValueError, match=_INVALID_WINDOW_PATTERN):
        RecentCallsCounter(window_ms=invalid_window_ms)


@pytest.mark.unit
def test_recent_calls_counter_invalid_ping_preserves_state() -> None:
    """Rejected timestamps leave len() and subsequent valid window counts intact."""
    counter = RecentCallsCounter(window_ms=100)
    with pytest.raises(ValueError, match=_INVALID_T_PATTERN):
        counter.ping(0)
    assert len(counter) == 0

    assert counter.ping(50) == 1
    assert counter.ping(100) == 2
    for bad_t in (0, -5, 50, 99, 100):
        with pytest.raises(ValueError, match=_INVALID_T_PATTERN):
            counter.ping(bad_t)
        assert len(counter) == 2

    assert counter.ping(150) == 3
    assert len(counter) == 3


# ---------------------------------------------------------------------------
# Tier 3: Invariants (Hypothesis property-based tests & differential oracle)
# ---------------------------------------------------------------------------


@pytest.mark.unit
@given(
    timestamps=st.lists(
        st.integers(min_value=1, max_value=15_000),
        min_size=1,
        max_size=100,
        unique=True,
    ).map(sorted)
)
def test_hypothesis_dense_differential_oracle_and_bounds(
    timestamps: list[int],
) -> None:
    """Dense strictly increasing timestamps match binary-search oracle and bounds."""
    counter = RecentCounter()
    seen: list[int] = []
    for idx, t in enumerate(timestamps):
        seen.append(t)
        left = bisect.bisect_left(seen, t - WINDOW_MS)
        expected = len(seen) - left
        actual = counter.ping(t)
        assert actual == expected
        assert 1 <= actual <= min(idx + 1, WINDOW_MS + 1)


@pytest.mark.unit
@given(
    timestamps=st.lists(
        st.integers(min_value=1, max_value=_MAX_TIMESTAMP),
        min_size=1,
        max_size=100,
        unique=True,
    ).map(sorted)
)
def test_hypothesis_wide_range_differential_oracle(
    timestamps: list[int],
) -> None:
    """Full-range strictly increasing timestamps match binary-search oracle."""
    counter = RecentCounter()
    seen: list[int] = []
    for t in timestamps:
        seen.append(t)
        left = bisect.bisect_left(seen, t - WINDOW_MS)
        assert counter.ping(t) == len(seen) - left


@pytest.mark.unit
@given(invalid_t=st.integers(max_value=0))
def test_hypothesis_non_positive_timestamp_always_raises(invalid_t: int) -> None:
    """Any timestamp <= 0 raises ValueError."""
    counter = RecentCounter()
    with pytest.raises(ValueError, match=_INVALID_T_PATTERN):
        counter.ping(invalid_t)


@pytest.mark.unit
@given(
    first_t=st.integers(min_value=1, max_value=_MAX_TIMESTAMP),
    delta=st.integers(min_value=0, max_value=10_000),
)
def test_hypothesis_non_increasing_timestamp_always_raises(
    first_t: int,
    delta: int,
) -> None:
    """Any timestamp <= previous timestamp raises ValueError."""
    counter = RecentCounter()
    assert counter.ping(first_t) == 1
    with pytest.raises(ValueError, match=_INVALID_T_PATTERN):
        counter.ping(first_t - delta)


@pytest.mark.unit
@given(
    window_ms=st.integers(min_value=0, max_value=5_000),
    timestamps=st.lists(
        st.integers(min_value=1, max_value=20_000),
        min_size=1,
        max_size=100,
        unique=True,
    ).map(sorted),
)
def test_hypothesis_custom_window_differential_oracle(
    window_ms: int,
    timestamps: list[int],
) -> None:
    """Arbitrary non-negative window_ms matches bisect oracle and len(counter)."""
    counter = RecentCallsCounter(window_ms=window_ms)
    assert counter.window_ms == window_ms
    assert len(counter) == 0

    seen: list[int] = []
    for idx, t in enumerate(timestamps):
        seen.append(t)
        expected = len(seen) - bisect.bisect_left(seen, t - window_ms)
        actual = counter.ping(t)
        assert actual == expected
        assert len(counter) == expected
        assert 1 <= actual <= min(idx + 1, window_ms + 1)


@pytest.mark.unit
@given(invalid_window_ms=st.integers(max_value=-1))
def test_hypothesis_negative_window_ms_always_raises(invalid_window_ms: int) -> None:
    """Any negative window_ms raises ValueError."""
    with pytest.raises(ValueError, match=_INVALID_WINDOW_PATTERN):
        RecentCallsCounter(window_ms=invalid_window_ms)


# ---------------------------------------------------------------------------
# Tier 4: Stress workloads and online-judge simulation
# ---------------------------------------------------------------------------


@pytest.mark.stress
def test_max_leetcode_constraint_dense_workload() -> None:
    """Max constraint 10,000 consecutive pings finishes well under 1.0s."""
    counter = RecentCounter()
    start = time.perf_counter()
    outputs = [counter.ping(t) for t in range(1, _MAX_CALLS + 1)]
    elapsed = time.perf_counter() - start

    assert elapsed < 1.0
    assert outputs[0] == 1
    assert outputs[3000] == 3001
    assert outputs[-1] == 3001
    assert all(count == 3001 for count in outputs[3000:])


@pytest.mark.stress
def test_max_leetcode_constraint_idiomatic_counter_workload() -> None:
    """Max constraint 10,000 consecutive pings on RecentCallsCounter runs under 1.0s."""
    counter = RecentCallsCounter()
    start = time.perf_counter()
    outputs = [counter.ping(t) for t in range(1, _MAX_CALLS + 1)]
    elapsed = time.perf_counter() - start

    assert elapsed < 1.0
    assert len(counter) == WINDOW_MS + 1
    assert outputs[0] == 1
    assert outputs[WINDOW_MS] == WINDOW_MS + 1
    assert outputs[-1] == WINDOW_MS + 1
