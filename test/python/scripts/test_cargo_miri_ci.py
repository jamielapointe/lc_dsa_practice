"""Offline unit tests for scripts/ci/audit_cargo.py and scripts/ci/run_miri.py."""

import hashlib
import io
import os
import subprocess
import tarfile
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Self, cast

import httpx
import pytest

from scripts.ci import audit_cargo, run_miri


if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence


REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent


def _sha256_bytes(payload: bytes) -> str:
    """Computes lowercase SHA-256 hex digest for in-memory bytes.

    Args:
        payload: Byte buffer to hash.

    Returns:
        64-character lowercase hex digest.
    """
    return hashlib.sha256(payload).hexdigest()


class _FakeStreamResponse:
    """Minimal mocked ``httpx.stream`` context manager for offline download tests."""

    def __init__(self, chunks: list[bytes], *, fail_http: bool = False) -> None:
        self._chunks = chunks
        self._fail_http = fail_http

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def raise_for_status(self) -> None:
        if self._fail_http:
            request = httpx.Request("GET", "https://static.rust-lang.org/dist/fail")
            raise httpx.HTTPStatusError(
                "404 Not Found",
                request=request,
                response=httpx.Response(404, request=request),
            )

    def iter_bytes(self, chunk_size: int = 1024) -> Iterator[bytes]:
        _ = chunk_size
        yield from self._chunks


def _build_installer_tar_xz(dest_archive: Path, script_body: str) -> str:
    """Creates a minimal ``.tar.xz`` archive containing ``pkg/install.sh``.

    Args:
        dest_archive: Destination ``.tar.xz`` path.
        script_body: POSIX shell body written into ``pkg/install.sh``.

    Returns:
        SHA-256 hex digest of the generated archive.
    """
    dest_archive.parent.mkdir(parents=True, exist_ok=True)
    data = script_body.encode("utf-8")
    with tarfile.open(dest_archive, mode="w:xz") as tar:
        info = tarfile.TarInfo(name="pkg/install.sh")
        info.size = len(data)
        info.mode = 0o755
        tar.addfile(info, io.BytesIO(data))
    return _sha256_bytes(dest_archive.read_bytes())


def _populate_warm_miri_layout(layout: run_miri.MiriLayout, triple: str) -> None:
    """Populates a synthetic warm ``build/miri`` layout with matching stamps.

    Args:
        layout: Target Miri layout under ``tmp_path``.
        triple: Rust target triple to populate.
    """
    spec = run_miri.NIGHTLY_SPECS[triple]
    bin_dir = layout.toolchain_dir / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    for binary in ("rustc", "cargo", "miri", "cargo-miri"):
        (bin_dir / binary).write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    layout.rust_src_library_dir.mkdir(parents=True, exist_ok=True)
    (layout.rust_src_library_dir / "Cargo.toml").write_text(
        '[package]\nname = "sysroot"\nversion = "0.0.0"\n',
        encoding="utf-8",
    )

    sysroot_lib = layout.sysroot_dir / "lib" / "rustlib" / triple / "lib"
    sysroot_lib.mkdir(parents=True, exist_ok=True)
    (sysroot_lib / "libcore-test.rlib").write_bytes(b"rlib")
    (sysroot_lib / "libstd-test.rlib").write_bytes(b"rlib")

    stamp: dict[str, object] = {
        "cargo_sha256": spec.cargo_sha256,
        "miri_sha256": spec.miri_sha256,
        "nightly_date": run_miri.NIGHTLY_DIST_DATE,
        "rust_src_sha256": run_miri.RUST_SRC_SHA256,
        "rust_std_sha256": spec.rust_std_sha256,
        "rustc_sha256": spec.rustc_sha256,
        "schema": run_miri.STAMP_SCHEMA_VERSION,
        "triple": spec.triple,
    }
    run_miri.write_stamp(layout.stamps_dir / "toolchain.stamp", stamp)
    run_miri.write_stamp(layout.stamps_dir / "sysroot.stamp", stamp)


# ===========================================================================
# Part A: scripts/ci/audit_cargo.py Tests
# ===========================================================================


@pytest.mark.unit
def test_audit_discover_lockfiles_in_real_workspace() -> None:
    """Real repository lockfile discovery finds root Cargo.lock and all interop crates."""
    lockfiles = audit_cargo.discover_cargo_lockfiles(REPO_ROOT)
    assert lockfiles[0] == (REPO_ROOT / "Cargo.lock").resolve()
    assert len(lockfiles) >= 8
    for path in lockfiles:
        assert path.name == "Cargo.lock"
        assert path.is_file()
        assert "crash_course" not in path.parts


