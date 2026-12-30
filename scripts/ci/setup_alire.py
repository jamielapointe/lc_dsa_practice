#!/usr/bin/env python3
# /// script
# requires-python = ">=3.15"
# dependencies = []
# ///
"""Idempotent Alire index pinning, OS-aware GNAT selection, and lockfile origin audit.

Provides 100% local/CI parity for the SPARK Ada 2022 kata suite:
1. Pins the Alire ``community`` index to an immutable 40-char commit SHA on
   ``alire-project/alire-index`` (``stable-1.4.0``), delivering deterministic
   3-platform SHA-256/SHA-512 verification without committing a single-OS
   ``alire/alire.lock``.
2. Selects the exact OS-appropriate GNAT FSF & GPRbuild toolchain
   (``gnat_native=16.2.0-pre0`` on macOS 27+, ``gnat_native=16.1.0`` otherwise;
   ``gprbuild=26.0.1``) and disables the interactive toolchain assistant.
3. Runs ``alr --non-interactive build --stop-after=post-fetch`` and audits
   ``alire/alire.lock`` fail-closed to reject mutable branch archives
   (``/refs/heads/``) or origins lacking cryptographic hashes / pinned commits.
"""

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast


if TYPE_CHECKING:
    from collections.abc import Sequence


REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
ALIRE_INDEX_REPO_URL: Final[str] = "https://github.com/alire-project/alire-index"

# renovate: datasource=git-refs depName=https://github.com/alire-project/alire-index currentValue=stable-1.4.0
ALIRE_INDEX_COMMIT: Final[str] = "cf049fde493c48c2c3bd72c072a976ba6b366899"

GNAT_LINUX_VERSION: Final[str] = "16.1.0"
GNAT_MACOS27_VERSION: Final[str] = "16.2.0-pre0"
GPRBUILD_VERSION: Final[str] = "26.0.1"
MACOS_PRE_RELEASE_FLOOR: Final[int] = 27
_MIN_TABLE_COLS: Final[int] = 3

_HEX_SHA40_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{40}$")
_HASH_ENTRY_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?:sha256|sha512):[0-9a-fA-F]{64,128}$"
)
_MUTABLE_BRANCH_RE: Final[re.Pattern[str]] = re.compile(
    r"/refs/heads/",
    re.IGNORECASE,
)


class AlireSetupError(RuntimeError):
    """Raised when Alire index pinning, toolchain setup, or origin audit fails."""


