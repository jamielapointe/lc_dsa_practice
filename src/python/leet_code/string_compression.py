"""LeetCode #443: String Compression (Medium).

URL: https://leetcode.com/problems/string-compression/

Given an array of characters ``chars``, compress it using the following algorithm:

Begin with an empty string ``s``. For each group of consecutive repeating characters
in ``chars``:

* If the group's length is ``1``, append the character to ``s``.
* Otherwise, append the character followed by the group's length.

The compressed string ``s`` should not be returned separately, but instead, be stored
in the input character array ``chars``. Note that group lengths that are ``10`` or
longer will be split into multiple characters in ``chars``.

After you are done modifying the input array, return the new length of the array.

You must write an algorithm that uses only constant extra space.

Note: The characters in the array beyond the returned length do not matter and should
be ignored.

Examples:
    1. ``chars = ["a", "a", "b", "b", "c", "c", "c"]``
       -> ``6``, ``chars[:6] == ["a", "2", "b", "2", "c", "3"]``
    2. ``chars = ["a"]`` -> ``1``, ``chars[:1] == ["a"]``
    3. ``chars = ["a", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b"]``
       -> ``4``, ``chars[:4] == ["a", "b", "1", "2"]``

Constraints:
    * ``1 <= len(chars) <= 2000``
    * ``chars[i]`` is a lowercase English letter, uppercase English letter, digit, or
      symbol.

Complexity: O(n) time, O(1) auxiliary space (in-place mutation of ``chars``).
"""

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import MutableSequence


def compress_chars(
    chars: MutableSequence[str],
) -> int:
    """Compresses consecutive repeating character runs in ``chars`` in-place.

    Each maximal contiguous run of identical single-character strings is written back
    into ``chars`` as the character itself when the run length is ``1``, or the
    character followed by the decimal digits of the run length when the run length is
    ``2`` or greater. Elements in ``chars`` at or beyond the returned length are
    unspecified.

    Args:
        chars: Non-empty mutable sequence of single-character strings (each element
            must satisfy ``len(ch) == 1``) to compress in-place.

    Returns:
        The length ``k`` (``1 <= k <= len(chars)``) of the compressed prefix written
        into ``chars[:k]``.

    Raises:
        ValueError: If ``chars`` is empty (``len(chars) == 0``) or if any element
            ``ch`` in ``chars`` has ``len(ch) != 1``.

    Examples:
        >>> buf = ["a", "a", "b", "b", "c", "c", "c"]
        >>> k = compress_chars(buf)
        >>> (k, buf[:k])
        (6, ['a', '2', 'b', '2', 'c', '3'])
        >>> single = ["a"]
        >>> k = compress_chars(single)
        >>> (k, single[:k])
        (1, ['a'])
    """
    if not chars:
        msg = "Input sequence must not be empty."
        raise ValueError(msg)
    if any(len(ch) != 1 for ch in chars):
        msg = "Input sequence must contain only single-character strings."
        raise ValueError(msg)

    n = len(chars)
    read_idx = 0
    write_idx = 0
    while read_idx < n:
        ch = chars[read_idx]
        run_start = read_idx
        while read_idx < n and chars[read_idx] == ch:
            read_idx += 1
        run_length = read_idx - run_start
        chars[write_idx] = ch
        write_idx += 1
        if run_length > 1:
            for digit in str(run_length):
                chars[write_idx] = digit
                write_idx += 1
    return write_idx


class Solution:
    """LeetCode compatibility wrapper matching the official Python 3 signature."""

    def compress(  # ruff: ignore[unused-self] - Official LeetCode API.
        self,
        chars: list[str],
    ) -> int:
        """Compresses ``chars`` in-place and returns the compressed prefix length.

        Delegates directly to ``compress_chars`` and propagates any ``ValueError``
        raised on empty or multi-character inputs.

        Args:
            chars: Input list of single-character strings to compress in-place.

        Returns:
            The new compressed prefix length ``k`` stored in ``chars[:k]``.

        Examples:
            >>> buf = ["a", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b"]
            >>> k = Solution().compress(buf)
            >>> (k, buf[:k])
            (4, ['a', 'b', '1', '2'])
        """
        return compress_chars(chars)
