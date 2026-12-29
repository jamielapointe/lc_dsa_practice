"""Shared ``static.rust-lang.org`` toolchain download, verification, and manifest helpers.

Centralizes host triple detection, streaming SHA-256 verification and retried
atomic downloads, fail-closed safe tar extraction and Rust ``install.sh``
component overlay, atomic JSON stamp persistence, and
``channel-rust-<version>.toml`` manifest parsing shared across
``scripts/crubit/bootstrap_crubit.py``, ``scripts/ci/run_miri.py``, and future
Rust toolchain decoupling workflows.
"""

import hashlib
import hmac
import json
import logging
import platform
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Final, cast

import structlog
lazy import httpx


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence


RUST_DIST_ROOT_URL: Final[str] = "https://static.rust-lang.org/dist"
SUPPORTED_HOST_TRIPLES: Final[frozenset[str]] = frozenset({
    "x86_64-unknown-linux-gnu",
    "aarch64-unknown-linux-gnu",
    "aarch64-apple-darwin",
})
SHA256_HEX_LENGTH: Final[int] = 64
DEFAULT_CHUNK_BYTES: Final[int] = 1024 * 1024
DEFAULT_DOWNLOAD_TIMEOUT_SECONDS: Final[float] = 120.0
DEFAULT_MAX_DOWNLOAD_ATTEMPTS: Final[int] = 3
DEFAULT_BACKOFF_SECONDS: Final[float] = 1.0
RETRYABLE_HTTP_STATUS_CODES: Final[frozenset[int]] = frozenset({
    408,
    429,
    500,
    502,
    503,
    504,
})

type TargetArtifactMap = frozendict[str, ComponentArtifact]


class RustDistError(RuntimeError):
    """Raised when Rust toolchain download, verification, extraction, or manifest parsing fails."""


@dataclass(frozen=True, slots=True, kw_only=True)
class DownloadConfig:
    """Retry, timeout, and HTTP client settings for verified archive downloads.

    Attributes:
        timeout: Per-request timeout in seconds.
        max_attempts: Maximum total download attempts (must be ``>= 1``).
        backoff_seconds: Base delay in seconds for exponential retry backoff.
        client: Optional preconfigured ``httpx.Client`` (defaults to ``httpx.stream``).
        sleep_fn: Sleep callable used between retries (injectable for offline tests).
    """

    timeout: float = DEFAULT_DOWNLOAD_TIMEOUT_SECONDS
    max_attempts: int = DEFAULT_MAX_DOWNLOAD_ATTEMPTS
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS
    client: httpx.Client | None = None
    sleep_fn: Callable[[float], None] = time.sleep

    def __post_init__(self) -> None:
        """Validates retry and timeout bounds.

        Raises:
            RustDistError: If ``max_attempts < 1``, ``timeout <= 0``, or ``backoff_seconds < 0``.
        """
        if self.max_attempts < 1:
            message = f"max_attempts must be >= 1, got {self.max_attempts}"
            raise RustDistError(message)
        if self.timeout <= 0:
            message = f"timeout must be > 0, got {self.timeout}"
            raise RustDistError(message)
        if self.backoff_seconds < 0:
            message = f"backoff_seconds must be >= 0, got {self.backoff_seconds}"
            raise RustDistError(message)


@dataclass(frozen=True, slots=True, kw_only=True)
class ComponentArtifact:
    """Single verified component tarball entry parsed from a Rust channel manifest.

    Attributes:
        component: Canonical component package name (e.g. ``rustc``, ``rust-src``).
        target: Target triple (or ``"*"`` for target-independent packages like ``rust-src``).
        version: Version string recorded in the channel manifest.
        url: HTTPS download URL for the component archive.
        sha256: Lowercase 64-character SHA-256 hex digest.
    """

    component: str
    target: str
    version: str
    url: str
    sha256: str


