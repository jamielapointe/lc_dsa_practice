package mergeintervals

import (
	"errors"
	"slices"
	"testing"
	"time"
)

func cloneRawIntervals(in [][]int) [][]int {
	if in == nil {
		return nil
	}
	out := make([][]int, len(in))
	for i, row := range in {
		out[i] = slices.Clone(row)
	}
	return out
}

func equalRawIntervals(got, want [][]int) bool {
	return slices.EqualFunc(got, want, slices.Equal[[]int])
}

func toRawIntervals(in []Interval) [][]int {
	if len(in) == 0 {
		return nil
	}
	out := make([][]int, len(in))
	for i, iv := range in {
		out[i] = []int{iv.Start, iv.End}
	}
	return out
}

func assertDisjointSorted(t *testing.T, got []Interval) {
	t.Helper()
	for i, iv := range got {
		if iv.Start > iv.End {
			t.Errorf("got[%d] = %+v has Start > End", i, iv)
		}
		if i > 0 && got[i-1].End >= iv.Start {
			t.Errorf("adjacent intervals got[%d]=%+v and got[%d]=%+v overlap or are unsorted", i-1, got[i-1], i, iv)
		}
	}
}

// Tier 1: Official LeetCode #56 canonical examples against both Merge and merge.
func TestMergeIntervals_CanonicalExamples(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name  string
		input []Interval
		want  []Interval
	}{
		{
			name: "example_1_partial_overlap_and_disjoint_tails",
			input: []Interval{
				{Start: 1, End: 3},
				{Start: 2, End: 6},
				{Start: 8, End: 10},
				{Start: 15, End: 18},
			},
			want: []Interval{
				{Start: 1, End: 6},
				{Start: 8, End: 10},
				{Start: 15, End: 18},
			},
		},
		{
			name: "example_2_touching_endpoints",
			input: []Interval{
				{Start: 1, End: 4},
				{Start: 4, End: 5},
			},
			want: []Interval{
				{Start: 1, End: 5},
			},
		},
		{
			name: "example_3_unsorted_touching_endpoints",
			input: []Interval{
				{Start: 4, End: 7},
				{Start: 1, End: 4},
			},
			want: []Interval{
				{Start: 1, End: 7},
			},
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()

			got, err := Merge(tc.input)
			if err != nil {
				t.Fatalf("Merge(%v) unexpected error: %v", tc.input, err)
			}
			if !slices.Equal(got, tc.want) {
				t.Errorf("Merge(%v) = %v, want %v", tc.input, got, tc.want)
			}
			assertDisjointSorted(t, got)

			rawIn := toRawIntervals(tc.input)
			gotLC := merge(rawIn)
			wantLC := toRawIntervals(tc.want)
			if !equalRawIntervals(gotLC, wantLC) {
				t.Errorf("merge(%v) = %v, want %v", rawIn, gotLC, wantLC)
			}
		})
	}
}

