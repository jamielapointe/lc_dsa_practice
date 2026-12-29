#!/usr/bin/env python3
# /// script
# requires-python = ">=3.15"
# dependencies = [
#     "arviz-base>=1.4.0",
#     "arviz-stats>=1.4.0",
#     "cyclopts>=5.10.0",
#     "numpy>=2.5.4",
#     "nutpie>=0.16.0",
#     "plotly>=7.3.0",
#     "polars>=2.1.0",
#     "pymc>=6.3.2",
#     "scipy>=1.18.1",
#     "structlog>=26.1.0",
# ]
# ///
"""Bayesian performance comparison engine using hierarchical Log-Student-t nutpie MCMC.

Performs multi-chain NUTS MCMC posterior inference (via ``pymc`` and ``nutpie``) on
log-latency observations across two-group and non-centered hierarchical multi-geometry
models, gating decision validity strictly on ``R-hat <= 1.01``, ``ESS_bulk >= 400``,
``ESS_tail >= 400``, and ``divergences == 0``.
"""

import contextlib
import functools
import json
import math
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Final, Literal, cast

import structlog
from cyclopts import App, Parameter
lazy import arviz_base as azb
lazy import numpy as np
lazy import nutpie as _nutpie  # pyright: ignore[reportMissingTypeStubs]
lazy import plotly.graph_objects as _go  # pyright: ignore[reportMissingTypeStubs]
lazy import plotly.subplots as _subplots  # pyright: ignore[reportMissingTypeStubs]
lazy import polars as pl
lazy import pymc as _pm  # pyright: ignore[reportMissingTypeStubs]
lazy from arviz_stats.base.array import array_stats
lazy from scipy import stats


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from numpy.typing import NDArray


_MIN_SAMPLE_COUNT: Final[int] = 2
_MIN_RHAT_CHAINS: Final[int] = 2
_CHAIN_MATRIX_NDIM: Final[int] = 2
_MIN_MCMC_CHAINS: Final[int] = 4
_MIN_DRAWS_AND_TUNE: Final[int] = 10
_MIN_TARGET_ACCEPT: Final[float] = 0.5
_DEFAULT_MCMC_DRAWS: Final[int] = 1000
_DEFAULT_MCMC_TUNE: Final[int] = 500
_DEFAULT_MCMC_CORES: Final[int] = 4
_DEFAULT_MCMC_SEED: Final[int] = 20261222
_DEFAULT_TARGET_ACCEPT: Final[float] = 0.90
_HIER_TARGET_ACCEPT: Final[float] = 0.95

MAX_RHAT_THRESHOLD: Final[float] = 1.01
MIN_ESS_BULK_THRESHOLD: Final[float] = 400.0
MIN_ESS_TAIL_THRESHOLD: Final[float] = 400.0
MAX_DIVERGENCES_THRESHOLD: Final[int] = 0

_MIN_LOG_SCALE_FLOOR: Final[float] = 1e-3
_QUANTIZATION_SIGMA_FLOOR: Final[float] = 0.05
_PRIOR_LOC_SIGMA: Final[float] = 2.5
_PRIOR_LOG_SIGMA_SD: Final[float] = 1.0
_PRIOR_TAU_DELTA_SD: Final[float] = 1.5
_NU_GAMMA_ALPHA: Final[float] = 2.0
_NU_GAMMA_BETA: Final[float] = 0.1
_TAIL_PROB_BOUNDS: Final[tuple[float, float]] = (0.05, 0.95)

_PCT_SCALE: Final[float] = 100.0
_NS_PER_US: Final[float] = 1000.0
_DEFAULT_CRED_MASS: Final[float] = 0.95
_DEFAULT_ROPE_PCT: Final[float] = 2.0
_DEFAULT_REPS: Final[int] = 20

_PROMOTE_P_BETTER: Final[float] = 0.95
_PROMOTE_MAX_P_WORSE: Final[float] = 0.01
_EQUIV_P_SAME: Final[float] = 0.90
_REVERT_P_WORSE: Final[float] = 0.50
_POSSIBLE_REGRESSION_P_WORSE: Final[float] = 0.05

type PlotlyTemplate = Literal["plotly_white", "plotly_dark"]


