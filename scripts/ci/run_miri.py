# /// script
# requires-python = ">=3.15"
# dependencies = [
#     "cyclopts>=5.10.0",
#     "httpx>=0.28.1",
#     "structlog>=26.1.0",
# ]
# ///
"""Idempotent Rust nightly Miri bootstrapper and ``systems`` crate verifier.

Downloads and SHA-256-verifies pinned official Rust nightly components
(``rustc-nightly``, ``cargo-nightly``, ``rust-std-nightly``, ``rust-src-nightly``,
and ``miri-nightly`` for ``2026-12-01``) into ``build/miri/downloads`` and
``build/miri/toolchain``, builds the cached Miri standard-library sysroot under
``MIRI_SYSROOT=build/miri/sysroot``, isolates Cargo's ephemeral Miri build
artifacts into ``build/miri-target``, and executes ``cargo miri test`` on the
``systems`` crate with strict pointer provenance and symbolic alignment checks.
"""

import hashlib
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, cast

import cyclopts
import structlog
from cyclopts import Parameter
lazy import httpx


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


def _build_logger() -> structlog.stdlib.BoundLogger:
    """Builds an isolated stdlib-backed structlog logger for Miri runs.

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
    """Configures structured stderr logging for Miri bootstrap and test execution."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        stream=sys.stderr,
    )
    logging.getLogger(__name__).setLevel(level)


logger: Final[structlog.stdlib.BoundLogger] = _build_logger()

DEFAULT_MIRI_DIR: Final[Path] = Path("build/miri")
DEFAULT_MIRI_TARGET_DIR: Final[Path] = Path("build/miri-target")
DEFAULT_MANIFEST_PATH: Final[Path] = Path("Cargo.toml")
DEFAULT_PACKAGE: Final[str] = "systems"
DEFAULT_MIRIFLAGS: Final[str] = (
    "-Zmiri-strict-provenance -Zmiri-symbolic-alignment-check"
)

NIGHTLY_DIST_DATE: Final[str] = "2026-12-01"
RUST_DIST_BASE_URL: Final[str] = (
    f"https://static.rust-lang.org/dist/{NIGHTLY_DIST_DATE}"
)
RUST_SRC_FILENAME: Final[str] = "rust-src-nightly.tar.xz"
RUST_SRC_SHA256: Final[str] = (
    "9655d013e860d748aeb61a251ed85a564588fb35f5cffaadafc9572db7e4db66"
)
STAMP_SCHEMA_VERSION: Final[int] = 1


@dataclass(frozen=True, slots=True)
class NightlyTarballSpec:
    """Pinned official Rust nightly component tarballs and SHA-256 digests.

    Attributes:
        triple: Rust host target triple (e.g. ``x86_64-unknown-linux-gnu``).
        rustc_sha256: Expected SHA-256 digest of ``rustc-nightly-<triple>.tar.xz``.
        cargo_sha256: Expected SHA-256 digest of ``cargo-nightly-<triple>.tar.xz``.
        rust_std_sha256: Expected SHA-256 digest of ``rust-std-nightly-<triple>.tar.xz``.
        miri_sha256: Expected SHA-256 digest of ``miri-nightly-<triple>.tar.xz``.
    """

    triple: str
    rustc_sha256: str
    cargo_sha256: str
    rust_std_sha256: str
    miri_sha256: str

    def component_archives(self) -> tuple[tuple[str, str, str], ...]:
        """Returns ``(filename, url, sha256)`` tuples for all 5 nightly components.

        Returns:
            Ordered archive specifications required to install Miri.
        """
        entries = (
            (f"rustc-nightly-{self.triple}.tar.xz", self.rustc_sha256),
            (f"cargo-nightly-{self.triple}.tar.xz", self.cargo_sha256),
            (f"rust-std-nightly-{self.triple}.tar.xz", self.rust_std_sha256),
            (RUST_SRC_FILENAME, RUST_SRC_SHA256),
            (f"miri-nightly-{self.triple}.tar.xz", self.miri_sha256),
        )
        return tuple(
            (filename, f"{RUST_DIST_BASE_URL}/{filename}", sha256)
            for filename, sha256 in entries
        )


