/// @file systems_no_rtti_test.cpp
/// @brief Standalone GoogleTest-free C++23 CTest executable verifying that
/// `common::common` and all `systems::*` C++23 headers and libraries compile,
/// instantiate templates, and execute cleanly under `-fno-exceptions
/// -fno-rtti`.

#if defined(SYSTEMS_REQUIRE_NO_RTTI_EXCEPTIONS)
#if defined(__EXCEPTIONS) || defined(__cpp_exceptions)
#error "C++ exceptions must be disabled (-fno-exceptions) in systems-no-rtti"
#endif
#if defined(__GXX_RTTI) || defined(__cpp_rtti)
#error "C++ RTTI must be disabled (-fno-rtti) in systems-no-rtti"
#endif
#endif

#if defined(SYSTEMS_POSIX_SUPPORTED)
#include <unistd.h>
#endif

#include <array>
#include <charconv>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <optional>
#include <print>
#include <span>
#include <string_view>
#include <system_error>

#include "common/math_extra.hpp"
#include "systems/bitmap_flip.hpp"
#include "systems/bitmap_utils.hpp"
#include "systems/bounded_fifo.hpp"
#include "systems/platform.hpp"
#include "systems/process_rendezvous.hpp"
#include "systems/shm_pubsub.hpp"

namespace {

static_assert(common::Integer<int>);
static_assert(common::Integer<uint32_t>);
static_assert(common::Integer<int64_t>);
static_assert(!common::Integer<bool>);
static_assert(common::checked_add(12, 30) == 42);
static_assert(common::checked_add(std::numeric_limits<uint32_t>::max(), 1U) ==
              std::nullopt);
static_assert(systems::platform::kCacheLineSize >= 64uz);

[[nodiscard]] auto test_common_and_platform() noexcept -> bool {
  if (!systems::platform::kIsSupportedTarget) {
    return false;
  }
  const auto valid_sum = common::checked_add(int64_t{100}, int64_t{250});
  const auto overflow_sum =
      common::checked_add(std::numeric_limits<int64_t>::max(), int64_t{1});
  const auto portable_sum =
      common::detail::checked_add_portable(uint32_t{7}, uint32_t{9});
  return valid_sum.has_value() && *valid_sum == 350 &&
         !overflow_sum.has_value() && portable_sum.has_value() &&
         *portable_sum == 16U;
}

[[nodiscard]] auto test_bounded_fifo() -> bool {
  systems::BoundedFifo<uint32_t, 4uz> fifo;
  if (!fifo.empty() || fifo.full() || fifo.closed()) {
    return false;
  }
  if (!fifo.try_push(10U) || !fifo.try_emplace(20U) ||
      !fifo.emplace_for(std::chrono::milliseconds{10}, 30U) ||
      !fifo.push(40U)) {
    return false;
  }
  if (!fifo.full() || fifo.try_push(50U) || fifo.size() != 4uz) {
    return false;
  }
  const auto v0 = fifo.try_pop();
  const auto v1 = fifo.pop_for(std::chrono::milliseconds{10});
  const auto v2 = fifo.pop();
  fifo.close();
  const auto v3 = fifo.pop();
  const auto after_close = fifo.pop();
  return fifo.closed() && v0 == 10U && v1 == 20U && v2 == 30U && v3 == 40U &&
         !after_close.has_value();
}

[[nodiscard]] auto test_bitmap_flip() noexcept -> bool {
  std::array<uint8_t, 2uz> row{0x01U, 0x00U};
  if (!systems::flip_bitmap(row, 16uz, 1uz).has_value() || row[0] != 0x00U ||
      row[1] != 0x80U) {
    return false;
  }
  if (!systems::flip_bitmap_unaligned(row, 16uz, 1uz).has_value() ||
      row[0] != 0x01U || row[1] != 0x00U) {
    return false;
  }
  if (!systems::flip_bitmap_unaligned_optimized(row, 16uz, 1uz).has_value() ||
      row[0] != 0x00U || row[1] != 0x80U) {
    return false;
  }
  if (!systems::flip_bitmap_stride(row, 16uz, 1uz, 2uz).has_value() ||
      row[0] != 0x01U || row[1] != 0x00U) {
    return false;
  }
  const systems::BitmapRoi roi{
      .x = 0uz, .y = 0uz, .width = 16uz, .height = 1uz};
  const auto err = systems::flip_bitmap(row, 7uz, 1uz);
  return systems::flip_bitmap_roi(row, 16uz, 1uz, 2uz, roi).has_value() &&
         row[0] == 0x00U && row[1] == 0x80U && !err.has_value() &&
         err.error() == systems::BitmapFlipError::kInvalidWidth &&
         !systems::to_string(err.error()).empty() &&
         systems::internal::reverse_bits(0x01U) == 0x80U &&
         systems::internal::reverse_bits_lookup(0x01U) == 0x80U;
}

#if defined(SYSTEMS_POSIX_SUPPORTED)
struct ShmNameBuffer {
  std::array<char, systems::platform::kMaxShmNameLength + 1uz> chars{};
  size_t length{0uz};

