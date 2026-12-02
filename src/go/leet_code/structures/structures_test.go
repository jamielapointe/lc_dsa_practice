package structures_test

import (
	"encoding/binary"
	"slices"
	"strconv"
	"strings"
	"testing"

	"github.com/jamielapointe/lc_dsa_practice/src/go/leet_code/structures"
)

func equalLevelOrder(got, want []*int) bool {
	return slices.EqualFunc(got, want, func(a, b *int) bool {
		if a == nil || b == nil {
			return a == b
		}
		return *a == *b
	})
}

func formatLevelOrder(vals []*int) string {
	if vals == nil {
		return "nil"
	}
	var sb strings.Builder
	sb.WriteByte('[')
	for i, p := range vals {
		if i > 0 {
			sb.WriteString(", ")
		}
		if p == nil {
			sb.WriteString("nil")
		} else {
			sb.WriteString(strconv.Itoa(*p))
		}
	}
	sb.WriteByte(']')
	return sb.String()
}

func assertLevelOrderEqual(t *testing.T, got, want []*int) {
	t.Helper()
	if !equalLevelOrder(got, want) {
		t.Errorf("got level order %s, want %s", formatLevelOrder(got), formatLevelOrder(want))
	}
}

func TestListRoundTrip(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name string
		vals []int
		want []int
	}{
		{
			name: "nil_slice",
			vals: nil,
			want: nil,
		},
		{
			name: "empty_slice",
			vals: []int{},
			want: nil,
		},
		{
			name: "single_node",
			vals: []int{42},
			want: []int{42},
		},
		{
			name: "canonical_sequence",
			vals: []int{1, 2, 3, 4, 5},
			want: []int{1, 2, 3, 4, 5},
		},
		{
			name: "negatives_zeros_and_duplicates",
			vals: []int{-100, 0, -100, 7, 0},
			want: []int{-100, 0, -100, 7, 0},
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()

			snapshot := slices.Clone(tc.vals)
			head := structures.BuildList(tc.vals)
			if !slices.Equal(tc.vals, snapshot) {
				t.Fatalf("BuildList mutated input: got %v, want %v", tc.vals, snapshot)
			}
			if tc.want == nil && head != nil {
				t.Fatalf("BuildList(%v) = %+v, want nil", tc.vals, head)
			}

			got := structures.ListToSlice(head)
			if !slices.Equal(got, tc.want) {
				t.Errorf("ListToSlice(BuildList(%v)) = %v, want %v", tc.vals, got, tc.want)
			}
		})
	}
}

func TestTreeRoundTrip(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name       string
		levelOrder []*int
		want       []*int
	}{
		{
			name:       "nil_input",
			levelOrder: nil,
			want:       nil,
		},
		{
			name:       "empty_input",
			levelOrder: []*int{},
			want:       nil,
		},
		{
			name:       "nil_root_element",
			levelOrder: []*int{nil, new(1)},
			want:       nil,
		},
		{
			name:       "single_root",
			levelOrder: []*int{new(7)},
			want:       []*int{new(7)},
		},
		{
			name:       "canonical_leetcode_tree",
			levelOrder: []*int{new(3), new(9), new(20), nil, nil, new(15), new(7)},
			want:       []*int{new(3), new(9), new(20), nil, nil, new(15), new(7)},
		},
		{
			name:       "compact_right_grandchildren",
			levelOrder: []*int{new(1), nil, new(2), new(3)},
			want:       []*int{new(1), nil, new(2), new(3)},
		},
		{
			name:       "left_skewed_chain",
			levelOrder: []*int{new(1), new(2), nil, new(3), nil, new(4)},
			want:       []*int{new(1), new(2), nil, new(3), nil, new(4)},
		},
		{
			name:       "trailing_nils_trimmed",
			levelOrder: []*int{new(10), new(-5), new(20), nil, nil},
			want:       []*int{new(10), new(-5), new(20)},
		},
		{
			name:       "extra_values_beyond_leaves_ignored",
			levelOrder: []*int{new(1), nil, nil, new(99)},
			want:       []*int{new(1)},
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()

			root := structures.BuildTree(tc.levelOrder)
			if tc.want == nil && root != nil {
				t.Fatalf("BuildTree(%s) = %+v, want nil", formatLevelOrder(tc.levelOrder), root)
			}
			got := structures.TreeToLevelOrder(root)
			assertLevelOrderEqual(t, got, tc.want)
		})
	}

	t.Run("explicit_child_links", func(t *testing.T) {
		t.Parallel()

		root := structures.BuildTree([]*int{new(1), nil, new(2), new(3)})
		if root == nil || root.Val != 1 {
			t.Fatalf("root = %+v, want Val=1", root)
		}
		if root.Left != nil {
			t.Errorf("root.Left = %+v, want nil", root.Left)
		}
		if root.Right == nil || root.Right.Val != 2 {
			t.Fatalf("root.Right = %+v, want Val=2", root.Right)
		}
		if root.Right.Left == nil || root.Right.Left.Val != 3 {
			t.Errorf("root.Right.Left = %+v, want Val=3", root.Right.Left)
		}
		if root.Right.Right != nil {
			t.Errorf("root.Right.Right = %+v, want nil", root.Right.Right)
		}
	})
}

func FuzzStructuresRoundTrip(f *testing.F) {
	f.Add([]byte{})
	f.Add([]byte{1, 0, 2, 1, 3, 0, 4})
	f.Add([]byte{0, 5, 1, 10, 1, 20, 0, 0, 1, 30})

	f.Fuzz(func(t *testing.T, raw []byte) {
		n := min(len(raw)/2, 128)
		vals := make([]int, 0, n)
		level := make([]*int, 0, n)
		for i := range n {
			present := raw[2*i]&3 != 0
			v := int(int8(raw[2*i+1]))
			vals = append(vals, v)
			if present {
				level = append(level, new(v))
			} else {
				level = append(level, nil)
			}
		}

		gotList := structures.ListToSlice(structures.BuildList(vals))
		if len(vals) == 0 {
			if gotList != nil {
				t.Fatalf("ListToSlice(BuildList(empty)) = %v, want nil", gotList)
			}
		} else if !slices.Equal(gotList, vals) {
			t.Fatalf("List round-trip = %v, want %v", gotList, vals)
		}

		// TreeToLevelOrder(BuildTree(x)) is canonical and idempotent on second round-trip.
		canonical := structures.TreeToLevelOrder(structures.BuildTree(level))
		rebuilt := structures.TreeToLevelOrder(structures.BuildTree(canonical))
		if !equalLevelOrder(rebuilt, canonical) {
			t.Fatalf("Tree round-trip not idempotent: got %s, want %s", formatLevelOrder(rebuilt), formatLevelOrder(canonical))
		}
	})
}

func BenchmarkBuildList(b *testing.B) {
	vals := make([]int, 64)
	for i := range vals {
		vals[i] = int(binary.BigEndian.Uint16([]byte{byte(i), byte(i * 7)}))
	}
	b.ReportAllocs()

	for b.Loop() {
		head := structures.BuildList(vals)
		if head == nil {
			b.Fatal("unexpected nil list")
		}
	}
}

func BenchmarkBuildTree(b *testing.B) {
	level := make([]*int, 63)
	for i := range level {
		if i%5 == 4 {
			continue
		}
		level[i] = new(i)
	}
	b.ReportAllocs()

	for b.Loop() {
		root := structures.BuildTree(level)
		if root == nil {
			b.Fatal("unexpected nil tree")
		}
	}
}
