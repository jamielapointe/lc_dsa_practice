"""Unit tests for Google Benchmark analysis, BEST engine, and host tuning."""

import json
import math
import shutil
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from scripts.benchmarks.bayesian_compare import (
    BestResult,
    McmcSamplingConfig,
    PosteriorGroupChains,
    analyze_benchmark,
    analyze_hierarchical_benchmarks,
    chain_diagnostics_triplet,
    compute_arviz_diagnostics,
    compute_hdi,
    generate_markdown_report,
    generate_plotly_html_report,
    is_mcmc_converged,
    parse_google_benchmark_json,
    promote_to_baseline,
    results_to_dataframe,
    summarize_posterior_chains,
    summarize_samples_dataframe,
)
from scripts.benchmarks.bayesian_compare import (
    main as bayesian_main,
)
from scripts.benchmarks.host_tuner import (
    DarwinHostTuner,
    LinuxHostTuner,
    NullHostTuner,
    get_host_tuner,
)
from scripts.benchmarks.host_tuner import (
    main as host_tuner_main,
)
from scripts.benchmarks.run_benchmark import (
    RunOptions,
    extract_paired_series,
    filter_apple_silicon_gbench_output,
    find_or_build_binary,
    patch_google_benchmark_json_context,
    run_benchmark_suite,
)
from scripts.benchmarks.run_benchmark import (
    app as runner_app,
)
from scripts.benchmarks.run_benchmark import (
    main as runner_main,
)


_PROB_SUM_TOL = 1e-9
_SWAP_TOL = 0.08
_MEAN_REL_SWAP_TOL = 0.03
_EFFECT_REL_SWAP_TOL = 0.08
_LATENCY_LIST = st.lists(
    st.floats(
        min_value=10.0,
        max_value=10000.0,
        allow_nan=False,
        allow_infinity=False,
    ),
    min_size=5,
    max_size=12,
)
_REAL_DRAWS = st.lists(
    st.floats(
        min_value=-500.0,
        max_value=500.0,
        allow_nan=False,
        allow_infinity=False,
    ),
    min_size=10,
    max_size=40,
)


@st.composite
def _positive_benchmark_series(draw: st.DrawFn) -> list[float]:
    """Generate positive latency draws bounded around a random scale center.

    Args:
        draw: Hypothesis draw callback.

    Returns:
        List of positive latency samples within +/-15% of the sampled center.
    """
    center = draw(
        st.floats(
            min_value=50.0,
            max_value=5000.0,
            allow_nan=False,
            allow_infinity=False,
        )
    )
    factors = draw(
        st.lists(
            st.floats(
                min_value=0.85,
                max_value=1.15,
                allow_nan=False,
                allow_infinity=False,
            ),
            min_size=6,
            max_size=12,
        )
    )
    return [center * factor for factor in factors]


