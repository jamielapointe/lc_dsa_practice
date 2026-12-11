//! 4-Tier integration test suite for LeetCode #443: String Compression.

use std::time::{Duration, Instant};

use leet_code::string_compression::{Solution, StringCompressionError, compress_chars};

fn usize_to_i32(value: usize) -> i32 {
    let converted = i32::try_from(value);
    assert!(
        converted.is_ok(),
        "test length {value} does not fit into i32"
    );
    converted.unwrap_or(0)
}

fn assert_idiomatic_case(input: &[char], expected_prefix: &[char]) {
    let mut buf = input.to_vec();
    let res = compress_chars(&mut buf);
    assert_eq!(
        res,
        Ok(expected_prefix.len()),
        "compress_chars length mismatch for input={input:?}"
    );
    if let Ok(new_len) = res {
        assert!(
            new_len <= buf.len(),
            "compress_chars returned out-of-bounds length {new_len} > {} for input={input:?}",
            buf.len()
        );
        assert_eq!(
            &buf[..new_len],
            expected_prefix,
            "compress_chars prefix mismatch for input={input:?}"
        );
    }
}

fn assert_solution_case(input: &[char], expected_prefix: &[char]) {
    let mut vec = input.to_vec();
    let expected_len = usize_to_i32(expected_prefix.len());
    let got_len = Solution::compress(&mut vec);
    assert!(
        got_len >= 0,
        "Solution::compress returned negative length {got_len} for input={input:?}"
    );
    let got_len_usize = usize::try_from(got_len).unwrap_or(0);
    assert!(
        got_len_usize <= vec.len(),
        "Solution::compress returned out-of-bounds length {got_len_usize} > {} for input={input:?}",
        vec.len()
    );
    assert_eq!(
        (got_len, &vec[..got_len_usize]),
        (expected_len, expected_prefix),
        "Solution::compress mismatch for input={input:?}"
    );
}

fn assert_compress_case(input: &[char], expected_prefix: &[char]) {
    assert_idiomatic_case(input, expected_prefix);
    assert_solution_case(input, expected_prefix);
}

// ===========================================================================
// Tier 1: Canonical Examples
// ===========================================================================

#[test]
fn test_canonical_examples_idiomatic() {
    assert_idiomatic_case(
        &['a', 'a', 'b', 'b', 'c', 'c', 'c'],
        &['a', '2', 'b', '2', 'c', '3'],
    );
    assert_idiomatic_case(&['a'], &['a']);
    assert_idiomatic_case(
        &[
            'a', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b',
        ],
        &['a', 'b', '1', '2'],
    );
}

#[test]
fn test_canonical_examples_solution_wrapper() {
    assert_solution_case(
        &['a', 'a', 'b', 'b', 'c', 'c', 'c'],
        &['a', '2', 'b', '2', 'c', '3'],
    );
    assert_solution_case(&['a'], &['a']);
    assert_solution_case(
        &[
            'a', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b',
        ],
        &['a', 'b', '1', '2'],
    );
}

#[test]
fn test_canonical_subslice_in_place_no_reallocation() {
    let mut backing = ['#', '@', 'a', 'a', 'b', 'b', 'c', 'c', 'c', '$', '%'];
    let ptr_before = backing.as_ptr();

    let res = compress_chars(&mut backing[2..9]);
    assert_eq!(res, Ok(6));
    assert_eq!(backing.as_ptr(), ptr_before);
    assert_eq!(&backing[..2], &['#', '@']);
    assert_eq!(&backing[9..], &['$', '%']);
    if let Ok(new_len) = res {
        assert!(new_len <= 7);
        assert_eq!(&backing[2..2 + new_len], &['a', '2', 'b', '2', 'c', '3']);
    }
}

// ===========================================================================
// Tier 2: Boundary, Edge Cases & Preconditions
// ===========================================================================

#[test]
fn test_single_and_all_distinct_chars() {
    assert_compress_case(&['a'], &['a']);
    assert_compress_case(&['Z'], &['Z']);
    assert_compress_case(&['0'], &['0']);
    assert_compress_case(&['!'], &['!']);

    assert_compress_case(&['a', 'b'], &['a', 'b']);
    assert_compress_case(&['a', 'b', 'c'], &['a', 'b', 'c']);
    assert_compress_case(&['a', 'b', 'c', 'd', 'e'], &['a', 'b', 'c', 'd', 'e']);
    assert_compress_case(&['a', 'A', '1', '!'], &['a', 'A', '1', '!']);
}

