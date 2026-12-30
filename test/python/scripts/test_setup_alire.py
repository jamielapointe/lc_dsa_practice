"""Unit and contract tests for scripts/ci/setup_alire.py and Alire hardening."""

import re
import subprocess
import tomllib
from pathlib import Path
from typing import cast

import pytest

from scripts.ci import setup_alire


REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
ALIRE_TOML_PATH = REPO_ROOT / "alire.toml"
BAREMETAL_SCRIPT_PATH = (
    REPO_ROOT / "examples" / "ada" / "baremetal_uart_mmio" / "build_baremetal.py"
)
RENOVATE_PATH = REPO_ROOT / "renovate.json5"

VALID_SHA256 = "9f74f58a827a2ad40dd84c72a413e75ea52888e0d8f7e252fba4d26762402703"
VALID_SHA512 = (
    "b882e96a4b2cbc2d0d3838e14f2c7b6e576d6d7ccf88fe3562b1fbca61a2ebfd"
    "4e8b3379dd5c3fb3140949cda69526c8696fe3b7a6c6748fe93f116213276b39"
)
VALID_COMMIT = "6d13c7145fa5e4cac6eb6d1ffe78f9a2bccbed7f"


def _write_lockfile(path: Path, body: str) -> Path:
    """Write a synthetic ``alire/alire.lock`` file under ``path``.

    Returns:
        Path to the created synthetic lockfile.
    """
    lock_path = path / "alire" / "alire.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(body, encoding="utf-8")
    return lock_path


def _parse_exact_version_tuple(spec: str) -> tuple[int, ...]:
    """Assert exact ``=X.Y.Z`` pin syntax and parse its numeric components.

    Returns:
        Tuple of integer version components.
    """
    match = re.fullmatch(r"=(\d+(?:\.\d+)*)", spec.strip())
    assert match is not None, f"Expected exact '=X.Y.Z' pin, got {spec!r}"
    return tuple(int(part) for part in match.group(1).split("."))


