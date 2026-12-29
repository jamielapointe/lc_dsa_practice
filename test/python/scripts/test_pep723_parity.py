"""Parity tests keeping PEP 723 inline script metadata aligned with ``pyproject.toml``.

Discovers every Python file under ``scripts/`` and ``notebooks/`` containing a
PEP 723 ``# /// script`` header, parses its embedded TOML block via stdlib
``tomllib``, and asserts that:

- ``requires-python`` matches ``[project].requires-python`` in ``pyproject.toml``.
- Every PEP 723 dependency declared in ``pyproject.toml`` (under
  ``[project].dependencies`` or any ``[dependency-groups]`` table) matches its
  exact version specifier string so standalone scripts and notebooks never
  silently drift behind the workspace manifest.
"""

import re
import tomllib
from pathlib import Path
from typing import cast

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
PEP723_SCAN_ROOTS = ("scripts", "notebooks")
MIN_EXPECTED_PEP723_FILES = 12

PEP723_BLOCK_RE = re.compile(
    r"(?m)^# /// (?P<type>[a-zA-Z0-9-]+)[ \t]*\r?\n"
    r"(?P<content>(?:^#(?:[ \t].*)?\r?\n)+)"
    r"^# ///[ \t]*$"
)
PEP508_REQ_RE = re.compile(
    r"^\s*(?P<name>[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)"
    r"(?:\[[^\]]+\])?"
    r"\s*(?P<spec>[^;#\s](?:[^;#]*[^;#\s])?)?"
    r"\s*(?:;.*)?$"
)
PEP503_NORMALIZE_RE = re.compile(r"[-_.]+")


def normalize_package_name(name: str) -> str:
    """Normalizes a Python distribution name according to PEP 503.

    Args:
        name: Raw package name from a PEP 508 requirement string.

    Returns:
        Lowercased distribution name with runs of ``-``, ``_``, and ``.``
        collapsed to a single hyphen.
    """
    return PEP503_NORMALIZE_RE.sub("-", name).lower()


def parse_requirement(raw_requirement: str) -> tuple[str, str]:
    """Splits a PEP 508 requirement into a normalized name and version specifier.

    Args:
        raw_requirement: Requirement string such as ``"cyclopts>=5.10.0"``.

    Returns:
        Tuple of ``(normalized_name, specifier)`` where ``specifier`` has
        internal whitespace collapsed around version operators.

    Raises:
        ValueError: If ``raw_requirement`` cannot be parsed as a valid PEP 508
            requirement or omits a version specifier.
    """
    match = PEP508_REQ_RE.match(raw_requirement)
    if match is None:
        msg = f"Invalid PEP 508 requirement string: {raw_requirement!r}"
        raise ValueError(msg)

    name = normalize_package_name(match.group("name"))
    raw_spec = match.group("spec")
    if raw_spec is None or not raw_spec.strip():
        msg = f"Requirement {raw_requirement!r} must include a version specifier"
        raise ValueError(msg)

    normalized_spec = "".join(raw_spec.split())
    return name, normalized_spec


def extract_pep723_metadata(source: str) -> dict[str, object] | None:
    """Extracts and parses the PEP 723 ``# /// script`` TOML block from Python source.

    Args:
        source: UTF-8 Python source text.

    Returns:
        Parsed TOML dictionary if a ``# /// script`` block is present, or
        ``None`` if the file contains no PEP 723 script block.

    Raises:
        ValueError: If multiple ``# /// script`` blocks exist or the embedded
            TOML cannot be parsed.
    """
    script_matches = [
        match
        for match in PEP723_BLOCK_RE.finditer(source)
        if match.group("type") == "script"
    ]
    if not script_matches:
        return None
    if len(script_matches) > 1:
        msg = f"Expected at most one '# /// script' block, found {len(script_matches)}"
        raise ValueError(msg)

    raw_lines = script_matches[0].group("content").splitlines()
    toml_lines: list[str] = []
    for line in raw_lines:
        if line.startswith("# "):
            toml_lines.append(line[2:])
        elif line == "#":
            toml_lines.append("")
        elif line.startswith("#"):
            toml_lines.append(line[1:])
        else:
            msg = f"Malformed PEP 723 comment line: {line!r}"
            raise ValueError(msg)

    toml_text = "\n".join(toml_lines)
    try:
        parsed = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError as err:
        msg = f"Invalid TOML inside PEP 723 script metadata: {err}"
        raise ValueError(msg) from err
    return cast("dict[str, object]", parsed)


