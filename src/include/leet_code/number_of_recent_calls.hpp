/// @file number_of_recent_calls.hpp
/// @brief 933. Number of Recent Calls (Easy)
///
/// https://leetcode.com/problems/number-of-recent-calls/
///
/// You have a `RecentCounter` class which counts the number of recent requests
/// within a certain time frame.
///
/// Implement the `RecentCounter` class:
/// * `RecentCounter()` Initializes the counter with zero recent requests.
/// * `int ping(int t)` Adds a new request at time `t`, where `t` represents
///   some time in milliseconds, and returns the number of requests that has
///   happened in the past `3000` milliseconds (including the new request).
///   Specifically, return the number of requests that have happened in the
///   inclusive range `[t - 3000, t]`.
///
/// It is guaranteed that every call to `ping` uses a strictly larger value of
/// `t` than the previous call.
///
/// **Example 1:**
///
/// Input:
/// `["RecentCounter", "ping", "ping", "ping", "ping"]`
/// `[[], [1], [100], [3001], [3002]]`
/// Output:
/// `[null, 1, 2, 3, 3]`
/// Explanation:
/// `RecentCounter recentCounter = new RecentCounter();`
/// `recentCounter.ping(1);     // requests = [1], range is [-2999,1], return 1`
/// `recentCounter.ping(100);   // requests = [1, 100], range is [-2900,100],
/// return 2` `recentCounter.ping(3001);  // requests = [1, 100, 3001], range is
/// [1,3001], return 3` `recentCounter.ping(3002);  // requests = [100, 3001,
/// 3002], range is [2,3002], return 3`
///
/// **Constraints:**
///
/// * `1 <= t <= 10^9`
/// * Each test case will call `ping` with **strictly increasing** values of
///   `t`.
/// * At most `10^4` calls will be made to `ping`.
///
/// **Target Complexity:**
/// * Per `ping(t)` call: `O(1)` amortized time, `O(W)` space where `W` is the
///   number of requests inside the active `[t - window_ms, t]` window (at most
///   `3001` for 1 ms spacing).
///
/// **Ownership & Memory Notes:**
/// * `RecentCallsCounter` owns its internal FIFO window of active timestamps.
/// * `RecentCounter` is a thin LeetCode compatibility wrapper delegating to
///   `RecentCallsCounter` without throwing under `-fno-exceptions`.

#pragma once

#include <cstddef>
#include <cstdint>
#include <expected>

#include "common/fixed_ring_buffer.hpp"

namespace leet_code {

/// @brief Error codes returned by `RecentCallsCounter`.
enum class RecentCallError : uint8_t {
  /// Configured window duration is outside `[0, kMaxWindowMs]`.
  kInvalidWindow,
  /// Timestamp is not positive (`t < 1`).
  kInvalidTimestamp,
  /// Timestamp is not strictly greater than the previous `ping` timestamp.
  kNonIncreasingTimestamp,
};

/// @brief Idiomatic C++23 sliding-window counter for recent calls in
/// `[t - window_ms, t]`.
class RecentCallsCounter {
 public:
  RecentCallsCounter() = delete;
  RecentCallsCounter(const RecentCallsCounter&) = delete;
  RecentCallsCounter(RecentCallsCounter&&) = default;
  RecentCallsCounter& operator=(const RecentCallsCounter&) = delete;
  RecentCallsCounter& operator=(RecentCallsCounter&&) = delete;
  ~RecentCallsCounter() = default;

  /// Default LeetCode #933 sliding window duration in milliseconds.
  static constexpr int kDefaultWindowMs = 3'000;

  /// Maximum supported sliding window duration in milliseconds to bound eager
  /// ring-buffer allocation (`<= ~4 MiB`) and guarantee `int` count safety.
  static constexpr int kMaxWindowMs = 1'000'000;

  /// @brief Creates a `RecentCallsCounter` with the given window duration.
  ///
  /// Pre-allocates a fixed-capacity ring buffer of `window_ms + 1` slots once;
  /// subsequent `ping()` calls perform zero heap allocations.
  ///
  /// @param window_ms Inclusive lookback window in milliseconds
  ///                  (`0 <= window_ms <= kMaxWindowMs`).
  /// @return Initialized counter, or `RecentCallError::kInvalidWindow` if
  ///         `window_ms` is outside `[0, kMaxWindowMs]`.
  [[nodiscard]] static auto create(int window_ms = kDefaultWindowMs)
      -> std::expected<RecentCallsCounter, RecentCallError>;

  /// @brief Records a request at timestamp `t` and returns the number of
  /// requests in `[t - window_ms(), t]`.
  ///
  /// @param t Strictly increasing positive timestamp in milliseconds (`t >=
  /// 1`).
  /// @return Active request count in the window, or `RecentCallError` on
  ///         invalid/non-increasing input.
  [[nodiscard]] auto ping(int t) -> std::expected<int, RecentCallError>;

  /// @brief Returns the configured window duration in milliseconds.
  [[nodiscard]] auto window_ms() const noexcept -> int;

  /// @brief Returns the number of timestamps currently retained in the window.
  [[nodiscard]] auto size() const noexcept -> size_t;

 private:
  RecentCallsCounter(
      int window_ms,
      common::container::FixedRingBuffer<int>&& timestamps) noexcept;

  int window_ms_{kDefaultWindowMs};
  common::container::FixedRingBuffer<int> timestamps_;
};

/// @brief Official LeetCode #933 `RecentCounter` compatibility wrapper.
class RecentCounter {
 public:
  /// @brief Initializes the counter with zero recent requests.
  RecentCounter();

  /// @brief Adds a new request at time `t` (ms) and returns the number of
  /// requests in `[t - 3000, t]`.
  ///
  /// @param t Strictly increasing timestamp in milliseconds (`1 <= t <= 10^9`).
  /// @return Number of requests in `[t - 3000, t]` (or `0` if invalid).
  [[nodiscard]] auto ping(int t) -> int;

 private:
  RecentCallsCounter counter_;
};

}  // namespace leet_code