#[test]
fn test_two_char_and_small_runs() {
    assert_compress_case(&['a', 'a'], &['a', '2']);
    assert_compress_case(&['a', 'b', 'b', 'c'], &['a', 'b', '2', 'c']);
    assert_compress_case(&['x', 'x', 'y', 'z', 'z'], &['x', '2', 'y', 'z', '2']);
    assert_compress_case(&['p', 'p', 'p', 'q', 'r', 'r'], &['p', '3', 'q', 'r', '2']);
}

#[test]
fn test_multi_digit_group_length_boundaries() {
    // Count = 9 (single-digit upper boundary) vs 10 (two-digit split boundary).
    assert_compress_case(&['a'; 9], &['a', '9']);
    assert_compress_case(&['a'; 10], &['a', '1', '0']);
    assert_compress_case(&['b'; 12], &['b', '1', '2']);

    // Count = 99 (two-digit upper boundary) vs 100 (three-digit split boundary).
    assert_compress_case(&vec!['c'; 99], &['c', '9', '9']);
    assert_compress_case(&vec!['d'; 100], &['d', '1', '0', '0']);

    // Count = 999 (three-digit upper boundary) vs 1000 (four-digit split boundary).
    assert_compress_case(&vec!['m'; 999], &['m', '9', '9', '9']);
    assert_compress_case(&vec!['n'; 1_000], &['n', '1', '0', '0', '0']);
}

#[test]
fn test_digits_symbols_and_case_sensitivity() {
    assert_compress_case(&['1', '1', '1', '!', '!'], &['1', '3', '!', '2']);
    assert_compress_case(&['9'; 10], &['9', '1', '0']);
    assert_compress_case(&['0', '0', '#', '#', '#', '@'], &['0', '2', '#', '3', '@']);
    assert_compress_case(&['a', 'a', 'A', 'A', 'A'], &['a', '2', 'A', '3']);
}

#[test]
fn test_non_contiguous_repeated_groups() {
    assert_compress_case(&['a', 'a', 'b', 'a', 'a'], &['a', '2', 'b', 'a', '2']);
    assert_compress_case(&['a', 'b', 'a', 'b', 'a'], &['a', 'b', 'a', 'b', 'a']);
    assert_compress_case(
        &['x', 'x', 'x', 'y', 'x', 'x', 'y', 'y'],
        &['x', '3', 'y', 'x', '2', 'y', '2'],
    );
}

#[test]
fn test_empty_input_error() {
    let mut empty_arr: [char; 0] = [];
    assert_eq!(
        compress_chars(&mut empty_arr),
        Err(StringCompressionError::EmptyInput),
        "empty slice must return StringCompressionError::EmptyInput"
    );

    let mut empty_vec: Vec<char> = Vec::new();
    assert_eq!(Solution::compress(&mut empty_vec), 0);
    assert_eq!(empty_vec, Vec::<char>::new());
}

// ===========================================================================
// Tier 3: Algebraic Invariants & Differential RLE Oracle
// ===========================================================================

struct XorShift64 {
    state: u64,
}

impl XorShift64 {
    const fn new(seed: u64) -> Self {
        Self {
            state: if seed == 0 {
                0x9e37_79b9_7f4a_7c15
            } else {
                seed
            },
        }
    }

    const fn next_u64(&mut self) -> u64 {
        let mut x = self.state;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.state = x;
        x
    }

    fn next_usize(&mut self, upper_exclusive: usize) -> usize {
        let span = u64::try_from(upper_exclusive).unwrap_or(1).max(1);
        usize::try_from(self.next_u64() % span).unwrap_or(0)
    }
}

fn reference_rle_oracle(input: &[char]) -> Vec<char> {
    let mut encoded = Vec::with_capacity(input.len());
    for group in input.chunk_by(|lhs, rhs| lhs == rhs) {
        if let Some(&ch) = group.first() {
            encoded.push(ch);
            if group.len() > 1 {
                encoded.extend(group.len().to_string().chars());
            }
        }
    }
    encoded
}

