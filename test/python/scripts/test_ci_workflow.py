"""Regression test suite for GitHub Actions CI and security workflows.

Verifies that `.github/workflows/ci.yml`, `.github/workflows/scorecard.yml`, and
`.github/workflows/codeql.yml` preserve repository ruleset, supply-chain,
cache-isolation, and verification-gate invariants:
- `ci.yml` expands to all 20 workflow check-run names enforced on `main` under
  ruleset 24262696 (including the 3-OS `SPARK Katas` matrix, with retired Go CI
  jobs pruned).
- Triggers pull-request CI on `main`, `feat/**`, and `fix/**` to validate stacked PRs.
- Enforces least-privilege `permissions`, `persist-credentials: false`, and 40-char
  commit SHA pinning (with version comments) on every `uses:` directive.
- Isolates `build/.ccache`, `build/cargo`, and `build/miri` cache keys and
  `restore-keys` by runner OS, architecture, and build/instrumentation flavor to
  prevent cache poisoning.
- Wires `pixi run audit`, `pixi run cpp-systems-no-rtti`, and `pixi run miri-systems`
  while keeping C++ benchmarks local-only.
- Verifies `scorecard.yml` uploads SARIF results to GitHub Code Scanning and
  `codeql.yml` scans `actions`, `c-cpp`, `python`, and `rust` with SHA-pinned actions.
"""

import itertools
import json
import re
import tomllib
from pathlib import Path
from typing import cast

import pytest
import yaml

from scripts.crubit import bootstrap_crubit


REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
CI_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ci.yml"
SCORECARD_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "scorecard.yml"
CODEQL_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "codeql.yml"
SECURITY_POLICY_PATH = REPO_ROOT / "SECURITY.md"
PIXI_MANIFEST_PATH = REPO_ROOT / "pixi.toml"
RENOVATE_CONFIG_PATH = REPO_ROOT / "renovate.json5"

EXPECTED_PIXI_EXCLUDE_NEWER_CUTOFF = "3d"
EXPECTED_RENOVATE_GLOBAL_RELEASE_AGE = "3 days"
EXPECTED_RENOVATE_BUFFER_RELEASE_AGE = "4 days"
EXPECTED_RENOVATE_BUFFER_MANAGERS = frozenset({
    "pixi",
    "pep621",
    "pep723",
    "mise",
})
JSON5_TOKEN_RE = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', re.DOTALL)

EXPECTED_CACHE_ACTION = "actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9"
SHA_PINNED_USES_RE = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$"
)
USES_COMMENT_LINE_RE = re.compile(
    r"^\s*(?:-\s*)?uses:\s*[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}\s+#\s+\S+"
)
MATRIX_VAR_RE = re.compile(r"\$\{\{\s*matrix\.([A-Za-z0-9_-]+)\s*\}\}")

SPARK_KATAS_CHECK_RUN_CONTEXTS = frozenset({
    "SPARK Katas (ubuntu-latest)",
    "SPARK Katas (ubuntu-24.04-arm)",
    "SPARK Katas (macos-latest)",
})
REQUIRED_RULESET_CHECK_RUN_CONTEXTS = (
    frozenset({
        "Lint & Hygiene",
        "Python Tests (ubuntu-latest)",
        "Python Tests (ubuntu-24.04-arm)",
        "Python Tests (macos-latest)",
        "C++ Tests (ubuntu-latest)",
        "C++ Tests (ubuntu-24.04-arm)",
        "C++ Tests (macos-latest)",
        "C++ Coverage (ubuntu-latest)",
        "Sanitizers (asan)",
        "Sanitizers (ubsan)",
        "Sanitizers (tsan)",
        "Rust Tests (ubuntu-latest)",
        "Rust Tests (ubuntu-24.04-arm)",
        "Rust Tests (macos-latest)",
        "Rust Coverage (ubuntu-latest)",
        "Crubit Interop (ubuntu-latest)",
        "Crubit Interop (macos-latest)",
    })
    | SPARK_KATAS_CHECK_RUN_CONTEXTS
)
EXPECTED_CHECK_RUN_CONTEXTS = REQUIRED_RULESET_CHECK_RUN_CONTEXTS
EXPECTED_CHECK_RUN_COUNT = len(EXPECTED_CHECK_RUN_CONTEXTS)
EXPECTED_CODEQL_BUILD_MODES: dict[str, str] = {
    "actions": "none",
    "c-cpp": "manual",
    "python": "none",
    "rust": "none",
}

EXPECTED_CCACHE_FLAVORS: dict[str, tuple[str, ...]] = {
    "cpp-tests": ("release",),
    "cpp-coverage": ("coverage",),
    "sanitizers": ("asan", "ubsan", "tsan"),
    "crubit-interop": ("crubit",),
}
EXPECTED_CCACHE_HASH_GLOB = (
    "hashFiles('pixi.lock', 'CMakeLists.txt', 'CMakePresets.json', 'cmake/**')"
)
EXPECTED_CARGO_PATHS = (
    "~/.cargo/registry/index",
    "~/.cargo/registry/cache",
    "~/.cargo/git/db",
    "build/cargo",
)


def _as_str_dict(value: object, context: str) -> dict[str, object]:
    """Validates and narrows an arbitrary YAML value to a string-keyed mapping.

    Args:
        value: Deserialized YAML object to inspect.
        context: Human-readable location label for error reporting.

    Returns:
        Dictionary with string keys.

    Raises:
        ValueError: If `value` is not a mapping with string keys.
    """
    if not isinstance(value, dict):
        msg = f"{context} must be a YAML mapping"
        raise ValueError(msg)
    raw = cast("dict[object, object]", value)
    result: dict[str, object] = {}
    for key, item in raw.items():
        if not isinstance(key, str):
            msg = f"{context} contains non-string key {key!r}"
            raise ValueError(msg)
        result[key] = item
    return result


def _load_workflow(raw_yaml: str) -> dict[str, object]:
    """Parses a GitHub Actions workflow YAML string into a normalized mapping.

    Normalizes PyYAML's YAML-1.1 boolean `True` key for unquoted `on:` blocks to `"on"`.

    Args:
        raw_yaml: Raw UTF-8 workflow YAML text.

    Returns:
        Top-level workflow dictionary with string keys.

    Raises:
        ValueError: If the YAML root is not a mapping.
    """
    parsed: object = yaml.safe_load(raw_yaml)
    if not isinstance(parsed, dict):
        msg = "Workflow YAML must deserialize to a mapping"
        raise ValueError(msg)
    raw_map = cast("dict[object, object]", parsed)
    normalized: dict[str, object] = {}
    for key, value in raw_map.items():
        str_key = "on" if key is True else key
        if not isinstance(str_key, str):
            msg = f"Unexpected non-string workflow key: {key!r}"
            raise ValueError(msg)
        normalized[str_key] = value
    return normalized


def _get_jobs(workflow: dict[str, object]) -> dict[str, dict[str, object]]:
    """Extracts typed job mappings from a parsed workflow.

    Args:
        workflow: Parsed top-level workflow mapping.

    Returns:
        Mapping from job ID to its configuration dictionary.
    """
    raw_jobs = _as_str_dict(workflow.get("jobs"), "workflow.jobs")
    return {
        job_id: _as_str_dict(job_cfg, f"jobs.{job_id}")
        for job_id, job_cfg in raw_jobs.items()
    }


def _get_steps(job: dict[str, object], job_id: str) -> list[dict[str, object]]:
    """Extracts the ordered list of step mappings for a workflow job.

    Args:
        job: Job configuration mapping.
        job_id: Job identifier used in error messages.

    Returns:
        Ordered list of step dictionaries.

    Raises:
        ValueError: If `steps` is not a non-empty list of mappings.
    """
    raw_steps = job.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        msg = f"jobs.{job_id}.steps must be a non-empty list"
        raise ValueError(msg)
    items = cast("list[object]", raw_steps)
    return [
        _as_str_dict(step, f"jobs.{job_id}.steps[{idx}]")
        for idx, step in enumerate(items)
    ]


