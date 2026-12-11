"""Tests for ``leet_code.string_compression`` (4-tier layout)."""

import itertools
import random
import time
from collections import UserList

import pytest
from hypothesis import given
from hypothesis import strategies as st

from leet_code.string_compression import Solution, compress_chars


_PRINTABLE_ASCII_CHARS = st.characters(min_codepoint=33, max_codepoint=126)
_NON_DIGIT_ASCII_CHARS = st.sampled_from([
    chr(code) for code in range(33, 127) if not ("0" <= chr(code) <= "9")
])


def _reference_rle(chars: list[str]) -> list[str]:
    """Builds the expected compressed character list via ``itertools.groupby``.

    Args:
        chars: Non-empty list of single-character strings.

    Returns:
        New list representing the run-length encoded character sequence.
    """
    out: list[str] = []
    for ch, group in itertools.groupby(chars):
        count = sum(1 for _ in group)
        out.append(ch)
        if count > 1:
            out.extend(str(count))
    return out


def _decode_non_digit_rle(compressed: list[str]) -> list[str]:
    """Reconstructs the original character list when input symbols exclude digits.

    Args:
        compressed: Compressed character slice whose original alphabet has no digits.

    Returns:
        Expanded list of single-character strings.
    """
    decoded: list[str] = []
    idx = 0
    total = len(compressed)
    while idx < total:
        symbol = compressed[idx]
        idx += 1
        digits: list[str] = []
        while idx < total and compressed[idx].isdigit():
            digits.append(compressed[idx])
            idx += 1
        repeat = int("".join(digits)) if digits else 1
        decoded.extend([symbol] * repeat)
    return decoded


# ---------------------------------------------------------------------------
# Tier 1: Canonical feature coverage (official LeetCode examples)
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_chars", "expected_len", "expected_prefix"),
    [
        (
            ("a", "a", "b", "b", "c", "c", "c"),
            6,
            ["a", "2", "b", "2", "c", "3"],
        ),
        (
            ("a",),
            1,
            ["a"],
        ),
        (
            ("a", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b"),
            4,
            ["a", "b", "1", "2"],
        ),
    ],
)
def test_canonical_examples_compress_chars(
    raw_chars: tuple[str, ...],
    expected_len: int,
    expected_prefix: list[str],
) -> None:
    """Official LeetCode #443 examples compress in-place via compress_chars."""
    chars = list(raw_chars)
    original_id = id(chars)

    k = compress_chars(chars)

    assert id(chars) == original_id
    assert k == expected_len
    assert list(chars[:k]) == expected_prefix


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_chars", "expected_len", "expected_prefix"),
    [
        (
            ("a", "a", "b", "b", "c", "c", "c"),
            6,
            ["a", "2", "b", "2", "c", "3"],
        ),
        (
            ("a",),
            1,
            ["a"],
        ),
        (
            ("a", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b", "b"),
            4,
            ["a", "b", "1", "2"],
        ),
    ],
)
def test_canonical_examples_solution_wrapper(
    raw_chars: tuple[str, ...],
    expected_len: int,
    expected_prefix: list[str],
) -> None:
    """Official LeetCode #443 examples compress in-place via Solution().compress."""
    chars = list(raw_chars)
    original_id = id(chars)

    k = Solution().compress(chars)

    assert id(chars) == original_id
    assert k == expected_len
    assert list(chars[:k]) == expected_prefix


