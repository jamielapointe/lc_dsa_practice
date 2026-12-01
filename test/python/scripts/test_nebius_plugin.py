"""Validation suite for the Nebius workspace plugin (``.agents/plugins/nebius``).

Verifies repository compliance with Antigravity plugin packaging, skill frontmatter,
study-corpus hygiene, and ``nebius_prep`` package API invariants:
- ``.agents/plugins/nebius/plugin.json`` exists, parses as UTF-8 JSON without BOM,
  and uses only valid Antigravity top-level keys (``name == "nebius"``,
  ``logo == "assets/logo.svg"``, ``1 <= len(suggestedPrompts) <= 3``).
- ``assets/logo.svg`` and ``README.md`` exist and are non-empty.
- ``skills/nebius-coding-proctor/SKILL.md`` and ``skills/nebius-practice/SKILL.md``
  contain valid YAML frontmatter (``name``, ``description``) and non-empty bodies.
- ``skills/nebius-practice/references/*.md`` contains at least 2 Markdown files,
  each strictly under 1,000,000 bytes and free of ``data:image/`` base64 blobs.
- ``nebius_prep`` imports cleanly and exposes catalog, corpus, lab, and kata APIs.
"""

import importlib
import json
from pathlib import Path
from typing import cast

import pytest
import yaml

from nebius_prep.catalog import (
    language_support_note,
    list_problems,
    recommend_problems,
)
from nebius_prep.katas import generate_kata


REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
NEBIUS_PLUGIN_DIR = REPO_ROOT / ".agents" / "plugins" / "nebius"
PLUGIN_JSON_PATH = NEBIUS_PLUGIN_DIR / "plugin.json"
LOGO_SVG_PATH = NEBIUS_PLUGIN_DIR / "assets" / "logo.svg"
README_MD_PATH = NEBIUS_PLUGIN_DIR / "README.md"
SKILLS_DIR = NEBIUS_PLUGIN_DIR / "skills"
PRACTICE_REFERENCES_DIR = SKILLS_DIR / "nebius-practice" / "references"
NEBIUS_SRC_DIR = NEBIUS_PLUGIN_DIR / "src" / "nebius_prep"

UTF8_BOM = b"\xef\xbb\xbf"
MAX_REFERENCE_BYTES = 1_000_000
MIN_REFERENCE_FILES = 2
MAX_SUGGESTED_PROMPTS = 3

VALID_PLUGIN_JSON_KEYS = frozenset({
    "author",
    "description",
    "disabled",
    "displayName",
    "homepage",
    "logo",
    "name",
    "repository",
    "suggestedPrompts",
    "version",
})
EXPECTED_SKILLS = ("nebius-coding-proctor", "nebius-practice")
EXPECTED_NEBIUS_SUBMODULES = (
    "nebius_prep.catalog",
    "nebius_prep.cli",
    "nebius_prep.corpus",
    "nebius_prep.katas",
    "nebius_prep.labs",
    "nebius_prep.models",
)
EXPECTED_TOP_LEVEL_CALLABLES = (
    "build_mock_pair",
    "generate_kata",
    "generate_lab",
    "list_katas",
    "list_labs",
    "list_problems",
    "main",
    "recommend_problems",
    "scan_corpus",
    "select_mock_pair",
)


def _split_yaml_frontmatter(text: str) -> tuple[dict[str, object], str]:
    """Splits leading YAML frontmatter from a ``SKILL.md`` document.

    Args:
        text: Raw UTF-8 Markdown content of a skill file.

    Returns:
        Tuple of ``(frontmatter_dict, markdown_body)``.

    Raises:
        ValueError: If frontmatter delimiters are missing or YAML is not a mapping.
    """
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        msg = "Skill file must begin with YAML frontmatter delimited by '---'"
        raise ValueError(msg)

    closing_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            closing_idx = idx
            break

    if closing_idx is None:
        msg = "YAML frontmatter opening '---' has no matching closing '---'"
        raise ValueError(msg)

    raw_yaml = "".join(lines[1:closing_idx])
    body = "".join(lines[closing_idx + 1 :])
    try:
        parsed: object = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as err:
        msg = f"Invalid YAML frontmatter: {err}"
        raise ValueError(msg) from err

    if not isinstance(parsed, dict):
        msg = "YAML frontmatter must deserialize to a mapping"
        raise ValueError(msg)

    raw_mapping = cast("dict[object, object]", parsed)
    mapping: dict[str, object] = {}
    for key, value in raw_mapping.items():
        if not isinstance(key, str):
            msg = f"YAML frontmatter key must be a string (got {type(key).__name__})"
            raise ValueError(msg)
        mapping[key] = value
    return mapping, body


