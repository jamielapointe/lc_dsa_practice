/// @file string_compression_test.cpp
/// @brief Comprehensive 4-tier Google Test suite for LeetCode #443 (String
/// Compression).
///
/// Tiers:
/// - Tier 1: Canonical LeetCode examples on both `string_compression` and
///   `Solution::compress`, plus non-owning `std::span` subspan canary checks.
/// - Tier 2: Boundary, edge, empty input precondition, multi-digit group
///   counts (9, 10, 12, 99, 100, 999, 1000), digits/symbols, and repeated
///   non-adjacent groups.
/// - Tier 3: Deterministic reference RLE differential oracle and sanitizer
///   memory/reallocation invariants across varied input regimes.
/// - Tier 4: Programmatic max-constraint (`N = 2000`) stress workloads and
///   LeetCode Online Judge simulation harness.

#include "leet_code/string_compression.hpp"

#include <gtest/gtest.h>

#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <random>
#include <span>
#include <string>
#include <string_view>
#include <vector>

namespace {

/// @brief Converts a `std::string_view` literal into an owning `char` vector.
[[nodiscard]] auto to_chars(std::string_view text) -> std::vector<char> {
  return {text.begin(), text.end()};
}

/// @brief Independent out-of-place reference RLE oracle for differential tests.
[[nodiscard]] auto reference_rle_oracle(std::span<const char> input)
    -> std::vector<char> {
  std::vector<char> out;
  out.reserve(input.size());
  size_t idx = 0uz;
  while (idx < input.size()) {
    const char current = input[idx];
    size_t run_end = idx + 1uz;
    while (run_end < input.size() && input[run_end] == current) {
      ++run_end;
    }
    const size_t run_len = run_end - idx;
    out.push_back(current);
    if (run_len > 1uz) {
      const std::string digits = std::to_string(run_len);
      out.insert(out.end(), digits.begin(), digits.end());
    }
    idx = run_end;
  }
  return out;
}

/// @brief Asserts both `string_compression` and `Solution::compress` produce
/// `expected_prefix` in place without reallocating or reading/writing out of
/// bounds.
void ExpectCompressionSuccess(std::span<const char> input,
                              std::span<const char> expected_prefix) {
  const std::vector<char> expected_vec(expected_prefix.begin(),
                                       expected_prefix.end());

  {
    std::vector<char> chars(input.begin(), input.end());
    const char* const data_before = chars.data();
    const size_t capacity_before = chars.capacity();

    const std::expected<size_t, leet_code::StringCompressionError> res =
        leet_code::string_compression(chars);
    EXPECT_TRUE(res.has_value());
    if (res.has_value()) {
      const size_t new_len = *res;
      ASSERT_LE(new_len, chars.size());
      EXPECT_EQ(new_len, expected_vec.size());
      const std::vector<char> actual_prefix(
          chars.begin(), chars.begin() + static_cast<ptrdiff_t>(new_len));
      EXPECT_EQ(actual_prefix, expected_vec);
    }
    EXPECT_EQ(chars.data(), data_before);
    EXPECT_EQ(chars.capacity(), capacity_before);
  }

  {
    std::vector<char> chars(input.begin(), input.end());
    const char* const data_before = chars.data();
    const size_t capacity_before = chars.capacity();

    leet_code::Solution solution;
    const int compressed_len = solution.compress(chars);
    ASSERT_GE(compressed_len, 0);
    const auto new_len = static_cast<size_t>(compressed_len);
    ASSERT_LE(new_len, chars.size());
    EXPECT_EQ(new_len, expected_vec.size());
    const std::vector<char> actual_prefix(
        chars.begin(), chars.begin() + static_cast<ptrdiff_t>(new_len));
    EXPECT_EQ(actual_prefix, expected_vec);
    EXPECT_EQ(chars.data(), data_before);
    EXPECT_EQ(chars.capacity(), capacity_before);
  }
}

/// @brief Convenience overload accepting ASCII string views for concise test
/// vectors.
void ExpectCompressionText(std::string_view input_text,
                           std::string_view expected_text) {
  const std::vector<char> input = to_chars(input_text);
  const std::vector<char> expected = to_chars(expected_text);
  ExpectCompressionSuccess(input, expected);
}

// ============================================================================
// TIER 1: CANONICAL FEATURE COVERAGE
// ============================================================================

TEST(StringCompressionTest, Example1ConsecutiveRepeatingGroups) {
  const std::vector<char> input = {'a', 'a', 'b', 'b', 'c', 'c', 'c'};
  const std::vector<char> expected = {'a', '2', 'b', '2', 'c', '3'};
  ExpectCompressionSuccess(input, expected);
}

TEST(StringCompressionTest, Example2SingleCharacterUncompressed) {
  const std::vector<char> input = {'a'};
  const std::vector<char> expected = {'a'};
  ExpectCompressionSuccess(input, expected);
}

TEST(StringCompressionTest, Example3GroupLengthSplitIntoMultipleDigits) {
  const std::vector<char> input = {
      'a', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b',
  };
  const std::vector<char> expected = {'a', 'b', '1', '2'};
  ExpectCompressionSuccess(input, expected);
}

TEST(StringCompressionTest, NonOwningSubspanViewPreservesBoundaryCanaries) {
  constexpr char kLeftCanary = '^';
  constexpr char kRightCanary = '$';
  std::array<char, 9uz> backing = {
      kLeftCanary, 'a', 'a', 'b', 'b', 'c', 'c', 'c', kRightCanary,
  };

  const std::span<char> middle = std::span<char>{backing}.subspan(1uz, 7uz);
  const auto res = leet_code::string_compression(middle);
  ASSERT_TRUE(res.has_value());
  const size_t new_len = *res;
  ASSERT_LE(new_len, middle.size());
  EXPECT_EQ(new_len, 6uz);

  const std::vector<char> actual_prefix(
      middle.begin(), middle.begin() + static_cast<ptrdiff_t>(new_len));
  const std::vector<char> expected = {'a', '2', 'b', '2', 'c', '3'};
  EXPECT_EQ(actual_prefix, expected);
  EXPECT_EQ(backing[0uz], kLeftCanary);
  EXPECT_EQ(backing[8uz], kRightCanary);
}

// ============================================================================
// TIER 2: BOUNDARY, EDGE & PRECONDITION CASES
// ============================================================================

TEST(StringCompressionTest, EmptyInputReturnsEmptyInputErrorCleanly) {
  std::span<char> empty_span{};
  const auto res = leet_code::string_compression(empty_span);
  ASSERT_FALSE(res.has_value());
  EXPECT_EQ(res.error(), leet_code::StringCompressionError::kEmptyInput);

  std::vector<char> empty_vec;
  leet_code::Solution solution;
  EXPECT_EQ(solution.compress(empty_vec), 0);
  EXPECT_TRUE(empty_vec.empty());
}

TEST(StringCompressionTest, SingleCharacterAcrossAlphabetCategories) {
  constexpr std::array<char, 6uz> kSingles = {'z', 'Z', '0', '9', '#', ' '};
  for (const char ch : kSingles) {
    SCOPED_TRACE(static_cast<int>(ch));
    const std::array<char, 1uz> input = {ch};
    ExpectCompressionSuccess(input, input);
  }
}

TEST(StringCompressionTest, AllDistinctCharactersNeverEmitUnitCounts) {
  {
    SCOPED_TRACE("two distinct");
    ExpectCompressionText("ab", "ab");
  }
  {
    SCOPED_TRACE("six distinct mixed case");
    ExpectCompressionText("aBcDeF", "aBcDeF");
  }
  {
    SCOPED_TRACE("distinct digits and symbols");
    ExpectCompressionText("1!2@3#4$", "1!2@3#4$");
  }
}

TEST(StringCompressionTest, TwoCharacterGroupBoundaries) {
  {
    SCOPED_TRACE("single pair");
    ExpectCompressionText("xx", "x2");
  }
  {
    SCOPED_TRACE("pair flanked by singletons");
    ExpectCompressionText("abbc", "ab2c");
  }
  {
    SCOPED_TRACE("consecutive pairs");
    ExpectCompressionText("aabbccdd", "a2b2c2d2");
  }
}

TEST(StringCompressionTest, MultiDigitGroupCountBoundaries) {
  struct RunCase {
    char symbol = 'a';
    size_t count = 1uz;
    std::string_view expected;
  };
  const std::vector<RunCase> cases = {
      {.symbol = 'a', .count = 9uz, .expected = "a9"},
      {.symbol = 'a', .count = 10uz, .expected = "a10"},
      {.symbol = 'm', .count = 12uz, .expected = "m12"},
      {.symbol = 'k', .count = 99uz, .expected = "k99"},
      {.symbol = 'q', .count = 100uz, .expected = "q100"},
      {.symbol = 'r', .count = 999uz, .expected = "r999"},
      {.symbol = 'w', .count = 1'000uz, .expected = "w1000"},
  };

  for (const RunCase& tc : cases) {
    SCOPED_TRACE(tc.count);
    const std::vector<char> input(tc.count, tc.symbol);
    const std::vector<char> expected = to_chars(tc.expected);
    ExpectCompressionSuccess(input, expected);
  }
}

TEST(StringCompressionTest, DigitsSymbolsAndCaseSensitivityHandledDistinctly) {
  {
    SCOPED_TRACE("digit and symbol runs");
    ExpectCompressionText("111##9!!!!", "13#29!4");
  }
  {
    SCOPED_TRACE("twelve zeros compress to 012");
    ExpectCompressionText("000000000000", "012");
  }
  {
    SCOPED_TRACE("uppercase and lowercase are distinct groups");
    ExpectCompressionText("aAaaAA", "aAa2A2");
  }
  {
    SCOPED_TRACE("spaces and punctuation");
    ExpectCompressionText("   ---...", " 3-3.3");
  }
}

TEST(StringCompressionTest, RepeatedNonAdjacentGroupsAreNotMerged) {
  {
    SCOPED_TRACE("aabaa -> a2ba2");
    ExpectCompressionText("aabaa", "a2ba2");
  }
  {
    SCOPED_TRACE("alternating singletons ababa");
    ExpectCompressionText("ababa", "ababa");
  }
  {
    SCOPED_TRACE("cccdcc -> c3dc2");
    ExpectCompressionText("cccdcc", "c3dc2");
  }
}

// ============================================================================
// TIER 3: SANITIZER / MEMORY & DIFFERENTIAL INVARIANTS
// ============================================================================

TEST(StringCompressionTest, DifferentialReferenceOracleAcrossRandomRegimes) {
  constexpr auto kSeed = uint64_t{0x2026120200000443};
  constexpr size_t kTrialCount = 200uz;
  constexpr std::string_view kSmallAlphabet = "ab";
  constexpr std::string_view kMixedAlphabet = "aA01#@!";

  std::mt19937_64 rng(kSeed);
  std::uniform_int_distribution<size_t> len_dist(1uz, 180uz);
  std::uniform_int_distribution<int> regime_dist(0, 3);
  std::uniform_int_distribution<size_t> small_idx(0uz,
                                                  kSmallAlphabet.size() - 1uz);
  std::uniform_int_distribution<size_t> mixed_idx(0uz,
                                                  kMixedAlphabet.size() - 1uz);
  std::uniform_int_distribution<int> ascii_dist(33, 126);
  constexpr std::array<size_t, 7uz> kRunBuckets = {
      1uz, 2uz, 3uz, 9uz, 10uz, 12uz, 100uz,
  };
  std::uniform_int_distribution<size_t> bucket_idx(0uz,
                                                   kRunBuckets.size() - 1uz);

  for (size_t trial = 0uz; trial < kTrialCount; ++trial) {
    SCOPED_TRACE(trial);
    const int regime = regime_dist(rng);
    std::vector<char> input;

    if (regime == 3) {
      const size_t group_count = (trial % 6uz) + 1uz;
      for (size_t g = 0uz; g < group_count; ++g) {
        const char sym = kMixedAlphabet[(trial + g) % kMixedAlphabet.size()];
        const size_t run_len = kRunBuckets[bucket_idx(rng)];
        input.insert(input.end(), run_len, sym);
      }
    } else {
      const size_t length = len_dist(rng);
      input.reserve(length);
      for (size_t i = 0uz; i < length; ++i) {
        if (regime == 0) {
          input.push_back(kSmallAlphabet[small_idx(rng)]);
        } else if (regime == 1) {
          input.push_back(kMixedAlphabet[mixed_idx(rng)]);
        } else {
          input.push_back(static_cast<char>(ascii_dist(rng)));
        }
      }
    }

    const std::vector<char> expected = reference_rle_oracle(input);
    ASSERT_LE(expected.size(), input.size());
    ExpectCompressionSuccess(input, expected);
  }
}

TEST(StringCompressionTest, ExactSizedHeapBuffersRespectBoundsUnderSanitizers) {
  constexpr std::array<size_t, 6uz> kSizes = {1uz, 2uz, 7uz, 10uz, 13uz, 64uz};
  for (const size_t len : kSizes) {
    SCOPED_TRACE(len);
    std::vector<char> distinct_buf(len, 'a');
    for (size_t i = 0uz; i < len; ++i) {
      distinct_buf[i] = static_cast<char>('!' + static_cast<int>(i % 90uz));
    }
    const std::vector<char> expected = reference_rle_oracle(distinct_buf);
    ExpectCompressionSuccess(distinct_buf, expected);
  }
}

// ============================================================================
// TIER 4: STRESS WORKLOADS & ONLINE JUDGE SIMULATION
// ============================================================================

TEST(StringCompressionTest, MaxConstraint2000IdenticalCharacters) {
  constexpr size_t kMaxLen = 2'000uz;
  const std::vector<char> input(kMaxLen, 'z');
  const std::vector<char> expected = {'z', '2', '0', '0', '0'};

  std::vector<char> modern_chars = input;
  const auto modern_start = std::chrono::steady_clock::now();
  const auto modern_res = leet_code::string_compression(modern_chars);
  const auto modern_elapsed = std::chrono::steady_clock::now() - modern_start;

  EXPECT_LT(modern_elapsed, std::chrono::milliseconds(500));
  ASSERT_TRUE(modern_res.has_value());
  ASSERT_LE(*modern_res, modern_chars.size());
  EXPECT_EQ(*modern_res, 5uz);
  const std::vector<char> modern_prefix(
      modern_chars.begin(),
      modern_chars.begin() + static_cast<ptrdiff_t>(*modern_res));
  EXPECT_EQ(modern_prefix, expected);

  std::vector<char> sol_chars = input;
  leet_code::Solution solution;
  const auto sol_start = std::chrono::steady_clock::now();
  const int sol_len = solution.compress(sol_chars);
  const auto sol_elapsed = std::chrono::steady_clock::now() - sol_start;

  EXPECT_LT(sol_elapsed, std::chrono::milliseconds(500));
  ASSERT_GE(sol_len, 0);
  const auto sol_len_uz = static_cast<size_t>(sol_len);
  ASSERT_LE(sol_len_uz, sol_chars.size());
  EXPECT_EQ(sol_len_uz, 5uz);
  const std::vector<char> sol_prefix(
      sol_chars.begin(),
      sol_chars.begin() + static_cast<ptrdiff_t>(sol_len_uz));
  EXPECT_EQ(sol_prefix, expected);
}

TEST(StringCompressionTest, MaxConstraint1000PairsAnd2000CyclingSingletons) {
  constexpr size_t kMaxLen = 2'000uz;

  {
    SCOPED_TRACE("1000 alternating pairs -> length 2000");
    std::vector<char> pairs_input;
    std::vector<char> pairs_expected;
    pairs_input.reserve(kMaxLen);
    pairs_expected.reserve(kMaxLen);
    for (size_t pair_idx = 0uz; pair_idx < kMaxLen / 2uz; ++pair_idx) {
      const char ch = (pair_idx % 2uz == 0uz) ? 'a' : 'b';
      pairs_input.push_back(ch);
      pairs_input.push_back(ch);
      pairs_expected.push_back(ch);
      pairs_expected.push_back('2');
    }

    const auto start = std::chrono::steady_clock::now();
    ExpectCompressionSuccess(pairs_input, pairs_expected);
    const auto elapsed = std::chrono::steady_clock::now() - start;
    EXPECT_LT(elapsed, std::chrono::milliseconds(500));
  }

  {
    SCOPED_TRACE("2000 non-repeating adjacent chars -> length 2000");
    std::vector<char> cycling_input(kMaxLen, 'a');
    for (size_t i = 0uz; i < kMaxLen; ++i) {
      cycling_input[i] = static_cast<char>('a' + static_cast<int>(i % 3uz));
    }

    const auto start = std::chrono::steady_clock::now();
    ExpectCompressionSuccess(cycling_input, cycling_input);
    const auto elapsed = std::chrono::steady_clock::now() - start;
    EXPECT_LT(elapsed, std::chrono::milliseconds(500));
  }
}

struct OjTestCase {
  std::vector<char> input;
  std::vector<char> expected_prefix;
};

TEST(StringCompressionTest, LeetCodeOnlineJudgeSimulationHarness) {
  std::vector<char> hundred_xs(100uz, 'x');
  hundred_xs.push_back('y');

  const std::vector<OjTestCase> cases = {
      {.input = to_chars("aabbccc"), .expected_prefix = to_chars("a2b2c3")},
      {.input = to_chars("a"), .expected_prefix = to_chars("a")},
      {.input = to_chars("abbbbbbbbbbbb"), .expected_prefix = to_chars("ab12")},
      {.input = to_chars("abcdef"), .expected_prefix = to_chars("abcdef")},
      {.input = to_chars("aabaa"), .expected_prefix = to_chars("a2ba2")},
      {.input = to_chars("9999999999"), .expected_prefix = to_chars("910")},
      {.input = hundred_xs, .expected_prefix = to_chars("x100y")},
  };

  leet_code::Solution solution;
  const auto start = std::chrono::steady_clock::now();
  for (size_t i = 0uz; i < cases.size(); ++i) {
    SCOPED_TRACE(i);
    std::vector<char> chars = cases[i].input;
    const int new_len = solution.compress(chars);
    ASSERT_GE(new_len, 0);
    const auto new_len_uz = static_cast<size_t>(new_len);
    ASSERT_LE(new_len_uz, chars.size());
    EXPECT_EQ(new_len_uz, cases[i].expected_prefix.size());
    const std::vector<char> actual_prefix(
        chars.begin(), chars.begin() + static_cast<ptrdiff_t>(new_len_uz));
    EXPECT_EQ(actual_prefix, cases[i].expected_prefix);
  }
  const auto elapsed = std::chrono::steady_clock::now() - start;
  EXPECT_LT(elapsed, std::chrono::milliseconds(500));
}

}  // namespace