# ---------------------------------------------------------------------------
# Tier 2: Boundary, corner, edge, and precondition cases
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_chars", "expected_len", "expected_prefix"),
    [
        (("z",), 1, ["z"]),
        (("Z",), 1, ["Z"]),
        (("0",), 1, ["0"]),
        (("#",), 1, ["#"]),
        (("a", "b", "c"), 3, ["a", "b", "c"]),
        (("x", "y", "z", "w"), 4, ["x", "y", "z", "w"]),
        (("a", "a"), 2, ["a", "2"]),
        (("q", "q", "r"), 3, ["q", "2", "r"]),
        (("r", "q", "q"), 3, ["r", "q", "2"]),
    ],
)
def test_single_distinct_and_two_char_boundaries(
    raw_chars: tuple[str, ...],
    expected_len: int,
    expected_prefix: list[str],
) -> None:
    """Single characters, all-distinct sequences, and 2-char runs compress properly."""
    chars_fn = list(raw_chars)
    k_fn = compress_chars(chars_fn)
    assert k_fn == expected_len
    assert list(chars_fn[:k_fn]) == expected_prefix

    chars_sol = list(raw_chars)
    k_sol = Solution().compress(chars_sol)
    assert k_sol == expected_len
    assert list(chars_sol[:k_sol]) == expected_prefix


@pytest.mark.unit
@pytest.mark.parametrize(
    ("symbol", "run_length", "expected_prefix"),
    [
        ("a", 9, ["a", "9"]),
        ("a", 10, ["a", "1", "0"]),
        ("a", 12, ["a", "1", "2"]),
        ("b", 99, ["b", "9", "9"]),
        ("a", 100, ["a", "1", "0", "0"]),
        ("m", 999, ["m", "9", "9", "9"]),
        ("m", 1000, ["m", "1", "0", "0", "0"]),
    ],
)
def test_multi_digit_run_length_boundaries(
    symbol: str,
    run_length: int,
    expected_prefix: list[str],
) -> None:
    """Digit-count boundaries (9, 10, 12, 99, 100, 999, 1000) split into char digits."""
    expected_len = len(expected_prefix)

    chars_fn = [symbol] * run_length
    k_fn = compress_chars(chars_fn)
    assert k_fn == expected_len
    assert list(chars_fn[:k_fn]) == expected_prefix

    chars_sol = [symbol] * run_length
    k_sol = Solution().compress(chars_sol)
    assert k_sol == expected_len
    assert list(chars_sol[:k_sol]) == expected_prefix


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_chars", "expected_len", "expected_prefix"),
    [
        (
            ("1", "1", "1", "#", "#"),
            4,
            ["1", "3", "#", "2"],
        ),
        (
            ("9", "9", "9", "9", "9", "9", "9", "9", "9", "9", "0"),
            4,
            ["9", "1", "0", "0"],
        ),
        (
            ("!", "@", "@", "$", "$", "$", " ", " "),
            7,
            ["!", "@", "2", "$", "3", " ", "2"],
        ),
        (
            ("a", "a", "A", "A", "A"),
            4,
            ["a", "2", "A", "3"],
        ),
    ],
)
def test_digit_symbol_and_case_sensitive_characters(
    raw_chars: tuple[str, ...],
    expected_len: int,
    expected_prefix: list[str],
) -> None:
    """Digit characters, ASCII symbols, spaces, and case distinctions stay distinct."""
    chars_fn = list(raw_chars)
    k_fn = compress_chars(chars_fn)
    assert k_fn == expected_len
    assert list(chars_fn[:k_fn]) == expected_prefix

    chars_sol = list(raw_chars)
    k_sol = Solution().compress(chars_sol)
    assert k_sol == expected_len
    assert list(chars_sol[:k_sol]) == expected_prefix


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_chars", "expected_len", "expected_prefix"),
    [
        (
            ("a", "a", "b", "a", "a"),
            5,
            ["a", "2", "b", "a", "2"],
        ),
        (
            ("a", "b", "a", "b", "a"),
            5,
            ["a", "b", "a", "b", "a"],
        ),
        (
            tuple(["x"] * 10 + ["y"] + ["x"] * 10),
            7,
            ["x", "1", "0", "y", "x", "1", "0"],
        ),
    ],
)
def test_alternating_and_non_adjacent_repeated_groups(
    raw_chars: tuple[str, ...],
    expected_len: int,
    expected_prefix: list[str],
) -> None:
    """Non-adjacent groups of the same character are encoded separately, not merged."""
    chars_fn = list(raw_chars)
    k_fn = compress_chars(chars_fn)
    assert k_fn == expected_len
    assert list(chars_fn[:k_fn]) == expected_prefix

    chars_sol = list(raw_chars)
    k_sol = Solution().compress(chars_sol)
    assert k_sol == expected_len
    assert list(chars_sol[:k_sol]) == expected_prefix