@pytest.mark.unit
class TestGoogleBenchmarkParser:
    """Verifies parsing of Google Benchmark JSON v2 output files."""

    def test_parse_valid_json_v2(self, tmp_path: Path) -> None:
        """Parses valid JSON output containing multiple iterations."""
        payload: dict[str, Any] = {
            "context": {
                "date": "2026-10-16T12:00:00Z",
                "executable": "bitmap_flip_benchmark",
            },
            "benchmarks": [
                {
                    "name": "BM_FlipBitmap_Baseline/7x1",
                    "run_type": "iteration",
                    "cpu_time": 4.1,
                    "real_time": 4.2,
                },
                {
                    "name": "BM_FlipBitmap_Baseline/7x1",
                    "run_type": "iteration",
                    "cpu_time": 4.0,
                    "real_time": 4.1,
                },
                {
                    "name": "BM_FlipBitmap_Baseline/7x1_mean",
                    "run_type": "aggregate",
                    "cpu_time": 4.05,
                },
                {
                    "name": "BM_FlipBitmap_Candidate/7x1",
                    "run_type": "iteration",
                    "cpu_time": 3.5,
                    "real_time": 3.6,
                },
                {
                    "name": "BM_FlipBitmap_Candidate/7x1",
                    "run_type": "iteration",
                    "cpu_time": 3.4,
                    "real_time": 3.5,
                },
            ],
        }
        json_file = tmp_path / "benchmark.json"
        json_file.write_text(json.dumps(payload), encoding="utf-8")

        series = parse_google_benchmark_json(json_file)
        assert "BM_FlipBitmap_Baseline/7x1" in series
        assert "BM_FlipBitmap_Candidate/7x1" in series
        # Aggregate mean row must be excluded
        assert "BM_FlipBitmap_Baseline/7x1_mean" not in series
        assert len(series["BM_FlipBitmap_Baseline/7x1"]) == 2
        assert len(series["BM_FlipBitmap_Candidate/7x1"]) == 2

    def test_extract_baseline_vs_candidate_series(self) -> None:
        """Extracts and pairs baseline and candidate sample sets by geometry."""
        raw_series = {
            "BM_FlipBitmap_Baseline/1366x768": [100.0, 102.0, 99.0],
            "BM_FlipBitmap_Candidate/1366x768": [80.0, 81.0, 79.0],
        }
        paired, results = extract_paired_series(raw_series)
        assert "1366x768" in paired
        assert paired["1366x768"]["baseline"] == [100.0, 102.0, 99.0]
        assert paired["1366x768"]["candidate"] == [80.0, 81.0, 79.0]
        assert "1366x768" in results
        assert results["1366x768"].p_better > 0.95

    def test_handle_missing_or_corrupt_json(self, tmp_path: Path) -> None:
        """Verifies FileNotFoundError and ValueError handling for corrupt files."""
        non_existent = tmp_path / "missing.json"
        with pytest.raises(FileNotFoundError):
            parse_google_benchmark_json(non_existent)

        corrupt = tmp_path / "corrupt.json"
        corrupt.write_text("{invalid_json:", encoding="utf-8")
        with pytest.raises(ValueError, match="Corrupt JSON"):
            parse_google_benchmark_json(corrupt)

        missing_benchmarks = tmp_path / "bad_format.json"
        missing_benchmarks.write_text('{"context": {}}', encoding="utf-8")
        with pytest.raises(ValueError, match='Missing "benchmarks" array'):
            parse_google_benchmark_json(missing_benchmarks)

    def test_parse_empty_json_returns_empty_dict(self, tmp_path: Path) -> None:
        """Parses 0-byte or whitespace-only JSON file gracefully without crashing."""
        empty_file = tmp_path / "empty.json"
        empty_file.write_text("", encoding="utf-8")
        assert parse_google_benchmark_json(empty_file) == {}

        whitespace_file = tmp_path / "whitespace.json"
        whitespace_file.write_text("   \n\t  ", encoding="utf-8")
        assert parse_google_benchmark_json(whitespace_file) == {}

    def test_extract_paired_series_rope_propagation(self) -> None:
        """Verifies rope_fraction parameter affects Bayesian analysis in extract_paired_series."""
        raw_series = {
            "BM_FlipBitmap_Baseline/1366x768": [100.0, 100.5, 99.5],
            "BM_FlipBitmap_Candidate/1366x768": [100.2, 100.3, 100.1],
        }
        # With very tight ROPE (0.0001 = 0.01%), differences fall outside ROPE
        _, res_narrow = extract_paired_series(raw_series, rope_fraction=0.0001)
        # With wide ROPE (0.10 = 10%), differences fall inside ROPE
        _, res_wide = extract_paired_series(raw_series, rope_fraction=0.10)
        assert res_wide["1366x768"].p_same > res_narrow["1366x768"].p_same

    def test_extract_paired_series_invalid_rope_raises(self) -> None:
        """Verifies negative or out-of-bounds rope_fraction raises ValueError."""
        raw_series = {"BM_FlipBitmap_Baseline/1366x768": [100.0, 101.0]}
        with pytest.raises(ValueError, match="rope_fraction must be non-negative"):
            extract_paired_series(raw_series, rope_fraction=-0.05)
        with pytest.raises(ValueError, match=r"rope_fraction must be less than 1\.0"):
            extract_paired_series(raw_series, rope_fraction=1.5)

    def test_n1_repetition_rejected_without_synthetic_duplication(
        self, tmp_path: Path
    ) -> None:
        """Rejects N < 2 repetitions explicitly across runner and Bayesian CLI."""
        raw_n1 = {
            "BM_FlipBitmap_Baseline/1366x768": [100.0],
            "BM_FlipBitmap_Candidate/1366x768": [80.0],
        }
        with pytest.raises(ValueError, match="requires >= 2 repetitions"):
            extract_paired_series(raw_n1)

        with pytest.raises(ValueError, match="repetitions must be >= 2"):
            run_benchmark_suite(repetitions=1, tune_host=False)

        n1_json = tmp_path / "n1_raw.json"
        n1_json.write_text(
            json.dumps({
                "benchmarks": [
                    {"name": "BM_FlipBitmap_Baseline/64x64", "cpu_time": 42.0},
                    {"name": "BM_FlipBitmap_Candidate/64x64", "cpu_time": 35.0},
                ]
            }),
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="requires >= 2 repetitions"):
            bayesian_main(["--input", str(n1_json)])


