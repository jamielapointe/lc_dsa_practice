/// @file fixed_ring_buffer_test.cpp
/// @brief Comprehensive unit, failure-path, wrap-around, value-semantics, and
/// differential fuzz tests for `common::container::FixedRingBuffer`.
///
/// Coverage notes:
/// - Every reachable failure branch in `FixedRingBuffer` is explicitly tested:
///   - `create(0)` and `create(> std::vector<T>::max_size())` ->
///     `RingBufferError::kInvalidArgument`.
///   - `front()`, `back()`, and `pop_front()` on both freshly constructed and
///     post-wrap drained empty buffers -> `RingBufferError::kBufferIsEmpty`.
///   - `push_back()` on full buffers (both initial fill and wrapped-around fill
///     where `read_ptr_ == write_ptr_ != 0`) ->
///     `RingBufferError::kBufferIsFull` with strong non-overwriting
///     verification.
/// - Physical host OOM (`std::bad_alloc` when `1 <= capacity <= max_size()`
///   exceeds available system memory) is intentionally not caught inside
///   `FixedRingBuffer::create()` and not triggered in unit tests: the header
///   stays compatible with `-fno-exceptions` builds (where `try`/`catch` is
///   ill-formed and allocation failure terminates), and forcing multi-terabyte
///   host OOM in a unit test is non-hermetic.

#include "common/fixed_ring_buffer.hpp"

#include <gtest/gtest.h>

#include <array>
#include <concepts>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <expected>
#include <limits>
#include <random>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

namespace {

using common::container::FixedRingBuffer;
using common::container::RingBufferError;

/// @brief Trivially copyable composite telemetry record for multi-field
/// testing.
struct TelemetryFrame {
  uint64_t timestamp_ns{0};
  int32_t reading{0};
  uint16_t channel{0};
  uint16_t status_bits{0};