NIGHTLY_SPECS: Final[frozendict[str, NightlyTarballSpec]] = frozendict[
    str, NightlyTarballSpec
]() | {
    "x86_64-unknown-linux-gnu": NightlyTarballSpec(
        triple="x86_64-unknown-linux-gnu",
        rustc_sha256="c64b6c275bb46104f5c1318f025f11ae2ff5a945240c2be4cb9accb1f71395fc",
        cargo_sha256="178b54e8db594e818c0ebffae7789cfbea7a49bb5ef9f14b71311d7c27babd6e",
        rust_std_sha256="c399da246f0ca2adfab39a285b4655dcf2701ecb67962ef406cf464966d2911b",
        miri_sha256="6f0363730daff902a313caa27df554de9ad5474b1e85d3b2ce7baf3ce7f88470",
    ),
    "aarch64-unknown-linux-gnu": NightlyTarballSpec(
        triple="aarch64-unknown-linux-gnu",
        rustc_sha256="f2f1e647de133aa2af165045bf079b40b98b92255f98937bc4c808c72251b4e8",
        cargo_sha256="2e938d426b8898deee36a9611778be2c027e05a279f5199d1f9f1745dc819eb1",
        rust_std_sha256="f9468645868b8f5da4b61de754ce9fe8ce2dcff5f160b75aceec119eb89f4900",
        miri_sha256="d8e4773d29adc8dfe945321f8a758d0da43e01ea22bf6bdffe3319b17b9e193b",
    ),
    "aarch64-apple-darwin": NightlyTarballSpec(
        triple="aarch64-apple-darwin",
        rustc_sha256="35ec304e16249206a5f6119e986d566ac59a808971430604408f2a83d15774f5",
        cargo_sha256="b886c1f325448ba318a2bdecad4a7341b325560fd98f6102ac499d1b6489bbaa",
        rust_std_sha256="f352cdb675c2ecc436c6afd9d11fbd1c0de6e792c8d6613840fb79ec9fae3abe",
        miri_sha256="e58f750604e760affb3efb6d32db5614e66c36abf4399ca559a417df66c04a74",
    ),
}


class MiriBootstrapError(RuntimeError):
    """Raised when Miri nightly bootstrapping, sysroot setup, or test execution fails."""


@dataclass(frozen=True, slots=True)
class MiriLayout:
    """Resolved cacheable toolchain/sysroot paths and ephemeral Cargo target directory.

    Attributes:
        root: Cacheable Miri directory (default ``build/miri``).
        target_dir: Ephemeral Cargo build directory outside ``root`` and ``build/cargo``.
    """

    root: Path
    target_dir: Path

    def __post_init__(self) -> None:
        """Validates that ``target_dir`` stays isolated from ``root`` and ``build/cargo``.

        Raises:
            MiriBootstrapError: If ``target_dir`` nests inside ``root`` or aliases ``build/cargo``.
        """
        resolved_root = self.root.resolve()
        resolved_target = self.target_dir.resolve()
        if resolved_target == resolved_root or resolved_target.is_relative_to(
            resolved_root
        ):
            message = (
                f"Miri target_dir ({resolved_target}) must live outside cacheable "
                f"miri_dir ({resolved_root})"
            )
            raise MiriBootstrapError(message)
        if resolved_target.parts[-2:] == ("build", "cargo"):
            message = (
                f"Miri target_dir ({resolved_target}) must not alias workspace "
                "build/cargo"
            )
            raise MiriBootstrapError(message)

    @property
    def downloads_dir(self) -> Path:
        """Directory storing SHA-256-verified nightly tarballs."""
        return self.root / "downloads"

    @property
    def toolchain_dir(self) -> Path:
        """Directory holding the installed nightly toolchain and Miri binaries."""
        return self.root / "toolchain"

    @property
    def sysroot_dir(self) -> Path:
        """Directory holding ``MIRI_SYSROOT`` compiled by ``cargo miri setup``."""
        return self.root / "sysroot"

    @property
    def stamps_dir(self) -> Path:
        """Directory holding warm-check stamp files."""
        return self.root / "stamps"

    @property
    def rust_src_library_dir(self) -> Path:
        """Nightly standard-library source path inside ``toolchain_dir``."""
        return self.toolchain_dir / "lib" / "rustlib" / "src" / "rust" / "library"