def _matrix_combinations(job: dict[str, object], job_id: str) -> list[dict[str, str]]:
    """Expands a job's `strategy.matrix` into concrete variable bindings.

    Args:
        job: Job configuration mapping.
        job_id: Job identifier for diagnostics.

    Returns:
        List of matrix binding dictionaries (`[{}]` when the job has no matrix).

    Raises:
        ValueError: If matrix dimensions are malformed.
    """
    strategy_obj = job.get("strategy")
    if strategy_obj is None:
        return [{}]
    strategy = _as_str_dict(strategy_obj, f"jobs.{job_id}.strategy")
    matrix_obj = strategy.get("matrix")
    if matrix_obj is None:
        return [{}]
    matrix = _as_str_dict(matrix_obj, f"jobs.{job_id}.strategy.matrix")

    keys: list[str] = []
    value_lists: list[list[str]] = []
    for dim_name, dim_vals in matrix.items():
        if dim_name in {"include", "exclude"}:
            msg = f"Unsupported matrix modifier {dim_name!r} in jobs.{job_id}"
            raise ValueError(msg)
        if not isinstance(dim_vals, list) or not dim_vals:
            msg = f"jobs.{job_id}.strategy.matrix.{dim_name} must be a non-empty list"
            raise ValueError(msg)
        typed_vals = [str(item) for item in cast("list[object]", dim_vals)]
        keys.append(dim_name)
        value_lists.append(typed_vals)

    return [
        dict(zip(keys, combo, strict=True)) for combo in itertools.product(*value_lists)
    ]


def _substitute_matrix_vars(template: str, combo: dict[str, str]) -> str:
    """Substitutes `${{ matrix.<key> }}` placeholders using a matrix combination.

    Args:
        template: Raw GitHub Actions string expression.
        combo: Active matrix key/value bindings.

    Returns:
        String with matrix variables resolved.
    """
    return MATRIX_VAR_RE.sub(lambda match: combo[match.group(1)], template)


def expand_check_run_names(workflow: dict[str, object]) -> list[str]:
    """Expands all workflow jobs and matrices into GitHub check-run display names.

    Args:
        workflow: Parsed top-level workflow mapping.

    Returns:
        Ordered list of expanded check-run names emitted by the workflow.

    Raises:
        ValueError: If any job omits an explicit string `name`.
    """
    names: list[str] = []
    for job_id, job in _get_jobs(workflow).items():
        raw_name = job.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            msg = f"jobs.{job_id} must declare a non-empty string 'name'"
            raise ValueError(msg)
        names.extend(
            _substitute_matrix_vars(raw_name, combo)
            for combo in _matrix_combinations(job, job_id)
        )
    return names


def validate_uses_pinning(raw_yaml: str, workflow: dict[str, object]) -> None:
    """Verifies every `uses:` action is 40-char SHA-pinned with a version comment.

    Args:
        raw_yaml: Raw workflow YAML text (used to inspect trailing `# vX.Y.Z` comments).
        workflow: Parsed top-level workflow mapping.

    Raises:
        ValueError: If any `uses:` target lacks a 40-char commit SHA or version comment.
    """
    for line_no, line in enumerate(raw_yaml.splitlines(), start=1):
        stripped = line.lstrip()
        if stripped.startswith(("uses:", "- uses:")) and not USES_COMMENT_LINE_RE.match(
            line
        ):
            msg = (
                f"Line {line_no} must pin 'uses:' to a 40-char SHA with '# <version>': "
                f"{line.strip()!r}"
            )
            raise ValueError(msg)

    for job_id, job in _get_jobs(workflow).items():
        for step in _get_steps(job, job_id):
            uses = step.get("uses")
            if uses is None:
                continue
            if not isinstance(uses, str) or not SHA_PINNED_USES_RE.match(uses):
                msg = f"jobs.{job_id} step {step.get('name')!r} has unpinned uses={uses!r}"
                raise ValueError(msg)


def _multiline_items(raw_value: object) -> tuple[str, ...]:
    """Splits a scalar or newline-delimited YAML string into non-empty lines.

    Args:
        raw_value: String value from a `path` or `restore-keys` field.

    Returns:
        Tuple of stripped non-empty lines.

    Raises:
        ValueError: If `raw_value` is not a non-empty string.
    """
    if not isinstance(raw_value, str) or not raw_value.strip():
        msg = f"Expected non-empty string, got {raw_value!r}"
        raise ValueError(msg)
    return tuple(line.strip() for line in raw_value.splitlines() if line.strip())


def _cache_steps_for_job(
    job: dict[str, object],
    job_id: str,
) -> list[dict[str, object]]:
    """Returns `with` mappings for all `actions/cache` steps in a job.

    Args:
        job: Job configuration mapping.
        job_id: Job identifier for error messages.

    Returns:
        List of `with` input dictionaries for every cache step in `job`.

    Raises:
        ValueError: If an `actions/cache` step uses a mismatched SHA or lacks `with`.
    """
    cache_inputs: list[dict[str, object]] = []
    for step in _get_steps(job, job_id):
        uses = step.get("uses")
        if isinstance(uses, str) and uses.startswith("actions/cache@"):
            if uses != EXPECTED_CACHE_ACTION:
                msg = (
                    f"jobs.{job_id} must pin actions/cache to {EXPECTED_CACHE_ACTION}, "
                    f"got {uses!r}"
                )
                raise ValueError(msg)
            cache_inputs.append(
                _as_str_dict(step.get("with"), f"jobs.{job_id} cache step with")
            )
    return cache_inputs


def validate_cache_isolation(workflow: dict[str, object]) -> None:
    """Validates `ccache`, `cargo`, and `miri` cache-key and restore-key isolation.

    Args:
        workflow: Parsed top-level workflow mapping.

    Raises:
        ValueError: If any cache omits flavor scoping or risks cross-job poisoning.
    """
    jobs = _get_jobs(workflow)
    seen_restore_prefixes: dict[str, str] = {}

    for job_id, expected_flavors in EXPECTED_CCACHE_FLAVORS.items():
        job = jobs[job_id]
        env = _as_str_dict(job.get("env"), f"jobs.{job_id}.env")
        if (
            env.get("CCACHE_BASEDIR") != "${{ github.workspace }}"
            or env.get("CCACHE_NOHASHDIR") != "true"
            or env.get("CCACHE_MAXSIZE") != "500M"
        ):
            msg = f"jobs.{job_id}.env missing required hermetic CCACHE_* settings: {env!r}"
            raise ValueError(msg)

        ccache_matches = [
            cfg
            for cfg in _cache_steps_for_job(job, job_id)
            if _multiline_items(cfg.get("path")) == ("build/.ccache",)
        ]
        if len(ccache_matches) != 1:
            msg = f"jobs.{job_id} must define exactly one build/.ccache cache step"
            raise ValueError(msg)
        ccache_cfg = ccache_matches[0]
        raw_key = str(ccache_cfg.get("key", ""))
        raw_restore = _multiline_items(ccache_cfg.get("restore-keys"))

        combos = _matrix_combinations(job, job_id)
        resolved_prefixes: list[str] = []
        for combo in combos:
            resolved_key = _substitute_matrix_vars(raw_key, combo)
            if EXPECTED_CCACHE_HASH_GLOB not in resolved_key:
                msg = f"jobs.{job_id} ccache key missing {EXPECTED_CCACHE_HASH_GLOB}"
                raise ValueError(msg)
            for restore_entry in raw_restore:
                resolved_restore = _substitute_matrix_vars(restore_entry, combo)
                if not resolved_key.startswith(resolved_restore):
                    msg = (
                        f"jobs.{job_id} ccache key {resolved_key!r} does not start "
                        f"with restore-key {resolved_restore!r}"
                    )
                    raise ValueError(msg)
                resolved_prefixes.append(resolved_restore)

        expected_prefix_set = {
            f"ccache-${{{{ runner.os }}}}-${{{{ runner.arch }}}}-{flavor}-"
            for flavor in expected_flavors
        }
        if set(resolved_prefixes) != expected_prefix_set:
            msg = (
                f"jobs.{job_id} ccache restore-keys {set(resolved_prefixes)!r} != "
                f"expected {expected_prefix_set!r}"
            )
            raise ValueError(msg)

        for prefix in expected_prefix_set:
            owner = seen_restore_prefixes.get(prefix)
            if owner is not None and owner != job_id:
                msg = f"Duplicate ccache prefix {prefix!r} between {owner} and {job_id}"
                raise ValueError(msg)
            seen_restore_prefixes[prefix] = job_id

    _validate_rust_and_miri_caches(jobs)
    _validate_mise_caches(jobs)
    _validate_crubit_cache(jobs)
    _validate_alire_cache(jobs)