@dataclass(frozen=True, slots=True, kw_only=True)
class RustChannelManifest:
    """Parsed representation of a ``static.rust-lang.org`` ``channel-rust-*.toml`` file.

    Attributes:
        date: Release distribution date string (e.g. ``"2026-12-24"``).
        manifest_version: Manifest schema version string (typically ``"2"``).
        packages: Mapping from canonical component name to per-target artifacts.
        renames: Mapping from short component alias (e.g. ``"miri"``) to canonical name.
    """

    date: str
    manifest_version: str
    packages: frozendict[str, TargetArtifactMap]
    renames: frozendict[str, str] = frozendict()

    def resolve_name(self, component: str) -> str:
        """Resolves a component alias (e.g. ``miri`` -> ``miri-preview``) via ``[renames]``.

        Args:
            component: Requested component name or alias.

        Returns:
            Canonical package name present in the manifest.
        """
        if component in self.packages:
            return component
        return self.renames.get(component, component)

    def get_artifact(self, component: str, target: str) -> ComponentArtifact:
        """Looks up the artifact specification for ``component`` and ``target``.

        Falls back to target ``"*"`` for target-independent components such as
        ``rust-src``.

        Args:
            component: Component name or alias (e.g. ``"rust"``, ``"rust-src"``, ``"miri"``).
            target: Target triple (e.g. ``"x86_64-unknown-linux-gnu"``) or ``"*"``.

        Returns:
            The matching :class:`ComponentArtifact`.

        Raises:
            RustDistError: If the component or target is unavailable in the manifest.
        """
        canonical = self.resolve_name(component)
        target_map = self.packages.get(canonical)
        if target_map is None:
            message = (
                f"Component {component!r} (resolved={canonical!r}) not found in "
                f"channel manifest dated {self.date}"
            )
            raise RustDistError(message)

        artifact = target_map.get(target) or target_map.get("*")
        if artifact is None:
            message = (
                f"Component {canonical!r} is unavailable for target {target!r} in "
                f"channel manifest dated {self.date}"
            )
            raise RustDistError(message)
        return artifact

    def resolve_components(
        self,
        components: Sequence[str],
        target: str,
    ) -> tuple[ComponentArtifact, ...]:
        """Resolves an ordered tuple of component artifacts for ``target``.

        Args:
            components: Ordered component names or aliases to resolve.
            target: Rust target triple.

        Returns:
            Tuple of resolved :class:`ComponentArtifact` entries in requested order.
        """
        return tuple(self.get_artifact(comp, target) for comp in components)