def _get_logger(name: str = __name__) -> structlog.stdlib.BoundLogger:
    """Create a structlog logger strictly bound to ``sys.stderr``.

    Returns:
        Configured structlog logger emitting JSON lines to stderr.
    """
    logger = structlog.wrap_logger(
        structlog.PrintLoggerFactory(file=sys.stderr)(name),
        processors=[
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.BoundLogger,
    )
    return cast("structlog.stdlib.BoundLogger", logger)


_VALID_PLOTLY_TEMPLATES: Final[frozenset[str]] = frozenset({
    "plotly_white",
    "plotly_dark",
})

_VERDICT_ICONS: Final[frozendict[str, str]] = frozendict[str, str]() | {
    "PROCEED_PROMOTE": "🚀 Superior",
    "EQUIVALENT": "⚖️ Equivalent",
    "REVERT_REGRESSION": "❌ Regressed",
    "POSSIBLE_REGRESSION": "⚠️ Slower",
    "INCONCLUSIVE": "❓ Inconclusive",
    "NON_CONVERGED_INVALID": "🚫 Non-Converged",
}

_PLOTLY_COLORS: Final[frozendict[str, str]] = frozendict[str, str]() | {
    "baseline": "#4285F4",
    "candidate": "#34A853",
    "neutral": "#FBBC05",
    "regression": "#EA4335",
}


@dataclass(frozen=True, slots=True, kw_only=True)
class McmcSamplingConfig:
    """Configuration for deterministic multi-chain ``nutpie`` NUTS sampling."""

    draws: int = _DEFAULT_MCMC_DRAWS
    tune: int = _DEFAULT_MCMC_TUNE
    chains: int = _MIN_MCMC_CHAINS
    cores: int = _DEFAULT_MCMC_CORES
    seed: int = _DEFAULT_MCMC_SEED
    target_accept: float = _DEFAULT_TARGET_ACCEPT

    def validate(self) -> None:
        """Validate MCMC chain count, draw count, warmup length, and target accept.

        Raises:
            ValueError: If chain count, draw/tune depth, or target_accept is invalid.
        """
        if self.chains < _MIN_MCMC_CHAINS:
            msg = f"MCMC chains must be >= {_MIN_MCMC_CHAINS} (got {self.chains})"
            raise ValueError(msg)
        if self.draws < _MIN_DRAWS_AND_TUNE or self.tune < _MIN_DRAWS_AND_TUNE:
            msg = f"draws and tune must be >= {_MIN_DRAWS_AND_TUNE}"
            raise ValueError(msg)
        if not _MIN_TARGET_ACCEPT < self.target_accept < 1.0:
            msg = f"target_accept must lie in ({_MIN_TARGET_ACCEPT}, 1.0)"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class PosteriorGroupChains:
    """Back-transformed multi-chain log-latency posteriors for one benchmark pair."""

    mu_log_base: NDArray[np.float64]
    mu_log_cand: NDArray[np.float64]
    sigma_log_base: NDArray[np.float64]
    sigma_log_cand: NDArray[np.float64]
    divergences: int


@dataclass(frozen=True, slots=True)
class BestResult:
    """Statistical outcome of Bayesian Log-Student-t MCMC + ROPE analysis."""

    p_better: float
    p_same: float
    p_worse: float
    effect_size: float
    hdi_95: tuple[float, float]
    baseline_mean: float
    candidate_mean: float
    relative_diff_percent: float
    verdict: str
    rhat: float = 1.0
    ess_bulk: float = MIN_ESS_BULK_THRESHOLD
    ess_tail: float = MIN_ESS_TAIL_THRESHOLD
    divergences: int = 0
    converged: bool = True
    decision_valid: bool = True
    p_inconclusive: float = 0.0


BayesianComparisonResult = BestResult


@dataclass(frozen=True, slots=True)
class PosteriorDiagnostics:
    """ArviZ multi-chain posterior diagnostics for relative percentage latency delta."""

    hdi_95: tuple[float, float]
    eti_95: tuple[float, float]
    ess: float
    mcse: float
    ess_bulk: float = MIN_ESS_BULK_THRESHOLD
    ess_tail: float = MIN_ESS_TAIL_THRESHOLD
    rhat: float = 1.0
    divergences: int = 0
    converged: bool = True


def is_mcmc_converged(
    *,
    rhat: float,
    ess_bulk: float,
    ess_tail: float,
    divergences: int,
    chains: int = _MIN_MCMC_CHAINS,
) -> bool:
    """Return ``True`` iff multi-chain MCMC passes R-hat, ESS, and divergence gates.

    Returns:
        Boolean decision-validity verdict.
    """
    return (
        chains >= _MIN_MCMC_CHAINS
        and divergences == MAX_DIVERGENCES_THRESHOLD
        and math.isfinite(rhat)
        and rhat <= MAX_RHAT_THRESHOLD
        and math.isfinite(ess_bulk)
        and ess_bulk >= MIN_ESS_BULK_THRESHOLD
        and math.isfinite(ess_tail)
        and ess_tail >= MIN_ESS_TAIL_THRESHOLD
    )


def compute_hdi(
    samples: NDArray[np.float64] | Sequence[float],
    cred_mass: float = _DEFAULT_CRED_MASS,
) -> tuple[float, float]:
    """Compute the Highest Density Interval (HDI) containing ``cred_mass`` of mass.

    Returns:
        Tuple of ``(hdi_low, hdi_high)``.

    Raises:
        ValueError: If ``samples`` is empty or ``cred_mass`` is outside ``(0.0, 1.0]``.
    """
    if not 0.0 < cred_mass <= 1.0:
        msg = f"cred_mass must be in (0.0, 1.0] (got {cred_mass})"
        raise ValueError(msg)

    arr = np.asarray(samples, dtype=np.float64).ravel()
    if arr.size == 0:
        msg = "samples must not be empty"
        raise ValueError(msg)
    if arr.size == 1 or cred_mass >= 1.0:
        return (float(np.min(arr)), float(np.max(arr)))

    stats_any = cast("Any", array_stats)
    bounds = np.asarray(stats_any.hdi(arr, cred_mass), dtype=np.float64).ravel()
    return (
        min(float(bounds[0]), float(bounds[1])),
        max(float(bounds[0]), float(bounds[1])),
    )


def chain_diagnostics_triplet(
    chains_2d: NDArray[np.float64],
) -> tuple[float, float, float]:
    """Compute ``(rhat, ess_bulk, ess_tail)`` on a ``(chains, draws)`` array.

    Returns:
        Tuple of ``(rhat, ess_bulk, ess_tail)``.
    """
    stats_any = cast("Any", array_stats)
    n_chains = chains_2d.shape[0]

    with np.errstate(invalid="ignore", divide="ignore"):
        ess_bulk_raw = float(np.asarray(stats_any.ess(chains_2d, method="bulk")).item())
        ess_tail_raw = float(
            np.asarray(
                stats_any.ess(chains_2d, method="tail", prob=_TAIL_PROB_BOUNDS)
            ).item()
        )
        rhat_raw = (
            float(np.asarray(stats_any.rhat(chains_2d)).item())
            if n_chains >= _MIN_RHAT_CHAINS
            else math.nan
        )

    ess_bulk = ess_bulk_raw if math.isfinite(ess_bulk_raw) else 0.0
    ess_tail = ess_tail_raw if math.isfinite(ess_tail_raw) else 0.0
    rhat_val = rhat_raw if math.isfinite(rhat_raw) else math.nan
    return rhat_val, ess_bulk, ess_tail


def _compute_eti(
    flat_pct: NDArray[np.float64],
    hdi_bounds: tuple[float, float],
    cred_mass: float,
) -> tuple[float, float]:
    """Compute Equal-Tailed Interval bounds matching ``cred_mass``.

    Returns:
        Tuple of ``(eti_low, eti_high)``.
    """
    if flat_pct.size == 1 or cred_mass >= 1.0:
        return hdi_bounds
    eti_raw = np.asarray(
        cast("Any", array_stats).eti(flat_pct, cred_mass),
        dtype=np.float64,
    ).ravel()
    return (
        min(float(eti_raw[0]), float(eti_raw[1])),
        max(float(eti_raw[0]), float(eti_raw[1])),
    )


def compute_arviz_diagnostics(
    delta_samples: NDArray[np.float64] | Sequence[float],
    cred_mass: float = _DEFAULT_CRED_MASS,
    *,
    divergences: int = 0,
) -> PosteriorDiagnostics:
    """Compute ArviZ ``DataTree`` posterior diagnostics for relative deltas.

    Returns:
        ``PosteriorDiagnostics`` with HDI, ETI, bulk/tail ESS, R-hat, MCSE, and gate.

    Raises:
        ValueError: If ``delta_samples`` is empty or ``cred_mass`` is invalid.
    """
    if not 0.0 < cred_mass <= 1.0:
        msg = f"cred_mass must be in (0.0, 1.0] (got {cred_mass})"
        raise ValueError(msg)

    raw_arr = np.asarray(delta_samples, dtype=np.float64)
    if raw_arr.size == 0:
        msg = "delta_samples must not be empty"
        raise ValueError(msg)

    pct_2d = (
        raw_arr * _PCT_SCALE
        if raw_arr.ndim == _CHAIN_MATRIX_NDIM
        else raw_arr.ravel()[None, :] * _PCT_SCALE
    )
    dt = azb.from_dict({"posterior": {"delta_pct": pct_2d}})
    chain_arr = np.asarray(dt["posterior"]["delta_pct"].to_numpy(), dtype=np.float64)

    hdi_bounds = compute_hdi(chain_arr, cred_mass=cred_mass)
    eti_bounds = _compute_eti(chain_arr.ravel(), hdi_bounds, cred_mass)
    mcse_val = float(np.asarray(cast("Any", array_stats).mcse(chain_arr)).item())
    rhat_val, ess_bulk, ess_tail = chain_diagnostics_triplet(chain_arr)
    converged = is_mcmc_converged(
        rhat=rhat_val,
        ess_bulk=ess_bulk,
        ess_tail=ess_tail,
        divergences=divergences,
        chains=int(chain_arr.shape[0]),
    )
    return PosteriorDiagnostics(
        hdi_95=hdi_bounds,
        eti_95=eti_bounds,
        ess=ess_bulk,
        mcse=mcse_val if math.isfinite(mcse_val) else 0.0,
        ess_bulk=ess_bulk,
        ess_tail=ess_tail,
        rhat=rhat_val,
        divergences=divergences,
        converged=converged,
    )


def _validate_positive_latency_samples(
    samples: NDArray[np.float64] | Sequence[float],
    label: str,
) -> NDArray[np.float64]:
    """Validate 1D positive finite latency observations for Log-Student-t MCMC.

    Returns:
        Validated 1D float64 NumPy array.

    Raises:
        ValueError: If fewer than 2 samples, non-1D, non-finite, or non-positive.
    """
    arr = np.asarray(samples, dtype=np.float64)
    if arr.ndim != 1 or arr.size < _MIN_SAMPLE_COUNT:
        msg = (
            f"Sample sizes must be >= {_MIN_SAMPLE_COUNT} for {label} (got {arr.size})"
        )
        raise ValueError(msg)
    if not np.all(np.isfinite(arr)):
        msg = f"Latency samples for {label} must be finite"
        raise ValueError(msg)
    if not np.all(arr > 0.0):
        msg = f"Latency samples for {label} must be strictly positive"
        raise ValueError(msg)
    return arr


def _robust_log_scale(log_y: NDArray[np.float64]) -> float:
    """Compute robust normal-consistent dispersion on log-latency observations.

    Returns:
        Strictly positive scale estimate.
    """
    mad_norm = float(stats.median_abs_deviation(log_y, scale="normal"))
    sample_sd = float(np.std(log_y, ddof=1)) if log_y.size > 1 else 0.0
    return max(mad_norm, sample_sd, _MIN_LOG_SCALE_FLOOR)


def _load_mcmc_backends() -> tuple[object, object]:
    """Materialize lazy ``pymc`` and ``nutpie`` imports without recursion-limit drift.

    Returns:
        Materialized ``(pymc, nutpie)`` module pair.
    """
    prev_limit = sys.getrecursionlimit()
    try:
        _ = (_pm.__name__, _nutpie.__name__)
    finally:
        sys.setrecursionlimit(prev_limit)
    return _pm, _nutpie


def _compile_nutpie_model(model: object) -> object:
    """Compile a PyMC model via ``nutpie`` while preserving ``sys.getrecursionlimit``.

    Returns:
        Compiled ``nutpie`` model ready for ``with_data`` and ``sample``.
    """
    _, nutpie_obj = _load_mcmc_backends()
    prev_limit = sys.getrecursionlimit()
    try:
        return cast(
            "object",
            cast("Any", nutpie_obj).compile_pymc_model(model, freeze_model=False),
        )
    finally:
        sys.setrecursionlimit(prev_limit)


@functools.lru_cache(maxsize=1)
def _compile_two_group_log_student_t() -> object:
    """Compile and cache the two-group Log-Student-t PyMC model via ``nutpie``.

    Returns:
        Reusable ``nutpie`` compiled model.
    """
    pm_any = cast("Any", _load_mcmc_backends()[0])
    with pm_any.Model() as model:
        g_idx = pm_any.Data("g_idx", np.array([0, 0, 1, 1], dtype=np.int64))
        z_obs = pm_any.Data("z_obs", np.array([-0.1, 0.1, -0.1, 0.1], dtype=np.float64))
        mu_g = pm_any.Normal("mu_g", mu=0.0, sigma=_PRIOR_LOC_SIGMA, shape=(2,))
        sigma_g = pm_any.Deterministic(
            "sigma_g",
            pm_any.LogNormal("sigma_raw", mu=0.0, sigma=_PRIOR_LOG_SIGMA_SD, shape=(2,))
            + _QUANTIZATION_SIGMA_FLOOR,
        )
        nu = pm_any.Deterministic(
            "nu",
            pm_any.Gamma("nu_raw", alpha=_NU_GAMMA_ALPHA, beta=_NU_GAMMA_BETA) + 1.0,
        )
        pm_any.StudentT(
            "obs", nu=nu, mu=mu_g[g_idx], sigma=sigma_g[g_idx], observed=z_obs
        )
    return _compile_nutpie_model(model)


@functools.lru_cache(maxsize=16)
def _compile_hierarchical_log_student_t(n_blocks: int) -> object:
    """Compile and cache the non-centered hierarchical multi-block Log-Student-t model.

    Returns:
        Reusable ``nutpie`` compiled model accepting ``g_idx``, ``b_idx``, ``z_obs``.
    """
    pm_any = cast("Any", _load_mcmc_backends()[0])
    sign = np.array([[-0.5], [0.5]], dtype=np.float64)
    with pm_any.Model() as model:
        g_idx = pm_any.Data("g_idx", np.array([0, 0, 1, 1], dtype=np.int64))
        b_idx = pm_any.Data(
            "b_idx", np.array([0, 1 % n_blocks, 0, 1 % n_blocks], dtype=np.int64)
        )
        z_obs = pm_any.Data("z_obs", np.array([-0.1, 0.1, -0.1, 0.1], dtype=np.float64))
        alpha_b = pm_any.Normal(
            "alpha_b", mu=0.0, sigma=_PRIOR_LOC_SIGMA, shape=(n_blocks,)
        )
        delta_b = pm_any.Deterministic(
            "delta_b",
            pm_any.Normal("mu_delta", mu=0.0, sigma=_PRIOR_LOC_SIGMA)
            + pm_any.HalfNormal("tau_delta", sigma=_PRIOR_TAU_DELTA_SD)
            * pm_any.ZeroSumNormal("eta_b", sigma=1.0, shape=(n_blocks,)),
        )
        theta_gb = pm_any.Deterministic(
            "theta_gb", alpha_b[None, :] + sign * delta_b[None, :]
        )
        sigma_gb = pm_any.Deterministic(
            "sigma_gb",
            pm_any.LogNormal(
                "sigma_raw", mu=0.0, sigma=_PRIOR_LOG_SIGMA_SD, shape=(2, n_blocks)
            )
            + _QUANTIZATION_SIGMA_FLOOR,
        )
        nu = pm_any.Deterministic(
            "nu",
            pm_any.Gamma("nu_raw", alpha=_NU_GAMMA_ALPHA, beta=_NU_GAMMA_BETA) + 1.0,
        )
        pm_any.StudentT(
            "obs",
            nu=nu,
            mu=theta_gb[g_idx, b_idx],
            sigma=sigma_gb[g_idx, b_idx],
            observed=z_obs,
        )
    return _compile_nutpie_model(model)


def _compute_rope_probabilities(
    delta: NDArray[np.float64],
    rope_fraction: float,
) -> tuple[float, float, float]:
    """Compute normalized ``(p_better, p_same, p_worse)`` over ROPE bounds.

    Returns:
        Normalized tuple ``(p_better, p_same, p_worse)`` summing to 1.0.
    """
    raw_p_better = float(np.mean(delta < -rope_fraction))
    raw_p_same = float(np.mean((delta >= -rope_fraction) & (delta <= rope_fraction)))
    raw_p_worse = float(np.mean(delta > rope_fraction))
    prob_sum = raw_p_better + raw_p_same + raw_p_worse
    if prob_sum > 0.0:
        return raw_p_better / prob_sum, raw_p_same / prob_sum, raw_p_worse / prob_sum
    return 0.0, 1.0, 0.0


def _determine_verdict(
    p_better: float,
    p_same: float,
    p_worse: float,
    *,
    decision_valid: bool = True,
) -> str:
    """Map posterior probabilities and MCMC convergence gate to a decision verdict.

    Returns:
        Verdict string identifier.
    """
    if not decision_valid:
        return "NON_CONVERGED_INVALID"
    if p_better >= _PROMOTE_P_BETTER and p_worse <= _PROMOTE_MAX_P_WORSE:
        return "PROCEED_PROMOTE"
    if p_same >= _EQUIV_P_SAME and p_worse <= _PROMOTE_MAX_P_WORSE:
        return "EQUIVALENT"
    if p_worse > _REVERT_P_WORSE:
        return "REVERT_REGRESSION"
    if p_worse > _POSSIBLE_REGRESSION_P_WORSE:
        return "POSSIBLE_REGRESSION"
    return "INCONCLUSIVE"


def _joint_group_convergence(
    chains: PosteriorGroupChains,
    diag_delta: PosteriorDiagnostics,
    n_chains: int,
) -> tuple[float, float, float, bool]:
    """Combine delta and group location diagnostics into worst-case convergence stats.

    Returns:
        Tuple of ``(worst_rhat, min_ess_bulk, min_ess_tail, converged)``.
    """
    rhat_b, ess_b_bulk, ess_b_tail = chain_diagnostics_triplet(chains.mu_log_base)
    rhat_c, ess_c_bulk, ess_c_tail = chain_diagnostics_triplet(chains.mu_log_cand)
    rhats = (diag_delta.rhat, rhat_b, rhat_c)
    ess_bulks = (diag_delta.ess_bulk, ess_b_bulk, ess_c_bulk)
    ess_tails = (diag_delta.ess_tail, ess_b_tail, ess_c_tail)
    worst_rhat = max(rhats) if all(math.isfinite(v) for v in rhats) else math.nan
    min_ess_bulk = min(ess_bulks) if all(math.isfinite(v) for v in ess_bulks) else 0.0
    min_ess_tail = min(ess_tails) if all(math.isfinite(v) for v in ess_tails) else 0.0
    converged = is_mcmc_converged(
        rhat=worst_rhat,
        ess_bulk=min_ess_bulk,
        ess_tail=min_ess_tail,
        divergences=chains.divergences,
        chains=n_chains,
    )
    return worst_rhat, min_ess_bulk, min_ess_tail, converged


def summarize_posterior_chains(
    chains: PosteriorGroupChains,
    rope_fraction: float,
) -> BestResult:
    """Summarize multi-chain log-latency posterior draws into a gated ``BestResult``.

    Returns:
        ``BestResult`` with ROPE probabilities, HDI, and strict MCMC convergence gate.
    """
    delta_log = chains.mu_log_cand - chains.mu_log_base
    delta_rel = np.expm1(delta_log)
    p_better, p_same, p_worse = _compute_rope_probabilities(delta_rel, rope_fraction)
    diag_delta = compute_arviz_diagnostics(
        delta_rel,
        cred_mass=_DEFAULT_CRED_MASS,
        divergences=chains.divergences,
    )
    worst_rhat, min_ess_bulk, min_ess_tail, converged = _joint_group_convergence(
        chains,
        diag_delta,
        int(delta_rel.shape[0]),
    )
    pooled_log_sigma = math.sqrt(
        0.5
        * (
            float(np.median(chains.sigma_log_base)) ** 2
            + float(np.median(chains.sigma_log_cand)) ** 2
        )
    )
    effect_size = (
        float(np.mean(delta_log)) / pooled_log_sigma if pooled_log_sigma > 0.0 else 0.0
    )
    return BestResult(
        p_better=p_better,
        p_same=p_same,
        p_worse=p_worse,
        effect_size=effect_size,
        hdi_95=diag_delta.hdi_95,
        baseline_mean=float(np.exp(np.mean(chains.mu_log_base))),
        candidate_mean=float(np.exp(np.mean(chains.mu_log_cand))),
        relative_diff_percent=float(np.mean(delta_rel) * _PCT_SCALE),
        verdict=_determine_verdict(p_better, p_same, p_worse, decision_valid=converged),
        rhat=worst_rhat,
        ess_bulk=min_ess_bulk,
        ess_tail=min_ess_tail,
        divergences=chains.divergences,
        converged=converged,
        decision_valid=converged,
        p_inconclusive=(
            float(1.0 - max(p_better, p_same, p_worse)) if converged else 1.0
        ),
    )


def _run_nutpie_sampler(compiled: object, cfg: McmcSamplingConfig) -> object:
    """Execute ``nutpie.sample`` deterministically with progress bar disabled.

    Returns:
        Sampled multi-chain ``DataTree`` trace.
    """
    _, nutpie_obj = _load_mcmc_backends()
    prev_limit = sys.getrecursionlimit()
    try:
        return cast(
            "object",
            cast("Any", nutpie_obj).sample(
                compiled,
                draws=cfg.draws,
                tune=cfg.tune,
                chains=cfg.chains,
                cores=cfg.cores,
                seed=cfg.seed,
                target_accept=cfg.target_accept,
                progress_bar=False,
                save_warmup=False,
            ),
        )
    finally:
        sys.setrecursionlimit(prev_limit)


def sample_two_group_log_student_t(
    baseline_samples: NDArray[np.float64] | Sequence[float],
    candidate_samples: NDArray[np.float64] | Sequence[float],
    *,
    mcmc_config: McmcSamplingConfig | None = None,
) -> PosteriorGroupChains:
    """Sample the two-group Log-Student-t posterior with ``pymc`` + ``nutpie``.

    Returns:
        Back-transformed multi-chain log-latency posteriors and divergence count.
    """
    cfg = mcmc_config if mcmc_config is not None else McmcSamplingConfig()
    cfg.validate()

    log_base = np.log(_validate_positive_latency_samples(baseline_samples, "baseline"))
    log_cand = np.log(
        _validate_positive_latency_samples(candidate_samples, "candidate")
    )
    med_base, med_cand = float(np.median(log_base)), float(np.median(log_cand))
    scale_base, scale_cand = _robust_log_scale(log_base), _robust_log_scale(log_cand)

    compiled = cast("Any", _compile_two_group_log_student_t()).with_data(
        g_idx=np.concatenate([
            np.zeros(log_base.size, dtype=np.int64),
            np.ones(log_cand.size, dtype=np.int64),
        ]),
        z_obs=np.concatenate([
            (log_base - med_base) / scale_base,
            (log_cand - med_cand) / scale_cand,
        ]),
    )
    trace = cast("Any", _run_nutpie_sampler(compiled, cfg))
    mu_std = np.asarray(trace["posterior"]["mu_g"].to_numpy(), dtype=np.float64)
    sig_std = np.asarray(trace["posterior"]["sigma_g"].to_numpy(), dtype=np.float64)
    div_arr = np.asarray(trace["sample_stats"]["diverging"].to_numpy(), dtype=np.bool_)

    return PosteriorGroupChains(
        mu_log_base=med_base + scale_base * mu_std[..., 0],
        mu_log_cand=med_cand + scale_cand * mu_std[..., 1],
        sigma_log_base=scale_base * sig_std[..., 0],
        sigma_log_cand=scale_cand * sig_std[..., 1],
        divergences=int(np.sum(div_arr)),
    )


def analyze_benchmark(
    baseline_samples: NDArray[np.float64] | Sequence[float],
    candidate_samples: NDArray[np.float64] | Sequence[float],
    rope_fraction: float = 0.02,
    *,
    mcmc_config: McmcSamplingConfig | None = None,
) -> BestResult:
    """Analyze paired benchmark latencies via two-group Log-Student-t ``nutpie`` MCMC.

    Returns:
        ``BestResult`` with posterior ROPE probabilities, HDI, and convergence gates.

    Raises:
        ValueError: If sample sizes are < 2, non-positive, non-finite, or
            ``rope_fraction < 0.0``.
    """
    if rope_fraction < 0.0:
        msg = f"rope_fraction must be non-negative (got {rope_fraction})"
        raise ValueError(msg)

    chains = sample_two_group_log_student_t(
        baseline_samples,
        candidate_samples,
        mcmc_config=mcmc_config,
    )
    return summarize_posterior_chains(chains, rope_fraction)


compute_best_comparison = analyze_benchmark


@dataclass(frozen=True, slots=True)
class _HierarchicalStandardization:
    """Standardized multi-block vectors and affine back-transformation constants."""

    g_idx: NDArray[np.int64]
    b_idx: NDArray[np.int64]
    z_obs: NDArray[np.float64]
    block_midpoints: tuple[float, ...]
    mean_shift: float
    pooled_scale: float


def _encode_hierarchical_blocks(
    log_pairs: Sequence[tuple[NDArray[np.float64], NDArray[np.float64]]],
    midpoints: Sequence[float],
    mean_shift: float,
    pooled_scale: float,
) -> tuple[NDArray[np.int64], NDArray[np.int64], NDArray[np.float64]]:
    """Pack per-block log-latencies into contiguous standardized index/value vectors.

    Returns:
        Tuple of ``(g_idx, b_idx, z_obs)`` NumPy arrays.
    """
    z_parts: list[NDArray[np.float64]] = []
    g_parts: list[NDArray[np.int64]] = []
    b_parts: list[NDArray[np.int64]] = []
    for block_idx, (l_base, l_cand) in enumerate(log_pairs):
        z_parts.extend([
            (l_base - (midpoints[block_idx] - 0.5 * mean_shift)) / pooled_scale,
            (l_cand - (midpoints[block_idx] + 0.5 * mean_shift)) / pooled_scale,
        ])
        g_parts.extend([
            np.zeros(l_base.size, dtype=np.int64),
            np.ones(l_cand.size, dtype=np.int64),
        ])
        b_parts.append(np.full(l_base.size + l_cand.size, block_idx, dtype=np.int64))
    return np.concatenate(g_parts), np.concatenate(b_parts), np.concatenate(z_parts)


def _prepare_hierarchical_data(
    geometries: Sequence[str],
    paired_samples: Mapping[str, Mapping[str, Sequence[float]]],
) -> _HierarchicalStandardization:
    """Validate and standardize multi-geometry log-latency observations.

    Returns:
        ``_HierarchicalStandardization`` ready for ``nutpie`` ``with_data``.
    """
    log_pairs: list[tuple[NDArray[np.float64], NDArray[np.float64]]] = []
    midpoints: list[float] = []
    shifts: list[float] = []
    within_scales: list[float] = []

    for geometry in geometries:
        pair = paired_samples[geometry]
        l_base = np.log(
            _validate_positive_latency_samples(
                pair.get("baseline", ()),
                f"{geometry}:baseline",
            )
        )
        l_cand = np.log(
            _validate_positive_latency_samples(
                pair.get("candidate", ()),
                f"{geometry}:candidate",
            )
        )
        m_base, m_cand = float(np.median(l_base)), float(np.median(l_cand))
        log_pairs.append((l_base, l_cand))
        midpoints.append(0.5 * (m_base + m_cand))
        shifts.append(m_cand - m_base)
        within_scales.append(
            0.5 * (_robust_log_scale(l_base) + _robust_log_scale(l_cand))
        )

    mean_shift = float(np.mean(np.asarray(shifts, dtype=np.float64)))
    pooled_scale = max(
        float(np.median(np.asarray(within_scales, dtype=np.float64))),
        _MIN_LOG_SCALE_FLOOR,
    )
    g_idx, b_idx, z_obs = _encode_hierarchical_blocks(
        log_pairs,
        midpoints,
        mean_shift,
        pooled_scale,
    )
    return _HierarchicalStandardization(
        g_idx=g_idx,
        b_idx=b_idx,
        z_obs=z_obs,
        block_midpoints=tuple(midpoints),
        mean_shift=mean_shift,
        pooled_scale=pooled_scale,
    )


def sample_hierarchical_group_chains(
    paired_samples: Mapping[str, Mapping[str, Sequence[float]]],
    *,
    mcmc_config: McmcSamplingConfig | None = None,
) -> dict[str, PosteriorGroupChains]:
    """Sample multi-geometry hierarchical Log-Student-t posteriors via ``nutpie``.

    Returns:
        Mapping from geometry/block name to ``PosteriorGroupChains``.
    """
    if not paired_samples:
        return {}
    geometries = list(paired_samples.keys())
    if len(geometries) == 1:
        only_geo = geometries[0]
        pair = paired_samples[only_geo]
        return {
            only_geo: sample_two_group_log_student_t(
                pair.get("baseline", ()),
                pair.get("candidate", ()),
                mcmc_config=mcmc_config,
            )
        }

    cfg = (
        mcmc_config
        if mcmc_config is not None
        else McmcSamplingConfig(target_accept=_HIER_TARGET_ACCEPT)
    )
    cfg.validate()

    std_data = _prepare_hierarchical_data(geometries, paired_samples)
    compiled = cast(
        "Any", _compile_hierarchical_log_student_t(len(geometries))
    ).with_data(
        g_idx=std_data.g_idx,
        b_idx=std_data.b_idx,
        z_obs=std_data.z_obs,
    )
    trace = cast("Any", _run_nutpie_sampler(compiled, cfg))
    theta = np.asarray(trace["posterior"]["theta_gb"].to_numpy(), dtype=np.float64)
    sigma = np.asarray(trace["posterior"]["sigma_gb"].to_numpy(), dtype=np.float64)
    divergences = int(
        np.sum(
            np.asarray(trace["sample_stats"]["diverging"].to_numpy(), dtype=np.bool_)
        )
    )
    return {
        geometry: PosteriorGroupChains(
            mu_log_base=(std_data.block_midpoints[idx] - 0.5 * std_data.mean_shift)
            + std_data.pooled_scale * theta[..., 0, idx],
            mu_log_cand=(std_data.block_midpoints[idx] + 0.5 * std_data.mean_shift)
            + std_data.pooled_scale * theta[..., 1, idx],
            sigma_log_base=std_data.pooled_scale * sigma[..., 0, idx],
            sigma_log_cand=std_data.pooled_scale * sigma[..., 1, idx],
            divergences=divergences,
        )
        for idx, geometry in enumerate(geometries)
    }


def analyze_hierarchical_benchmarks(
    paired_samples: Mapping[str, Mapping[str, Sequence[float]]],
    rope_fraction: float = 0.02,
    *,
    mcmc_config: McmcSamplingConfig | None = None,
) -> dict[str, BestResult]:
    """Analyze one or more paired benchmark geometries via hierarchical Log-Student-t MCMC.

    Returns:
        Mapping from geometry/block name to convergence-gated ``BestResult``.

    Raises:
        ValueError: If ``rope_fraction < 0.0`` or any paired series has ``< 2`` samples.
    """
    if rope_fraction < 0.0:
        msg = f"rope_fraction must be non-negative (got {rope_fraction})"
        raise ValueError(msg)
    chain_map = sample_hierarchical_group_chains(
        paired_samples, mcmc_config=mcmc_config
    )
    return {
        geometry: summarize_posterior_chains(chains, rope_fraction)
        for geometry, chains in chain_map.items()
    }


def parse_google_benchmark_json(json_path: Path) -> dict[str, list[float]]:
    """Parses Google Benchmark JSON v2 output into series of repetition times.

    Returns:
        Mapping of benchmark registration name to list of execution CPU times (ns).

    Raises:
        FileNotFoundError: If the json file does not exist.
        ValueError: If JSON format is invalid or lacks ``benchmarks``.
    """
    if not json_path.exists():
        msg = f"Benchmark output file not found: {json_path}"
        raise FileNotFoundError(msg)

    content = json_path.read_text(encoding="utf-8")
    if not content.strip():
        return {}

    try:
        raw_obj: object = json.loads(content)
    except json.JSONDecodeError as err:
        msg = f"Corrupt JSON in {json_path}: {err}"
        raise ValueError(msg) from err

    if not isinstance(raw_obj, dict):
        msg = f'Missing "benchmarks" array in {json_path}'
        raise ValueError(msg)

    raw_benchmarks: object = cast("dict[str, Any]", raw_obj).get("benchmarks")
    if not isinstance(raw_benchmarks, list):
        msg = f'Missing "benchmarks" array in {json_path}'
        raise ValueError(msg)

    series: dict[str, list[float]] = {}
    for raw_entry in cast("list[object]", raw_benchmarks):
        if not isinstance(raw_entry, dict):
            continue
        entry = cast("dict[str, Any]", raw_entry)
        if entry.get("run_type", "iteration") == "aggregate":
            continue
        name = str(entry.get("name", ""))
        clean_name = (
            name.split("/repeats:", maxsplit=1)[0] if "/repeats:" in name else name
        )
        series.setdefault(clean_name, []).append(
            float(entry.get("cpu_time", entry.get("real_time", 0.0)))
        )
    return series


def summarize_samples_dataframe(
    raw_series: Mapping[str, Sequence[float]],
) -> pl.DataFrame:
    """Aggregate raw benchmark sample series into a typed Polars summary DataFrame.

    Returns:
        Sorted ``polars.DataFrame`` with per-benchmark count, mean, median, std, min,
        max, and IQR statistics.
    """
    empty_schema: dict[str, pl.DataType] = {
        "benchmark": pl.String(),
        "n_samples": pl.UInt32(),
        **dict.fromkeys(
            ("mean_ns", "median_ns", "std_ns", "min_ns", "max_ns", "iqr_ns"),
            pl.Float64(),
        ),
    }
    rows: list[dict[str, str | float]] = [
        {"benchmark": name, "time_ns": float(sample)}
        for name, samples in raw_series.items()
        for sample in samples
    ]
    if not rows:
        return pl.DataFrame(schema=empty_schema)

    return (
        pl
        .DataFrame(rows, schema={"benchmark": pl.String(), "time_ns": pl.Float64()})
        .group_by("benchmark")
        .agg(
            pl.len().cast(pl.UInt32()).alias("n_samples"),
            pl.col("time_ns").mean().alias("mean_ns"),
            pl.col("time_ns").median().alias("median_ns"),
            pl.col("time_ns").std().fill_null(0.0).alias("std_ns"),
            pl.col("time_ns").min().alias("min_ns"),
            pl.col("time_ns").max().alias("max_ns"),
            (pl.col("time_ns").quantile(0.75) - pl.col("time_ns").quantile(0.25)).alias(
                "iqr_ns"
            ),
        )
        .sort("benchmark")
    )


def results_to_dataframe(benchmark_results: Mapping[str, BestResult]) -> pl.DataFrame:
    """Convert a mapping of ``BestResult`` outcomes into a Polars DataFrame.

    Returns:
        Sorted ``polars.DataFrame`` containing Bayesian ROPE and MCMC diagnostic columns.
    """
    schema: dict[str, pl.DataType] = {
        "geometry": pl.String(),
        **dict.fromkeys(
            [
                "baseline_mean",
                "candidate_mean",
                "relative_diff_percent",
                "hdi_95_low",
                "hdi_95_high",
                "p_better",
                "p_same",
                "p_worse",
                "p_inconclusive",
                "effect_size",
                "rhat",
                "ess_bulk",
                "ess_tail",
            ],
            pl.Float64(),
        ),
        "divergences": pl.Int64(),
        "converged": pl.Boolean(),
        "decision_valid": pl.Boolean(),
        "verdict": pl.String(),
    }
    if not benchmark_results:
        return pl.DataFrame(schema=schema)

    records = [
        {
            "geometry": name,
            **{k: v for k, v in asdict(res).items() if k != "hdi_95"},
            "hdi_95_low": res.hdi_95[0],
            "hdi_95_high": res.hdi_95[1],
        }
        for name, res in benchmark_results.items()
    ]
    return pl.DataFrame(records, schema=schema).sort("geometry")


def _extract_report_metadata(meta: Mapping[str, Any]) -> tuple[float, int]:
    """Resolves ``rope_percent`` and ``repetitions`` from top-level or nested config.

    Returns:
        Tuple of ``(rope_percent, repetitions)``.
    """
    raw_cfg: object = meta.get("config")
    cfg: dict[str, Any] = (
        cast("dict[str, Any]", raw_cfg) if isinstance(raw_cfg, dict) else {}
    )
    rope_pct = meta.get("rope_percent") or cfg.get("rope_percent")
    if rope_pct is None:
        raw_frac = meta.get("rope_fraction")
        if raw_frac is None:
            raw_frac = cfg.get("rope_fraction")
        rope_pct = (
            float(raw_frac) * _PCT_SCALE if raw_frac is not None else _DEFAULT_ROPE_PCT
        )
    reps = meta.get("repetitions") or cfg.get("repetitions") or _DEFAULT_REPS
    return float(rope_pct), int(reps)


def _format_host_label(meta: Mapping[str, Any]) -> str:
    """Format human-readable host label from telemetry metadata.

    Returns:
        Formatted host description string.
    """
    raw_host: object = meta.get("host", {})
    host_info: dict[str, Any] = (
        cast("dict[str, Any]", raw_host) if isinstance(raw_host, dict) else {}
    )
    sys_name = str(host_info.get("system", "Darwin"))
    machine = str(host_info.get("machine", "arm64"))
    cpu_brand = host_info.get("cpu_brand")
    p_mhz = host_info.get("pcore_max_mhz")
    host_label = f"{sys_name} {machine}"
    if cpu_brand:
        freq_note = f" @ {float(p_mhz):.0f} MHz P-core" if p_mhz else ""
        host_label += f" ({cpu_brand}{freq_note})"
    return host_label


def _resolve_overall_verdict(
    benchmark_results: Mapping[str, BestResult],
) -> tuple[str, str]:
    """Resolve overall status headline and recommendation for Markdown summary.

    Returns:
        Tuple of ``(overall_status, recommendation)``.
    """
    if any(
        (not res.decision_valid)
        or (not res.converged)
        or res.verdict == "NON_CONVERGED_INVALID"
        for res in benchmark_results.values()
    ):
        return (
            "🚫 **INVALID: MCMC Convergence Diagnostics Breached Gate**",
            "**HOLD**: R-hat <= 1.01, ESS >= 400, and 0 divergences are required.",
        )
    if any(
        res.verdict in {"REVERT_REGRESSION", "POSSIBLE_REGRESSION"}
        for res in benchmark_results.values()
    ):
        return (
            "⚠️ **REGRESSION DETECTED: Candidate Slower than Baseline**",
            "**REVERT**: Discard changes; performance regressed.",
        )
    if any(res.verdict == "PROCEED_PROMOTE" for res in benchmark_results.values()):
        return (
            "🚀 **PROCEED: Candidate is Statistically Superior**",
            "**PROMOTE**: Candidate improved performance without regressions.",
        )
    return (
        "⚖️ **EQUIVALENT: Candidate Matches Baseline within ROPE**",
        "**PRESERVE**: Code is functionally equivalent with no speedup.",
    )


def _format_latency_ns(latency_ns: float) -> str:
    """Format latency in nanoseconds or microseconds for Markdown tables.

    Returns:
        Formatted string with ``ns`` or ``us`` unit.
    """
    if latency_ns < _NS_PER_US:
        return f"{latency_ns:.1f} ns"
    return f"{latency_ns / _NS_PER_US:.2f} us"


def _format_markdown_table_row(row: Mapping[str, Any]) -> str:
    """Format a single Polars summary row as a Markdown table line.

    Returns:
        Formatted Markdown table row string.
    """
    verdict = str(row["verdict"])
    verdict_icon = _VERDICT_ICONS.get(verdict, verdict)
    return (
        f"| `{row['geometry']}` "
        f"| {_format_latency_ns(float(row['baseline_mean']))} "
        f"| {_format_latency_ns(float(row['candidate_mean']))} "
        f"| **{float(row['relative_diff_percent']):+.2f}%** "
        f"| `[{float(row['hdi_95_low']):.1f}%, {float(row['hdi_95_high']):.1f}%]` "
        f"| **{float(row['p_better']):.4f}** "
        f"| {float(row['p_same']):.4f} "
        f"| {float(row['p_worse']):.4f} "
        f"| {float(row['rhat']):.4f} "
        f"| {float(row['ess_bulk']):.0f} / {float(row['ess_tail']):.0f} "
        f"| {int(row['divergences'])} "
        f"| {verdict_icon} |"
    )


def generate_markdown_report(
    benchmark_results: dict[str, BestResult],
    meta: dict[str, Any],
    output_path: Path,
) -> str:
    """Generates GitHub-flavored Markdown report in ``data/latest/<experiment>/report.md``.

    Returns:
        Generated Markdown string.
    """
    exp_name = str(meta.get("experiment", "bitmap_flip"))
    commit = str(meta.get("git_commit", "unknown"))[:7]
    date_str = str(meta.get("timestamp", datetime.now(UTC).isoformat()))
    rope_pct, reps = _extract_report_metadata(meta)
    overall_status, recommendation = _resolve_overall_verdict(benchmark_results)

    lines: list[str] = [
        f"# Benchmark Analysis: {exp_name}",
        "",
        f"**Status:** {overall_status}  ",
        (
            f"**Date:** {date_str} | **Commit:** `{commit}` | "
            f"**ROPE:** $\\pm {rope_pct:.1f}\\%$ | **Reps:** {reps}  "
        ),
        f"**Host:** {_format_host_label(meta)} | **QoS:** User-Interactive  ",
        "",
        (
            "| Geometry | Baseline Mean | Candidate Mean | Rel Diff | 95% HDI | "
            "P(Better) | P(Same) | P(Worse) | R-hat | ESS (Bulk/Tail) | Div | Verdict |"
        ),
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        *(
            _format_markdown_table_row(row)
            for row in results_to_dataframe(benchmark_results).iter_rows(named=True)
        ),
        "",
        "### Decision Summary",
        f"- **Recommendation:** {recommendation}",
        f"- **Evaluated Geometries:** {len(benchmark_results)} registered benchmark pairs.",
        "",
    ]

    report_content = "\n".join(lines)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report_content, encoding="utf-8")
    return report_content