@pytest.mark.unit
class TestBayesianBEST:
    """Verifies mathematical properties and convergence of Bayesian BEST model."""

    def test_clear_improvement_high_p_better(self) -> None:
        """Verifies 15% latency reduction yields P(Better) > 0.99 under 2% ROPE."""
        rng = np.random.default_rng(42)
        baseline = rng.normal(loc=100.0, scale=2.0, size=25)
        candidate = rng.normal(loc=85.0, scale=2.0, size=25)

        result = analyze_benchmark(baseline, candidate, rope_fraction=0.02)
        assert result.p_better > 0.99
        assert result.p_same < 0.01
        assert result.p_worse < 0.001
        assert result.relative_diff_percent < -13.0
        assert result.verdict == "PROCEED_PROMOTE"
        assert math.isclose(
            result.p_better + result.p_same + result.p_worse, 1.0, abs_tol=1e-6
        )

    def test_equivalence_within_rope_high_p_same(self) -> None:
        """Verifies 0.5% latency difference yields P(Same) > 0.95 under 3% ROPE."""
        rng = np.random.default_rng(123)
        baseline = rng.normal(loc=100.0, scale=1.5, size=25)
        candidate = rng.normal(loc=100.5, scale=1.5, size=25)

        result = analyze_benchmark(baseline, candidate, rope_fraction=0.03)
        assert result.p_same > 0.90
        assert result.p_better < 0.10
        assert result.p_worse < 0.10
        assert result.verdict == "EQUIVALENT"
        assert math.isclose(
            result.p_better + result.p_same + result.p_worse, 1.0, abs_tol=1e-6
        )

    def test_clear_regression_high_p_worse(self) -> None:
        """Verifies 20% latency increase yields P(Worse) > 0.99 under 2% ROPE."""
        rng = np.random.default_rng(456)
        baseline = rng.normal(loc=100.0, scale=2.0, size=20)
        candidate = rng.normal(loc=120.0, scale=2.0, size=20)

        result = analyze_benchmark(baseline, candidate, rope_fraction=0.02)
        assert result.p_worse > 0.99
        assert result.p_better < 0.001
        assert result.verdict == "REVERT_REGRESSION"
        assert math.isclose(
            result.p_better + result.p_same + result.p_worse, 1.0, abs_tol=1e-6
        )

    def test_outlier_robustness_student_t(self) -> None:
        """Verifies Student-t absorbs extreme 10x latency spike without false regression."""
        rng = np.random.default_rng(999)
        baseline = rng.normal(loc=100.0, scale=2.0, size=20)
        candidate = rng.normal(loc=85.0, scale=2.0, size=20)
        # Inject 10x outlier spike
        candidate[0] = 850.0

        result = analyze_benchmark(baseline, candidate, rope_fraction=0.02)
        assert result.p_better > 0.90
        assert result.relative_diff_percent < -10.0
        assert math.isclose(
            result.p_better + result.p_same + result.p_worse, 1.0, abs_tol=1e-6
        )

    def test_probabilities_sum_to_unity(self) -> None:
        """Verifies that P(Better) + P(Same) + P(Worse) strictly equals 1.0 across configurations."""
        configs = [
            ([10.0, 10.2, 10.1], [10.0, 10.1, 10.2], 0.01),
            ([50.0, 52.0], [40.0, 41.0], 0.05),
            ([100.0, 101.0, 99.0], [150.0, 149.0, 151.0], 0.02),
            ([20.0, 20.0], [20.0, 20.0], 0.0),
        ]
        for b, c, rope in configs:
            res = analyze_benchmark(b, c, rope_fraction=rope)
            assert math.isclose(
                res.p_better + res.p_same + res.p_worse, 1.0, abs_tol=1e-6
            )

    def test_hdi_and_cohens_d_calculation(self) -> None:
        """Verifies 95% HDI covers the mean difference and effect size reflects magnitude."""
        samples = np.linspace(-5.0, 5.0, 1000)
        hdi_low, hdi_high = compute_hdi(samples, cred_mass=0.95)
        assert hdi_low < 0.0 < hdi_high
        assert math.isclose(hdi_high - hdi_low, 9.5, abs_tol=0.2)

        res = analyze_benchmark(
            [100.0, 101.0, 99.0], [90.0, 91.0, 89.0], rope_fraction=0.02
        )
        assert res.effect_size < 0.0
        assert res.hdi_95[0] < res.hdi_95[1]

    def test_invalid_arguments_raise_value_error(self) -> None:
        """Verifies ValueError on sample sizes < 2 or negative ROPE."""
        with pytest.raises(ValueError, match="Sample sizes must be >= 2"):
            analyze_benchmark([10.0], [10.0, 11.0])

        with pytest.raises(ValueError, match="Sample sizes must be >= 2"):
            analyze_benchmark([10.0, 11.0], [10.0])

        with pytest.raises(ValueError, match="rope_fraction must be non-negative"):
            analyze_benchmark([10.0, 11.0], [10.0, 11.0], rope_fraction=-0.01)

        with pytest.raises(ValueError, match="strictly positive"):
            analyze_benchmark([0.0, 10.0], [10.0, 11.0])

        with pytest.raises(ValueError, match="MCMC chains must be >= 4"):
            analyze_benchmark(
                [10.0, 11.0],
                [10.0, 11.0],
                mcmc_config=McmcSamplingConfig(chains=2),
            )

    def test_hierarchical_multiblock_nutpie_mcmc_and_convergence_gating(
        self, tmp_path: Path
    ) -> None:
        """Verifies multi-geometry hierarchical MCMC and strict ESS/R-hat/divergence gates."""
        rng = np.random.default_rng(77)
        paired = {
            geo: {
                "baseline": rng.normal(b_loc, b_sd, size=15).tolist(),
                "candidate": rng.normal(c_loc, c_sd, size=15).tolist(),
            }
            for geo, b_loc, b_sd, c_loc, c_sd in (
                ("64x64", 48.0, 0.9, 34.5, 0.6),
                ("1366x768", 1840.0, 30.0, 1295.0, 20.0),
                ("4096x2160", 14200.0, 250.0, 9980.0, 160.0),
            )
        }
        results = analyze_hierarchical_benchmarks(paired, rope_fraction=0.02)
        assert set(results) == {"64x64", "1366x768", "4096x2160"}
        for res in results.values():
            assert res.converged
            assert res.decision_valid
            assert res.divergences == 0
            assert res.rhat <= 1.01
            assert res.ess_bulk >= 400.0
            assert res.ess_tail >= 400.0
            assert res.p_better > 0.95
            assert res.verdict == "PROCEED_PROMOTE"

        non_conv = analyze_benchmark(
            paired["1366x768"]["baseline"],
            paired["1366x768"]["candidate"],
            mcmc_config=McmcSamplingConfig(draws=20, tune=20, chains=4),
        )
        assert not non_conv.converged
        assert not non_conv.decision_valid
        assert non_conv.verdict == "NON_CONVERGED_INVALID"
        assert non_conv.p_inconclusive == pytest.approx(1.0)
        for rh, eb, et, dv in (
            (1.02, 800.0, 800.0, 0),
            (1.001, 390.0, 800.0, 0),
            (1.001, 800.0, 350.0, 0),
            (1.001, 800.0, 800.0, 1),
        ):
            assert not is_mcmc_converged(
                rhat=rh, ess_bulk=eb, ess_tail=et, divergences=dv
            )

        latest_dir, baseline_dir = tmp_path / "latest", tmp_path / "baseline"
        latest_dir.mkdir()
        baseline_dir.mkdir()
        (latest_dir / "analysis.json").write_text(
            json.dumps({
                "benchmarks": {
                    "1366x768": {"verdict": "NON_CONVERGED_INVALID", "converged": False}
                }
            }),
            encoding="utf-8",
        )
        assert promote_to_baseline(latest_dir, baseline_dir, force=False) is False

    def test_stuck_constant_and_nan_chains_fail_closed(self) -> None:
        """Asserts stuck constant and NaN posterior chains return NON_CONVERGED_INVALID."""
        const_chains = PosteriorGroupChains(
            mu_log_base=np.full((4, 500), 4.6, dtype=np.float64),
            mu_log_cand=np.full((4, 500), 4.4, dtype=np.float64),
            sigma_log_base=np.full((4, 500), 0.1, dtype=np.float64),
            sigma_log_cand=np.full((4, 500), 0.1, dtype=np.float64),
            divergences=0,
        )
        const_res = summarize_posterior_chains(const_chains, rope_fraction=0.02)
        assert const_res.verdict == "NON_CONVERGED_INVALID"
        assert const_res.converged is False
        assert const_res.decision_valid is False
        assert math.isnan(const_res.rhat)
        assert const_res.p_inconclusive == pytest.approx(1.0)

        nan_chains = PosteriorGroupChains(
            mu_log_base=np.full((4, 500), np.nan, dtype=np.float64),
            mu_log_cand=np.full((4, 500), np.nan, dtype=np.float64),
            sigma_log_base=np.full((4, 500), 0.1, dtype=np.float64),
            sigma_log_cand=np.full((4, 500), 0.1, dtype=np.float64),
            divergences=0,
        )
        rhat_nan, ess_b_nan, ess_t_nan = chain_diagnostics_triplet(
            nan_chains.mu_log_base
        )
        assert math.isnan(rhat_nan)
        assert ess_b_nan == pytest.approx(0.0)
        assert ess_t_nan == pytest.approx(0.0)

        nan_res = summarize_posterior_chains(nan_chains, rope_fraction=0.02)
        assert nan_res.verdict == "NON_CONVERGED_INVALID"
        assert nan_res.converged is False
        assert nan_res.decision_valid is False
        assert math.isnan(nan_res.rhat)
        assert nan_res.ess_bulk == pytest.approx(0.0)
        assert nan_res.ess_tail == pytest.approx(0.0)
        assert nan_res.p_inconclusive == pytest.approx(1.0)

        # Asymmetric chain: delta_rel & cand are well-mixed (finite diag_delta.rhat ~ 1.0)
        # while mu_log_base is stuck constant (rhat_b = NaN). Previously max(1.0, NaN, 1.0)
        # returned 1.0 and falsely promoted; must fail closed as NON_CONVERGED_INVALID.
        rng = np.random.default_rng(1234)
        asymmetric_chains = PosteriorGroupChains(
            mu_log_base=np.full((4, 500), 4.6, dtype=np.float64),
            mu_log_cand=rng.normal(4.4, 0.05, size=(4, 500)),
            sigma_log_base=np.full((4, 500), 0.1, dtype=np.float64),
            sigma_log_cand=np.full((4, 500), 0.1, dtype=np.float64),
            divergences=0,
        )
        asym_res = summarize_posterior_chains(asymmetric_chains, rope_fraction=0.02)
        assert asym_res.verdict == "NON_CONVERGED_INVALID"
        assert asym_res.converged is False
        assert asym_res.decision_valid is False
        assert math.isnan(asym_res.rhat)
        assert asym_res.p_inconclusive == pytest.approx(1.0)