def _validate_rust_and_miri_caches(jobs: dict[str, dict[str, object]]) -> None:
    """Verifies distinct Cargo caches (`rust-tests` vs `rust-coverage`) and Miri cache.

    Args:
        jobs: Mapping of all workflow jobs.

    Raises:
        ValueError: If Cargo or Miri cache configurations allow cross-flavor poisoning.
    """
    rust_test_caches = _cache_steps_for_job(jobs["rust-tests"], "rust-tests")
    rust_cov_caches = _cache_steps_for_job(jobs["rust-coverage"], "rust-coverage")

    cargo_test_cfgs = [
        cfg
        for cfg in rust_test_caches
        if _multiline_items(cfg.get("path")) == EXPECTED_CARGO_PATHS
    ]
    cargo_cov_cfgs = [
        cfg
        for cfg in rust_cov_caches
        if _multiline_items(cfg.get("path")) == EXPECTED_CARGO_PATHS
    ]
    if len(cargo_test_cfgs) != 1 or len(cargo_cov_cfgs) != 1:
        msg = "Both rust-tests and rust-coverage must cache EXPECTED_CARGO_PATHS once"
        raise ValueError(msg)

    test_key = str(cargo_test_cfgs[0].get("key", ""))
    cov_key = str(cargo_cov_cfgs[0].get("key", ""))
    expected_test_prefix = "cargo-test-${{ runner.os }}-${{ runner.arch }}-"
    expected_cov_prefix = "cargo-cov-${{ runner.os }}-${{ runner.arch }}-"
    expected_cargo_hash = "hashFiles('Cargo.lock', '**/Cargo.toml', 'pixi.lock')"

    if not test_key.startswith(expected_test_prefix) or _multiline_items(
        cargo_test_cfgs[0].get("restore-keys")
    ) != (expected_test_prefix,):
        msg = f"rust-tests Cargo cache must isolate under {expected_test_prefix!r}"
        raise ValueError(msg)
    if not cov_key.startswith(expected_cov_prefix) or _multiline_items(
        cargo_cov_cfgs[0].get("restore-keys")
    ) != (expected_cov_prefix,):
        msg = f"rust-coverage Cargo cache must isolate under {expected_cov_prefix!r}"
        raise ValueError(msg)
    if expected_cargo_hash not in test_key or expected_cargo_hash not in cov_key:
        msg = f"Cargo cache keys must hash {expected_cargo_hash}"
        raise ValueError(msg)

    _validate_miri_cache(rust_test_caches)


def _validate_miri_cache(rust_test_caches: list[dict[str, object]]) -> None:
    """Verifies the dedicated `build/miri` toolchain and sysroot cache step.

    Args:
        rust_test_caches: Cache step `with` inputs defined on `rust-tests`.

    Raises:
        ValueError: If `build/miri` cache step is missing or misconfigured.
    """
    miri_cfgs = [
        cfg
        for cfg in rust_test_caches
        if _multiline_items(cfg.get("path")) == ("build/miri",)
    ]
    if len(miri_cfgs) != 1:
        msg = "rust-tests must define a dedicated path='build/miri' cache step"
        raise ValueError(msg)

    miri_key = str(miri_cfgs[0].get("key", ""))
    miri_restore = _multiline_items(miri_cfgs[0].get("restore-keys"))
    expected_miri_prefix = "miri-${{ runner.os }}-${{ runner.arch }}-"
    expected_miri_hash = "hashFiles('scripts/ci/run_miri.py', 'pixi.lock')"
    if (
        not miri_key.startswith(expected_miri_prefix)
        or expected_miri_hash not in miri_key
        or miri_restore != (expected_miri_prefix,)
    ):
        msg = f"Invalid Miri cache configuration: key={miri_key!r}, restore={miri_restore!r}"
        raise ValueError(msg)


def _validate_mise_caches(jobs: dict[str, dict[str, object]]) -> None:
    """Verifies `build/mise` caching on `lint-and-hygiene` and `rust-coverage` only.

    Args:
        jobs: Mapping of all workflow jobs.

    Raises:
        ValueError: If `build/mise` cache steps are missing, misconfigured, or
            present on jobs that do not invoke `mise` (such as `rust-tests`).
    """
    expected_mise_jobs = frozenset({"lint-and-hygiene", "rust-coverage"})
    expected_mise_prefix = "mise-${{ runner.os }}-${{ runner.arch }}-"
    expected_mise_key = "mise-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('mise.toml', 'mise.lock') }}"

    for job_id, job in jobs.items():
        mise_cfgs = [
            cfg
            for cfg in _cache_steps_for_job(job, job_id)
            if _multiline_items(cfg.get("path")) == ("build/mise",)
        ]
        if job_id not in expected_mise_jobs:
            if mise_cfgs:
                msg = f"jobs.{job_id} must not cache path='build/mise'"
                raise ValueError(msg)
            continue

        if len(mise_cfgs) != 1:
            msg = f"jobs.{job_id} must define exactly one path='build/mise' cache step"
            raise ValueError(msg)

        mise_key = str(mise_cfgs[0].get("key", ""))
        mise_restore = _multiline_items(mise_cfgs[0].get("restore-keys"))
        if mise_key != expected_mise_key or mise_restore != (expected_mise_prefix,):
            msg = (
                f"Invalid mise cache configuration on jobs.{job_id}: "
                f"key={mise_key!r}, restore={mise_restore!r}"
            )
            raise ValueError(msg)


def _validate_crubit_cache(jobs: dict[str, dict[str, object]]) -> None:
    """Verifies the `build/crubit` cache key stays pinned to `bootstrap_crubit.CRUBIT_COMMIT`.

    Args:
        jobs: Mapping of all workflow jobs.

    Raises:
        ValueError: If the `crubit-interop` cache step is missing or drifts from
            `scripts/crubit/bootstrap_crubit.py`'s pinned `CRUBIT_COMMIT`.
    """
    crubit_caches = _cache_steps_for_job(jobs["crubit-interop"], "crubit-interop")
    crubit_cfgs = [
        cfg
        for cfg in crubit_caches
        if _multiline_items(cfg.get("path")) == ("build/crubit",)
    ]
    if len(crubit_cfgs) != 1:
        msg = "crubit-interop must define exactly one path='build/crubit' cache step"
        raise ValueError(msg)

    expected_key = (
        f"crubit-${{{{ runner.os }}}}-${{{{ runner.arch }}}}-"
        f"{bootstrap_crubit.CRUBIT_COMMIT}-"
        "${{ hashFiles('scripts/crubit/bootstrap_crubit.py', 'pixi.toml', 'pixi.lock', 'pyproject.toml') }}"
    )
    actual_key = str(crubit_cfgs[0].get("key", ""))
    if actual_key != expected_key:
        msg = (
            "crubit-interop build/crubit cache key drifted from bootstrap_crubit.CRUBIT_COMMIT: "
            f"got {actual_key!r}, expected {expected_key!r}"
        )
        raise ValueError(msg)