def _populate_plotly_figure(
    fig_obj: object,
    go_obj: object,
    benchmark_results: Mapping[str, BestResult],
    raw_series: Mapping[str, Mapping[str, list[float]]],
) -> None:
    """Populate all four Plotly report subplots with BEST and trace series."""
    fig = cast("Any", fig_obj)
    go = cast("Any", go_obj)
    geometries = list(benchmark_results.keys())
    names = [g.replace("BM_FlipBitmap_", "") for g in geometries]

    for label, key, vals in (
        (
            "Baseline",
            "baseline",
            [benchmark_results[g].baseline_mean for g in geometries],
        ),
        (
            "Candidate",
            "candidate",
            [benchmark_results[g].candidate_mean for g in geometries],
        ),
    ):
        fig.add_trace(
            go.Bar(name=label, x=names, y=vals, marker_color=_PLOTLY_COLORS[key]),
            row=1,
            col=1,
        )

    diffs = [benchmark_results[g].relative_diff_percent for g in geometries]
    fig.add_trace(
        go.Bar(
            name="Rel Diff (%)",
            x=names,
            y=diffs,
            error_y={
                "type": "data",
                "symmetric": False,
                "array": [
                    benchmark_results[geo].hdi_95[1] - diffs[idx]
                    for idx, geo in enumerate(geometries)
                ],
                "arrayminus": [
                    diffs[idx] - benchmark_results[geo].hdi_95[0]
                    for idx, geo in enumerate(geometries)
                ],
            },
            marker_color=[
                _PLOTLY_COLORS["regression"] if d > 0.0 else _PLOTLY_COLORS["candidate"]
                for d in diffs
            ],
        ),
        row=1,
        col=2,
    )

    for label, color_key, vals in (
        ("P(Better)", "candidate", [benchmark_results[g].p_better for g in geometries]),
        ("P(Same)", "neutral", [benchmark_results[g].p_same for g in geometries]),
        ("P(Worse)", "regression", [benchmark_results[g].p_worse for g in geometries]),
    ):
        fig.add_trace(
            go.Bar(name=label, x=names, y=vals, marker_color=_PLOTLY_COLORS[color_key]),
            row=2,
            col=1,
        )

    target_geo = next((g for g in geometries if "1366x768" in g), geometries[0])
    target_data = raw_series.get(target_geo, {})
    for label, key in (
        ("Baseline Trace", "baseline"),
        ("Candidate Trace", "candidate"),
    ):
        trace_vals = target_data.get(key, [])
        if trace_vals:
            fig.add_trace(
                go.Scatter(
                    name=label,
                    x=list(range(1, len(trace_vals) + 1)),
                    y=trace_vals,
                    mode="lines+markers",
                    line={"color": _PLOTLY_COLORS[key]},
                ),
                row=2,
                col=2,
            )