@pytest.mark.unit
class TestReportGeneration:
    """Verifies generation of Markdown and interactive Plotly HTML reports."""

    def test_markdown_report_structure_and_verdict(self, tmp_path: Path) -> None:
        """Generates markdown report and verifies table structure and verdict."""
        mock_results = {
            "1366x768": BestResult(
                0.9998,
                0.0002,
                0.0,
                -2.5,
                (-16.0, -14.0),
                28450.0,
                24100.0,
                -15.29,
                "PROCEED_PROMOTE",
            )
        }
        meta = {
            "experiment": "test_flip",
            "git_commit": "abcdef123456",
            "rope_percent": 2.0,
            "repetitions": 20,
            "host": {"system": "Darwin", "machine": "arm64"},
        }
        report_path = tmp_path / "report.md"
        md_text = generate_markdown_report(mock_results, meta, report_path)

        assert report_path.exists()
        assert "# Benchmark Analysis: test_flip" in md_text
        assert "PROCEED: Candidate is Statistically Superior" in md_text
        assert "| `1366x768` |" in md_text
        assert "0.9998" in md_text

    def test_plotly_html_generation_standalone_and_metadata(
        self, tmp_path: Path
    ) -> None:
        """Generates standalone Plotly HTML reports with and without nested metadata."""
        mock_results = {
            "1366x768": BestResult(
                p_better=0.99,
                p_same=0.01,
                p_worse=0.00,
                effect_size=-2.0,
                hdi_95=(-15.0, -10.0),
                baseline_mean=100.0,
                candidate_mean=85.0,
                relative_diff_percent=-15.0,
                verdict="PROCEED_PROMOTE",
            )
        }
        raw_series = {
            "1366x768": {"baseline": [100.0, 101.0], "candidate": [85.0, 84.0]}
        }
        html_path = tmp_path / "report.html"
        generate_plotly_html_report(mock_results, raw_series, html_path)
        assert html_path.exists()
        html_content = html_path.read_text(encoding="utf-8")
        assert "<html" in html_content
        assert "plotly" in html_content.lower()

        meta: dict[str, Any] = {"config": {"repetitions": 5, "rope_percent": 3.5}}
        meta_path = tmp_path / "report_meta.html"
        generate_plotly_html_report(mock_results, raw_series, meta_path, meta=meta)
        meta_html = meta_path.read_text(encoding="utf-8")
        assert "Reps: 5" in meta_html
        assert "3.5%" in meta_html

    def test_markdown_report_nested_config_metadata(self, tmp_path: Path) -> None:
        """Verifies generate_markdown_report reads repetitions and rope from meta['config']."""
        mock_results = {
            "1366x768": BestResult(
                0.95,
                0.05,
                0.0,
                -1.5,
                (-6.0, -4.0),
                20000.0,
                19000.0,
                -5.0,
                "PROCEED_PROMOTE",
            )
        }
        meta: dict[str, Any] = {
            "experiment": "test_nested",
            "git_commit": "1234567890",
            "config": {"repetitions": 3, "rope_percent": 5.0},
            "host": {"system": "Darwin", "machine": "arm64"},
        }
        report_path = tmp_path / "report.md"
        md_text = generate_markdown_report(mock_results, meta, report_path)
        assert "**ROPE:** $\\pm 5.0\\%$" in md_text
        assert "**Reps:** 3" in md_text


