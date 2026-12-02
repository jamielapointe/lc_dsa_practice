# /// script
# requires-python = ">=3.15"
# dependencies = [
#   "cyclopts>=5.5.0",
#   "structlog>=26.1.0",
# ]
# ///
"""Enforce Go 1.27.4+ style, modernizer, static analysis, and multi-arch build gates.

Implements the repository ``/go-pro`` quality gate across ``src/go`` and
``examples/go``:

1. Verifies ``GOTOOLCHAIN=local go version`` resolves to Go ``>= 1.27.4``.
2. Discovers target roots containing ``.go`` files (exiting ``0`` cleanly when
   none exist unless ``--require-packages`` is set).
3. Verifies zero formatting diffs via ``gofmt -l`` (exiting ``0`` early when
   ``--fmt-only`` is set).
4. Scans Go sources (ignoring comments and string/raw/rune literals) to forbid
   legacy ``interface{}`` and ``for ... b.N`` benchmark loops, and scans text
   files under ``src/go`` and ``examples/go`` to forbid UTF-8 ``U+2014``
   em-dashes.
5. Runs ``go vet`` and ``go fix -diff`` on discovered package patterns.
6. When ``--cross-build`` is passed, runs ``CGO_ENABLED=0`` ``go build -trimpath``
   across ``linux/amd64``, ``linux/arm64``, ``linux/riscv64``
   (``GORISCV64=rva23u64``), ``darwin/arm64``, and ``darwin/amd64``.

Example:
    pixi run lint-go
"""

import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, cast

import cyclopts
import structlog
from cyclopts import Parameter


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


MIN_GO_VERSION: Final[tuple[int, int, int]] = (1, 27, 4)
DEFAULT_REPO_ROOT: Final[Path] = Path()
DEFAULT_TARGET_ROOTS: Final[tuple[str, ...]] = ("src/go", "examples/go")
EXCLUDED_DIR_NAMES: Final[frozenset[str]] = frozenset({".git", ".pixi", "vendor"})
EM_DASH_UTF8: Final[bytes] = b"\xe2\x80\x94"

_GO_VERSION_RE: Final[re.Pattern[str]] = re.compile(r"go(\d+)\.(\d+)(?:\.(\d+))?")
_GO_COMMENT_OR_LITERAL_RE: Final[re.Pattern[str]] = re.compile(
    r"//[^\n]*"
    r"|/\*[\s\S]*?\*/"
    r"|`[^`]*`"
    r'|"(?:\\[\s\S]|[^"\\\n])*"'
    r"|'(?:\\[\s\S]|[^'\\\n])*'"
)
_LEGACY_EMPTY_INTERFACE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<![0-9A-Za-z_])interface\s*\{\s*\}"
)
_LEGACY_BENCH_LOOP_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<![0-9A-Za-z_])for\s+[^\n]*?(?<![0-9A-Za-z_])b\.N(?![0-9A-Za-z_])"
)


@dataclass(slots=True, frozen=True, kw_only=True)
class CrossTarget:
    """Target platform triple for ``CGO_ENABLED=0`` cross-compilation."""

    goos: str
    goarch: str
    goriscv64: str | None = None


CROSS_BUILD_TARGETS: Final[tuple[CrossTarget, ...]] = (
    CrossTarget(goos="linux", goarch="amd64"),
    CrossTarget(goos="linux", goarch="arm64"),
    CrossTarget(goos="linux", goarch="riscv64", goriscv64="rva23u64"),
    CrossTarget(goos="darwin", goarch="arm64"),
    CrossTarget(goos="darwin", goarch="amd64"),
)

_app = cyclopts.App(name="check-go-quality", help=__doc__)


class GoQualityError(RuntimeError):
    """Raised when any Go quality or cross-compilation check fails."""


def _configure_logging() -> None:
    """Configures standard library logging for CLI execution."""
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


