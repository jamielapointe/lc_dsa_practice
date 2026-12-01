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
    def test_go_katas_have_valid_module_package_and_test_structure(
        self,
        tmp_path: Path,
        kata_id: str,
    ) -> None:
        """Generated Go 1.27+ katas include valid go.mod, package kata, and func Test*."""
        bundle = generate_kata(kata_id, language="go", output_dir=tmp_path)
        go_mod = (bundle.output_dir / "go.mod").read_text(encoding="utf-8")
        stub_go = (bundle.output_dir / "kata.go").read_text(encoding="utf-8")
        test_go = (bundle.output_dir / "kata_test.go").read_text(encoding="utf-8")
        ref_md = (bundle.output_dir / "REFERENCE_SOLUTION.md").read_text(
            encoding="utf-8"
        )

        assert f"module nebius.ai/katas/{kata_id}" in go_mod
        assert "go 1.27" in go_mod
        assert "go 1.24" not in go_mod
        assert stub_go.startswith("package kata\n")
        assert test_go.startswith("package kata\n")
        assert re.search(r"func Test[A-Z]\w*\(t \*testing\.T\)", test_go) is not None
        ref_go = _extract_fenced_code(ref_md, "go")
        assert ref_go.startswith("package kata\n")