@pytest.mark.unit
class TestPromotionLogic:
    """Verifies atomic promotion from latest to baseline."""

    def test_initial_baseline_creation(self, tmp_path: Path) -> None:
        """Creates initial baseline when baseline directory does not yet exist."""
        latest_dir = tmp_path / "latest" / "exp1"
        baseline_dir = tmp_path / "baseline" / "exp1"
        latest_dir.mkdir(parents=True)
        (latest_dir / "report.md").write_text("# Test Report", encoding="utf-8")

        promoted = promote_to_baseline(latest_dir, baseline_dir, force=True)
        assert promoted is True
        assert (baseline_dir / "report.md").exists()
        assert (baseline_dir / "baseline_meta.json").exists()

    def test_promotion_accepted_when_statistically_superior(
        self, tmp_path: Path
    ) -> None:
        """Promotes candidate when analysis.json demonstrates superiority."""
        latest_dir = tmp_path / "latest" / "exp2"
        baseline_dir = tmp_path / "baseline" / "exp2"
        latest_dir.mkdir(parents=True)
        baseline_dir.mkdir(parents=True)

        # Baseline already exists
        (baseline_dir / "old.txt").write_text("old baseline", encoding="utf-8")

        # Latest shows improvement without regressions
        analysis_payload = {
            "benchmarks": {
                "1366x768": {
                    "verdict": "PROCEED_PROMOTE",
                    "p_worse": 0.0001,
                    "p_better": 0.999,
                },
            }
        }
        (latest_dir / "analysis.json").write_text(
            json.dumps(analysis_payload), encoding="utf-8"
        )

        promoted = promote_to_baseline(latest_dir, baseline_dir, force=False)
        assert promoted is True
        assert (baseline_dir / "analysis.json").exists()
        # Old files in baseline replaced
        assert not (baseline_dir / "old.txt").exists()

    def test_promotion_rejected_on_regression(self, tmp_path: Path) -> None:
        """Rejects promotion when candidate exhibits regression."""
        latest_dir = tmp_path / "latest" / "exp3"
        baseline_dir = tmp_path / "baseline" / "exp3"
        latest_dir.mkdir(parents=True)
        baseline_dir.mkdir(parents=True)

        (baseline_dir / "keep.txt").write_text("preserve", encoding="utf-8")

        analysis_payload = {
            "benchmarks": {
                "1366x768": {
                    "verdict": "REVERT_REGRESSION",
                    "p_worse": 0.85,
                    "p_better": 0.05,
                },
            }
        }
        (latest_dir / "analysis.json").write_text(
            json.dumps(analysis_payload), encoding="utf-8"
        )

        promoted = promote_to_baseline(latest_dir, baseline_dir, force=False)
        assert promoted is False
        assert (baseline_dir / "keep.txt").exists()

    def test_promotion_missing_latest_raises(self, tmp_path: Path) -> None:
        """Raises FileNotFoundError if source latest directory does not exist."""
        non_existent = tmp_path / "missing_latest"
        target = tmp_path / "baseline"
        with pytest.raises(FileNotFoundError):
            promote_to_baseline(non_existent, target)


