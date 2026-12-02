# /// script
# requires-python = ">=3.15"
# dependencies = [
#     "cyclopts>=5.5.0",
#     "structlog>=26.1.0",
# ]
# ///
"""Supply-chain vulnerability and license audit for workspace and interop Cargo crates.

Runs ``cargo deny`` (advisories, bans, licenses, and sources) against the root
Cargo workspace and ``cargo audit --deny warnings -f <Cargo.lock>`` across both
the root ``Cargo.lock`` and every standalone Crubit interop ``Cargo.lock`` under
``src/rust/interop``, ``examples/interop``, and ``test/rust/interop`` without
requiring a full Crubit C++/Rust codegen build.
"""

import logging
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, cast

import cyclopts
import structlog
from cyclopts import Parameter


if TYPE_CHECKING:
    from collections.abc import Sequence


DEFAULT_REPO_ROOT: Final[Path] = Path()
DEFAULT_DENY_CONFIG: Final[Path] = Path("deny.toml")
DEFAULT_INTEROP_ROOTS: Final[tuple[Path, ...]] = (
    Path("src/rust/interop"),
    Path("examples/interop"),
    Path("test/rust/interop"),
)
EXCLUDED_DIR_PARTS: Final[frozenset[str]] = frozenset({
    "target",
    "build",
    "crash_course",
})


def _build_logger() -> structlog.stdlib.BoundLogger:
    """Builds an isolated stdlib-backed structlog logger for Cargo audits.

    Returns:
        Bound stdlib-backed structlog logger for this module.
    """
    bound = structlog.wrap_logger(
        logging.getLogger(__name__),
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
    )
    return cast("structlog.stdlib.BoundLogger", bound)


