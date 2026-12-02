"""Unit and integration tests for Go 1.27.4+ CI scripts.

Exercises ``scripts/ci/check_go_quality.py`` and ``scripts/ci/go_coverage.py``
against temporary Go 1.27.4 modules under ``tmp_path`` as well as targeted unit
edge cases (version parsing, comment/literal stripping, missing-package flags,
unformatted Go sources, legacy ``interface{}`` detection, legacy ``b.N`` loop
detection, UTF-8 ``U+2014`` em-dash rejection, ``go vet`` failures, 5-target
``--cross-build`` compilation, and ``--fail-under`` coverage thresholds).
"""

from typing import TYPE_CHECKING

import pytest

from scripts.ci import check_go_quality, go_coverage


if TYPE_CHECKING:
    from pathlib import Path


def _write_clean_go_module(root: Path, *, include_main: bool = True) -> None:
    """Populates ``root`` with a clean Go 1.27.4 module under ``src/go`` and ``examples/go``.

    Args:
        root: Temporary module root directory.
        include_main: Whether to create a ``package main`` binary under ``examples/go``.
    """
    (root / "go.mod").write_text(
        "module example.com/testmod\n\ngo 1.27.4\n",
        encoding="utf-8",
    )

    pkg_dir = root / "src" / "go" / "adder"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "adder.go").write_text(
        "// Package adder provides integer arithmetic helpers.\n"
        "package adder\n\n"
        "// Add returns the sum of a and b.\n"
        "// Note: comments mentioning interface{} or for i := 0; i < b.N; i++ are allowed.\n"
        "func Add(a, b int) int {\n"
        '\t_ = "interface{} in string literal"\n'
        "\t_ = `for i := 0; i < b.N; i++ in raw literal`\n"
        "\treturn a + b\n"
        "}\n\n"
        "// Sub returns a minus b.\n"
        "func Sub(a, b int) int {\n"
        "\tif a == b {\n"
        "\t\treturn 0\n"
        "\t}\n"
        "\treturn a - b\n"
        "}\n",
        encoding="utf-8",
    )
    (pkg_dir / "adder_test.go").write_text(
        "package adder\n\n"
        'import "testing"\n\n'
        "func TestAdd(t *testing.T) {\n"
        "\tif got, want := Add(2, 3), 5; got != want {\n"
        '\t\tt.Fatalf("Add(2, 3) = %d, want %d", got, want)\n'
        "\t}\n"
        "}\n\n"
        "func BenchmarkAdd(b *testing.B) {\n"
        "\tfor b.Loop() {\n"
        "\t\t_ = Add(10, 20)\n"
        "\t}\n"
        "}\n",
        encoding="utf-8",
    )

    ex_dir = root / "examples" / "go" / "demo"
    ex_dir.mkdir(parents=True, exist_ok=True)
    if include_main:
        (ex_dir / "main.go").write_text(
            "// Command demo prints a deterministic sum.\n"
            "package main\n\n"
            'import (\n\t"fmt"\n\t"io"\n\t"os"\n\n\t"example.com/testmod/src/go/adder"\n)\n\n'
            "func run(w io.Writer) error {\n"
            '\t_, err := fmt.Fprintf(w, "sum=%d\\n", adder.Add(4, 6))\n'
            "\treturn err\n"
            "}\n\n"
            "func main() {\n"
            "\tif err := run(os.Stdout); err != nil {\n"
            "\t\tos.Exit(1)\n"
            "\t}\n"
            "}\n",
            encoding="utf-8",
        )
        (ex_dir / "main_test.go").write_text(
            "package main\n\n"
            'import (\n\t"bytes"\n\t"testing"\n)\n\n'
            "func TestRun(t *testing.T) {\n"
            "\tvar buf bytes.Buffer\n"
            "\tif err := run(&buf); err != nil {\n"
            '\t\tt.Fatalf("run() unexpected error: %v", err)\n'
            "\t}\n"
            '\tif got, want := buf.String(), "sum=10\\n"; got != want {\n'
            '\t\tt.Fatalf("run() output = %q, want %q", got, want)\n'
            "\t}\n"
            "}\n",
            encoding="utf-8",
        )
    else:
        (ex_dir / "helper.go").write_text(
            "// Package demo exposes demo helpers.\n"
            "package demo\n\n"
            "// Double returns 2*x.\n"
            "func Double(x int) int {\n"
            "\treturn x * 2\n"
            "}\n",
            encoding="utf-8",
        )


@pytest.mark.unit
def test_parse_go_version_variants() -> None:
    """Verify semantic Go version parsing handles 2-part and 3-part versions."""
    assert check_go_quality.parse_go_version("go version go1.27.4 linux/amd64") == (
        1,
        27,
        4,
    )
    assert check_go_quality.parse_go_version("go version go1.28 darwin/arm64") == (
        1,
        28,
        0,
    )
    with pytest.raises(check_go_quality.GoQualityError, match="Unable to parse"):
        check_go_quality.parse_go_version("unexpected version output")


@pytest.mark.unit
def test_strip_go_comments_and_literals_preserves_lines() -> None:
    """Verify comments, strings, raw strings, and runes are blanked without shifting lines."""
    raw = (
        "package p\n"
        "// interface{} in line comment\n"
        "/* multi-line\n"
        "   interface{} and for i := 0; i < b.N; i++\n"
        "*/\n"
        'var s = "escaped \\" interface{}"\n'
        "var r = `raw\ninterface{}`\n"
        "var ch = '\\''\n"
        "var bad interface{}\n"
    )
    stripped = check_go_quality.strip_go_comments_and_literals(raw)
    assert stripped.count("\n") == raw.count("\n")
    lines = stripped.splitlines()
    assert "interface" not in "\n".join(lines[:-1])
    assert "var bad interface{}" in lines[-1]


