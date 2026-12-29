"""Offline unit tests for scripts/lib/rust_dist.py."""

import hashlib
import io
import tarfile
from typing import TYPE_CHECKING

import httpx
import pytest

from scripts.lib import rust_dist


if TYPE_CHECKING:
    from pathlib import Path


def _sha256_bytes(payload: bytes) -> str:
    """Computes lowercase SHA-256 hex digest for an in-memory byte payload.

    Args:
        payload: Raw bytes to hash.

    Returns:
        64-character lowercase SHA-256 hex digest.
    """
    return hashlib.sha256(payload).hexdigest()


def _write_tar_members(
    dest: Path,
    members: list[tuple[tarfile.TarInfo, bytes | None]],
) -> None:
    """Writes explicit ``TarInfo`` members into a ``.tar.xz`` archive.

    Args:
        dest: Output archive path.
        members: Ordered ``(info, payload_or_none)`` pairs.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(dest, mode="w:xz") as tar:
        for info, data in members:
            if data is not None:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            else:
                tar.addfile(info)


def _file_member(
    name: str, payload: bytes, mode: int = 0o644
) -> tuple[tarfile.TarInfo, bytes]:
    """Constructs a regular-file ``TarInfo`` and payload pair.

    Args:
        name: Member path inside the tar archive.
        payload: Raw file contents.
        mode: POSIX permission bits.

    Returns:
        Tuple of ``(TarInfo, payload)``.
    """
    info = tarfile.TarInfo(name=name)
    info.mode = mode
    return info, payload


# ===========================================================================
# Host Triple Detection & SHA-256 Verification
# ===========================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("Linux", "x86_64", "x86_64-unknown-linux-gnu"),
        ("Linux", "amd64", "x86_64-unknown-linux-gnu"),
        ("Linux", "aarch64", "aarch64-unknown-linux-gnu"),
        ("Linux", "arm64", "aarch64-unknown-linux-gnu"),
        ("Darwin", "arm64", "aarch64-apple-darwin"),
        ("Darwin", "aarch64", "aarch64-apple-darwin"),
    ],
)
def test_detect_host_triple_supported(system: str, machine: str, expected: str) -> None:
    """Supported OS/architecture pairs map to pinned Rust target triples."""
    assert rust_dist.detect_host_triple(system=system, machine=machine) == expected


@pytest.mark.unit
@pytest.mark.parametrize(
    ("system", "machine"),
    [
        ("Darwin", "x86_64"),
        ("Linux", "riscv64"),
        ("Windows", "AMD64"),
        ("FreeBSD", "x86_64"),
    ],
)
def test_detect_host_triple_unsupported_raises(system: str, machine: str) -> None:
    """Unsupported OS/architecture pairs fail closed with RustDistError."""
    with pytest.raises(rust_dist.RustDistError, match="Unsupported host platform"):
        rust_dist.detect_host_triple(
            system=system, machine=machine, context="unit test"
        )


@pytest.mark.unit
def test_validate_and_verify_sha256_pass_and_fail_closed(tmp_path: Path) -> None:
    """SHA-256 validation accepts uppercase/lowercase matches and rejects corruption."""
    payload = b"verified-rust-dist-payload"
    digest = _sha256_bytes(payload)
    archive = tmp_path / "rust.tar.xz"
    archive.write_bytes(payload)

    assert rust_dist.sha256_file(archive, chunk_size=8) == digest
    assert rust_dist.validate_sha256_hex(f"  {digest.upper()}  ") == digest
    rust_dist.verify_sha256(archive, digest.upper())

    with pytest.raises(rust_dist.RustDistError, match="SHA-256 mismatch"):
        rust_dist.verify_sha256(archive, "0" * 64)

    with pytest.raises(rust_dist.RustDistError, match="does not exist"):
        rust_dist.verify_sha256(tmp_path / "missing.tar.xz", digest)

    with pytest.raises(rust_dist.RustDistError, match="Invalid SHA-256 digest length"):
        rust_dist.validate_sha256_hex("deadbeef")

    with pytest.raises(rust_dist.RustDistError, match="non-hexadecimal"):
        rust_dist.validate_sha256_hex("z" * 64)


# ===========================================================================
# Stamp Persistence & Validation
# ===========================================================================


@pytest.mark.unit
def test_stamp_read_write_and_validation(tmp_path: Path) -> None:
    """Atomic stamp helpers handle round-trips, validation, and corrupt files."""
    stamp_path = tmp_path / "stamps" / "toolchain.stamp"
    expected: dict[str, object] = {"version": "1.101.0", "schema": 1}

    assert rust_dist.read_stamp(stamp_path) is None
    assert not rust_dist.is_stamp_valid(stamp_path, expected)

    rust_dist.write_stamp(stamp_path, expected)
    assert rust_dist.read_stamp(stamp_path) == expected
    assert rust_dist.is_stamp_valid(stamp_path, expected)
    assert not rust_dist.is_stamp_valid(stamp_path, {"version": "1.102.0", "schema": 1})
    assert not stamp_path.with_suffix(".tmp").exists()

    stamp_path.write_text("{corrupt-json", encoding="utf-8")
    assert rust_dist.read_stamp(stamp_path) is None

    stamp_path.write_text('["list-not-dict"]', encoding="utf-8")
    assert rust_dist.read_stamp(stamp_path) is None


# ===========================================================================
# Retried Atomic Verified Downloads
# ===========================================================================


@pytest.mark.unit
def test_download_config_validation() -> None:
    """DownloadConfig rejects non-positive attempts/timeouts and negative backoff."""
    with pytest.raises(rust_dist.RustDistError, match="max_attempts"):
        rust_dist.DownloadConfig(max_attempts=0)
    with pytest.raises(rust_dist.RustDistError, match="timeout"):
        rust_dist.DownloadConfig(timeout=0.0)
    with pytest.raises(rust_dist.RustDistError, match="backoff_seconds"):
        rust_dist.DownloadConfig(backoff_seconds=-0.5)


@pytest.mark.unit
def test_download_verified_file_reuses_valid_cache_without_network(
    tmp_path: Path,
) -> None:
    """Verified local archives return immediately without issuing HTTP requests."""
    payload = b"cached-verified-archive"
    digest = _sha256_bytes(payload)
    dest = tmp_path / "downloads" / "rust.tar.xz"
    dest.parent.mkdir(parents=True)
    dest.write_bytes(payload)

    def _forbidden_handler(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("HTTP transport must not be called on valid cache hit")

    with httpx.Client(transport=httpx.MockTransport(_forbidden_handler)) as client:
        result = rust_dist.download_verified_file(
            "https://static.rust-lang.org/dist/rust.tar.xz",
            dest,
            digest,
            config=rust_dist.DownloadConfig(client=client),
        )
    assert result == dest


@pytest.mark.unit
def test_download_verified_file_retries_transient_errors_and_writes_atomically(
    tmp_path: Path,
) -> None:
    """Transient 503/network errors retry with exponential backoff and succeed cleanly."""
    payload = b"retried-archive-bytes"
    digest = _sha256_bytes(payload)
    dest = tmp_path / "downloads" / "rustc.tar.xz"
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"corrupt-stale-cache")

    attempts = 0
    sleeps: list[float] = []

    def _flaky_handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectError("transient disconnect", request=request)
        if attempts == 2:
            return httpx.Response(503, request=request)
        return httpx.Response(200, content=payload, request=request)

    with httpx.Client(transport=httpx.MockTransport(_flaky_handler)) as client:
        cfg = rust_dist.DownloadConfig(
            max_attempts=3,
            backoff_seconds=0.25,
            client=client,
            sleep_fn=sleeps.append,
        )
        result = rust_dist.download_verified_file(
            "https://static.rust-lang.org/dist/rustc.tar.xz",
            dest,
            digest,
            config=cfg,
            log=rust_dist.build_stderr_logger(__name__),
        )

    assert result == dest
    assert dest.read_bytes() == payload
    assert not dest.with_suffix(".xz.part").exists()
    assert attempts == 3
    assert sleeps == [0.25, 0.5]


@pytest.mark.unit
def test_download_verified_file_fails_fast_on_404_https_and_digest_mismatch(
    tmp_path: Path,
) -> None:
    """Non-HTTPS URLs, 404 responses, and SHA-256 mismatches fail closed without retries."""
    good_digest = _sha256_bytes(b"expected-bytes")
    dest = tmp_path / "downloads" / "cargo.tar.xz"

    with pytest.raises(rust_dist.RustDistError, match="Refusing non-HTTPS"):
        rust_dist.download_verified_file(
            "http://static.rust-lang.org/dist/cargo.tar.xz",
            dest,
            good_digest,
        )

    calls_404 = 0

    def _handler_404(request: httpx.Request) -> httpx.Response:
        nonlocal calls_404
        calls_404 += 1
        return httpx.Response(404, request=request)

    with (
        httpx.Client(transport=httpx.MockTransport(_handler_404)) as client,
        pytest.raises(rust_dist.RustDistError, match="Failed to download"),
    ):
        rust_dist.download_verified_file(
            "https://static.rust-lang.org/dist/missing.tar.xz",
            dest,
            good_digest,
            config=rust_dist.DownloadConfig(
                max_attempts=3,
                backoff_seconds=0.0,
                client=client,
            ),
        )
    assert calls_404 == 1
    assert not dest.exists()

    def _tampered_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"tampered-bytes", request=request)

    with (
        httpx.Client(transport=httpx.MockTransport(_tampered_handler)) as client,
        pytest.raises(rust_dist.RustDistError, match="SHA-256 mismatch"),
    ):
        rust_dist.download_verified_file(
            "https://static.rust-lang.org/dist/cargo.tar.xz",
            dest,
            good_digest,
            config=rust_dist.DownloadConfig(
                max_attempts=3,
                backoff_seconds=0.0,
                client=client,
            ),
        )
    assert not dest.exists()
    assert not dest.with_suffix(".xz.part").exists()


# ===========================================================================
# Safe Tar Extraction & Rust Tarball Installer
# ===========================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("bad_name", "expected_error"),
    [
        ("../escape.txt", "path traversal"),
        ("pkg/../../escape.txt", "path traversal"),
        ("/etc/passwd", "path traversal"),
    ],
)
def test_safe_extract_tar_rejects_traversal_and_absolute_paths(
    tmp_path: Path, bad_name: str, expected_error: str
) -> None:
    """Tar extraction fails closed on zip-slip traversal and absolute member paths."""
    archive = tmp_path / "traversal.tar.xz"
    _write_tar_members(archive, [_file_member(bad_name, b"evil")])

    out_dir = tmp_path / "out"
    with pytest.raises(rust_dist.RustDistError, match=expected_error):
        rust_dist.safe_extract_tar(archive, out_dir)
    assert not (tmp_path / "escape.txt").exists()


@pytest.mark.unit
def test_safe_extract_tar_rejects_symlinks_hardlinks_and_devices(
    tmp_path: Path,
) -> None:
    """Tar extraction rejects symlinks, hardlinks, FIFOs, and escaping relative symlinks."""
    # 1. Symlink rejected by default.
    sym_info = tarfile.TarInfo(name="pkg/link")
    sym_info.type = tarfile.SYMTYPE
    sym_info.linkname = "target.txt"
    sym_archive = tmp_path / "sym.tar.xz"
    _write_tar_members(
        sym_archive,
        [_file_member("pkg/target.txt", b"ok"), (sym_info, None)],
    )
    with pytest.raises(rust_dist.RustDistError, match="Refusing symlink"):
        rust_dist.safe_extract_tar(sym_archive, tmp_path / "out_sym")

    # Relative internal symlink succeeds only when explicitly opted in.
    extracted = rust_dist.safe_extract_tar(
        sym_archive, tmp_path / "out_sym_allowed", allow_internal_symlinks=True
    )
    assert (extracted / "pkg" / "link").is_symlink()

    # Escaping relative symlink rejected even with allow_internal_symlinks=True.
    esc_sym = tarfile.TarInfo(name="pkg/escape_link")
    esc_sym.type = tarfile.SYMTYPE
    esc_sym.linkname = "../../outside"
    esc_archive = tmp_path / "esc_sym.tar.xz"
    _write_tar_members(esc_archive, [(esc_sym, None)])
    with pytest.raises(rust_dist.RustDistError, match="escaping symlink"):
        rust_dist.safe_extract_tar(
            esc_archive, tmp_path / "out_esc", allow_internal_symlinks=True
        )

    # Absolute symlink rejected even with allow_internal_symlinks=True.
    abs_sym = tarfile.TarInfo(name="pkg/abs_link")
    abs_sym.type = tarfile.SYMTYPE
    abs_sym.linkname = "/etc/passwd"
    abs_archive = tmp_path / "abs_sym.tar.xz"
    _write_tar_members(abs_archive, [(abs_sym, None)])
    with pytest.raises(rust_dist.RustDistError, match="absolute symlink"):
        rust_dist.safe_extract_tar(
            abs_archive, tmp_path / "out_abs", allow_internal_symlinks=True
        )

    # 2. Hardlink rejected unconditionally.
    lnk_info = tarfile.TarInfo(name="pkg/hardlink")
    lnk_info.type = tarfile.LNKTYPE
    lnk_info.linkname = "pkg/target.txt"
    lnk_archive = tmp_path / "lnk.tar.xz"
    _write_tar_members(
        lnk_archive,
        [_file_member("pkg/target.txt", b"ok"), (lnk_info, None)],
    )
    with pytest.raises(rust_dist.RustDistError, match="Refusing hardlink"):
        rust_dist.safe_extract_tar(lnk_archive, tmp_path / "out_lnk")

    # 3. FIFO special entry rejected unconditionally.
    fifo_info = tarfile.TarInfo(name="pkg/pipe")
    fifo_info.type = tarfile.FIFOTYPE
    fifo_archive = tmp_path / "fifo.tar.xz"
    _write_tar_members(fifo_archive, [(fifo_info, None)])
    with pytest.raises(rust_dist.RustDistError, match="special device or FIFO"):
        rust_dist.safe_extract_tar(fifo_archive, tmp_path / "out_fifo")


@pytest.mark.unit
def test_install_rust_tarball_filters_docs_and_rejects_missing_installer(
    tmp_path: Path,
) -> None:
    """install_rust_tarball runs install.sh with filtered components and fails if missing."""
    script = (
        "#!/bin/sh\n"
        "set -eu\n"
        'prefix=""\n'
        'comps=""\n'
        'for arg in "$@"; do\n'
        '  case "$arg" in\n'
        '    --prefix=*) prefix="${arg#--prefix=}" ;;\n'
        '    --components=*) comps="${arg#--components=}" ;;\n'
        "  esac\n"
        "done\n"
        'mkdir -p "$prefix"\n'
        'printf "%s\\n" "$comps" > "$prefix/installed_components.txt"\n'
    )
    archive = tmp_path / "rust-1.101.0.tar.xz"
    _write_tar_members(
        archive,
        [
            _file_member("rust-1.101.0/install.sh", script.encode("utf-8"), mode=0o755),
            _file_member(
                "rust-1.101.0/components",
                b"rustc\ncargo\nrust-docs\nrust-docs-json-preview\nclippy-preview\n",
            ),
        ],
    )

    prefix_no_docs = tmp_path / "prefix_no_docs"
    rust_dist.install_rust_tarball(archive, prefix_no_docs, exclude_docs=True)
    assert (prefix_no_docs / "installed_components.txt").read_text(
        encoding="utf-8"
    ).strip() == "rustc,cargo,clippy-preview"

    prefix_explicit = tmp_path / "prefix_explicit"
    rust_dist.install_rust_tarball(
        archive, prefix_explicit, components=("rustc", "cargo")
    )
    assert (prefix_explicit / "installed_components.txt").read_text(
        encoding="utf-8"
    ).strip() == "rustc,cargo"

    bad_archive = tmp_path / "no-installer.tar.xz"
    _write_tar_members(bad_archive, [_file_member("pkg/README.md", b"hello")])
    with pytest.raises(rust_dist.RustDistError, match=r"No install\.sh found"):
        rust_dist.install_rust_tarball(bad_archive, tmp_path / "prefix_bad")


# ===========================================================================
# channel-rust-<version>.toml Manifest Parsing & Fetching
# ===========================================================================


@pytest.mark.unit
def test_channel_manifest_url_and_parser_resolves_components_and_renames() -> None:
    """Manifest parser resolves xz/gz URLs, wildcard targets, aliases, and errors."""
    assert (
        rust_dist.channel_manifest_url("1.101.0")
        == "https://static.rust-lang.org/dist/channel-rust-1.101.0.toml"
    )
    assert (
        rust_dist.channel_manifest_url("nightly", dist_date="2026-12-01")
        == "https://static.rust-lang.org/dist/2026-12-01/channel-rust-nightly.toml"
    )
    with pytest.raises(rust_dist.RustDistError, match="Invalid Rust channel"):
        rust_dist.channel_manifest_url("../nightly")
    with pytest.raises(rust_dist.RustDistError, match="Invalid Rust dist date"):
        rust_dist.channel_manifest_url("1.101.0", dist_date="2026/12/24")

    rust_xz_sha = "a" * 64
    rust_gz_sha = "b" * 64
    src_xz_sha = "c" * 64
    llvm_xz_sha = "d" * 64
    sample_toml = f"""