def _validate_alire_cache(jobs: dict[str, dict[str, object]]) -> None:
    """Verifies the dedicated Alire crate cache step on `spark-katas`.

    Args:
        jobs: Mapping of all workflow jobs.

    Raises:
        ValueError: If `spark-katas` Alire cache step is missing or misconfigured.
    """
    alire_caches = _cache_steps_for_job(jobs["spark-katas"], "spark-katas")
    expected_alire_paths = ("~/.local/share/alire", "~/.config/alire")
    alire_cfgs = [
        cfg
        for cfg in alire_caches
        if _multiline_items(cfg.get("path")) == expected_alire_paths
    ]
    if len(alire_cfgs) != 1:
        msg = "spark-katas must define a dedicated Alire cache step for ~/.local/share/alire and ~/.config/alire"
        raise ValueError(msg)

    alire_key = str(alire_cfgs[0].get("key", ""))
    alire_restore = _multiline_items(alire_cfgs[0].get("restore-keys"))
    expected_alire_prefix = "alire-${{ runner.os }}-${{ runner.arch }}-alr2.1.1-"
    if (
        not alire_key.startswith(expected_alire_prefix)
        or "hashFiles('scripts/ci/setup_alire.py', 'alire.toml'" not in alire_key
        or alire_restore != (expected_alire_prefix,)
    ):
        msg = f"Invalid Alire cache configuration: key={alire_key!r}, restore={alire_restore!r}"
        raise ValueError(msg)


@pytest.mark.unit
class TestContinuousIntegrationWorkflow:
    """Verifies live `.github/workflows/ci.yml` structure, caches, and gates."""

    def test_preserves_required_ruleset_check_run_contexts(self) -> None:
        """Verify ci.yml emits all 20 required ruleset check runs (including SPARK Katas)."""
        raw_yaml = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
        workflow = _load_workflow(raw_yaml)
        jobs = _get_jobs(workflow)
        expanded = expand_check_run_names(workflow)

        assert "go-tests" not in jobs
        assert "go-coverage" not in jobs
        assert "spark-katas" in jobs
        assert len(expanded) == EXPECTED_CHECK_RUN_COUNT, (
            f"Expected {EXPECTED_CHECK_RUN_COUNT} check runs, got {len(expanded)}: {expanded}"
        )
        assert len(set(expanded)) == EXPECTED_CHECK_RUN_COUNT, (
            f"Duplicate check-run names: {expanded}"
        )
        expanded_set = frozenset(expanded)
        assert expanded_set >= SPARK_KATAS_CHECK_RUN_CONTEXTS
        assert expanded_set == REQUIRED_RULESET_CHECK_RUN_CONTEXTS

    def test_triggers_pull_request_ci_on_stacked_feature_and_fix_branches(self) -> None:
        """Verify pull_request.branches covers main, feat/**, and fix/** stacks."""
        raw_yaml = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
        workflow = _load_workflow(raw_yaml)
        on_cfg = _as_str_dict(workflow.get("on"), "workflow.on")
        pr_cfg = _as_str_dict(on_cfg.get("pull_request"), "workflow.on.pull_request")
        assert pr_cfg.get("branches") == ["main", "feat/**", "fix/**"]

    def test_enforces_least_privilege_and_sha_pinned_actions(self) -> None:
        """Verify contents:read permissions, persist-credentials:false, and SHA pins."""
        raw_yaml = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
        workflow = _load_workflow(raw_yaml)

        permissions = _as_str_dict(workflow.get("permissions"), "workflow.permissions")
        assert permissions == {"contents": "read"}

        validate_uses_pinning(raw_yaml, workflow)

        for job_id, job in _get_jobs(workflow).items():
            for step in _get_steps(job, job_id):
                uses = step.get("uses")
                if isinstance(uses, str) and uses.startswith("actions/checkout@"):
                    with_cfg = _as_str_dict(
                        step.get("with"),
                        f"jobs.{job_id} checkout with",
                    )
                    assert with_cfg.get("persist-credentials") is False, (
                        f"jobs.{job_id} checkout must set persist-credentials: false"
                    )

    def test_isolates_ccache_cargo_and_miri_caches_by_flavor(self) -> None:
        """Verify ccache, Cargo, and Miri caches cannot poison across flavors."""
        raw_yaml = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
        workflow = _load_workflow(raw_yaml)
        validate_cache_isolation(workflow)

    def test_wires_mise_lock_check_and_github_token_env(self) -> None:
        """Verify mise lockfile check and MISE_GITHUB_TOKEN wiring in CI."""
        workflow = _load_workflow(CI_WORKFLOW_PATH.read_text(encoding="utf-8"))
        jobs = _get_jobs(workflow)

        lint_steps = {
            str(step.get("name")): step
            for step in _get_steps(jobs["lint-and-hygiene"], "lint-and-hygiene")
        }
        lock_step = lint_steps["Verify mise lockfile consistency"]
        assert str(lock_step.get("run", "")).strip() == "pixi run tools-lock-check"
        for step_name in (
            "Verify mise lockfile consistency",
            "Run Python and Cargo dependency and vulnerability audit",
        ):
            step_env = _as_str_dict(
                lint_steps[step_name].get("env"),
                f"lint-and-hygiene {step_name} env",
            )
            assert step_env.get("MISE_GITHUB_TOKEN") == "${{ secrets.GITHUB_TOKEN }}"

        rust_cov_steps = {
            str(step.get("name")): step
            for step in _get_steps(jobs["rust-coverage"], "rust-coverage")
        }
        cov_step = rust_cov_steps[
            "Build, test, and enforce Rust line coverage (>= 85%)"
        ]
        cov_env = _as_str_dict(cov_step.get("env"), "rust-coverage cov step env")
        assert cov_env.get("MISE_GITHUB_TOKEN") == "${{ secrets.GITHUB_TOKEN }}"

    def test_wires_no_rtti_miri_and_cargo_audit_gates_without_benchmarks(self) -> None:
        """Verify new Issue #106 gates run in CI while benchmarks stay local-only."""
        raw_yaml = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
        workflow = _load_workflow(raw_yaml)
        jobs = _get_jobs(workflow)

        lint_steps = {
            str(step.get("name")): str(step.get("run", "")).strip()
            for step in _get_steps(jobs["lint-and-hygiene"], "lint-and-hygiene")
            if "run" in step
        }
        assert lint_steps.get("Verify Pixi lockfile consistency") == "pixi lock --check"
        assert (
            lint_steps.get("Run Python and Cargo dependency and vulnerability audit")
            == "pixi run audit"
        )

        expected_pixi_envs: dict[str, str] = {
            "lint-and-hygiene": "default",
            "python-tests": "default",
            "cpp-tests": "ci-cpp",
            "cpp-coverage": "ci-cpp",
            "sanitizers": "ci-cpp",
            "rust-tests": "ci-rust",
            "rust-coverage": "ci-rust",
            "crubit-interop": "ci-cpp",
            "spark-katas": "ci-spark",
        }
        for job_id, job in jobs.items():
            for step in _get_steps(job, job_id):
                uses = step.get("uses")
                if isinstance(uses, str) and uses.startswith("prefix-dev/setup-pixi@"):
                    with_cfg = _as_str_dict(
                        step.get("with"),
                        f"jobs.{job_id} setup-pixi with",
                    )
                    assert with_cfg.get("locked") is True, (
                        f"jobs.{job_id} setup-pixi must set locked: true"
                    )
                    assert with_cfg.get("environments") == expected_pixi_envs[job_id], (
                        f"jobs.{job_id} setup-pixi must select environments="
                        f"{expected_pixi_envs[job_id]!r}, got {with_cfg.get('environments')!r}"
                    )

        cpp_steps = {
            str(step.get("name")): str(step.get("run", "")).strip()
            for step in _get_steps(jobs["cpp-tests"], "cpp-tests")
            if "run" in step
        }
        assert (
            cpp_steps.get("Configure, build, and test (release)")
            == "pixi run -e ci-cpp cpp-release"
        )
        assert (
            cpp_steps.get("Verify systems C++23 -fno-exceptions -fno-rtti gate")
            == "pixi run -e ci-cpp cpp-systems-no-rtti"
        )

        rust_steps = {
            str(step.get("name")): str(step.get("run", "")).strip()
            for step in _get_steps(jobs["rust-tests"], "rust-tests")
            if "run" in step
        }
        assert rust_steps.get("Run Rust test suite") == "pixi run -e ci-rust test-rust"
        assert (
            rust_steps.get("Run Miri unsafe verification on systems crate")
            == "pixi run -e ci-rust miri-systems"
        )

        spark_step_objs = _get_steps(jobs["spark-katas"], "spark-katas")
        setup_alire_steps = [
            step
            for step in spark_step_objs
            if isinstance(step.get("uses"), str)
            and str(step.get("uses")).startswith("alire-project/setup-alire@")
        ]
        assert len(setup_alire_steps) == 1
        setup_alire_with = _as_str_dict(
            setup_alire_steps[0].get("with"),
            "spark-katas setup-alire with",
        )
        assert setup_alire_with.get("cache") is False
        assert setup_alire_with.get("toolchain") == "--disable-assistant"

        spark_steps = {
            str(step.get("name")): str(step.get("run", "")).strip()
            for step in spark_step_objs
            if "run" in step
        }
        assert (
            spark_steps.get(
                "Pin Alire index, select platform GNAT toolchain & audit crate origins"
            )
            == "pixi run -e ci-spark alire-setup"
        )
        gold_step = spark_steps.get(
            "Run Gold SPARK formal proofs, gnatformat check & AUnit ASan/UBSan suite",
            "",
        )
        assert "pixi run -e ci-spark prove-katas" in gold_step
        assert "pixi run -e ci-spark ada-format-check" in gold_step
        assert "pixi run -e ci-spark test-aunit" in gold_step
        mmio_step = spark_steps.get(
            "Verify bare-metal ARM64 PL011 MMIO cross-build & spark-practice TDD suite",
            "",
        )
        assert "pixi run -e ci-spark test-baremetal-mmio" in mmio_step
        assert (
            "pixi run -e ci-spark pytest test/python/test_spark_practice.py -v"
            in mmio_step
        )

        assert "cpp-benchmark" not in raw_yaml
        assert "BUILD_BENCHMARKS" not in raw_yaml
        assert "build/miri-target" not in raw_yaml

    def test_lean_pixi_environments_lockfile_isolation(self) -> None:
        """Verify ci-cpp, ci-rust, and ci-spark enforce no-build=true and 0 sdists."""
        _assert_lean_pixi_manifest_config(PIXI_MANIFEST_PATH)
        _assert_lean_pixi_lockfile_isolation(REPO_ROOT / "pixi.lock")

    def test_enforces_pixi_native_cooldowns_and_renovate_buffer(self) -> None:
        """Verify live Pixi 3d exclude-newer cutoffs and Renovate 4d buffer contract."""
        pixi_data = cast(
            "dict[str, object]",
            tomllib.loads(PIXI_MANIFEST_PATH.read_text(encoding="utf-8")),
        )
        renovate_data = _load_json5_mapping(
            RENOVATE_CONFIG_PATH.read_text(encoding="utf-8"),
            "renovate.json5",
        )
        validate_supply_chain_cooldowns(pixi_data, renovate_data)