def build_stderr_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Builds an isolated stdlib-backed structlog logger for toolchain scripts.

    Args:
        name: Logger module name (typically ``__name__``).

    Returns:
        Bound stdlib-backed structlog logger.
    """
    bound = structlog.wrap_logger(
        logging.getLogger(name),
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
    )
    return cast("structlog.stdlib.BoundLogger", bound)


def configure_stderr_logging(name: str, *, verbose: bool = False) -> None:
    """Configures structured stderr logging for a toolchain script.

    Args:
        name: Logger module name to adjust level on.
        verbose: When ``True``, enables ``DEBUG`` logging; otherwise ``INFO``.
    """
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        stream=sys.stderr,
    )
    logging.getLogger(name).setLevel(level)


def detect_host_triple(
    system: str | None = None,
    machine: str | None = None,
    *,
    context: str = "Rust toolchain",
) -> str:
    """Detects the supported Rust host triple for the current or provided OS and arch.

    Args:
        system: Optional OS name (defaults to ``platform.system()``).
        machine: Optional CPU architecture (defaults to ``platform.machine()``).
        context: Human-readable context label included in error diagnostics.

    Returns:
        One of :data:`SUPPORTED_HOST_TRIPLES`.

    Raises:
        RustDistError: If the OS/architecture pair is unsupported.
    """
    os_name = (system or platform.system()).strip()
    arch = (machine or platform.machine()).strip().lower()

    if os_name == "Linux":
        if arch in {"x86_64", "amd64"}:
            return "x86_64-unknown-linux-gnu"
        if arch in {"aarch64", "arm64"}:
            return "aarch64-unknown-linux-gnu"
    elif os_name == "Darwin" and arch in {"arm64", "aarch64"}:
        return "aarch64-apple-darwin"

    message = (
        f"Unsupported host platform for {context}: system={os_name!r}, machine={arch!r}"
    )
    raise RustDistError(message)


def validate_sha256_hex(digest: str) -> str:
    """Validates and normalizes a 64-character SHA-256 hex digest.

    Args:
        digest: Candidate hex digest string.

    Returns:
        Normalized lowercase 64-character hex digest.

    Raises:
        RustDistError: If ``digest`` is not valid 64-character hexadecimal.
    """
    normalized = digest.strip().lower()
    if len(normalized) != SHA256_HEX_LENGTH:
        message = (
            f"Invalid SHA-256 digest length ({len(normalized)}, expected "
            f"{SHA256_HEX_LENGTH}): {digest!r}"
        )
        raise RustDistError(message)
    try:
        int(normalized, 16)
    except ValueError as exc:
        message = f"Invalid non-hexadecimal SHA-256 digest: {digest!r}"
        raise RustDistError(message) from exc
    return normalized


def sha256_file(path: Path, *, chunk_size: int = DEFAULT_CHUNK_BYTES) -> str:
    """Computes the lowercase SHA-256 hex digest of a file via streaming reads.

    Args:
        path: File path to hash.
        chunk_size: Read buffer size in bytes.

    Returns:
        64-character lowercase SHA-256 hex digest.
    """
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sha256(path: Path, expected_sha256: str) -> None:
    """Fail-closed verification of a file against an expected SHA-256 digest.

    Args:
        path: File to verify.
        expected_sha256: Expected 64-character SHA-256 hex digest.

    Raises:
        RustDistError: If the file does not exist, the expected digest is
            malformed, or the computed digest mismatches.
    """
    expected = validate_sha256_hex(expected_sha256)
    if not path.is_file():
        message = f"Expected downloaded archive does not exist: {path}"
        raise RustDistError(message)
    actual = sha256_file(path)
    if not hmac.compare_digest(actual, expected):
        message = f"SHA-256 mismatch for {path.name}: expected {expected}, got {actual}"
        raise RustDistError(message)


def read_stamp(stamp_path: Path) -> dict[str, object] | None:
    """Reads a JSON stamp file if present and valid.

    Args:
        stamp_path: Path to the stamp file.

    Returns:
        Parsed JSON dictionary, or ``None`` if missing, unreadable, or not a dict.
    """
    if not stamp_path.is_file():
        return None
    try:
        data = json.loads(stamp_path.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return None
    return cast("dict[str, object]", data) if isinstance(data, dict) else None


def write_stamp(stamp_path: Path, payload: Mapping[str, object]) -> None:
    """Atomically writes a JSON stamp file via a sibling temporary file.

    Args:
        stamp_path: Destination stamp file path.
        payload: JSON-serializable metadata mapping.
    """
    stamp_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = stamp_path.with_suffix(".tmp")
    tmp_path.write_text(
        json.dumps(dict(payload), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp_path.replace(stamp_path)


def is_stamp_valid(stamp_path: Path, expected: Mapping[str, object]) -> bool:
    """Returns whether ``stamp_path`` exists and equals ``expected`` exactly.

    Args:
        stamp_path: Stamp file path to inspect.
        expected: Expected stamp dictionary payload.

    Returns:
        ``True`` if the parsed stamp equals ``dict(expected)``, else ``False``.
    """
    return read_stamp(stamp_path) == dict(expected)


def _is_retryable_http_error(exc: httpx.HTTPError) -> bool:
    """Returns whether an ``httpx.HTTPError`` is a transient network or 5xx/429 failure."""
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in RETRYABLE_HTTP_STATUS_CODES
    return isinstance(exc, httpx.TransportError)


def _stream_download_to_part(
    url: str,
    part_path: Path,
    *,
    config: DownloadConfig,
) -> None:
    """Streams an HTTPS response body into ``part_path``."""
    stream_ctx = (
        config.client.stream("GET", url, follow_redirects=True, timeout=config.timeout)
        if config.client is not None
        else httpx.stream("GET", url, follow_redirects=True, timeout=config.timeout)
    )
    with stream_ctx as response:
        response.raise_for_status()
        with part_path.open("wb") as handle:
            for chunk in response.iter_bytes(chunk_size=DEFAULT_CHUNK_BYTES):
                handle.write(chunk)


def download_verified_file(
    url: str,
    dest: Path,
    expected_sha256: str,
    *,
    config: DownloadConfig | None = None,
    log: structlog.stdlib.BoundLogger | None = None,
) -> Path:
    """Downloads ``url`` to ``dest`` with retries, SHA-256 verification, and atomic rename.

    Reuses an existing cached file at ``dest`` without making network requests
    when its SHA-256 digest already matches ``expected_sha256``.

    Args:
        url: HTTPS download URL.
        dest: Final archive file path.
        expected_sha256: Expected 64-character SHA-256 hex digest.
        config: Optional retry/timeout/client configuration.
        log: Optional structlog logger for diagnostics.

    Returns:
        Verified ``dest`` path.

    Raises:
        RustDistError: If ``url`` is not HTTPS, ``expected_sha256`` is invalid,
            download fails after retries, or SHA-256 verification fails.
    """
    if not url.startswith("https://"):
        message = f"Refusing non-HTTPS download URL: {url}"
        raise RustDistError(message)

    expected = validate_sha256_hex(expected_sha256)
    resolved_cfg = config if config is not None else DownloadConfig()
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.is_file():
        try:
            verify_sha256(dest, expected)
            if log is not None:
                log.info("Using cached verified archive", archive=dest.name)
            return dest
        except RustDistError:
            if log is not None:
                log.warning(
                    "Cached archive failed SHA-256 check; re-downloading",
                    archive=dest.name,
                )
            dest.unlink(missing_ok=True)

    if log is not None:
        log.info("Downloading archive", url=url)

    part_path = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(1, resolved_cfg.max_attempts + 1):
        part_path.unlink(missing_ok=True)
        try:
            _stream_download_to_part(url, part_path, config=resolved_cfg)
            verify_sha256(part_path, expected)
            part_path.replace(dest)
            return dest
        except httpx.HTTPError as exc:
            part_path.unlink(missing_ok=True)
            if attempt < resolved_cfg.max_attempts and _is_retryable_http_error(exc):
                delay = resolved_cfg.backoff_seconds * (2 ** (attempt - 1))
                if log is not None:
                    log.warning(
                        "Transient download error; retrying",
                        url=url,
                        attempt=attempt,
                        max_attempts=resolved_cfg.max_attempts,
                        backoff_seconds=delay,
                        error=str(exc),
                    )
                if delay > 0:
                    resolved_cfg.sleep_fn(delay)
                continue
            message = f"Failed to download {url}: {exc}"
            raise RustDistError(message) from exc
        except Exception:
            part_path.unlink(missing_ok=True)
            raise

    message = f"Failed to download {url} after {resolved_cfg.max_attempts} attempts"
    raise RustDistError(message)


def _validate_tar_member(
    member: tarfile.TarInfo,
    resolved_dest: Path,
    *,
    allow_internal_symlinks: bool,
) -> None:
    """Validates a single tar member against traversal, symlink, hardlink, and device hazards.

    Args:
        member: Archive entry to inspect.
        resolved_dest: Resolved extraction root directory.
        allow_internal_symlinks: Whether relative symlinks confined inside
            ``resolved_dest`` are permitted.

    Raises:
        RustDistError: If ``member`` fails any containment or safety check.
    """
    raw_name = member.name
    posix_path = PurePosixPath(raw_name)
    if (
        not raw_name
        or raw_name.startswith("/")
        or posix_path.is_absolute()
        or ".." in posix_path.parts
    ):
        message = f"Refusing unsafe tar member path traversal: {raw_name!r}"
        raise RustDistError(message)

    target_path = (resolved_dest / raw_name).resolve()
    if not target_path.is_relative_to(resolved_dest):
        message = f"Refusing tar member escaping extraction root: {raw_name!r}"
        raise RustDistError(message)

    if member.isdev() or member.isfifo():
        message = f"Refusing special device or FIFO tar member: {raw_name!r}"
        raise RustDistError(message)

    if member.islnk():
        message = f"Refusing hardlink tar member: {raw_name!r} -> {member.linkname!r}"
        raise RustDistError(message)

    if member.issym():
        if not allow_internal_symlinks:
            message = (
                f"Refusing symlink tar member: {raw_name!r} -> {member.linkname!r}"
            )
            raise RustDistError(message)
        link_target = PurePosixPath(member.linkname)
        if member.linkname.startswith("/") or link_target.is_absolute():
            message = (
                f"Refusing absolute symlink tar member: "
                f"{raw_name!r} -> {member.linkname!r}"
            )
            raise RustDistError(message)
        resolved_link = (target_path.parent / member.linkname).resolve()
        if not resolved_link.is_relative_to(resolved_dest):
            message = (
                f"Refusing escaping symlink tar member: "
                f"{raw_name!r} -> {member.linkname!r}"
            )
            raise RustDistError(message)


def safe_extract_tar(
    archive_path: Path,
    dest_dir: Path,
    *,
    allow_internal_symlinks: bool = False,
) -> Path:
    """Safely extracts a tar archive into ``dest_dir`` after validating every member.

    Enforces fail-closed validation against path traversal (zip-slip), absolute
    paths, special device/FIFO entries, hardlinks, and symlinks before invoking
    ``tarfile.extractall(..., filter="tar")``.

    Args:
        archive_path: Tar archive path (``.tar``, ``.tar.gz``, ``.tar.xz``, etc.).
        dest_dir: Destination directory created if absent.
        allow_internal_symlinks: If ``True``, permits relative symlinks that
            resolve strictly inside ``dest_dir``; defaults to ``False``.

    Returns:
        Resolved ``dest_dir`` path.

    Raises:
        RustDistError: If the archive is unreadable, corrupt, or contains unsafe entries.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    resolved_dest = dest_dir.resolve()
    try:
        with tarfile.open(archive_path, mode="r:*") as tar:
            members = tar.getmembers()
            for member in members:
                _validate_tar_member(
                    member,
                    resolved_dest,
                    allow_internal_symlinks=allow_internal_symlinks,
                )
            tar.extractall(resolved_dest, members=members, filter="tar")
    except RustDistError:
        raise
    except (OSError, tarfile.TarError) as exc:
        message = f"Failed to extract {archive_path}: {exc}"
        raise RustDistError(message) from exc
    return resolved_dest


