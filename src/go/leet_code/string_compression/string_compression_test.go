package stringcompression

import (
	"bytes"
	"errors"
	"fmt"
	"slices"
	"strconv"
	"testing"
	"time"
)

var benchmarkSink int

func formatBytesPreview(data []byte) string {
	const maxInline = 48
	const headBytes = 24
	if len(data) <= maxInline {
		return fmt.Sprintf("%q", data)
	}
	return fmt.Sprintf("%q...(len=%d)", data[:headBytes], len(data))
}

// buildReferenceCompressed constructs the expected compressed byte sequence out
// of place as a specification oracle for differential tests.
func buildReferenceCompressed(chars []byte) []byte {
	if len(chars) == 0 {
		return nil
	}
	out := make([]byte, 0, len(chars))
	start := 0
	for start < len(chars) {
		end := start + 1
		for end < len(chars) && chars[end] == chars[start] {
			end++
		}
		out = append(out, chars[start])
		if runLen := end - start; runLen > 1 {
			out = strconv.AppendInt(out, int64(runLen), 10)
		}
		start = end
	}
	return out
}

func assertCompressed(t *testing.T, fnName string, input, buf []byte, got int, err error, wantPrefix []byte) {
	t.Helper()
	inDesc := formatBytesPreview(input)
	if err != nil {
		t.Errorf("%s(%s) error = %v, want nil", fnName, inDesc, err)
		return
	}
	if got < 0 || got > len(buf) {
		t.Fatalf("%s(%s) length = %d, want within [0, %d]", fnName, inDesc, got, len(buf))
	}
	wantLen := len(wantPrefix)
	if got != wantLen {
		t.Errorf("%s(%s) length = %d, want %d", fnName, inDesc, got, wantLen)
	}
	if !slices.Equal(buf[:got], wantPrefix) {
		t.Errorf("%s(%s) prefix = %s, want %s", fnName, inDesc, formatBytesPreview(buf[:got]), formatBytesPreview(wantPrefix))
	}
}

// Tier 1: Official LeetCode #443 canonical examples against both Compress and compress.
func TestStringCompression_CanonicalExamples(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name       string
		input      []byte
		wantPrefix []byte
	}{
		{
			name:       "example_1_consecutive_repeating_groups",
			input:      []byte{'a', 'a', 'b', 'b', 'c', 'c', 'c'},
			wantPrefix: []byte("a2b2c3"),
		},
		{
			name:       "example_2_single_character",
			input:      []byte{'a'},
			wantPrefix: []byte("a"),
		},
		{
			name:       "example_3_multi_digit_group_length",
			input:      []byte("abbbbbbbbbbbb"),
			wantPrefix: []byte("ab12"),
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()

			buf := slices.Clone(tc.input)
			got, err := Compress(buf)
			assertCompressed(t, "Compress", tc.input, buf, got, err, tc.wantPrefix)

			bufLC := slices.Clone(tc.input)
			gotLC := compress(bufLC)
			assertCompressed(t, "compress", tc.input, bufLC, gotLC, nil, tc.wantPrefix)
		})
	}
}