def build_alire_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Construct subprocess environment with standard Alire binary paths on PATH.

    Args:
        base_env: Optional starting environment mapping (defaults to ``os.environ``).

    Returns:
        Copy of the environment dictionary with Alire search paths appended if
        present on disk.
    """
    env = dict(os.environ if base_env is None else base_env)
    extra_dirs = (
        str(Path.home() / ".local" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
    )
    parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    for candidate in extra_dirs:
        if candidate not in parts and Path(candidate).is_dir():
            parts.append(candidate)
    env["PATH"] = os.pathsep.join(parts)
    return env


def locate_alr(env: dict[str, str]) -> str:
    """Locate the ``alr`` executable on ``env['PATH']``.

    Args:
        env: Subprocess environment mapping.

    Returns:
        Absolute path to the ``alr`` executable.

    Raises:
        AlireSetupError: If ``alr`` cannot be found.
    """
    resolved = shutil.which("alr", path=env.get("PATH"))
    if resolved is None:
        msg = "Required executable 'alr' not found on PATH."
        raise AlireSetupError(msg)
    return resolved


def pinned_index_url(commit: str = ALIRE_INDEX_COMMIT) -> str:
    """Build the immutable ``git+https://...#<commit>`` URL for ``alire-index``.

    Args:
        commit: 40-character lowercase hexadecimal Git commit SHA.

    Returns:
        Alire git index URL pinned to ``commit``.

    Raises:
        AlireSetupError: If ``commit`` is not a valid 40-char lowercase hex SHA.
    """
    if not _HEX_SHA40_RE.match(commit):
        msg = f"ALIRE_INDEX_COMMIT must be a 40-char lowercase hex SHA (got {commit!r})"
        raise AlireSetupError(msg)
    return f"git+{ALIRE_INDEX_REPO_URL}#{commit}"


def detect_macos_major_version(
    *,
    mac_ver_str: str | None = None,
    env: dict[str, str] | None = None,
) -> int:
    """Determine the major macOS product version (e.g. ``26`` or ``27``).

    Args:
        mac_ver_str: Optional explicit version string (for testing).
        env: Optional subprocess environment used if falling back to ``sw_vers``.

    Returns:
        Integer major macOS version.

    Raises:
        AlireSetupError: If the version string cannot be parsed.
    """
    raw = mac_ver_str if mac_ver_str is not None else platform.mac_ver()[0]
    if not raw.strip():
        proc = subprocess.run(
            ["sw_vers", "-productVersion"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            raw = proc.stdout.strip()
    major_token = raw.strip().split(".", maxsplit=1)[0]
    if not major_token.isdigit():
        msg = f"Unable to parse macOS major version from {raw!r}"
        raise AlireSetupError(msg)
    return int(major_token)


def select_toolchain_specs(
    *,
    system: str | None = None,
    macos_major: int | None = None,
    env: dict[str, str] | None = None,
) -> tuple[str, str]:
    """Select exact ``(gnat_native, gprbuild)`` crate specs for the active host OS.

    Args:
        system: Optional ``platform.system()`` override (``"Linux"`` or ``"Darwin"``).
        macos_major: Optional macOS major version override when ``system == "Darwin"``.
        env: Optional environment mapping for ``sw_vers`` fallback on macOS.

    Returns:
        Tuple ``("gnat_native=<ver>", "gprbuild=<ver>")``.
    """
    host_system = platform.system() if system is None else system
    if host_system == "Darwin":
        major = (
            macos_major
            if macos_major is not None
            else detect_macos_major_version(env=env)
        )
        gnat_ver = (
            GNAT_MACOS27_VERSION
            if major >= MACOS_PRE_RELEASE_FLOOR
            else GNAT_LINUX_VERSION
        )
    else:
        gnat_ver = GNAT_LINUX_VERSION
    return f"gnat_native={gnat_ver}", f"gprbuild={GPRBUILD_VERSION}"


def _run_alr(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    step_label: str,
) -> subprocess.CompletedProcess[str]:
    """Run an ``alr`` command and raise ``AlireSetupError`` on non-zero exit.

    Args:
        cmd: Argument vector beginning with ``alr``.
        cwd: Working directory for command execution.
        env: Subprocess environment mapping.
        step_label: Human-readable context label for diagnostics.

    Returns:
        Completed process result.

    Raises:
        AlireSetupError: If the command exits non-zero.
    """
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        combined = "\n".join(
            part.strip() for part in (proc.stdout, proc.stderr) if part.strip()
        )
        msg = f"{step_label} failed (exit {proc.returncode}):\n{combined}"
        raise AlireSetupError(msg)
    return proc


def is_community_index_pinned(
    index_list_output: str,
    expected_url: str,
) -> bool:
    """Check whether ``alr index --list`` already pins ``community`` to ``expected_url``.

    Args:
        index_list_output: Standard output from ``alr --non-interactive index --list``.
        expected_url: Expected ``git+https://...#<commit>`` index URL.

    Returns:
        ``True`` if ``community`` is configured with ``expected_url``.
    """
    for line in index_list_output.splitlines():
        tokens = line.split()
        if (
            len(tokens) >= _MIN_TABLE_COLS
            and tokens[1] == "community"
            and tokens[2] == expected_url
        ):
            return True
    return False


def ensure_pinned_community_index(
    *,
    alr_bin: str,
    repo_root: Path,
    env: dict[str, str],
    commit: str = ALIRE_INDEX_COMMIT,
) -> bool:
    """Idempotently pin the Alire ``community`` index to an immutable commit SHA.

    Args:
        alr_bin: Path to ``alr`` executable.
        repo_root: Repository root directory.
        env: Subprocess environment mapping.
        commit: 40-char commit SHA on ``alire-project/alire-index``.

    Returns:
        ``True`` if the index was updated, ``False`` if already pinned at ``commit``.
    """
    expected_url = pinned_index_url(commit)
    list_proc = subprocess.run(
        [alr_bin, "--non-interactive", "index", "--list"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if list_proc.returncode == 0 and is_community_index_pinned(
        list_proc.stdout, expected_url
    ):
        return False

    subprocess.run(
        [alr_bin, "--non-interactive", "index", "--del", "community"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    _run_alr(
        [
            alr_bin,
            "--non-interactive",
            "index",
            "--name",
            "community",
            "--add",
            expected_url,
        ],
        cwd=repo_root,
        env=env,
        step_label=f"Pin Alire community index to {commit}",
    )
    return True


def _is_toolchain_selected(
    toolchain_output: str,
    gnat_spec: str,
    gprbuild_spec: str,
) -> bool:
    """Check whether ``alr toolchain`` already marks both target tools as Default.

    Args:
        toolchain_output: Standard output from ``alr --non-interactive toolchain``.
        gnat_spec: Target GNAT selector (``"gnat_native=<ver>"``).
        gprbuild_spec: Target GPRbuild selector (``"gprbuild=<ver>"``).

    Returns:
        ``True`` when both crates are listed with ``Default`` status at exact version.
    """
    expected = dict(spec.split("=", maxsplit=1) for spec in (gnat_spec, gprbuild_spec))
    found: set[str] = set()
    for line in toolchain_output.splitlines():
        tokens = line.split()
        if len(tokens) >= _MIN_TABLE_COLS and tokens[2] == "Default":
            crate_name, crate_ver = tokens[0], tokens[1]
            if expected.get(crate_name) == crate_ver:
                found.add(crate_name)
    return found == set(expected)


def ensure_platform_toolchain(
    *,
    alr_bin: str,
    repo_root: Path,
    env: dict[str, str],
    gnat_spec: str,
    gprbuild_spec: str,
) -> bool:
    """Idempotently select the exact OS-specific GNAT and GPRbuild toolchain.

    Args:
        alr_bin: Path to ``alr`` executable.
        repo_root: Repository root directory.
        env: Subprocess environment mapping.
        gnat_spec: Exact GNAT selector (e.g. ``"gnat_native=16.1.0"``).
        gprbuild_spec: Exact GPRbuild selector (e.g. ``"gprbuild=26.0.1"``).

    Returns:
        ``True`` if toolchain selection ran, ``False`` if already selected.
    """
    probe = subprocess.run(
        [alr_bin, "--non-interactive", "toolchain"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if probe.returncode == 0 and _is_toolchain_selected(
        probe.stdout, gnat_spec, gprbuild_spec
    ):
        return False

    _run_alr(
        [
            alr_bin,
            "--non-interactive",
            "toolchain",
            "--select",
            gnat_spec,
            gprbuild_spec,
        ],
        cwd=repo_root,
        env=env,
        step_label=f"Select Alire toolchain ({gnat_spec}, {gprbuild_spec})",
    )
    _run_alr(
        [alr_bin, "--non-interactive", "toolchain", "--disable-assistant"],
        cwd=repo_root,
        env=env,
        step_label="Disable Alire interactive toolchain assistant",
    )
    return True


def _validate_origin_entry(
    crate_label: str,
    origin: dict[str, object],
) -> list[str]:
    """Audit a single resolved ``[solution.state.release.origin]`` mapping.

    Args:
        crate_label: Human-readable ``<crate>=<version>`` identifier.
        origin: Parsed TOML dictionary for the release origin.

    Returns:
        List of security/immutability violations (empty when compliant).
    """
    violations: list[str] = []
    raw_url = origin.get("url")
    if not isinstance(raw_url, str) or not raw_url.strip():
        return [f"{crate_label}: origin missing non-empty 'url' field"]
    url = raw_url.strip()

    if not url.startswith(("https://", "git+https://")):
        violations.append(
            f"{crate_label}: origin URL must use https:// or git+https:// (got {url!r})"
        )
    if _MUTABLE_BRANCH_RE.search(url):
        violations.append(
            f"{crate_label}: mutable branch archive URL '/refs/heads/' is forbidden ({url!r})"
        )

    raw_commit = origin.get("commit")
    has_pinned_commit = isinstance(raw_commit, str) and bool(
        _HEX_SHA40_RE.match(raw_commit.strip())
    )
    if raw_commit is not None and not has_pinned_commit:
        violations.append(
            f"{crate_label}: origin 'commit' must be a 40-char lowercase hex SHA (got {raw_commit!r})"
        )

    raw_hashes = origin.get("hashes")
    valid_hashes: list[str] = []
    if isinstance(raw_hashes, list):
        for item in cast("list[object]", raw_hashes):
            if isinstance(item, str) and _HASH_ENTRY_RE.match(item.strip()):
                valid_hashes.append(item.strip())
            else:
                violations.append(
                    f"{crate_label}: invalid cryptographic hash entry {item!r}"
                )

    if url.startswith("git+"):
        if not has_pinned_commit:
            violations.append(
                f"{crate_label}: git origin {url!r} missing pinned 40-char 'commit'"
            )
    elif not valid_hashes and not has_pinned_commit:
        violations.append(
            f"{crate_label}: archive origin {url!r} missing cryptographic 'hashes' (sha256/sha512)"
        )

    return violations


def audit_alire_lock(lock_path: Path) -> list[str]:
    """Fail-closed audit of ``alire/alire.lock`` resolved crate origins.

    Rejects:
    - Missing or unsolved ``alire/alire.lock``.
    - Any crate origin referencing a mutable branch archive (``/refs/heads/``).
    - Non-HTTPS remote URLs.
    - Git origins without a pinned 40-char lowercase hex ``commit``.
    - Archive origins lacking valid ``sha256:`` or ``sha512:`` digests.

    Args:
        lock_path: Path to ``alire/alire.lock``.

    Returns:
        List of violation messages (empty when every resolved crate passes).
    """
    if not lock_path.is_file():
        return [f"Missing Alire lockfile: {lock_path}"]

    try:
        parsed = cast(
            "dict[str, object]",
            tomllib.loads(lock_path.read_text(encoding="utf-8")),
        )
    except (OSError, tomllib.TOMLDecodeError) as err:
        return [f"Failed to parse {lock_path}: {err}"]

    solution_obj = parsed.get("solution")
    if not isinstance(solution_obj, dict):
        return [f"{lock_path}: missing [solution] table"]
    solution = cast("dict[str, object]", solution_obj)

    context_obj = solution.get("context")
    if (
        not isinstance(context_obj, dict)
        or cast("dict[str, object]", context_obj).get("solved") is not True
    ):
        return [f"{lock_path}: Alire solution is not marked solved = true"]

    states_obj = solution.get("state")
    if not isinstance(states_obj, list) or not states_obj:
        return [f"{lock_path}: missing resolved [[solution.state]] entries"]

    violations: list[str] = []
    for idx, state_raw in enumerate(cast("list[object]", states_obj)):
        if not isinstance(state_raw, dict):
            violations.append(f"solution.state[{idx}]: expected TOML table")
            continue
        state = cast("dict[str, object]", state_raw)
        crate_name = str(state.get("crate", f"<unknown-{idx}>"))
        release_obj = state.get("release")
        if not isinstance(release_obj, dict):
            violations.append(f"{crate_name}: missing release metadata in lockfile")
            continue
        release = cast("dict[str, object]", release_obj)
        version = str(release.get("version", "?"))
        crate_label = f"{crate_name}={version}"
        origin_obj = release.get("origin")
        if not isinstance(origin_obj, dict):
            violations.append(f"{crate_label}: missing [origin] table in lockfile")
            continue
        violations.extend(
            _validate_origin_entry(
                crate_label,
                cast("dict[str, object]", origin_obj),
            )
        )

    return violations


def setup_and_audit_alire(
    *,
    repo_root: Path = REPO_ROOT,
    commit: str = ALIRE_INDEX_COMMIT,
    audit_only: bool = False,
) -> None:
    """Execute full Alire index pin, toolchain selection, fetch, and origin audit.

    Args:
        repo_root: Repository root containing ``alire.toml``.
        commit: 40-char commit SHA on ``alire-project/alire-index``.
        audit_only: When ``True``, skip index/toolchain mutation and audit
            ``alire/alire.lock`` only.

    Raises:
        AlireSetupError: If any setup command or origin security audit fails.
    """
    lock_path = repo_root / "alire" / "alire.lock"
    if not audit_only:
        env = build_alire_env()
        alr_bin = locate_alr(env)
        index_updated = ensure_pinned_community_index(
            alr_bin=alr_bin,
            repo_root=repo_root,
            env=env,
            commit=commit,
        )
        index_state = "pinned" if index_updated else "already pinned"
        sys.stdout.write(
            f"[OK] Alire community index {index_state} at {pinned_index_url(commit)}\n"
        )

        gnat_spec, gprbuild_spec = select_toolchain_specs(env=env)
        tc_updated = ensure_platform_toolchain(
            alr_bin=alr_bin,
            repo_root=repo_root,
            env=env,
            gnat_spec=gnat_spec,
            gprbuild_spec=gprbuild_spec,
        )
        tc_state = "selected" if tc_updated else "already active"
        sys.stdout.write(
            f"[OK] Alire toolchain {tc_state}: {gnat_spec}, {gprbuild_spec}\n"
        )

        _run_alr(
            [alr_bin, "--non-interactive", "build", "--stop-after=post-fetch"],
            cwd=repo_root,
            env=env,
            step_label="Resolve and fetch Alire workspace dependencies",
        )

    violations = audit_alire_lock(lock_path)
    if violations:
        formatted = "\n".join(f"  - {item}" for item in violations)
        msg = f"Alire lockfile origin audit failed ({len(violations)} violation(s)):\n{formatted}"
        raise AlireSetupError(msg)

    sys.stdout.write(
        f"[OK] Alire lockfile origin audit passed (0 mutable /refs/heads/ URLs, "
        f"all origins cryptographically pinned): {lock_path}\n"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for deterministic Alire index/toolchain setup and audit.

    Args:
        argv: Optional command-line argument vector.

    Returns:
        Exit status code (``0`` on success, ``1`` on failure).
    """
    parser = argparse.ArgumentParser(
        description=(
            "Pin Alire community index to an immutable commit SHA, select exact "
            "platform GNAT/GPRbuild toolchain, and audit alire/alire.lock origins."
        ),
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root containing alire.toml (default: workspace root)",
    )
    parser.add_argument(
        "--index-commit",
        default=ALIRE_INDEX_COMMIT,
        help="40-char alire-index commit SHA to pin (default: pinned constant)",
    )
    parser.add_argument(
        "--audit-only",
        action="store_true",
        help="Skip index/toolchain commands and audit existing alire/alire.lock only",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        setup_and_audit_alire(
            repo_root=args.repo_root.resolve(),
            commit=str(args.index_commit),
            audit_only=bool(args.audit_only),
        )
    except AlireSetupError as err:
        sys.stderr.write(f"[ERROR] {err}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
