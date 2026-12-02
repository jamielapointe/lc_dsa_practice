# Go 1.27.4+ LeetCode Scaffolding Reference

Used by the `leetcode-setup` skill when the user chose **`go`** (aliases `"golang"`, `"go1.27"`). Follow `go-pro`
(Go 1.27.4+, `go = { version = ">=1.27.4", build = "cgo_*" }`, `GOTOOLCHAIN=local`, Google Go Styleguide Priority #1, and Go 1.27.4 idioms Priority #2).

## Naming and module layout conventions

- Root Go module (`go.mod`): `module github.com/jamielapointe/lc_dsa_practice` with `go 1.27.4` (zero external dependencies; never create a nested `go.mod`
  inside `src/go/`).
- `slug_snake`: LeetCode slug with hyphens replaced by underscores (`two_sum`, `add_two_numbers`, `lru_cache`, `merge_intervals`).
- Subpackage directory: `src/go/leet_code/<slug_snake>/`
- Package declaration (`go_package_name`): concise lowercase single-word package name without hyphens or underscores per the Google Go Styleguide (`package
  twosum`, `package addtwonumbers`, `package lrucache`, `package mergeintervals`). If a slug starts with an ASCII digit (for example `3sum`), prefix with `p`
  (`package p3sum`) so the package identifier is valid Go syntax.
- Implementation file (`go_module_filename`): `src/go/leet_code/<slug_snake>/<slug_snake>.go`
- Test file (`go_test_filename`): `src/go/leet_code/<slug_snake>/<slug_snake>_test.go` (same `package <pkg>` so tests exercise both the exported idiomatic API
  and the unexported official LeetCode `go_snippet` function).
- No separate build registration is needed: `go test ./...` and `pixi run test-go` discover all subpackages under `src/go/leet_code/` automatically.

Reference packages to imitate: `src/go/leet_code/two_sum/`, `src/go/leet_code/lru_cache/`, and `src/go/leet_code/merge_intervals/`.

## Shared data structures

If the problem uses `ListNode` or `TreeNode`, import `"github.com/jamielapointe/lc_dsa_practice/src/go/leet_code/structures"`:

- Linked lists: `structures.ListNode` (`Val int`, `Next *ListNode`), `structures.BuildList(vals []int) *ListNode`, and
  `structures.ListToSlice(head *ListNode) []int`.
- Binary trees: `structures.TreeNode` (`Val int`, `Left *TreeNode`, `Right *TreeNode`), `structures.BuildTree(levelOrder []*int) *TreeNode` (pairs cleanly with
  Go 1.26+ `new(3)` pointer expressions in tests), and `structures.TreeToLevelOrder(root *TreeNode) []*int`.
- When the official LeetCode `go_snippet` references unqualified `*ListNode` or `*TreeNode`, declare a type alias inside the subpackage (`type ListNode =
  structures.ListNode` or `type TreeNode = structures.TreeNode`) so the official signature compiles without modification.

## Generate the implementation stub (`src/go/leet_code/<slug_snake>/<slug_snake>.go`)

1. Package comment (`// Package <pkg> solves LeetCode #<frontend_id>: <title> (<difficulty>).`) plus complete-sentence Go doc comments starting with each
   exported symbol name: URL, problem statement (from `description_markdown`), verbatim constraints, and target time/auxiliary-space complexity. Never emit
   UTF-8 `U+2014` em-dashes (use ASCII `-`, `->`, colons, or commas) and never write legacy `interface{}` (always use `any`).
2. Declare two interfaces inside `package <pkg>`:
   - **Idiomatic exported Go 1.27.4 API**: `MixedCaps` with uniform-case initialisms (`ID`, `LRUCache`, `URL`), consistent 1-2 letter receiver names (`c`, `s`),
     generic types/methods (`Cache[K comparable, V any]`) where natural, `(T, bool)` or `(T, error)` return contracts, and `slices.Clone` when sorting/mutating
     inputs unless the problem requires in-place mutation.
   - **Official LeetCode `go_snippet` wrapper**: exact function or design-type signature from `go_snippet` (for example `func twoSum(nums []int, target int)
     []int`, or `type LRUCache struct` + `func Constructor(capacity int) LRUCache` isolated safely inside the per-problem subpackage without symbol collisions),
     delegating to the idiomatic API.
3. **Non-panicking TDD-red stub**: return clean zero or sentinel dummy values (`nil`, `0`, `false`, `""`, `[2]int{}`, or `errors.New("not implemented")`).
   Acknowledge unused parameters with `_ = arg` if needed. **Never call `panic(...)`** in stubs - the TDD-red failure must come strictly from test assertions.

## Generate the 4-tier test, fuzz, and benchmark suite (`src/go/leet_code/<slug_snake>/<slug_snake>_test.go`)

1. Follow Google Go Styleguide table-driven test conventions: order `got` before `want` in failure diagnostics (`t.Errorf("Fn(%v) = %v, want %v", tc.in, got,
   tc.want)`) and mark assertion helpers with `t.Helper()`.
2. Include all 4 test tiers plus native fuzzing and a `B.Loop` benchmark:
   - **Tier 1, canonical**: Official examples tested against both the idiomatic exported API and the official LeetCode `go_snippet` wrapper. **Assert the actual
     expected answers** so tests fail cleanly in the TDD-red state.
   - **Tier 2, boundary / edge**: Minimum sizes, empty slices, zeros, negative values, duplicates, capacity/overflow bounds, and invalid-input error paths.
   - **Tier 3, invariants & fuzzing**: Caller-slice immutability checks, structural invariants, and `func Fuzz<Name>(f *testing.F)` differential or property
     fuzz tests.
   - **Tier 4, stress & `B.Loop` benchmark**: Programmatically generated maximum-constraint inputs guarded with `time.Since(start)` bounds, plus `func
     Benchmark<Name>(b *testing.B)` using `b.ReportAllocs()` and `for b.Loop()` (never legacy `for i := 0; i < b.N; i++`).
3. Red-state safety: guard nil pointer results before dereferencing (`if got == nil { t.Fatalf(...) }`) so TDD-red failures report clean assertion messages
   rather than nil-dereference panics.

## Verify (always through Pixi, never `git push`)

```bash
pixi run gofmt -l src/go/leet_code/<slug_snake>                      # must output nothing
pixi run go vet ./src/go/leet_code/<slug_snake>/...                  # zero warnings
pixi run go fix -diff ./src/go/leet_code/<slug_snake>/...            # must output nothing
pixi run go test -race -count=1 ./src/go/leet_code/<slug_snake>/...  # must FAIL cleanly on assertions (TDD red)
pixi run lint-go                                                     # repository Go 1.27.4+ quality gate
```

Never run `git push` on scaffolded TDD-red stubs so failing tests never reach remote CI.
