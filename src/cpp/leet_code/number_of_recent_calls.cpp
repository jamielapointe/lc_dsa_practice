#include "leet_code/number_of_recent_calls.hpp"

#include <cstddef>
#include <expected>
#include <limits>
#include <utility>

#include "common/fixed_ring_buffer.hpp"

namespace leet_code {

RecentCallsCounter::RecentCallsCounter(
    int window_ms,
    common::container::FixedRingBuffer<int>&& timestamps) noexcept
    : window_ms_(window_ms), timestamps_(std::move(timestamps)) {
}

auto RecentCallsCounter::create(int window_ms)
    -> std::expected<RecentCallsCounter, RecentCallError> {
  if (window_ms < 0 || window_ms > kMaxWindowMs) {
    return std::unexpected(RecentCallError::kInvalidWindow);
  }
  static_assert(static_cast<size_t>(kMaxWindowMs) + 1uz <=
                static_cast<size_t>(std::numeric_limits<ptrdiff_t>::max()) /
                    sizeof(int));
  const auto capacity = static_cast<size_t>(window_ms) + 1uz;
  // Skipping failure check: the runtime bound above enforces
  // `0 <= window_ms <= kMaxWindowMs` and `static_assert` proves
  // `capacity <= std::vector<int>::max_size()`, so `1uz <= capacity` holds
  // without overflow and `FixedRingBuffer::create()` cannot return
  // `RingBufferError::kInvalidArgument`.
  auto timestamps = common::container::FixedRingBuffer<int>::create(capacity);
  return RecentCallsCounter(window_ms, std::move(*timestamps));
}

auto RecentCallsCounter::ping(int t) -> std::expected<int, RecentCallError> {
  if (t < 1) {
    return std::unexpected(RecentCallError::kInvalidTimestamp);
  }
  if (timestamps_.is_empty()) {
    // Skipping failure check: `timestamps_.capacity() == window_ms_ + 1 >= 1`
    // (established in `create()`) and `timestamps_.size() == 0` inside this
    // `is_empty()` branch, so `is_full()` (`size() == capacity()`) is
    // mathematically impossible and `push_back()` cannot return
    // `RingBufferError::kBufferIsFull`.
    static_cast<void>(timestamps_.push_back(t));
    return 1;
  }
  // Skipping failure check: the `is_empty()` guard above returned early and no
  // mutation occurred since, so `timestamps_.size() >= 1` holds and `back()`
  // cannot return `RingBufferError::kBufferIsEmpty`.
  if (t <= *timestamps_.back()) {
    return std::unexpected(RecentCallError::kNonIncreasingTimestamp);
  }
  // Safe from signed `int` overflow: `t >= 1` and `0 <= window_ms_ <=
  // kMaxWindowMs`, so `t - window_ms_ >= 1 - kMaxWindowMs > INT_MIN`.
  const auto cutoff = t - window_ms_;
  auto front_res = timestamps_.front();
  while (front_res.has_value() && (*front_res < cutoff)) {
    // Skipping failure check: loop entry requires `front_res.has_value()`,
    // which holds if and only if `!timestamps_.is_empty()`, so `pop_front()`
    // cannot return `RingBufferError::kBufferIsEmpty`.
    static_cast<void>(timestamps_.pop_front());
    front_res = timestamps_.front();
  }
  // Skipping failure check: every timestamp remaining in `timestamps_` after
  // eviction is a strictly increasing `int` in `[t - window_ms_, t - 1]`. By
  // the pigeonhole principle, at most `window_ms_` distinct integers fit in
  // that interval (`0` when `window_ms_ == 0`). Because
  // `timestamps_.capacity() == window_ms_ + 1`, `size() <= window_ms_ <
  // capacity()` holds unconditionally, so `push_back()` cannot return
  // `RingBufferError::kBufferIsFull`.
  static_cast<void>(timestamps_.push_back(t));
  return static_cast<int>(timestamps_.size());
}

auto RecentCallsCounter::window_ms() const noexcept -> int {
  return window_ms_;
}

auto RecentCallsCounter::size() const noexcept -> size_t {
  return timestamps_.size();
}

static_assert(RecentCallsCounter::kDefaultWindowMs >= 0 &&
              RecentCallsCounter::kDefaultWindowMs <=
                  RecentCallsCounter::kMaxWindowMs);

// Skipping failure check: `static_assert` above proves `kDefaultWindowMs` lies
// in `[0, kMaxWindowMs]`, so `RecentCallsCounter::create(kDefaultWindowMs)`
// cannot return `RecentCallError::kInvalidWindow`.
RecentCounter::RecentCounter()
    : counter_(
          *RecentCallsCounter::create(RecentCallsCounter::kDefaultWindowMs)) {
}

auto RecentCounter::ping(int t) -> int {
  return counter_.ping(t).value_or(0);
}

}  // namespace leet_code
