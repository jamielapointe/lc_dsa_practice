/// @file number_of_recent_calls_test.cpp
/// @brief Comprehensive 4-tier Google Test suite for LeetCode #933 (Number of
/// Recent Calls).
///
/// Tiers:
/// - Tier 1: Official LeetCode Example 1 against both `RecentCallsCounter` and
///   `RecentCounter`.
/// - Tier 2: Exact 3000 ms boundary (`[t - 3000, t]` inclusive), sparse/dense
///   timestamps, `t = 10^9` constraint ceiling, zero-width window, and
///   `RecentCallsCounter` precondition error handling.
/// - Tier 3: Window size and count invariants, plus seeded PRNG differential
///   testing against a reference vector oracle.
/// - Tier 4: Programmatic max-constraint stress (`10^4` `ping` calls) with
///   `std::chrono::steady_clock` guard and Online Judge simulation harness.

#include "leet_code/number_of_recent_calls.hpp"

#include <gtest/gtest.h>

#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <limits>
#include <random>
#include <span>
#include <vector>

namespace {

/// @brief Naive reference oracle storing all timestamps and counting those in
/// `[t - window_ms, t]`.
class VectorWindowOracle {
 public:
  explicit VectorWindowOracle(
      int window_ms = leet_code::RecentCallsCounter::kDefaultWindowMs) noexcept
      : window_ms_(window_ms) {}

  [[nodiscard]] auto ping(int t) -> int {
    timestamps_.push_back(t);
    const int64_t lower_bound =
        static_cast<int64_t>(t) - static_cast<int64_t>(window_ms_);
    int count = 0;
    for (const int ts : timestamps_) {
      if (static_cast<int64_t>(ts) >= lower_bound) {
        ++count;
      }
    }
    return count;
  }