// Tier 2: Empty inputs, point intervals, nested intervals, negatives, and invalid intervals.
func TestMergeIntervals_BoundaryAndEdgeCases(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name  string
		input []Interval
		want  []Interval
	}{
		{
			name:  "nil_input",
			input: nil,
			want:  nil,
		},
		{
			name:  "empty_input",
			input: []Interval{},
			want:  nil,
		},
		{
			name:  "single_interval",
			input: []Interval{{Start: 5, End: 9}},
			want:  []Interval{{Start: 5, End: 9}},
		},
		{
			name: "zero_length_point_intervals",
			input: []Interval{
				{Start: 3, End: 3},
				{Start: 0, End: 0},
				{Start: 3, End: 3},
			},
			want: []Interval{
				{Start: 0, End: 0},
				{Start: 3, End: 3},
			},
		},
		{
			name: "point_absorbed_into_spanning_interval",
			input: []Interval{
				{Start: 2, End: 2},
				{Start: 1, End: 5},
				{Start: 5, End: 5},
			},
			want: []Interval{
				{Start: 1, End: 5},
			},
		},
		{
			name: "nested_and_identical_duplicates",
			input: []Interval{
				{Start: 1, End: 10},
				{Start: 2, End: 5},
				{Start: 1, End: 10},
				{Start: 6, End: 9},
			},
			want: []Interval{
				{Start: 1, End: 10},
			},
		},
		{
			name: "negative_coordinates",
			input: []Interval{
				{Start: -5, End: -1},
				{Start: -12, End: -8},
				{Start: -9, End: -5},
				{Start: 0, End: 4},
			},
			want: []Interval{
				{Start: -12, End: -1},
				{Start: 0, End: 4},
			},
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()

			got, err := Merge(tc.input)
			if err != nil {
				t.Fatalf("Merge(%v) unexpected error: %v", tc.input, err)
			}
			if !slices.Equal(got, tc.want) {
				t.Errorf("Merge(%v) = %v, want %v", tc.input, got, tc.want)
			}
			assertDisjointSorted(t, got)

			rawIn := toRawIntervals(tc.input)
			gotLC := merge(rawIn)
			wantLC := toRawIntervals(tc.want)
			if !equalRawIntervals(gotLC, wantLC) {
				t.Errorf("merge(%v) = %v, want %v", rawIn, gotLC, wantLC)
			}
		})
	}

	t.Run("inverted_interval_returns_error", func(t *testing.T) {
		t.Parallel()
		bad := []Interval{{Start: 1, End: 3}, {Start: 7, End: 4}}
		got, err := Merge(bad)
		if got != nil {
			t.Errorf("Merge(%v) = %v, want nil", bad, got)
		}
		if !errors.Is(err, ErrInvalidInterval) {
			t.Errorf("Merge(%v) error = %v, want ErrInvalidInterval", bad, err)
		}

		if gotLC := merge([][]int{{1, 3}, {7, 4}}); gotLC != nil {
			t.Errorf("merge(inverted) = %v, want nil", gotLC)
		}
	})

	t.Run("malformed_leetcode_row_returns_nil", func(t *testing.T) {
		t.Parallel()
		if gotLC := merge([][]int{{1, 2}, {3}}); gotLC != nil {
			t.Errorf("merge(malformed row) = %v, want nil", gotLC)
		}
	})
}

// Tier 3: Strict caller slice immutability and idempotence invariants.
func TestMergeIntervals_Invariants(t *testing.T) {
	t.Parallel()

	original := []Interval{
		{Start: 9, End: 12},
		{Start: 1, End: 5},
		{Start: 3, End: 10},
		{Start: -4, End: -2},
		{Start: -2, End: 0},
	}
	snapshot := slices.Clone(original)

	merged, err := Merge(original)
	if err != nil {
		t.Fatalf("Merge() unexpected error: %v", err)
	}
	if !slices.Equal(original, snapshot) {
		t.Fatalf("Merge mutated caller slice: got %v, want %v", original, snapshot)
	}

	rawOriginal := toRawIntervals(original)
	rawSnapshot := cloneRawIntervals(rawOriginal)
	gotLC := merge(rawOriginal)
	if !equalRawIntervals(rawOriginal, rawSnapshot) {
		t.Fatalf("merge mutated caller [][]int: got %v, want %v", rawOriginal, rawSnapshot)
	}
	if !equalRawIntervals(gotLC, toRawIntervals(merged)) {
		t.Errorf("merge() = %v, want %v", gotLC, toRawIntervals(merged))
	}

	// Idempotence: merging an already-merged slice produces an identical result.
	mergedTwice, err := Merge(merged)
	if err != nil {
		t.Fatalf("second Merge() error = %v", err)
	}
	if !slices.Equal(mergedTwice, merged) {
		t.Errorf("Merge(Merge(in)) = %v, want %v", mergedTwice, merged)
	}
}