  [[nodiscard]] auto view() const noexcept -> std::string_view {
    return std::string_view{chars.data(), length};
  }
};

[[nodiscard]] auto make_pid_name(std::string_view prefix) noexcept
    -> ShmNameBuffer {
  ShmNameBuffer out{};
  std::memcpy(out.chars.data(), prefix.data(), prefix.size());
  const auto pid = static_cast<int64_t>(::getpid());
  const auto [end_ptr, ec] =
      std::to_chars(out.chars.data() + prefix.size(),
                    out.chars.data() + out.chars.size() - 1uz, pid);
  if (ec == std::errc{}) {
    out.length = static_cast<size_t>(end_ptr - out.chars.data());
  }
  return out;
}
#endif

[[nodiscard]] auto test_process_rendezvous_and_shm_pubsub() noexcept -> bool {
#if !defined(SYSTEMS_POSIX_SUPPORTED)
  return true;
#else
  const auto rdv_buf = make_pid_name("/prvnr_");
  const auto shm_buf = make_pid_name("/shmnr_");
  const std::string_view rdv_name = rdv_buf.view();
  const std::string_view shm_name = shm_buf.view();
  static_cast<void>(systems::ProcessRendezvous::unlink(rdv_name));
  static_cast<void>(systems::ShmChannel::unlink(shm_name));

  auto rdv = systems::ProcessRendezvous::create(rdv_name);
  if (!rdv) {
    return false;
  }
  const bool rdv_ok =
      rdv->signal_producer_ready().has_value() && rdv->is_producer_ready() &&
      rdv->signal_consumer_ready().has_value() && rdv->is_consumer_ready() &&
      rdv->wait_producer_ready_for(std::chrono::milliseconds{5}).has_value() &&
      !systems::to_string(systems::ProcessRendezvousError::kClosed).empty();
  rdv->close();
  static_cast<void>(systems::ProcessRendezvous::unlink(rdv_name));
  if (!rdv_ok) {
    return false;
  }

  const systems::ShmPubSubConfig cfg{.slot_count = 4U, .slot_size = 16U};
  auto ch = systems::ShmChannel::create(shm_name, cfg);
  if (!ch) {
    return false;
  }
  auto pub = systems::ShmPublisher::attach(*ch);
  auto sub =
      systems::ShmSubscriber::attach(*ch, systems::ShmReadMode::kInOrder);
  bool shm_ok = false;
  if (pub.has_value() && sub.has_value()) {
    const uint64_t sent = 0xCAFE'BABE'DEAD'BEEFULL;
    const auto sent_bytes =
        std::as_bytes(std::span<const uint64_t, 1uz>{&sent, 1uz});
    uint64_t received = 0ULL;
    auto recv_bytes =
        std::as_writable_bytes(std::span<uint64_t, 1uz>{&received, 1uz});
    const auto seq = pub->publish(sent_bytes);
    const auto sample = sub->try_receive(recv_bytes);
    shm_ok = seq.has_value() && *seq == 1ULL && sample.has_value() &&
             sample->sequence == 1ULL && received == sent &&
             !systems::to_string(systems::ShmPubSubError::kClosed).empty();
  }
  ch->close();
  static_cast<void>(systems::ShmChannel::unlink(shm_name));
  return shm_ok;
#endif
}

struct TestCase {
  std::string_view name;
  auto (*fn)() -> bool;
};

constexpr std::array<TestCase, 4uz> kTests{{
    {.name = "common_and_platform", .fn = test_common_and_platform},
    {.name = "bounded_fifo", .fn = test_bounded_fifo},
    {.name = "bitmap_flip", .fn = test_bitmap_flip},
    {.name = "process_rendezvous_and_shm_pubsub",
     .fn = test_process_rendezvous_and_shm_pubsub},
}};

}  // namespace

auto main(int argc, char* argv[]) -> int {
  const std::span<char*> args{argv, static_cast<size_t>(argc)};
  if (args.size() == 1uz) {
    for (const auto& test : kTests) {
      if (!test.fn()) {
        std::println(stderr, "FAILED: {}", test.name);
        return 1;
      }
    }
    return 0;
  }

  if (args.size() == 2uz && std::string_view{args[1]} == "--list-tests") {
    for (const auto& test : kTests) {
      std::println("{}", test.name);
    }
    return 0;
  }

  if (args.size() == 3uz && std::string_view{args[1]} == "--run-test") {
    const std::string_view target{args[2]};
    for (const auto& test : kTests) {
      if (test.name == target) {
        return test.fn() ? 0 : 1;
      }
    }
    std::println(stderr, "Unknown C++23 no-RTTI test case: {}", target);
    return 2;
  }

  std::println(stderr, "Usage: {} [--list-tests | --run-test <name>]",
               args.empty() ? "systems_no_rtti_test" : args[0]);
  return 2;
}