@pytest.mark.unit
def test_audit_discover_lockfiles_synthetic_and_missing_errors(tmp_path: Path) -> None:
    """Synthetic workspace checks missing manifests, missing lockfiles, and exclusions."""
    with pytest.raises(audit_cargo.CargoAuditError, match=r"Root Cargo\.toml"):
        audit_cargo.discover_cargo_lockfiles(tmp_path)

    (tmp_path / "Cargo.toml").write_text("[workspace]\n", encoding="utf-8")
    with pytest.raises(audit_cargo.CargoAuditError, match=r"Root Cargo\.lock"):
        audit_cargo.discover_cargo_lockfiles(tmp_path)

    (tmp_path / "Cargo.lock").write_text("version = 4\n", encoding="utf-8")

    # Excluded target/build/crash_course manifests must be ignored even without Cargo.lock.
    ignored_manifest = tmp_path / "src/rust/interop/target/pkg/Cargo.toml"
    ignored_manifest.parent.mkdir(parents=True)
    ignored_manifest.write_text('[package]\nname = "ignored"\n', encoding="utf-8")

    # Standalone interop crate missing Cargo.lock must raise CargoAuditError.
    crate_a = tmp_path / "src/rust/interop/crate_a"
    crate_a.mkdir(parents=True)
    (crate_a / "Cargo.toml").write_text('[package]\nname = "a"\n', encoding="utf-8")
    with pytest.raises(audit_cargo.CargoAuditError, match=r"Missing Cargo\.lock"):
        audit_cargo.discover_cargo_lockfiles(tmp_path)

    (crate_a / "Cargo.lock").write_text("version = 4\n", encoding="utf-8")
    discovered = audit_cargo.discover_cargo_lockfiles(tmp_path)
    assert discovered == [
        (tmp_path / "Cargo.lock").resolve(),
        (crate_a / "Cargo.lock").resolve(),
    ]