def detect_host_triple(system: str | None = None, machine: str | None = None) -> str:
    """Detects the Rust host triple for the current or provided OS and architecture.

    Args:
        system: Optional OS name (defaults to ``platform.system()``).
        machine: Optional CPU architecture (defaults to ``platform.machine()``).

    Returns:
        Matching Rust host triple supported by CI.

    Raises:
        MiriBootstrapError: If the OS/architecture pair is unsupported.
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
        f"Unsupported host platform for Miri bootstrap: "
        f"system={os_name!r}, machine={arch!r}"
    )
    raise MiriBootstrapError(message)


def sha256_file(path: Path) -> str:
    """Computes the lowercase SHA-256 hex digest of a file.

    Args:
        path: File to hash.

    Returns:
        64-character lowercase SHA-256 hex digest.
    """
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sha256(path: Path, expected_sha256: str) -> None:
    """Verifies a file against an expected SHA-256 digest.

    Args:
        path: File to check.
        expected_sha256: Expected lowercase SHA-256 hex digest.

    Raises:
        MiriBootstrapError: If the file does not exist or its digest mismatches.
    """
    if not path.is_file():
        message = f"Expected downloaded archive does not exist: {path}"
        raise MiriBootstrapError(message)
    actual = sha256_file(path)
    if actual != expected_sha256.lower():
        message = (
            f"SHA-256 mismatch for {path.name}: "
            f"expected {expected_sha256}, got {actual}"
        )
        raise MiriBootstrapError(message)


def read_stamp(stamp_path: Path) -> dict[str, object] | None:
    """Reads a JSON stamp file if present and valid.

    Args:
        stamp_path: Path to the stamp file.

    Returns:
        Parsed JSON dictionary, or ``None`` if missing or malformed.
    """
    if not stamp_path.is_file():
        return None
    try:
        data = json.loads(stamp_path.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return None
    return cast("dict[str, object]", data) if isinstance(data, dict) else None


def write_stamp(stamp_path: Path, payload: dict[str, object]) -> None:
    """Atomically writes a JSON stamp file.

    Args:
        stamp_path: Target stamp path.
        payload: JSON-serializable metadata dictionary.
    """
    stamp_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = stamp_path.with_suffix(".tmp")
    tmp_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    tmp_path.replace(stamp_path)


def _run(
    cmd: Sequence[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> None:
    """Runs a subprocess and converts failures into ``MiriBootstrapError``.

    Args:
        cmd: Argument vector to execute.
        cwd: Optional working directory.
        env: Optional full environment mapping.

    Raises:
        MiriBootstrapError: If the command exits non-zero or cannot be launched.
    """
    logger.debug("Running command", command=" ".join(cmd), cwd=str(cwd))
    try:
        subprocess.run(list(cmd), cwd=cwd, env=env, check=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        message = f"Command failed ({cmd[0]}): {exc}"
        raise MiriBootstrapError(message) from exc


def _stream_download_to_part(url: str, part_path: Path) -> None:
    """Streams an archive from ``url`` into ``part_path`` over HTTPS."""
    with httpx.stream("GET", url, follow_redirects=True, timeout=120.0) as response:
        response.raise_for_status()
        with part_path.open("wb") as handle:
            for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                handle.write(chunk)


def download_verified_file(url: str, dest: Path, expected_sha256: str) -> Path:
    """Downloads ``url`` to ``dest`` and verifies its SHA-256 digest.

    Reuses an existing file at ``dest`` when its SHA-256 already matches.

    Args:
        url: HTTPS URL to fetch.
        dest: Target archive path.
        expected_sha256: Expected SHA-256 hex digest.

    Returns:
        Verified ``dest`` path.

    Raises:
        MiriBootstrapError: If the URL is non-HTTPS, HTTP fails, or SHA-256 mismatches.
    """
    if not url.startswith("https://"):
        message = f"Refusing non-HTTPS download URL: {url}"
        raise MiriBootstrapError(message)

    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file():
        try:
            verify_sha256(dest, expected_sha256)
            logger.info("Using cached verified archive", archive=dest.name)
            return dest
        except MiriBootstrapError:
            logger.warning(
                "Cached archive failed SHA-256 check; re-downloading",
                archive=dest.name,
            )
            dest.unlink(missing_ok=True)

    logger.info("Downloading archive", url=url)
    part_path = dest.with_suffix(dest.suffix + ".part")
    part_path.unlink(missing_ok=True)
    try:
        _stream_download_to_part(url, part_path)
        verify_sha256(part_path, expected_sha256)
        part_path.replace(dest)
    except httpx.HTTPError as exc:
        part_path.unlink(missing_ok=True)
        message = f"Failed to download {url}: {exc}"
        raise MiriBootstrapError(message) from exc
    except Exception:
        part_path.unlink(missing_ok=True)
        raise

    return dest


def _install_rust_tarball(archive_path: Path, toolchain_dir: Path) -> None:
    """Extracts an official Rust installer archive and installs it into ``toolchain_dir``.

    Args:
        archive_path: Verified ``.tar.xz`` archive path.
        toolchain_dir: Target nightly toolchain prefix.

    Raises:
        MiriBootstrapError: If extraction or ``install.sh`` execution fails.
    """
    with tempfile.TemporaryDirectory(prefix="miri-rust-extract-") as tmp_name:
        tmp_dir = Path(tmp_name)
        try:
            with tarfile.open(archive_path, mode="r:xz") as tar:
                tar.extractall(tmp_dir, filter="tar")
        except (OSError, tarfile.TarError) as exc:
            message = f"Failed to extract {archive_path}: {exc}"
            raise MiriBootstrapError(message) from exc

        installers = sorted(tmp_dir.glob("*/install.sh"))
        if not installers:
            message = f"No install.sh found inside {archive_path}"
            raise MiriBootstrapError(message)

        installer = installers[0]
        cmd = [
            "sh",
            str(installer),
            f"--prefix={toolchain_dir}",
            "--disable-ldconfig",
        ]
        _run(cmd, cwd=installer.parent)


def _has_miri_toolchain(layout: MiriLayout) -> bool:
    """Returns whether all required nightly binaries and ``rust-src`` exist.

    Args:
        layout: Miri directory layout.

    Returns:
        ``True`` if ``rustc``, ``cargo``, ``miri``, ``cargo-miri``, and ``rust-src`` exist.
    """
    bin_dir = layout.toolchain_dir / "bin"
    required_bins = ("rustc", "cargo", "miri", "cargo-miri")
    if not all((bin_dir / name).is_file() for name in required_bins):
        return False
    return (layout.rust_src_library_dir / "Cargo.toml").is_file()


def _toolchain_stamp_payload(spec: NightlyTarballSpec) -> dict[str, object]:
    """Builds the deterministic stamp dictionary for ``toolchain.stamp``.

    Args:
        spec: Host nightly tarball specification.

    Returns:
        JSON-serializable stamp payload.
    """
    return {
        "cargo_sha256": spec.cargo_sha256,
        "miri_sha256": spec.miri_sha256,
        "nightly_date": NIGHTLY_DIST_DATE,
        "rust_src_sha256": RUST_SRC_SHA256,
        "rust_std_sha256": spec.rust_std_sha256,
        "rustc_sha256": spec.rustc_sha256,
        "schema": STAMP_SCHEMA_VERSION,
        "triple": spec.triple,
    }


def ensure_miri_toolchain(layout: MiriLayout, spec: NightlyTarballSpec) -> None:
    """Downloads, verifies, and installs the pinned Rust nightly + Miri toolchain.

    Args:
        layout: Miri directory layout.
        spec: Pinned nightly tarball specification for the host triple.

    Raises:
        MiriBootstrapError: If downloading, verification, or installation fails.
    """
    stamp_path = layout.stamps_dir / "toolchain.stamp"
    expected_stamp = _toolchain_stamp_payload(spec)
    if read_stamp(stamp_path) == expected_stamp and _has_miri_toolchain(layout):
        logger.info("Using cached Miri nightly toolchain", date=NIGHTLY_DIST_DATE)
        return

    archives = [
        download_verified_file(url, layout.downloads_dir / filename, sha256)
        for filename, url, sha256 in spec.component_archives()
    ]

    if layout.toolchain_dir.exists():
        shutil.rmtree(layout.toolchain_dir)
    layout.toolchain_dir.mkdir(parents=True, exist_ok=True)

    for archive in archives:
        _install_rust_tarball(archive, layout.toolchain_dir)

    if not _has_miri_toolchain(layout):
        message = (
            f"Nightly Miri toolchain installation under {layout.toolchain_dir} "
            "is missing rustc, cargo, miri, cargo-miri, or rust-src"
        )
        raise MiriBootstrapError(message)

    write_stamp(stamp_path, expected_stamp)


def build_miri_env(
    layout: MiriLayout,
    triple: str,
    *,
    miriflags: str = DEFAULT_MIRIFLAGS,
    base_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Constructs the hermetic environment mapping for ``cargo miri``.

    Explicitly overrides ``RUST_SRC_PATH``, ``MIRI_LIB_SRC``, ``MIRI_SYSROOT``, and
    ``CARGO_TARGET_DIR`` while stripping ``RUSTC_BOOTSTRAP`` and ``RUSTUP_TOOLCHAIN``
    so host toolchains and Pixi's stable Rust environment variables never leak in.

    Args:
        layout: Resolved Miri directory layout.
        triple: Host target triple.
        miriflags: Flags passed through ``MIRIFLAGS``.
        base_env: Optional base environment mapping (defaults to ``os.environ``).

    Returns:
        Complete environment dictionary for ``cargo miri`` subprocess calls.
    """
    env = dict(base_env if base_env is not None else os.environ)
    for scrubbed in (
        "RUSTC_BOOTSTRAP",
        "RUSTUP_TOOLCHAIN",
        "RUSTC_WRAPPER",
        "RUSTFLAGS",
        "CARGO_ENCODED_RUSTFLAGS",
    ):
        env.pop(scrubbed, None)

    bin_dir = layout.toolchain_dir / "bin"
    existing_path = env.get("PATH", "")
    env["PATH"] = (
        f"{bin_dir}{os.pathsep}{existing_path}" if existing_path else str(bin_dir)
    )
    env["CARGO"] = str(bin_dir / "cargo")
    env["RUSTC"] = str(bin_dir / "rustc")
    env["MIRI"] = str(bin_dir / "miri")
    env["MIRI_SYSROOT"] = str(layout.sysroot_dir)
    env["RUST_SRC_PATH"] = str(layout.rust_src_library_dir)
    env["MIRI_LIB_SRC"] = str(layout.rust_src_library_dir)
    env["CARGO_TARGET_DIR"] = str(layout.target_dir)
    env["MIRIFLAGS"] = miriflags

    lib_env_key = (
        "DYLD_LIBRARY_PATH" if triple.endswith("apple-darwin") else "LD_LIBRARY_PATH"
    )
    lib_dirs = os.pathsep.join((
        str(layout.toolchain_dir / "lib"),
        str(layout.toolchain_dir / "lib" / "rustlib" / triple / "lib"),
    ))
    existing_libs = env.get(lib_env_key, "")
    env[lib_env_key] = (
        f"{lib_dirs}{os.pathsep}{existing_libs}" if existing_libs else lib_dirs
    )
    return env


