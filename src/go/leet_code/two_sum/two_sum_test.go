package twosum

import (
	"encoding/binary"
	"slices"
	"testing"
	"time"
)

func assertValidTwoSumResult(t *testing.T, nums []int, target int, got [2]int) {
	t.Helper()
	i, j := got[0], got[1]
	if i < 0 || j < 0 || i >= len(nums) || j >= len(nums) {
		t.Fatalf("TwoSum(%v, %d) indices %v out of bounds [0, %d)", nums, target, got, len(nums))
	}
	if i >= j {
		t.Errorf("TwoSum(%v, %d) = %v, want ordered distinct indices i < j", nums, target, got)
	}
	if sum := nums[i] + nums[j]; sum != target {
		t.Errorf("nums[%d]+nums[%d] = %d, want %d", i, j, sum, target)
	}
}

func bruteForceHasTwoSum(nums []int, target int) bool {
	for i := range len(nums) {
		for j := i + 1; j < len(nums); j++ {
			if nums[i]+nums[j] == target {
				return true
			}
		}
	}
	return false
}

// Tier 1: Official LeetCode #1 canonical examples against both TwoSum and twoSum.
func TestTwoSum_CanonicalExamples(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name   string
		nums   []int
		target int
		want   [2]int
	}{
		{
			name:   "example_1_leading_pair",
			nums:   []int{2, 7, 11, 15},
			target: 9,
			want:   [2]int{0, 1},
		},
		{
			name:   "example_2_unsorted_middle_pair",
			nums:   []int{3, 2, 4},
			target: 6,
			want:   [2]int{1, 2},
		},
		{
			name:   "example_3_duplicate_pair",
			nums:   []int{3, 3},
			target: 6,
			want:   [2]int{0, 1},
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()

			got, ok := TwoSum(tc.nums, tc.target)
			if !ok {
				t.Fatalf("TwoSum(%v, %d) ok = false, want true", tc.nums, tc.target)
			}
			if got != tc.want {
				t.Errorf("TwoSum(%v, %d) = %v, want %v", tc.nums, tc.target, got, tc.want)
			}
			assertValidTwoSumResult(t, tc.nums, tc.target, got)

			gotLC := twoSum(tc.nums, tc.target)
			wantLC := []int{tc.want[0], tc.want[1]}
			if !slices.Equal(gotLC, wantLC) {
				t.Errorf("twoSum(%v, %d) = %v, want %v", tc.nums, tc.target, gotLC, wantLC)
			}
		})
	}
}

// Tier 2: Boundary lengths, missing solutions, negatives, zeros, extreme bounds, and duplicates.
func TestTwoSum_BoundaryAndEdgeCases(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name   string
		nums   []int
		target int
		want   [2]int
		wantOK bool
	}{
		{
			name:   "nil_slice",
			nums:   nil,
			target: 0,
			want:   [2]int{},
			wantOK: false,
		},
		{
			name:   "empty_slice",
			nums:   []int{},
			target: 5,
			want:   [2]int{},
			wantOK: false,
		},
		{
			name:   "single_element_half_target",
			nums:   []int{4},
			target: 8,
			want:   [2]int{},
			wantOK: false,
		},
		{
			name:   "no_solution_even_with_half_target_element",
			nums:   []int{3, 1, 7},
			target: 6,
			want:   [2]int{},
			wantOK: false,
		},
		{
			name:   "all_negative_values",
			nums:   []int{-1, -2, -3, -4, -5},
			target: -8,
			want:   [2]int{2, 4},
			wantOK: true,
		},
		{
			name:   "zeros_separated_by_positives",
			nums:   []int{0, 4, 3, 0},
			target: 0,
			want:   [2]int{0, 3},
			wantOK: true,
		},
		{
			name:   "opposite_sign_leetcode_constraint_bounds",
			nums:   []int{-1_000_000_000, 42, 1_000_000_000},
			target: 0,
			want:   [2]int{0, 2},
			wantOK: true,
		},
		{
			name:   "unrelated_duplicates_before_match",
			nums:   []int{5, 5, 1, 9},
			target: 10,
			want:   [2]int{0, 1},
			wantOK: true,
		},
		{
			name:   "repeated_non_solution_values",
			nums:   []int{1, 1, 1, 2, 8},
			target: 10,
			want:   [2]int{3, 4},
			wantOK: true,
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()

			got, ok := TwoSum(tc.nums, tc.target)
			if ok != tc.wantOK {
				t.Fatalf("TwoSum(%v, %d) ok = %v, want %v", tc.nums, tc.target, ok, tc.wantOK)
			}
			if got != tc.want {
				t.Errorf("TwoSum(%v, %d) = %v, want %v", tc.nums, tc.target, got, tc.want)
			}

			gotLC := twoSum(tc.nums, tc.target)
			if !tc.wantOK {
				if gotLC != nil {
					t.Errorf("twoSum(%v, %d) = %v, want nil", tc.nums, tc.target, gotLC)
				}
				return
			}
			wantLC := []int{tc.want[0], tc.want[1]}
			if !slices.Equal(gotLC, wantLC) {
				t.Errorf("twoSum(%v, %d) = %v, want %v", tc.nums, tc.target, gotLC, wantLC)
			}
		})
	}
}