@pytest.mark.unit
def test_audit_find_cargo_binary_missing_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing cargo executable on PATH raises CargoAuditError."""

    def _no_cargo(_name: str) -> str | None:
        return None

    monkeypatch.setattr("shutil.which", _no_cargo)
    with pytest.raises(audit_cargo.CargoAuditError, match="cargo not found on PATH"):
        audit_cargo.find_cargo_binary()


@pytest.mark.unit
def test_audit_cli_invocation_and_error_paths(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """CLI orchestrates cargo-deny + cargo-audit and maps failures to exit code 1."""
    (tmp_path / "Cargo.toml").write_text("[workspace]\n", encoding="utf-8")
    (tmp_path / "Cargo.lock").write_text("version = 4\n", encoding="utf-8")
    (tmp_path / "deny.toml").write_text("[advisories]\n", encoding="utf-8")

    interop_crate = tmp_path / "examples/interop/demo"
    interop_crate.mkdir(parents=True)
    (interop_crate / "Cargo.toml").write_text(
        '[package]\nname = "demo"\n', encoding="utf-8"
    )
    (interop_crate / "Cargo.lock").write_text("version = 4\n", encoding="utf-8")

    def _fake_which(_name: str) -> str:
        return "/usr/bin/cargo"

    monkeypatch.setattr("shutil.which", _fake_which)
    recorded_cmds: list[list[str]] = []

    def _fake_run(
        cmd: Sequence[str],
        *,
        cwd: Path | None = None,
        check: bool = False,
        text: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        _ = (cwd, check, text)
        recorded_cmds.append(list(cmd))
        return subprocess.CompletedProcess(list(cmd), 0)

    monkeypatch.setattr(subprocess, "run", _fake_run)

    parsed = audit_cargo.parse_args([
        "--repo-root",
        str(tmp_path),
        "--offline",
        "--verbose",
    ])
    assert parsed.offline is True
    assert parsed.verbose is True

    rc = audit_cargo.main(["--repo-root", str(tmp_path)])
    assert rc == 0
    assert len(recorded_cmds) == 3
    assert recorded_cmds[0][:2] == ["/usr/bin/cargo", "deny"]
    assert "--no-fetch" not in recorded_cmds[1]
    assert "--no-fetch" not in recorded_cmds[2]

    # Offline + skip-deny passes --no-fetch even to the first lockfile.
    recorded_cmds.clear()
    rc_offline = audit_cargo.main([
        "--repo-root",
        str(tmp_path),
        "--offline",
        "--skip-deny",
    ])
    assert rc_offline == 0
    assert len(recorded_cmds) == 2
    assert all("--no-fetch" in cmd for cmd in recorded_cmds)

    # Missing deny.toml returns exit code 1.
    rc_missing_deny = audit_cargo.main([
        "--repo-root",
        str(tmp_path),
        "--deny-config",
        "nonexistent_deny.toml",
    ])
    assert rc_missing_deny == 1

    # Subprocess failure returns exit code 1.
    def _failing_run(*_args: object, **_kwargs: object) -> object:
        raise subprocess.CalledProcessError(1, ["cargo", "audit"])

    monkeypatch.setattr(subprocess, "run", _failing_run)
    assert audit_cargo.main(["--repo-root", str(tmp_path), "--skip-deny"]) == 1


# ===========================================================================
# Part B: scripts/ci/run_miri.py & pixi.toml Wiring Tests
# ===========================================================================


@pytest.mark.unit
def test_pixi_tasks_and_pinned_nightly_specs() -> None:
    """Verifies pixi.toml task contracts and pinned nightly SHA-256 specs across 3 triples."""
    pixi_data = tomllib.loads((REPO_ROOT / "pixi.toml").read_text(encoding="utf-8"))
    tasks: dict[str, object] = dict(pixi_data.get("tasks", {}))
    for feat in pixi_data.get("feature", {}).values():
        if isinstance(feat, dict):
            feat_map = cast("dict[str, object]", feat)
            feat_tasks = feat_map.get("tasks")
            if isinstance(feat_tasks, dict):
                tasks.update(cast("dict[str, object]", feat_tasks))
    assert tasks["audit"] == {
        "cmd": "deptry . && pip-audit --skip-editable && mise exec -- python scripts/ci/audit_cargo.py",
        "depends-on": ["tools-bootstrap"],
    }
    assert tasks["miri-systems"] == "python scripts/ci/run_miri.py"
    assert tasks["cpp-systems-no-rtti"] == "cmake --workflow --preset systems-no-rtti"

    expected_triples = {
        "x86_64-unknown-linux-gnu",
        "aarch64-unknown-linux-gnu",
        "aarch64-apple-darwin",
    }
    assert set(run_miri.NIGHTLY_SPECS.keys()) == expected_triples
    for triple, spec in run_miri.NIGHTLY_SPECS.items():
        archives = spec.component_archives()
        assert len(archives) == 5
        for filename, url, digest in archives:
            assert url.startswith("https://static.rust-lang.org/dist/")
            assert url.endswith(f"/{filename}")
            assert len(digest) == 64
            assert digest == digest.lower()
            int(digest, 16)
        assert any(triple in filename for filename, _, _ in archives)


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
def test_miri_detect_host_triple_supported(
    system: str, machine: str, expected: str
) -> None:
    """Supported OS/architecture pairs map to pinned CI triples."""
    assert run_miri.detect_host_triple(system=system, machine=machine) == expected


@pytest.mark.unit
@pytest.mark.parametrize(
    ("system", "machine"),
    [
        ("Darwin", "x86_64"),
        ("Linux", "riscv64"),
        ("Windows", "AMD64"),
    ],
)
def test_miri_detect_host_triple_unsupported_raises(system: str, machine: str) -> None:
    """Unsupported OS/architecture pairs raise MiriBootstrapError."""
    with pytest.raises(run_miri.MiriBootstrapError, match="Unsupported host platform"):
        run_miri.detect_host_triple(system=system, machine=machine)


@pytest.mark.unit
def test_miri_layout_enforces_cache_and_cargo_isolation(tmp_path: Path) -> None:
    """MiriLayout rejects target directories inside build/miri or aliasing build/cargo."""
    miri_dir = tmp_path / "build" / "miri"
    valid = run_miri.MiriLayout(
        root=miri_dir, target_dir=tmp_path / "build" / "miri-target"
    )
    assert valid.sysroot_dir == miri_dir / "sysroot"
    assert valid.downloads_dir == miri_dir / "downloads"
    assert valid.toolchain_dir == miri_dir / "toolchain"

    with pytest.raises(run_miri.MiriBootstrapError, match="must live outside"):
        run_miri.MiriLayout(root=miri_dir, target_dir=miri_dir / "nested-target")

    with pytest.raises(
        run_miri.MiriBootstrapError, match="must not alias workspace build/cargo"
    ):
        run_miri.MiriLayout(root=miri_dir, target_dir=tmp_path / "build" / "cargo")


@pytest.mark.unit
def test_miri_sha256_and_download_error_handling(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Download helper verifies cache hits, SHA-256 mismatches, HTTP errors, and HTTPS."""
    dest = tmp_path / "downloads" / "miri.tar.xz"
    good_bytes = b"verified-miri-archive-payload"
    good_sha = _sha256_bytes(good_bytes)
    dest.parent.mkdir(parents=True)
    dest.write_bytes(good_bytes)

    def _fail_if_network_called(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("httpx.stream must not run on verified cache hit")

    monkeypatch.setattr(httpx, "stream", _fail_if_network_called)
    assert (
        run_miri.download_verified_file(
            "https://static.rust-lang.org/dist/miri.tar.xz", dest, good_sha
        )
        == dest
    )

    with pytest.raises(run_miri.MiriBootstrapError, match="Refusing non-HTTPS"):
        run_miri.download_verified_file(
            "http://insecure.example/miri.tar.xz", dest, good_sha
        )

    # Corrupt cache is discarded; mismatched download raises MiriBootstrapError and leaves no file.
    dest.write_bytes(b"corrupted-local-file")

    def _tampered_stream(*_args: object, **_kwargs: object) -> _FakeStreamResponse:
        return _FakeStreamResponse([b"tampered-payload"])

    monkeypatch.setattr(httpx, "stream", _tampered_stream)
    with pytest.raises(run_miri.MiriBootstrapError, match="SHA-256 mismatch"):
        run_miri.download_verified_file(
            "https://static.rust-lang.org/dist/miri.tar.xz", dest, good_sha
        )
    assert not dest.exists()
    assert not dest.with_suffix(".xz.part").exists()

    # HTTP 404 failure raises MiriBootstrapError.
    def _failing_stream(*_args: object, **_kwargs: object) -> _FakeStreamResponse:
        return _FakeStreamResponse([], fail_http=True)

    monkeypatch.setattr(httpx, "stream", _failing_stream)
    with pytest.raises(run_miri.MiriBootstrapError, match="Failed to download"):
        run_miri.download_verified_file(
            "https://static.rust-lang.org/dist/miri.tar.xz", dest, good_sha
        )

    # Valid stream succeeds and writes verified file.
    def _valid_stream(*_args: object, **_kwargs: object) -> _FakeStreamResponse:
        return _FakeStreamResponse([good_bytes])

    monkeypatch.setattr(httpx, "stream", _valid_stream)
    run_miri.download_verified_file(
        "https://static.rust-lang.org/dist/miri.tar.xz", dest, good_sha
    )
    assert dest.read_bytes() == good_bytes


@pytest.mark.unit
def test_miri_stamp_helpers_and_hermetic_env(tmp_path: Path) -> None:
    """Stamp helpers handle malformed inputs and build_miri_env scrubs host variables."""
    stamp = tmp_path / "stamps" / "test.stamp"
    assert run_miri.read_stamp(stamp) is None
    run_miri.write_stamp(stamp, {"ok": True})
    assert run_miri.read_stamp(stamp) == {"ok": True}
    stamp.write_text("{broken", encoding="utf-8")
    assert run_miri.read_stamp(stamp) is None

    layout = run_miri.MiriLayout(
        root=(tmp_path / "build" / "miri").resolve(),
        target_dir=(tmp_path / "build" / "miri-target").resolve(),
    )
    dirty_base = {
        "PATH": "/usr/bin",
        "RUSTC_BOOTSTRAP": "1",
        "RUSTUP_TOOLCHAIN": "stable",
        "RUSTFLAGS": "-C instrument-coverage",
        "CARGO_ENCODED_RUSTFLAGS": "-C\x1finstrument-coverage",
        "RUST_SRC_PATH": "/conda/stable/rustlib/src/rust/library",
        "CARGO_TARGET_DIR": "/repo/build/cargo",
    }
    linux_env = run_miri.build_miri_env(
        layout,
        "x86_64-unknown-linux-gnu",
        base_env=dirty_base,
    )
    assert "RUSTC_BOOTSTRAP" not in linux_env
    assert "RUSTUP_TOOLCHAIN" not in linux_env
    assert "RUSTFLAGS" not in linux_env
    assert "CARGO_ENCODED_RUSTFLAGS" not in linux_env
    assert linux_env["MIRI_SYSROOT"] == str(layout.sysroot_dir)
    assert linux_env["CARGO_TARGET_DIR"] == str(layout.target_dir)
    assert linux_env["RUST_SRC_PATH"] == str(layout.rust_src_library_dir)
    assert linux_env["MIRI_LIB_SRC"] == str(layout.rust_src_library_dir)
    assert linux_env["MIRIFLAGS"] == run_miri.DEFAULT_MIRIFLAGS
    assert linux_env["PATH"].startswith(f"{layout.toolchain_dir / 'bin'}{os.pathsep}")
    assert "LD_LIBRARY_PATH" in linux_env

    darwin_env = run_miri.build_miri_env(
        layout,
        "aarch64-apple-darwin",
        base_env={"PATH": ""},
    )
    assert "DYLD_LIBRARY_PATH" in darwin_env
    assert darwin_env["PATH"] == str(layout.toolchain_dir / "bin")


@pytest.mark.unit
def test_miri_cold_tarball_install_and_warm_cli_execution(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Tests cold archive extraction + warm CLI invocation without real network calls."""
    triple = "x86_64-unknown-linux-gnu"
    miri_dir = tmp_path / "build" / "miri"
    target_dir = tmp_path / "build" / "miri-target"
    manifest = tmp_path / "Cargo.toml"
    manifest.write_text("[workspace]\n", encoding="utf-8")

    # Test _install_rust_tarball with a real synthetic .tar.xz installer.
    archive = tmp_path / "installer.tar.xz"
    script = (
        "#!/bin/sh\n"
        "set -eu\n"
        'prefix=""\n'
        'for arg in "$@"; do\n'
        '  case "$arg" in --prefix=*) prefix="${arg#--prefix=}" ;; esac\n'
        "done\n"
        'mkdir -p "$prefix/bin"\n'
        'printf "#!/bin/sh\\n" > "$prefix/bin/miri"\n'
    )
    _build_installer_tar_xz(archive, script)
    extracted_toolchain = tmp_path / "extracted-tc"
    run_miri._install_rust_tarball(archive, extracted_toolchain)
    assert (extracted_toolchain / "bin" / "miri").is_file()

    # Populate warm layout and verify CLI runs cargo miri test with zero HTTP calls.
    layout = run_miri.MiriLayout(
        root=miri_dir.resolve(),
        target_dir=target_dir.resolve(),
    )
    _populate_warm_miri_layout(layout, triple)
    monkeypatch.setattr(run_miri, "detect_host_triple", lambda: triple)

    def _unexpected_stream(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("unexpected network")

    monkeypatch.setattr(httpx, "stream", _unexpected_stream)

    invocations: list[list[str]] = []

    def _fake_subprocess_run(
        cmd: Sequence[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
        check: bool = False,
        text: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        _ = (cwd, check, text)
        assert env is not None
        assert env["MIRI_SYSROOT"] == str(layout.sysroot_dir)
        assert env["CARGO_TARGET_DIR"] == str(layout.target_dir)
        invocations.append(list(cmd))
        return subprocess.CompletedProcess(list(cmd), 0)

    monkeypatch.setattr(subprocess, "run", _fake_subprocess_run)

    parsed = run_miri.parse_args(["--package", "systems", "--setup-only"])
    assert parsed.setup_only is True
    assert parsed.package == "systems"

    rc_setup = run_miri.main([
        "--miri-dir",
        str(miri_dir),
        "--target-dir",
        str(target_dir),
        "--manifest-path",
        str(manifest),
        "--setup-only",
    ])
    assert rc_setup == 0
    assert invocations == []

    rc_test = run_miri.main([
        "--miri-dir",
        str(miri_dir),
        "--target-dir",
        str(target_dir),
        "--manifest-path",
        str(manifest),
        "--package",
        "systems",
    ])
    assert rc_test == 0
    assert invocations == [
        [
            str(layout.toolchain_dir / "bin" / "cargo"),
            "miri",
            "test",
            "--manifest-path",
            str(manifest.resolve()),
            "-p",
            "systems",
        ]
    ]

    # Missing manifest returns exit code 1.
    assert (
        run_miri.main([
            "--miri-dir",
            str(miri_dir),
            "--target-dir",
            str(target_dir),
            "--manifest-path",
            str(tmp_path / "missing" / "Cargo.toml"),
        ])
        == 1
    )