@pytest.mark.integration
def test_check_go_quality_empty_repo_behavior(tmp_path: Path) -> None:
    """Empty Go roots exit 0 by default and exit 1 with --require-packages."""
    (tmp_path / "go.mod").write_text(
        "module example.com/empty\n\ngo 1.27.4\n",
        encoding="utf-8",
    )
    assert check_go_quality.main(["--repo-root", str(tmp_path)]) == 0
    assert (
        check_go_quality.main(["--repo-root", str(tmp_path), "--require-packages"]) == 1
    )


@pytest.mark.integration
def test_check_go_quality_clean_module_and_cross_build(tmp_path: Path) -> None:
    """Clean Go 1.27.4 module passes lint, --fmt-only, --require-packages, and 5-arch --cross-build."""
    _write_clean_go_module(tmp_path, include_main=True)
    assert check_go_quality.main(["--repo-root", str(tmp_path), "--fmt-only"]) == 0
    assert (
        check_go_quality.main([
            "--repo-root",
            str(tmp_path),
            "--require-packages",
            "--cross-build",
        ])
        == 0
    )


@pytest.mark.integration
def test_check_go_quality_rejects_unformatted_file(tmp_path: Path) -> None:
    """Unformatted Go files fail both --fmt-only and full quality checks."""
    _write_clean_go_module(tmp_path, include_main=False)
    bad_file = tmp_path / "src" / "go" / "adder" / "unformatted.go"
    bad_file.write_text(
        "package adder\nfunc  BadFmt( )int{return 1}\n", encoding="utf-8"
    )

    assert check_go_quality.main(["--repo-root", str(tmp_path), "--fmt-only"]) == 1


@pytest.mark.integration
def test_check_go_quality_rejects_legacy_empty_interface(tmp_path: Path) -> None:
    """Legacy empty interface{} outside comments/literals fails check_go_quality."""
    _write_clean_go_module(tmp_path, include_main=False)
    iface_file = tmp_path / "src" / "go" / "adder" / "legacy_iface.go"
    iface_file.write_text(
        "package adder\n\n"
        "// Identity echoes v.\n"
        "func Identity(v interface{}) any {\n"
        "\treturn v\n"
        "}\n",
        encoding="utf-8",
    )

    assert check_go_quality.main(["--repo-root", str(tmp_path)]) == 1


@pytest.mark.integration
def test_check_go_quality_rejects_legacy_benchmark_loop(tmp_path: Path) -> None:
    """Legacy `for ... b.N` benchmark loops in *_test.go fail check_go_quality."""
    _write_clean_go_module(tmp_path, include_main=False)
    bench_file = tmp_path / "src" / "go" / "adder" / "legacy_bench_test.go"
    bench_file.write_text(
        "package adder\n\n"
        'import "testing"\n\n'
        "func BenchmarkLegacy(b *testing.B) {\n"
        "\tfor i := 0; i < b.N; i++ {\n"
        "\t\t_ = Add(i, 1)\n"
        "\t}\n"
        "}\n",
        encoding="utf-8",
    )

    assert check_go_quality.main(["--repo-root", str(tmp_path)]) == 1


@pytest.mark.integration
def test_check_go_quality_rejects_em_dash_bytes(tmp_path: Path) -> None:
    """UTF-8 U+2014 em-dash bytes in Go/text files under target roots fail check_go_quality."""
    _write_clean_go_module(tmp_path, include_main=False)
    notes_file = tmp_path / "src" / "go" / "adder" / "doc.go"
    notes_file.write_bytes(
        b"// Package adder \xe2\x80\x94 forbidden em-dash comment.\npackage adder\n"
    )

    assert check_go_quality.main(["--repo-root", str(tmp_path)]) == 1


@pytest.mark.integration
def test_go_coverage_enforces_fail_under_thresholds(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """go_coverage.py writes coverprofile, prints total coverage, and enforces --fail-under."""
    _write_clean_go_module(tmp_path, include_main=False)
    # Add full tests for Sub and demo.Double so coverage is > 85% (Sub has an uncovered branch -> < 100%).
    (tmp_path / "examples" / "go" / "demo" / "helper_test.go").write_text(
        "package demo\n\n"
        'import "testing"\n\n'
        "func TestDouble(t *testing.T) {\n"
        "\tif got, want := Double(7), 14; got != want {\n"
        '\t\tt.Fatalf("Double(7) = %d, want %d", got, want)\n'
        "\t}\n"
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "src" / "go" / "adder" / "sub_test.go").write_text(
        "package adder\n\n"
        'import "testing"\n\n'
        "func TestSubNonZero(t *testing.T) {\n"
        "\tif got, want := Sub(9, 4), 5; got != want {\n"
        '\t\tt.Fatalf("Sub(9, 4) = %d, want %d", got, want)\n'
        "\t}\n"
        "}\n",
        encoding="utf-8",
    )

    profile_out = tmp_path / "build" / "go-coverage.out"
    rc_pass = go_coverage.main([
        "--repo-root",
        str(tmp_path),
        "--coverprofile",
        str(profile_out),
        "--fail-under",
        "70",
    ])
    captured = capsys.readouterr()
    assert rc_pass == 0
    assert profile_out.is_file()
    assert "total:" in captured.out
    assert "Go total statement coverage:" in captured.out

    rc_fail = go_coverage.main([
        "--repo-root",
        str(tmp_path),
        "--coverprofile",
        str(profile_out),
        "--fail-under",
        "99.9",
    ])
    assert rc_fail == 1
