//! 4-Tier integration test suite for LeetCode #933: Number of Recent Calls.

use std::time::{Duration, Instant};

use leet_code::number_of_recent_calls::{
    DEFAULT_CAPACITY, RECENT_WINDOW_MS, RecentCounter, RecentCounterError, RecentRequestTracker,
};

fn assert_idiomatic_sequence(steps: &[(i32, usize)]) -> Result<(), RecentCounterError> {
    let mut tracker = RecentRequestTracker::new();
    assert!(tracker.is_empty(), "new tracker must be empty");
    assert_eq!(tracker.len(), 0, "new tracker len must be 0");

    for (idx, &(t, expected)) in steps.iter().enumerate() {
        let got = tracker.ping(t)?;
        assert_eq!(
            got, expected,
            "RecentRequestTracker::ping({t}) mismatch at step {idx}"
        );
        assert_eq!(
            tracker.len(),
            expected,
            "retained window len() must match returned count at step {idx}"
        );
        assert!(
            !tracker.is_empty(),
            "tracker cannot be empty immediately after ping({t}) at step {idx}"
        );
    }
    Ok(())
}

fn assert_wrapper_sequence(steps: &[(i32, i32)]) {
    let mut counter = RecentCounter::new();
    for (idx, &(t, expected)) in steps.iter().enumerate() {
        let got = counter.ping(t);
        assert_eq!(
            got, expected,
            "RecentCounter::ping({t}) mismatch at step {idx}"
        );
    }
}

// ===========================================================================
// Tier 1: Canonical Examples
// ===========================================================================

#[test]
fn test_canonical_example_1_idiomatic() -> Result<(), RecentCounterError> {
    let steps = [(1, 1), (100, 2), (3_001, 3), (3_002, 3)];
    assert_idiomatic_sequence(&steps)
}

#[test]
fn test_canonical_example_1_leetcode_wrapper() {
    let steps = [(1, 1), (100, 2), (3_001, 3), (3_002, 3)];
    assert_wrapper_sequence(&steps);
}

// ===========================================================================
// Tier 2: Boundary, Window Inclusivity, Extremes & Preconditions
// ===========================================================================

#[test]
fn test_single_ping_and_exact_3000ms_boundary() -> Result<(), RecentCounterError> {
    // t = 1 and t = 3001 are exactly 3000ms apart: both are included in [1, 3001].
    // At t = 3002, lower bound is 2, so t = 1 is evicted -> [3001, 3002] (2).
    // At t = 6001, lower bound is 3001, so 3001 remains included -> [3001, 3002, 6001] (3).
    // At t = 6002, lower bound is 3002, so 3001 is evicted -> [3002, 6001, 6002] (3).
    let steps = [(1, 1), (3_001, 2), (3_002, 2), (6_001, 3), (6_002, 3)];
    assert_idiomatic_sequence(&steps)
}

#[test]
fn test_exact_3001ms_gap_evicts_all_previous() -> Result<(), RecentCounterError> {
    let steps = [(1, 1), (3_002, 1), (6_003, 1), (10_000, 1)];
    assert_idiomatic_sequence(&steps)?;
    assert_wrapper_sequence(&[(1, 1), (3_002, 1), (6_003, 1), (10_000, 1)]);
    Ok(())
}

#[test]
fn test_burst_then_full_window_eviction() -> Result<(), RecentCounterError> {
    let steps = [
        (10, 1),
        (20, 2),
        (30, 3),
        (40, 4),
        (3_010, 5),
        (3_011, 5),
        (6_012, 1),
    ];
    assert_idiomatic_sequence(&steps)?;
    assert_wrapper_sequence(&[
        (10, 1),
        (20, 2),
        (30, 3),
        (40, 4),
        (3_010, 5),
        (3_011, 5),
        (6_012, 1),
    ]);
    Ok(())
}