def load_pyproject_specifiers(
    pyproject_path: Path,
) -> tuple[str, dict[str, str]]:
    """Loads ``requires-python`` and dependency specifiers from ``pyproject.toml``.

    Collects requirements from ``[project].dependencies`` and every list under
    ``[dependency-groups]``, ignoring ``{ include-group = ... }`` entries.

    Args:
        pyproject_path: Path to the repository ``pyproject.toml`` manifest.

    Returns:
        Tuple of ``(requires_python, specifiers_by_package)`` mapping PEP 503
        normalized package names to their exact version specifier strings.

    Raises:
        ValueError: If expected manifest tables are missing or contradictory
            specifiers exist for the same package across sections.
    """
    raw = cast(
        "dict[str, object]",
        tomllib.loads(pyproject_path.read_text(encoding="utf-8")),
    )
    project_obj = raw.get("project")
    if not isinstance(project_obj, dict):
        msg = f"{pyproject_path} missing [project] table"
        raise ValueError(msg)
    project = cast("dict[str, object]", project_obj)

    requires_python = project.get("requires-python")
    if not isinstance(requires_python, str) or not requires_python.strip():
        msg = f"{pyproject_path} missing [project].requires-python"
        raise ValueError(msg)

    project_deps = project.get("dependencies", [])
    if not isinstance(project_deps, list):
        msg = f"{pyproject_path} [project].dependencies must be a list"
        raise ValueError(msg)
    raw_requirements: list[str] = [
        item for item in cast("list[object]", project_deps) if isinstance(item, str)
    ]

    dep_groups_obj = raw.get("dependency-groups", {})
    if isinstance(dep_groups_obj, dict):
        dep_groups = cast("dict[object, object]", dep_groups_obj)
        for group_items in dep_groups.values():
            if not isinstance(group_items, list):
                continue
            raw_requirements.extend(
                item
                for item in cast("list[object]", group_items)
                if isinstance(item, str)
            )

    specifiers: dict[str, str] = {}
    for req in raw_requirements:
        pkg_name, spec = parse_requirement(req)
        existing = specifiers.get(pkg_name)
        if existing is not None and existing != spec:
            msg = (
                f"Conflicting specifiers for {pkg_name!r} in {pyproject_path}: "
                f"{existing!r} vs {spec!r}"
            )
            raise ValueError(msg)
        specifiers[pkg_name] = spec

    return requires_python.strip(), specifiers