manifest-version = "2"
date = "2026-12-24"

[renames.llvm-tools]
to = "llvm-tools-preview"

[pkg.rust]
version = "1.101.0 (4fe83d837 2026-12-22)"
[pkg.rust.target.x86_64-unknown-linux-gnu]
available = true
url = "https://static.rust-lang.org/dist/2026-12-24/rust-1.101.0-x86_64-unknown-linux-gnu.tar.gz"
hash = "{rust_gz_sha}"
xz_url = "https://static.rust-lang.org/dist/2026-12-24/rust-1.101.0-x86_64-unknown-linux-gnu.tar.xz"
xz_hash = "{rust_xz_sha}"

[pkg.rust-src]
version = "1.101.0 (4fe83d837 2026-12-22)"
[pkg.rust-src.target."*"]
available = true
xz_url = "https://static.rust-lang.org/dist/2026-12-24/rust-src-1.101.0.tar.xz"
xz_hash = "{src_xz_sha}"

[pkg.llvm-tools-preview]
version = "1.101.0 (4fe83d837 2026-12-22)"
[pkg.llvm-tools-preview.target.x86_64-unknown-linux-gnu]
available = true
xz_url = "https://static.rust-lang.org/dist/2026-12-24/llvm-tools-1.101.0-x86_64-unknown-linux-gnu.tar.xz"
xz_hash = "{llvm_xz_sha}"

