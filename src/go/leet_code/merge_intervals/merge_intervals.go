// Package mergeintervals solves LeetCode #56 (Merge Intervals) without mutating
// caller-owned input slices.
//
// URL: https://leetcode.com/problems/merge-intervals/
// Difficulty: Medium
// Time complexity: O(n log n) dominated by sorting cloned intervals.
// Space complexity: O(n) for the cloned and merged interval slice.
package mergeintervals

import (
	"cmp"
	"errors"
	"fmt"
	"slices"
)

// ErrInvalidInterval reports an interval with Start > End or a raw LeetCode
// interval slice whose length is not 2.
var ErrInvalidInterval = errors.New("mergeintervals: invalid interval")

// Interval represents a closed integer range [Start, End] with Start <= End.
type Interval struct {
	Start int
	End   int
}

// Merge coalesces all overlapping or endpoint-touching intervals into a sorted
// slice of pairwise disjoint intervals without mutating intervals. It returns
// an error wrapping ErrInvalidInterval if any element has Start > End.
func Merge(intervals []Interval) ([]Interval, error) {
	for i, iv := range intervals {
		if iv.Start > iv.End {
			return nil, fmt.Errorf("%w: start %d > end %d at index %d", ErrInvalidInterval, iv.Start, iv.End, i)
		}
	}
	if len(intervals) == 0 {
		return nil, nil
	}

	sorted := slices.Clone(intervals)
	slices.SortFunc(sorted, func(a, b Interval) int {
		return cmp.Or(
			cmp.Compare(a.Start, b.Start),
			cmp.Compare(a.End, b.End),
		)
	})

	merged := sorted[:1]
	for _, iv := range sorted[1:] {
		last := &merged[len(merged)-1]
		if iv.Start <= last.End {
			last.End = max(last.End, iv.End)
		} else {
			merged = append(merged, iv)
		}
	}
	return slices.Clip(merged), nil
}

// merge implements the official LeetCode #56 Go function signature by
// converting raw two-element slices and delegating to Merge.
func merge(intervals [][]int) [][]int {
	if len(intervals) == 0 {
		return nil
	}

	typed := make([]Interval, len(intervals))
	for i, raw := range intervals {
		if len(raw) != 2 {
			return nil
		}
		typed[i] = Interval{Start: raw[0], End: raw[1]}
	}

	merged, err := Merge(typed)
	if err != nil {
		return nil
	}

	out := make([][]int, len(merged))
	for i, iv := range merged {
		out[i] = []int{iv.Start, iv.End}
	}
	return out
}