def _validate_plugin_manifest(raw_bytes: bytes) -> dict[str, object]:
    """Validates raw bytes of an Antigravity ``plugin.json`` manifest.

    Args:
        raw_bytes: Raw file bytes read from ``plugin.json``.

    Returns:
        Parsed manifest dictionary.

    Raises:
        ValueError: If JSON parsing fails or manifest invariants are violated.
    """
    if raw_bytes.startswith(UTF8_BOM):
        msg = "plugin.json must not start with a UTF-8 BOM"
        raise ValueError(msg)

    try:
        parsed: object = json.loads(raw_bytes.decode("utf-8"))
    except json.JSONDecodeError as err:
        msg = f"plugin.json is not valid JSON: {err}"
        raise ValueError(msg) from err

    if not isinstance(parsed, dict):
        msg = "plugin.json root value must be a JSON object"
        raise ValueError(msg)

    manifest = cast("dict[str, object]", parsed)
    unknown_keys = sorted(set(manifest) - VALID_PLUGIN_JSON_KEYS)
    if unknown_keys:
        msg = f"Unsupported Antigravity plugin.json keys: {unknown_keys}"
        raise ValueError(msg)

    if manifest.get("name") != "nebius":
        msg = f"Expected plugin name 'nebius', got {manifest.get('name')!r}"
        raise ValueError(msg)

    description = manifest.get("description")
    if not isinstance(description, str) or not description.strip():
        msg = "plugin.json must define a non-empty string 'description'"
        raise ValueError(msg)

    if manifest.get("logo") != "assets/logo.svg":
        msg = f"Expected logo 'assets/logo.svg', got {manifest.get('logo')!r}"
        raise ValueError(msg)

    prompts = manifest.get("suggestedPrompts")
    if not isinstance(prompts, list):
        msg = "suggestedPrompts must be a list containing 1 to 3 non-empty strings"
        raise ValueError(msg)

    prompt_items = cast("list[object]", prompts)
    if not (1 <= len(prompt_items) <= MAX_SUGGESTED_PROMPTS):
        msg = "suggestedPrompts must be a list containing 1 to 3 non-empty strings"
        raise ValueError(msg)
    if any(not isinstance(item, str) or not item.strip() for item in prompt_items):
        msg = "Every entry in suggestedPrompts must be a non-empty string"
        raise ValueError(msg)

    return manifest


def _validate_reference_markdown(path: Path) -> None:
    """Validates size and base64-hygiene invariants for one reference Markdown file.

    Args:
        path: Path to a Markdown reference document.

    Raises:
        ValueError: If the file is empty, >= 1,000,000 bytes, or embeds ``data:image/``.
    """
    raw_bytes = path.read_bytes()
    if not raw_bytes:
        msg = f"Reference file must not be empty: {path}"
        raise ValueError(msg)

    if len(raw_bytes) >= MAX_REFERENCE_BYTES:
        msg = (
            f"Reference file {path.name} ({len(raw_bytes)} bytes) exceeds "
            f"{MAX_REFERENCE_BYTES}-byte limit"
        )
        raise ValueError(msg)

    text = raw_bytes.decode("utf-8")
    if "data:image/" in text.lower():
        msg = f"Reference file {path.name} contains disallowed data:image/ base64 blob"
        raise ValueError(msg)


