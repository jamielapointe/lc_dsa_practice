# /// script
# requires-python = ">=3.15"
# dependencies = [
#     "cyclopts>=5.5.0",
#     "structlog>=26.1.0",
# ]
# ///
"""Orchestrate and verify the Nebius GPUaaS Go 1.27.4+ infrastructure showcase demos.

Executes ``go run ./examples/go/cmd/fabric_rollout_demo`` and
``go run ./examples/go/cmd/redfish_probe_demo`` under the Pixi-locked Go 1.27.4+
toolchain (``GOTOOLCHAIN=local``), parses their structured ``[GO_DEMO]`` output
lines, and validates every deterministic rollout, rollback, drift, ETag retry,
and asynchronous Redfish task-polling invariant.
"""

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, cast

import cyclopts
import structlog
from cyclopts import Parameter, validators


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


DEFAULT_TIMEOUT_SEC: Final[float] = 60.0

GO_DEMO_TARGETS: Final[tuple[tuple[str, str], ...]] = (
    ("fabric_rollout", "./examples/go/cmd/fabric_rollout_demo"),
    ("redfish_probe", "./examples/go/cmd/redfish_probe_demo"),
)

EXPECTED_INVARIANTS: Final[tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...]] = (
    (
        "fabric_rollout",
        "healthy_rollout",
        (
            ("waves", "canary,rack_wave,full_fabric"),
            ("ops", "4"),
            ("drift", "0"),
        ),
    ),
    (
        "fabric_rollout",
        "rollback_and_drift",
        (
            ("failed_wave", "rack_wave"),
            ("rolled_back", "3"),
            ("drift_findings", "2"),
        ),
    ),
    (
        "redfish_probe",
        "fleet_health_and_etag",
        (
            ("nodes", "6"),
            ("healthy", "5"),
            ("degraded", "1"),
            ("etag_retries", "1"),
            ("task_polls", "2"),
            ("max_concurrency", "2"),
        ),
    ),
    (
        "redfish_probe",
        "etag_conflict_exhausted",
        (
            ("node", "gpu-r02-conflict"),
            ("code", "412"),
            ("retries", "2"),
            ("attempts", "3"),
        ),
    ),
)

_DEMO_LINE_RE = re.compile(
    r"^\[GO_DEMO\]\s+demo=([^\s]+)\s+scenario=([^\s]+)\s+status=([^\s]+)(?:\s+(.*))?$"
)
_KV_TOKEN_RE = re.compile(r"([a-zA-Z0-9_]+)=([^\s]+)")