def _strip_json5_comments(raw_text: str) -> str:
    """Removes JSON5 `//` and `/* ... */` comments while preserving string literals.

    Args:
        raw_text: Raw UTF-8 JSON5 document text.

    Returns:
        Comment-stripped JSON text suitable for `json.loads`.
    """
    return JSON5_TOKEN_RE.sub(
        lambda match: match.group(0) if match.group(0).startswith('"') else "",
        raw_text,
    )


def _load_json5_mapping(raw_text: str, context: str) -> dict[str, object]:
    """Parses a JSON5 document (with comments) into a string-keyed dictionary.

    Args:
        raw_text: Raw UTF-8 JSON5 text.
        context: Human-readable label for error reporting.

    Returns:
        Parsed top-level mapping with string keys.
    """
    parsed: object = json.loads(_strip_json5_comments(raw_text))
    return _as_str_dict(parsed, context)


def _extract_exclude_newer_cutoff(raw_value: object, context: str) -> str:
    """Extracts the cutoff string from a Pixi `exclude-newer` setting.

    Supports both bare string form (`exclude-newer = "3d"`) and table form
    (`[workspace.exclude-newer]` with `cutoff = "3d"` and optional `exemptions`)
    so the check remains valid before and after `pixi workspace exclude-newer prune`.

    Args:
        raw_value: Parsed TOML value of `exclude-newer` or `pypi-exclude-newer`.
        context: Human-readable location label for diagnostics.

    Returns:
        Non-empty cutoff string.

    Raises:
        ValueError: If the setting is missing or does not specify a string `cutoff`.
    """
    if isinstance(raw_value, str) and raw_value.strip():
        return raw_value.strip()
    if isinstance(raw_value, dict):
        table = _as_str_dict(cast("object", raw_value), context)
        cutoff = table.get("cutoff")
        if isinstance(cutoff, str) and cutoff.strip():
            return cutoff.strip()
    msg = f"{context} must define a non-empty string cutoff, got {raw_value!r}"
    raise ValueError(msg)


def validate_supply_chain_cooldowns(
    pixi_data: dict[str, object],
    renovate_data: dict[str, object],
) -> None:
    """Validates Pixi native 3d cutoffs and Renovate 4d buffer invariants.

    Intentionally does not hardcode temporary `exemptions` entries so the
    contract continues passing unchanged after `pixi workspace exclude-newer prune`.

    Args:
        pixi_data: Parsed `pixi.toml` mapping.
        renovate_data: Parsed `renovate.json5` mapping.

    Raises:
        ValueError: If Pixi native cutoffs, Renovate 4-day buffer rules, or
            `lockFileMaintenance.minimumReleaseAge: null` deviate from policy.
    """
    workspace = _as_str_dict(pixi_data.get("workspace"), "pixi.workspace")
    conda_cutoff = _extract_exclude_newer_cutoff(
        workspace.get("exclude-newer"),
        "pixi.workspace.exclude-newer",
    )
    if conda_cutoff != EXPECTED_PIXI_EXCLUDE_NEWER_CUTOFF:
        msg = (
            f"pixi.workspace.exclude-newer cutoff must be "
            f"{EXPECTED_PIXI_EXCLUDE_NEWER_CUTOFF!r}, got {conda_cutoff!r}"
        )
        raise ValueError(msg)

    pypi_cutoff = _extract_exclude_newer_cutoff(
        workspace.get("pypi-exclude-newer"),
        "pixi.workspace.pypi-exclude-newer",
    )
    if pypi_cutoff != EXPECTED_PIXI_EXCLUDE_NEWER_CUTOFF:
        msg = (
            f"pixi.workspace.pypi-exclude-newer cutoff must be "
            f"{EXPECTED_PIXI_EXCLUDE_NEWER_CUTOFF!r}, got {pypi_cutoff!r}"
        )
        raise ValueError(msg)

    global_age = renovate_data.get("minimumReleaseAge")
    if global_age != EXPECTED_RENOVATE_GLOBAL_RELEASE_AGE:
        msg = (
            f"renovate.json5 minimumReleaseAge must be "
            f"{EXPECTED_RENOVATE_GLOBAL_RELEASE_AGE!r}, got {global_age!r}"
        )
        raise ValueError(msg)

    lfm = _as_str_dict(
        renovate_data.get("lockFileMaintenance"),
        "renovate.lockFileMaintenance",
    )
    if lfm.get("enabled") is not True:
        msg = "renovate.lockFileMaintenance.enabled must be True"
        raise ValueError(msg)
    if "minimumReleaseAge" not in lfm or lfm["minimumReleaseAge"] is not None:
        msg = (
            "renovate.lockFileMaintenance.minimumReleaseAge must remain null, "
            f"got {lfm.get('minimumReleaseAge')!r}"
        )
        raise ValueError(msg)

    _validate_renovate_package_rules(renovate_data.get("packageRules"))


def _extract_rule_managers(rule: dict[str, object]) -> set[str] | None:
    """Extracts string manager names from a Renovate rule's `matchManagers` list.

    Args:
        rule: Parsed Renovate `packageRules` entry.

    Returns:
        Set of manager names if `matchManagers` is a list, otherwise `None`.
    """
    raw_managers = rule.get("matchManagers")
    if not isinstance(raw_managers, list):
        return None
    return {mgr for mgr in cast("list[object]", raw_managers) if isinstance(mgr, str)}


