// Package stringcompression solves LeetCode #443: String Compression (Medium).
//
// URL: https://leetcode.com/problems/string-compression/
// Difficulty: Medium
//
// Given an array of characters chars, compress it using the following
// algorithm:
//
// Begin with an empty string s. For each group of consecutive repeating
// characters in chars:
//   - If the group's length is 1, append the character to s.
//   - Otherwise, append the character followed by the group's length.
//
// The compressed string s should not be returned separately, but instead, be
// stored in the input character array chars. Note that group lengths that are
// 10 or longer will be split into multiple characters in chars.
//
// After you are done modifying the input array, return the new length of the
// array. Elements in chars beyond the returned length do not matter and should
// be ignored.
//
// Constraints:
//   - 1 <= chars.length <= 2000
//   - chars[i] is a lowercase English letter, uppercase English letter, digit,
//     or symbol.
//
// Target complexity: O(n) time, O(1) auxiliary space.
package stringcompression

import (
	"errors"
	"strconv"
)

// ErrEmptyInput reports that the input character slice is empty.
var ErrEmptyInput = errors.New("stringcompression: empty input")

// Compress compresses consecutive repeating characters in chars in place and
// returns the compressed prefix length. It returns an error wrapping
// ErrEmptyInput when len(chars) == 0.
func Compress(chars []byte) (int, error) {
	if len(chars) == 0 {
		return 0, ErrEmptyInput
	}

	n := len(chars)
	readIdx := 0
	writeIdx := 0
	for readIdx < n {
		ch := chars[readIdx]
		runStart := readIdx
		for readIdx < n && chars[readIdx] == ch {
			readIdx++
		}
		runLen := readIdx - runStart

		chars[writeIdx] = ch
		writeIdx++
		if runLen > 1 {
			written := strconv.AppendInt(chars[writeIdx:writeIdx:readIdx], int64(runLen), 10)
			writeIdx += len(written)
		}
	}
	return writeIdx, nil
}

// compress implements the official LeetCode #443 Go function signature by
// delegating to Compress.
func compress(chars []byte) int {
	n, err := Compress(chars)
	if err != nil {
		return 0
	}
	return n
}
