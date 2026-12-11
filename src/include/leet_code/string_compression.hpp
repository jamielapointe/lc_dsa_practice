/// @file string_compression.hpp
/// @brief 443. String Compression (Medium)
///
/// https://leetcode.com/problems/string-compression/
///
/// Given an array of characters `chars`, compress it using the following
/// algorithm:
///
/// Begin with an empty string `s`. For each group of consecutive repeating
/// characters in `chars`:
/// * If the group's length is `1`, append the character to `s`.
/// * Otherwise, append the character followed by the group's length.
///
/// The compressed string `s` should not be returned separately, but instead, be
/// stored in the input character array `chars`. Note that group lengths that
/// are `10` or longer will be split into multiple characters in `chars`.
///
/// After you are done modifying the input array, return the new length of the
/// array.
///
/// You must write an algorithm that uses only constant extra space.
///
/// Note: The characters in the array beyond the returned length do not matter
/// and should be ignored.
///
/// **Example 1:**
///
/// Input: `chars = ["a","a","b","b","c","c","c"]`
/// Output: Return `6`, and the first `6` characters of the input array should
/// be: `["a","2","b","2","c","3"]`
/// Explanation: The groups are `"aa"`, `"bb"`, and `"ccc"`. This compresses to
/// `"a2b2c3"`.
///
/// **Example 2:**
///
/// Input: `chars = ["a"]`
/// Output: Return `1`, and the first character of the input array should be:
/// `["a"]`
/// Explanation: The only group is `"a"`, which remains uncompressed since it's
/// a single character.
///
/// **Example 3:**
///
/// Input: `chars = ["a","b","b","b","b","b","b","b","b","b","b","b","b"]`
/// Output: Return `4`, and the first `4` characters of the input array should
/// be: `["a","b","1","2"]`.
/// Explanation: The groups are `"a"` and `"bbbbbbbbbbbb"`. This compresses to
/// `"ab12"`.
///
/// **Constraints:**
///
/// * `1 <= chars.length <= 2000`
/// * `chars[i]` is a lowercase English letter, uppercase English letter, digit,
///   or symbol.
///
/// **Target Complexity:**
/// * Time: `O(n)`
/// * Auxiliary Space: `O(1)` (in-place compression, zero heap allocation)
///
/// **Ownership & Memory Notes:**
/// * `string_compression` mutates the non-owning `std::span<char>` view in
///   place and writes the compressed representation into `chars[0 .. new_len)`.
/// * Elements in `chars.subspan(new_len)` beyond the returned length are
///   unspecified and ignored by callers.
/// * `Solution::compress` is a thin LeetCode compatibility wrapper delegating
///   to `string_compression` without throwing exceptions.

#pragma once

#include <cstddef>
#include <cstdint>
#include <expected>
#include <span>
#include <vector>

namespace leet_code {

/// @brief Error codes returned by `string_compression`.
enum class StringCompressionError : uint8_t {
  /// Input sequence is empty (`chars.empty()`), violating `1 <= chars.size()`.
  kEmptyInput,
};

/// @brief Compresses consecutive repeating character groups in place inside
/// `chars`.
///
/// Contract and preconditions:
/// - If `chars.empty()`, returns
///   `std::unexpected{StringCompressionError::kEmptyInput}` without mutating
///   storage.
/// - Otherwise, writes the run-length compressed representation into the
///   leading prefix of `chars` using `O(1)` auxiliary space (zero dynamic heap
///   allocation) and returns the compressed prefix length `new_len`
///   (`1 <= new_len <= chars.size()`).
/// - Group counts equal to `1` emit only the character; group counts `>= 2`
///   emit the character followed by each base-10 digit of the group length.
/// - Trailing slots `chars.subspan(new_len)` are unspecified and ignored.
///
/// @param chars Mutable contiguous view of characters to compress in place.
/// @return Compressed prefix length `new_len` (`1 <= new_len <= chars.size()`)
///         on success, or a `StringCompressionError` on empty input.
[[nodiscard]] auto string_compression(std::span<char> chars)
    -> std::expected<size_t, StringCompressionError>;

/// @brief Official LeetCode #443 Solution API wrapper.
class Solution {
 public:
  /// @brief Compresses `chars` in place and returns the compressed prefix
  /// length.
  ///
  /// Delegates to `leet_code::string_compression(chars)` and returns `0`
  /// without throwing if `string_compression` returns an error (such as empty
  /// input) or if the compressed length exceeds `INT_MAX`.
  ///
  /// @param chars Mutable vector of characters (`1 <= chars.size() <= 2000`).
  /// @return New compressed length (`0` on error).
  [[nodiscard]] auto compress(std::vector<char>& chars) -> int;
};

}  // namespace leet_code