def _get_stderr_logger() -> structlog.BoundLogger:
    """Builds an isolated structlog logger bound to the active ``sys.stderr`` stream.

    Returns:
        Bound structlog logger writing to ``sys.stderr``.
    """
    logger = structlog.wrap_logger(
        structlog.PrintLogger(file=sys.stderr),
        processors=[
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        wrapper_class=structlog.BoundLogger,
    )
    return cast("structlog.BoundLogger", logger)


@dataclass(frozen=True, slots=True)
class DemoScenarioRecord:
    """One parsed structured ``[GO_DEMO]`` scenario status line.

    Attributes:
        demo: Demo identifier (``'fabric_rollout'`` or ``'redfish_probe'``).
        scenario: Scenario identifier within the demo.
        status: Lowercase status string (``'ok'`` on pass).
        fields: Parsed trailing ``key=value`` pairs emitted on the line.
        details: Raw trailing ``key=value`` substring for table display.
    """

    demo: str
    scenario: str
    status: str
    fields: dict[str, str]
    details: str


@dataclass(slots=True)
class VerificationResult:
    """Outcome of validating all Go 1.27.4+ showcase demo stdout logs.

    Attributes:
        passed: ``True`` when every required scenario reported ``status=ok`` and
            matched all deterministic invariants.
        records: Mapping from ``(demo, scenario)`` to parsed :class:`DemoScenarioRecord`.
        errors: Human-readable verification failure descriptions.
    """

    passed: bool
    records: dict[tuple[str, str], DemoScenarioRecord] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


def parse_demo_log(log_text: str) -> list[DemoScenarioRecord]:
    """Parses structured ``[GO_DEMO]`` lines from demo stdout text.

    Args:
        log_text: Raw stdout text emitted by one or more Go demo invocations.

    Returns:
        Ordered list of parsed :class:`DemoScenarioRecord` instances.
    """
    parsed: list[DemoScenarioRecord] = []
    for raw_line in log_text.splitlines():
        line = raw_line.strip()
        if match := _DEMO_LINE_RE.match(line):
            demo, scenario, status, tail = match.groups()
            cleaned_tail = (tail or "").strip()
            kv_pairs = dict(_KV_TOKEN_RE.findall(cleaned_tail))
            parsed.append(
                DemoScenarioRecord(
                    demo=demo.strip(),
                    scenario=scenario.strip(),
                    status=status.strip().lower(),
                    fields=kv_pairs,
                    details=cleaned_tail,
                )
            )
    return parsed


def _check_scenario_invariants(
    demo: str,
    scenario: str,
    expected_pairs: Sequence[tuple[str, str]],
    records: Mapping[tuple[str, str], DemoScenarioRecord],
    errors: list[str],
) -> None:
    """Validates presence, ``status=ok``, and field invariants for one scenario."""
    rec = records.get((demo, scenario))
    if rec is None:
        errors.append(f"Missing [GO_DEMO] line for demo={demo} scenario={scenario}")
        return
    if rec.status != "ok":
        errors.append(f"Demo {demo}/{scenario} reported non-ok status={rec.status!r}")
    for key, want_val in expected_pairs:
        got_val = rec.fields.get(key)
        if got_val != want_val:
            errors.append(
                f"Invariant mismatch for {demo}/{scenario} {key}:"
                f" got {got_val!r}, want {want_val!r}"
            )


def verify_demo_logs(demo_logs: Mapping[str, str]) -> VerificationResult:
    """Verifies stdout logs for all required Go 1.27.4+ showcase demos.

    Args:
        demo_logs: Mapping from demo name to captured stdout text.

    Returns:
        Populated :class:`VerificationResult`.
    """
    records: dict[tuple[str, str], DemoScenarioRecord] = {}
    errors: list[str] = []

    for expected_demo, _pkg_path in GO_DEMO_TARGETS:
        raw_log = demo_logs.get(expected_demo, "")
        demo_records = [
            rec for rec in parse_demo_log(raw_log) if rec.demo == expected_demo
        ]
        if not demo_records:
            errors.append(
                f"Go demo {expected_demo!r} emitted no [GO_DEMO] status lines"
            )
            continue
        for rec in demo_records:
            records[rec.demo, rec.scenario] = rec

    for demo, scenario, expected_pairs in EXPECTED_INVARIANTS:
        _check_scenario_invariants(demo, scenario, expected_pairs, records, errors)

    return VerificationResult(
        passed=not errors,
        records=records,
        errors=errors,
    )


def resolve_go_binary() -> Path:
    """Resolves the ``go`` executable from ``PATH``.

    Returns:
        Resolved path to the ``go`` compiler binary.

    Raises:
        FileNotFoundError: If ``go`` cannot be found on ``PATH``.
    """
    found = shutil.which("go")
    if found is None:
        message = "go executable not found on PATH; run via `pixi run examples-go`"
        raise FileNotFoundError(message)
    return Path(found).resolve()


def _run_go_demo(
    go_bin: Path,
    package_target: str,
    repo_root: Path,
    timeout_sec: float,
) -> tuple[int, str, str]:
    """Executes ``go run <package_target>`` with ``GOTOOLCHAIN=local``.

    Args:
        go_bin: Path to the ``go`` executable.
        package_target: Go package path to execute.
        repo_root: Repository root containing ``go.mod``.
        timeout_sec: Subprocess timeout in seconds.

    Returns:
        Tuple of ``(returncode, stdout, stderr)``.
    """
    env = os.environ | {
        "CGO_ENABLED": os.environ.get("CGO_ENABLED", "0"),
        "GOTOOLCHAIN": os.environ.get("GOTOOLCHAIN", "local"),
    }
    proc = subprocess.run(
        [str(go_bin), "run", package_target],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def format_summary_table(verdict: VerificationResult) -> str:
    """Formats an ASCII verification summary table across all Go demo scenarios.

    Args:
        verdict: Completed :class:`VerificationResult`.

    Returns:
        Multi-line ASCII summary table.
    """
    header = f"{'Demo':<16} | {'Scenario':<25} | {'Status':<7} | Details"
    divider = "-" * len(header)
    lines = [header, divider]

    for demo, scenario, _expected in EXPECTED_INVARIANTS:
        rec = verdict.records.get((demo, scenario))
        status_label = rec.status.upper() if rec is not None else "MISSING"
        details = rec.details if rec is not None and rec.details else "-"
        lines.append(f"{demo:<16} | {scenario:<25} | {status_label:<7} | {details}")
    return "\n".join(lines)


def run_go_examples(
    *,
    timeout_sec: float = DEFAULT_TIMEOUT_SEC,
    repo_root: Path | None = None,
) -> int:
    """Runs both Go 1.27.4+ showcase CLIs and validates their deterministic outputs.

    Args:
        timeout_sec: Per-demo execution timeout in seconds.
        repo_root: Optional repository root directory override.

    Returns:
        ``0`` when both demos exit ``0`` and pass all invariants, else ``1``.
    """
    logger = _get_stderr_logger()
    root = (repo_root or Path(__file__).resolve().parent.parent.parent).resolve()

    try:
        go_bin = resolve_go_binary()
    except FileNotFoundError as exc:
        logger.error("GO EXAMPLES FAILED", reason=str(exc))
        return 1

    demo_logs: dict[str, str] = {}
    failed_exec = False

    for demo_name, package_target in GO_DEMO_TARGETS:
        sys.stdout.write(
            f"==> Running Go 1.27.4+ demo [{demo_name}]: {package_target}\n"
        )
        try:
            code, stdout, stderr = _run_go_demo(
                go_bin, package_target, root, timeout_sec
            )
        except subprocess.TimeoutExpired:
            logger.error(
                f"GO EXAMPLES FAILED: {demo_name} timed out after {timeout_sec}s"
            )
            return 1

        if stdout:
            sys.stdout.write(stdout)
        if stderr:
            sys.stderr.write(stderr)
        if code != 0:
            logger.error(f"GO EXAMPLES FAILED: {demo_name} exited with code {code}")
            failed_exec = True
        demo_logs[demo_name] = stdout

    verdict = verify_demo_logs(demo_logs)
    sys.stdout.write("\n--- Go 1.27.4+ Infrastructure Showcase Summary ---\n")
    sys.stdout.write(f"{format_summary_table(verdict)}\n")

    if failed_exec or not verdict.passed:
        for err in verdict.errors:
            logger.error("Go showcase verification error", detail=err)
        logger.error("GO EXAMPLES FAILED")
        return 1

    sys.stdout.write(
        "\nGO EXAMPLES PASSED (2/2 Go 1.27.4+ infrastructure demos verified)\n"
    )
    return 0


@Parameter(name="*")
@dataclass(frozen=True, slots=True, kw_only=True)
class RunGoExamplesOptions:
    """CLI options for the Go 1.27.4+ infrastructure showcase runner."""

    timeout: Annotated[
        float,
        Parameter(
            validator=validators.Number(gt=0.0),
            help="Per-demo execution timeout in seconds (default: 60.0).",
        ),
    ] = DEFAULT_TIMEOUT_SEC
    repo_root: Annotated[
        Path | None,
        Parameter(help="Optional repository root override."),
    ] = None


def _run_cli(options: RunGoExamplesOptions | None = None) -> int:
    """Executes Go showcase demos from parsed CLI options.

    Args:
        options: Parsed CLI options.

    Returns:
        Exit code ``0`` on pass, ``1`` on failure.
    """
    resolved = options if options is not None else RunGoExamplesOptions()
    return run_go_examples(
        timeout_sec=resolved.timeout,
        repo_root=resolved.repo_root,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for the Go 1.27.4+ infrastructure example runner.

    Args:
        argv: Optional CLI argument list (defaults to ``sys.argv[1:]``).

    Returns:
        Exit code ``0`` on pass, ``1`` on failure.
    """
    app = cyclopts.App(
        name="run_go_examples",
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