// Tier 2: Single byte, distinct runs, multi-digit boundaries, digits/symbols, non-contiguous groups, and empty input errors.
func TestStringCompression_BoundaryAndEdgeCases(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name       string
		input      []byte
		wantPrefix []byte
	}{
		{
			name:       "single_symbol_byte",
			input:      []byte{'#'},
			wantPrefix: []byte("#"),
		},
		{
			name:       "all_distinct_bytes",
			input:      []byte("abcdef"),
			wantPrefix: []byte("abcdef"),
		},
		{
			name:       "two_byte_group",
			input:      []byte("aa"),
			wantPrefix: []byte("a2"),
		},
		{
			name:       "count_nine_single_digit_max",
			input:      bytes.Repeat([]byte{'x'}, 9),
			wantPrefix: []byte("x9"),
		},
		{
			name:       "count_ten_two_digit_min",
			input:      bytes.Repeat([]byte{'x'}, 10),
			wantPrefix: []byte("x10"),
		},
		{
			name:       "count_twelve_two_digits",
			input:      bytes.Repeat([]byte{'m'}, 12),
			wantPrefix: []byte("m12"),
		},
		{
			name:       "count_hundred_three_digit_min",
			input:      bytes.Repeat([]byte{'q'}, 100),
			wantPrefix: []byte("q100"),
		},
		{
			name:       "ascii_digits_and_symbols",
			input:      []byte("111##"),
			wantPrefix: []byte("13#2"),
		},
		{
			name:       "digit_character_with_two_digit_count",
			input:      []byte("9999999999!$$$"),
			wantPrefix: []byte("910!$3"),
		},
		{
			name:       "non_contiguous_repeated_characters",
			input:      []byte("aabaa"),
			wantPrefix: []byte("a2ba2"),
		},
		{
			name:       "case_sensitive_letters",
			input:      []byte("aaAAaa"),
			wantPrefix: []byte("a2A2a2"),
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()

			buf := slices.Clone(tc.input)
			got, err := Compress(buf)
			assertCompressed(t, "Compress", tc.input, buf, got, err, tc.wantPrefix)

			bufLC := slices.Clone(tc.input)
			gotLC := compress(bufLC)
			assertCompressed(t, "compress", tc.input, bufLC, gotLC, nil, tc.wantPrefix)
		})
	}

	emptyCases := []struct {
		name  string
		input []byte
	}{
		{name: "nil_slice", input: nil},
		{name: "empty_slice", input: []byte{}},
	}

	for _, tc := range emptyCases {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()

			got, err := Compress(tc.input)
			if got != 0 {
				t.Errorf("Compress(%q) length = %d, want 0", tc.input, got)
			}
			if !errors.Is(err, ErrEmptyInput) {
				t.Errorf("Compress(%q) error = %v, want %v", tc.input, err, ErrEmptyInput)
			}

			if gotLC := compress(tc.input); gotLC != 0 {
				t.Errorf("compress(%q) length = %d, want 0", tc.input, gotLC)
			}
		})
	}
}

// Tier 3: Non-expansion invariant, sub-slice boundary confinement, and differential fuzzing.
func TestStringCompression_Invariants(t *testing.T) {
	t.Parallel()

	samples := [][]byte{
		[]byte("a"),
		[]byte("xyz"),
		[]byte("aaabbbccc"),
		[]byte("122333444455555"),
		[]byte("$$$%%%^^^&&&***((()))"),
		bytes.Repeat([]byte{'A'}, 99),
		bytes.Repeat([]byte{'B'}, 101),
	}

	const guardByte = byte('~')
	for _, sample := range samples {
		want := buildReferenceCompressed(sample)

		framed := make([]byte, len(sample)+4)
		framed[0], framed[1] = guardByte, guardByte
		copy(framed[2:2+len(sample)], sample)
		framed[len(framed)-2], framed[len(framed)-1] = guardByte, guardByte

		window := framed[2 : 2+len(sample) : 2+len(sample)]
		got, err := Compress(window)
		assertCompressed(t, "Compress", sample, window, got, err, want)
		if got > len(sample) {
			t.Errorf("Compress(%q) length = %d, want <= %d", sample, got, len(sample))
		}
		if framed[0] != guardByte || framed[1] != guardByte || framed[len(framed)-2] != guardByte || framed[len(framed)-1] != guardByte {
			t.Errorf("Compress(%q) mutated bytes outside slice window: got %q, want guard %q intact", sample, framed, guardByte)
		}

		bufLC := slices.Clone(sample)
		gotLC := compress(bufLC)
		assertCompressed(t, "compress", sample, bufLC, gotLC, nil, want)
	}
}

