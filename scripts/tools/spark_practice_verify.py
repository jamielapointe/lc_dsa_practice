"""Red/Green build, proof (gnatprove), and 4-tier test verifier for spark_practice."""

import datetime
import json
import os
import shutil
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast

from scripts.tools.spark_practice_catalog import (
    REPO_ROOT,
    load_practice_state,
    resolve_curriculum_module,
    resolve_scratch_root,
    save_practice_state,
)
from scripts.tools.spark_practice_models import (
    PhaseName,
    PracticeState,
    StepResult,
    TrackName,
    VerifyReport,
)


_SARIF_UNPROVED_STATUSES: frozenset[str] = frozenset({
    "unproved",
    "fail",
    "failed",
    "not_proved",
    "unknown",
    "timeout",
})
_SARIF_UNPROVED_SEVERITIES: frozenset[str] = frozenset({
    "high",
    "medium",
    "low",
    "error",
})
_ALLOWED_IMPORT_SKIPPED_ENTITIES: frozenset[str] = frozenset({
    "Crc_C23_Binding",
    "Crc_C23_Binding.Compute_Crc32c",
})
_MIN_TOTAL_TABLE_COLS = 4

REQUIRED_EXERCISE_FILES: tuple[str, ...] = (
    "SPEC.md",
    "SYNTAX_PRIMER.md",
    "gnat_practice.adc",
    "practice.gpr",
)

DEFAULT_SUBPROCESS_TIMEOUT_SEC: float = 180.0
_SIGNAL_EXIT_FLOOR = 128


@dataclass(slots=True, frozen=True, kw_only=True)
class _ExecContext:
    """Internal toolchain execution parameters shared across verification stages."""

    alr_bin: str
    alr_cwd: Path
    assertions: str
    phase: PhaseName
    env: dict[str, str]


def make_completed_process(
    returncode: int,
    *,
    stdout: str = "",
    stderr: str = "",
) -> subprocess.CompletedProcess[str]:
    """Construct a typed ``subprocess.CompletedProcess`` fixture for oracle unit tests.

    Args:
        returncode: Simulated process exit status.
        stdout: Simulated standard output text.
        stderr: Simulated standard error text.

    Returns:
        Populated ``subprocess.CompletedProcess[str]`` instance.
    """
    return subprocess.CompletedProcess(
        args=["runner"],
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
    )