 private:
  int window_ms_;
  std::vector<int> timestamps_;
};

/// @brief Exercises both `RecentCounter` and `RecentCallsCounter` against
/// `expected` outputs.
void VerifyBothInterfaces(std::span<const int> pings,
                          std::span<const int> expected) {
  ASSERT_EQ(pings.size(), expected.size());

  leet_code::RecentCounter wrapper;
  for (size_t i = 0uz; i < pings.size(); ++i) {
    SCOPED_TRACE(i);
    EXPECT_EQ(wrapper.ping(pings[i]), expected[i]);
  }

  auto counter = leet_code::RecentCallsCounter::create();
  ASSERT_TRUE(counter.has_value());
  EXPECT_EQ(counter->window_ms(),
            leet_code::RecentCallsCounter::kDefaultWindowMs);
  EXPECT_EQ(counter->size(), 0uz);

  for (size_t i = 0uz; i < pings.size(); ++i) {
    SCOPED_TRACE(i);
    const auto res = counter->ping(pings[i]);
    ASSERT_TRUE(res.has_value());
    EXPECT_EQ(*res, expected[i]);
    EXPECT_EQ(counter->size(), static_cast<size_t>(expected[i]));
  }
}

// ============================================================================
// TIER 1: CANONICAL OFFICIAL EXAMPLE
// ============================================================================

TEST(NumberOfRecentCallsTest, Example1RecentCallsCounter) {
  constexpr std::array<int, 4uz> kPings = {1, 100, 3'001, 3'002};
  constexpr std::array<int, 4uz> kExpected = {1, 2, 3, 3};

  auto counter = leet_code::RecentCallsCounter::create();
  ASSERT_TRUE(counter.has_value());
  EXPECT_EQ(counter->size(), 0uz);

  for (size_t i = 0uz; i < kPings.size(); ++i) {
    SCOPED_TRACE(i);
    const auto res = counter->ping(kPings[i]);
    ASSERT_TRUE(res.has_value());
    EXPECT_EQ(*res, kExpected[i]);
    EXPECT_EQ(counter->size(), static_cast<size_t>(kExpected[i]));
  }
}

TEST(NumberOfRecentCallsTest, Example1RecentCounterWrapper) {
  constexpr std::array<int, 4uz> kPings = {1, 100, 3'001, 3'002};
  constexpr std::array<int, 4uz> kExpected = {1, 2, 3, 3};

  leet_code::RecentCounter counter;
  for (size_t i = 0uz; i < kPings.size(); ++i) {
    SCOPED_TRACE(i);
    EXPECT_EQ(counter.ping(kPings[i]), kExpected[i]);
  }
}

// ============================================================================
// TIER 2: BOUNDARY, EDGE CASES & PRECONDITION VALIDATION
// ============================================================================

TEST(NumberOfRecentCallsTest, ExactInclusive3000MsBoundary) {
  constexpr std::array<int, 5uz> kPings = {1, 3'001, 3'002, 6'001, 6'002};
  constexpr std::array<int, 5uz> kExpected = {1, 2, 2, 3, 3};
  VerifyBothInterfaces(kPings, kExpected);
}

TEST(NumberOfRecentCallsTest, SparseTimestampsEvictAllPriorRequests) {
  constexpr std::array<int, 5uz> kPings = {1, 3'002, 6'003, 9'004, 1'000'000};
  constexpr std::array<int, 5uz> kExpected = {1, 1, 1, 1, 1};
  VerifyBothInterfaces(kPings, kExpected);
}

TEST(NumberOfRecentCallsTest, DenseConsecutiveTimestampsWithinWindow) {
  constexpr std::array<int, 6uz> kPings = {10, 11, 12, 13, 14, 15};
  constexpr std::array<int, 6uz> kExpected = {1, 2, 3, 4, 5, 6};
  VerifyBothInterfaces(kPings, kExpected);
}

TEST(NumberOfRecentCallsTest, MaxTimestampConstraint1e9) {
  constexpr int kMaxT = 1'000'000'000;
  constexpr std::array<int, 4uz> kPings = {
      kMaxT - 3'001,
      kMaxT - 3'000,
      kMaxT - 1,
      kMaxT,
  };
  constexpr std::array<int, 4uz> kExpected = {1, 2, 3, 3};
  VerifyBothInterfaces(kPings, kExpected);
}

TEST(NumberOfRecentCallsTest, ZeroWidthCustomWindow) {
  auto counter = leet_code::RecentCallsCounter::create(0);
  ASSERT_TRUE(counter.has_value());
  EXPECT_EQ(counter->window_ms(), 0);

  for (const int t : {1, 2, 5, 100}) {
    const auto res = counter->ping(t);
    ASSERT_TRUE(res.has_value());
    EXPECT_EQ(*res, 1);
    EXPECT_EQ(counter->size(), 1uz);
  }
}

TEST(NumberOfRecentCallsTest, PreconditionRejectsInvalidWindow) {
  for (const int invalid_window :
       {-1, -3'000, std::numeric_limits<int>::min(),
        leet_code::RecentCallsCounter::kMaxWindowMs + 1,
        std::numeric_limits<int>::max()}) {
    SCOPED_TRACE(invalid_window);
    const auto counter = leet_code::RecentCallsCounter::create(invalid_window);
    ASSERT_FALSE(counter.has_value());
    EXPECT_EQ(counter.error(), leet_code::RecentCallError::kInvalidWindow);
  }
}

TEST(NumberOfRecentCallsTest, PreconditionRejectsInvalidAndNonIncreasingPings) {
  auto counter = leet_code::RecentCallsCounter::create();
  ASSERT_TRUE(counter.has_value());

  for (const int bad_t : {0, -1, std::numeric_limits<int>::min()}) {
    SCOPED_TRACE(bad_t);
    const auto res = counter->ping(bad_t);
    ASSERT_FALSE(res.has_value());
    EXPECT_EQ(res.error(), leet_code::RecentCallError::kInvalidTimestamp);
  }

  const auto first = counter->ping(100);
  ASSERT_TRUE(first.has_value());
  EXPECT_EQ(*first, 1);

  for (const int non_inc : {100, 99, 1}) {
    SCOPED_TRACE(non_inc);
    const auto res = counter->ping(non_inc);
    ASSERT_FALSE(res.has_value());
    EXPECT_EQ(res.error(), leet_code::RecentCallError::kNonIncreasingTimestamp);
  }
  EXPECT_EQ(counter->size(), 1uz);

  leet_code::RecentCounter wrapper;
  EXPECT_EQ(wrapper.ping(0), 0);
  EXPECT_EQ(wrapper.ping(-5), 0);
  EXPECT_EQ(wrapper.ping(100), 1);
  EXPECT_EQ(wrapper.ping(100), 0);
}

// ============================================================================
// TIER 3: INVARIANTS & DIFFERENTIAL REFERENCE ORACLE
// ============================================================================

TEST(NumberOfRecentCallsTest,
     DifferentialSeededPrngMatchesVectorOracleAndInvariants) {
  constexpr auto kSeed = uint64_t{0x2026112100000933};
  constexpr size_t kTrialCount = 50uz;
  constexpr size_t kPingsPerTrial = 100uz;

  std::mt19937_64 rng(kSeed);
  std::uniform_int_distribution<int> step_dist(1, 1'500);

  for (size_t trial = 0uz; trial < kTrialCount; ++trial) {
    SCOPED_TRACE(trial);
    VectorWindowOracle oracle;
    leet_code::RecentCounter wrapper;
    auto counter = leet_code::RecentCallsCounter::create();
    ASSERT_TRUE(counter.has_value());

    int t = 0;
    for (size_t i = 0uz; i < kPingsPerTrial; ++i) {
      t += step_dist(rng);
      const int expected = oracle.ping(t);
      ASSERT_GE(expected, 1);

      EXPECT_EQ(wrapper.ping(t), expected);

      const auto actual = counter->ping(t);
      ASSERT_TRUE(actual.has_value());
      EXPECT_EQ(*actual, expected);
      EXPECT_EQ(counter->size(), static_cast<size_t>(expected));
    }
  }
}

// ============================================================================
// TIER 4: MAX-CONSTRAINT STRESS & ONLINE JUDGE SIMULATION
// ============================================================================

TEST(NumberOfRecentCallsTest, MaxConstraintStress10kPingsWithinTimeBudget) {
  constexpr int kMaxCalls = 10'000;
  constexpr int kWindow = 3'000;

  std::vector<int> pings;
  pings.reserve(static_cast<size_t>(kMaxCalls));
  std::vector<int> expected;
  expected.reserve(static_cast<size_t>(kMaxCalls));

  for (int i = 1; i <= kMaxCalls; ++i) {
    pings.push_back(i);
    expected.push_back(i <= kWindow + 1 ? i : kWindow + 1);
  }

  const auto stream_start = std::chrono::steady_clock::now();
  auto counter = leet_code::RecentCallsCounter::create();
  ASSERT_TRUE(counter.has_value());
  for (size_t i = 0uz; i < pings.size(); ++i) {
    const auto res = counter->ping(pings[i]);
    ASSERT_TRUE(res.has_value());
    ASSERT_EQ(*res, expected[i]);
  }
  const auto stream_elapsed = std::chrono::steady_clock::now() - stream_start;
  EXPECT_LT(stream_elapsed, std::chrono::milliseconds(500));
  EXPECT_EQ(counter->size(), static_cast<size_t>(kWindow + 1));

  const auto wrapper_start = std::chrono::steady_clock::now();
  leet_code::RecentCounter wrapper;
  for (size_t i = 0uz; i < pings.size(); ++i) {
    ASSERT_EQ(wrapper.ping(pings[i]), expected[i]);
  }
  const auto wrapper_elapsed = std::chrono::steady_clock::now() - wrapper_start;
  EXPECT_LT(wrapper_elapsed, std::chrono::milliseconds(500));
}

struct OjTestCase {
  std::vector<int> pings;
  std::vector<int> expected;
};

TEST(NumberOfRecentCallsTest, LeetCodeOnlineJudgeSimulationHarness) {
  const std::vector<OjTestCase> cases = {
      {.pings = {1, 100, 3'001, 3'002}, .expected = {1, 2, 3, 3}},
      {.pings = {1}, .expected = {1}},
      {.pings = {1, 3'001, 3'002, 6'002}, .expected = {1, 2, 2, 2}},
      {.pings = {500'000'000, 500'003'000, 1'000'000'000},
       .expected = {1, 2, 1}},
  };

  for (size_t i = 0uz; i < cases.size(); ++i) {
    SCOPED_TRACE(i);
    VerifyBothInterfaces(cases[i].pings, cases[i].expected);
  }
}

}  // namespace