def install_rust_tarball(
    archive_path: Path,
    prefix_dir: Path,
    *,
    exclude_docs: bool = False,
    components: Sequence[str] | None = None,
    tmp_prefix: str = "rust-dist-extract-",
) -> None:
    """Extracts a verified official Rust tarball and overlays it into ``prefix_dir``.

    Args:
        archive_path: Verified Rust installer archive (e.g. ``.tar.xz`` or ``.tar.gz``).
        prefix_dir: Target toolchain installation prefix.
        exclude_docs: When ``True`` (and ``components`` is ``None``), omits
            ``rust-docs*`` entries from the archive's ``components`` manifest.
        components: Optional explicit sequence of component names to pass via
            ``--components=...``.
        tmp_prefix: Prefix for the temporary extraction directory.

    Raises:
        RustDistError: If extraction fails, ``install.sh`` is missing, or
            ``install.sh`` exits with non-zero status.
    """
    with tempfile.TemporaryDirectory(prefix=tmp_prefix) as tmp_name:
        tmp_dir = Path(tmp_name)
        safe_extract_tar(archive_path, tmp_dir)

        installers = sorted(tmp_dir.glob("*/install.sh"))
        if not installers:
            message = f"No install.sh found inside {archive_path}"
            raise RustDistError(message)

        installer = installers[0]
        cmd = ["sh", str(installer), f"--prefix={prefix_dir}", "--disable-ldconfig"]
        selected_components: list[str] | None = None
        if components is not None:
            selected_components = [comp.strip() for comp in components if comp.strip()]
        elif exclude_docs:
            components_file = installer.parent / "components"
            if components_file.is_file():
                selected_components = [
                    line.strip()
                    for line in components_file.read_text(encoding="utf-8").splitlines()
                    if line.strip() and not line.strip().startswith("rust-docs")
                ]
        if selected_components:
            cmd.append(f"--components={','.join(selected_components)}")

        try:
            subprocess.run(cmd, cwd=installer.parent, check=True, text=True)
        except (OSError, subprocess.CalledProcessError) as exc:
            message = f"Rust tarball install.sh failed ({archive_path.name}): {exc}"
            raise RustDistError(message) from exc


