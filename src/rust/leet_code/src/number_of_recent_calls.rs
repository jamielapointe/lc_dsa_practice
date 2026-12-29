//! LeetCode #933: Number of Recent Calls (Easy).
//!
//! URL: <https://leetcode.com/problems/number-of-recent-calls/>
//!
//! # Problem Description
//!
//! You have a `RecentCounter` class which counts the number of recent requests
//! within a certain time frame.
//!
//! Implement the `RecentCounter` class:
//!
//! - `RecentCounter::new()` Initializes the counter with zero recent requests.
//! - `ping(&mut self, t: i32) -> i32` Adds a new request at time `t`, where `t`
//!   represents some time in milliseconds, and returns the number of requests
//!   that has happened in the past `3000` milliseconds (including the new
//!   request). Specifically, return the number of requests that have happened
//!   in the inclusive range `[t - 3000, t]`.
//!
//! It is guaranteed that every call to `ping` uses a strictly larger value of
//! `t` than the previous call.
//!
//! # Examples
//!
//! 1. `["RecentCounter", "ping", "ping", "ping", "ping"]` with
//!    `[[], [1], [100], [3001], [3002]]` -> `[null, 1, 2, 3, 3]`
//!
//! # Constraints
//!
//! - `1 <= t <= 10^9`
//! - Each test case will call `ping` with strictly increasing values of `t`.
//! - At most `10^4` calls will be made to `ping`.
//!
//! # Complexity Target
//!
//! - Per `ping` operation: `O(1)` amortized time, zero steady-state heap reallocation
//! - Auxiliary space: `O(W)` where `W <= 3001` is the number of active requests
//!   within the `[t - 3000, t]` sliding window
//!
//! # Preconditions
//!
//! Precondition validation in [`RecentRequestTracker::ping`] executes in strict
//! deterministic order without mutating retained window state on error:
//!
//! 1. `t <= 0` returns [`RecentCounterError::InvalidTimestamp`].
//! 2. `t <= prev_t` (where `prev_t` is the most recently recorded timestamp)
//!    returns [`RecentCounterError::NonIncreasingTimestamp`].
//! 3. Full positive `i32` range (`1..=i32::MAX`) is supported without arithmetic
//!    underflow or overflow.

use std::collections::VecDeque;

/// Sliding window duration in milliseconds.
pub const RECENT_WINDOW_MS: i32 = 3_000;
/// Default pre-allocated capacity (`RECENT_WINDOW_MS + 1` distinct integer ms timestamps).
pub const DEFAULT_CAPACITY: usize = 3_001;

/// Errors that may occur when recording a request in [`RecentRequestTracker`].
#[must_use]
#[non_exhaustive]
#[derive(Clone, Copy, Debug, Eq, PartialEq, thiserror::Error)]
pub enum RecentCounterError {
    /// Timestamp `t` is non-positive (`t <= 0`).
    #[error("timestamp must be positive (t >= 1)")]
    InvalidTimestamp,
    /// Timestamp `t` is not strictly greater than the previously recorded timestamp.
    #[error("timestamp must be strictly increasing")]
    NonIncreasingTimestamp,
}

/// Idiomatic sliding-window counter for requests within `[t - 3000, t]`.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecentRequestTracker {
    queue: VecDeque<i32>,
}

impl Default for RecentRequestTracker {
    fn default() -> Self {
        Self::new()
    }
}

impl RecentRequestTracker {
    /// Constructs a new [`RecentRequestTracker`] with zero recorded requests
    /// and pre-allocated capacity for [`DEFAULT_CAPACITY`] timestamps.
    ///
    /// # Examples
    ///
    /// ```
    /// use leet_code::number_of_recent_calls::RecentRequestTracker;
    ///
    /// let tracker = RecentRequestTracker::new();
    /// assert!(tracker.is_empty());
    /// assert_eq!(tracker.len(), 0);
    /// ```
    #[must_use]
    pub fn new() -> Self {
        Self {
            queue: VecDeque::with_capacity(DEFAULT_CAPACITY),
        }
    }

    /// Returns the number of requests currently retained in the active window.
    #[must_use]
    pub const fn len(&self) -> usize {
        self.queue.len()
    }

    /// Returns `true` if no requests are currently retained in the window.
    #[must_use]
    pub const fn is_empty(&self) -> bool {
        self.queue.is_empty()
    }

    /// Records a new request at timestamp `t` (ms) and returns the count of
    /// requests in the inclusive range `[t - 3000, t]`.
    ///
    /// On any error, the retained sliding window remains unmodified.
    ///
    /// # Errors
    ///
    /// Preconditions are checked in deterministic order:
    ///
    /// 1. Returns [`RecentCounterError::InvalidTimestamp`] if `t <= 0`.
    /// 2. Returns [`RecentCounterError::NonIncreasingTimestamp`] if `t` is not
    ///    strictly greater than the previously recorded timestamp.
    ///
    /// # Examples
    ///
    /// ```
    /// # fn main() -> Result<(), leet_code::number_of_recent_calls::RecentCounterError> {
    /// use leet_code::number_of_recent_calls::RecentRequestTracker;
    ///
    /// let mut tracker = RecentRequestTracker::new();
    /// assert_eq!(tracker.ping(1)?, 1);
    /// assert_eq!(tracker.ping(100)?, 2);
    /// assert_eq!(tracker.ping(3_001)?, 3);
    /// assert_eq!(tracker.ping(3_002)?, 3);
    /// # Ok(())
    /// # }
    /// ```
    pub fn ping(&mut self, t: i32) -> Result<usize, RecentCounterError> {
        if t <= 0 {
            return Err(RecentCounterError::InvalidTimestamp);
        }
        if let Some(&prev_t) = self.queue.back()
            && t <= prev_t
        {
            return Err(RecentCounterError::NonIncreasingTimestamp);
        }
        // t - curr_t > RECENT_WINDOW_MS, sub t from both sides
        // -curr_t >  RECENT_WINDOW_MS - t, multiply by -1 and flip the inequality
        // curr_t < t - RECENT_WINDOW_MS
        let cutoff = t.saturating_sub(RECENT_WINDOW_MS);
        while self.queue.front().is_some_and(|&curr_t| curr_t < cutoff) {
            self.queue.pop_front();
        }
        self.queue.push_back(t);
        Ok(self.len())
    }
}

/// LeetCode compatibility wrapper conforming to the official `RecentCounter` signature.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct RecentCounter {
    inner: RecentRequestTracker,
}

impl RecentCounter {
    /// Initializes the counter with zero recent requests.
    ///
    /// # Examples
    ///
    /// ```
    /// use leet_code::number_of_recent_calls::RecentCounter;
    ///
    /// let mut counter = RecentCounter::new();
    /// assert_eq!(counter.ping(1), 1);
    /// assert_eq!(counter.ping(100), 2);
    /// assert_eq!(counter.ping(3_001), 3);
    /// assert_eq!(counter.ping(3_002), 3);
    /// ```
    #[must_use]
    pub fn new() -> Self {
        Self {
            inner: RecentRequestTracker::new(),
        }
    }

    /// Adds a new request at time `t` (ms) and returns the number of requests
    /// in `[t - 3000, t]`.
    ///
    /// # Panics
    ///
    /// This method never panics; invalid timestamps leave the retained window
    /// unmodified and return `0`.
    pub fn ping(&mut self, t: i32) -> i32 {
        self.inner
            .ping(t)
            .ok()
            .and_then(|count| i32::try_from(count).ok())
            .unwrap_or(0)
    }
}
