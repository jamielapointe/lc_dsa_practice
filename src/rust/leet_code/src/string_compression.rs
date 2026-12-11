//! LeetCode #443: String Compression (Medium).
//!
//! URL: <https://leetcode.com/problems/string-compression/>
//!
//! # Problem Description
//!
//! Given an array of characters `chars`, compress it using the following
//! algorithm:
//!
//! Begin with an empty string `s`. For each group of **consecutive repeating
//! characters** in `chars`:
//!
//! - If the group's length is `1`, append the character to `s`.
//! - Otherwise, append the character followed by the group's length.
//!
//! The compressed string `s` should not be returned separately, but instead, be
//! stored **in the input character array `chars`**. Note that group lengths
//! that are `10` or longer will be split into multiple characters in `chars`.
//!
//! After you are done **modifying the input array**, return the new length of
//! the array.
//!
//! You must write an algorithm that uses only constant extra space.
//!
//! Note: The characters in the array beyond the returned length do not matter
//! and should be ignored.
//!
//! # Examples
//!
//! 1. `chars = ['a', 'a', 'b', 'b', 'c', 'c', 'c']` -> `6`,
//!    `chars[..6] == ['a', '2', 'b', '2', 'c', '3']`
//! 2. `chars = ['a']` -> `1`, `chars[..1] == ['a']`
//! 3. `chars = ['a', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b']`
//!    -> `4`, `chars[..4] == ['a', 'b', '1', '2']`
//!
//! # Constraints
//!
//! - `1 <= chars.length <= 2000`
//! - `chars[i]` is a lowercase English letter, uppercase English letter, digit,
//!   or symbol.
//!
//! # Complexity Target
//!
//! - Time: `O(n)` single read/write two-pointer pass over `chars`
//! - Auxiliary space: `O(1)` in-place with zero heap allocation
//!
//! # Preconditions
//!
//! - `chars` must contain at least one character (`!chars.is_empty()`).
//! - An empty slice causes [`compress_chars`] to return
//!   `Err(StringCompressionError::EmptyInput)`, while [`Solution::compress`]
//!   maps errors to `0` and leaves `chars` unmodified.
//! - Elements at `chars[new_len..]` beyond the returned compressed length are
//!   unspecified and must be ignored by callers.

/// Errors that may occur during the evaluation of [`compress_chars`].
#[must_use]
#[non_exhaustive]
#[derive(Clone, Debug, Eq, PartialEq, thiserror::Error)]
pub enum StringCompressionError {
    /// Input character slice is empty (`chars.is_empty()`), violating `1 <= chars.len()`.
    #[error("input character slice must not be empty")]
    EmptyInput,
}

/// Compresses consecutive repeating character groups in `chars` in place and
/// returns the new compressed prefix length.
///
/// Groups of length `1` write only the character; groups of length `>= 2` write
/// the character followed by the decimal digits of the group length. Elements
/// beyond the returned length `k` (`chars[k..]`) are unspecified.
///
/// # Errors
///
/// Returns [`StringCompressionError::EmptyInput`] if `chars` is empty.
///
/// # Examples
///
/// ```
/// # fn main() -> Result<(), Box<dyn std::error::Error>> {
/// use leet_code::string_compression::compress_chars;
///
/// let mut chars = ['a', 'a', 'b', 'b', 'c', 'c', 'c'];
/// let new_len = compress_chars(&mut chars)?;
/// assert_eq!(new_len, 6);
/// assert_eq!(&chars[..new_len], &['a', '2', 'b', '2', 'c', '3']);
/// # Ok(())
/// # }
/// ```
pub fn compress_chars(chars: &mut [char]) -> Result<usize, StringCompressionError> {
    if chars.is_empty() {
        return Err(StringCompressionError::EmptyInput);
    }

    let len = chars.len();
    let mut read_idx = 0usize;
    let mut write_idx = 0usize;

    while read_idx < len {
        let current = chars[read_idx];
        let run_start = read_idx;
        while read_idx < len && chars[read_idx] == current {
            read_idx += 1;
        }
        let run_len = read_idx - run_start;

        chars[write_idx] = current;
        write_idx += 1;

        if run_len > 1 {
            let mut count = run_len;
            let digits_start = write_idx;
            while count > 0 {
                let digit = u8::try_from(count % 10).unwrap_or(0);
                chars[write_idx] = char::from(b'0' + digit);
                write_idx += 1;
                count /= 10;
            }
            chars[digits_start..write_idx].reverse();
        }
    }

    Ok(write_idx)
}

/// LeetCode compatibility wrapper matching the official method signature.
pub struct Solution;

impl Solution {
    /// LeetCode submission entrypoint.
    ///
    /// Delegates to [`compress_chars`]. Empty inputs return `0`.
    ///
    /// # Panics
    ///
    /// This function never panics; errors or integer conversion failures return `0`.
    #[must_use]
    #[expect(
        clippy::ptr_arg,
        reason = "Matches official LeetCode &mut Vec<char> signature"
    )]
    pub fn compress(chars: &mut Vec<char>) -> i32 {
        compress_chars(chars).map_or(0, |len| i32::try_from(len).unwrap_or(0))
    }
}