def channel_manifest_url(channel: str, *, dist_date: str | None = None) -> str:
    """Constructs the official HTTPS URL for a ``channel-rust-<channel>.toml`` manifest.

    Args:
        channel: Release version or channel name (e.g. ``"1.101.0"``, ``"nightly"``).
        dist_date: Optional archive date directory (e.g. ``"2026-12-24"``).

    Returns:
        Official ``https://static.rust-lang.org/dist/...`` manifest URL.

    Raises:
        RustDistError: If ``channel`` or ``dist_date`` is empty or contains ``"/"``.
    """
    clean_channel = channel.strip()
    if not clean_channel or "/" in clean_channel or ".." in clean_channel:
        message = f"Invalid Rust channel identifier: {channel!r}"
        raise RustDistError(message)
    if dist_date is None:
        return f"{RUST_DIST_ROOT_URL}/channel-rust-{clean_channel}.toml"
    clean_date = dist_date.strip()
    if not clean_date or "/" in clean_date or ".." in clean_date:
        message = f"Invalid Rust dist date: {dist_date!r}"
        raise RustDistError(message)
    return f"{RUST_DIST_ROOT_URL}/{clean_date}/channel-rust-{clean_channel}.toml"


def _parse_component_targets(
    component_name: str,
    pkg_table: Mapping[str, object],
    *,
    prefer_xz: bool,
) -> TargetArtifactMap:
    """Extracts available target artifacts from a single ``[pkg.<name>]`` table.

    Args:
        component_name: Canonical component name from the manifest table key.
        pkg_table: Raw parsed ``[pkg.<name>]`` TOML table.
        prefer_xz: When ``True``, prefers ``xz_url`` / ``xz_hash`` over ``url`` / ``hash``.

    Returns:
        Frozen mapping of Rust target triple to validated :class:`ComponentArtifact`.

    Raises:
        RustDistError: If an available target entry uses a non-HTTPS URL.
    """
    version = str(pkg_table.get("version", ""))
    raw_targets = pkg_table.get("target")
    if not isinstance(raw_targets, dict):
        return frozendict()

    artifacts: dict[str, ComponentArtifact] = {}
    for target_key, raw_entry in cast("dict[object, object]", raw_targets).items():
        if not isinstance(target_key, str) or not isinstance(raw_entry, dict):
            continue
        entry = cast("dict[str, object]", raw_entry)
        if not entry.get("available"):
            continue

        if prefer_xz and entry.get("xz_url") and entry.get("xz_hash"):
            url = str(entry["xz_url"])
            sha256 = validate_sha256_hex(str(entry["xz_hash"]))
        elif entry.get("url") and entry.get("hash"):
            url = str(entry["url"])
            sha256 = validate_sha256_hex(str(entry["hash"]))
        else:
            continue

        if not url.startswith("https://"):
            message = (
                f"Refusing non-HTTPS manifest URL for {component_name} "
                f"({target_key}): {url!r}"
            )
            raise RustDistError(message)

        artifacts[target_key] = ComponentArtifact(
            component=component_name,
            target=target_key,
            version=version,
            url=url,
            sha256=sha256,
        )
    return frozendict[str, ComponentArtifact]() | artifacts


