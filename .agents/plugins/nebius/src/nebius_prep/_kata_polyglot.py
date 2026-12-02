"""C23, C++23, and Go 1.27+ (1.27.4) TDD-red stubs, test suites, and reference solutions."""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True, kw_only=True)
class C23KataTemplate:
    """Rendered file contents for an ISO C23 infrastructure kata."""

    header_h: str
    stub_c: str
    test_c: str
    reference_c: str


@dataclass(slots=True, frozen=True, kw_only=True)
class Cpp23KataTemplate:
    """Rendered file contents for an ISO C++23 infrastructure kata."""

    header_hpp: str
    stub_cpp: str
    test_cpp: str
    reference_cpp: str


@dataclass(slots=True, frozen=True, kw_only=True)
class GoKataTemplate:
    """Rendered file contents for a Go 1.27+ (1.27.4) infrastructure kata."""

    stub_go: str
    test_go: str
    reference_go: str


def render_c23_cmake(project_slug: str) -> str:
    """Renders a modern CMake 4.5+ manifest targeting ISO C23.

    Args:
        project_slug: Alphanumeric target suffix.

    Returns:
        CMakeLists.txt content string.
    """
    return f"""cmake_minimum_required(VERSION 4.5)
project(nebius_{project_slug}_c23 VERSION 0.1.0 LANGUAGES C)

set(CMAKE_C_STANDARD 23)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

add_executable(test_kata kata.c test_kata.c)
target_compile_options(test_kata PRIVATE -Wall -Wextra -Wpedantic -Wstrict-prototypes -Werror)
enable_testing()
add_test(NAME kata_c23_suite COMMAND test_kata)
"""


def render_cpp23_cmake(project_slug: str) -> str:
    """Renders a modern CMake 4.5+ manifest targeting ISO C++23.

    Args:
        project_slug: Alphanumeric target suffix.

    Returns:
        CMakeLists.txt content string.
    """
    return f"""cmake_minimum_required(VERSION 4.5)
project(nebius_{project_slug}_cpp23 VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(test_kata kata.cpp test_kata.cpp)
target_compile_options(test_kata PRIVATE -Wall -Wextra -Wpedantic -Werror)
enable_testing()
add_test(NAME kata_cpp23_suite COMMAND test_kata)
"""


def render_go_mod(kata_id: str) -> str:
    """Renders an idiomatic ``go.mod`` targeting Go 1.27.4.

    Args:
        kata_id: Kebab-case kata identifier.

    Returns:
        ``go.mod`` content string.
    """
    return f"module nebius.ai/katas/{kata_id}\n\ngo 1.27.4\n"