@pytest.mark.unit
def test_accepts_generic_mutable_sequence() -> None:
    """Idiomatic compress_chars accepts any MutableSequence[str] such as UserList."""
    seq: UserList[str] = UserList(["c", "c", "c", "d", "e", "e"])
    k = compress_chars(seq)
    assert k == 5
    assert list(seq[:k]) == ["c", "3", "d", "e", "2"]


@pytest.mark.unit
def test_empty_input_raises_value_error() -> None:
    """Empty character sequences raise ValueError on both public entry points."""
    empty_fn: list[str] = []
    with pytest.raises(ValueError, match=r".+"):
        compress_chars(empty_fn)
    assert empty_fn == []

    empty_sol: list[str] = []
    with pytest.raises(ValueError, match=r".+"):
        Solution().compress(empty_sol)
    assert empty_sol == []


@pytest.mark.unit
@pytest.mark.parametrize(
    "invalid_chars",
    [
        ("ab",),
        ("a", "bc", "d"),
        ("",),
        ("a", "", "a"),
        ("xyz", "xyz"),
    ],
)
def test_non_single_character_elements_raise_value_error(
    invalid_chars: tuple[str, ...],
) -> None:
    """Elements with len(ch) != 1 raise ValueError on both public entry points."""
    chars_fn = list(invalid_chars)
    with pytest.raises(ValueError, match=r".+"):
        compress_chars(chars_fn)

    chars_sol = list(invalid_chars)
    with pytest.raises(ValueError, match=r".+"):
        Solution().compress(chars_sol)


# ---------------------------------------------------------------------------
# Tier 3: Invariants (Hypothesis property-based tests & differential oracle)
# ---------------------------------------------------------------------------


@pytest.mark.unit
@given(raw=st.lists(_PRINTABLE_ASCII_CHARS, min_size=1, max_size=120))
def test_hypothesis_differential_rle_and_non_expansion(raw: list[str]) -> None:
    """Compressed output never exceeds len(chars) and matches reference RLE."""
    expected = _reference_rle(raw)
    original_len = len(raw)

    chars_fn = list(raw)
    fn_id = id(chars_fn)
    k_fn = compress_chars(chars_fn)
    assert id(chars_fn) == fn_id
    assert 1 <= k_fn <= original_len
    assert k_fn == len(expected)
    assert list(chars_fn[:k_fn]) == expected

    chars_sol = list(raw)
    sol_id = id(chars_sol)
    k_sol = Solution().compress(chars_sol)
    assert id(chars_sol) == sol_id
    assert 1 <= k_sol <= original_len
    assert k_sol == len(expected)
    assert list(chars_sol[:k_sol]) == expected


@pytest.mark.unit
@given(raw=st.lists(_NON_DIGIT_ASCII_CHARS, min_size=1, max_size=120))
def test_hypothesis_round_trip_on_non_digit_alphabet(raw: list[str]) -> None:
    """Compressing non-digit ASCII characters decodes losslessly back to input."""
    chars = list(raw)
    k = compress_chars(chars)

    assert 1 <= k <= len(raw)
    assert _decode_non_digit_rle(list(chars[:k])) == raw


