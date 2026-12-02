"""End-to-end multi-language kata generation and compilation tests (`nebius_prep.katas`)."""

import os
import re
import shutil
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from nebius_prep.katas import (
    NEBIUS_KATAS,
    generate_kata,
    get_kata_spec,
    list_katas,
)


if TYPE_CHECKING:
    from pathlib import Path


_ALL_KATA_IDS: tuple[str, ...] = tuple(spec.kata_id for spec in NEBIUS_KATAS)


def _extract_fenced_code(markdown_text: str, lang: str) -> str:
    """Extracts the first fenced code block for ``lang`` from Markdown text."""
    match = re.search(rf"```{lang}\n(.*?)```", markdown_text, re.DOTALL)
    assert match is not None, f"Missing ```{lang} block"
    return match.group(1)


def _assert_go_kata_static_clean(
    kata_dir: Path,
    go_bin: str,
    gofmt_bin: str,
    go_env: dict[str, str],
) -> None:
    """Verifies gofmt -l, go vet, and go fix -diff succeed cleanly on kata_dir."""
    go_files = [str(kata_dir / "kata.go"), str(kata_dir / "kata_test.go")]
    fmt_res = subprocess.run(
        [gofmt_bin, "-l", *go_files],
        env=go_env,
        check=False,
        capture_output=True,
        text=True,
    )
    assert fmt_res.returncode == 0, fmt_res.stderr
    assert not fmt_res.stdout.strip(), fmt_res.stdout

    vet_res = subprocess.run(
        [go_bin, "vet", "./..."],
        cwd=kata_dir,
        env=go_env,
        check=False,
        capture_output=True,
        text=True,
    )
    assert vet_res.returncode == 0, vet_res.stdout + vet_res.stderr

    fix_res = subprocess.run(
        [go_bin, "fix", "-diff", "./..."],
        cwd=kata_dir,
        env=go_env,
        check=False,
        capture_output=True,
        text=True,
    )
    assert fix_res.returncode == 0, fix_res.stderr
    assert not fix_res.stdout.strip(), fix_res.stdout