C23_KATA_TEMPLATES: dict[str, C23KataTemplate] = {
    "fencing-token-cas-lease": C23KataTemplate(
        header_h="""#pragma once

#include <stdckdint.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum fence_status : int32_t {
  FENCE_OK = 0,
  FENCE_ERR_INVALID_ARG = -1,
  FENCE_ERR_LEASE_CONFLICT = -2,
  FENCE_ERR_STALE_TOKEN = -3,
  FENCE_ERR_ALLOCATED_GUARD = -4,
};

enum node_state : uint8_t {
  NODE_BURN_IN = 0U,
  NODE_ALLOCATED = 1U,
};

struct fence_slot {
  uint32_t holder_id;
  uint64_t fencing_token;
  uint64_t expires_at_ms;
  uint64_t proxy_high_water;
};

static_assert(sizeof(enum fence_status) == 4, "32-bit status ABI");

[[nodiscard]] enum fence_status fence_acquire_lease(
    struct fence_slot* slot, uint32_t worker_id, uint64_t now_ms,
    uint64_t ttl_ms, uint64_t* token_out);

[[nodiscard]] enum fence_status fence_proxy_power_reset(
    struct fence_slot* slot, uint64_t token, enum node_state state,
    bool force_allocated_drain);

#ifdef __cplusplus
}
#endif
""",
        stub_c="""#include "kata.h"

enum fence_status fence_acquire_lease(
    struct fence_slot* slot, uint32_t worker_id, uint64_t now_ms,
    uint64_t ttl_ms, uint64_t* token_out) {
  (void)slot;
  (void)worker_id;
  (void)now_ms;
  (void)ttl_ms;
  if (token_out != nullptr) {
    *token_out = 0ULL;
  }
  return FENCE_ERR_LEASE_CONFLICT;
}

enum fence_status fence_proxy_power_reset(
    struct fence_slot* slot, uint64_t token, enum node_state state,
    bool force_allocated_drain) {
  (void)slot;
  (void)token;
  (void)state;
  (void)force_allocated_drain;
  return FENCE_ERR_STALE_TOKEN;
}
""",
        reference_c="""#include "kata.h"

enum fence_status fence_acquire_lease(
    struct fence_slot* slot, uint32_t worker_id, uint64_t now_ms,
    uint64_t ttl_ms, uint64_t* token_out) {
  if (slot == nullptr || token_out == nullptr || worker_id == 0U || ttl_ms == 0ULL) {
    return FENCE_ERR_INVALID_ARG;
  }
  if (slot->holder_id != 0U && now_ms < slot->expires_at_ms &&
      slot->holder_id != worker_id) {
    return FENCE_ERR_LEASE_CONFLICT;
  }
  uint64_t expires = 0ULL;
  uint64_t next_tok = 0ULL;
  if (ckd_add(&expires, now_ms, ttl_ms) ||
      ckd_add(&next_tok, slot->fencing_token, 1ULL)) {
    return FENCE_ERR_INVALID_ARG;
  }
  slot->holder_id = worker_id;
  slot->fencing_token = next_tok;
  slot->expires_at_ms = expires;
  *token_out = next_tok;
  return FENCE_OK;
}

enum fence_status fence_proxy_power_reset(
    struct fence_slot* slot, uint64_t token, enum node_state state,
    bool force_allocated_drain) {
  if (slot == nullptr || token == 0ULL) {
    return FENCE_ERR_INVALID_ARG;
  }
  if (token < slot->proxy_high_water) {
    return FENCE_ERR_STALE_TOKEN;
  }
  slot->proxy_high_water = token;
  if (state == NODE_ALLOCATED && !force_allocated_drain) {
    return FENCE_ERR_ALLOCATED_GUARD;
  }
  return FENCE_OK;
}
""",
        test_c="""#include "kata.h"
#include <stdio.h>

int main(void) {
  struct fence_slot slot = {};
  uint64_t tok_a = 0ULL;
  uint64_t tok_b = 0ULL;

  if (fence_acquire_lease(&slot, 1U, 1000ULL, 5000ULL, &tok_a) != FENCE_OK ||
      tok_a != 1ULL) {
    fprintf(stderr, "Expected worker 1 to acquire token 1\\n");
    return 1;
  }
  if (fence_acquire_lease(&slot, 2U, 3000ULL, 5000ULL, &tok_b) !=
      FENCE_ERR_LEASE_CONFLICT) {
    fprintf(stderr, "Expected active lease conflict\\n");
    return 1;
  }
  if (fence_acquire_lease(&slot, 2U, 6000ULL, 5000ULL, &tok_b) != FENCE_OK ||
      tok_b != 2ULL) {
    fprintf(stderr, "Expected expired takeover token 2\\n");
    return 1;
  }
  if (fence_proxy_power_reset(&slot, tok_b, NODE_BURN_IN, false) != FENCE_OK) {
    fprintf(stderr, "Expected token 2 reset acceptance\\n");
    return 1;
  }
  if (fence_proxy_power_reset(&slot, tok_a, NODE_BURN_IN, false) !=
      FENCE_ERR_STALE_TOKEN) {
    fprintf(stderr, "Expected zombie token 1 rejection\\n");
    return 1;
  }
  if (fence_proxy_power_reset(&slot, tok_b, NODE_ALLOCATED, false) !=
      FENCE_ERR_ALLOCATED_GUARD) {
    fprintf(stderr, "Expected ALLOCATED tenant guard\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "resilient-redfish-etag-client": C23KataTemplate(
        header_h="""#pragma once

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

static constexpr uint32_t RF_MAX_SLOTS = 8U;

enum rf_status : int32_t {
  RF_OK = 0,
  RF_ERR_SLOTS_FULL = -1,
  RF_ERR_ETAG_412 = -2,
  RF_ERR_TASK_FAILED = -3,
};

enum rf_task_state : uint8_t {
  RF_TASK_RUNNING = 0U,
  RF_TASK_COMPLETED = 1U,
  RF_TASK_EXCEPTION = 2U,
};

struct rf_bmc {
  uint64_t current_etag;
  uint32_t active_sessions;
  uint32_t boot_target_id;
};

[[nodiscard]] enum rf_status rf_patch_boot_once(
    struct rf_bmc* bmc, uint64_t expected_etag, uint32_t boot_target_id,
    const enum rf_task_state* polls, size_t poll_count);

#ifdef __cplusplus
}
#endif
""",
        stub_c="""#include "kata.h"

enum rf_status rf_patch_boot_once(
    struct rf_bmc* bmc, uint64_t expected_etag, uint32_t boot_target_id,
    const enum rf_task_state* polls, size_t poll_count) {
  (void)bmc;
  (void)expected_etag;
  (void)boot_target_id;
  (void)polls;
  (void)poll_count;
  return RF_ERR_TASK_FAILED;
}
""",
        reference_c="""#include "kata.h"

enum rf_status rf_patch_boot_once(
    struct rf_bmc* bmc, uint64_t expected_etag, uint32_t boot_target_id,
    const enum rf_task_state* polls, size_t poll_count) {
  if (bmc == nullptr) {
    return RF_ERR_TASK_FAILED;
  }
  if (bmc->active_sessions >= RF_MAX_SLOTS) {
    return RF_ERR_SLOTS_FULL;
  }
  bmc->active_sessions += 1U;
  enum rf_status result = RF_OK;

  if (bmc->current_etag != expected_etag) {
    result = RF_ERR_ETAG_412;
    goto cleanup;
  }
  if (poll_count > 0U && polls != nullptr) {
    bool done = false;
    for (size_t i = 0U; i < poll_count; ++i) {
      if (polls[i] == RF_TASK_COMPLETED) {
        done = true;
        break;
      }
      if (polls[i] == RF_TASK_EXCEPTION) {
        result = RF_ERR_TASK_FAILED;
        goto cleanup;
      }
    }
    if (!done) {
      result = RF_ERR_TASK_FAILED;
      goto cleanup;
    }
  }
  bmc->boot_target_id = boot_target_id;
  bmc->current_etag += 1ULL;

cleanup:
  bmc->active_sessions -= 1U;
  return result;
}
""",
        test_c="""#include "kata.h"
#include <stdio.h>

int main(void) {
  struct rf_bmc bmc = {.current_etag = 10ULL, .active_sessions = 0U, .boot_target_id = 0U};
  const enum rf_task_state ok_polls[2] = {RF_TASK_RUNNING, RF_TASK_COMPLETED};

  if (rf_patch_boot_once(&bmc, 99ULL, 1U, ok_polls, 2U) != RF_ERR_ETAG_412 ||
      bmc.active_sessions != 0U) {
    fprintf(stderr, "Expected 412 with zero leaked sessions\\n");
    return 1;
  }
  if (rf_patch_boot_once(&bmc, 10ULL, 7U, ok_polls, 2U) != RF_OK ||
      bmc.boot_target_id != 7U || bmc.active_sessions != 0U) {
    fprintf(stderr, "Expected successful patch + session release\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "bmc-ping-pong-credential-rotator": C23KataTemplate(
        header_h="""#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum rot_slot : uint8_t {
  SLOT_ADMIN_A = 0U,
  SLOT_ADMIN_B = 1U,
};

struct bmc_rotator {
  uint64_t bmc_flash_secret[2];
  uint64_t vault_secret[2];
  enum rot_slot active_slot;
};

[[nodiscard]] bool bmc_rotate_ping_pong(
    struct bmc_rotator* rot, uint64_t next_secret, bool fail_verify,
    bool fail_vault_commit);

#ifdef __cplusplus
}
#endif
""",
        stub_c="""#include "kata.h"

bool bmc_rotate_ping_pong(
    struct bmc_rotator* rot, uint64_t next_secret, bool fail_verify,
    bool fail_vault_commit) {
  (void)rot;
  (void)next_secret;
  (void)fail_verify;
  (void)fail_vault_commit;
  return false;
}
""",
        reference_c="""#include "kata.h"

bool bmc_rotate_ping_pong(
    struct bmc_rotator* rot, uint64_t next_secret, bool fail_verify,
    bool fail_vault_commit) {
  if (rot == nullptr || next_secret == 0ULL) {
    return false;
  }
  const uint8_t active = (uint8_t)rot->active_slot;
  if (rot->bmc_flash_secret[active] != rot->vault_secret[active]) {
    return false;
  }
  const uint8_t standby = (active == 0U) ? 1U : 0U;
  rot->bmc_flash_secret[standby] = next_secret;
  if (fail_verify || rot->bmc_flash_secret[standby] != next_secret) {
    return false;
  }
  if (fail_vault_commit) {
    return false;
  }
  rot->vault_secret[standby] = next_secret;
  rot->active_slot = (enum rot_slot)standby;
  return true;
}
""",
        test_c="""#include "kata.h"
#include <stdio.h>

int main(void) {
  struct bmc_rotator rot = {
      .bmc_flash_secret = {111ULL, 111ULL},
      .vault_secret = {111ULL, 111ULL},
      .active_slot = SLOT_ADMIN_A,
  };
  if (!bmc_rotate_ping_pong(&rot, 222ULL, false, false) ||
      rot.active_slot != SLOT_ADMIN_B) {
    fprintf(stderr, "Expected promotion to Admin_B\\n");
    return 1;
  }
  if (bmc_rotate_ping_pong(&rot, 333ULL, false, true) ||
      rot.active_slot != SLOT_ADMIN_B ||
      rot.bmc_flash_secret[SLOT_ADMIN_B] != rot.vault_secret[SLOT_ADMIN_B]) {
    fprintf(stderr, "Expected zero-lockout preservation of Admin_B\\n");
    return 1;
  }
  if (!bmc_rotate_ping_pong(&rot, 444ULL, false, false) ||
      rot.active_slot != SLOT_ADMIN_A) {
    fprintf(stderr, "Expected clean retry promotion to Admin_A\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "dhcp-opt82-opt93-boot-resolver": C23KataTemplate(
        header_h="""#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum boot_target : int32_t {
  BOOT_ERR_UNKNOWN_ARCH = -1,
  BOOT_BIOS_KPXE = 0,
  BOOT_UEFI_X86_64 = 1,
  BOOT_UEFI_ARM64 = 2,
  BOOT_HTTP_DYNAMIC_SCRIPT = 3,
};

[[nodiscard]] enum boot_target resolve_pxe_target(
    uint16_t opt93_arch, bool is_ipxe_opt77, uint8_t* opt176_no_pxedhcp_out);

#ifdef __cplusplus
}
#endif
""",
        stub_c="""#include "kata.h"

enum boot_target resolve_pxe_target(
    uint16_t opt93_arch, bool is_ipxe_opt77, uint8_t* opt176_no_pxedhcp_out) {
  (void)opt93_arch;
  (void)is_ipxe_opt77;
  if (opt176_no_pxedhcp_out != nullptr) {
    *opt176_no_pxedhcp_out = 0U;
  }
  return BOOT_ERR_UNKNOWN_ARCH;
}
""",
        reference_c="""#include "kata.h"

enum boot_target resolve_pxe_target(
    uint16_t opt93_arch, bool is_ipxe_opt77, uint8_t* opt176_no_pxedhcp_out) {
  if (opt176_no_pxedhcp_out == nullptr) {
    return BOOT_ERR_UNKNOWN_ARCH;
  }
  *opt176_no_pxedhcp_out = 1U;
  if (is_ipxe_opt77 || opt93_arch == 0x0010U) {
    return BOOT_HTTP_DYNAMIC_SCRIPT;
  }
  switch (opt93_arch) {
    case 0x0000U:
      return BOOT_BIOS_KPXE;
    case 0x0007U:
    case 0x0009U:
      return BOOT_UEFI_X86_64;
    case 0x000BU:
      return BOOT_UEFI_ARM64;
    default:
      return BOOT_ERR_UNKNOWN_ARCH;
  }
}
""",
        test_c="""#include "kata.h"
#include <stdio.h>

int main(void) {
  uint8_t opt176 = 0U;
  if (resolve_pxe_target(0x000BU, false, &opt176) != BOOT_UEFI_ARM64 ||
      opt176 != 1U) {
    fprintf(stderr, "Expected ARM64 UEFI stage-1 target\\n");
    return 1;
  }
  if (resolve_pxe_target(0x000BU, true, &opt176) != BOOT_HTTP_DYNAMIC_SCRIPT) {
    fprintf(stderr, "Expected Option 77 iPXE loop-breaker HTTP script\\n");
    return 1;
  }
  if (resolve_pxe_target(0x0007U, false, &opt176) != BOOT_UEFI_X86_64) {
    fprintf(stderr, "Expected x86_64 UEFI target\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "nccl-busbw-dcgm-health-gate": C23KataTemplate(
        header_h="""#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum health_gate_verdict : int32_t {
  GATE_ERR_INVALID = -1,
  GATE_HEALTHY = 0,
  GATE_SUSPICIOUS_NODE_PROBLEM = 1,
  GATE_HARDWARE_RMA = 2,
};

struct gpu_gate_input {
  double algbw_gbps;
  uint32_t num_ranks;
  bool is_all_reduce;
  double fabric_rate_gbps;
  uint32_t lnk_cap_width;
  uint32_t lnk_sta_width;
  uint32_t sram_uce_count;
  uint32_t xid79_count;
  bool remapped_rows_failure;
};

[[nodiscard]] enum health_gate_verdict evaluate_gpu_gate(
    const struct gpu_gate_input* in, double* busbw_out);

#ifdef __cplusplus
}
#endif
""",
        stub_c="""#include "kata.h"

enum health_gate_verdict evaluate_gpu_gate(
    const struct gpu_gate_input* in, double* busbw_out) {
  (void)in;
  if (busbw_out != nullptr) {
    *busbw_out = 0.0;
  }
  return GATE_ERR_INVALID;
}
""",
        reference_c="""#include "kata.h"

enum health_gate_verdict evaluate_gpu_gate(
    const struct gpu_gate_input* in, double* busbw_out) {
  if (in == nullptr || busbw_out == nullptr || in->num_ranks < 2U) {
    return GATE_ERR_INVALID;
  }
  const double n = (double)in->num_ranks;
  const double factor = in->is_all_reduce ? ((2.0 * (n - 1.0)) / n) : ((n - 1.0) / n);
  const double busbw = in->algbw_gbps * factor;
  *busbw_out = busbw;

  if (in->remapped_rows_failure || in->sram_uce_count > 4U || in->xid79_count >= 2U) {
    return GATE_HARDWARE_RMA;
  }
  if (busbw < (in->fabric_rate_gbps * 0.92) ||
      in->lnk_sta_width < in->lnk_cap_width || in->xid79_count == 1U) {
    return GATE_SUSPICIOUS_NODE_PROBLEM;
  }
  return GATE_HEALTHY;
}
""",
        test_c="""#include "kata.h"
#include <math.h>
#include <stdio.h>

int main(void) {
  double busbw = 0.0;
  const struct gpu_gate_input ok_400g = {
      .algbw_gbps = 215.0,
      .num_ranks = 8U,
      .is_all_reduce = true,
      .fabric_rate_gbps = 400.0,
      .lnk_cap_width = 16U,
      .lnk_sta_width = 16U,
      .sram_uce_count = 0U,
      .xid79_count = 0U,
      .remapped_rows_failure = false,
  };
  if (evaluate_gpu_gate(&ok_400g, &busbw) != GATE_HEALTHY ||
      fabs(busbw - 376.25) > 1e-6) {
    fprintf(stderr, "Expected HEALTHY at 376.25 GB/s on 400G\\n");
    return 1;
  }
  struct gpu_gate_input bad_800g = ok_400g;
  bad_800g.fabric_rate_gbps = 800.0;
  if (evaluate_gpu_gate(&bad_800g, &busbw) != GATE_SUSPICIOUS_NODE_PROBLEM) {
    fprintf(stderr, "Expected 376.25 GB/s to fail 800G 92%% floor\\n");
    return 1;
  }
  struct gpu_gate_input rma = ok_400g;
  rma.sram_uce_count = 5U;
  if (evaluate_gpu_gate(&rma, &busbw) != GATE_HARDWARE_RMA) {
    fprintf(stderr, "Expected SRAM UCE > 4 RMA\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "keyset-cursor-lsm-amplification": C23KataTemplate(
        header_h="""#pragma once

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

struct event_key {
  uint64_t created_at_ms;
  uint64_t event_id;
};

[[nodiscard]] size_t keyset_seek_desc_index(
    const struct event_key* rows_desc, size_t count,
    struct event_key cursor);

[[nodiscard]] bool lsm_needs_background_compaction(
    uint64_t live_bytes, uint64_t tombstone_bytes, uint32_t sstable_fanout);

#ifdef __cplusplus
}
#endif
""",
        stub_c="""#include "kata.h"

size_t keyset_seek_desc_index(
    const struct event_key* rows_desc, size_t count,
    struct event_key cursor) {
  (void)rows_desc;
  (void)cursor;
  return count;
}

bool lsm_needs_background_compaction(
    uint64_t live_bytes, uint64_t tombstone_bytes, uint32_t sstable_fanout) {
  (void)live_bytes;
  (void)tombstone_bytes;
  (void)sstable_fanout;
  return false;
}
""",
        reference_c="""#include "kata.h"

static inline bool key_ge(struct event_key a, struct event_key b) {
  if (a.created_at_ms != b.created_at_ms) {
    return a.created_at_ms > b.created_at_ms;
  }
  return a.event_id >= b.event_id;
}

size_t keyset_seek_desc_index(
    const struct event_key* rows_desc, size_t count,
    struct event_key cursor) {
  if (rows_desc == nullptr) {
    return 0U;
  }
  size_t lo = 0U;
  size_t hi = count;
  while (lo < hi) {
    const size_t mid = lo + ((hi - lo) / 2U);
    if (key_ge(rows_desc[mid], cursor)) {
      lo = mid + 1U;
    } else {
      hi = mid;
    }
  }
  return lo;
}

bool lsm_needs_background_compaction(
    uint64_t live_bytes, uint64_t tombstone_bytes, uint32_t sstable_fanout) {
  const uint64_t total = live_bytes + tombstone_bytes;
  if (total == 0ULL) {
    return false;
  }
  return ((tombstone_bytes * 5ULL) >= total) || (sstable_fanout >= 15U);
}
""",
        test_c="""#include "kata.h"
#include <stdio.h>

int main(void) {
  const struct event_key rows[4] = {
      {3000ULL, 9ULL},
      {2000ULL, 8ULL},
      {2000ULL, 4ULL},
      {1000ULL, 1ULL},
  };
  const struct event_key cursor = {2000ULL, 8ULL};
  if (keyset_seek_desc_index(rows, 4U, cursor) != 2U) {
    fprintf(stderr, "Expected seek index 2 strictly older than (2000, 8)\\n");
    return 1;
  }
  if (!lsm_needs_background_compaction(700ULL, 300ULL, 8U)) {
    fprintf(stderr, "Expected 30%% tombstone ratio to schedule compaction\\n");
    return 1;
  }
  return 0;
}
""",
    ),
}


CPP23_KATA_TEMPLATES: dict[str, Cpp23KataTemplate] = {
    "fencing-token-cas-lease": Cpp23KataTemplate(
        header_hpp="""#pragma once

#include <cstdint>
#include <expected>

namespace nebius::kata {

enum class FenceError : uint8_t {
  kInvalidArg,
  kLeaseConflict,
  kStaleFencingToken,
  kAllocatedWorkloadGuard,
};

enum class NodeState : uint8_t {
  kBurnIn,
  kAllocated,
};

class FencedNodeController {
 public:
  [[nodiscard]] std::expected<uint64_t, FenceError> AcquireLease(
      uint32_t worker_id, uint64_t now_ms, uint64_t ttl_ms) noexcept;

  [[nodiscard]] std::expected<void, FenceError> ExecutePowerReset(
      uint64_t token, NodeState state, bool force_allocated_drain = false) noexcept;

 private:
  uint32_t holder_id_{0};
  uint64_t fencing_token_{0};
  uint64_t expires_at_ms_{0};
  uint64_t proxy_high_water_{0};
};

}  // namespace nebius::kata
""",
        stub_cpp="""#include "kata.hpp"

namespace nebius::kata {

std::expected<uint64_t, FenceError> FencedNodeController::AcquireLease(
    uint32_t worker_id, uint64_t now_ms, uint64_t ttl_ms) noexcept {
  (void)worker_id;
  (void)now_ms;
  (void)ttl_ms;
  (void)holder_id_;
  (void)fencing_token_;
  (void)expires_at_ms_;
  return std::unexpected(FenceError::kLeaseConflict);
}

std::expected<void, FenceError> FencedNodeController::ExecutePowerReset(
    uint64_t token, NodeState state, bool force_allocated_drain) noexcept {
  (void)token;
  (void)state;
  (void)force_allocated_drain;
  (void)proxy_high_water_;
  return std::unexpected(FenceError::kStaleFencingToken);
}

}  // namespace nebius::kata
""",
        reference_cpp="""#include "kata.hpp"

namespace nebius::kata {

std::expected<uint64_t, FenceError> FencedNodeController::AcquireLease(
    uint32_t worker_id, uint64_t now_ms, uint64_t ttl_ms) noexcept {
  if (worker_id == 0U || ttl_ms == 0U) {
    return std::unexpected(FenceError::kInvalidArg);
  }
  if (holder_id_ != 0U && now_ms < expires_at_ms_ && holder_id_ != worker_id) {
    return std::unexpected(FenceError::kLeaseConflict);
  }
  holder_id_ = worker_id;
  fencing_token_ += 1U;
  expires_at_ms_ = now_ms + ttl_ms;
  return fencing_token_;
}

std::expected<void, FenceError> FencedNodeController::ExecutePowerReset(
    uint64_t token, NodeState state, bool force_allocated_drain) noexcept {
  if (token == 0U || token < proxy_high_water_) {
    return std::unexpected(FenceError::kStaleFencingToken);
  }
  proxy_high_water_ = token;
  if (state == NodeState::kAllocated && !force_allocated_drain) {
    return std::unexpected(FenceError::kAllocatedWorkloadGuard);
  }
  return {};
}

}  // namespace nebius::kata
""",
        test_cpp="""#include "kata.hpp"
#include <cstdio>

int main() {
  nebius::kata::FencedNodeController ctrl;
  const auto tok_a = ctrl.AcquireLease(1U, 1000U, 5000U);
  if (!tok_a || *tok_a != 1U) {
    std::fprintf(stderr, "Expected token 1\\n");
    return 1;
  }
  const auto conflict = ctrl.AcquireLease(2U, 2000U, 5000U);
  if (conflict || conflict.error() != nebius::kata::FenceError::kLeaseConflict) {
    std::fprintf(stderr, "Expected lease conflict\\n");
    return 1;
  }
  const auto tok_b = ctrl.AcquireLease(2U, 6000U, 5000U);
  if (!tok_b || *tok_b != 2U) {
    std::fprintf(stderr, "Expected token 2 after expiry\\n");
    return 1;
  }
  if (!ctrl.ExecutePowerReset(*tok_b, nebius::kata::NodeState::kBurnIn)) {
    std::fprintf(stderr, "Expected token 2 reset acceptance\\n");
    return 1;
  }
  const auto stale = ctrl.ExecutePowerReset(*tok_a, nebius::kata::NodeState::kBurnIn);
  if (stale || stale.error() != nebius::kata::FenceError::kStaleFencingToken) {
    std::fprintf(stderr, "Expected zombie token 1 rejection\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "resilient-redfish-etag-client": Cpp23KataTemplate(
        header_hpp="""#pragma once

#include <cstdint>
#include <expected>
#include <span>

namespace nebius::kata {

enum class RedfishError : uint8_t {
  kSlotExhausted,
  kPreconditionFailed412,
  kTaskFailed,
};

enum class TaskState : uint8_t {
  kRunning,
  kCompleted,
  kException,
};

struct BmcState {
  uint64_t current_etag{1};
  uint32_t active_sessions{0};
  uint32_t max_sessions{8};
  uint32_t boot_target{0};
};

[[nodiscard]] std::expected<uint64_t, RedfishError> PatchBootOverride(
    BmcState& bmc, uint64_t expected_etag, uint32_t boot_target,
    std::span<const TaskState> polls) noexcept;

}  // namespace nebius::kata
""",
        stub_cpp="""#include "kata.hpp"

namespace nebius::kata {

std::expected<uint64_t, RedfishError> PatchBootOverride(
    BmcState& bmc, uint64_t expected_etag, uint32_t boot_target,
    std::span<const TaskState> polls) noexcept {
  (void)bmc;
  (void)expected_etag;
  (void)boot_target;
  (void)polls;
  return std::unexpected(RedfishError::kTaskFailed);
}

}  // namespace nebius::kata
""",
        reference_cpp="""#include "kata.hpp"

namespace nebius::kata {

namespace {
class SessionGuard {
 public:
  explicit SessionGuard(BmcState& bmc) noexcept : bmc_(bmc) {
    bmc_.active_sessions += 1U;
  }
  ~SessionGuard() { bmc_.active_sessions -= 1U; }
  SessionGuard(const SessionGuard&) = delete;
  SessionGuard& operator=(const SessionGuard&) = delete;

 private:
  BmcState& bmc_;
};
}  // namespace

std::expected<uint64_t, RedfishError> PatchBootOverride(
    BmcState& bmc, uint64_t expected_etag, uint32_t boot_target,
    std::span<const TaskState> polls) noexcept {
  if (bmc.active_sessions >= bmc.max_sessions) {
    return std::unexpected(RedfishError::kSlotExhausted);
  }
  SessionGuard guard(bmc);
  if (bmc.current_etag != expected_etag) {
    return std::unexpected(RedfishError::kPreconditionFailed412);
  }
  if (!polls.empty()) {
    bool completed = false;
    for (const TaskState st : polls) {
      if (st == TaskState::kCompleted) {
        completed = true;
        break;
      }
      if (st == TaskState::kException) {
        return std::unexpected(RedfishError::kTaskFailed);
      }
    }
    if (!completed) {
      return std::unexpected(RedfishError::kTaskFailed);
    }
  }
  bmc.boot_target = boot_target;
  bmc.current_etag += 1U;
  return bmc.current_etag;
}

}  // namespace nebius::kata
""",
        test_cpp="""#include "kata.hpp"
#include <array>
#include <cstdio>

int main() {
  nebius::kata::BmcState bmc{.current_etag = 5U, .active_sessions = 0U, .max_sessions = 2U};
  constexpr std::array<nebius::kata::TaskState, 2> kPolls{
      nebius::kata::TaskState::kRunning,
      nebius::kata::TaskState::kCompleted,
  };
  const auto mismatch = nebius::kata::PatchBootOverride(bmc, 99U, 1U, kPolls);
  if (mismatch || bmc.active_sessions != 0U) {
    std::fprintf(stderr, "Expected 412 and RAII session slot release\\n");
    return 1;
  }
  const auto ok = nebius::kata::PatchBootOverride(bmc, 5U, 3U, kPolls);
  if (!ok || *ok != 6U || bmc.active_sessions != 0U) {
    std::fprintf(stderr, "Expected ETag 6 and zero leaked sessions\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "bmc-ping-pong-credential-rotator": Cpp23KataTemplate(
        header_hpp="""#pragma once

#include <array>
#include <cstdint>
#include <expected>

namespace nebius::kata {

enum class RotateError : uint8_t {
  kInvalidSecret,
  kActiveDesync,
  kVerifyFailed,
  kVaultCommitFailed,
};

class PingPongRotator {
 public:
  explicit PingPongRotator(uint64_t seed_secret) noexcept
      : flash_{seed_secret, seed_secret}, vault_{seed_secret, seed_secret} {}

  [[nodiscard]] std::expected<uint8_t, RotateError> RotateOnce(
      uint64_t next_secret, bool fail_verify = false,
      bool fail_vault_commit = false) noexcept;

  [[nodiscard]] uint8_t ActiveSlot() const noexcept { return active_; }
  [[nodiscard]] bool ActiveCanLogin() const noexcept {
    return flash_[active_] == vault_[active_];
  }

 private:
  std::array<uint64_t, 2> flash_;
  std::array<uint64_t, 2> vault_;
  uint8_t active_{0};
};

}  // namespace nebius::kata
""",
        stub_cpp="""#include "kata.hpp"

namespace nebius::kata {

std::expected<uint8_t, RotateError> PingPongRotator::RotateOnce(
    uint64_t next_secret, bool fail_verify, bool fail_vault_commit) noexcept {
  (void)next_secret;
  (void)fail_verify;
  (void)fail_vault_commit;
  return std::unexpected(RotateError::kVaultCommitFailed);
}

}  // namespace nebius::kata
""",
        reference_cpp="""#include "kata.hpp"

namespace nebius::kata {

std::expected<uint8_t, RotateError> PingPongRotator::RotateOnce(
    uint64_t next_secret, bool fail_verify, bool fail_vault_commit) noexcept {
  if (next_secret == 0U) {
    return std::unexpected(RotateError::kInvalidSecret);
  }
  if (!ActiveCanLogin()) {
    return std::unexpected(RotateError::kActiveDesync);
  }
  const uint8_t standby = (active_ == 0U) ? 1U : 0U;
  flash_[standby] = next_secret;
  if (fail_verify || flash_[standby] != next_secret) {
    return std::unexpected(RotateError::kVerifyFailed);
  }
  if (fail_vault_commit) {
    return std::unexpected(RotateError::kVaultCommitFailed);
  }
  vault_[standby] = next_secret;
  active_ = standby;
  return active_;
}

}  // namespace nebius::kata
""",
        test_cpp="""#include "kata.hpp"
#include <cstdio>

int main() {
  nebius::kata::PingPongRotator rot(100U);
  const auto r1 = rot.RotateOnce(200U);
  if (!r1 || *r1 != 1U || !rot.ActiveCanLogin()) {
    std::fprintf(stderr, "Expected slot 1 promotion\\n");
    return 1;
  }
  const auto dropped = rot.RotateOnce(300U, false, true);
  if (dropped || rot.ActiveSlot() != 1U || !rot.ActiveCanLogin()) {
    std::fprintf(stderr, "Expected zero-lockout retention of slot 1\\n");
    return 1;
  }
  const auto r3 = rot.RotateOnce(400U);
  if (!r3 || *r3 != 0U || !rot.ActiveCanLogin()) {
    std::fprintf(stderr, "Expected clean retry promotion to slot 0\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "dhcp-opt82-opt93-boot-resolver": Cpp23KataTemplate(
        header_hpp="""#pragma once

#include <cstdint>
#include <expected>
#include <string_view>

namespace nebius::kata {

enum class BootError : uint8_t {
  kUnsupportedArch,
};

struct BootResponse {
  std::string_view boot_file;
  uint8_t opt176_no_pxedhcp;
};

[[nodiscard]] std::expected<BootResponse, BootError> ResolveBootTarget(
    uint16_t opt93_arch, std::string_view opt77_user_class) noexcept;

}  // namespace nebius::kata
""",
        stub_cpp="""#include "kata.hpp"

namespace nebius::kata {

std::expected<BootResponse, BootError> ResolveBootTarget(
    uint16_t opt93_arch, std::string_view opt77_user_class) noexcept {
  (void)opt93_arch;
  (void)opt77_user_class;
  return std::unexpected(BootError::kUnsupportedArch);
}

}  // namespace nebius::kata
""",
        reference_cpp="""#include "kata.hpp"

namespace nebius::kata {

std::expected<BootResponse, BootError> ResolveBootTarget(
    uint16_t opt93_arch, std::string_view opt77_user_class) noexcept {
  if (opt77_user_class == "iPXE" || opt93_arch == 0x0010U) {
    return BootResponse{"http://boot.dc1.infra.internal/v1/boot.ipxe", 1U};
  }
  switch (opt93_arch) {
    case 0x0000U:
      return BootResponse{"undionly.kpxe", 1U};
    case 0x0007U:
    case 0x0009U:
      return BootResponse{"ipxe-x86_64.efi", 1U};
    case 0x000BU:
      return BootResponse{"arm64-efi/ipxe.efi", 1U};
    default:
      return std::unexpected(BootError::kUnsupportedArch);
  }
}

}  // namespace nebius::kata
""",
        test_cpp="""#include "kata.hpp"
#include <cstdio>

int main() {
  const auto arm_rom = nebius::kata::ResolveBootTarget(0x000BU, "");
  if (!arm_rom || arm_rom->boot_file != "arm64-efi/ipxe.efi") {
    std::fprintf(stderr, "Expected ARM64 UEFI stage 1\\n");
    return 1;
  }
  const auto ipxe_loop = nebius::kata::ResolveBootTarget(0x000BU, "iPXE");
  if (!ipxe_loop || ipxe_loop->boot_file != "http://boot.dc1.infra.internal/v1/boot.ipxe") {
    std::fprintf(stderr, "Expected Option 77 HTTP script\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "nccl-busbw-dcgm-health-gate": Cpp23KataTemplate(
        header_hpp="""#pragma once

#include <cstdint>
#include <expected>

namespace nebius::kata {

enum class GateVerdict : uint8_t {
  kHealthy,
  kSuspiciousNodeProblem,
  kHardwareRma,
};

struct TelemetrySample {
  double algbw_gbps;
  uint32_t num_ranks;
  bool is_all_reduce;
  double fabric_line_rate_gbps;
  uint32_t lnk_cap_width;
  uint32_t lnk_sta_width;
  uint32_t sram_uce_count;
  uint32_t xid79_count;
  bool remapped_rows_failure;
};

[[nodiscard]] std::expected<GateVerdict, int> EvaluateNodeGate(
    const TelemetrySample& sample, double& busbw_out) noexcept;

}  // namespace nebius::kata
""",
        stub_cpp="""#include "kata.hpp"

namespace nebius::kata {

std::expected<GateVerdict, int> EvaluateNodeGate(
    const TelemetrySample& sample, double& busbw_out) noexcept {
  (void)sample;
  busbw_out = 0.0;
  return std::unexpected(-1);
}

}  // namespace nebius::kata
""",
        reference_cpp="""#include "kata.hpp"

namespace nebius::kata {

std::expected<GateVerdict, int> EvaluateNodeGate(
    const TelemetrySample& sample, double& busbw_out) noexcept {
  if (sample.num_ranks < 2U) {
    return std::unexpected(-1);
  }
  const double n = static_cast<double>(sample.num_ranks);
  const double factor = sample.is_all_reduce ? ((2.0 * (n - 1.0)) / n) : ((n - 1.0) / n);
  busbw_out = sample.algbw_gbps * factor;

  if (sample.remapped_rows_failure || sample.sram_uce_count > 4U ||
      sample.xid79_count >= 2U) {
    return GateVerdict::kHardwareRma;
  }
  if (busbw_out < (sample.fabric_line_rate_gbps * 0.92) ||
      sample.lnk_sta_width < sample.lnk_cap_width || sample.xid79_count == 1U) {
    return GateVerdict::kSuspiciousNodeProblem;
  }
  return GateVerdict::kHealthy;
}

}  // namespace nebius::kata
""",
        test_cpp="""#include "kata.hpp"
#include <cmath>
#include <cstdio>

int main() {
  double busbw = 0.0;
  nebius::kata::TelemetrySample s{
      .algbw_gbps = 215.0,
      .num_ranks = 8U,
      .is_all_reduce = true,
      .fabric_line_rate_gbps = 400.0,
      .lnk_cap_width = 16U,
      .lnk_sta_width = 16U,
      .sram_uce_count = 0U,
      .xid79_count = 0U,
      .remapped_rows_failure = false,
  };
  const auto ok = nebius::kata::EvaluateNodeGate(s, busbw);
  if (!ok || *ok != nebius::kata::GateVerdict::kHealthy ||
      std::fabs(busbw - 376.25) > 1e-6) {
    std::fprintf(stderr, "Expected kHealthy on 400G\\n");
    return 1;
  }
  s.fabric_line_rate_gbps = 800.0;
  const auto susp = nebius::kata::EvaluateNodeGate(s, busbw);
  if (!susp || *susp != nebius::kata::GateVerdict::kSuspiciousNodeProblem) {
    std::fprintf(stderr, "Expected kSuspiciousNodeProblem on degraded 800G\\n");
    return 1;
  }
  return 0;
}
""",
    ),
    "keyset-cursor-lsm-amplification": Cpp23KataTemplate(
        header_hpp="""#pragma once

#include <cstddef>
#include <cstdint>
#include <span>

namespace nebius::kata {

struct EventRow {
  uint64_t created_at_ms;
  uint64_t event_id;
};

[[nodiscard]] size_t SeekKeysetDesc(
    std::span<const EventRow> rows_desc, EventRow cursor) noexcept;

[[nodiscard]] bool ShouldScheduleBackgroundCompaction(
    uint64_t live_bytes, uint64_t tombstone_bytes, uint32_t sstable_fanout) noexcept;

}  // namespace nebius::kata
""",
        stub_cpp="""#include "kata.hpp"

namespace nebius::kata {

size_t SeekKeysetDesc(
    std::span<const EventRow> rows_desc, EventRow cursor) noexcept {
  (void)cursor;
  return rows_desc.size();
}

bool ShouldScheduleBackgroundCompaction(
    uint64_t live_bytes, uint64_t tombstone_bytes, uint32_t sstable_fanout) noexcept {
  (void)live_bytes;
  (void)tombstone_bytes;
  (void)sstable_fanout;
  return false;
}

}  // namespace nebius::kata
""",
        reference_cpp="""#include "kata.hpp"

namespace nebius::kata {

size_t SeekKeysetDesc(
    std::span<const EventRow> rows_desc, EventRow cursor) noexcept {
  size_t lo = 0uz;
  size_t hi = rows_desc.size();
  while (lo < hi) {
    const size_t mid = lo + ((hi - lo) / 2uz);
    const EventRow r = rows_desc[mid];
    const bool ge = (r.created_at_ms > cursor.created_at_ms) ||
                    (r.created_at_ms == cursor.created_at_ms &&
                     r.event_id >= cursor.event_id);
    if (ge) {
      lo = mid + 1uz;
    } else {
      hi = mid;
    }
  }
  return lo;
}

bool ShouldScheduleBackgroundCompaction(
    uint64_t live_bytes, uint64_t tombstone_bytes, uint32_t sstable_fanout) noexcept {
  const uint64_t total = live_bytes + tombstone_bytes;
  if (total == 0U) {
    return false;
  }
  return ((tombstone_bytes * 5U) >= total) || (sstable_fanout >= 15U);
}

}  // namespace nebius::kata
""",
        test_cpp="""#include "kata.hpp"
#include <array>
#include <cstdio>

int main() {
  constexpr std::array<nebius::kata::EventRow, 4> kRows{{
      {3000U, 9U},
      {2000U, 8U},
      {2000U, 4U},
      {1000U, 1U},
  }};
  if (nebius::kata::SeekKeysetDesc(kRows, {2000U, 8U}) != 2uz) {
    std::fprintf(stderr, "Expected seek index 2\\n");
    return 1;
  }
  if (!nebius::kata::ShouldScheduleBackgroundCompaction(700U, 300U, 8U)) {
    std::fprintf(stderr, "Expected background compaction trigger\\n");
    return 1;
  }
  return 0;
}
""",
    ),
}


GO_KATA_TEMPLATES: dict[str, GoKataTemplate] = {
    "fencing-token-cas-lease": GoKataTemplate(
        stub_go="""package kata

import (
	"context"
	"errors"
)

var (
	ErrLeaseConflict  = errors.New("active lease held by another worker")
	ErrStaleToken     = errors.New("stale fencing token rejected by OOB proxy")
	ErrAllocatedGuard = errors.New("destructive reset blocked on ALLOCATED node")
)

// FencedControlPlane coordinates monotonic CAS leases and OOB power fencing.
type FencedControlPlane struct{}

// NewFencedControlPlane returns an initialized FencedControlPlane.
func NewFencedControlPlane() *FencedControlPlane {
	return &FencedControlPlane{}
}

// AcquireLease acquires or renews a server lease and returns a monotonic fencing token.
func (cp *FencedControlPlane) AcquireLease(
	ctx context.Context,
	serverID string,
	workerID string,
	nowMS int64,
	ttlMS int64,
) (uint64, error) {
	if err := ctx.Err(); err != nil {
		return 0, err
	}
	_, _, _, _ = serverID, workerID, nowMS, ttlMS
	return 0, ErrLeaseConflict
}

// ExecutePowerReset enforces monotonic fencing tokens and active tenant guards.
func (cp *FencedControlPlane) ExecutePowerReset(
	ctx context.Context,
	serverID string,
	token uint64,
	state string,
	forceAllocatedDrain bool,
) error {
	if err := ctx.Err(); err != nil {
		return err
	}
	_, _, _, _ = serverID, token, state, forceAllocatedDrain
	return ErrStaleToken
}
""",
        reference_go="""package kata

import (
	"context"
	"errors"
	"sync"
)

var (
	ErrLeaseConflict  = errors.New("active lease held by another worker")
	ErrStaleToken     = errors.New("stale fencing token rejected by OOB proxy")
	ErrAllocatedGuard = errors.New("destructive reset blocked on ALLOCATED node")
)

type leaseEntry struct {
	holderID    string
	token       uint64
	expiresAtMS int64
}

// FencedControlPlane coordinates monotonic CAS leases and OOB power fencing.
type FencedControlPlane struct {
	mu        sync.Mutex
	leases    map[string]leaseEntry
	highWater map[string]uint64
}

// NewFencedControlPlane returns an initialized FencedControlPlane.
func NewFencedControlPlane() *FencedControlPlane {
	return &FencedControlPlane{
		leases:    make(map[string]leaseEntry),
		highWater: make(map[string]uint64),
	}
}

// AcquireLease acquires or renews a server lease and returns a monotonic fencing token.
func (cp *FencedControlPlane) AcquireLease(
	ctx context.Context,
	serverID string,
	workerID string,
	nowMS int64,
	ttlMS int64,
) (uint64, error) {
	if err := ctx.Err(); err != nil {
		return 0, err
	}
	cp.mu.Lock()
	defer cp.mu.Unlock()

	cur, ok := cp.leases[serverID]
	if ok && nowMS < cur.expiresAtMS && cur.holderID != workerID {
		return 0, ErrLeaseConflict
	}
	nextTok := cur.token + 1
	cp.leases[serverID] = leaseEntry{
		holderID:    workerID,
		token:       nextTok,
		expiresAtMS: nowMS + ttlMS,
	}
	return nextTok, nil
}

// ExecutePowerReset enforces monotonic fencing tokens and active tenant guards.
func (cp *FencedControlPlane) ExecutePowerReset(
	ctx context.Context,
	serverID string,
	token uint64,
	state string,
	forceAllocatedDrain bool,
) error {
	if err := ctx.Err(); err != nil {
		return err
	}
	cp.mu.Lock()
	defer cp.mu.Unlock()

	hw := cp.highWater[serverID]
	if token == 0 || token < hw {
		return ErrStaleToken
	}
	cp.highWater[serverID] = token
	if state == "ALLOCATED" && !forceAllocatedDrain {
		return ErrAllocatedGuard
	}
	return nil
}
""",
        test_go="""package kata

import (
	"errors"
	"testing"
)

func TestSplitBrainZombieWorkerRejected(t *testing.T) {
	ctx := t.Context()
	cp := NewFencedControlPlane()

	tokA, err := cp.AcquireLease(ctx, "srv-01", "worker-a", 1000, 10000)
	if err != nil || tokA != 1 {
		t.Fatalf("AcquireLease(worker-a) = (%d, %v), want (1, nil)", tokA, err)
	}
	if _, err := cp.AcquireLease(ctx, "srv-01", "worker-b", 4000, 10000); !errors.Is(err, ErrLeaseConflict) {
		t.Fatalf("AcquireLease(worker-b active) err = %v, want %v", err, ErrLeaseConflict)
	}
	tokB, err := cp.AcquireLease(ctx, "srv-01", "worker-b", 12000, 10000)
	if err != nil || tokB != 2 {
		t.Fatalf("AcquireLease(worker-b expired) = (%d, %v), want (2, nil)", tokB, err)
	}
	if err := cp.ExecutePowerReset(ctx, "srv-01", tokB, "BURN_IN", false); err != nil {
		t.Fatalf("ExecutePowerReset(tokB) = %v, want nil", err)
	}
	if err := cp.ExecutePowerReset(ctx, "srv-01", tokA, "BURN_IN", false); !errors.Is(err, ErrStaleToken) {
		t.Fatalf("ExecutePowerReset(zombie tokA) = %v, want %v", err, ErrStaleToken)
	}
	if err := cp.ExecutePowerReset(ctx, "srv-01", tokB, "ALLOCATED", false); !errors.Is(err, ErrAllocatedGuard) {
		t.Fatalf("ExecutePowerReset(ALLOCATED) = %v, want %v", err, ErrAllocatedGuard)
	}
}
""",
    ),
    "resilient-redfish-etag-client": GoKataTemplate(
        stub_go="""package kata

import (
	"context"
	"errors"
)

var (
	ErrETagMismatch   = errors.New("HTTP 412 precondition failed")
	ErrSlotsExhausted = errors.New("BMC session slots exhausted")
	ErrTaskFailed     = errors.New("redfish asynchronous task failed")
)

// SimulatedBMC models a session-limited OpenBMC Redfish endpoint.
type SimulatedBMC struct {
	CurrentETag    string
	MaxSlots       int
	ActiveSessions int
	BootTarget     string
}

// PatchBootOverride updates BootTarget under If-Match ETag and session-slot guards.
func PatchBootOverride(
	ctx context.Context,
	bmc *SimulatedBMC,
	expectedETag string,
	bootTarget string,
	taskStates []string,
) (string, error) {
	if err := ctx.Err(); err != nil {
		return "", err
	}
	_, _, _, _ = bmc, expectedETag, bootTarget, taskStates
	return "", ErrTaskFailed
}
""",
        reference_go="""package kata

import (
	"context"
	"errors"
	"fmt"
)

var (
	ErrETagMismatch   = errors.New("HTTP 412 precondition failed")
	ErrSlotsExhausted = errors.New("BMC session slots exhausted")
	ErrTaskFailed     = errors.New("redfish asynchronous task failed")
)

// SimulatedBMC models a session-limited OpenBMC Redfish endpoint.
type SimulatedBMC struct {
	CurrentETag    string
	MaxSlots       int
	ActiveSessions int
	BootTarget     string
	rev            int
}

// PatchBootOverride updates BootTarget under If-Match ETag and session-slot guards.
func PatchBootOverride(
	ctx context.Context,
	bmc *SimulatedBMC,
	expectedETag string,
	bootTarget string,
	taskStates []string,
) (string, error) {
	if err := ctx.Err(); err != nil {
		return "", err
	}
	if bmc.ActiveSessions >= bmc.MaxSlots {
		return "", ErrSlotsExhausted
	}
	bmc.ActiveSessions++
	defer func() {
		bmc.ActiveSessions--
	}()

	if bmc.CurrentETag != expectedETag {
		return "", ErrETagMismatch
	}
	if len(taskStates) > 0 {
		completed := false
		for _, state := range taskStates {
			if err := ctx.Err(); err != nil {
				return "", err
			}
			if state == "Completed" || state == "Finished" {
				completed = true
				break
			}
			if state == "Exception" || state == "Killed" {
				return "", ErrTaskFailed
			}
		}
		if !completed {
			return "", ErrTaskFailed
		}
	}
	bmc.rev++
	bmc.BootTarget = bootTarget
	bmc.CurrentETag = fmt.Sprintf(`W/"rev-%d"`, bmc.rev+1)
	return bmc.CurrentETag, nil
}
""",
        test_go="""package kata

import (
	"errors"
	"testing"
)

func TestPatchBootOverrideSessionTeardown(t *testing.T) {
	ctx := t.Context()
	bmc := &SimulatedBMC{CurrentETag: `W/"rev-1"`, MaxSlots: 2}

	if _, err := PatchBootOverride(ctx, bmc, `W/"stale"`, "UefiHttp", nil); !errors.Is(err, ErrETagMismatch) {
		t.Fatalf("PatchBootOverride(stale ETag) err = %v, want %v", err, ErrETagMismatch)
	}
	if bmc.ActiveSessions != 0 {
		t.Fatalf("bmc.ActiveSessions = %d after 412, want 0", bmc.ActiveSessions)
	}
	etag, err := PatchBootOverride(ctx, bmc, `W/"rev-1"`, "UefiHttp", []string{"Running", "Completed"})
	if err != nil || etag == "" || bmc.ActiveSessions != 0 {
		t.Fatalf(
			"PatchBootOverride(valid) = (%q, %v), sessions=%d; want non-empty ETag, nil, sessions=0",
			etag,
			err,
			bmc.ActiveSessions,
		)
	}
}
""",
    ),
    "bmc-ping-pong-credential-rotator": GoKataTemplate(
        stub_go="""package kata

import "errors"

// ErrVaultCommitFailed reports an aborted control-plane secret store write.
var ErrVaultCommitFailed = errors.New("secret store commit failed")

// PingPongRotator manages dual-slot Admin_A / Admin_B BMC credentials.
type PingPongRotator struct {
	FlashSecrets map[string]string
	VaultSecrets map[string]string
	ActiveSlot   string
}

// NewPingPongRotator initializes both BMC flash and vault slots with seed.
func NewPingPongRotator(seed string) *PingPongRotator {
	return &PingPongRotator{
		FlashSecrets: map[string]string{"Admin_A": seed, "Admin_B": seed},
		VaultSecrets: map[string]string{"Admin_A": seed, "Admin_B": seed},
		ActiveSlot:   "Admin_A",
	}
}

// RotateOnce rotates the standby BMC slot and promotes it only after vault commit.
func (r *PingPongRotator) RotateOnce(nextSecret string, failVaultCommit bool) (string, error) {
	_, _ = nextSecret, failVaultCommit
	return r.ActiveSlot, ErrVaultCommitFailed
}
""",
        reference_go="""package kata

import "errors"

var (
	// ErrVaultCommitFailed reports an aborted control-plane secret store write.
	ErrVaultCommitFailed = errors.New("secret store commit failed")
	// ErrActiveDesync reports a mismatch between active flash and vault secrets.
	ErrActiveDesync = errors.New("active slot out of sync")
)

// PingPongRotator manages dual-slot Admin_A / Admin_B BMC credentials.
type PingPongRotator struct {
	FlashSecrets map[string]string
	VaultSecrets map[string]string
	ActiveSlot   string
}

// NewPingPongRotator initializes both BMC flash and vault slots with seed.
func NewPingPongRotator(seed string) *PingPongRotator {
	return &PingPongRotator{
		FlashSecrets: map[string]string{"Admin_A": seed, "Admin_B": seed},
		VaultSecrets: map[string]string{"Admin_A": seed, "Admin_B": seed},
		ActiveSlot:   "Admin_A",
	}
}

// RotateOnce rotates the standby BMC slot and promotes it only after vault commit.
func (r *PingPongRotator) RotateOnce(nextSecret string, failVaultCommit bool) (string, error) {
	if r.FlashSecrets[r.ActiveSlot] != r.VaultSecrets[r.ActiveSlot] {
		return r.ActiveSlot, ErrActiveDesync
	}
	standby := "Admin_B"
	if r.ActiveSlot == "Admin_B" {
		standby = "Admin_A"
	}
	r.FlashSecrets[standby] = nextSecret
	if failVaultCommit {
		return r.ActiveSlot, ErrVaultCommitFailed
	}
	r.VaultSecrets[standby] = nextSecret
	r.ActiveSlot = standby
	return r.ActiveSlot, nil
}
""",
        test_go="""package kata

import "testing"

func TestPingPongMidFlightFailureSafety(t *testing.T) {
	rot := NewPingPongRotator("seed-1")
	slot, err := rot.RotateOnce("sec-2", false)
	if err != nil || slot != "Admin_B" {
		t.Fatalf(`RotateOnce(sec-2) = (%q, %v), want ("Admin_B", nil)`, slot, err)
	}
	_, err = rot.RotateOnce("sec-3-lost", true)
	if err == nil || rot.ActiveSlot != "Admin_B" {
		t.Fatalf(`RotateOnce(failVaultCommit) ActiveSlot = %q, err = %v; want "Admin_B", non-nil err`, rot.ActiveSlot, err)
	}
	if rot.FlashSecrets[rot.ActiveSlot] != rot.VaultSecrets[rot.ActiveSlot] {
		t.Fatalf(
			"active slot flash=%q != vault=%q",
			rot.FlashSecrets[rot.ActiveSlot],
			rot.VaultSecrets[rot.ActiveSlot],
		)
	}
}
""",
    ),
    "dhcp-opt82-opt93-boot-resolver": GoKataTemplate(
        stub_go="""package kata

import "errors"

var (
	// ErrUnknownPort indicates an unmapped ToR Option 82 relay circuit.
	ErrUnknownPort = errors.New("unregistered ToR relay port")
	// ErrUnknownArch indicates an unsupported RFC 4578 Option 93 architecture code.
	ErrUnknownArch = errors.New("unsupported RFC 4578 Option 93 code")
)

// BootDirective describes the resolved PXE/iPXE boot filename and DHCP options.
type BootDirective struct {
	RackID          string
	BootFilename    string
	NoPXEDHCPOpt176 uint8
}

// ResolveNetworkBoot resolves rack location and breaks iPXE chainload loops via Option 77.
func ResolveNetworkBoot(
	portToRack map[string]string,
	portKey string,
	opt93Arch uint16,
	opt77UserClass string,
) (BootDirective, error) {
	_, _, _, _ = portToRack, portKey, opt93Arch, opt77UserClass
	return BootDirective{}, ErrUnknownArch
}
""",
        reference_go="""package kata

import (
	"errors"
	"fmt"
)

var (
	// ErrUnknownPort indicates an unmapped ToR Option 82 relay circuit.
	ErrUnknownPort = errors.New("unregistered ToR relay port")
	// ErrUnknownArch indicates an unsupported RFC 4578 Option 93 architecture code.
	ErrUnknownArch = errors.New("unsupported RFC 4578 Option 93 code")
)

// BootDirective describes the resolved PXE/iPXE boot filename and DHCP options.
type BootDirective struct {
	RackID          string
	BootFilename    string
	NoPXEDHCPOpt176 uint8
}

// ResolveNetworkBoot resolves rack location and breaks iPXE chainload loops via Option 77.
func ResolveNetworkBoot(
	portToRack map[string]string,
	portKey string,
	opt93Arch uint16,
	opt77UserClass string,
) (BootDirective, error) {
	rack, ok := portToRack[portKey]
	if !ok {
		return BootDirective{}, ErrUnknownPort
	}
	if opt77UserClass == "iPXE" || opt93Arch == 0x0010 {
		return BootDirective{
			RackID:          rack,
			BootFilename:    fmt.Sprintf("http://boot.dc1.infra.internal/v1/boot.ipxe?rack=%s", rack),
			NoPXEDHCPOpt176: 1,
		}, nil
	}
	switch opt93Arch {
	case 0x0000:
		return BootDirective{RackID: rack, BootFilename: "undionly.kpxe", NoPXEDHCPOpt176: 1}, nil
	case 0x0007, 0x0009:
		return BootDirective{RackID: rack, BootFilename: "ipxe-x86_64.efi", NoPXEDHCPOpt176: 1}, nil
	case 0x000B:
		return BootDirective{RackID: rack, BootFilename: "arm64-efi/ipxe.efi", NoPXEDHCPOpt176: 1}, nil
	default:
		return BootDirective{}, ErrUnknownArch
	}
}
""",
        test_go="""package kata

import (
	"strings"
	"testing"
)

func TestResolveNetworkBootLoopBreaker(t *testing.T) {
	topo := map[string]string{"tor1:eth4": "rack-gb200-01"}
	d1, err := ResolveNetworkBoot(topo, "tor1:eth4", 0x000B, "")
	if err != nil || d1.BootFilename != "arm64-efi/ipxe.efi" || d1.NoPXEDHCPOpt176 != 1 {
		t.Fatalf("ResolveNetworkBoot(stage1) = (%+v, %v), want arm64-efi/ipxe.efi with opt176=1", d1, err)
	}
	d2, err := ResolveNetworkBoot(topo, "tor1:eth4", 0x000B, "iPXE")
	if err != nil || !strings.HasPrefix(d2.BootFilename, "http://") {
		t.Fatalf("ResolveNetworkBoot(iPXE) = (%+v, %v), want http:// boot script", d2, err)
	}
}
""",
    ),
    "nccl-busbw-dcgm-health-gate": GoKataTemplate(
        stub_go="""package kata

// NodeSample captures collective NCCL telemetry and DCGM/PCIe hardware counters.
type NodeSample struct {
	AlgBWGBps          float64
	NumRanks           int
	IsAllReduce        bool
	FabricLineRateGBps float64
	LnkCapWidth        int
	LnkStaWidth        int
	SRAMUCECount       int
	Xid79Count         int
	RemapFailure       bool
}

// EvaluateHealthGate computes NCCL bus bandwidth and returns the Soperator health verdict.
func EvaluateHealthGate(s NodeSample) (float64, string) {
	_ = s
	return 0, "UNKNOWN"
}
""",
        reference_go="""package kata

// NodeSample captures collective NCCL telemetry and DCGM/PCIe hardware counters.
type NodeSample struct {
	AlgBWGBps          float64
	NumRanks           int
	IsAllReduce        bool
	FabricLineRateGBps float64
	LnkCapWidth        int
	LnkStaWidth        int
	SRAMUCECount       int
	Xid79Count         int
	RemapFailure       bool
}

// EvaluateHealthGate computes NCCL bus bandwidth and returns the Soperator health verdict.
func EvaluateHealthGate(s NodeSample) (float64, string) {
	n := float64(s.NumRanks)
	factor := (n - 1.0) / n
	if s.IsAllReduce {
		factor = (2.0 * (n - 1.0)) / n
	}
	busbw := s.AlgBWGBps * factor
	if s.RemapFailure || s.SRAMUCECount > 4 || s.Xid79Count >= 2 {
		return busbw, "[hardware_problem]"
	}
	if busbw < s.FabricLineRateGBps*0.92 || s.LnkStaWidth < s.LnkCapWidth || s.Xid79Count == 1 {
		return busbw, "[node_problem]"
	}
	return busbw, "HEALTHY"
}
""",
        test_go="""package kata

import "testing"

func TestEvaluateHealthGate400Gvs800G(t *testing.T) {
	s := NodeSample{
		AlgBWGBps:          215.0,
		NumRanks:           8,
		IsAllReduce:        true,
		FabricLineRateGBps: 400.0,
		LnkCapWidth:        16,
		LnkStaWidth:        16,
	}
	bw, status := EvaluateHealthGate(s)
	if status != "HEALTHY" || bw != 376.25 {
		t.Fatalf(`EvaluateHealthGate(400G) = (%v, %q), want (376.25, "HEALTHY")`, bw, status)
	}
	s.FabricLineRateGBps = 800.0
	if _, status800 := EvaluateHealthGate(s); status800 != "[node_problem]" {
		t.Fatalf(`EvaluateHealthGate(800G) status = %q, want "[node_problem]"`, status800)
	}
}
""",
    ),
    "keyset-cursor-lsm-amplification": GoKataTemplate(
        stub_go="""package kata

// EventRow represents an audit log record ordered descending by (CreatedAtMS, EventID).
type EventRow struct {
	CreatedAtMS int64
	EventID     string
}

// PaginateKeysetDesc returns up to limit rows strictly older than cursor in O(log N + limit).
func PaginateKeysetDesc(rows []EventRow, limit int, cursor *EventRow) []EventRow {
	_, _, _ = rows, limit, cursor
	return nil
}

// NeedsBackgroundCompaction reports whether tombstone bloat or SSTable fanout requires compaction.
func NeedsBackgroundCompaction(liveBytes uint64, tombstoneBytes uint64, sstableFanout int) bool {
	_, _, _ = liveBytes, tombstoneBytes, sstableFanout
	return false
}
""",
        reference_go="""package kata

// EventRow represents an audit log record ordered descending by (CreatedAtMS, EventID).
type EventRow struct {
	CreatedAtMS int64
	EventID     string
}

// PaginateKeysetDesc returns up to limit rows strictly older than cursor in O(log N + limit).
func PaginateKeysetDesc(rows []EventRow, limit int, cursor *EventRow) []EventRow {
	start := 0
	if cursor != nil {
		lo, hi := 0, len(rows)
		for lo < hi {
			mid := lo + (hi-lo)/2
			r := rows[mid]
			ge := r.CreatedAtMS > cursor.CreatedAtMS ||
				(r.CreatedAtMS == cursor.CreatedAtMS && r.EventID >= cursor.EventID)
			if ge {
				lo = mid + 1
			} else {
				hi = mid
			}
		}
		start = lo
	}
	if start >= len(rows) {
		return nil
	}
	end := min(start+limit, len(rows))
	// Three-index slice prevents caller append() from mutating backing array.
	return rows[start:end:end]
}

// NeedsBackgroundCompaction reports whether tombstone bloat or SSTable fanout requires compaction.
func NeedsBackgroundCompaction(liveBytes uint64, tombstoneBytes uint64, sstableFanout int) bool {
	total := liveBytes + tombstoneBytes
	if total == 0 {
		return false
	}
	return tombstoneBytes*5 >= total || sstableFanout >= 15
}
""",
        test_go="""package kata

import "testing"

func TestPaginateKeysetDescAndLSMCompaction(t *testing.T) {
	rows := []EventRow{
		{CreatedAtMS: 3000, EventID: "ev-9"},
		{CreatedAtMS: 2000, EventID: "ev-8"},
		{CreatedAtMS: 2000, EventID: "ev-4"},
		{CreatedAtMS: 1000, EventID: "ev-1"},
	}
	page := PaginateKeysetDesc(rows, 2, new(EventRow{CreatedAtMS: 2000, EventID: "ev-8"}))
	if len(page) != 2 || page[0].EventID != "ev-4" || page[1].EventID != "ev-1" {
		t.Fatalf("PaginateKeysetDesc() = %+v, want [ev-4 ev-1]", page)
	}
	if !NeedsBackgroundCompaction(700, 300, 8) {
		t.Fatalf("NeedsBackgroundCompaction(700, 300, 8) = false, want true")
	}
}
""",
    ),
}