def generate_plotly_html_report(
    benchmark_results: dict[str, BestResult],
    raw_series: dict[str, dict[str, list[float]]],
    output_path: Path,
    meta: dict[str, Any] | None = None,
    template: PlotlyTemplate = "plotly_white",
) -> None:
    """Generates standalone interactive Plotly HTML report with explicit theme template.

    Raises:
        ValueError: If ``template`` is not one of ``plotly_white`` or ``plotly_dark``.
    """
    if template not in _VALID_PLOTLY_TEMPLATES:
        msg = f"Unsupported Plotly template {template!r}"
        raise ValueError(msg)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    rope_str = ""
    if meta is not None:
        rope_pct, reps = _extract_report_metadata(meta)
        rope_str = f" (ROPE: ±{rope_pct:.1f}%, Reps: {reps})"

    if not benchmark_results:
        output_path.write_text(
            f"<html><body><h1>Benchmark Report{rope_str}</h1>"
            "<p>No benchmarks analyzed.</p></body></html>",
            encoding="utf-8",
        )
        return

    fig = cast("Any", _subplots).make_subplots(
        rows=2,
        cols=2,
        subplot_titles=(
            "Geometric Latency Location by Geometry (ns)",
            "Relative Latency Difference (%) & 95% HDI",
            "Posterior Probabilities: P(Better), P(Same), P(Worse)",
            "Repetition Latency Trace (Canonical Geometry)",
        ),
        vertical_spacing=0.15,
        horizontal_spacing=0.12,
    )
    _populate_plotly_figure(fig, cast("Any", _go), benchmark_results, raw_series)
    fig.update_layout(
        title_text=f"Bayesian Hierarchical Log-Student-t MCMC Report{rope_str}",
        barmode="group",
        height=900,
        showlegend=True,
        template=template,
    )
    fig.write_html(str(output_path), include_plotlyjs=True)