fn generate_random_chars(rng: &mut XorShift64, len: usize, mode: usize) -> Vec<char> {
    const NARROW: [char; 3] = ['a', 'b', 'c'];
    const DIGITS_SYMBOLS: [char; 8] = ['0', '1', '9', '!', '#', '@', 'A', 'z'];
    const WIDE_ASCII: &[u8; 36] = b"abcdefghijklmnopqrstuvwxyz0123456789";

    let mut out = Vec::with_capacity(len);
    match mode % 4 {
        0 => {
            // Burst generator producing multi-digit runs (lengths 1..=28).
            while out.len() < len {
                let ch = NARROW[rng.next_usize(NARROW.len())];
                let run = (rng.next_usize(28) + 1).min(len - out.len());
                out.extend(std::iter::repeat_n(ch, run));
            }
        }
        1 => {
            for _ in 0..len {
                out.push(NARROW[rng.next_usize(NARROW.len())]);
            }
        }
        2 => {
            for _ in 0..len {
                out.push(DIGITS_SYMBOLS[rng.next_usize(DIGITS_SYMBOLS.len())]);
            }
        }
        _ => {
            for _ in 0..len {
                let byte = WIDE_ASCII[rng.next_usize(WIDE_ASCII.len())];
                out.push(char::from(byte));
            }
        }
    }
    out
}

#[test]
fn test_differential_rle_oracle_and_non_expansion_invariant() {
    let mut rng = XorShift64::new(0x0443_cafe_babe_1234);

    for trial in 0_usize..300 {
        let len = match trial % 5 {
            0 => 1,
            1 => 2,
            _ => rng.next_usize(120) + 1,
        };
        let input = generate_random_chars(&mut rng, len, trial);
        let expected = reference_rle_oracle(&input);

        let mut buf = input.clone();
        let res = compress_chars(&mut buf);
        assert_eq!(
            res,
            Ok(expected.len()),
            "trial {trial} compress_chars length mismatch for len={len}"
        );
        if let Ok(new_len) = res {
            assert!(
                new_len >= 1 && new_len <= input.len(),
                "trial {trial} violated 1 <= new_len <= input.len() ({new_len} vs {})",
                input.len()
            );
            assert_eq!(
                &buf[..new_len],
                expected.as_slice(),
                "trial {trial} compress_chars prefix mismatch"
            );
        }

        assert_solution_case(&input, &expected);
    }
}

#[test]
fn test_disjoint_boundary_concatenation_homomorphism() {
    // When left.last() != right.first(), RLE(left ++ right) == RLE(left) ++ RLE(right).
    let mut rng = XorShift64::new(0x0443_dead_beef_9876);

    for trial in 0_usize..100 {
        let left_len = rng.next_usize(40) + 1;
        let right_len = rng.next_usize(40) + 1;
        let left = generate_random_chars(&mut rng, left_len, trial);
        let mut right = generate_random_chars(&mut rng, right_len, trial + 1);
        if left.last() == right.first() {
            right[0] = if right[0] == '~' { '!' } else { '~' };
        }

        let mut combined = Vec::with_capacity(left.len() + right.len());
        combined.extend_from_slice(&left);
        combined.extend_from_slice(&right);

        let mut left_buf = left;
        let mut right_buf = right;
        let left_res = compress_chars(&mut left_buf);
        let right_res = compress_chars(&mut right_buf);
        let combined_res = compress_chars(&mut combined);

        assert!(
            left_res.is_ok() && right_res.is_ok() && combined_res.is_ok(),
            "trial {trial} compress_chars returned unexpected error"
        );
        if let (Ok(l_len), Ok(r_len), Ok(c_len)) = (left_res, right_res, combined_res) {
            assert_eq!(
                c_len,
                l_len + r_len,
                "trial {trial} length additivity failed"
            );
            let mut stitched = Vec::with_capacity(l_len + r_len);
            stitched.extend_from_slice(&left_buf[..l_len]);
            stitched.extend_from_slice(&right_buf[..r_len]);
            assert_eq!(
                &combined[..c_len],
                stitched.as_slice(),
                "trial {trial} concatenation homomorphism failed"
            );
        }
    }
}

// ===========================================================================
// Tier 4: Stress & OJ Simulation
// ===========================================================================