@pytest.mark.unit
class TestNebiusPluginBundle:
    """Verifies live ``.agents/plugins/nebius`` bundle structure and Python APIs."""

    def test_plugin_json_contract(self) -> None:
        """Verify plugin.json exists, parses cleanly, and satisfies schema rules."""
        assert PLUGIN_JSON_PATH.is_file(), f"Missing {PLUGIN_JSON_PATH}"
        manifest = _validate_plugin_manifest(PLUGIN_JSON_PATH.read_bytes())
        assert manifest["name"] == "nebius"
        assert manifest["logo"] == "assets/logo.svg"

    def test_logo_and_readme_exist_and_non_empty(self) -> None:
        """Verify assets/logo.svg and README.md exist and have non-empty content."""
        assert LOGO_SVG_PATH.is_file(), f"Missing {LOGO_SVG_PATH}"
        logo_text = LOGO_SVG_PATH.read_text(encoding="utf-8").strip()
        assert logo_text, "assets/logo.svg must be non-empty"
        assert "<svg" in logo_text, "assets/logo.svg must contain an <svg> element"

        assert README_MD_PATH.is_file(), f"Missing {README_MD_PATH}"
        readme_text = README_MD_PATH.read_text(encoding="utf-8").strip()
        assert readme_text, "Plugin README.md must be non-empty"

    @pytest.mark.parametrize("skill_name", EXPECTED_SKILLS)
    def test_skills_have_valid_frontmatter_and_bodies(self, skill_name: str) -> None:
        """Verify each Nebius SKILL.md has valid YAML frontmatter and body text."""
        skill_path = SKILLS_DIR / skill_name / "SKILL.md"
        assert skill_path.is_file(), f"Missing skill file: {skill_path}"

        raw_bytes = skill_path.read_bytes()
        assert not raw_bytes.startswith(UTF8_BOM), f"UTF-8 BOM disallowed: {skill_path}"

        frontmatter, body = _split_yaml_frontmatter(raw_bytes.decode("utf-8"))
        name = frontmatter.get("name")
        description = frontmatter.get("description")

        assert isinstance(name, str), (
            f"{skill_path} frontmatter 'name' must be a string"
        )
        assert name.strip(), f"{skill_path} frontmatter 'name' must be non-empty"
        assert name == skill_name, (
            f"Expected {skill_path} frontmatter name {skill_name!r}, got {name!r}"
        )
        assert isinstance(description, str), (
            f"{skill_path} frontmatter 'description' must be a string"
        )
        assert description.strip(), (
            f"{skill_path} frontmatter must define a non-empty 'description'"
        )
        assert body.strip(), f"{skill_path} Markdown body must be non-empty"

    def test_practice_references_are_modular_bounded_and_base64_free(self) -> None:
        """Verify references/*.md count, < 1 MB size cap, and zero data:image/ blobs."""
        assert PRACTICE_REFERENCES_DIR.is_dir(), f"Missing {PRACTICE_REFERENCES_DIR}"
        reference_files = sorted(PRACTICE_REFERENCES_DIR.glob("*.md"))
        assert len(reference_files) >= MIN_REFERENCE_FILES, (
            f"Expected at least {MIN_REFERENCE_FILES} reference .md files in "
            f"{PRACTICE_REFERENCES_DIR}, found {len(reference_files)}"
        )
        for ref_path in reference_files:
            _validate_reference_markdown(ref_path)

    def test_nebius_prep_package_imports_and_exposes_domain_apis(self) -> None:
        """Verify nebius_prep ships py.typed and exposes catalog/corpus/lab/kata APIs."""
        py_typed = NEBIUS_SRC_DIR / "py.typed"
        assert py_typed.is_file(), f"Missing PEP 561 marker: {py_typed}"

        pkg = importlib.import_module("nebius_prep")
        assert pkg.__file__ is not None

        for api_name in EXPECTED_TOP_LEVEL_CALLABLES:
            attr = getattr(pkg, api_name, None)
            assert callable(attr), f"nebius_prep.{api_name} must be exported & callable"

        for mod_name in EXPECTED_NEBIUS_SUBMODULES:
            module = importlib.import_module(mod_name)
            public_callables = [
                attr_name
                for attr_name, attr_val in vars(module).items()
                if not attr_name.startswith("_") and callable(attr_val)
            ]
            assert public_callables, (
                f"Expected {mod_name} to expose public callable/class APIs"
            )

    def test_nebius_catalog_supports_premium_and_go_127(self, tmp_path: Path) -> None:
        """Verify catalog exposes Free + LeetCode Premium problems and Go 1.27+ target."""
        all_problems = list_problems()
        free_problems = list_problems(include_paid=False)
        paid_ids = {item.frontend_id for item in all_problems if item.is_paid_only}

        assert len(free_problems) >= 36
        assert len(paid_ids) >= 15
        assert {253, 269, 362, 1242}.issubset(paid_ids)
        assert all(not item.is_paid_only for item in free_problems)
        assert any(item.is_paid_only for item in recommend_problems(count=5))
        assert all(
            not item.is_paid_only
            for item in recommend_problems(count=5, include_paid=False)
        )
        assert "Go 1.27+" in language_support_note("go")
        bundle = generate_kata(
            "fencing-token-cas-lease",
            language="go",
            output_dir=tmp_path,
        )
        go_mod = (bundle.output_dir / "go.mod").read_text(encoding="utf-8")
        assert "go 1.27" in go_mod


@pytest.mark.unit
class TestNebiusValidatorHelpers:
    """Unit tests exercising failure modes of the Nebius plugin validators."""

    def test_rejects_unknown_plugin_json_keys(self) -> None:
        """Reject unrecognized top-level keys in plugin.json."""
        payload = json.dumps({
            "name": "nebius",
            "description": "Nebius prep plugin.",
            "logo": "assets/logo.svg",
            "suggestedPrompts": ["Run Round 2 mock"],
            "unknownField": True,
        }).encode("utf-8")
        with pytest.raises(ValueError, match=r"Unsupported Antigravity plugin\.json"):
            _validate_plugin_manifest(payload)

    def test_rejects_more_than_three_suggested_prompts(self) -> None:
        """Reject suggestedPrompts lists exceeding Antigravity's 3-prompt limit."""
        payload = json.dumps({
            "name": "nebius",
            "description": "Nebius prep plugin.",
            "logo": "assets/logo.svg",
            "suggestedPrompts": ["p1", "p2", "p3", "p4"],
        }).encode("utf-8")
        with pytest.raises(ValueError, match="suggestedPrompts"):
            _validate_plugin_manifest(payload)

    def test_rejects_embedded_data_image_blob(self, tmp_path: Path) -> None:
        """Reject reference Markdown files containing embedded base64 images."""
        bad_ref = tmp_path / "bloated.md"
        bad_ref.write_text(
            "# Heading\n\n[image1]: <data:image/png;base64,iVBORw0KGgo=>\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="data:image/"):
            _validate_reference_markdown(bad_ref)