def _read_git_head_sha() -> str:
    """Resolve current git HEAD commit SHA, returning ``'unknown'`` on failure.

    Returns:
        Git commit SHA string or ``'unknown'``.
    """
    with contextlib.suppress(subprocess.SubprocessError, OSError):
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    return "unknown"


def _benchmark_blocks_promotion(item_dict: Mapping[str, Any]) -> bool:
    """Return True when a serialized geometry analysis blocks baseline promotion.

    Returns:
        True if regression or non-convergence blocks promotion.
    """
    if item_dict.get("verdict") in {"REVERT_REGRESSION", "NON_CONVERGED_INVALID"}:
        return True
    if item_dict.get("converged") is False or item_dict.get("decision_valid") is False:
        return True
    return float(item_dict.get("p_worse", 0.0)) > _POSSIBLE_REGRESSION_P_WORSE


def promote_to_baseline(
    latest_dir: Path,
    baseline_dir: Path,
    force: bool = False,
) -> bool:
    """Promotes latest experiment data to baseline if Bayesian & MCMC gates pass.

    Returns:
        True if promoted successfully, False otherwise.

    Raises:
        FileNotFoundError: If ``latest_dir`` does not exist.
    """
    if not latest_dir.exists():
        msg = f"Source latest directory {latest_dir} does not exist"
        raise FileNotFoundError(msg)

    logger = _get_logger()
    analysis_file = latest_dir / "analysis.json"
    if not force and analysis_file.exists() and baseline_dir.exists():
        with contextlib.suppress(json.JSONDecodeError, KeyError, TypeError):
            raw_obj: object = json.loads(analysis_file.read_text(encoding="utf-8"))
            raw_benchmarks: object = (
                cast("dict[str, Any]", raw_obj).get("benchmarks", {})
                if isinstance(raw_obj, dict)
                else {}
            )
            benchmarks: dict[str, Any] = (
                cast("dict[str, Any]", raw_benchmarks)
                if isinstance(raw_benchmarks, dict)
                else {}
            )
            for item in benchmarks.values():
                if isinstance(item, dict) and _benchmark_blocks_promotion(
                    cast("dict[str, Any]", item)
                ):
                    logger.warning(
                        "baseline_promotion_rejected",
                        latest_dir=str(latest_dir),
                        baseline_dir=str(baseline_dir),
                    )
                    return False

    baseline_dir.parent.mkdir(parents=True, exist_ok=True)
    if baseline_dir.exists():
        shutil.rmtree(baseline_dir)
    shutil.copytree(latest_dir, baseline_dir)
    (baseline_dir / "baseline_meta.json").write_text(
        json.dumps(
            {
                "promoted_at": datetime.now(UTC).isoformat(),
                "promoted_git_commit": _read_git_head_sha(),
                "promoted_by": "bayesian_compare",
                "criteria_met": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    logger.info(
        "baseline_promoted", latest_dir=str(latest_dir), baseline_dir=str(baseline_dir)
    )
    return True


def serialize_results(results: dict[str, BestResult]) -> dict[str, Any]:
    """Serializes ``BestResult`` mapping into a JSON-compatible dictionary.

    Returns:
        Dictionary mapping benchmark names to dictionary representations.
    """
    return {name: asdict(res) for name, res in results.items()}


def _pair_raw_series(
    raw_series: Mapping[str, list[float]],
    rope_fraction: float,
) -> tuple[dict[str, dict[str, list[float]]], dict[str, BestResult]]:
    """Pair ``_Baseline/`` and ``_Candidate/`` series and run hierarchical MCMC.

    Returns:
        Tuple of ``(paired_samples, results)``.

    Raises:
        ValueError: If any benchmark series has fewer than 2 repetitions.
    """
    paired: dict[str, dict[str, list[float]]] = {}
    for name, samples in raw_series.items():
        for tag, role in (("_Baseline/", "baseline"), ("_Candidate/", "candidate")):
            if tag in name:
                if len(samples) < _MIN_SAMPLE_COUNT:
                    msg = f"Benchmark series {name!r} requires >= {_MIN_SAMPLE_COUNT} repetitions"
                    raise ValueError(msg)
                paired.setdefault(name.split(tag, 1)[1], {})[role] = samples

    complete_pairs = {
        geo: pair
        for geo, pair in paired.items()
        if "baseline" in pair and "candidate" in pair
    }
    if not complete_pairs:
        return paired, {}
    return paired, analyze_hierarchical_benchmarks(
        complete_pairs, rope_fraction=rope_fraction
    )


app = App(
    name="bayesian-compare",
    help="Analyze Google Benchmark JSON results with hierarchical nutpie MCMC + ROPE.",
    result_action="return_value",
)


@app.default
def _cli_analyze(
    *,
    input_json: Annotated[
        Path,
        Parameter(name="--input", help="Path to Google Benchmark JSON output."),
    ],
    output_dir: Annotated[
        Path | None,
        Parameter(name="--output-dir", help="Directory for reports."),
    ] = None,
    rope: Annotated[
        float,
        Parameter(name="--rope", help="ROPE half-width fraction (default: 0.02)."),
    ] = 0.02,
    template: Annotated[
        PlotlyTemplate,
        Parameter(name="--template", help="Plotly HTML report theme template."),
    ] = "plotly_white",
    experiment: Annotated[
        str,
        Parameter(name="--experiment", help="Experiment title for report header."),
    ] = "benchmark",
) -> int:
    """Run hierarchical Log-Student-t MCMC comparison on Google Benchmark JSON.

    Returns:
        Exit code 0 on success or 1 if no paired benchmark series were found.
    """
    logger = _get_logger()
    raw_series = parse_google_benchmark_json(input_json)
    paired_samples, results = _pair_raw_series(raw_series, rope_fraction=rope)
    if not results:
        logger.warning("no_paired_benchmarks", input_json=str(input_json))
        return 1

    target_dir = Path(output_dir) if output_dir is not None else Path(input_json).parent
    target_dir.mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "experiment": experiment,
        "timestamp": datetime.now(UTC).isoformat(),
        "git_commit": _read_git_head_sha(),
        "rope_fraction": rope,
        "repetitions": max(len(v) for v in raw_series.values()),
    }
    (target_dir / "analysis.json").write_text(
        json.dumps({"meta": meta, "benchmarks": serialize_results(results)}, indent=2),
        encoding="utf-8",
    )
    md_text = generate_markdown_report(results, meta, target_dir / "report.md")
    generate_plotly_html_report(
        results,
        paired_samples,
        target_dir / "report.html",
        meta=meta,
        template=template,
    )
    logger.info(
        "bayesian_analysis_complete",
        geometries=len(results),
        output_dir=str(target_dir),
    )
    sys.stdout.write(md_text)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for ``bayesian_compare``.

    Returns:
        Integer process exit code.
    """
    try:
        result = app(
            list(argv) if argv is not None else None, result_action="return_value"
        )
    except SystemExit as exc:
        code = exc.code
        return code if isinstance(code, int) else (0 if code is None else 1)
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    raise SystemExit(main())