#[test]
fn test_stress_max_constraint_2000_identical() {
    const N: usize = 2_000;
    const BUDGET: Duration = Duration::from_millis(500);
    const EXPECTED: [char; 5] = ['z', '2', '0', '0', '0'];

    let mut chars = vec!['z'; N];
    let start = Instant::now();
    let res = compress_chars(&mut chars);
    let elapsed = start.elapsed();

    assert_eq!(res, Ok(EXPECTED.len()));
    if let Ok(new_len) = res {
        assert!(new_len <= chars.len());
        assert_eq!(&chars[..new_len], &EXPECTED);
    }
    assert!(
        elapsed < BUDGET,
        "2000 identical chars took {elapsed:?}, exceeding {BUDGET:?}"
    );

    let mut vec = vec!['z'; N];
    let start_sol = Instant::now();
    let sol_len = Solution::compress(&mut vec);
    let elapsed_sol = start_sol.elapsed();
    let sol_usize = usize::try_from(sol_len).unwrap_or(0);
    assert!(sol_len >= 0 && sol_usize <= vec.len());
    assert_eq!((sol_len, &vec[..sol_usize]), (5, &EXPECTED[..]));
    assert!(
        elapsed_sol < BUDGET,
        "Solution::compress 2000 identical chars took {elapsed_sol:?}, exceeding {BUDGET:?}"
    );
}

#[test]
fn test_stress_max_constraint_1000_pairs_and_2000_alternating() {
    const BUDGET: Duration = Duration::from_millis(500);

    // 1. 1000 consecutive pairs (N = 2000 -> compressed len = 2000, zero slack).
    let pairs_input: Vec<char> = (0_usize..1_000)
        .flat_map(|i| {
            let ch = if i % 2 == 0 { 'a' } else { 'b' };
            [ch, ch]
        })
        .collect();
    let pairs_expected: Vec<char> = (0_usize..1_000)
        .flat_map(|i| {
            let ch = if i % 2 == 0 { 'a' } else { 'b' };
            [ch, '2']
        })
        .collect();

    let mut pairs_buf = pairs_input.clone();
    let start_pairs = Instant::now();
    let res_pairs = compress_chars(&mut pairs_buf);
    let elapsed_pairs = start_pairs.elapsed();
    assert_eq!(res_pairs, Ok(2_000));
    if let Ok(new_len) = res_pairs {
        assert!(new_len <= pairs_buf.len());
        assert_eq!(&pairs_buf[..new_len], pairs_expected.as_slice());
    }
    assert!(
        elapsed_pairs < BUDGET,
        "1000 pairs compression took {elapsed_pairs:?}, exceeding {BUDGET:?}"
    );
    assert_solution_case(&pairs_input, &pairs_expected);

    // 2. 2000 alternating single characters (N = 2000 -> compressed len = 2000).
    let alt_input: Vec<char> = (0_usize..2_000)
        .map(|i| if i % 2 == 0 { 'x' } else { 'y' })
        .collect();
    let mut alt_buf = alt_input.clone();
    let start_alt = Instant::now();
    let res_alt = compress_chars(&mut alt_buf);
    let elapsed_alt = start_alt.elapsed();
    assert_eq!(res_alt, Ok(2_000));
    if let Ok(new_len) = res_alt {
        assert!(new_len <= alt_buf.len());
        assert_eq!(&alt_buf[..new_len], alt_input.as_slice());
    }
    assert!(
        elapsed_alt < BUDGET,
        "2000 alternating chars compression took {elapsed_alt:?}, exceeding {BUDGET:?}"
    );
}

struct OjCase<'a> {
    input: &'a [char],
    expected: &'a [char],
}

#[test]
fn test_oj_simulation_table() {
    let cases = [
        OjCase {
            input: &['a', 'a', 'b', 'b', 'c', 'c', 'c'],
            expected: &['a', '2', 'b', '2', 'c', '3'],
        },
        OjCase {
            input: &['a'],
            expected: &['a'],
        },
        OjCase {
            input: &[
                'a', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b', 'b',
            ],
            expected: &['a', 'b', '1', '2'],
        },
        OjCase {
            input: &['a', 'a', 'a', 'b', 'b', 'a', 'a'],
            expected: &['a', '3', 'b', '2', 'a', '2'],
        },
        OjCase {
            input: &['1', '1', '1', '!', '!', '?'],
            expected: &['1', '3', '!', '2', '?'],
        },
    ];

    for case in cases {
        assert_solution_case(case.input, case.expected);
    }
}