@pytest.mark.unit
class TestSetupAlirePrimitives:
    """Unit tests for Alire index URL pinning and OS-conditional toolchain selection."""

    def test_pinned_index_commit_and_url_validation(self) -> None:
        """Verify ALIRE_INDEX_COMMIT is a valid 40-char SHA and invalid SHAs fail."""
        url = setup_alire.pinned_index_url()
        assert url == (
            f"git+https://github.com/alire-project/alire-index"
            f"#{setup_alire.ALIRE_INDEX_COMMIT}"
        )
        assert re.fullmatch(r"[0-9a-f]{40}", setup_alire.ALIRE_INDEX_COMMIT)

        for bad_commit in ("stable-1.4.0", "1234", "G" * 40, "A" * 40):
            with pytest.raises(setup_alire.AlireSetupError, match="40-char"):
                setup_alire.pinned_index_url(bad_commit)

    @pytest.mark.parametrize(
        ("system", "macos_major", "expected_gnat"),
        [
            ("Linux", None, f"gnat_native={setup_alire.GNAT_LINUX_VERSION}"),
            ("Darwin", 26, f"gnat_native={setup_alire.GNAT_LINUX_VERSION}"),
            ("Darwin", 27, f"gnat_native={setup_alire.GNAT_MACOS27_VERSION}"),
            ("Darwin", 28, f"gnat_native={setup_alire.GNAT_MACOS27_VERSION}"),
        ],
    )
    def test_select_toolchain_specs_by_os_and_macos_major(
        self,
        system: str,
        macos_major: int | None,
        expected_gnat: str,
    ) -> None:
        """Select 16.2.0-pre0 on macOS 27+ and 16.1.0 on Linux and macOS <= 26."""
        gnat_spec, gprbuild_spec = setup_alire.select_toolchain_specs(
            system=system,
            macos_major=macos_major,
        )
        assert gnat_spec == expected_gnat
        assert gprbuild_spec == f"gprbuild={setup_alire.GPRBUILD_VERSION}"

    def test_detect_macos_major_version_fallback_and_errors(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Parse explicit macOS version, sw_vers fallback, and reject bad tokens."""
        assert setup_alire.detect_macos_major_version(mac_ver_str="27.3.1") == 27

        def _fake_sw_vers(
            *_args: object, **_kwargs: object
        ) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(
                args=["sw_vers", "-productVersion"],
                returncode=0,
                stdout="26.4\n",
                stderr="",
            )

        monkeypatch.setattr(subprocess, "run", _fake_sw_vers)
        assert setup_alire.detect_macos_major_version(mac_ver_str="") == 26

        with pytest.raises(setup_alire.AlireSetupError, match="Unable to parse"):
            setup_alire.detect_macos_major_version(mac_ver_str="unknown")

    def test_ensure_pinned_community_index_idempotent_and_repin(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Skip re-cloning when already pinned; delete and add when floating."""
        expected_url = setup_alire.pinned_index_url()
        calls: list[list[str]] = []

        def _already_pinned(
            cmd: list[str], **_kwargs: object
        ) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout=(
                    "# NAME URL PATH\n"
                    f"1 community {expected_url} /tmp/indexes/community/repo\n"
                ),
                stderr="",
            )

        monkeypatch.setattr(subprocess, "run", _already_pinned)
        updated = setup_alire.ensure_pinned_community_index(
            alr_bin="/usr/bin/alr",
            repo_root=tmp_path,
            env={},
        )
        assert updated is False
        assert len(calls) == 1

        calls.clear()

        def _floating_index(
            cmd: list[str], **_kwargs: object
        ) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            if "--list" in cmd:
                return subprocess.CompletedProcess(
                    args=cmd,
                    returncode=0,
                    stdout=(
                        "1 community "
                        "git+https://github.com/alire-project/alire-index#stable-1.4.0 "
                        "/tmp/indexes/community/repo\n"
                    ),
                    stderr="",
                )
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout="", stderr=""
            )

        monkeypatch.setattr(subprocess, "run", _floating_index)
        updated_again = setup_alire.ensure_pinned_community_index(
            alr_bin="/usr/bin/alr",
            repo_root=tmp_path,
            env={},
        )
        assert updated_again is True
        assert any("--del" in c for c in calls)
        assert any("--add" in c and expected_url in c for c in calls)

    def test_ensure_platform_toolchain_idempotent_and_select(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Skip selection when exact defaults active; invoke --select otherwise."""
        calls: list[list[str]] = []

        def _already_active(
            cmd: list[str], **_kwargs: object
        ) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout=(
                    "CRATE VERSION STATUS NOTES\n"
                    "gprbuild 26.0.1 Default\n"
                    "gnat_native 16.1.0 Default\n"
                ),
                stderr="",
            )

        monkeypatch.setattr(subprocess, "run", _already_active)
        assert (
            setup_alire.ensure_platform_toolchain(
                alr_bin="/usr/bin/alr",
                repo_root=tmp_path,
                env={},
                gnat_spec="gnat_native=16.1.0",
                gprbuild_spec="gprbuild=26.0.1",
            )
            is False
        )
        assert len(calls) == 1

        calls.clear()

        def _needs_select(
            cmd: list[str], **_kwargs: object
        ) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout="", stderr=""
            )

        monkeypatch.setattr(subprocess, "run", _needs_select)
        assert (
            setup_alire.ensure_platform_toolchain(
                alr_bin="/usr/bin/alr",
                repo_root=tmp_path,
                env={},
                gnat_spec="gnat_native=16.2.0-pre0",
                gprbuild_spec="gprbuild=26.0.1",
            )
            is True
        )
        assert any("--select" in c and "gnat_native=16.2.0-pre0" in c for c in calls)
        assert any("--disable-assistant" in c for c in calls)


@pytest.mark.unit
class TestAlireLockOriginAudit:
    """Fail-closed security audit tests for ``alire/alire.lock``."""

    def test_accepts_cryptographically_pinned_archive_and_git_origins(
        self,
        tmp_path: Path,
    ) -> None:
        """Accept valid sha256/sha512 tag/release archives and commit-pinned git crates."""
        lock_path = _write_lockfile(
            tmp_path,
            f"""
[solution]
[solution.context]
solved = true
[[solution.state]]
crate = "aunit"
[solution.state.release]
version = "26.0.0"
[solution.state.release.origin]
url = "https://github.com/AdaCore/aunit/archive/refs/tags/v26.0.0.zip"
hashes = ["sha512:{VALID_SHA512}"]
[[solution.state]]
crate = "gnat"
[solution.state.release]
version = "16.1.0"
[solution.state.release.origin]
url = "https://github.com/alire-project/GNAT-FSF-builds/releases/download/gnat-16.1.0-1/gnat-x86_64-linux-16.1.0-1.tar.gz"
hashes = ["sha256:{VALID_SHA256}"]
[[solution.state]]
crate = "sparklib"
[solution.state.release]
version = "16.1.0"
[solution.state.release.origin]
url = "git+https://github.com/AdaCore/SPARKlib"
commit = "{VALID_COMMIT}"
""",
        )
        assert setup_alire.audit_alire_lock(lock_path) == []
        assert setup_alire.main(["--repo-root", str(tmp_path), "--audit-only"]) == 0

    def test_rejects_mutable_refs_heads_branch_archive(self, tmp_path: Path) -> None:
        """Reject aunit-27.0.0-style mutable /refs/heads/ archive URLs even with hashes."""
        lock_path = _write_lockfile(
            tmp_path,
            f"""
[solution]
[solution.context]
solved = true
[[solution.state]]
crate = "aunit"
[solution.state.release]
version = "27.0.0"
[solution.state.release.origin]
url = "https://github.com/AdaCore/aunit/archive/refs/heads/release/27.0.tar.gz"
hashes = ["sha512:{VALID_SHA512}"]
""",
        )
        violations = setup_alire.audit_alire_lock(lock_path)
        assert len(violations) == 1
        assert "/refs/heads/" in violations[0]
        assert "aunit=27.0.0" in violations[0]
        assert setup_alire.main(["--repo-root", str(tmp_path), "--audit-only"]) == 1

    def test_rejects_missing_hashes_missing_commit_and_insecure_http(
        self,
        tmp_path: Path,
    ) -> None:
        """Fail closed on unhashed archives, unpinned git origins, and plain HTTP URLs."""
        lock_path = _write_lockfile(
            tmp_path,
            """
[solution]
[solution.context]
solved = true
[[solution.state]]
crate = "unhashed_crate"
[solution.state.release]
version = "1.0.0"
[solution.state.release.origin]
url = "https://example.com/archive.tar.gz"
[[solution.state]]
crate = "unpinned_git"
[solution.state.release]
version = "2.0.0"
[solution.state.release.origin]
url = "git+https://github.com/example/repo"
[[solution.state]]
crate = "plain_http"
[solution.state.release]
version = "3.0.0"
[solution.state.release.origin]
url = "http://example.com/crate.tar.gz"
hashes = ["sha256:9f74f58a827a2ad40dd84c72a413e75ea52888e0d8f7e252fba4d26762402703"]
""",
        )
        violations = setup_alire.audit_alire_lock(lock_path)
        assert any("unhashed_crate=1.0.0" in v and "hashes" in v for v in violations)
        assert any("unpinned_git=2.0.0" in v and "commit" in v for v in violations)
        assert any("plain_http=3.0.0" in v and "https://" in v for v in violations)

    def test_rejects_missing_or_unsolved_lockfile(self, tmp_path: Path) -> None:
        """Fail closed when alire.lock is absent or marked solved = false."""
        missing_violations = setup_alire.audit_alire_lock(
            tmp_path / "alire" / "alire.lock"
        )
        assert len(missing_violations) == 1
        assert "Missing Alire lockfile" in missing_violations[0]

        unsolved = _write_lockfile(
            tmp_path,
            "[solution]\n[solution.context]\nsolved = false\n",
        )
        unsolved_violations = setup_alire.audit_alire_lock(unsolved)
        assert len(unsolved_violations) == 1
        assert "solved = true" in unsolved_violations[0]


@pytest.mark.unit
class TestAlireRepoHardeningContracts:
    """Contract tests for repository alire.toml, bare-metal script, and renovate.json5."""

    def test_alire_toml_and_baremetal_exact_pins(self) -> None:
        """Verify alire.toml and build_baremetal.py enforce exact crate pins."""
        alire_data = tomllib.loads(ALIRE_TOML_PATH.read_text(encoding="utf-8"))
        depends_list = cast("list[dict[str, object]]", alire_data["depends-on"])
        depends = depends_list[0]

        assert str(depends["gnat"]).startswith(">=")
        assert _parse_exact_version_tuple(str(depends["gnatprove"])) >= (16, 2, 0)
        assert _parse_exact_version_tuple(str(depends["sparklib"])) >= (16, 1, 0)
        assert _parse_exact_version_tuple(str(depends["aunit"])) >= (26, 0, 0)
        assert _parse_exact_version_tuple(str(depends["aunit"])) < (27, 0, 0)
        assert _parse_exact_version_tuple(str(depends["gnatformat_bin"])) >= (26, 0, 0)

        baremetal_text = BAREMETAL_SCRIPT_PATH.read_text(encoding="utf-8")
        cross_match = re.search(
            r'gnat_aarch64_elf\s*=\s*"([^"]+)"',
            baremetal_text,
        )
        assert cross_match is not None
        assert _parse_exact_version_tuple(cross_match.group(1)) >= (16, 1, 0)

    def test_renovate_tracks_alire_index_and_blocks_aunit_27(self) -> None:
        """Verify renovate.json5 tracks alire-index SHA, GNAT-FSF-builds, and aunit <27."""
        renovate_text = RENOVATE_PATH.read_text(encoding="utf-8")
        assert "scripts/ci/setup_alire" in renovate_text
        assert '"datasourceTemplate": "git-refs"' in renovate_text
        assert '"depNameTemplate": "alire-project/GNAT-FSF-builds"' in renovate_text
        assert '"depNameTemplate": "AdaCore/aunit"' in renovate_text
        assert '"allowedVersions": "<27.0.0"' in renovate_text

        script_text = (REPO_ROOT / "scripts" / "ci" / "setup_alire.py").read_text(
            encoding="utf-8"
        )
        assert (
            "# renovate: datasource=git-refs "
            "depName=https://github.com/alire-project/alire-index "
            "currentValue=stable-1.4.0"
        ) in script_text
