---
trigger: glob
description: Go 1.27.4+ module conventions, Google Go Styleguide and modern stdlib idioms, LeetCode and GPUaaS showcase tracks, RVA23 cross-build, and systems exclusion rules.
globs: "src/go/**/*.go, examples/go/**/*.go, go.mod, go.sum"
---

# Go 1.27.4+ Rules

## Workspace, Toolchain & Quality Gates

- Target **Go `1.27.4+`** managed exclusively via Pixi (`go = { version = ">=1.27.4", build = "cgo_*" }`, minimum bound only — never `==` or `.*`) with
  `[activation.env]` `GOTOOLCHAIN = "local"` so Pixi resolves the Cgo-enabled `go` build cleanly alongside `clang >=23.1.5` / `compiler-rt >=23.1.5` (avoiding
  `go-cgo` compiler-wrapper conflicts on `osx-arm64`) and enables local `-race` via `$CONDA_PREFIX/bin/clang`. Always invoke Go through `pixi run`.
- Single root module in `go.mod`: `module github.com/jamielapointe/lc_dsa_practice` and `go 1.27.4` (zero external dependencies). Never commit nested or
  temporary `go.mod` files under `src/go/` or `examples/go/`.
- Core Pixi tasks:
  - `pixi run test-go`: `go test -race -count=1 ./src/go/... ./examples/go/...` (also included in `pixi run test`).
  - `pixi run cov-go`: `python scripts/ci/go_coverage.py --fail-under 85` (`-race -count=1 -covermode=atomic`, enforcing `>= 85%` total statement coverage).
  - `pixi run lint-go`: `python scripts/ci/check_go_quality.py` (verifies `go >= 1.27.4`, zero-diff `gofmt -l`, zero legacy `interface{}` tokens, zero legacy
    `for ... b.N` benchmark loops, zero UTF-8 `U+2014` em-dashes in `src/go/` and `examples/go/`, clean `go vet`, and empty `go fix -diff`).
  - `pixi run format-go` / `pixi run format-go-check`: `gofmt -w src/go examples/go` / `check_go_quality.py --fmt-only`.
  - `pixi run examples-go`: `python scripts/examples/run_go_examples.py` (runs and validates CLI showcase demos).
- **5-arch `CGO_ENABLED=0` cross-build gate** (`check_go_quality.py --cross-build`): all packages and binaries must compile statically (`CGO_ENABLED=0`
  `go build -trimpath`) across `linux/amd64`, `linux/arm64`, `linux/riscv64` (`GORISCV64=rva23u64`), `darwin/arm64`, and `darwin/amd64`.

## Style Authority Hierarchy (`/go-pro`)

Resolve every style, naming, and API trade-off in strict descending order (`#1` overrides `#2`):

1. **Google Go Styleguide — Priority #1**:
   - Mandatory `gofmt` formatting; strict `MixedCaps` / `mixedCaps` identifiers (never underscores in Go identifiers, except `TestX_Y` test function names).
   - Uniform-case initialisms (`ID`, `UUID`, `URL`, `HTTP`, `JSON`, `VLAN`, `BGP`, `IP`, `LRU`, `ETag` vs unexported `id`, `uuid`, `url`, `httpClient`,
     `vlanID`, `bgpPeer`, `ipPrefix`, `lruCache`).
   - Concise, lowercase, **single-word package names without underscores** (e.g., `package twosum`, `package lrucache`, `package mergeintervals`,
     `package structures`, `package fabric`, `package redfish`; never `util`, `common`, `helpers`, or stutter like `fabric.FabricPlan`).
   - Short 1-2 letter receiver names (`c`, `r`, `s`) used consistently across every method of a type.
   - Complete-sentence doc comments starting with the exported symbol name; lowercase unpunctuated error strings; `%w` wrapping strictly when exposing error
     contracts to `errors.Is` / `errors.AsType` (`%v` when masking across boundaries); `ctx context.Context` as first parameter and never stored in structs.
   - Table-driven tests ordering `got` before `want` (`got != want`) and marking assertion helpers with `t.Helper()`.
2. **Go 1.27.4 Idioms & Modern Stdlib — Priority #2**:
   - Use `any` (never `interface{}`), `new(expr)` pointer expressions (never `ptrInt` helpers), generic receiver methods, `cmp.Compare` / `cmp.Or`, and
     `slices.SortFunc` / `slices.Clone`.
   - Use `errors.AsType[E]` over `errors.As(err, &target)`, `sync.WaitGroup.Go` (`wg.Go(fn)`) over manual `wg.Add(1)` / `defer wg.Done()`, `testing/synctest`
     (`synctest.Test` + `synctest.Wait`, zero `time.Sleep` in tests), `runtime/pprof` `Lookup("goroutineleak")`, `for b.Loop()` + `b.ReportAllocs()` (never
     `for i := 0; i < b.N; i++`), value-type `net/netip` (`Addr`, `Prefix`, `AddrPort`), `os.OpenRoot` confined directory access, `t.Context()`, and clean
     `go fix -diff`.

## Track: Go LeetCode (`src/go/leet_code/`)

- Each problem `<slug_snake>` lives in `src/go/leet_code/<slug_snake>/` (`<slug_snake>.go` + co-located `<slug_snake>_test.go`) with
  `package <slug_without_underscores>` (e.g., `two_sum/` -> `package twosum`, `lru_cache/` -> `package lrucache`) so LeetCode `Constructor(...)` functions stay
  isolated per subpackage.
- Reuse shared linked-list and binary-tree helpers in `src/go/leet_code/structures/` (`package structures`, imported as
  `"github.com/jamielapointe/lc_dsa_practice/src/go/leet_code/structures"`: `ListNode`, `BuildList`, `ListToSlice`, `TreeNode`, `BuildTree`,
  `TreeToLevelOrder`).
- Expose both an idiomatic exported Go 1.27.4 API (generics where natural, explicit `bool` / `error` returns, caller-slice immutability, zeroing evicted
  generic slots to prevent GC backing-array retention) and the official LeetCode starter signature delegating to it.
- TDD-red stubs return clean zero/dummy values (never `panic(...)`) and pair with 4-tier `got`/`want` table tests, `Fuzz*` (`*testing.F`), and `Benchmark*`
  (`for b.Loop()`). `/leetcode-setup` forbids `git push`.

## Track: Go GPUaaS & Cloud-Network Showcase (`examples/go/`)

- Domain packages live in `examples/go/<domain>/` (`fabric_rollout` as `package fabric`, `redfish_probe` as `package redfish`) paired with thin CLI demos in
  `examples/go/cmd/<demo>/main.go` (`package main` delegating to tested `Run(ctx, io.Writer) error` entrypoints so `examples/go/...` sustains `>= 85%`
  coverage), verified end-to-end by `pixi run examples-go`.

## Strict Systems Exclusion Guardrail

- Go is **NEVER** used for `systems` (`src/cpp/systems/`, `src/c/systems/`, `src/rust/systems/`, `.agents/plugins/systems/`,
  `.agents/skills/optimization-loop/`, `.agents/skills/rust-systems-tdd-coach/`). Fixed-capacity, zero-steady-state-heap, lock-free shared-memory, and
  embedded/safety components remain strictly C++23, ISO C23, and Rust 1.100+.