def find_tool(name: str) -> str:
    """Locates a Go toolchain executable on ``PATH``.

    Args:
        name: Executable name such as ``go`` or ``gofmt``.

    Returns:
        Absolute path to the executable.

    Raises:
        GoQualityError: If the executable is not found on ``PATH``.
    """
    resolved = shutil.which(name)
    if resolved is None:
        message = f"{name} not found on PATH; run this script through `pixi run`."
        raise GoQualityError(message)
    return resolved


def _go_env(extra: Mapping[str, str] | None = None) -> dict[str, str]:
    """Builds an environment dictionary enforcing ``GOTOOLCHAIN=local``.

    Args:
        extra: Optional environment key/value overrides.

    Returns:
        Environment dictionary for subprocess execution.
    """
    env = dict(os.environ)
    env["GOTOOLCHAIN"] = "local"
    if extra is not None:
        env.update(extra)
    return env


def parse_go_version(raw_version: str) -> tuple[int, int, int]:
    """Parses a ``go version`` output string into a semantic version tuple.

    Args:
        raw_version: Raw stdout emitted by ``go version``.

    Returns:
        Parsed ``(major, minor, patch)`` integer tuple.

    Raises:
        GoQualityError: If no ``goX.Y[.Z]`` token is present.
    """
    match = _GO_VERSION_RE.search(raw_version)
    if match is None:
        message = f"Unable to parse Go version from output: {raw_version.strip()!r}"
        raise GoQualityError(message)
    major = int(match.group(1))
    minor = int(match.group(2))
    patch = int(match.group(3) or "0")
    return (major, minor, patch)