#[test]
fn test_large_timestamps_up_to_10_pow_9_and_i32_max() -> Result<(), RecentCounterError> {
    let base = 1_000_000_000 - 3_000;
    let steps = [
        (base - 1, 1),
        (base, 2),
        (1_000_000_000, 2),
        (i32::MAX - 3_000, 1),
        (i32::MAX, 2),
    ];
    assert_idiomatic_sequence(&steps)?;
    assert_wrapper_sequence(&[
        (base - 1, 1),
        (base, 2),
        (1_000_000_000, 2),
        (i32::MAX - 3_000, 1),
        (i32::MAX, 2),
    ]);
    Ok(())
}

#[test]
fn test_precondition_errors_and_wrapper_safety() {
    assert_eq!(RECENT_WINDOW_MS, 3_000);
    assert_eq!(DEFAULT_CAPACITY, 3_001);
    assert_eq!(
        RecentCounterError::InvalidTimestamp.to_string(),
        "timestamp must be positive (t >= 1)"
    );
    assert_eq!(
        RecentCounterError::NonIncreasingTimestamp.to_string(),
        "timestamp must be strictly increasing"
    );

    let mut tracker = RecentRequestTracker::new();
    for bad_t in [0, -1, -3_000, i32::MIN] {
        assert_eq!(
            tracker.ping(bad_t),
            Err(RecentCounterError::InvalidTimestamp),
            "non-positive timestamp {bad_t} must be rejected"
        );
        assert!(
            tracker.is_empty(),
            "rejected timestamp {bad_t} must not mutate empty tracker"
        );
    }

    assert_eq!(tracker.ping(100), Ok(1));
    assert_eq!(
        tracker.ping(0),
        Err(RecentCounterError::InvalidTimestamp),
        "InvalidTimestamp takes priority over NonIncreasingTimestamp"
    );
    assert_eq!(
        tracker.ping(100),
        Err(RecentCounterError::NonIncreasingTimestamp)
    );
    assert_eq!(
        tracker.ping(99),
        Err(RecentCounterError::NonIncreasingTimestamp)
    );
    // Retained window must remain untouched after precondition errors.
    assert_eq!(tracker.len(), 1);
    assert_eq!(tracker.ping(200), Ok(2));

    // LeetCode wrapper must never panic on invalid timestamps and must preserve valid state.
    let mut wrapper = RecentCounter::new();
    assert_eq!(wrapper.ping(0), 0);
    assert_eq!(wrapper.ping(-5), 0);
    assert_eq!(wrapper.ping(100), 1);
    assert_eq!(wrapper.ping(100), 0);
    assert_eq!(wrapper.ping(50), 0);
    assert_eq!(wrapper.ping(200), 2);
}

#[test]
fn test_default_and_equality_invariants() -> Result<(), RecentCounterError> {
    let mut default_tracker = RecentRequestTracker::default();
    let mut new_tracker = RecentRequestTracker::new();
    assert_eq!(default_tracker, new_tracker);
    assert!(default_tracker.is_empty());

    assert_eq!(default_tracker.ping(10)?, 1);
    assert_eq!(new_tracker.ping(10)?, 1);
    assert_eq!(default_tracker, new_tracker);

    let mut default_counter = RecentCounter::default();
    let mut new_counter = RecentCounter::new();
    assert_eq!(default_counter, new_counter);
    assert_eq!(default_counter.ping(10), 1);
    assert_eq!(new_counter.ping(10), 1);
    assert_eq!(default_counter, new_counter);
    Ok(())
}

// ===========================================================================
// Tier 3: Invariants & Differential Reference-Oracle Verification
// ===========================================================================

struct XorShift64 {
    state: u64,
}

impl XorShift64 {
    const fn new(seed: u64) -> Self {
        Self {
            state: if seed == 0 {
                0x9e37_79b9_7f4a_7c15
            } else {
                seed
            },
        }
    }

    const fn next_u64(&mut self) -> u64 {
        let mut x = self.state;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.state = x;
        x
    }