def _toolchain_env(repo_root: Path) -> dict[str, str]:
    """Construct subprocess environment with Alire, Pixi, and safe CCACHE_DIR.

    Returns:
        Environment variable mapping ready for ``subprocess.run``.
    """
    env = dict(os.environ)
    extra_bins: list[str] = []
    conda_prefix = env.get("CONDA_PREFIX")
    if conda_prefix:
        extra_bins.append(str(Path(conda_prefix) / "bin"))
    pixi_bin = repo_root / ".pixi" / "envs" / "default" / "bin"
    if pixi_bin.is_dir():
        extra_bins.append(str(pixi_bin))
    extra_bins.extend([
        str(Path.home() / ".local" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
    ])

    existing = env.get("PATH", "").split(os.pathsep) if env.get("PATH") else []
    merged: list[str] = list(existing)
    for candidate in extra_bins:
        if candidate not in merged and Path(candidate).is_dir():
            merged.append(candidate)
    env["PATH"] = os.pathsep.join(merged)

    ccache_val = env.get("CCACHE_DIR", "")
    if not ccache_val or "~" in ccache_val or "$" in ccache_val:
        env["CCACHE_DIR"] = str(repo_root / "build" / ".ccache")

    if not env.get("CC"):
        clang_bin = shutil.which("clang", path=env["PATH"])
        if clang_bin:
            env["CC"] = clang_bin
    if not env.get("CXX"):
        clangxx_bin = shutil.which("clang++", path=env["PATH"])
        if clangxx_bin:
            env["CXX"] = clangxx_bin
    return env


def _locate_tool(name: str, env: dict[str, str]) -> str:
    """Resolve required executable ``name`` from ``env['PATH']``.

    Args:
        name: Executable name (e.g. ``"alr"``, ``"cmake"``, ``"ctest"``).
        env: Subprocess environment mapping.

    Returns:
        Absolute path to executable.

    Raises:
        RuntimeError: If executable cannot be found.
    """
    resolved = shutil.which(name, path=env.get("PATH"))
    if resolved is None:
        raise RuntimeError(f"Required executable {name!r} not found on PATH.")
    return resolved


def resolve_exercise_dir(
    slug_or_dir: str,
    *,
    output_dir: Path | None = None,
    repo_root: Path = REPO_ROOT,
) -> Path:
    """Resolve ``slug_or_dir`` to an existing scaffolded exercise directory.

    Args:
        slug_or_dir: Filesystem directory path, module slug, or module ID.
        output_dir: Optional practice root override.
        repo_root: Repository root path.

    Returns:
        Resolved ``Path`` containing ``practice.gpr``.

    Raises:
        FileNotFoundError: If no scaffolded exercise directory matches.
    """
    direct = Path(slug_or_dir)
    if direct.is_dir():
        resolved_direct = direct.resolve()
        if (resolved_direct / "practice.gpr").is_file():
            return resolved_direct
        nested = [
            child
            for child in sorted(resolved_direct.iterdir())
            if child.is_dir() and (child / "practice.gpr").is_file()
        ]
        if len(nested) == 1:
            return nested[0]

    scratch_root = resolve_scratch_root(output_dir, repo_root=repo_root)
    candidate = scratch_root / slug_or_dir
    if (candidate / "practice.gpr").is_file():
        return candidate

    custom_prefixed = scratch_root / f"custom_{slug_or_dir}"
    if (custom_prefixed / "practice.gpr").is_file():
        return custom_prefixed

    try:
        mod = resolve_curriculum_module(slug_or_dir)
    except ValueError:
        mod = None
    if mod is not None and (scratch_root / mod.slug / "practice.gpr").is_file():
        return scratch_root / mod.slug

    raise FileNotFoundError(
        f"Scaffolded exercise {slug_or_dir!r} not found under {scratch_root}. "
        f"Run `pixi run spark-practice scaffold {slug_or_dir}` first."
    )


def detect_exercise_track(exercise_dir: Path) -> TrackName:
    """Detect which of the 4 tracks applies to ``exercise_dir``.

    Args:
        exercise_dir: Directory containing a scaffolded exercise.

    Returns:
        Detected ``TrackName``.
    """
    state = load_practice_state(exercise_dir)
    if state is not None:
        return state.track
    has_cmake = (exercise_dir / "CMakeLists.txt").is_file()
    if not has_cmake:
        return "spark"
    has_c23 = (exercise_dir / "c_src").is_dir()
    has_cpp23 = (exercise_dir / "cpp_src").is_dir()
    if has_c23 and has_cpp23:
        return "spark-c23-cpp23"
    if has_cpp23:
        return "spark-cpp23"
    return "spark-c23"


def check_exercise_hygiene(exercise_dir: Path) -> StepResult:
    """Validate required scaffold files and explicit Ada 2022 headers.

    Waiver, ``SPARK_Mode``, and proof-check auditing is performed structurally
    against GNATprove's SARIF JSON and ``gnatprove.out`` artifacts rather than
    via custom regex scanning of Ada source text.

    Args:
        exercise_dir: Directory containing the scaffolded exercise.

    Returns:
        ``StepResult`` summarizing file and Ada 2022 header hygiene checks.
    """
    issues: list[str] = [
        f"Missing required file: {rel}"
        for rel in REQUIRED_EXERCISE_FILES
        if not (exercise_dir / rel).is_file()
    ]
    src_dir = exercise_dir / "src"
    ads_files = sorted(src_dir.glob("*.ads")) if src_dir.is_dir() else []
    adb_files = sorted(src_dir.glob("*.adb")) if src_dir.is_dir() else []
    if not ads_files or not adb_files:
        issues.append("Expected at least one .ads and one .adb file inside src/.")

    for ada_file in [*ads_files, *adb_files]:
        rel = ada_file.relative_to(exercise_dir)
        text = ada_file.read_text(encoding="utf-8")
        if "pragma Ada_2022;" not in text:
            issues.append(f"{rel}: Missing explicit 'pragma Ada_2022;'.")

    if issues:
        return StepResult(
            name="hygiene",
            passed=False,
            returncode=1,
            command=(),
            summary=f"Hygiene check failed ({len(issues)} issue(s)).",
            diagnostics="\n".join(issues),
        )
    return StepResult(
        name="hygiene",
        passed=True,
        returncode=0,
        command=(),
        summary=(
            f"Verified {len(ads_files)} spec(s) and {len(adb_files)} body/bodies "
            "with clean Ada 2022 scaffold hygiene."
        ),
    )


def _run_cmd(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: float = DEFAULT_SUBPROCESS_TIMEOUT_SEC,
) -> subprocess.CompletedProcess[str]:
    """Run a subprocess command capturing combined stdout/stderr text with timeout.

    Args:
        cmd: Argument vector to execute.
        cwd: Working directory for subprocess execution.
        env: Subprocess environment mapping.
        timeout: Maximum execution duration in seconds before termination.

    Returns:
        Completed subprocess result with UTF-8 stdout and stderr (returncode 124 on timeout).
    """
    try:
        return subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raw_out: bytes | str | None = exc.stdout
        raw_err: bytes | str | None = exc.stderr
        out_str = (
            raw_out.decode("utf-8", errors="replace")
            if isinstance(raw_out, bytes)
            else (raw_out or "")
        )
        err_str = (
            raw_err.decode("utf-8", errors="replace")
            if isinstance(raw_err, bytes)
            else (raw_err or "")
        )
        timeout_msg = f"Command timed out after {timeout:.1f}s: {' '.join(cmd)}"
        merged_err = f"{err_str}\n{timeout_msg}".strip()
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=124,
            stdout=out_str,
            stderr=merged_err,
        )