def parse_channel_manifest(
    toml_text: str,
    *,
    prefer_xz: bool = True,
) -> RustChannelManifest:
    """Parses a Rust ``channel-rust-<version>.toml`` manifest document.

    Args:
        toml_text: Raw UTF-8 TOML text of the channel manifest.
        prefer_xz: When ``True`` (default), prefers ``xz_url`` / ``xz_hash``
            over ``url`` / ``hash`` when both are present.

    Returns:
        Immutable :class:`RustChannelManifest` containing validated HTTPS URLs
        and SHA-256 digests for all available components and targets.

    Raises:
        RustDistError: If TOML parsing fails or required fields are missing/invalid.
    """
    try:
        raw = cast("dict[str, object]", tomllib.loads(toml_text))
    except tomllib.TOMLDecodeError as exc:
        message = f"Invalid Rust channel manifest TOML: {exc}"
        raise RustDistError(message) from exc

    date = raw.get("date")
    manifest_version = raw.get("manifest-version")
    raw_pkgs = raw.get("pkg")
    if (
        not isinstance(date, str)
        or not date.strip()
        or not isinstance(manifest_version, str)
        or not isinstance(raw_pkgs, dict)
    ):
        message = "Rust channel manifest missing required 'date', 'manifest-version', or '[pkg]' table"
        raise RustDistError(message)

    packages: dict[str, TargetArtifactMap] = {}
    for pkg_name, raw_pkg in cast("dict[object, object]", raw_pkgs).items():
        if not isinstance(pkg_name, str) or not isinstance(raw_pkg, dict):
            continue
        packages[pkg_name] = _parse_component_targets(
            pkg_name,
            cast("dict[str, object]", raw_pkg),
            prefer_xz=prefer_xz,
        )

    renames: dict[str, str] = {}
    raw_renames = raw.get("renames")
    if isinstance(raw_renames, dict):
        for alias, raw_target in cast("dict[object, object]", raw_renames).items():
            if not isinstance(alias, str) or not isinstance(raw_target, dict):
                continue
            target_to = cast("dict[str, object]", raw_target).get("to")
            if isinstance(target_to, str) and target_to:
                renames[alias] = target_to

    return RustChannelManifest(
        date=date.strip(),
        manifest_version=manifest_version.strip(),
        packages=frozendict[str, TargetArtifactMap]() | packages,
        renames=frozendict[str, str]() | renames,
    )