    fn next_i32_range(&mut self, low: i32, high_inclusive: i32) -> i32 {
        let low64 = i64::from(low);
        let high64 = i64::from(high_inclusive);
        let span = u64::try_from(high64 - low64 + 1).unwrap_or(1);
        let offset = i64::try_from(self.next_u64() % span).unwrap_or(0);
        i32::try_from(low64 + offset).unwrap_or(low)
    }
}

#[test]
fn test_clone_independence() -> Result<(), RecentCounterError> {
    let mut tracker = RecentRequestTracker::new();
    assert_eq!(tracker.ping(10)?, 1);
    assert_eq!(tracker.ping(500)?, 2);

    let mut cloned = tracker.clone();
    assert_eq!(cloned.ping(4_000)?, 1);
    assert_eq!(cloned.len(), 1);

    // Original tracker must remain unaffected by calls on its clone.
    assert_eq!(tracker.len(), 2);
    assert_eq!(tracker.ping(1_000)?, 3);
    Ok(())
}

#[test]
fn test_differential_reference_oracle_and_window_invariants() -> Result<(), RecentCounterError> {
    let mut rng = XorShift64::new(0x0933_cafe_babe_d00d);

    for trial in 0_usize..64 {
        let mut tracker = RecentRequestTracker::new();
        let mut wrapper = RecentCounter::new();
        let mut oracle: Vec<i32> = Vec::new();
        let mut t: i32 = 0;

        for step in 0_usize..120 {
            let delta = match (trial + step) % 4 {
                0 => rng.next_i32_range(1, 5),
                1 => rng.next_i32_range(1, 500),
                2 => rng.next_i32_range(1, 3_500),
                _ => rng.next_i32_range(2_990, 3_010),
            };
            t = t.saturating_add(delta);
            oracle.push(t);

            let lower = t.saturating_sub(RECENT_WINDOW_MS);
            let expected = oracle.iter().filter(|&&ts| ts >= lower && ts <= t).count();
            let expected_i32 = i32::try_from(expected).unwrap_or(i32::MAX);

            let got_tracker = tracker.ping(t)?;
            let got_wrapper = wrapper.ping(t);

            assert_eq!(
                got_tracker, expected,
                "trial {trial} step {step}: tracker mismatch at t={t}"
            );
            assert_eq!(
                got_wrapper, expected_i32,
                "trial {trial} step {step}: wrapper mismatch at t={t}"
            );
            assert_eq!(tracker.len(), expected);
            assert!((1..=oracle.len()).contains(&tracker.len()));
            assert!(!tracker.is_empty());
        }
    }
    Ok(())
}

// ===========================================================================
// Tier 4: Programmatic Max-Constraint Stress (10_000 calls)
// ===========================================================================

#[test]
fn test_stress_max_constraints_10k_calls_idiomatic() -> Result<(), RecentCounterError> {
    const MAX_CALLS: usize = 10_000;
    const BUDGET: Duration = Duration::from_secs(1);

    let start = Instant::now();
    let mut tracker = RecentRequestTracker::new();
    for t in 1..=MAX_CALLS {
        let t_i32 = i32::try_from(t).unwrap_or(i32::MAX);
        let expected = t.min(3_001);
        assert_eq!(tracker.ping(t_i32)?, expected);
        assert_eq!(tracker.len(), expected);
    }
    let elapsed = start.elapsed();

    assert!(
        elapsed < BUDGET,
        "10k idiomatic ping calls took {elapsed:?}, exceeding {BUDGET:?}"
    );
    Ok(())
}

#[test]
fn test_stress_max_constraints_10k_calls_leetcode_wrapper() {
    const MAX_CALLS: i32 = 10_000;
    const BUDGET: Duration = Duration::from_secs(1);

    let start = Instant::now();
    let mut counter = RecentCounter::new();
    for t in 1..=MAX_CALLS {
        let expected = t.min(3_001);
        assert_eq!(counter.ping(t), expected);
    }
    let elapsed = start.elapsed();

    assert!(
        elapsed < BUDGET,
        "10k RecentCounter::ping calls took {elapsed:?}, exceeding {BUDGET:?}"
    );
}