@pytest.mark.integration
class TestMultiLanguageKatas:
    """Verifies Python, C23, C++23, and Go katas fail in TDD-red and pass with reference solutions."""

    def test_six_katas_registered_and_invalid_id_raises(self) -> None:
        """All 6 Nebius infrastructure katas exist and unknown IDs raise ValueError."""
        specs = list_katas()
        assert len(specs) == 6
        expected = {
            "fencing-token-cas-lease",
            "resilient-redfish-etag-client",
            "bmc-ping-pong-credential-rotator",
            "dhcp-opt82-opt93-boot-resolver",
            "nccl-busbw-dcgm-health-gate",
            "keyset-cursor-lsm-amplification",
        }
        assert {item.kata_id for item in specs} == expected
        assert specs[0].to_dict()["kata_id"] == "fencing-token-cas-lease"

        with pytest.raises(ValueError, match="Unknown kata_id"):
            get_kata_spec("unknown-kata")

    @pytest.mark.parametrize("kata_id", _ALL_KATA_IDS)
    def test_python_katas_fail_stub_and_pass_reference(
        self,
        tmp_path: Path,
        kata_id: str,
    ) -> None:
        """Generated Python katas fail pytest in stub mode and pass with REFERENCE_SOLUTION.md."""
        bundle = generate_kata(kata_id, language="python", output_dir=tmp_path)
        assert bundle.to_dict()["language"] == "python"

        red_run = subprocess.run(
            [sys.executable, "-m", "pytest", str(bundle.output_dir), "-q"],
            check=False,
            capture_output=True,
            text=True,
        )
        assert red_run.returncode == 1, red_run.stdout + red_run.stderr

        green_env = {**os.environ, "NEBIUS_KATA_VERIFY_REFERENCE": "1"}
        green_run = subprocess.run(
            [sys.executable, "-m", "pytest", str(bundle.output_dir), "-q"],
            env=green_env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert green_run.returncode == 0, green_run.stdout + green_run.stderr

    @pytest.mark.parametrize("kata_id", _ALL_KATA_IDS)
    def test_c23_katas_compile_strictly_fail_stub_and_pass_reference(
        self,
        tmp_path: Path,
        kata_id: str,
    ) -> None:
        """Generated C23 katas compile cleanly under Clang -std=c23 -Werror."""
        clang = shutil.which("clang")
        assert clang is not None, "clang must be available in Pixi environment"

        bundle = generate_kata(kata_id, language="c23", output_dir=tmp_path)
        stub_bin = bundle.output_dir / "test_stub_c23"
        compile_flags = [
            clang,
            "-std=c23",
            "-Wall",
            "-Wextra",
            "-Wpedantic",
            "-Wstrict-prototypes",
            "-Werror",
        ]
        comp_stub = subprocess.run(
            [
                *compile_flags,
                str(bundle.output_dir / "kata.c"),
                str(bundle.output_dir / "test_kata.c"),
                "-lm",
                "-o",
                str(stub_bin),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert comp_stub.returncode == 0, comp_stub.stderr
        assert subprocess.run([str(stub_bin)], check=False).returncode == 1

        ref_c = _extract_fenced_code(
            (bundle.output_dir / "REFERENCE_SOLUTION.md").read_text(encoding="utf-8"),
            "c",
        )
        ref_src = bundle.output_dir / "ref_kata.c"
        ref_src.write_text(ref_c, encoding="utf-8")
        ref_bin = bundle.output_dir / "test_ref_c23"
        comp_ref = subprocess.run(
            [
                *compile_flags,
                str(ref_src),
                str(bundle.output_dir / "test_kata.c"),
                "-lm",
                "-o",
                str(ref_bin),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert comp_ref.returncode == 0, comp_ref.stderr
        assert subprocess.run([str(ref_bin)], check=False).returncode == 0

    @pytest.mark.parametrize("kata_id", _ALL_KATA_IDS)
    def test_cpp23_katas_compile_strictly_fail_stub_and_pass_reference(
        self,
        tmp_path: Path,
        kata_id: str,
    ) -> None:
        """Generated C++23 katas compile cleanly under Clang++ -std=c++23 -Werror."""
        clangxx = shutil.which("clang++")
        assert clangxx is not None, "clang++ must be available in Pixi environment"

        leaf_dir = tmp_path / f"{kata_id}-cpp23"
        bundle = generate_kata(kata_id, language="cpp23", output_dir=leaf_dir)
        assert bundle.output_dir == leaf_dir

        stub_bin = bundle.output_dir / "test_stub_cpp23"
        compile_flags = [
            clangxx,
            "-std=c++23",
            "-Wall",
            "-Wextra",
            "-Wpedantic",
            "-Werror",
        ]
        comp_stub = subprocess.run(
            [
                *compile_flags,
                str(bundle.output_dir / "kata.cpp"),
                str(bundle.output_dir / "test_kata.cpp"),
                "-o",
                str(stub_bin),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert comp_stub.returncode == 0, comp_stub.stderr
        assert subprocess.run([str(stub_bin)], check=False).returncode == 1

        ref_cpp = _extract_fenced_code(
            (bundle.output_dir / "REFERENCE_SOLUTION.md").read_text(encoding="utf-8"),
            "cpp",
        )
        ref_src = bundle.output_dir / "ref_kata.cpp"
        ref_src.write_text(ref_cpp, encoding="utf-8")
        ref_bin = bundle.output_dir / "test_ref_cpp23"
        comp_ref = subprocess.run(
            [
                *compile_flags,
                str(ref_src),
                str(bundle.output_dir / "test_kata.cpp"),
                "-o",
                str(ref_bin),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert comp_ref.returncode == 0, comp_ref.stderr
        assert subprocess.run([str(ref_bin)], check=False).returncode == 0

    @pytest.mark.parametrize("kata_id", _ALL_KATA_IDS)
    def test_go_katas_compile_vet_fail_stub_and_pass_reference(
        self,
        tmp_path: Path,
        kata_id: str,
    ) -> None:
        """Generated Go 1.27.4 katas pass gofmt/vet/fix, fail stub, and pass race tests."""
        go_bin = shutil.which("go")
        gofmt_bin = shutil.which("gofmt")
        assert go_bin is not None, "go must be available in Pixi environment"
        assert gofmt_bin is not None, "gofmt must be available in Pixi environment"

        kata_dir = generate_kata(kata_id, language="go", output_dir=tmp_path).output_dir
        go_mod = (kata_dir / "go.mod").read_text(encoding="utf-8")
        stub_go = (kata_dir / "kata.go").read_text(encoding="utf-8")
        test_go = (kata_dir / "kata_test.go").read_text(encoding="utf-8")
        ref_go = _extract_fenced_code(
            (kata_dir / "REFERENCE_SOLUTION.md").read_text(encoding="utf-8"),
            "go",
        )

        assert f"module nebius.ai/katas/{kata_id}" in go_mod
        assert "go 1.27.4" in go_mod
        assert "pixi run go test -race -v ./..." in (kata_dir / "README.md").read_text(
            encoding="utf-8"
        )
        assert re.search(r"func Test[A-Z]\w*\(t \*testing\.T\)", test_go) is not None
        for src_text in (stub_go, test_go, ref_go):
            assert src_text.startswith("package kata\n")
            assert "interface{}" not in src_text
            assert "\u2014" not in src_text

        go_env = {**os.environ, "GOTOOLCHAIN": "local"}
        _assert_go_kata_static_clean(kata_dir, go_bin, gofmt_bin, go_env)

        red_run = subprocess.run(
            [go_bin, "test", "-v", "-count=1", "./..."],
            cwd=kata_dir,
            env=go_env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert red_run.returncode == 1, red_run.stdout + red_run.stderr
        assert "--- FAIL:" in red_run.stdout, red_run.stdout + red_run.stderr

        (kata_dir / "kata.go").write_text(ref_go, encoding="utf-8")
        _assert_go_kata_static_clean(kata_dir, go_bin, gofmt_bin, go_env)

        green_run = subprocess.run(
            [go_bin, "test", "-race", "-count=1", "./..."],
            cwd=kata_dir,
            env={**go_env, "CGO_ENABLED": "1"},
            check=False,
            capture_output=True,
            text=True,
        )
        assert green_run.returncode == 0, green_run.stdout + green_run.stderr