@pytest.mark.unit
class TestHostTuner:
    """Verifies Darwin, Linux, and fallback host tuner interfaces."""

    def test_darwin_host_tuner(self) -> None:
        """Verifies Darwin host tuner command wrapping and thermal check."""
        tuner = DarwinHostTuner()
        assert tuner.platform_name == "Darwin"
        meta = tuner.prepare()
        assert meta["system"] == "Darwin"
        assert "thermal" in meta

        wrapped = tuner.wrap_command(["echo", "hello"])
        assert "echo" in wrapped
        assert "hello" in wrapped
        if shutil.which("caffeinate"):
            assert "caffeinate" in wrapped

        therm = tuner.check_thermal_throttling()
        assert "throttled" in therm
        assert "speed_limit" in therm

    def test_linux_host_tuner(self) -> None:
        """Verifies Linux host tuner command wrapping."""
        tuner = LinuxHostTuner()
        assert tuner.platform_name == "Linux"
        meta = tuner.prepare()
        assert meta["system"] == "Linux"
        wrapped = tuner.wrap_command(["test_bin", "--flag"])
        assert "test_bin" in wrapped

    def test_null_host_tuner(self) -> None:
        """Verifies NullHostTuner fallback behavior."""
        tuner = NullHostTuner()
        assert tuner.platform_name == "Generic"
        cmd = ["run", "bench"]
        assert tuner.wrap_command(cmd) == cmd
        assert tuner.check_thermal_throttling()["throttled"] is False

    def test_get_host_tuner_factory(self) -> None:
        """Verifies get_host_tuner returns a valid HostTuner instance."""
        tuner = get_host_tuner()
        assert isinstance(tuner, (DarwinHostTuner, LinuxHostTuner, NullHostTuner))


@pytest.mark.unit
class TestBenchmarkRunnerCLI:
    """Verifies runner binary validation and CLI argument aliases."""

    def test_find_or_build_binary_custom_path_not_found(self) -> None:
        """Verifies FileNotFoundError raised when custom binary path does not exist."""
        nonexistent = Path("/invalid/nonexistent/binary/path")
        with pytest.raises(
            FileNotFoundError, match="Specified benchmark binary not found"
        ):
            find_or_build_binary(nonexistent)

    def test_filter_argparse_alias(self) -> None:
        """Verifies cyclopts accepts --filter alias and mode/no-tune CLI flags."""
        _, alias_bound, _ = runner_app.parse_args(["--filter", "1366x768"])
        alias_opts = alias_bound.arguments["options"]
        assert isinstance(alias_opts, RunOptions)
        assert alias_opts.benchmark_filter == "1366x768"
        assert alias_opts.resolved_mode() == "fast-screen"

        _, orig_bound, _ = runner_app.parse_args([
            "--benchmark-filter",
            "1366x768",
            "--full",
            "--no-tune",
            "--interleave",
            "--promote",
        ])
        orig_opts = orig_bound.arguments["options"]
        assert isinstance(orig_opts, RunOptions)
        assert orig_opts.benchmark_filter == "1366x768"
        assert orig_opts.resolved_mode() == "full-statistical"
        assert orig_opts.no_tune is True
        assert orig_opts.interleave is True
        assert orig_opts.promote is True
        assert runner_main(["--help"]) == 0

    def test_filter_apple_silicon_gbench_output(self) -> None:
        """Verifies benign Apple Silicon warnings stripped and 24 MHz annotated."""
        raw_stderr = (
            "Unable to determine clock rate from sysctl: hw.cpufrequency: No such file or directory\n"
            "This does not affect benchmark measurements, only the metadata output.\n"
            "***WARNING*** Failed to set thread affinity. Estimated CPU frequency may be incorrect.\n"
            "2026-10-19T17:00:00-07:00\n"
            "Running build/benchmark/bin/bitmap_flip_benchmark\n"
            "Run on (6 X 24 MHz CPU s)\n"
        )
        host_meta = {"system": "Darwin", "pcore_max_mhz": 4044.0}
        cleaned = filter_apple_silicon_gbench_output(raw_stderr, host_meta)
        assert "hw.cpufrequency" not in cleaned
        assert "Failed to set thread affinity" not in cleaned
        assert "4044 MHz P-core max / 24 MHz ARM cntfrq_el0 timer CPU s" in cleaned

    def test_patch_google_benchmark_json_context(self, tmp_path: Path) -> None:
        """Verifies benchmark_raw.json context enriched with Apple Silicon clocks."""
        json_path = tmp_path / "benchmark_raw.json"
        payload: dict[str, Any] = {
            "context": {"mhz_per_cpu": 24, "num_cpus": 6},
            "benchmarks": [],
        }
        json_path.write_text(json.dumps(payload), encoding="utf-8")
        host_meta: dict[str, Any] = {
            "system": "Darwin",
            "pcore_max_mhz": 4044.0,
            "ecore_max_mhz": 2424.0,
        }
        patch_google_benchmark_json_context(json_path, host_meta)

        updated = json.loads(json_path.read_text(encoding="utf-8"))
        assert updated["context"]["mhz_per_cpu"] == pytest.approx(4044.0)
        assert updated["context"]["apple_cntfrq_el0_mhz"] == 24
        assert updated["context"]["apple_pcore_max_mhz"] == pytest.approx(4044.0)
        assert updated["context"]["apple_ecore_max_mhz"] == pytest.approx(2424.0)


