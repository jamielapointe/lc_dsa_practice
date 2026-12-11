"""Regression tests for direnv (.envrc) configuration and Git tracking rules."""

import subprocess
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
ENVRC_PATH = REPO_ROOT / ".envrc"
UTF8_BOM = b"\xef\xbb\xbf"


def _active_lines(text: str) -> list[str]:
    """Extracts non-empty, non-comment lines from a shell script.

    Args:
        text: UTF-8 shell script contents.

    Returns:
        Stripped non-comment lines in file order.
    """
    return [
        stripped
        for line in text.splitlines()
        if (stripped := line.strip()) and not stripped.startswith("#")
    ]


@pytest.mark.unit
class TestEnvrcConfiguration:
    """Verifies tracked .envrc hygiene, directives, and .gitignore rules."""

    def test_envrc_hygiene_and_bash_syntax(self) -> None:
        """Verify .envrc has LF endings, clean whitespace, and valid Bash syntax."""
        assert ENVRC_PATH.is_file(), "Tracked .envrc must exist at repository root"
        raw_bytes = ENVRC_PATH.read_bytes()
        assert not raw_bytes.startswith(UTF8_BOM), ".envrc must not start with a BOM"
        assert b"\r" not in raw_bytes, ".envrc must use LF line endings only"
        assert raw_bytes.endswith(b"\n"), ".envrc must end with a trailing newline"

        text = raw_bytes.decode("utf-8")
        for idx, line in enumerate(text.splitlines(), start=1):
            assert line == line.rstrip(" \t"), (
                f"Trailing whitespace on .envrc line {idx}: {line!r}"
            )

        result = subprocess.run(
            ["bash", "-n", str(ENVRC_PATH)],
            check=False,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"bash -n .envrc failed: {result.stderr}"

    def test_envrc_directives_and_security_guards(self) -> None:
        """Verify .envrc enforces direnv >= 2.38.2 layout pixi and local guards."""
        text = ENVRC_PATH.read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines, ".envrc must not be empty"
        assert lines[0] == "# shellcheck shell=bash", (
            "First line must declare '# shellcheck shell=bash'"
        )

        active = _active_lines(text)
        expected_directives = (
            "direnv_version 2.38.2",
            "if ! has pixi; then",
            "layout pixi -s bash --no-completions --change-ps1 false",
            "source_env_if_exists .envrc.local",
        )
        for directive in expected_directives:
            assert directive in active, (
                f"Missing required .envrc directive: {directive}"
            )

        for forbidden in (
            'eval "$(pixi shell-hook',
            "--use-environment-activation-cache",
            "dotenv",
        ):
            assert not any(forbidden in line for line in active), (
                f"Forbidden .envrc directive found: {forbidden!r}"
            )

    def test_gitignore_tracks_envrc_and_ignores_local_overrides(self) -> None:
        """Verify Git tracks .envrc while ignoring local direnv and .env files."""
        tracked_result = subprocess.run(
            ["git", "check-ignore", "--quiet", ".envrc"],
            cwd=REPO_ROOT,
            check=False,
        )
        assert tracked_result.returncode == 1, (
            ".envrc must not be ignored by .gitignore"
        )

        for ignored_path in (".envrc.local", ".direnv/", ".env", ".env.local"):
            ignored_result = subprocess.run(
                ["git", "check-ignore", "--quiet", ignored_path],
                cwd=REPO_ROOT,
                check=False,
            )
            assert ignored_result.returncode == 0, (
                f"{ignored_path} must remain ignored by .gitignore"
            )