[pkg.miri-preview]
version = ""
[pkg.miri-preview.target.x86_64-unknown-linux-gnu]
available = false
"""
    manifest = rust_dist.parse_channel_manifest(sample_toml, prefer_xz=True)
    assert manifest.date == "2026-12-24"
    assert manifest.manifest_version == "2"

    resolved = manifest.resolve_components(
        ("rust", "rust-src", "llvm-tools"),
        "x86_64-unknown-linux-gnu",
    )
    assert len(resolved) == 3
    assert resolved[0].url.endswith(".tar.xz")
    assert resolved[0].sha256 == rust_xz_sha
    assert resolved[1].target == "*"
    assert resolved[1].sha256 == src_xz_sha
    assert resolved[2].component == "llvm-tools-preview"
    assert resolved[2].sha256 == llvm_xz_sha

    gz_manifest = rust_dist.parse_channel_manifest(sample_toml, prefer_xz=False)
    assert (
        gz_manifest.get_artifact("rust", "x86_64-unknown-linux-gnu").sha256
        == rust_gz_sha
    )

    with pytest.raises(rust_dist.RustDistError, match="unavailable for target"):
        manifest.get_artifact("miri-preview", "x86_64-unknown-linux-gnu")

    with pytest.raises(rust_dist.RustDistError, match="not found in channel manifest"):
        manifest.get_artifact("nonexistent", "x86_64-unknown-linux-gnu")


@pytest.mark.unit
def test_fetch_channel_manifest_verifies_optional_sha256_and_rejects_bad_toml() -> None:
    """fetch_channel_manifest verifies manifest SHA-256 and rejects malformed/insecure manifests."""
    manifest_bytes = (
        'manifest-version = "2"\n'
        'date = "2026-12-24"\n'
        "[pkg.rust-src]\n"
        'version = "1.101.0"\n'
        '[pkg.rust-src.target."*"]\n'
        "available = true\n"
        'xz_url = "https://static.rust-lang.org/dist/2026-12-24/rust-src-1.101.0.tar.xz"\n'
        f'xz_hash = "{"e" * 64}"\n'
    ).encode()
    manifest_sha = _sha256_bytes(manifest_bytes)

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=manifest_bytes, request=request)

    with httpx.Client(transport=httpx.MockTransport(_ok_handler)) as client:
        parsed = rust_dist.fetch_channel_manifest(
            "1.101.0",
            dist_date="2026-12-24",
            expected_sha256=manifest_sha,
            config=rust_dist.DownloadConfig(client=client),
        )
        assert (
            parsed.get_artifact("rust-src", "aarch64-apple-darwin").sha256 == "e" * 64
        )

        with pytest.raises(rust_dist.RustDistError, match="SHA-256 mismatch"):
            rust_dist.fetch_channel_manifest(
                "1.101.0",
                expected_sha256="f" * 64,
                config=rust_dist.DownloadConfig(client=client),
            )

    with pytest.raises(rust_dist.RustDistError, match="Invalid Rust channel manifest"):
        rust_dist.parse_channel_manifest("not = [valid toml")

    insecure_manifest = (
        'manifest-version = "2"\n'
        'date = "2026-12-24"\n'
        "[pkg.rust-src]\n"
        'version = "1.101.0"\n'
        '[pkg.rust-src.target."*"]\n'
        "available = true\n"
        'xz_url = "http://static.rust-lang.org/dist/rust-src.tar.xz"\n'
        f'xz_hash = "{"a" * 64}"\n'
    )
    with pytest.raises(
        rust_dist.RustDistError, match="Refusing non-HTTPS manifest URL"
    ):
        rust_dist.parse_channel_manifest(insecure_manifest)