def _combine_output(proc: subprocess.CompletedProcess[str]) -> str:
    """Combine and trim stdout and stderr from a completed process.

    Returns:
        Trimmed diagnostic text string.
    """
    parts = [part.strip() for part in (proc.stdout, proc.stderr) if part.strip()]
    return "\n".join(parts)


def _run_gnatformat_check(
    *,
    alr_bin: str,
    exercise_dir: Path,
    repo_root: Path,
    env: dict[str, str],
) -> StepResult:
    """Verify ``gnatformat --no-subprojects --check`` on practice GPR projects.

    Returns:
        ``StepResult`` describing Ada 2022 formatting compliance.
    """
    gpr_targets: list[Path] = [exercise_dir / "practice.gpr"]
    tests_gpr = exercise_dir / "practice_tests.gpr"
    if tests_gpr.is_file():
        gpr_targets.append(tests_gpr)

    last_cmd: tuple[str, ...] = ()
    for gpr_file in gpr_targets:
        cmd = [
            alr_bin,
            "--non-interactive",
            "exec",
            "--",
            "gnatformat",
            "-P",
            str(gpr_file),
            "--no-subprojects",
            "--check",
        ]
        last_cmd = tuple(cmd)
        proc = _run_cmd(cmd, cwd=repo_root, env=env)
        if proc.returncode != 0:
            return StepResult(
                name="ada_format",
                passed=False,
                returncode=proc.returncode,
                command=last_cmd,
                summary=f"gnatformat check failed on {gpr_file.name} (exit {proc.returncode}).",
                diagnostics=_combine_output(proc),
            )

    return StepResult(
        name="ada_format",
        passed=True,
        returncode=0,
        command=last_cmd,
        summary=(
            f"gnatformat --no-subprojects --check passed across {len(gpr_targets)} GPR project(s)."
        ),
    )


def check_ghost_stripping(
    exercise_dir: Path,
    *,
    env: dict[str, str] | None = None,
) -> StepResult:
    """Inspect compiled ``.o``/``.a`` artifacts via ``nm``/``llvm-nm`` for ``___ghost_`` symbols.

    Args:
        exercise_dir: Exercise directory containing ``obj/`` and/or ``lib/`` outputs.
        env: Optional subprocess environment mapping for locating ``nm`` or ``llvm-nm``.

    Returns:
        ``StepResult`` confirming zero residual static ghost symbols in binaries.
    """
    search_path = env.get("PATH") if env is not None else None
    nm_bin = (
        shutil.which("nm", path=search_path)
        or shutil.which("llvm-nm", path=search_path)
        or shutil.which("nm")
        or shutil.which("llvm-nm")
    )
    if nm_bin is None:
        return StepResult(
            name="ghost_stripping",
            passed=False,
            returncode=1,
            command=(),
            summary="Cannot verify ghost stripping: neither 'nm' nor 'llvm-nm' found on PATH.",
        )

    artifacts: list[Path] = []
    for sub in ("obj", "lib"):
        root = exercise_dir / sub
        if root.is_dir():
            artifacts.extend(
                sorted(
                    p
                    for p in root.rglob("*")
                    if p.is_file() and p.suffix.lower() in {".o", ".a"}
                )
            )

    leaked: set[str] = set()
    run_env = env if env is not None else dict(os.environ)
    for art in artifacts:
        proc = _run_cmd([nm_bin, str(art)], cwd=exercise_dir, env=run_env)
        if proc.returncode != 0:
            continue
        rel = art.relative_to(exercise_dir).as_posix()
        for raw_line in proc.stdout.splitlines():
            if "___ghost_" not in raw_line:
                continue
            tokens = raw_line.strip().split()
            symbol = tokens[-1] if tokens else raw_line.strip()
            leaked.add(f"{rel}:{symbol}")

    sorted_leaks = sorted(leaked)
    if sorted_leaks:
        return StepResult(
            name="ghost_stripping",
            passed=False,
            returncode=1,
            command=(nm_bin,),
            summary=f"Detected {len(sorted_leaks)} leaked ghost symbol(s) in compiled artifacts.",
            diagnostics="\n".join(sorted_leaks),
        )
    return StepResult(
        name="ghost_stripping",
        passed=True,
        returncode=0,
        command=(nm_bin,),
        summary=(
            f"Verified 0 leaked ___ghost_ symbols across {len(artifacts)} compiled artifact(s)."
        ),
    )


