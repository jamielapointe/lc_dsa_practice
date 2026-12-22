# Stand-Alone SPARK Libraries, CMake 4.5+, C++23 `std::expected` & Sanitizers

Packaging Gold-proved SPARK Ada 2022 static archives into target-based **CMake 4.5+** builds and exception-free **ISO
C++23 (`-std=c++23 -fno-exceptions -fno-rtti`)** robotics executives (`Modules 11–12`).

See companion shard: [c23_spark_abi_and_ingress.md](./c23_spark_abi_and_ingress.md).

---

## 1. Stand-Alone SPARK Static Libraries (`.gpr`) & Elaboration Lifecycle

When `main()` resides in C23 or C++23 (such as a robotics runtime or `GTest::gtest_main`), `gnatbind` encapsulates
package elaboration inside a **Stand-Alone Library (SAL)**:

```ada
project Practice is
   type Assertion_Mode_Type is ("Check", "Ignore");
   Assertions : Assertion_Mode_Type := external ("PRACTICE_ASSERTIONS", "Check");

   for Languages use ("Ada");
   for Source_Dirs use ("src");
   for Object_Dir use "obj/" & Assertions & "/lib";
   for Create_Missing_Dirs use "True";

   for Library_Name use "practice_spark";
   for Library_Kind use "static";
   for Library_Dir use "lib/" & Assertions;
   for Library_Ali_Dir use "lib/" & Assertions;
   for Library_Interface use ("Trajectory_Gate");
   for Library_Auto_Init use "True";
end Practice;
```

- **`Library_Auto_Init => "True"` (Host SIL & GoogleTest Default)**: Emits a constructor running `practice_sparkinit()`
  automatically before `main()` starts.
- **`Library_Auto_Init => "False"` (Deterministic Bare-Metal / RT Boot)**: Used when cold-boot initialization order must
  be explicitly sequenced (or when `pragma Restrictions (No_Elaboration_Code);` guarantees zero runtime elaboration).
  Always pair with `pragma Partition_Elaboration_Policy (Sequential);` in `gnat_practice.adc`.

---

## 2. Target-Based CMake 4.5+ Integration (Zero `gnatprove` in Compile Graph)

Keep formal verification (`gnatprove`) decoupled from the CMake compile graph so C/C++ incremental builds stay fast, and
query Alire (`alr --non-interactive exec -- gnatls -v`) dynamically instead of hardcoding machine paths:

```cmake
cmake_minimum_required(VERSION 4.5)
project(PracticeSparkCpp23 VERSION 0.1.0 LANGUAGES C CXX)

set(CMAKE_C_STANDARD 23)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_program(ALIRE_EXECUTABLE NAMES alr HINTS "$ENV{HOME}/.local/bin" REQUIRED)

execute_process(
    COMMAND "${ALIRE_EXECUTABLE}" --non-interactive exec -- gnatls -v
    WORKING_DIRECTORY "${ALIRE_WORKSPACE_ROOT}"
    OUTPUT_VARIABLE _gnatls_out
    ERROR_QUIET
)
if(_gnatls_out MATCHES "([^ \r\n]+adalib)")
    set(_adalib_dir "${CMAKE_MATCH_1}")
else()
    message(FATAL_ERROR "Failed to locate GNAT adalib via alr exec gnatls")
endif()

find_library(
    GNAT_RUNTIME_LIB
    NAMES libgnat_pic.a libgnat.a gnat
    PATHS "${_adalib_dir}"
    NO_DEFAULT_PATH
    REQUIRED
)

set(SPARK_ARCHIVE "${CMAKE_CURRENT_SOURCE_DIR}/lib/${PRACTICE_ASSERTIONS}/libpractice_spark.a")
file(GLOB _ada_sources CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.ad[sb]")

add_custom_command(
    OUTPUT "${SPARK_ARCHIVE}"
    COMMAND
        "${ALIRE_EXECUTABLE}" --non-interactive exec --
        gprbuild -P "${CMAKE_CURRENT_SOURCE_DIR}/practice.gpr" -p
        "-XPRACTICE_ASSERTIONS=${PRACTICE_ASSERTIONS}"
    WORKING_DIRECTORY "${ALIRE_WORKSPACE_ROOT}"
    DEPENDS
        "${CMAKE_CURRENT_SOURCE_DIR}/practice.gpr"
        "${CMAKE_CURRENT_SOURCE_DIR}/gnat_practice.adc"
        ${_ada_sources}
    VERBATIM
)
add_custom_target(practice_spark_build ALL DEPENDS "${SPARK_ARCHIVE}")

add_library(practice_spark STATIC IMPORTED GLOBAL)
set_target_properties(practice_spark PROPERTIES IMPORTED_LOCATION "${SPARK_ARCHIVE}")
add_dependencies(practice_spark practice_spark_build)
```

Link the Stand-Alone archive with `"$<LINK_LIBRARY:WHOLE_ARCHIVE,practice_spark>"` so automatic elaboration constructors
are retained by the linker alongside `"${GNAT_RUNTIME_LIB}"`.

---

## 3. ISO C++23 Safety Facades (`-fno-exceptions -fno-rtti`, `std::expected`, `std::span`)