// Tier 3: Input immutability and differential agreement with brute-force search.
func TestTwoSum_Invariants(t *testing.T) {
	t.Parallel()

	inputs := [][]int{
		{10, -3, 7, 4, -3, 12},
		{99, 1, 2, 3, 4},
		{-50, 25, 25, 50},
	}
	targets := []int{-6, 7, 100, 0, 11}

	for _, base := range inputs {
		for _, target := range targets {
			nums := slices.Clone(base)
			got, ok := TwoSum(nums, target)
			if !slices.Equal(nums, base) {
				t.Fatalf("TwoSum mutated input slice: got %v, want %v", nums, base)
			}

			gotLC := twoSum(nums, target)
			if !slices.Equal(nums, base) {
				t.Fatalf("twoSum mutated input slice: got %v, want %v", nums, base)
			}

			wantOK := bruteForceHasTwoSum(base, target)
			if ok != wantOK {
				t.Fatalf("TwoSum(%v, %d) ok = %v, want %v", base, target, ok, wantOK)
			}
			if ok {
				assertValidTwoSumResult(t, base, target, got)
				if len(gotLC) != 2 || gotLC[0] != got[0] || gotLC[1] != got[1] {
					t.Errorf("twoSum(%v, %d) = %v, want [%d %d]", base, target, gotLC, got[0], got[1])
				}
			} else if gotLC != nil {
				t.Errorf("twoSum(%v, %d) = %v, want nil", base, target, gotLC)
			}
		}
	}
}

// Tier 4: Stress test at LeetCode maximum input length (n = 10,000) with tail match.
func TestTwoSum_Stress(t *testing.T) {
	t.Parallel()

	const n = 10_000
	nums := make([]int, n)
	for i := range n {
		nums[i] = i * 2
	}
	target := nums[n-2] + nums[n-1]

	start := time.Now()
	got, ok := TwoSum(nums, target)
	elapsed := time.Since(start)

	if !ok {
		t.Fatalf("TwoSum stress ok = false, want true")
	}
	want := [2]int{n - 2, n - 1}
	if got != want {
		t.Errorf("TwoSum stress = %v, want %v", got, want)
	}
	if elapsed > 500*time.Millisecond {
		t.Errorf("TwoSum(n=%d) took %v, want < 500ms", n, elapsed)
	}
}

func FuzzTwoSum(f *testing.F) {
	f.Add([]byte{0, 2, 0, 7, 0, 11, 0, 15}, int32(9))
	f.Add([]byte{255, 253, 0, 3, 0, 0}, int32(0))
	f.Add([]byte{}, int32(42))

	f.Fuzz(func(t *testing.T, raw []byte, target32 int32) {
		n := min(len(raw)/2, 128)
		nums := make([]int, n)
		for i := range n {
			nums[i] = int(int16(binary.BigEndian.Uint16(raw[2*i : 2*i+2])))
		}
		target := int(target32)
		snapshot := slices.Clone(nums)

		got, ok := TwoSum(nums, target)
		if !slices.Equal(nums, snapshot) {
			t.Fatalf("TwoSum mutated caller slice: got %v, want %v", nums, snapshot)
		}

		wantOK := bruteForceHasTwoSum(nums, target)
		if ok != wantOK {
			t.Fatalf("TwoSum(%v, %d) ok = %v, want %v", nums, target, ok, wantOK)
		}

		gotLC := twoSum(nums, target)
		if ok {
			assertValidTwoSumResult(t, nums, target, got)
			if len(gotLC) != 2 || gotLC[0] != got[0] || gotLC[1] != got[1] {
				t.Fatalf("twoSum(%v, %d) = %v, want [%d %d]", nums, target, gotLC, got[0], got[1])
			}
		} else if gotLC != nil {
			t.Fatalf("twoSum(%v, %d) = %v, want nil", nums, target, gotLC)
		}
	})
}

func BenchmarkTwoSum(b *testing.B) {
	const n = 256
	nums := make([]int, n)
	for i := range n {
		nums[i] = i*3 + 1
	}
	target := nums[n-2] + nums[n-1]
	b.ReportAllocs()

	for b.Loop() {
		got, ok := TwoSum(nums, target)
		if !ok || got[1] != n-1 {
			b.Fatalf("TwoSum() = (%v, %v), want tail match", got, ok)
		}
	}
}