func FuzzCompress(f *testing.F) {
	f.Add([]byte("aabbccc"))
	f.Add([]byte("a"))
	f.Add([]byte("abbbbbbbbbbbb"))
	f.Add([]byte("111##"))
	f.Add([]byte("aabaa"))
	f.Add(bytes.Repeat([]byte{'k'}, 100))

	f.Fuzz(func(t *testing.T, raw []byte) {
		if len(raw) == 0 {
			got, err := Compress(nil)
			if got != 0 || !errors.Is(err, ErrEmptyInput) {
				t.Fatalf("Compress(nil) = (%d, %v), want (0, %v)", got, err, ErrEmptyInput)
			}
			return
		}

		const maxConstraintLen = 2000
		const minPrintable = byte('!')
		const maxPrintable = byte('~')
		const printableCount = byte(maxPrintable - minPrintable + 1)

		n := min(len(raw), maxConstraintLen)
		input := make([]byte, n)
		for i := range n {
			b := raw[i]
			if b >= minPrintable && b <= maxPrintable {
				input[i] = b
			} else {
				input[i] = minPrintable + (b % printableCount)
			}
		}

		want := buildReferenceCompressed(input)

		buf := slices.Clone(input)
		got, err := Compress(buf)
		if err != nil {
			t.Fatalf("Compress(%q) error = %v, want nil", input, err)
		}
		if got < 0 || got > len(buf) {
			t.Fatalf("Compress(%q) length = %d, want within [0, %d]", input, got, len(buf))
		}
		if got > len(input) {
			t.Fatalf("Compress(%q) length = %d, want <= %d", input, got, len(input))
		}
		if got != len(want) || !slices.Equal(buf[:got], want) {
			t.Fatalf("Compress(%q) = (%d, %q), want (%d, %q)", input, got, buf[:got], len(want), want)
		}

		bufLC := slices.Clone(input)
		gotLC := compress(bufLC)
		if gotLC < 0 || gotLC > len(bufLC) {
			t.Fatalf("compress(%q) length = %d, want within [0, %d]", input, gotLC, len(bufLC))
		}
		if gotLC != len(want) || !slices.Equal(bufLC[:gotLC], want) {
			t.Fatalf("compress(%q) = (%d, %q), want (%d, %q)", input, gotLC, bufLC[:gotLC], len(want), want)
		}
	})
}

// Tier 4: Maximum constraint stress tests (N = 2000) and B.Loop allocation-aware benchmark.
func TestStringCompression_Stress(t *testing.T) {
	t.Parallel()

	const maxConstraintLen = 2000

	singleRun := bytes.Repeat([]byte{'z'}, maxConstraintLen)
	wantSingleRun := []byte("z2000")

	const pairCount = maxConstraintLen / 2
	pairs := make([]byte, 0, maxConstraintLen)
	wantPairs := make([]byte, 0, maxConstraintLen)
	for i := range pairCount {
		ch := byte('a' + (i % 26))
		pairs = append(pairs, ch, ch)
		wantPairs = append(wantPairs, ch, '2')
	}

	bufSingle := slices.Clone(singleRun)
	bufSingleLC := slices.Clone(singleRun)
	bufPairs := slices.Clone(pairs)
	bufPairsLC := slices.Clone(pairs)

	start := time.Now()
	gotSingle, errSingle := Compress(bufSingle)
	gotSingleLC := compress(bufSingleLC)
	gotPairs, errPairs := Compress(bufPairs)
	gotPairsLC := compress(bufPairsLC)
	elapsed := time.Since(start)

	assertCompressed(t, "Compress", singleRun, bufSingle, gotSingle, errSingle, wantSingleRun)
	assertCompressed(t, "compress", singleRun, bufSingleLC, gotSingleLC, nil, wantSingleRun)
	assertCompressed(t, "Compress", pairs, bufPairs, gotPairs, errPairs, wantPairs)
	assertCompressed(t, "compress", pairs, bufPairsLC, gotPairsLC, nil, wantPairs)

	if elapsed > time.Second {
		t.Errorf("stress Compress(n=%d) elapsed = %v, want <= 1s", maxConstraintLen, elapsed)
	}
}

func BenchmarkCompress(b *testing.B) {
	const n = 2000
	template := make([]byte, 0, n)
	for len(template) < n {
		ch := byte('a' + (len(template)/16)%26)
		runLen := min(12, n-len(template))
		for range runLen {
			template = append(template, ch)
		}
	}
	buf := make([]byte, len(template))
	b.ReportAllocs()

	for b.Loop() {
		copy(buf, template)
		got, err := Compress(buf)
		if err != nil {
			b.Fatalf("Compress() error = %v, want nil", err)
		}
		benchmarkSink = got
	}
}