def discover_pep723_files(repo_root: Path = REPO_ROOT) -> list[Path]:
    """Discovers all Python files with ``# /// script`` headers in tracked script dirs.

    Args:
        repo_root: Repository root directory.

    Returns:
        Deterministically sorted list of Python files under ``scripts/`` and
        ``notebooks/`` containing a PEP 723 ``# /// script`` block.
    """
    discovered: list[Path] = []
    for root_name in PEP723_SCAN_ROOTS:
        scan_dir = repo_root / root_name
        if not scan_dir.is_dir():
            continue
        for py_file in sorted(scan_dir.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            text = py_file.read_text(encoding="utf-8")
            if "# /// script" in text:
                discovered.append(py_file)
    return discovered


def check_pep723_file_parity(
    script_path: Path,
    expected_requires_python: str,
    pyproject_specifiers: dict[str, str],
) -> list[str]:
    """Checks a single PEP 723 script's metadata against ``pyproject.toml``.

    Args:
        script_path: Path to a Python file with ``# /// script`` metadata.
        expected_requires_python: Expected ``requires-python`` value from
            ``pyproject.toml``.
        pyproject_specifiers: Mapping from normalized package names to expected
            version specifiers in ``pyproject.toml``.

    Returns:
        List of human-readable drift error messages (empty when fully aligned).
    """
    errors: list[str] = []
    metadata = extract_pep723_metadata(script_path.read_text(encoding="utf-8"))
    if metadata is None:
        return [
            f"{script_path}: '# /// script' marker found without valid closing block"
        ]

    script_py = metadata.get("requires-python")
    if script_py != expected_requires_python:
        errors.append(
            f"requires-python drift: {script_py!r} != {expected_requires_python!r}"
        )

    deps_obj = metadata.get("dependencies")
    if not isinstance(deps_obj, list):
        errors.append("PEP 723 'dependencies' must be a list of requirement strings")
        return errors

    for entry in cast("list[object]", deps_obj):
        if not isinstance(entry, str):
            errors.append(f"Non-string PEP 723 dependency entry: {entry!r}")
            continue
        pkg_name, actual_spec = parse_requirement(entry)
        expected_spec = pyproject_specifiers.get(pkg_name)
        if expected_spec is not None and actual_spec != expected_spec:
            errors.append(
                f"{pkg_name}: PEP 723 has {actual_spec!r}, "
                f"pyproject.toml has {expected_spec!r}"
            )

    return errors


def _relative_repo_id(path: Path) -> str:
    """Formats a repository-relative pytest parametrization identifier.

    Args:
        path: Absolute path inside ``REPO_ROOT``.

    Returns:
        POSIX-formatted relative path string.
    """
    return path.relative_to(REPO_ROOT).as_posix()


@pytest.mark.unit
class TestRepositoryPep723Parity:
    """Verifies live PEP 723 scripts and notebooks stay synced with ``pyproject.toml``."""

    def test_discovers_expected_pep723_files(self) -> None:
        """Verify PEP 723 discovery finds all tracked script and notebook headers."""
        discovered = discover_pep723_files()
        assert len(discovered) >= MIN_EXPECTED_PEP723_FILES, (
            f"Expected at least {MIN_EXPECTED_PEP723_FILES} PEP 723 files under "
            f"{PEP723_SCAN_ROOTS}, found {len(discovered)}"
        )

    @pytest.mark.parametrize(
        "script_path",
        discover_pep723_files(),
        ids=_relative_repo_id,
    )
    def test_pep723_dependencies_match_pyproject(self, script_path: Path) -> None:
        """Verify each PEP 723 file matches ``pyproject.toml`` Python and dep floors."""
        expected_py, pyproject_specs = load_pyproject_specifiers(PYPROJECT_PATH)
        errors = check_pep723_file_parity(script_path, expected_py, pyproject_specs)
        assert not errors, (
            f"PEP 723 drift in {_relative_repo_id(script_path)}:\n"
            + "\n".join(f"  - {err}" for err in errors)
        )


@pytest.mark.unit
class TestPep723ParserBoundaryCases:
    """Unit tests covering PEP 723 parsing and drift-detection boundary cases."""

    def test_extracts_metadata_after_shebang(self) -> None:
        """Verify extractor parses valid PEP 723 blocks preceded by a shebang."""
        source = (
            "#!/usr/bin/env python3\n"
            "# /// script\n"
            '# requires-python = ">=3.15"\n'
            "# dependencies = [\n"
            '#     "cyclopts>=5.10.0",\n'
            "# ]\n"
            "# ///\n"
            '"""Demo script."""\n'
        )
        metadata = extract_pep723_metadata(source)
        assert metadata == {
            "requires-python": ">=3.15",
            "dependencies": ["cyclopts>=5.10.0"],
        }

    def test_returns_none_without_script_block(self) -> None:
        """Return None when a Python file contains no PEP 723 block."""
        assert extract_pep723_metadata('"""Plain module."""\nimport sys\n') is None

    def test_rejects_malformed_toml_inside_pep723_block(self) -> None:
        """Raise ValueError on invalid TOML inside a ``# /// script`` block."""
        bad_source = '# /// script\n# dependencies = ["cyclopts>=5.10.0"\n# ///\n'
        with pytest.raises(ValueError, match="Invalid TOML"):
            extract_pep723_metadata(bad_source)

    def test_detects_drifted_dependency_floor_and_normalizes_names(
        self,
        tmp_path: Path,
    ) -> None:
        """Detect specifier drift even across PEP 503 case/underscore variants."""
        script = tmp_path / "drifted.py"
        script.write_text(
            "# /// script\n"
            '# requires-python = ">=3.15"\n'
            "# dependencies = [\n"
            '#     "Arviz_Base>=1.3.1",\n'
            '#     "cyclopts>=5.10.0",\n'
            "# ]\n"
            "# ///\n",
            encoding="utf-8",
        )
        errors = check_pep723_file_parity(
            script,
            ">=3.15",
            {"arviz-base": ">=1.4.0", "cyclopts": ">=5.10.0"},
        )
        assert len(errors) == 1
        assert "arviz-base" in errors[0]
        assert ">=1.3.1" in errors[0]
        assert ">=1.4.0" in errors[0]

    def test_load_pyproject_skips_include_group_entries(self, tmp_path: Path) -> None:
        """Verify ``{ include-group = ... }`` entries in dependency-groups are ignored."""
        manifest = tmp_path / "pyproject.toml"
        manifest.write_text(
            "[project]\n"
            'name = "demo"\n'
            'requires-python = ">=3.15"\n'
            'dependencies = ["cyclopts>=5.10.0"]\n\n'
            "[dependency-groups]\n"
            'dev = [{ include-group = "lint" }, "prek>=0.6.2"]\n'
            'lint = ["marimo>=0.26.1"]\n',
            encoding="utf-8",
        )
        requires_python, specs = load_pyproject_specifiers(manifest)
        assert requires_python == ">=3.15"
        assert specs == {
            "cyclopts": ">=5.10.0",
            "prek": ">=0.6.2",
            "marimo": ">=0.26.1",
        }