def _has_miri_sysroot(sysroot_dir: Path, triple: str) -> bool:
    """Returns whether ``MIRI_SYSROOT`` contains compiled standard-library artifacts.

    Args:
        sysroot_dir: Miri sysroot directory.
        triple: Host target triple.

    Returns:
        ``True`` if ``libstd`` and ``libcore`` artifacts exist in ``MIRI_SYSROOT``.
    """
    target_lib_dir = sysroot_dir / "lib" / "rustlib" / triple / "lib"
    if not target_lib_dir.is_dir():
        return False
    return bool(list(target_lib_dir.glob("libstd*"))) and bool(
        list(target_lib_dir.glob("libcore*"))
    )


def ensure_miri_sysroot(
    layout: MiriLayout,
    spec: NightlyTarballSpec,
    *,
    env: dict[str, str],
) -> None:
    """Builds and caches ``MIRI_SYSROOT`` via ``cargo miri setup`` if needed.

    Args:
        layout: Miri directory layout.
        spec: Host nightly tarball specification.
        env: Hermetic Miri environment dictionary.

    Raises:
        MiriBootstrapError: If ``cargo miri setup`` fails or produces no sysroot.
    """
    stamp_path = layout.stamps_dir / "sysroot.stamp"
    expected_stamp = _toolchain_stamp_payload(spec)
    if read_stamp(stamp_path) == expected_stamp and _has_miri_sysroot(
        layout.sysroot_dir, spec.triple
    ):
        logger.info("Using cached MIRI_SYSROOT", sysroot=str(layout.sysroot_dir))
        return

    if layout.sysroot_dir.exists():
        shutil.rmtree(layout.sysroot_dir)
    layout.sysroot_dir.mkdir(parents=True, exist_ok=True)
    layout.target_dir.mkdir(parents=True, exist_ok=True)

    logger.info(
        "Building MIRI_SYSROOT via cargo miri setup", sysroot=str(layout.sysroot_dir)
    )
    cargo_bin = layout.toolchain_dir / "bin" / "cargo"
    _run([str(cargo_bin), "miri", "setup"], env=env)

    if not _has_miri_sysroot(layout.sysroot_dir, spec.triple):
        message = (
            f"cargo miri setup completed but libstd/libcore are missing under "
            f"{layout.sysroot_dir}"
        )
        raise MiriBootstrapError(message)

    write_stamp(stamp_path, expected_stamp)