def _ensure_alire_post_fetch(
    *,
    alr_bin: str,
    repo_root: Path,
    env: dict[str, str],
) -> StepResult:
    """Bootstrap Alire dependencies (including ``sparklib_lib``) before GPR tools run.

    Returns:
        ``StepResult`` summarizing Alire dependency build/post-fetch initialization.
    """
    build_flag = (
        "--validation"
        if (repo_root / "spark_katas.gpr").is_file()
        else "--stop-after=post-fetch"
    )
    cmd = [alr_bin, "--non-interactive", "build", build_flag]
    proc = _run_cmd(cmd, cwd=repo_root, env=env)
    passed = proc.returncode == 0
    summary = (
        "Alire workspace dependencies initialized cleanly."
        if passed
        else f"Alire workspace initialization failed (exit {proc.returncode})."
    )
    return StepResult(
        name="alire_post_fetch",
        passed=passed,
        returncode=proc.returncode,
        command=tuple(cmd),
        summary=summary,
        diagnostics=_combine_output(proc),
    )


def _compile_spark_lib(
    *,
    alr_bin: str,
    exercise_dir: Path,
    assertions: str,
    repo_root: Path,
    env: dict[str, str],
) -> StepResult:
    """Compile ``practice.gpr`` via Alire's ``gprbuild`` with strict warnings-as-errors.

    Returns:
        ``StepResult`` describing the SPARK compilation outcome.
    """
    cmd = [
        alr_bin,
        "--non-interactive",
        "exec",
        "--",
        "gprbuild",
        "-P",
        str(exercise_dir / "practice.gpr"),
        "-p",
        f"-XPRACTICE_ASSERTIONS={assertions}",
    ]
    proc = _run_cmd(cmd, cwd=repo_root, env=env)
    passed = proc.returncode == 0
    summary = (
        f"SPARK library compiled cleanly (PRACTICE_ASSERTIONS={assertions})."
        if passed
        else f"SPARK library compilation failed (exit {proc.returncode})."
    )
    return StepResult(
        name="spark_compile",
        passed=passed,
        returncode=proc.returncode,
        command=tuple(cmd),
        summary=summary,
        diagnostics=_combine_output(proc),
    )


def _strip_pct_tokens(cols: list[str]) -> list[str]:
    """Remove parenthesized percentage annotations (e.g. ``(75%)``) from table rows.

    Returns:
        Filtered list of column tokens.
    """
    return [tok for tok in cols if not (tok.startswith("(") and tok.endswith(")"))]


def parse_unproved_vcs(gnatprove_out: Path) -> tuple[bool, int]:
    """Parse ``gnatprove.out`` summary table for unproved Verification Conditions.

    Args:
        gnatprove_out: Path to ``gnatprove.out`` summary file.

    Returns:
        Tuple ``(found_total_row, unproved_vc_count)``.
    """
    if not gnatprove_out.is_file():
        return False, 0
    for line in gnatprove_out.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("Total"):
            cols = _strip_pct_tokens(stripped.split())
            if not cols:
                return False, 0
            last_col = cols[-1]
            if last_col == ".":
                return True, 0
            digits = "".join(ch for ch in last_col if ch.isdigit())
            return True, (int(digits) if digits else 1)
    return False, 0