def check_go_version(repo_root: Path) -> tuple[int, int, int]:
    """Verifies that ``GOTOOLCHAIN=local go version`` meets ``>= 1.27.4``.

    Args:
        repo_root: Repository root directory.

    Returns:
        Verified ``(major, minor, patch)`` Go version tuple.

    Raises:
        GoQualityError: If ``go version`` fails or resolves below ``1.27.4``.
    """
    result = subprocess.run(
        [find_tool("go"), "version"],
        cwd=repo_root,
        env=_go_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        message = f"`go version` failed (exit {result.returncode}): {detail}"
        raise GoQualityError(message)

    parsed = parse_go_version(result.stdout)
    if parsed < MIN_GO_VERSION:
        min_str = ".".join(map(str, MIN_GO_VERSION))
        got_str = ".".join(map(str, parsed))
        message = f"Go >= {min_str} is required (got {got_str} from {result.stdout.strip()!r})"
        raise GoQualityError(message)
    return parsed


def _iter_root_files(root_dir: Path) -> list[Path]:
    """Returns sorted non-excluded files beneath ``root_dir``."""
    if not root_dir.is_dir():
        return []
    collected: list[Path] = []
    for candidate in root_dir.rglob("*"):
        if any(
            part in EXCLUDED_DIR_NAMES for part in candidate.relative_to(root_dir).parts
        ):
            continue
        if candidate.is_file():
            collected.append(candidate)
    return sorted(collected)


def discover_go_roots(
    repo_root: Path,
    target_roots: Sequence[str] = DEFAULT_TARGET_ROOTS,
    *,
    require_packages: bool = False,
) -> tuple[list[str], list[Path]]:
    """Discovers target roots that contain at least one ``.go`` source file.

    Args:
        repo_root: Repository root directory.
        target_roots: Relative root paths to inspect (defaults to ``src/go`` and
            ``examples/go``).
        require_packages: When ``True``, require every configured root in
            ``target_roots`` to contain at least one ``.go`` file.

    Returns:
        Tuple of ``(active_relative_roots, sorted_go_files)``.

    Raises:
        GoQualityError: If ``require_packages`` is ``True`` and any target root
            has no ``.go`` files.
    """
    active_roots: list[str] = []
    missing_roots: list[str] = []
    all_go_files: list[Path] = []

    for rel_root in target_roots:
        abs_root = repo_root / rel_root
        go_files = [path for path in _iter_root_files(abs_root) if path.suffix == ".go"]
        if go_files:
            active_roots.append(rel_root)
            all_go_files.extend(go_files)
        else:
            missing_roots.append(rel_root)

    if require_packages and missing_roots:
        joined = ", ".join(missing_roots)
        message = f"Required Go target root(s) contain no .go files: {joined}"
        raise GoQualityError(message)

    return active_roots, sorted(all_go_files)


def check_gofmt(repo_root: Path, go_files: Sequence[Path]) -> None:
    """Checks that ``gofmt -l`` reports zero unformatted files.

    Args:
        repo_root: Repository root directory.
        go_files: Go source files to check.

    Raises:
        GoQualityError: If ``gofmt`` fails or reports unformatted files.
    """
    if not go_files:
        return
    rel_args = [str(path.relative_to(repo_root)) for path in go_files]
    result = subprocess.run(
        [find_tool("gofmt"), "-l", *rel_args],
        cwd=repo_root,
        env=_go_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        message = f"`gofmt -l` failed: {result.stderr.strip()}"
        raise GoQualityError(message)
    unformatted = result.stdout.strip()
    if unformatted:
        message = (
            f"Unformatted Go files detected (run `pixi run format-go`):\n{unformatted}"
        )
        raise GoQualityError(message)


def strip_go_comments_and_literals(source: str) -> str:
    """Replaces Go comments and string/raw/rune literals with spaces, keeping newlines.

    Args:
        source: Raw UTF-8 Go source text.

    Returns:
        Sanitized source text with identical line numbers.
    """

    def _blank(match: re.Match[str]) -> str:
        token = match.group(0)
        return "".join("\n" if ch == "\n" else " " for ch in token)

    return _GO_COMMENT_OR_LITERAL_RE.sub(_blank, source)


def scan_legacy_patterns_and_em_dash(
    repo_root: Path,
    active_roots: Sequence[str],
    go_files: Sequence[Path],
) -> None:
    """Scans Go sources for legacy ``interface{}`` / ``b.N`` and text files for em-dashes.

    Args:
        repo_root: Repository root directory.
        active_roots: Discovered relative Go roots.
        go_files: Discovered ``.go`` files under ``active_roots``.

    Raises:
        GoQualityError: If any forbidden legacy construct or ``U+2014`` byte sequence
            is found.
    """
    iface_hits: list[str] = []
    bench_hits: list[str] = []

    for go_file in go_files:
        raw_source = go_file.read_text(encoding="utf-8")
        cleaned = strip_go_comments_and_literals(raw_source)
        raw_lines = raw_source.splitlines()
        rel = go_file.relative_to(repo_root)

        for match in _LEGACY_EMPTY_INTERFACE_RE.finditer(cleaned):
            line_no = cleaned.count("\n", 0, match.start()) + 1
            snippet = (
                raw_lines[line_no - 1].strip() if line_no <= len(raw_lines) else ""
            )
            iface_hits.append(f"{rel}:{line_no}: {snippet}")

        if go_file.name.endswith("_test.go"):
            for match in _LEGACY_BENCH_LOOP_RE.finditer(cleaned):
                line_no = cleaned.count("\n", 0, match.start()) + 1
                snippet = (
                    raw_lines[line_no - 1].strip() if line_no <= len(raw_lines) else ""
                )
                bench_hits.append(f"{rel}:{line_no}: {snippet}")

    if iface_hits:
        joined = "\n".join(iface_hits)
        message = f"Legacy `interface{{}}` found outside comments/literals (use `any`):\n{joined}"
        raise GoQualityError(message)

    if bench_hits:
        joined = "\n".join(bench_hits)
        message = (
            "Legacy `for ... b.N` benchmark loop found in *_test.go "
            f"(use `for b.Loop()`):\n{joined}"
        )
        raise GoQualityError(message)

    _scan_em_dash_bytes(repo_root, active_roots)


def _scan_em_dash_bytes(repo_root: Path, active_roots: Sequence[str]) -> None:
    """Checks non-binary files beneath ``active_roots`` for UTF-8 ``U+2014`` bytes.

    Args:
        repo_root: Repository root directory.
        active_roots: Discovered relative Go roots.

    Raises:
        GoQualityError: If any file contains UTF-8 ``U+2014`` em-dash bytes.
    """
    em_dash_hits: list[str] = []
    for rel_root in active_roots:
        for file_path in _iter_root_files(repo_root / rel_root):
            raw_bytes = file_path.read_bytes()
            if b"\x00" in raw_bytes or EM_DASH_UTF8 not in raw_bytes:
                continue
            rel = file_path.relative_to(repo_root)
            for line_no, raw_line in enumerate(raw_bytes.splitlines(), start=1):
                if EM_DASH_UTF8 in raw_line:
                    decoded = raw_line.decode("utf-8", errors="replace").strip()
                    em_dash_hits.append(f"{rel}:{line_no}: {decoded}")

    if em_dash_hits:
        joined = "\n".join(em_dash_hits)
        message = f"Forbidden UTF-8 U+2014 em-dash character detected:\n{joined}"
        raise GoQualityError(message)


def run_vet_and_fix_diff(repo_root: Path, patterns: Sequence[str]) -> None:
    """Runs ``go vet`` and ``go fix -diff`` across ``patterns``.

    Args:
        repo_root: Repository root directory.
        patterns: Go package patterns such as ``./src/go/...``.

    Raises:
        GoQualityError: If ``go vet`` fails or ``go fix -diff`` emits pending diffs.
    """
    go_bin = find_tool("go")
    vet_res = subprocess.run(
        [go_bin, "vet", *patterns],
        cwd=repo_root,
        env=_go_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if vet_res.returncode != 0:
        detail = vet_res.stderr.strip() or vet_res.stdout.strip()
        message = f"`go vet {' '.join(patterns)}` failed:\n{detail}"
        raise GoQualityError(message)

    fix_res = subprocess.run(
        [go_bin, "fix", "-diff", *patterns],
        cwd=repo_root,
        env=_go_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if fix_res.returncode != 0:
        detail = fix_res.stderr.strip() or fix_res.stdout.strip()
        message = f"`go fix -diff {' '.join(patterns)}` failed:\n{detail}"
        raise GoQualityError(message)

    diff_out = fix_res.stdout.strip()
    if diff_out:
        message = f"`go fix -diff` reported pending Go modernizations:\n{diff_out}"
        raise GoQualityError(message)


def _has_main_packages(repo_root: Path, patterns: Sequence[str]) -> bool:
    """Returns whether ``patterns`` include at least one ``main`` package.

    Args:
        repo_root: Repository root directory.
        patterns: Go package patterns to query.

    Returns:
        ``True`` if at least one ``main`` package matches ``patterns``.

    Raises:
        GoQualityError: If ``go list`` exits with a non-zero status.
    """
    result = subprocess.run(
        [
            find_tool("go"),
            "list",
            "-f",
            '{{if eq .Name "main"}}{{.ImportPath}}{{end}}',
            *patterns,
        ],
        cwd=repo_root,
        env=_go_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        message = f"`go list` failed while inspecting main packages:\n{detail}"
        raise GoQualityError(message)
    return bool(result.stdout.strip())


def run_cross_builds(
    repo_root: Path,
    patterns: Sequence[str],
    logger: structlog.stdlib.BoundLogger,
) -> None:
    """Builds ``patterns`` statically (``CGO_ENABLED=0``) across all 5 target triples.

    Args:
        repo_root: Repository root directory.
        patterns: Go package patterns to build.
        logger: Structured logger for progress reporting.

    Raises:
        GoQualityError: If any target fails ``go build -trimpath``.
    """
    go_bin = find_tool("go")
    has_main = _has_main_packages(repo_root, patterns)

    with tempfile.TemporaryDirectory(prefix="go-cross-build-") as tmp_dir:
        tmp_root = Path(tmp_dir)
        for target in CROSS_BUILD_TARGETS:
            env = _go_env({
                "CGO_ENABLED": "0",
                "GOOS": target.goos,
                "GOARCH": target.goarch,
            })
            if target.goriscv64 is not None:
                env["GORISCV64"] = target.goriscv64
            else:
                env.pop("GORISCV64", None)

            cmd = [go_bin, "build", "-trimpath"]
            if has_main:
                out_dir = tmp_root / f"{target.goos}-{target.goarch}"
                out_dir.mkdir(parents=True, exist_ok=True)
                cmd.extend(["-o", f"{out_dir}{os.sep}"])
            cmd.extend(patterns)

            logger.info(
                "Cross-building Go packages (%s/%s%s)",
                target.goos,
                target.goarch,
                f" GORISCV64={target.goriscv64}" if target.goriscv64 else "",
            )
            build_res = subprocess.run(
                cmd,
                cwd=repo_root,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if build_res.returncode != 0:
                detail = build_res.stderr.strip() or build_res.stdout.strip()
                message = (
                    f"Cross-build failed for {target.goos}/{target.goarch}:\n{detail}"
                )
                raise GoQualityError(message)


def _execute_gates(
    resolved_root: Path,
    *,
    fmt_only: bool,
    require_packages: bool,
    cross_build: bool,
    logger: structlog.stdlib.BoundLogger,
) -> None:
    """Executes all requested Go quality checks and raises on failure.

    Args:
        resolved_root: Resolved repository root directory.
        fmt_only: Only check canonical ``gofmt`` formatting.
        require_packages: Require all configured Go roots to contain ``.go`` files.
        cross_build: Build statically across all 5 target triples.
        logger: Structured logger for progress output.
    """
    version = check_go_version(resolved_root)
    active_roots, go_files = discover_go_roots(
        resolved_root,
        require_packages=require_packages,
    )
    if not active_roots:
        logger.info(
            "No Go files found under src/go or examples/go; skipping Go checks."
        )
        return

    check_gofmt(resolved_root, go_files)
    if fmt_only:
        logger.info("gofmt check passed (%d Go files).", len(go_files))
        return

    scan_legacy_patterns_and_em_dash(resolved_root, active_roots, go_files)
    patterns = [f"./{rel_root}/..." for rel_root in active_roots]
    run_vet_and_fix_diff(resolved_root, patterns)
    if cross_build:
        run_cross_builds(resolved_root, patterns, logger)

    ver_str = ".".join(map(str, version))
    logger.info(
        "All Go %s quality gates passed (%d files across %s).",
        ver_str,
        len(go_files),
        ", ".join(patterns),
    )


@_app.default
def _run_cli(
    *,
    repo_root: Annotated[
        Path,
        Parameter(help="Repository root directory containing go.mod."),
    ] = DEFAULT_REPO_ROOT,
    fmt_only: Annotated[
        bool,
        Parameter(help="Only check canonical gofmt formatting and exit."),
    ] = False,
    require_packages: Annotated[
        bool,
        Parameter(help="Require both src/go and examples/go to contain .go files."),
    ] = False,
    cross_build: Annotated[
        bool,
        Parameter(help="Run CGO_ENABLED=0 static builds across all 5 target triples."),
    ] = False,
) -> int:
    """Runs the configured Go 1.27.4+ quality gates.

    Args:
        repo_root: Repository root directory containing ``go.mod``.
        fmt_only: Only check canonical ``gofmt`` formatting and exit.
        require_packages: Require both ``src/go`` and ``examples/go`` to contain
            ``.go`` files.
        cross_build: Run ``CGO_ENABLED=0`` static builds across all 5 target triples.

    Returns:
        ``0`` when all requested gates succeed, ``1`` otherwise.
    """
    _configure_logging()
    logger = _get_logger()
    resolved_root = repo_root.resolve()

    try:
        _execute_gates(
            resolved_root,
            fmt_only=fmt_only,
            require_packages=require_packages,
            cross_build=cross_build,
            logger=logger,
        )
    except GoQualityError as exc:
        logger.error("%s", exc)
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Command-line arguments (defaults to ``sys.argv[1:]``).

    Returns:
        Exit status code (``0`` on success, ``1`` on failure).
    """
    tokens = list(argv) if argv is not None else None
    result = _app(tokens, result_action="return_value")
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