def _is_lfm_release_age_exemption(
    rule: dict[str, object],
    managers: set[str] | None,
) -> bool:
    """Returns whether a Renovate rule resets `minimumReleaseAge: null` for LFM.

    Args:
        rule: Parsed Renovate `packageRules` entry.
        managers: Extracted `matchManagers` set, or `None` if unscoped.

    Returns:
        `True` if the rule sets `minimumReleaseAge: None` for `lockFileMaintenance`
        covering at least `pixi` and `mise` (or all managers).
    """
    if "minimumReleaseAge" not in rule or rule["minimumReleaseAge"] is not None:
        return False
    raw_update_types = rule.get("matchUpdateTypes")
    if not isinstance(raw_update_types, list):
        return False
    has_lfm = "lockFileMaintenance" in cast("list[object]", raw_update_types)
    covers_lock_managers = managers is None or managers >= {"pixi", "mise"}
    return has_lfm and covers_lock_managers


def _validate_renovate_package_rules(raw_rules: object) -> None:
    """Validates Renovate 4-day buffer and trailing `lockFileMaintenance` exemption.

    Args:
        raw_rules: Parsed `packageRules` list from `renovate.json5`.

    Raises:
        ValueError: If the 4-day buffer rule is absent or if no subsequent
            `lockFileMaintenance` `minimumReleaseAge: null` override follows all
            non-null `minimumReleaseAge` rules.
    """
    if not isinstance(raw_rules, list) or not raw_rules:
        msg = "renovate.packageRules must be a non-empty list"
        raise ValueError(msg)

    buffer_rule_idx: int | None = None
    last_non_null_release_age_idx: int | None = None
    lfm_override_idx: int | None = None

    for idx, entry in enumerate(cast("list[object]", raw_rules)):
        rule = _as_str_dict(entry, f"renovate.packageRules[{idx}]")
        release_age = rule.get("minimumReleaseAge")
        if release_age is not None:
            last_non_null_release_age_idx = idx

        managers = _extract_rule_managers(rule)
        if (
            release_age == EXPECTED_RENOVATE_BUFFER_RELEASE_AGE
            and managers is not None
            and managers >= EXPECTED_RENOVATE_BUFFER_MANAGERS
        ):
            buffer_rule_idx = idx

        if _is_lfm_release_age_exemption(rule, managers):
            lfm_override_idx = idx

    if buffer_rule_idx is None:
        msg = (
            "renovate.packageRules must declare minimumReleaseAge="
            f"{EXPECTED_RENOVATE_BUFFER_RELEASE_AGE!r} covering "
            f"{sorted(EXPECTED_RENOVATE_BUFFER_MANAGERS)!r}"
        )
        raise ValueError(msg)

    if (
        lfm_override_idx is None
        or last_non_null_release_age_idx is None
        or lfm_override_idx <= last_non_null_release_age_idx
    ):
        msg = (
            "renovate.packageRules must declare a matchUpdateTypes="
            "['lockFileMaintenance'] rule with minimumReleaseAge=null after the "
            "4-day buffer rule so lockFileMaintenance is not clobbered"
        )
        raise ValueError(msg)


def _assert_lean_pixi_manifest_config(pixi_path: Path) -> None:
    """Verify lean CI feature config, no-build=true isolation, and scoped CC/CXX."""
    pixi_data = cast(
        "dict[str, object]",
        tomllib.loads(pixi_path.read_text(encoding="utf-8")),
    )
    features = _as_str_dict(pixi_data.get("feature"), "pixi.feature")
    no_sdist = _as_str_dict(features.get("no-sdist"), "pixi.feature.no-sdist")
    no_sdist_opts = _as_str_dict(
        no_sdist.get("pypi-options"), "pixi.feature.no-sdist.pypi-options"
    )
    assert no_sdist_opts.get("no-build") is True

    envs = _as_str_dict(pixi_data.get("environments"), "pixi.environments")
    default_env = _as_str_dict(envs.get("default"), "pixi.environments.default")
    assert "no-sdist" not in cast("list[object]", default_env.get("features", []))

    for lean_name in ("ci-cpp", "ci-rust", "ci-spark"):
        lean_cfg = _as_str_dict(envs.get(lean_name), f"pixi.environments.{lean_name}")
        assert lean_cfg.get("no-default-feature") is True
        assert "no-sdist" in cast("list[object]", lean_cfg.get("features", []))

    for feat_name in ("rust", "py-base"):
        feat_tbl = _as_str_dict(features.get(feat_name), f"pixi.feature.{feat_name}")
        act_tbl = _as_str_dict(
            feat_tbl.get("activation"), f"pixi.feature.{feat_name}.activation"
        )
        env_map = _as_str_dict(
            act_tbl.get("env"), f"pixi.feature.{feat_name}.activation.env"
        )
        assert "CC" not in env_map
        assert "CXX" not in env_map


def _assert_lean_pixi_lockfile_isolation(lock_path: Path) -> None:
    """Verify ci-cpp, ci-rust, and ci-spark have 0 sdists and 0 leaked deps in pixi.lock."""
    lock = cast(
        "dict[str, object]",
        yaml.safe_load(lock_path.read_text(encoding="utf-8")),
    )
    raw_pkgs = cast("list[dict[str, object]]", lock["packages"])
    by_url: dict[str, dict[str, object]] = {
        str(pkg.get("conda") or pkg.get("pypi")): pkg for pkg in raw_pkgs
    }
    lock_envs = _as_str_dict(lock["environments"], "pixi.lock.environments")
    forbidden_sci = {"nutpie", "numpy", "scipy", "pymc", "marimo", "basedpyright"}
    forbidden_cpp = {"clang", "cmake", "ninja", "llvm-tools"}

    for env_name in ("ci-cpp", "ci-rust", "ci-spark"):
        env_tbl = _as_str_dict(lock_envs[env_name], f"pixi.lock.{env_name}")
        plat_map = _as_str_dict(env_tbl["packages"], f"pixi.lock.{env_name}.packages")
        for plat in ("linux-64", "linux-aarch64", "osx-arm64"):
            entries = cast("list[dict[str, str]]", plat_map[plat])
            pypi_urls = [e["pypi"] for e in entries if "pypi" in e]
            conda_urls = [e["conda"] for e in entries if "conda" in e]
            sdists = [
                str(by_url[u].get("name", u))
                for u in pypi_urls
                if u.endswith((".tar.gz", ".zip"))
            ]
            assert sdists == [], f"{env_name}/{plat} contains PyPI sdists: {sdists}"

            names = {str(by_url[u].get("name", "")) for u in pypi_urls} | {
                u.rsplit("/", 1)[-1].rsplit("-", 2)[0] for u in conda_urls
            }
            assert not (names & forbidden_sci), (
                f"{env_name}/{plat} leaked scientific/dev deps: "
                f"{sorted(names & forbidden_sci)}"
            )
            if env_name == "ci-rust":
                assert not (names & forbidden_cpp), (
                    f"ci-rust/{plat} leaked C++ toolchain deps: "
                    f"{sorted(names & forbidden_cpp)}"
                )