@Parameter(name="*")
@dataclass(frozen=True, slots=True, kw_only=True)
class MiriOptions:
    """Parsed CLI options for the hermetic Miri runner."""

    miri_dir: Annotated[
        Path,
        Parameter(
            help="Cacheable directory for Miri downloads, toolchain, and sysroot.",
        ),
    ] = DEFAULT_MIRI_DIR
    target_dir: Annotated[
        Path,
        Parameter(
            help="Ephemeral Cargo target directory outside build/miri and build/cargo.",
        ),
    ] = DEFAULT_MIRI_TARGET_DIR
    manifest_path: Annotated[
        Path,
        Parameter(
            help="Workspace Cargo.toml manifest path.",
        ),
    ] = DEFAULT_MANIFEST_PATH
    package: Annotated[
        str,
        Parameter(
            help="Cargo package to verify under Miri (default: systems).",
        ),
    ] = DEFAULT_PACKAGE
    miriflags: Annotated[
        str,
        Parameter(
            help="MIRIFLAGS value passed to cargo miri test.",
        ),
    ] = DEFAULT_MIRIFLAGS
    setup_only: Annotated[
        bool,
        Parameter(
            negative="",
            help="Bootstrap toolchain and MIRI_SYSROOT without running tests.",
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


def execute_miri(options: MiriOptions) -> None:
    """Bootstraps nightly Miri + sysroot and runs ``cargo miri test``.

    Args:
        options: Validated Miri CLI options.

    Raises:
        MiriBootstrapError: If toolchain setup, sysroot setup, or ``cargo miri test`` fails.
    """
    triple = detect_host_triple()
    spec = NIGHTLY_SPECS[triple]
    layout = MiriLayout(
        root=options.miri_dir.resolve(),
        target_dir=options.target_dir.resolve(),
    )
    manifest = options.manifest_path.resolve()
    if not manifest.is_file():
        message = f"Cargo manifest does not exist: {manifest}"
        raise MiriBootstrapError(message)

    ensure_miri_toolchain(layout, spec)
    env = build_miri_env(layout, triple, miriflags=options.miriflags)
    ensure_miri_sysroot(layout, spec, env=env)

    if options.setup_only:
        return

    layout.target_dir.mkdir(parents=True, exist_ok=True)
    cargo_bin = layout.toolchain_dir / "bin" / "cargo"
    cmd = [
        str(cargo_bin),
        "miri",
        "test",
        "--manifest-path",
        str(manifest),
        "-p",
        options.package,
    ]
    logger.info(
        "Running cargo miri test",
        package=options.package,
        miriflags=options.miriflags,
        target_dir=str(layout.target_dir),
    )
    _run(cmd, cwd=manifest.parent, env=env)


def parse_args(argv: Sequence[str] | None = None) -> MiriOptions:
    """Parses CLI arguments for the Miri runner.

    Args:
        argv: Optional CLI argument sequence (defaults to ``sys.argv[1:]``).

    Returns:
        Validated ``MiriOptions`` instance.

    Raises:
        SystemExit: If ``--help`` is requested or CLI validation fails.
    """
    app = cyclopts.App(
        name="run_miri",
        help=__doc__,
        help_on_error=True,
        version_flags=[],
    )

    @app.default
    def _capture(options: MiriOptions | None = None) -> MiriOptions:
        return options if options is not None else MiriOptions()

    tokens = list(argv) if argv is not None else sys.argv[1:]
    command, bound, _ = app.parse_args(tokens, exit_on_error=True)
    if command is not _capture:
        command(*bound.args, **bound.kwargs)
        raise SystemExit(0)
    return _capture(*bound.args, **bound.kwargs)


def _run_cli(options: MiriOptions | None = None) -> int:
    """Executes Miri verification and converts ``MiriBootstrapError`` into exit codes.

    Args:
        options: Parsed CLI options.

    Returns:
        ``0`` on success, ``1`` on bootstrap or Miri failure.
    """
    resolved = options if options is not None else MiriOptions()
    _configure_logging(verbose=resolved.verbose)

    start = time.monotonic()
    try:
        execute_miri(resolved)
    except MiriBootstrapError as exc:
        logger.error("Miri verification failed", error=str(exc))
        return 1

    elapsed = time.monotonic() - start
    logger.info("Miri verification passed", elapsed_seconds=round(elapsed, 3))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for hermetic Miri verification.

    Args:
        argv: Optional CLI arguments (defaults to ``sys.argv[1:]``).

    Returns:
        ``0`` on success, ``1`` on bootstrap or Miri test failure.
    """
    app = cyclopts.App(
        name="run_miri",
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