def fetch_channel_manifest(
    channel: str,
    *,
    dist_date: str | None = None,
    expected_sha256: str | None = None,
    prefer_xz: bool = True,
    config: DownloadConfig | None = None,
) -> RustChannelManifest:
    """Downloads, optionally SHA-256 verifies, and parses a Rust channel manifest.

    Args:
        channel: Release version or channel name (e.g. ``"1.101.0"``, ``"nightly"``).
        dist_date: Optional archive date directory (e.g. ``"2026-12-24"``).
        expected_sha256: Optional expected SHA-256 hex digest for the manifest bytes.
        prefer_xz: Whether to prefer ``.tar.xz`` entries over ``.tar.gz``.
        config: Optional timeout/client configuration.

    Returns:
        Parsed :class:`RustChannelManifest`.

    Raises:
        RustDistError: If download, optional SHA-256 check, or manifest parsing fails.
    """
    url = channel_manifest_url(channel, dist_date=dist_date)
    resolved_cfg = config if config is not None else DownloadConfig()
    try:
        response = (
            resolved_cfg.client.get(
                url,
                follow_redirects=True,
                timeout=resolved_cfg.timeout,
            )
            if resolved_cfg.client is not None
            else httpx.get(url, follow_redirects=True, timeout=resolved_cfg.timeout)
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        message = f"Failed to fetch channel manifest {url}: {exc}"
        raise RustDistError(message) from exc

    raw_bytes = response.content
    if expected_sha256 is not None:
        expected = validate_sha256_hex(expected_sha256)
        actual = hashlib.sha256(raw_bytes).hexdigest()
        if not hmac.compare_digest(actual, expected):
            message = f"SHA-256 mismatch for {url}: expected {expected}, got {actual}"
            raise RustDistError(message)

    return parse_channel_manifest(
        raw_bytes.decode("utf-8"),
        prefer_xz=prefer_xz,
    )