def _configure_logging(*, verbose: bool = False) -> None:
    """Configures structured stderr logging for Cargo audit execution."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        stream=sys.stderr,
    )
    logging.getLogger(__name__).setLevel(level)


logger: Final[structlog.stdlib.BoundLogger] = _build_logger()


class CargoAuditError(RuntimeError):
    """Raised when Cargo lockfile discovery, ``cargo-deny``, or ``cargo-audit`` fails."""


def find_cargo_binary() -> str:
    """Locates ``cargo`` on ``PATH``.

    Returns:
        Absolute path to the ``cargo`` executable.

    Raises:
        CargoAuditError: If ``cargo`` is not found on ``PATH``.
    """
    cargo_bin = shutil.which("cargo")
    if cargo_bin is None:
        message = "cargo not found on PATH; invoke this script via `pixi run`."
        raise CargoAuditError(message)
    return cargo_bin


def _is_excluded_manifest(rel_path: Path) -> bool:
    """Returns whether ``rel_path`` sits inside an excluded build or scratch directory."""
    return bool(EXCLUDED_DIR_PARTS.intersection(rel_path.parts))


def discover_cargo_lockfiles(
    repo_root: Path,
    interop_roots: Sequence[Path] = DEFAULT_INTEROP_ROOTS,
) -> list[Path]:
    """Discovers the root workspace ``Cargo.lock`` and all standalone interop lockfiles.

    Verifies that the root Cargo workspace and every standalone Crubit interop
    ``Cargo.toml`` under ``interop_roots`` carry a committed ``Cargo.lock`` file.

    Args:
        repo_root: Repository root directory.
        interop_roots: Relative or absolute directories containing standalone
            Crubit interop Rust crates.

    Returns:
        Ordered list starting with ``<repo_root>/Cargo.lock`` followed by sorted
        standalone interop ``Cargo.lock`` paths.

    Raises:
        CargoAuditError: If the root manifest/lockfile or any standalone interop
            ``Cargo.lock`` is missing.
    """
    root = repo_root.resolve()
    root_manifest = root / "Cargo.toml"
    root_lock = root / "Cargo.lock"
    if not root_manifest.is_file():
        message = f"Root Cargo.toml does not exist: {root_manifest}"
        raise CargoAuditError(message)
    if not root_lock.is_file():
        message = f"Root Cargo.lock does not exist: {root_lock}"
        raise CargoAuditError(message)

    discovered: list[Path] = [root_lock]
    seen: set[Path] = {root_lock}

    for subroot in interop_roots:
        base_dir = subroot if subroot.is_absolute() else (root / subroot)
        if not base_dir.is_dir():
            continue

        manifests = sorted(base_dir.rglob("Cargo.toml"))
        for manifest in manifests:
            rel_manifest = manifest.relative_to(base_dir)
            if _is_excluded_manifest(rel_manifest):
                continue
            lockfile = manifest.parent / "Cargo.lock"
            if not lockfile.is_file():
                message = f"Missing Cargo.lock for standalone interop crate: {manifest}"
                raise CargoAuditError(message)
            resolved_lock = lockfile.resolve()
            if resolved_lock not in seen:
                seen.add(resolved_lock)
                discovered.append(resolved_lock)

    return discovered


def _run_command(cmd: Sequence[str], *, cwd: Path) -> None:
    """Runs a subprocess command and converts failures into ``CargoAuditError``.

    Args:
        cmd: Argument vector to execute.
        cwd: Working directory for the subprocess.

    Raises:
        CargoAuditError: If the command exits with non-zero status or fails to launch.
    """
    logger.debug("Running command", command=" ".join(cmd), cwd=str(cwd))
    try:
        subprocess.run(list(cmd), cwd=cwd, check=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        message = f"Command failed ({' '.join(cmd)}): {exc}"
        raise CargoAuditError(message) from exc


@Parameter(name="*")
@dataclass(frozen=True, slots=True, kw_only=True)
class AuditOptions:
    """Parsed CLI options for Cargo supply-chain auditing."""

    repo_root: Annotated[
        Path,
        Parameter(
            help="Repository root containing Cargo.toml and interop crates.",
        ),
    ] = DEFAULT_REPO_ROOT
    deny_config: Annotated[
        Path,
        Parameter(
            help="Path to cargo-deny configuration file (default: deny.toml).",
        ),
    ] = DEFAULT_DENY_CONFIG
    offline: Annotated[
        bool,
        Parameter(
            negative="",
            help="Audit using cached advisory databases without network fetches.",
        ),
    ] = False
    skip_deny: Annotated[
        bool,
        Parameter(
            negative="",
            help="Skip cargo-deny workspace checks and run only cargo-audit.",
        ),
    ] = False
    verbose: Annotated[
        bool,
        Parameter(
            alias="-v",
            negative="",
            help="Enable debug logging.",
        ),
    ] = False


def run_cargo_audit(options: AuditOptions) -> list[Path]:
    """Executes ``cargo-deny`` on the root workspace and ``cargo-audit`` on all lockfiles.

    Args:
        options: Validated audit CLI configuration.

    Returns:
        List of ``Cargo.lock`` files audited cleanly.

    Raises:
        CargoAuditError: If lockfile discovery, ``cargo-deny``, or ``cargo-audit`` fails.
    """
    root = options.repo_root.resolve()
    cargo_bin = find_cargo_binary()
    lockfiles = discover_cargo_lockfiles(root)

    if not options.skip_deny:
        deny_cfg = (
            options.deny_config
            if options.deny_config.is_absolute()
            else (root / options.deny_config)
        )
        if not deny_cfg.is_file():
            message = f"cargo-deny configuration file not found: {deny_cfg}"
            raise CargoAuditError(message)

        deny_cmd = [
            cargo_bin,
            "deny",
            "--manifest-path",
            str(root / "Cargo.toml"),
            "--config",
            str(deny_cfg),
            "--locked",
            *(["--offline"] if options.offline else []),
            "check",
            "advisories",
            "bans",
            "licenses",
            "sources",
        ]
        logger.info("Running cargo-deny workspace policy check", config=str(deny_cfg))
        _run_command(deny_cmd, cwd=root)

    for idx, lockfile in enumerate(lockfiles):
        no_fetch = options.offline or idx > 0
        audit_cmd = [
            cargo_bin,
            "audit",
            "--deny",
            "warnings",
            *(["--no-fetch"] if no_fetch else []),
            "-f",
            str(lockfile),
        ]
        rel_display = (
            str(lockfile.relative_to(root))
            if lockfile.is_relative_to(root)
            else str(lockfile)
        )
        logger.info("Auditing Cargo lockfile", lockfile=rel_display)
        _run_command(audit_cmd, cwd=root)

    return lockfiles


def parse_args(argv: Sequence[str] | None = None) -> AuditOptions:
    """Parses CLI arguments for the Cargo supply-chain auditor.

    Args:
        argv: Optional CLI token sequence (defaults to ``sys.argv[1:]``).

    Returns:
        Validated ``AuditOptions`` instance.

    Raises:
        SystemExit: If ``--help`` is requested or CLI validation fails.
    """
    app = cyclopts.App(
        name="audit_cargo",
        help=__doc__,
        help_on_error=True,
        version_flags=[],
    )

    @app.default
    def _capture(options: AuditOptions | None = None) -> AuditOptions:
        return options if options is not None else AuditOptions()

    tokens = list(argv) if argv is not None else sys.argv[1:]
    command, bound, _ = app.parse_args(tokens, exit_on_error=True)
    if command is not _capture:
        command(*bound.args, **bound.kwargs)
        raise SystemExit(0)
    return _capture(*bound.args, **bound.kwargs)


def _run_cli(options: AuditOptions | None = None) -> int:
    """Executes the Cargo audit CLI and converts ``CargoAuditError`` into exit codes.

    Args:
        options: Parsed CLI options.

    Returns:
        ``0`` on success, ``1`` on policy or advisory failure.
    """
    resolved = options if options is not None else AuditOptions()
    _configure_logging(verbose=resolved.verbose)

    start = time.monotonic()
    try:
        audited = run_cargo_audit(resolved)
    except CargoAuditError as exc:
        logger.error("Cargo supply-chain audit failed", error=str(exc))
        return 1

    elapsed = time.monotonic() - start
    logger.info(
        "Cargo supply-chain audit passed",
        lockfiles_audited=len(audited),
        elapsed_seconds=round(elapsed, 3),
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for Cargo supply-chain auditing.

    Args:
        argv: Optional CLI arguments (defaults to ``sys.argv[1:]``).

    Returns:
        ``0`` when all checks pass, ``1`` on policy or advisory violations.
    """
    app = cyclopts.App(
        name="audit_cargo",
        help=__doc__,
        help_on_error=True,
        version_flags=[],
    )
    app.default(_run_cli)
    tokens = list(argv) if argv is not None else sys.argv[1:]
    result = app(tokens, exit_on_error=True, result_action="return_value")
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