@pytest.mark.unit
class TestWorkflowValidatorBoundaryCases:
    """Unit tests exercising failure modes of the CI workflow validators."""

    def test_rejects_tag_pinned_uses_directive(self) -> None:
        """Reject mutable tag references such as `actions/cache@v6.1.0`."""
        bad_yaml = (
            "name: CI\n"
            "on: [push]\n"
            "jobs:\n"
            "  lint:\n"
            "    name: Lint\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - name: Cache\n"
            "        uses: actions/cache@v6.1.0\n"
        )
        workflow = _load_workflow(bad_yaml)
        with pytest.raises(ValueError, match="40-char SHA"):
            validate_uses_pinning(bad_yaml, workflow)

    def test_rejects_cross_flavor_ccache_restore_key(self) -> None:
        """Reject broad `ccache-os-arch-` restore-keys that mix sanitizer flavors."""
        raw_yaml = CI_WORKFLOW_PATH.read_text(encoding="utf-8").replace(
            "ccache-${{ runner.os }}-${{ runner.arch }}-release-",
            "ccache-${{ runner.os }}-${{ runner.arch }}-",
        )
        workflow = _load_workflow(raw_yaml)
        with pytest.raises(ValueError, match="ccache restore-keys"):
            validate_cache_isolation(workflow)

    def test_rejects_shared_cargo_cache_prefix_with_coverage(self) -> None:
        """Reject sharing `cargo-test-` prefix between rust-tests and rust-coverage."""
        raw_yaml = CI_WORKFLOW_PATH.read_text(encoding="utf-8").replace(
            "cargo-cov-${{ runner.os }}-${{ runner.arch }}-",
            "cargo-test-${{ runner.os }}-${{ runner.arch }}-",
        )
        workflow = _load_workflow(raw_yaml)
        with pytest.raises(ValueError, match="rust-coverage Cargo cache"):
            validate_cache_isolation(workflow)

    def test_rejects_misconfigured_or_extraneous_mise_cache(self) -> None:
        """Reject stale mise cache keys or caching build/mise on rust-tests."""
        bad_key_yaml = CI_WORKFLOW_PATH.read_text(encoding="utf-8").replace(
            "hashFiles('mise.toml', 'mise.lock')",
            "hashFiles('mise.toml')",
            1,
        )
        with pytest.raises(ValueError, match="Invalid mise cache configuration"):
            validate_cache_isolation(_load_workflow(bad_key_yaml))

        workflow = _load_workflow(CI_WORKFLOW_PATH.read_text(encoding="utf-8"))
        jobs = _get_jobs(workflow)
        rust_tests_steps = cast("list[object]", jobs["rust-tests"]["steps"])
        rust_tests_steps.append({
            "name": "Extraneous mise cache",
            "uses": EXPECTED_CACHE_ACTION,
            "with": {
                "path": "build/mise",
                "key": "mise-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('mise.toml', 'mise.lock') }}",
                "restore-keys": "mise-${{ runner.os }}-${{ runner.arch }}-",
            },
        })
        with pytest.raises(ValueError, match="must not cache path='build/mise'"):
            validate_cache_isolation(workflow)

    def test_rejects_stale_crubit_commit_in_cache_key(self) -> None:
        """Reject Crubit cache keys whose commit SHA drifts from bootstrap_crubit.py."""
        drifted_yaml = CI_WORKFLOW_PATH.read_text(encoding="utf-8").replace(
            bootstrap_crubit.CRUBIT_COMMIT,
            "0" * 40,
            1,
        )
        with pytest.raises(
            ValueError, match=r"drifted from bootstrap_crubit\.CRUBIT_COMMIT"
        ):
            validate_cache_isolation(_load_workflow(drifted_yaml))

    def test_accepts_sha_pinned_subpath_action_and_rejects_tag_ref(self) -> None:
        """Accept SHA-pinned subpath actions like codeql-action and reject tag refs."""
        good_yaml = (
            "name: Security\n"
            "on: [push]\n"
            "jobs:\n"
            "  scan:\n"
            "    name: Scan\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - name: Upload SARIF\n"
            "        uses: github/codeql-action/upload-sarif@536ab0cf61cdc964bbc218ac93b5274e7c297b2c # v4.39.7\n"
        )
        validate_uses_pinning(good_yaml, _load_workflow(good_yaml))

        bad_yaml = good_yaml.replace(
            "@536ab0cf61cdc964bbc218ac93b5274e7c297b2c # v4.39.7",
            "@v4.39.7",
        )
        with pytest.raises(ValueError, match="40-char SHA"):
            validate_uses_pinning(bad_yaml, _load_workflow(bad_yaml))

    def test_cooldown_validator_accepts_pruned_string_and_table_cutoffs(self) -> None:
        """Accept bare string or table cutoffs so tests survive exemption pruning."""
        valid_renovate: dict[str, object] = {
            "minimumReleaseAge": "3 days",
            "lockFileMaintenance": {"enabled": True, "minimumReleaseAge": None},
            "packageRules": [
                {
                    "matchManagers": ["pixi", "pep621", "pep723", "mise"],
                    "minimumReleaseAge": "4 days",
                },
                {
                    "matchUpdateTypes": ["lockFileMaintenance"],
                    "minimumReleaseAge": None,
                },
            ],
        }
        pruned_string_pixi: dict[str, object] = {
            "workspace": {
                "exclude-newer": "3d",
                "pypi-exclude-newer": "3d",
            }
        }
        pruned_table_pixi: dict[str, object] = {
            "workspace": {
                "exclude-newer": {"cutoff": "3d"},
                "pypi-exclude-newer": {"cutoff": "3d"},
            }
        }
        validate_supply_chain_cooldowns(pruned_string_pixi, valid_renovate)
        validate_supply_chain_cooldowns(pruned_table_pixi, valid_renovate)

    def test_cooldown_validator_rejects_cutoff_and_renovate_buffer_drift(self) -> None:
        """Reject missing/wrong Pixi cutoffs, non-null LFM age, or incomplete/misordered rules."""
        valid_pixi: dict[str, object] = {
            "workspace": {
                "exclude-newer": {"cutoff": "3d"},
                "pypi-exclude-newer": {"cutoff": "3d"},
            }
        }
        buffer_rule: dict[str, object] = {
            "matchManagers": ["pixi", "pep621", "pep723", "mise"],
            "minimumReleaseAge": "4 days",
        }
        lfm_override_rule: dict[str, object] = {
            "matchUpdateTypes": ["lockFileMaintenance"],
            "minimumReleaseAge": None,
        }
        valid_renovate: dict[str, object] = {
            "minimumReleaseAge": "3 days",
            "lockFileMaintenance": {"enabled": True, "minimumReleaseAge": None},
            "packageRules": [buffer_rule, lfm_override_rule],
        }

        missing_pypi: dict[str, object] = {"workspace": {"exclude-newer": "3d"}}
        with pytest.raises(ValueError, match="pypi-exclude-newer"):
            validate_supply_chain_cooldowns(missing_pypi, valid_renovate)

        short_cutoff: dict[str, object] = {
            "workspace": {"exclude-newer": "1d", "pypi-exclude-newer": "3d"}
        }
        with pytest.raises(ValueError, match=r"exclude-newer cutoff must be '3d'"):
            validate_supply_chain_cooldowns(short_cutoff, valid_renovate)

        non_null_lfm: dict[str, object] = {
            **valid_renovate,
            "lockFileMaintenance": {"enabled": True, "minimumReleaseAge": "3 days"},
        }
        with pytest.raises(ValueError, match=r"lockFileMaintenance\.minimumReleaseAge"):
            validate_supply_chain_cooldowns(valid_pixi, non_null_lfm)

        missing_mise_buffer: dict[str, object] = {
            **valid_renovate,
            "packageRules": [
                {
                    "matchManagers": ["pixi", "pep621", "pep723"],
                    "minimumReleaseAge": "4 days",
                },
                lfm_override_rule,
            ],
        }
        with pytest.raises(ValueError, match="minimumReleaseAge='4 days'"):
            validate_supply_chain_cooldowns(valid_pixi, missing_mise_buffer)

        missing_lfm_override: dict[str, object] = {
            **valid_renovate,
            "packageRules": [buffer_rule],
        }
        with pytest.raises(ValueError, match="lockFileMaintenance"):
            validate_supply_chain_cooldowns(valid_pixi, missing_lfm_override)

        misordered_lfm_override: dict[str, object] = {
            **valid_renovate,
            "packageRules": [lfm_override_rule, buffer_rule],
        }
        with pytest.raises(ValueError, match="lockFileMaintenance"):
            validate_supply_chain_cooldowns(valid_pixi, misordered_lfm_override)