### 3.1 Zero-Unwind Cross-Language Invariant

Unwinding a C++ exception across an `extern "C"` SPARK frame—or propagating an Ada exception into a `-fno-exceptions`
C++23 caller—is undefined behavior:

1. **SPARK Side**: Enforce `No_Exception_Propagation` in `gnat_practice.adc` + Silver AoRTE proof + Layer-1
   `Potentially_Invalid` / `'Valid_Scalars` guards so exported `Convention => C` procedures **never** raise.
2. **C++23 Side**: Compile production bridge libraries with `-std=c++23 -fno-exceptions -fno-rtti`. Mark all
   `extern "C"` prototypes and facade methods `noexcept`, use Google C++ Style `<cstdint>` types (`uint64_t`, `int32_t`,
   `size_t` with `0UZ`), pass `std::span<const T>` views, and return **`std::expected<T, E>`**—**never** calling
   throwing `.value()` (always check `if (res.has_value())` and dereference `*res`):

```cpp
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <span>

#include "fsi_torque_gate.h"

namespace spark_practice::fsi {

inline constexpr size_t kDofCount = FSI_DOF_COUNT;
using TorqueVector = std::array<float, kDofCount>;

enum class GateFault : int32_t {
  kNullPtr = GATE_ERR_NULL_PTR,
  kNotActive = GATE_ERR_NOT_ACTIVE,
  kStaleHeartbeat = GATE_ERR_STALE_HEARTBEAT,
  kNonFiniteInput = GATE_ERR_NON_FINITE_INPUT,
  kLimitExceeded = GATE_ERR_LIMIT_EXCEEDED,
};

class TorqueSafetySupervisor final {
 public:
  explicit TorqueSafetySupervisor(
      std::span<const float, kDofCount> max_abs_torque_nm) noexcept {
    for (size_t i = 0UZ; i < kDofCount; ++i) {
      env_.max_abs_torque[i] = max_abs_torque_nm[i];
    }
    env_.state = STATE_ACTIVE;
  }

  TorqueSafetySupervisor(const TorqueSafetySupervisor&) = delete;
  TorqueSafetySupervisor& operator=(const TorqueSafetySupervisor&) = delete;
  TorqueSafetySupervisor(TorqueSafetySupervisor&&) noexcept = default;
  TorqueSafetySupervisor& operator=(TorqueSafetySupervisor&&) noexcept = default;
  ~TorqueSafetySupervisor() = default;

  [[nodiscard]] std::expected<TorqueVector, GateFault> Intercept(
      uint64_t cmd_timestamp_ns,
      std::span<const float, kDofCount> desired_torque_nm,
      uint64_t now_ns) noexcept {
    fsi_joint_cmd raw_cmd{};
    raw_cmd.timestamp_ns = cmd_timestamp_ns;
    for (size_t i = 0UZ; i < kDofCount; ++i) {
      raw_cmd.desired_torque_nm[i] = desired_torque_nm[i];
    }

    TorqueVector safe_out{};
    gate_status const st =
        fsi_intercept_joint_cmd(&env_, &raw_cmd, now_ns, safe_out.data());
    if (st != GATE_OK) {
      return std::unexpected(static_cast<GateFault>(st));
    }
    return safe_out;
  }

  [[nodiscard]] bool IsFaultLatched() const noexcept {
    return env_.state == STATE_FAULT_ESTOP;
  }

 private:
  fsi_safety_envelope env_{};
};

}  // namespace spark_practice::fsi
```

---

## 4. Multi-Sanitizer Verification & OS-Aware `ASAN_OPTIONS` Matrix

Complement `gnatprove --level=4` with dynamic sanitizer and memory-pool checks across Linux (`x86_64`, `aarch64`) and
macOS (`osx-arm64`):

1. **Compile-Time & Runtime ABI Layout**: `static_assert(sizeof/alignof/offsetof)` on every shared struct plus GoogleTest
   checks on shared enum constants.
2. **Adversarial Bitstream Fault Injection**: Inject `quiet_NaN()`, `signaling_NaN()`, `±infinity()`, corrupt enum bit
   patterns, clock-rewind timestamps (`now_ns < cmd_ns`), and `nullptr`.
3. **Ada Memory Safety (`GNAT.Debug_Pools` + GCC ASan/UBSan)**:
   - On **Linux (`x86_64`, `aarch64`)**, run GCC ASan-instrumented AUnit binaries with
     `ASAN_OPTIONS="detect_leaks=1:halt_on_error=1"`.
   - On **macOS (`osx-arm64`, `gnat_native >= 16.2.0-pre0`)**, Darwin LeakSanitizer is unsupported under GCC's Mach-O
     runtime; always set **`ASAN_OPTIONS="detect_leaks=0:halt_on_error=1"`** while keeping full ASan spatial/temporal
     bounds checking, UBSan, and `GNAT.Debug_Pools` active!
4. **Clang ASan / UBSan / TSan on C23 & C++23 Wrappers**: Verify zero out-of-bounds reads, zero strict-aliasing or
   signed-overflow UB, and zero data races across concurrent producer/consumer threads.
