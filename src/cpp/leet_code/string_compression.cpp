#include "leet_code/string_compression.hpp"

#include <charconv>
#include <cstddef>
#include <expected>
#include <limits>
#include <span>
#include <vector>

namespace leet_code {

auto string_compression(std::span<char> chars)
    -> std::expected<size_t, StringCompressionError> {
  if (chars.empty()) {
    return std::unexpected{StringCompressionError::kEmptyInput};
  }

  const size_t n = chars.size();
  size_t read_idx = 0uz;
  size_t write_idx = 0uz;

  while (read_idx < n) {
    const char current = chars[read_idx];
    const size_t run_start = read_idx;
    while (read_idx < n && chars[read_idx] == current) {
      ++read_idx;
    }
    const size_t run_len = read_idx - run_start;

    chars[write_idx] = current;
    ++write_idx;

    if (run_len > 1uz) {
      char* const digit_begin = chars.data() + write_idx;
      char* const digit_limit = chars.data() + read_idx;
      const char* const digit_end =
          std::to_chars(digit_begin, digit_limit, run_len).ptr;
      write_idx = static_cast<size_t>(digit_end - chars.data());
    }
  }

  return write_idx;
}

// NOLINTNEXTLINE(readability-convert-member-functions-to-static): LeetCode API.
auto Solution::compress(std::vector<char>& chars) -> int {
  const auto result = string_compression(chars);
  if (!result.has_value() ||
      *result > static_cast<size_t>(std::numeric_limits<int>::max())) {
    return 0;
  }
  return static_cast<int>(*result);
}

}  // namespace leet_code
