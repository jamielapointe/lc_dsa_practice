# Authoring Blueprint: Multi-Language Infrastructure Coding Katas

Background synthesis agents (`workflows/synthesize_from_references.py` or `invoke_subagent`) MUST follow this blueprint whenever synthesizing TDD-red
infrastructure coding katas from Nebius reference Markdown (`references/*.md`).

## 1. Output Location & Self-Containment

- Write generated katas strictly inside `.agents/scratch/nebius_katas/<kata-id>-<lang>/` where `<lang>` is one of `python`, `c23`, `cpp23`, or `go`.
- Every kata bundle MUST be 100% hermetic (zero live network calls, zero real BMC/YDB sockets, deterministic simulated clocks/transports) so candidates can
  practice offline in strict 45-to-90-minute interview conditions.
- Every kata bundle MUST include:
  1. `README.md`: Problem statement, infrastructure context, API signatures, production invariants, and exact test command — **zero implementation spoilers**.
  2. Clean starter stub (`kata.py` / `kata.h`+`kata.c` / `kata.hpp`+`kata.cpp` / `kata.go`) that compiles/imports cleanly with zero warnings and fails the test
     suite via **TDD-Red assertion failures** (never `NotImplementedError` or `todo!()` panics).
  3. Comprehensive deterministic test suite covering happy paths, concurrency/fencing races, protocol errors, and integer/buffer boundary conditions.
  4. `REFERENCE_SOLUTION.md`: Sealed reference implementation inside a fenced code block (` ```python `, ` ```c `, ` ```cpp `, or ` ```go `) paired with
     architectural rationale anchored to `references/*.md`.

## 2. Language-Specific Engineering Standards

### Python 3.15 (`--lang python`)

- Target **Python 3.15** (`PEP 649` native deferred annotations — **never** write `from __future__ import annotations`).
- Model domain state with `@dataclass(slots=True, frozen=True, kw_only=True)` where immutable and explicit typed collections (`dict[str, int]`,
  `tuple[Row, ...]`).
- Load `kata.py` inside `test_kata.py` via `importlib.util.spec_from_file_location` (so `pixi run pytest <kata-dir>` succeeds under `--import-mode=importlib`
  from any working directory) and support `NEBIUS_KATA_VERIFY_REFERENCE=1` to dynamically execute the fenced `python` block from `REFERENCE_SOLUTION.md`.

### ISO C23 (`--lang c23`)

- Target **ISO C23** (`-std=c23`, Clang 23.1.5+ via `pixi run clang`) alongside a CMake 4.5+ `CMakeLists.txt` (`CMAKE_C_STANDARD 23`).
- Use `nullptr`, `bool`/`true`/`false`, `static constexpr`, `static_assert`, fixed-width enums (`enum status : int32_t`), `<stdckdint.h>` checked arithmetic
  (`ckd_add`, `ckd_sub`), `[[nodiscard]]`, `(void)` prototypes, and **zero heap allocation** (`malloc`/`free` forbidden on control paths).
- Compile cleanly under `-Wall -Wextra -Wpedantic -Wstrict-prototypes -Werror`.

### ISO C++23 (`--lang cpp23`)

- Target **ISO C++23** (`-std=c++23`, Clang 23.1.5+ via `pixi run clang++`) alongside a CMake 4.5+ `CMakeLists.txt` (`CMAKE_CXX_STANDARD 23`).
- Enforce Google C++ integer rules (`int` plus `<cstdint>` `uint8_t`, `uint16_t`, `uint32_t`, `uint64_t`, `int64_t`, and `<cstddef>` `size_t` / `0uz` — never
  bare `unsigned int`, `long`, or `short`), C++ headers (`<cstdint>`, `<cstdio>`, `<cmath>`), `std::expected<T, E>`, `std::span<const T>`, and `[[nodiscard]]` /
  `noexcept`.
- Compile cleanly under `-Wall -Wextra -Wpedantic -Werror`.

### Go 1.27+ (`1.27.4`, `--lang go`)

- Scaffold `go.mod` (`go 1.27.4`), `kata.go` (`package kata`), and `kata_test.go` (`package kata` with `func Test...(t *testing.T)`).
- Model Nebius GPUaaS / Network SWE Go 1.27+ (`1.27.4`) production idioms and guard against Go interview traps:
  - Pass `ctx context.Context` as the first parameter on I/O, lease, or polling operations and check `ctx.Err()` to prevent leaked goroutines.
  - Scope `defer` to functions (never inside unbounded loops when releasing BMC session slots or file descriptors).
  - Never return typed-nil concrete error pointers wrapped in `error` interfaces, never write legacy `interface{}`, and never emit `U+2014` em-dashes.
  - Use 3-index slice expressions (`rows[start:end:end]`) or `bytes.Clone` when returning sub-slices so caller `append()` cannot corrupt shared backing arrays.

## 3. Pre-Delivery Verification Checklist

Verify every synthesized kata bundle before reporting completion:

1. **Python**: `pixi run pytest <kata-dir>` exits `1` (TDD-Red assertion failures, zero collection errors) AND
   `NEBIUS_KATA_VERIFY_REFERENCE=1 pixi run pytest <kata-dir>` exits `0`.
2. **C23**: `pixi run clang -std=c23 -Wall -Wextra -Wpedantic -Wstrict-prototypes -Werror <kata-dir>/kata.c <kata-dir>/test_kata.c -lm -o <tmp_bin>` compiles
   cleanly; `<tmp_bin>` exits `1` on the stub and `0` when compiled against the `REFERENCE_SOLUTION.md` C code.
3. **C++23**: `pixi run clang++ -std=c++23 -Wall -Wextra -Wpedantic -Werror <kata-dir>/kata.cpp <kata-dir>/test_kata.cpp -o <tmp_bin>` compiles cleanly;
   `<tmp_bin>` exits `1` on the stub and `0` when compiled against the `REFERENCE_SOLUTION.md` C++ code.
4. **Go 1.27+ (`1.27.4`)**: Verify `gofmt -l`, `pixi run go vet ./...`, and `pixi run go fix -diff ./...` are clean, stub `pixi run go test -v ./...` exits `1`
   on red assertions, and `CGO_ENABLED=1 pixi run go test -race -count=1 ./...` exits `0` when `kata.go` is replaced by `REFERENCE_SOLUTION.md`.