def parse_gnatprove_out_violations(
    gnatprove_out: Path,
    *,
    allowed_skipped_entities: frozenset[str] = _ALLOWED_IMPORT_SKIPPED_ENTITIES,
) -> list[str]:
    """Structurally audit ``gnatprove.out`` for waivers, ``Assume``, and skipped bodies.

    Args:
        gnatprove_out: Path to ``gnatprove.out`` report emitted by ``gnatprove``.
        allowed_skipped_entities: Intentional C-import entities whose body may be
            ``SPARK_Mode => Off`` (Module 10 ``Crc_C23_Binding``).

    Returns:
        List of violation descriptions (empty when clean).
    """
    if not gnatprove_out.is_file():
        return []

    violations: list[str] = []
    for raw_line in gnatprove_out.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("Total"):
            cols = _strip_pct_tokens(stripped.split())
            if len(cols) >= _MIN_TOTAL_TABLE_COLS and cols[-2] != ".":
                violations.append(
                    f"Justified check count is non-zero in gnatprove.out Total row ({cols[-2]})."
                )
        elif "Justified check messages:" in stripped:
            violations.append(
                "Unallowed pragma Annotate justified check reported in gnatprove.out."
            )
        elif "pragma Assume statements:" in stripped:
            violations.append(
                "Forbidden pragma Assume reported by GNATprove in gnatprove.out."
            )
        elif " skipped; " in stripped:
            entity_part, reason = stripped.split(" skipped; ", 1)
            entity = entity_part.split(" at ", 1)[0].strip()
            if not (
                entity in allowed_skipped_entities
                and reason.strip() == "body is SPARK_Mode => Off"
            ):
                violations.append(
                    f"Unexpected skipped SPARK entity in gnatprove.out: {stripped}"
                )
    return violations


def _classify_sarif_result(res: dict[str, object]) -> tuple[int, int]:
    """Classify one GNATprove SARIF result entry using structured JSON fields only.

    Inspects ``kind``, ``level``, ``ruleId``, ``properties``, and ``suppressions``
    without scraping diagnostic message strings.

    Args:
        res: Single SARIF v2.1.0 ``runs[].results[]`` object.

    Returns:
        Tuple ``(unproved_delta, warning_delta)``.
    """
    kind = str(res.get("kind", "")).strip().lower()
    level = str(res.get("level", "")).strip().lower()
    rule_id = str(res.get("ruleId", "")).strip().upper()
    props_obj = res.get("properties")
    props: dict[str, object] = (
        cast("dict[str, object]", props_obj) if isinstance(props_obj, dict) else {}
    )

    suppressions_obj = res.get("suppressions")
    supp_dicts: list[dict[str, object]] = (
        [
            cast("dict[str, object]", item)
            for item in cast("list[object]", suppressions_obj)
            if isinstance(item, dict)
        ]
        if isinstance(suppressions_obj, list)
        else []
    )
    has_rejected = any(
        str(s.get("status", "")).strip().lower() == "rejected" for s in supp_dicts
    )
    has_waiver = any(
        bool(s.get("justification"))
        or str(s.get("kind", "")).strip().lower() == "insource"
        for s in supp_dicts
    )
    if (
        supp_dicts
        and not has_rejected
        and not has_waiver
        and level == "warning"
        and not rule_id.startswith("VC_")
    ):
        return 0, 0

    prop_status = (
        str(props.get("status", props.get("check_status", ""))).strip().lower()
    )
    prop_severity = str(props.get("severity", "")).strip().lower()
    prop_justified = bool(props.get("justified"))
    prop_unproved = (
        prop_status in _SARIF_UNPROVED_STATUSES
        or prop_severity in _SARIF_UNPROVED_SEVERITIES
    )

    if has_waiver or prop_justified:
        return 1, 0
    if kind == "pass" and level in {"", "none", "note"} and not prop_unproved:
        return 0, 0
    is_vc_or_open_failure = (
        rule_id.startswith("VC_") and level in {"", "none", "warning"}
    ) or (kind == "open" and level in {"", "none"})
    if level == "error" or kind == "fail" or prop_unproved or is_vc_or_open_failure:
        return 1, 0
    return (0, 1) if (level == "warning" or kind == "open") else (0, 0)