@pytest.mark.unit
def test_deterministic_seeded_rle_equivalence() -> None:
    """Seeded PRNG cases with high repetition and multi-digit runs match RLE oracle."""
    rng = random.Random(443)
    alphabets = (
        ("a", "b"),
        ("1", "2", "#"),
        tuple("abcABC019!@"),
    )
    for case_idx in range(40):
        alphabet = alphabets[case_idx % len(alphabets)]
        raw: list[str] = []
        for _ in range(rng.randint(1, 25)):
            ch = rng.choice(alphabet)
            run_len = rng.choice((1, 1, 2, 3, 9, 10, 11, 15, 25))
            raw.extend([ch] * run_len)

        expected = _reference_rle(raw)

        chars_fn = list(raw)
        k_fn = compress_chars(chars_fn)
        assert k_fn == len(expected)
        assert list(chars_fn[:k_fn]) == expected

        chars_sol = list(raw)
        k_sol = Solution().compress(chars_sol)
        assert k_sol == len(expected)
        assert list(chars_sol[:k_sol]) == expected


# ---------------------------------------------------------------------------
# Tier 4: Stress workloads and online-judge simulation
# ---------------------------------------------------------------------------


@pytest.mark.stress
def test_max_constraint_all_identical_2000_chars() -> None:
    """Max constraint N=2000 identical chars compresses to ['x','2','0','0','0']."""
    n = 2000
    expected_prefix = ["x", "2", "0", "0", "0"]

    chars_fn = ["x"] * n
    start = time.perf_counter()
    k_fn = compress_chars(chars_fn)
    elapsed_fn = time.perf_counter() - start

    assert k_fn == 5
    assert list(chars_fn[:k_fn]) == expected_prefix
    assert elapsed_fn < 0.5

    chars_sol = ["x"] * n
    start = time.perf_counter()
    k_sol = Solution().compress(chars_sol)
    elapsed_sol = time.perf_counter() - start

    assert k_sol == 5
    assert list(chars_sol[:k_sol]) == expected_prefix
    assert elapsed_sol < 0.5


@pytest.mark.stress
def test_max_constraint_1000_pairs_and_2000_alternating() -> None:
    """Max constraint N=2000 1000-pair and alternating inputs stay fast and exact."""
    pairs_input = [
        ch for idx in range(1000) for ch in (("a" if idx % 2 == 0 else "b"),) * 2
    ]
    pairs_expected = [
        token for idx in range(1000) for token in (("a" if idx % 2 == 0 else "b"), "2")
    ]

    chars_pairs_fn = list(pairs_input)
    start = time.perf_counter()
    k_pairs_fn = compress_chars(chars_pairs_fn)
    elapsed_pairs = time.perf_counter() - start

    assert k_pairs_fn == 2000
    assert list(chars_pairs_fn[:k_pairs_fn]) == pairs_expected
    assert elapsed_pairs < 0.5

    chars_pairs_sol = list(pairs_input)
    k_pairs_sol = Solution().compress(chars_pairs_sol)
    assert k_pairs_sol == 2000
    assert list(chars_pairs_sol[:k_pairs_sol]) == pairs_expected

    alt_input = ["a" if idx % 2 == 0 else "b" for idx in range(2000)]
    chars_alt = list(alt_input)
    start = time.perf_counter()
    k_alt = compress_chars(chars_alt)
    elapsed_alt = time.perf_counter() - start

    assert k_alt == 2000
    assert list(chars_alt[:k_alt]) == alt_input
    assert elapsed_alt < 0.5


@pytest.mark.stress
def test_large_linear_time_guard() -> None:
    """Large N=50,000 multi-run workload finishes well within a linear-time budget."""
    raw = [ch for idx in range(5000) for ch in (chr(97 + (idx % 26)),) * 10]
    expected = [
        token for idx in range(5000) for token in (chr(97 + (idx % 26)), "1", "0")
    ]

    chars = list(raw)
    start = time.perf_counter()
    k = compress_chars(chars)
    elapsed = time.perf_counter() - start

    assert k == len(expected)
    assert list(chars[:k]) == expected
    assert elapsed < 1.0