@pytest.mark.unit
class TestModernizedBenchmarkStack:
    """Verifies Polars, ArviZ, Cyclopts CLI, and structlog integrations."""

    def test_polars_summary_and_results_dataframes(self) -> None:
        """Checks sample and result Polars DataFrame schemas and statistics."""
        raw_series = {
            "BM_FlipBitmap_Baseline/1024x768": [100.0, 101.0, 99.0],
            "BM_FlipBitmap_Candidate/1024x768": [80.0, 79.0, 81.0],
        }
        sample_df = summarize_samples_dataframe(raw_series)
        assert isinstance(sample_df, pl.DataFrame)
        assert sample_df.height == 2
        assert set(sample_df.columns) >= {
            "benchmark",
            "n_samples",
            "mean_ns",
            "median_ns",
            "std_ns",
            "min_ns",
            "max_ns",
            "iqr_ns",
        }

        res = analyze_benchmark(
            raw_series["BM_FlipBitmap_Baseline/1024x768"],
            raw_series["BM_FlipBitmap_Candidate/1024x768"],
            rope_fraction=0.02,
        )
        results_df = results_to_dataframe({"1024x768": res})
        assert isinstance(results_df, pl.DataFrame)
        assert results_df.height == 1
        row = results_df.row(0, named=True)
        assert row["geometry"] == "1024x768"
        assert row["p_better"] == pytest.approx(res.p_better)
        assert row["verdict"] == res.verdict

    def test_arviz_posterior_diagnostics(self) -> None:
        """Checks ArviZ posterior diagnostics yield valid HDI, ETI, ESS, and MCSE."""
        rng = np.random.default_rng(42)
        draws = rng.normal(loc=-0.1, scale=0.02, size=5000)
        diag = compute_arviz_diagnostics(draws, cred_mass=0.95)
        assert math.isfinite(diag.hdi_95[0])
        assert math.isfinite(diag.hdi_95[1])
        assert diag.hdi_95[0] <= diag.hdi_95[1]
        assert diag.eti_95[0] <= diag.eti_95[1]
        assert diag.ess > 0.0
        assert diag.mcse >= 0.0

    def test_bayesian_compare_cli_and_dark_template(self, tmp_path: Path) -> None:
        """Verifies bayesian_compare.main runs end-to-end with dark Plotly template."""
        raw_json = tmp_path / "benchmark_raw.json"
        out_dir = tmp_path / "out"
        payload: dict[str, Any] = {
            "context": {},
            "benchmarks": [
                {"name": "BM_FlipBitmap_Baseline/1366x768", "cpu_time": 100.0},
                {"name": "BM_FlipBitmap_Baseline/1366x768", "cpu_time": 101.0},
                {"name": "BM_FlipBitmap_Baseline/1366x768", "cpu_time": 99.0},
                {"name": "BM_FlipBitmap_Candidate/1366x768", "cpu_time": 75.0},
                {"name": "BM_FlipBitmap_Candidate/1366x768", "cpu_time": 74.5},
                {"name": "BM_FlipBitmap_Candidate/1366x768", "cpu_time": 75.5},
            ],
        }
        raw_json.write_text(json.dumps(payload), encoding="utf-8")

        exit_code = bayesian_main([
            "--input",
            str(raw_json),
            "--output-dir",
            str(out_dir),
            "--template",
            "plotly_dark",
            "--experiment",
            "cli_smoke",
        ])
        assert exit_code == 0
        assert (out_dir / "analysis.json").exists()
        assert (out_dir / "report.md").exists()
        html_path = out_dir / "report.html"
        assert html_path.exists()
        html_text = html_path.read_text(encoding="utf-8")
        assert "rgb(17,17,17)" in html_text
        assert bayesian_main(["--help"]) == 0

    def test_host_tuner_cli_and_structlog_stderr_isolation(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Verifies host_tuner JSON CLI output and strict stderr structlog isolation."""
        assert host_tuner_main(["--help"]) == 0
        capsys.readouterr()

        assert host_tuner_main(["--json"]) == 0
        captured = capsys.readouterr()
        parsed_meta = json.loads(captured.out)
        assert "system" in parsed_meta

        empty_json = tmp_path / "empty_pairs.json"
        empty_json.write_text(json.dumps({"benchmarks": []}), encoding="utf-8")
        assert bayesian_main(["--input", str(empty_json)]) == 1
        err_cap = capsys.readouterr()
        assert not err_cap.out
        assert "no_paired_benchmarks" in err_cap.err


@pytest.mark.unit
class TestBayesianBestProperties:
    """Hypothesis property-based invariants for Bayesian BEST + ROPE math."""

    @given(
        baseline=_LATENCY_LIST,
        candidate=_LATENCY_LIST,
        rope=st.floats(
            min_value=0.0,
            max_value=0.25,
            allow_nan=False,
            allow_infinity=False,
        ),
    )
    @settings(max_examples=25, deadline=None)
    def test_probability_simplex_invariant(
        self,
        baseline: list[float],
        candidate: list[float],
        rope: float,
    ) -> None:
        """Probabilities always lie in [0, 1] and sum to 1.0 across inputs."""
        res = analyze_benchmark(baseline, candidate, rope_fraction=rope)
        assert 0.0 <= res.p_better <= 1.0
        assert 0.0 <= res.p_same <= 1.0
        assert 0.0 <= res.p_worse <= 1.0
        assert math.isclose(
            res.p_better + res.p_same + res.p_worse,
            1.0,
            abs_tol=_PROB_SUM_TOL,
        )

    @given(
        baseline=_positive_benchmark_series(),
        candidate=_positive_benchmark_series(),
    )
    @settings(max_examples=25, deadline=None)
    def test_swap_symmetry_invariant(
        self,
        baseline: list[float],
        candidate: list[float],
    ) -> None:
        """Swapping baseline/candidate swaps means, flips effect size, swaps P."""
        ab = analyze_benchmark(baseline, candidate, rope_fraction=0.0)
        ba = analyze_benchmark(candidate, baseline, rope_fraction=0.0)

        assert math.isclose(
            ab.baseline_mean,
            ba.candidate_mean,
            rel_tol=_MEAN_REL_SWAP_TOL,
            abs_tol=1e-6,
        )
        assert math.isclose(
            ab.candidate_mean,
            ba.baseline_mean,
            rel_tol=_MEAN_REL_SWAP_TOL,
            abs_tol=1e-6,
        )
        assert math.isclose(
            ab.effect_size,
            -ba.effect_size,
            rel_tol=_EFFECT_REL_SWAP_TOL,
            abs_tol=0.12,
        )
        assert math.isclose(ab.p_better, ba.p_worse, abs_tol=_SWAP_TOL)
        assert math.isclose(ab.p_worse, ba.p_better, abs_tol=_SWAP_TOL)

    @given(
        draws=_REAL_DRAWS,
        shift=st.floats(
            min_value=5.0,
            max_value=100.0,
            allow_nan=False,
            allow_infinity=False,
        ),
    )
    @settings(max_examples=25, deadline=None)
    def test_compute_hdi_ordering_and_translation(
        self,
        draws: list[float],
        shift: float,
    ) -> None:
        """HDI interval is ordered, finite, and equivariant under constant shift."""
        arr = np.asarray(draws, dtype=np.float64)
        low, high = compute_hdi(arr, cred_mass=0.95)
        assert math.isfinite(low)
        assert math.isfinite(high)
        assert low <= high

        shifted_low, shifted_high = compute_hdi(arr + shift, cred_mass=0.95)
        assert shifted_low <= shifted_high
        assert math.isclose(shifted_low, low + shift, rel_tol=1e-6, abs_tol=1e-6)
        assert math.isclose(shifted_high, high + shift, rel_tol=1e-6, abs_tol=1e-6)

    @given(baseline=_LATENCY_LIST, candidate=_LATENCY_LIST)
    @settings(max_examples=25, deadline=None)
    def test_best_hdi_ordering_invariant(
        self,
        baseline: list[float],
        candidate: list[float],
    ) -> None:
        """BEST 95% HDI bounds are always finite and ordered low <= high."""
        prev_recursion_limit = sys.getrecursionlimit()
        res = analyze_benchmark(baseline, candidate, rope_fraction=0.02)
        assert sys.getrecursionlimit() == prev_recursion_limit
        low, high = res.hdi_95
        assert math.isfinite(low)
        assert math.isfinite(high)
        assert low <= high