  friend constexpr auto operator==(const TelemetryFrame&,
                                   const TelemetryFrame&) noexcept
      -> bool = default;
};

/// @brief Trivially copyable type lacking default construction (not
/// `std::semiregular`).
struct NonDefaultConstructibleTrivial {
  NonDefaultConstructibleTrivial() = delete;
  explicit constexpr NonDefaultConstructibleTrivial(int v) noexcept
      : value(v) {}
  int value;
};

enum class SampleTag : uint8_t {
  kIdle = 0,
  kActive = 1,
  kFault = 2,
};

template <typename T>
concept CanInstantiateFixedRingBuffer =
    requires { typename FixedRingBuffer<T>; };

// ============================================================================
// COMPILE-TIME CONCEPT, TRAIT & NOEXCEPT CONTRACTS
// ============================================================================

static_assert(CanInstantiateFixedRingBuffer<int>);
static_assert(CanInstantiateFixedRingBuffer<int8_t>);
static_assert(CanInstantiateFixedRingBuffer<uint8_t>);
static_assert(CanInstantiateFixedRingBuffer<int32_t>);
static_assert(CanInstantiateFixedRingBuffer<uint32_t>);
static_assert(CanInstantiateFixedRingBuffer<int64_t>);
static_assert(CanInstantiateFixedRingBuffer<uint64_t>);
static_assert(CanInstantiateFixedRingBuffer<size_t>);
static_assert(CanInstantiateFixedRingBuffer<double>);
static_assert(CanInstantiateFixedRingBuffer<bool>);
static_assert(CanInstantiateFixedRingBuffer<SampleTag>);
static_assert(CanInstantiateFixedRingBuffer<TelemetryFrame>);

// Reject non-trivially-copyable or non-semiregular element types.
static_assert(!CanInstantiateFixedRingBuffer<std::string>);
static_assert(!CanInstantiateFixedRingBuffer<std::vector<int>>);
static_assert(!CanInstantiateFixedRingBuffer<NonDefaultConstructibleTrivial>);
static_assert(!CanInstantiateFixedRingBuffer<const int>);
static_assert(!CanInstantiateFixedRingBuffer<int&>);
static_assert(!CanInstantiateFixedRingBuffer<void>);

// Factory-only construction + Rule-of-Zero value traits.
static_assert(!std::is_default_constructible_v<FixedRingBuffer<int>>);
static_assert(std::is_copy_constructible_v<FixedRingBuffer<int>>);
static_assert(std::is_copy_assignable_v<FixedRingBuffer<int>>);
static_assert(std::is_nothrow_move_constructible_v<FixedRingBuffer<int>>);
static_assert(std::is_nothrow_move_assignable_v<FixedRingBuffer<int>>);

// Steady-state operations must all be `noexcept`.
static_assert(noexcept(std::declval<const FixedRingBuffer<int>&>().is_empty()));
static_assert(noexcept(std::declval<const FixedRingBuffer<int>&>().is_full()));
static_assert(noexcept(std::declval<const FixedRingBuffer<int>&>().size()));
static_assert(noexcept(std::declval<const FixedRingBuffer<int>&>().capacity()));
static_assert(noexcept(std::declval<const FixedRingBuffer<int>&>().front()));
static_assert(noexcept(std::declval<const FixedRingBuffer<int>&>().back()));
static_assert(noexcept(std::declval<FixedRingBuffer<int>&>().push_back(0)));
static_assert(noexcept(std::declval<FixedRingBuffer<int>&>().pop_front()));

/// @brief Deterministic factory producing distinct values of `T` per index.
template <typename T>
constexpr auto MakeSampleValue(size_t index) noexcept -> T {
  const auto bounded = static_cast<uint8_t>(index & 0x3Fuz);
  if constexpr (std::same_as<T, TelemetryFrame>) {
    return TelemetryFrame{
        .timestamp_ns =
            (static_cast<uint64_t>(bounded) * uint64_t{1'000}) + uint64_t{7},
        .reading = (static_cast<int32_t>(bounded) * 3) - 11,
        .channel = static_cast<uint16_t>(bounded),
        .status_bits =
            static_cast<uint16_t>(static_cast<uint16_t>(bounded) * uint16_t{5}),
    };
  } else if constexpr (std::same_as<T, double>) {
    return (static_cast<double>(bounded) * 1.25) - 3.5;
  } else {
    return static_cast<T>(bounded + uint8_t{10});
  }
}

// ============================================================================
// TYPED SUITE: EXERCISES EVERY METHOD & EVERY BRANCH PER INSTANTIATION
// ============================================================================

template <typename T>
class FixedRingBufferTypedTest : public ::testing::Test {};

using RingElementTypes =
    ::testing::Types<uint8_t, int, int64_t, double, TelemetryFrame>;
TYPED_TEST_SUITE(FixedRingBufferTypedTest, RingElementTypes);

TYPED_TEST(FixedRingBufferTypedTest,
           FullLifecycleAndFailureBranchesPerElementType) {
  using T = TypeParam;

  // 1. Invalid `create()` arguments: zero capacity and > `vector::max_size()`.
  const auto zero_buf = FixedRingBuffer<T>::create(0uz);
  ASSERT_FALSE(zero_buf.has_value());
  EXPECT_EQ(zero_buf.error(), RingBufferError::kInvalidArgument);

  const size_t max_vec_size = std::vector<T>{}.max_size();
  // On 64-bit platforms `std::vector<T>::max_size()` is bounded by
  // `PTRDIFF_MAX` (`< SIZE_MAX`), so `SIZE_MAX` always exceeds `max_size()`.
  static_assert(std::numeric_limits<ptrdiff_t>::max() <
                std::numeric_limits<size_t>::max());
  ASSERT_LT(max_vec_size, std::numeric_limits<size_t>::max());

  const auto overflow_buf = FixedRingBuffer<T>::create(max_vec_size + 1uz);
  ASSERT_FALSE(overflow_buf.has_value());
  EXPECT_EQ(overflow_buf.error(), RingBufferError::kInvalidArgument);

  const auto size_max_buf =
      FixedRingBuffer<T>::create(std::numeric_limits<size_t>::max());
  ASSERT_FALSE(size_max_buf.has_value());
  EXPECT_EQ(size_max_buf.error(), RingBufferError::kInvalidArgument);

  // 2. Valid creation (`capacity == 3` exercises both wrapping and non-wrapping
  // cursor increments as well as both ternary arms of `back()`).
  auto created = FixedRingBuffer<T>::create(3uz);
  ASSERT_TRUE(created.has_value());
  FixedRingBuffer<T> buf = std::move(*created);

  EXPECT_EQ(buf.capacity(), 3uz);
  EXPECT_EQ(buf.size(), 0uz);
  EXPECT_TRUE(buf.is_empty());
  EXPECT_FALSE(buf.is_full());

  // 3. Empty-buffer failure checks on newly created buffer (`read_ptr_ == 0`).
  const auto empty_front = buf.front();
  ASSERT_FALSE(empty_front.has_value());
  EXPECT_EQ(empty_front.error(), RingBufferError::kBufferIsEmpty);

  const auto empty_back = buf.back();
  ASSERT_FALSE(empty_back.has_value());
  EXPECT_EQ(empty_back.error(), RingBufferError::kBufferIsEmpty);

  const auto empty_pop = buf.pop_front();
  ASSERT_FALSE(empty_pop.has_value());
  EXPECT_EQ(empty_pop.error(), RingBufferError::kBufferIsEmpty);

  // 4. Fill to capacity: exercises `write_ptr_ != 0` and `write_ptr_ == 0`
  // wrap-around in both `push_back()` and `back()`.
  const T v0 = MakeSampleValue<T>(0uz);
  const T v1 = MakeSampleValue<T>(1uz);
  const T v2 = MakeSampleValue<T>(2uz);
  const T v3 = MakeSampleValue<T>(3uz);
  const T v4 = MakeSampleValue<T>(4uz);
  const T rejected = MakeSampleValue<T>(99uz);

  ASSERT_TRUE(buf.push_back(v0).has_value());
  EXPECT_EQ(buf.size(), 1uz);
  EXPECT_FALSE(buf.is_empty());
  EXPECT_FALSE(buf.is_full());
  EXPECT_EQ(*buf.front(), v0);
  EXPECT_EQ(*buf.back(), v0);  // `write_ptr_ == 1` (`write_ptr_ - 1` arm).

  ASSERT_TRUE(buf.push_back(v1).has_value());
  ASSERT_TRUE(buf.push_back(v2).has_value());  // `write_ptr_` wraps `3 -> 0`.
  EXPECT_EQ(buf.size(), 3uz);
  EXPECT_TRUE(buf.is_full());
  EXPECT_EQ(*buf.front(), v0);
  EXPECT_EQ(*buf.back(), v2);  // `write_ptr_ == 0` (`data_.size() - 1` arm).

  // 5. Full-buffer failure check: non-overwriting strong guarantee.
  const auto full_push = buf.push_back(rejected);
  ASSERT_FALSE(full_push.has_value());
  EXPECT_EQ(full_push.error(), RingBufferError::kBufferIsFull);
  EXPECT_EQ(buf.size(), 3uz);
  EXPECT_EQ(*buf.front(), v0);
  EXPECT_EQ(*buf.back(), v2);

  // 6. Partial pop + wrap-around push + full check when `read_ptr_ != 0`.
  ASSERT_TRUE(buf.pop_front().has_value());  // `read_ptr_` `0 -> 1` (non-wrap).
  EXPECT_EQ(buf.size(), 2uz);
  EXPECT_FALSE(buf.is_full());
  EXPECT_EQ(*buf.front(), v1);
  // `write_ptr_` is still `0` while `size == 2` (neither full nor empty).
  EXPECT_EQ(*buf.back(), v2);

  ASSERT_TRUE(buf.push_back(v3).has_value());  // Writes slot 0, `write_ptr_=1`.
  EXPECT_TRUE(buf.is_full());
  EXPECT_EQ(*buf.front(), v1);
  EXPECT_EQ(*buf.back(), v3);

  const auto wrapped_full_push = buf.push_back(rejected);
  ASSERT_FALSE(wrapped_full_push.has_value());
  EXPECT_EQ(wrapped_full_push.error(), RingBufferError::kBufferIsFull);

  // 7. Drain across wrap-around (`read_ptr_` `1 -> 2 -> 0 -> 1`).
  ASSERT_TRUE(
      buf.pop_front().has_value());  // Pops `v1` (`read_ptr_` `1 -> 2`).
  ASSERT_TRUE(
      buf.pop_front().has_value());  // Pops `v2` (`read_ptr_` `2 -> 0`).
  EXPECT_EQ(buf.size(), 1uz);
  EXPECT_EQ(*buf.front(), v3);
  EXPECT_EQ(*buf.back(), v3);

  ASSERT_TRUE(
      buf.pop_front().has_value());  // Pops `v3` (`read_ptr_` `0 -> 1`).
  EXPECT_TRUE(buf.is_empty());
  EXPECT_EQ(buf.size(), 0uz);

  // 8. Empty-buffer failure checks when `read_ptr_ == write_ptr_ == 1 != 0`,
  // followed by recovery push/pop.
  EXPECT_EQ(buf.front().error(), RingBufferError::kBufferIsEmpty);
  EXPECT_EQ(buf.back().error(), RingBufferError::kBufferIsEmpty);
  EXPECT_EQ(buf.pop_front().error(), RingBufferError::kBufferIsEmpty);

  ASSERT_TRUE(buf.push_back(v4).has_value());
  EXPECT_EQ(buf.size(), 1uz);
  EXPECT_EQ(*buf.front(), v4);
  EXPECT_EQ(*buf.back(), v4);
}

// ============================================================================
// BOUNDARY, CAPACITY-1, VALUE SEMANTICS & DIFFERENTIAL FUZZING TESTS
// ============================================================================

TEST(FixedRingBufferTest, CapacityOneSingleSlotRepeatedWrapCycles) {
  auto created = FixedRingBuffer<int>::create(1uz);
  ASSERT_TRUE(created.has_value());
  auto& buf = *created;

  EXPECT_EQ(buf.capacity(), 1uz);
  EXPECT_TRUE(buf.is_empty());
  EXPECT_FALSE(buf.is_full());

  for (int cycle = 0; cycle < 16; ++cycle) {
    SCOPED_TRACE(cycle);
    EXPECT_EQ(buf.front().error(), RingBufferError::kBufferIsEmpty);
    EXPECT_EQ(buf.back().error(), RingBufferError::kBufferIsEmpty);
    EXPECT_EQ(buf.pop_front().error(), RingBufferError::kBufferIsEmpty);

    const int val = (cycle * 10) + 1;
    ASSERT_TRUE(buf.push_back(val).has_value());
    EXPECT_FALSE(buf.is_empty());
    EXPECT_TRUE(buf.is_full());
    EXPECT_EQ(buf.size(), 1uz);
    EXPECT_EQ(*buf.front(), val);
    EXPECT_EQ(*buf.back(), val);

    // Non-overwriting when capacity-1 slot is occupied.
    const auto overflow = buf.push_back(-999);
    ASSERT_FALSE(overflow.has_value());
    EXPECT_EQ(overflow.error(), RingBufferError::kBufferIsFull);
    EXPECT_EQ(*buf.front(), val);
    EXPECT_EQ(*buf.back(), val);

    ASSERT_TRUE(buf.pop_front().has_value());
    EXPECT_TRUE(buf.is_empty());
    EXPECT_FALSE(buf.is_full());
    EXPECT_EQ(buf.size(), 0uz);
  }
}

TEST(FixedRingBufferTest, EmptyFailureAtEveryCursorOffsetPreservesInvariants) {
  constexpr size_t kCap = 5uz;
  auto created = FixedRingBuffer<int>::create(kCap);
  ASSERT_TRUE(created.has_value());
  auto& buf = *created;

  // Walk `read_ptr_ == write_ptr_` across all `kCap` slot indices.
  for (size_t step = 0uz; step < kCap * 2uz; ++step) {
    SCOPED_TRACE(step);
    ASSERT_TRUE(buf.is_empty());
    EXPECT_EQ(buf.front().error(), RingBufferError::kBufferIsEmpty);
    EXPECT_EQ(buf.back().error(), RingBufferError::kBufferIsEmpty);
    EXPECT_EQ(buf.pop_front().error(), RingBufferError::kBufferIsEmpty);

    const int item = static_cast<int>(step) + 100;
    ASSERT_TRUE(buf.push_back(item).has_value());
    EXPECT_EQ(*buf.front(), item);
    EXPECT_EQ(*buf.back(), item);
    ASSERT_TRUE(buf.pop_front().has_value());
  }
}

TEST(FixedRingBufferTest, CopyAndMoveSemanticsPreserveWrappedFifoState) {
  auto created = FixedRingBuffer<int>::create(5uz);
  ASSERT_TRUE(created.has_value());
  FixedRingBuffer<int> original = std::move(*created);

  // Advance cursors into a wrapped configuration (`read_ptr_ = 3, write_ptr_ =
  // 2, size_ = 4`, logical contents `[40, 50, 60, 70]`).
  for (const int v : {10, 20, 30, 40, 50}) {
    ASSERT_TRUE(original.push_back(v).has_value());
  }
  for (int i = 0; i < 3; ++i) {
    ASSERT_TRUE(original.pop_front().has_value());
  }
  ASSERT_TRUE(original.push_back(60).has_value());
  ASSERT_TRUE(original.push_back(70).has_value());

  constexpr std::array<int, 4uz> kExpected = {40, 50, 60, 70};

  // Copy construction creates an independent deep copy.
  FixedRingBuffer<int> copy_constructed(original);
  ASSERT_TRUE(copy_constructed.push_back(80).has_value());
  EXPECT_EQ(original.size(), 4uz);
  EXPECT_EQ(copy_constructed.size(), 5uz);
  EXPECT_EQ(*original.back(), 70);
  EXPECT_EQ(*copy_constructed.back(), 80);

  // Copy assignment overwrites a buffer of different capacity/state.
  auto other_created = FixedRingBuffer<int>::create(2uz);
  ASSERT_TRUE(other_created.has_value());
  FixedRingBuffer<int> copy_assigned = std::move(*other_created);
  ASSERT_TRUE(copy_assigned.push_back(-1).has_value());
  copy_assigned = original;
  EXPECT_EQ(copy_assigned.capacity(), 5uz);
  EXPECT_EQ(copy_assigned.size(), 4uz);

  // Move construction and move assignment transfer wrapped state cleanly.
  FixedRingBuffer<int> move_constructed(std::move(copy_assigned));
  auto move_target_created = FixedRingBuffer<int>::create(1uz);
  ASSERT_TRUE(move_target_created.has_value());
  FixedRingBuffer<int> move_assigned = std::move(*move_target_created);
  move_assigned = std::move(move_constructed);

  EXPECT_EQ(move_assigned.capacity(), 5uz);
  EXPECT_EQ(move_assigned.size(), 4uz);
  for (const int expected_val : kExpected) {
    ASSERT_EQ(*move_assigned.front(), expected_val);
    ASSERT_TRUE(move_assigned.pop_front().has_value());
  }
  EXPECT_TRUE(move_assigned.is_empty());

  // `original` remains completely unaffected by mutations on copies/moves.
  for (const int expected_val : kExpected) {
    ASSERT_EQ(*original.front(), expected_val);
    ASSERT_TRUE(original.pop_front().has_value());
  }
  EXPECT_TRUE(original.is_empty());
}

TEST(FixedRingBufferTest, DifferentialSeededPrngMatchesStdDequeOracle) {
  constexpr auto kSeed = uint64_t{0x20261125F1F0B0FF};
  constexpr std::array<size_t, 6uz> kCapacities = {1uz, 2uz,  3uz,
                                                   7uz, 16uz, 64uz};
  constexpr size_t kOpsPerCapacity = 2'500uz;

  std::mt19937_64 rng(kSeed);
  std::uniform_int_distribution<int> op_dist(0, 99);
  std::uniform_int_distribution<int> val_dist(-1'000'000, 1'000'000);

  for (const size_t cap : kCapacities) {
    SCOPED_TRACE(cap);
    auto created = FixedRingBuffer<int>::create(cap);
    ASSERT_TRUE(created.has_value());
    auto& buf = *created;
    std::deque<int> oracle;

    for (size_t step = 0uz; step < kOpsPerCapacity; ++step) {
      ASSERT_EQ(buf.capacity(), cap);
      ASSERT_EQ(buf.size(), oracle.size());
      ASSERT_EQ(buf.is_empty(), oracle.empty());
      ASSERT_EQ(buf.is_full(), oracle.size() == cap);

      if (oracle.empty()) {
        EXPECT_EQ(buf.front().error(), RingBufferError::kBufferIsEmpty);
        EXPECT_EQ(buf.back().error(), RingBufferError::kBufferIsEmpty);
      } else {
        ASSERT_EQ(*buf.front(), oracle.front());
        ASSERT_EQ(*buf.back(), oracle.back());
      }

      const int op = op_dist(rng);
      if (op < 55) {
        const int val = val_dist(rng);
        const auto res = buf.push_back(val);
        if (oracle.size() == cap) {
          ASSERT_FALSE(res.has_value());
          EXPECT_EQ(res.error(), RingBufferError::kBufferIsFull);
        } else {
          ASSERT_TRUE(res.has_value());
          oracle.push_back(val);
        }
      } else {
        const auto res = buf.pop_front();
        if (oracle.empty()) {
          ASSERT_FALSE(res.has_value());
          EXPECT_EQ(res.error(), RingBufferError::kBufferIsEmpty);
        } else {
          ASSERT_TRUE(res.has_value());
          oracle.pop_front();
        }
      }
    }
  }
}

}  // namespace
