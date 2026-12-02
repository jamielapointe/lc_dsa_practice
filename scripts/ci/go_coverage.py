# /// script
# requires-python = ">=3.15"
# dependencies = [
#   "cyclopts>=5.5.0",
#   "structlog>=26.1.0",
# ]
# ///
"""Run race-enabled Go tests with atomic statement coverage and enforce the gate.

Executes ``CGO_ENABLED=1 GOTOOLCHAIN=local go test -race -count=1
-covermode=atomic -coverprofile=<out>`` across ``./src/go/...`` and
``./examples/go/...``, prints the ``go tool cover -func`` function breakdown
and total statement coverage, and enforces ``--fail-under 85``.

Example:
    pixi run cov-go
"""

import logging
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, cast

import cyclopts
import structlog
from cyclopts import Parameter


if TYPE_CHECKING:
    from collections.abc import Sequence


DEFAULT_REPO_ROOT: Final[Path] = Path()
DEFAULT_PROFILE_PATH: Final[Path] = Path("build/go-coverage.out")
DEFAULT_FAIL_UNDER: Final[float] = 85.0
DEFAULT_TARGET_ROOTS: Final[tuple[str, ...]] = ("src/go", "examples/go")

_TOTAL_COVERAGE_RE: Final[re.Pattern[str]] = re.compile(
    r"^total:\s+\(statements\)\s+([0-9]+(?:\.[0-9]+)?)%\s*$",
    re.MULTILINE,
)

_app = cyclopts.App(name="go-coverage", help=__doc__)


class GoCoverageError(RuntimeError):
    """Raised when Go test execution, profile parsing, or coverage threshold fails."""


def _configure_logging() -> None:
    """Configures standard library logging for coverage CLI execution."""
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)


def _get_logger() -> structlog.stdlib.BoundLogger:
    """Returns an isolated stdlib-backed structlog logger for this module."""
    logger = structlog.wrap_logger(
        logging.getLogger(__name__),
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
    )
    return cast("structlog.stdlib.BoundLogger", logger)


def find_go_tool() -> str:
    """Locates ``go`` on ``PATH``.

    Returns:
        Absolute path to the ``go`` executable.

    Raises:
        GoCoverageError: If ``go`` is not found on ``PATH``.
    """
    resolved = shutil.which("go")
    if resolved is None:
        message = "go not found on PATH; run this script through `pixi run`."
        raise GoCoverageError(message)
    return resolved


def discover_package_patterns(
    repo_root: Path,
    target_roots: Sequence[str] = DEFAULT_TARGET_ROOTS,
) -> list[str]:
    """Discovers Go package patterns beneath ``repo_root``.

    Args:
        repo_root: Repository root directory.
        target_roots: Relative target roots to inspect.

    Returns:
        Package pattern list (for example ``["./src/go/...", "./examples/go/..."]``).

    Raises:
        GoCoverageError: If no ``.go`` files exist under any target root.
    """
    patterns: list[str] = []
    for rel_root in target_roots:
        root_dir = repo_root / rel_root
        if root_dir.is_dir() and any(root_dir.rglob("*.go")):
            patterns.append(f"./{rel_root}/...")
    if not patterns:
        joined = ", ".join(target_roots)
        message = f"No Go packages found beneath {joined} in {repo_root}"
        raise GoCoverageError(message)
    return patterns


def parse_total_coverage(func_report: str) -> float:
    """Extracts total statement coverage percentage from ``go tool cover -func`` output.

    Args:
        func_report: Standard output produced by ``go tool cover -func=<profile>``.

    Returns:
        Total statement coverage percentage in ``[0.0, 100.0]``.

    Raises:
        GoCoverageError: If the ``total: (statements)`` summary line is missing.
    """
    match = _TOTAL_COVERAGE_RE.search(func_report)
    if match is None:
        message = (
            "Unable to parse `total: (statements)` line from `go tool cover -func` "
            f"output:\n{func_report.strip()}"
        )
        raise GoCoverageError(message)
    return float(match.group(1))


def run_go_coverage(
    repo_root: Path,
    profile_path: Path,
    patterns: Sequence[str],
) -> tuple[str, float]:
    """Runs race-enabled Go coverage tests and computes statement coverage.

    Args:
        repo_root: Repository root directory.
        profile_path: Destination path for the atomic coverage profile.
        patterns: Go package patterns to test.

    Returns:
        Tuple of ``(cover_func_report, total_percent)``.

    Raises:
        GoCoverageError: If ``go test`` or ``go tool cover`` fails.
    """
    go_bin = find_go_tool()
    profile_path.parent.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    env["CGO_ENABLED"] = "1"
    env["GOTOOLCHAIN"] = "local"

    test_cmd = [
        go_bin,
        "test",
        "-race",
        "-count=1",
        "-covermode=atomic",
        f"-coverprofile={profile_path}",
        *patterns,
    ]
    test_res = subprocess.run(test_cmd, cwd=repo_root, env=env, check=False)
    if test_res.returncode != 0:
        message = f"`{' '.join(test_cmd)}` exited with status {test_res.returncode}"
        raise GoCoverageError(message)

    cover_res = subprocess.run(
        [go_bin, "tool", "cover", f"-func={profile_path}"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if cover_res.returncode != 0:
        detail = cover_res.stderr.strip() or cover_res.stdout.strip()
        message = f"`go tool cover -func={profile_path}` failed:\n{detail}"
        raise GoCoverageError(message)

    percent = parse_total_coverage(cover_res.stdout)
    return cover_res.stdout, percent


@_app.default
def _run_cli(
    *,
    repo_root: Annotated[
        Path,
        Parameter(help="Repository root directory containing go.mod."),
    ] = DEFAULT_REPO_ROOT,
    coverprofile: Annotated[
        Path,
        Parameter(
            name=["--coverprofile", "--output"],
            help="Coverage profile output file path.",
        ),
    ] = DEFAULT_PROFILE_PATH,
    fail_under: Annotated[
        float,
        Parameter(help="Minimum required total statement coverage percentage."),
    ] = DEFAULT_FAIL_UNDER,
) -> int:
    """Runs Go coverage tests, prints total statement coverage, and enforces threshold.

    Args:
        repo_root: Repository root directory containing ``go.mod``.
        coverprofile: Coverage profile output file path.
        fail_under: Minimum required total statement coverage percentage.

    Returns:
        ``0`` when coverage meets ``fail_under``, ``1`` otherwise.
    """
    _configure_logging()
    logger = _get_logger()
    resolved_root = repo_root.resolve()
    resolved_profile = (
        coverprofile if coverprofile.is_absolute() else (resolved_root / coverprofile)
    )

    try:
        patterns = discover_package_patterns(resolved_root)
        report, percent = run_go_coverage(resolved_root, resolved_profile, patterns)
    except GoCoverageError as exc:
        logger.error("%s", exc)
        return 1

    sys.stdout.write(report)
    sys.stdout.write(
        f"Go total statement coverage: {percent:.2f}% (threshold {fail_under:.2f}%)\n"
    )
    sys.stdout.flush()
    logger.info(
        "Go statement coverage: %.2f%% (threshold %.2f%%)",
        percent,
        fail_under,
    )
    if percent < fail_under:
        logger.error(
            "Go statement coverage %.2f%% is below the required %.2f%%",
            percent,
            fail_under,
        )
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Command-line arguments (defaults to ``sys.argv[1:]``).

    Returns:
        ``0`` when coverage meets the threshold, ``1`` otherwise.
    """
    tokens = list(argv) if argv is not None else None
    result = _app(tokens, result_action="return_value")
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