def parse_sarif_unproved_vcs(sarif_path: Path) -> tuple[bool, int, int]:
    """Parse ``gnatprove.sarif`` (SARIF v2.1.0) for unproved checks and proof warnings.

    Args:
        sarif_path: Path to ``gnatprove.sarif`` emitted by ``gnatprove >= 16.2.0``.

    Returns:
        Tuple ``(found_sarif, unproved_vc_count, warning_count)``.
    """
    if not sarif_path.is_file():
        return False, 0, 0
    try:
        payload_obj: object = json.loads(sarif_path.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return False, 1, 0
    if not isinstance(payload_obj, dict):
        return False, 1, 0

    payload = cast("dict[str, object]", payload_obj)
    runs = payload.get("runs")
    if not isinstance(runs, list):
        return False, 1, 0

    unproved = 0
    warnings = 0
    for run_entry in cast("list[object]", runs):
        if not isinstance(run_entry, dict):
            continue
        results = cast("dict[str, object]", run_entry).get("results")
        if not isinstance(results, list):
            continue
        for res_entry in cast("list[object]", results):
            if not isinstance(res_entry, dict):
                continue
            u_delta, w_delta = _classify_sarif_result(
                cast("dict[str, object]", res_entry)
            )
            unproved += u_delta
            warnings += w_delta
    return True, unproved, warnings


def _run_gnatprove(
    *,
    alr_bin: str,
    exercise_dir: Path,
    level: int,
    repo_root: Path,
    env: dict[str, str],
) -> tuple[StepResult, int]:
    """Execute ``gnatprove`` and confirm zero unproved Silver/Gold VCs via SARIF and out.

    Returns:
        Tuple ``(prove_step_result, unproved_vc_count)``.
    """
    cmd = [
        alr_bin,
        "--non-interactive",
        "exec",
        "--",
        "gnatprove",
        "-P",
        str(exercise_dir / "practice.gpr"),
        "-XPRACTICE_ASSERTIONS=Check",
        "--mode=all",
        f"--level={level}",
        "--prover=cvc5,z3,altergo",
        "--checks-as-errors=on",
        "--proof-warnings=on",
        "--warnings=error",
        "--report=all",
        "-j0",
    ]
    proc = _run_cmd(cmd, cwd=repo_root, env=env)
    gp_dir = exercise_dir / "obj" / "Check" / "lib" / "gnatprove"
    found_summary, out_unproved = parse_unproved_vcs(gp_dir / "gnatprove.out")
    found_sarif, sarif_unproved, sarif_warnings = parse_sarif_unproved_vcs(
        gp_dir / "gnatprove.sarif"
    )
    out_violations = parse_gnatprove_out_violations(gp_dir / "gnatprove.out")
    unproved = max(out_unproved, sarif_unproved)
    diag = "\n".join(part for part in (_combine_output(proc), *out_violations) if part)
    passed = (
        proc.returncode == 0
        and (found_summary or found_sarif)
        and unproved == 0
        and sarif_warnings == 0
        and not out_violations
    )
    if (
        not passed
        and unproved == 0
        and (proc.returncode != 0 or sarif_warnings > 0 or bool(out_violations))
    ):
        unproved = max(1, len(out_violations))
    summary = (
        f"gnatprove --level={level} proved 100% of Silver/Gold VCs (0 unproved, SARIF+out verified)."
        if passed
        else (
            f"gnatprove --level={level} failed "
            f"({unproved} unproved/waived check(s), {sarif_warnings} proof warning(s), "
            f"{len(out_violations)} audit violation(s))."
        )
    )
    return (
        StepResult(
            name="gnatprove",
            passed=passed,
            returncode=proc.returncode,
            command=tuple(cmd),
            summary=summary,
            diagnostics=diag,
        ),
        unproved,
    )


def _build_and_run_ada_tests(
    exercise_dir: Path,
    ctx: _ExecContext,
) -> tuple[StepResult, StepResult]:
    """Compile and execute the 4-tier AUnit test runner for ``spark`` track.

    Returns:
        Tuple ``(test_build_step, test_execution_step)``.
    """
    build_cmd = [
        ctx.alr_bin,
        "--non-interactive",
        "exec",
        "--",
        "gprbuild",
        "-P",
        str(exercise_dir / "practice_tests.gpr"),
        "-p",
        f"-XPRACTICE_ASSERTIONS={ctx.assertions}",
    ]
    b_proc = _run_cmd(build_cmd, cwd=ctx.alr_cwd, env=ctx.env)
    build_step = StepResult(
        name="test_build",
        passed=b_proc.returncode == 0,
        returncode=b_proc.returncode,
        command=tuple(build_cmd),
        summary=(
            "4-tier AUnit test harness compiled cleanly."
            if b_proc.returncode == 0
            else f"AUnit test harness build failed (exit {b_proc.returncode})."
        ),
        diagnostics=_combine_output(b_proc),
    )
    if not build_step.passed:
        skipped = StepResult(
            name="test_execution",
            passed=False,
            returncode=b_proc.returncode,
            command=(),
            summary="Skipped test execution due to build failure.",
        )
        return build_step, skipped

    runner_bin = exercise_dir / "bin" / "practice_test_runner"
    run_cmd = [str(runner_bin)]
    r_proc = _run_cmd(run_cmd, cwd=exercise_dir, env=ctx.env)
    return build_step, evaluate_test_run(
        r_proc,
        phase=ctx.phase,
        command=tuple(run_cmd),
        harness_label="AUnit 4-tier suite",
    )


def _build_and_run_cmake_tests(
    exercise_dir: Path,
    ctx: _ExecContext,
) -> tuple[StepResult, StepResult]:
    """Configure, compile, and execute CMake 4.5+ C23/C++23 GoogleTest harness.

    Returns:
        Tuple ``(test_build_step, test_execution_step)``.
    """
    cmake_bin = _locate_tool("cmake", ctx.env)
    ctest_bin = _locate_tool("ctest", ctx.env)
    build_dir = exercise_dir / f"build_{ctx.phase}"
    cfg_cmd = [
        cmake_bin,
        "-S",
        str(exercise_dir),
        "-B",
        str(build_dir),
        "-G",
        "Ninja",
        f"-DAEGIS_ALIRE_WORKSPACE={ctx.alr_cwd}",
        f"-DPRACTICE_ASSERTIONS={ctx.assertions}",
    ]
    cfg_proc = _run_cmd(cfg_cmd, cwd=ctx.alr_cwd, env=ctx.env)
    if cfg_proc.returncode != 0:
        fail_cfg = StepResult(
            name="test_build",
            passed=False,
            returncode=cfg_proc.returncode,
            command=tuple(cfg_cmd),
            summary=f"CMake configure failed (exit {cfg_proc.returncode}).",
            diagnostics=_combine_output(cfg_proc),
        )
        return fail_cfg, StepResult(
            name="test_execution",
            passed=False,
            returncode=cfg_proc.returncode,
            command=(),
            summary="Skipped test execution due to CMake configure failure.",
        )

    bld_cmd = [cmake_bin, "--build", str(build_dir)]
    bld_proc = _run_cmd(bld_cmd, cwd=ctx.alr_cwd, env=ctx.env)
    build_step = StepResult(
        name="test_build",
        passed=bld_proc.returncode == 0,
        returncode=bld_proc.returncode,
        command=tuple(bld_cmd),
        summary=(
            "CMake 4.5+ C23/C++23 + SPARK + GoogleTest target compiled cleanly."
            if bld_proc.returncode == 0
            else f"CMake build failed (exit {bld_proc.returncode})."
        ),
        diagnostics=_combine_output(bld_proc),
    )
    if not build_step.passed:
        return build_step, StepResult(
            name="test_execution",
            passed=False,
            returncode=bld_proc.returncode,
            command=(),
            summary="Skipped test execution due to CMake build failure.",
        )

    if ctx.phase == "red":
        gtest_bin = build_dir / "practice_gtest_runner"
        run_cmd = [str(gtest_bin)]
        r_proc = _run_cmd(run_cmd, cwd=build_dir, env=ctx.env)
    else:
        run_cmd = [ctest_bin, "--test-dir", str(build_dir), "--output-on-failure"]
        r_proc = _run_cmd(run_cmd, cwd=build_dir, env=ctx.env)

    return build_step, evaluate_test_run(
        r_proc,
        phase=ctx.phase,
        command=tuple(run_cmd),
        harness_label="C23/C++23 GoogleTest 4-tier suite",
    )


def evaluate_test_run(
    proc: subprocess.CompletedProcess[str],
    *,
    phase: PhaseName,
    command: tuple[str, ...],
    harness_label: str,
) -> StepResult:
    """Evaluate test runner exit code against strict Red vs Green phase oracle rules.

    Args:
        proc: Completed test runner process result.
        phase: Target verification phase (``"red"`` or ``"green"``).
        command: Executed test runner command tuple.
        harness_label: Human-readable test harness name.

    Returns:
        ``StepResult`` reflecting Red failure-oracle or Green pass-oracle status.
    """
    diag = _combine_output(proc)
    rc = proc.returncode
    if phase == "red":
        crashed = rc < 0 or rc >= _SIGNAL_EXIT_FLOOR or "Segmentation fault" in diag
        passed = rc > 0 and not crashed
        if rc == 0:
            summary = (
                f"ANTI-SPOILER VIOLATION: {harness_label} passed in --phase red "
                "(stubs leaked a working solution or tests are vacuous)."
            )
        elif crashed:
            summary = f"{harness_label} crashed with signal/exit {rc} in --phase red."
        else:
            summary = f"{harness_label} failed cleanly as expected in --phase red (exit {rc})."
        return StepResult(
            name="test_execution",
            passed=passed,
            returncode=rc,
            command=command,
            summary=summary,
            diagnostics=diag,
        )

    passed = rc == 0
    summary = (
        f"{harness_label} passed 100% of tests in --phase green."
        if passed
        else f"{harness_label} failed in --phase green (exit {rc})."
    )
    return StepResult(
        name="test_execution",
        passed=passed,
        returncode=rc,
        command=command,
        summary=summary,
        diagnostics=diag,
    )


def _record_verified_state(
    exercise_dir: Path,
    *,
    track: TrackName,
    phase: PhaseName,
    level: int,
    passed: bool,
) -> None:
    """Persist verification outcome into ``.practice_state.json``."""
    now_iso = datetime.datetime.now(datetime.UTC).isoformat()
    existing = load_practice_state(exercise_dir)
    if existing is None:
        existing = PracticeState(
            slug=exercise_dir.name,
            module_id="CUSTOM",
            title=exercise_dir.name,
            track=track,
            prefix="CUSTOM",
            is_custom=True,
            scaffolded_at=now_iso,
        )
    updated = replace(
        existing,
        red_verified=existing.red_verified or (passed and phase == "red"),
        green_verified=existing.green_verified or (passed and phase == "green"),
        green_level=level if (passed and phase == "green") else existing.green_level,
        last_phase=phase,
        last_verified_at=now_iso,
    )
    save_practice_state(exercise_dir, updated)


def verify_exercise(
    slug_or_dir: str,
    *,
    phase: PhaseName,
    level: int = 4,
    output_dir: Path | None = None,
    repo_root: Path = REPO_ROOT,
) -> VerifyReport:
    """Run full ``--phase red`` or ``--phase green`` verification on an exercise.

    Args:
        slug_or_dir: Exercise slug, numeric ID, or directory path.
        phase: Verification target phase (``"red"`` or ``"green"``).
        level: ``gnatprove`` proof level (``2`` or ``4``; used in ``--phase green``).
        output_dir: Optional practice scratch root override.
        repo_root: Repository root path containing ``alire.toml``.

    Returns:
        Structured ``VerifyReport`` detailing every stage and VC count.
    """
    ex_dir = resolve_exercise_dir(
        slug_or_dir,
        output_dir=output_dir,
        repo_root=repo_root,
    )
    track = detect_exercise_track(ex_dir)
    steps: list[StepResult] = [check_exercise_hygiene(ex_dir)]
    if not steps[0].passed:
        return VerifyReport(
            slug=ex_dir.name,
            exercise_dir=str(ex_dir),
            track=track,
            phase=phase,
            level=level,
            passed=False,
            unproved_vcs=0,
            steps=tuple(steps),
        )

    env = _toolchain_env(repo_root)
    ctx = _ExecContext(
        alr_bin=_locate_tool("alr", env),
        alr_cwd=repo_root if (repo_root / "alire.toml").is_file() else ex_dir,
        assertions="Ignore" if phase == "red" else "Check",
        phase=phase,
        env=env,
    )
    unproved_vcs = 0

    for pre_step in (
        _ensure_alire_post_fetch(
            alr_bin=ctx.alr_bin,
            repo_root=ctx.alr_cwd,
            env=ctx.env,
        ),
        _run_gnatformat_check(
            alr_bin=ctx.alr_bin,
            exercise_dir=ex_dir,
            repo_root=ctx.alr_cwd,
            env=ctx.env,
        ),
        _compile_spark_lib(
            alr_bin=ctx.alr_bin,
            exercise_dir=ex_dir,
            assertions=ctx.assertions,
            repo_root=ctx.alr_cwd,
            env=ctx.env,
        ),
    ):
        steps.append(pre_step)
        if not pre_step.passed:
            return VerifyReport(
                slug=ex_dir.name,
                exercise_dir=str(ex_dir),
                track=track,
                phase=phase,
                level=level,
                passed=False,
                unproved_vcs=0,
                steps=tuple(steps),
            )

    ghost_step = check_ghost_stripping(ex_dir, env=ctx.env)
    steps.append(ghost_step)
    if not ghost_step.passed:
        return VerifyReport(
            slug=ex_dir.name,
            exercise_dir=str(ex_dir),
            track=track,
            phase=phase,
            level=level,
            passed=False,
            unproved_vcs=0,
            steps=tuple(steps),
        )

    if phase == "green":
        prove_step, unproved_vcs = _run_gnatprove(
            alr_bin=ctx.alr_bin,
            exercise_dir=ex_dir,
            level=level,
            repo_root=ctx.alr_cwd,
            env=ctx.env,
        )
        steps.append(prove_step)

    steps.extend(
        _build_and_run_ada_tests(ex_dir, ctx)
        if track == "spark"
        else _build_and_run_cmake_tests(ex_dir, ctx)
    )

    all_passed = all(step.passed for step in steps)
    _record_verified_state(
        ex_dir,
        track=track,
        phase=phase,
        level=level,
        passed=all_passed,
    )
    return VerifyReport(
        slug=ex_dir.name,
        exercise_dir=str(ex_dir),
        track=track,
        phase=phase,
        level=level,
        passed=all_passed,
        unproved_vcs=unproved_vcs,
        steps=tuple(steps),
    )