def _assert_checkout_disables_credentials(workflow: dict[str, object]) -> None:
    """Verifies every `actions/checkout` step disables persisted credentials.

    Args:
        workflow: Parsed top-level workflow mapping.
    """
    for job_id, job in _get_jobs(workflow).items():
        for step in _get_steps(job, job_id):
            uses = step.get("uses")
            if isinstance(uses, str) and uses.startswith("actions/checkout@"):
                with_cfg = _as_str_dict(
                    step.get("with"),
                    f"jobs.{job_id} checkout with",
                )
                assert with_cfg.get("persist-credentials") is False, (
                    f"jobs.{job_id} checkout must set persist-credentials: false"
                )


def _extract_codeql_action_sha(steps: list[dict[str, object]], subpath: str) -> str:
    """Returns the 40-char commit SHA for a `github/codeql-action/<subpath>` step.

    Args:
        steps: Ordered workflow job step mappings.
        subpath: CodeQL action sub-action (`init`, `analyze`, or `upload-sarif`).

    Returns:
        Pinned 40-character hexadecimal commit SHA.
    """
    prefix = f"github/codeql-action/{subpath}@"
    matches = [
        uses.removeprefix(prefix)
        for step in steps
        if isinstance((uses := step.get("uses")), str) and uses.startswith(prefix)
    ]
    assert len(matches) == 1, (
        f"Expected exactly one {prefix}<sha> step, got {matches!r}"
    )
    return matches[0]


@pytest.mark.unit
class TestSecurityWorkflows:
    """Verifies live `.github/workflows/scorecard.yml`, `codeql.yml`, and `SECURITY.md`."""

    def test_scorecard_workflow_uploads_sarif_and_pins_actions(self) -> None:
        """Verify scorecard.yml is SHA-pinned and uploads SARIF to Code Scanning."""
        raw_yaml = SCORECARD_WORKFLOW_PATH.read_text(encoding="utf-8")
        workflow = _load_workflow(raw_yaml)

        assert _as_str_dict(workflow.get("permissions"), "scorecard.permissions") == {}
        validate_uses_pinning(raw_yaml, workflow)
        _assert_checkout_disables_credentials(workflow)

        jobs = _get_jobs(workflow)
        analysis = jobs["analysis"]
        job_perms = _as_str_dict(
            analysis.get("permissions"),
            "scorecard.jobs.analysis.permissions",
        )
        assert job_perms.get("security-events") == "write"

        steps = _get_steps(analysis, "analysis")
        _extract_codeql_action_sha(steps, "upload-sarif")

        upload_steps = [
            step
            for step in steps
            if isinstance(step.get("uses"), str)
            and str(step.get("uses")).startswith("github/codeql-action/upload-sarif@")
        ]
        assert len(upload_steps) == 1
        upload_step = upload_steps[0]
        assert upload_step.get("if") == "always()"
        upload_with = _as_str_dict(
            upload_step.get("with"),
            "scorecard upload-sarif with",
        )
        assert upload_with.get("sarif_file") == "results.sarif"

    def test_codeql_workflow_triggers_permissions_and_matrix(self) -> None:
        """Verify codeql.yml triggers, minimal permissions, concurrency, and matrix."""
        raw_yaml = CODEQL_WORKFLOW_PATH.read_text(encoding="utf-8")
        workflow = _load_workflow(raw_yaml)

        assert _as_str_dict(workflow.get("permissions"), "codeql.permissions") == {}
        validate_uses_pinning(raw_yaml, workflow)
        _assert_checkout_disables_credentials(workflow)

        on_cfg = _as_str_dict(workflow.get("on"), "codeql.on")
        push_cfg = _as_str_dict(on_cfg.get("push"), "codeql.on.push")
        pr_cfg = _as_str_dict(on_cfg.get("pull_request"), "codeql.on.pull_request")
        assert push_cfg.get("branches") == ["main"]
        assert pr_cfg.get("branches") == ["main", "feat/**", "fix/**"]

        schedule = on_cfg.get("schedule")
        assert isinstance(schedule, list)
        assert len(cast("list[object]", schedule)) >= 1
        assert "workflow_dispatch" in on_cfg

        concurrency = _as_str_dict(workflow.get("concurrency"), "codeql.concurrency")
        assert concurrency.get("cancel-in-progress") == (
            "${{ github.ref != 'refs/heads/main' }}"
        )

        analyze = _get_jobs(workflow)["analyze"]
        assert analyze.get("runs-on") == "ubuntu-latest"
        assert isinstance(analyze.get("timeout-minutes"), int)
        job_perms = _as_str_dict(
            analyze.get("permissions"),
            "codeql.jobs.analyze.permissions",
        )
        assert job_perms == {
            "security-events": "write",
            "contents": "read",
            "actions": "read",
        }

        strategy = _as_str_dict(analyze.get("strategy"), "codeql.jobs.analyze.strategy")
        assert strategy.get("fail-fast") is False
        matrix = _as_str_dict(
            strategy.get("matrix"),
            "codeql.jobs.analyze.strategy.matrix",
        )
        raw_include = matrix.get("include")
        assert isinstance(raw_include, list)
        include_entries = [
            _as_str_dict(entry, f"codeql.matrix.include[{idx}]")
            for idx, entry in enumerate(cast("list[object]", raw_include))
        ]
        observed_modes = {
            str(entry["language"]): str(entry["build-mode"])
            for entry in include_entries
        }
        assert observed_modes == EXPECTED_CODEQL_BUILD_MODES

    def test_codeql_workflow_pins_actions_and_manual_cpp_build(self) -> None:
        """Verify codeql.yml pins CodeQL actions consistently and builds C/C++ cleanly."""
        raw_yaml = CODEQL_WORKFLOW_PATH.read_text(encoding="utf-8")
        steps = _get_steps(_get_jobs(_load_workflow(raw_yaml))["analyze"], "analyze")

        init_sha = _extract_codeql_action_sha(steps, "init")
        analyze_sha = _extract_codeql_action_sha(steps, "analyze")
        scorecard_raw = SCORECARD_WORKFLOW_PATH.read_text(encoding="utf-8")
        scorecard_steps = _get_steps(
            _get_jobs(_load_workflow(scorecard_raw))["analysis"],
            "analysis",
        )
        upload_sarif_sha = _extract_codeql_action_sha(scorecard_steps, "upload-sarif")
        assert init_sha == analyze_sha == upload_sarif_sha

        init_step = next(
            step
            for step in steps
            if isinstance(step.get("uses"), str)
            and str(step.get("uses")).startswith("github/codeql-action/init@")
        )
        init_with = _as_str_dict(init_step.get("with"), "codeql init with")
        assert init_with.get("queries") == "security-extended"

        pixi_steps = [
            step
            for step in steps
            if isinstance(step.get("uses"), str)
            and str(step.get("uses")).startswith("prefix-dev/setup-pixi@")
        ]
        assert len(pixi_steps) == 1
        pixi_with = _as_str_dict(pixi_steps[0].get("with"), "codeql setup-pixi with")
        assert pixi_with.get("locked") is True
        assert pixi_with.get("environments") == "ci-cpp"

        build_steps = [
            step
            for step in steps
            if "run" in step and "cmake --build --preset ci-debug" in str(step["run"])
        ]
        assert len(build_steps) == 1
        build_step = build_steps[0]
        build_env = _as_str_dict(build_step.get("env"), "codeql c-cpp build env")
        assert build_env.get("CCACHE_DISABLE") == "1"
        build_cmd = str(build_step["run"])
        assert "pixi run -e ci-cpp cmake --preset ci-debug" in build_cmd
        assert "ctest" not in build_cmd
        assert "BUILD_BENCHMARKS" not in raw_yaml

    def test_security_policy_document_exists_with_advisory_link(self) -> None:
        """Verify root SECURITY.md exists with private advisory reporting and timelines."""
        assert SECURITY_POLICY_PATH.is_file(), "Root SECURITY.md must exist"
        text = SECURITY_POLICY_PATH.read_text(encoding="utf-8")
        assert (
            "https://github.com/jamielapointe/lc_dsa_practice/security/advisories/new"
            in text
        )
        assert "vulnerability" in text.lower()
        assert "disclosure" in text.lower()
        assert "exclude-newer" in text
        assert "pypi-exclude-newer" in text
        assert "2026-12-31" not in text