// Tier 4: Stress test at LeetCode #56 maximum constraint (10,000 intervals).
func TestMergeIntervals_Stress(t *testing.T) {
	t.Parallel()

	const n = 10_000
	overlapping := make([]Interval, n)
	disjoint := make([]Interval, n)
	for i := range n {
		rev := n - 1 - i
		overlapping[i] = Interval{Start: rev, End: rev + 2}
		disjoint[i] = Interval{Start: rev * 3, End: rev*3 + 1}
	}

	start := time.Now()
	gotOverlap, err := Merge(overlapping)
	if err != nil {
		t.Fatalf("Merge(overlapping) error = %v", err)
	}
	gotDisjoint, err := Merge(disjoint)
	elapsed := time.Since(start)
	if err != nil {
		t.Fatalf("Merge(disjoint) error = %v", err)
	}

	wantSingle := []Interval{{Start: 0, End: n + 1}}
	if !slices.Equal(gotOverlap, wantSingle) {
		t.Errorf("Merge(overlapping) = %v, want %v", gotOverlap, wantSingle)
	}
	if gotLen := len(gotDisjoint); gotLen != n {
		t.Errorf("len(Merge(disjoint)) = %d, want %d", gotLen, n)
	}
	assertDisjointSorted(t, gotDisjoint)
	if elapsed > time.Second {
		t.Errorf("stress Merge(2 x %d) took %v, want < 1s", n, elapsed)
	}
}

func FuzzMergeIntervals(f *testing.F) {
	f.Add([]byte{1, 3, 2, 6, 8, 10, 15, 18})
	f.Add([]byte{250, 255, 254, 4, 4, 4})
	f.Add([]byte{})

	f.Fuzz(func(t *testing.T, raw []byte) {
		const minCoord = -64
		const maxCoord = 64
		n := min(len(raw)/2, 96)
		intervals := make([]Interval, n)
		for i := range n {
			a := int(int8(raw[2*i])) % maxCoord
			b := int(int8(raw[2*i+1])) % maxCoord
			if a > b {
				a, b = b, a
			}
			intervals[i] = Interval{Start: max(a, minCoord), End: min(b, maxCoord)}
		}

		snapshot := slices.Clone(intervals)
		got, err := Merge(intervals)
		if err != nil {
			t.Fatalf("Merge(%v) unexpected error: %v", intervals, err)
		}
		if !slices.Equal(intervals, snapshot) {
			t.Fatalf("Merge mutated caller slice: got %v, want %v", intervals, snapshot)
		}
		assertDisjointSorted(t, got)

		// Doubling coordinates maps closed real intervals [a, b] bijectively onto
		// half-integer grid points [2a, 2b] so [1, 2] U [3, 4] leaves 2.5 (5)
		// uncovered whereas [1, 2] U [2, 3] covers [2, 6].
		const offset = -2 * minCoord
		const gridSize = 2*(maxCoord-minCoord) + 1
		var wantCovered [gridSize]bool
		var gotCovered [gridSize]bool
		for _, iv := range intervals {
			for p := 2 * iv.Start; p <= 2*iv.End; p++ {
				wantCovered[p+offset] = true
			}
		}
		for _, iv := range got {
			for p := 2 * iv.Start; p <= 2*iv.End; p++ {
				gotCovered[p+offset] = true
			}
		}
		if gotCovered != wantCovered {
			t.Fatalf("Merge(%v) = %v violated real-interval union coverage", intervals, got)
		}

		rawIn := toRawIntervals(intervals)
		rawSnap := cloneRawIntervals(rawIn)
		gotLC := merge(rawIn)
		if !equalRawIntervals(rawIn, rawSnap) {
			t.Fatalf("merge mutated caller [][]int: got %v, want %v", rawIn, rawSnap)
		}
		if !equalRawIntervals(gotLC, toRawIntervals(got)) {
			t.Fatalf("merge(%v) = %v, want %v", rawIn, gotLC, toRawIntervals(got))
		}
	})
}

func BenchmarkMergeIntervals(b *testing.B) {
	const n = 256
	intervals := make([]Interval, n)
	for i := range n {
		start := ((i * 73) & 511) - 128
		intervals[i] = Interval{Start: start, End: start + (i & 15)}
	}
	b.ReportAllocs()

	for b.Loop() {
		got, err := Merge(intervals)
		if err != nil || len(got) == 0 {
			b.Fatalf("Merge() = (%v, %v), want non-empty merged intervals", got, err)
		}
	}
}
