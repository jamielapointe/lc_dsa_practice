"""Validation suite for Google Antigravity workspace customizations and AGENTS.md.

Verifies repository compliance with Google Antigravity rule discovery, skill
frontmatter, negative triggers, reference-shard byte budgets, glob portability,
inline-include expansion, and retired track hygiene:
- Root ``AGENTS.md`` has no YAML frontmatter, stays under the 10,000-byte target
  (and well below the 24,000-byte hard cap), references root ``LICENSE``, and
  aligns with global ``mimir-agent-kit/rules/AGENTS.md`` on ``github-mcp-server``
  primary / ``gh`` CLI partner boundaries (no ``"Never use gh"`` contradiction).
- ``.agents/rules/`` is a flat 1-level directory with ``.agents/rules/go.md``
  and ``.agents/plugins/nebius`` absent.
- No subfolder ``AGENTS.md`` or ``GEMINI.md`` files exist below workspace root.
- Every ``.agents/rules/*.md`` file has valid YAML frontmatter, a valid ``trigger``,
  required ``description`` / ``globs`` fields, portable comma-separated globs without
  brace expansion, and expanded byte size strictly under 24,000 bytes.
- Every ``.agents/**/SKILL.md`` file has valid YAML frontmatter (``name`` matching
  parent directory, non-empty ``description``), an explicit case-insensitive
  ``"Do NOT use for..."`` or ``"Don't use for..."`` negative trigger in
  ``description``, and expanded byte size strictly under 14,000 bytes (within the
  24,000-byte hard Antigravity cap).
- Every ``.agents/**/references/**/*.md`` shard is strictly under 20,000 bytes.
"""

import re
from pathlib import Path
from typing import cast

import pytest
import yaml

from scripts.ci.check_agentic_hygiene import (
    DEFAULT_IGNORED_DIRS,
    EVG003_TOOL_PIN_RE,
    KNOWN_PIXI_EXECUTABLES,
    Finding,
    HygieneCode,
    scan_evergreen_and_secrets,
)


REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
AGENTS_MD_PATH = REPO_ROOT / "AGENTS.md"
AGENTS_DIR = REPO_ROOT / ".agents"
RULES_DIR = AGENTS_DIR / "rules"

ANTIGRAVITY_MAX_BYTES = 24_000
AGENTS_MD_TARGET_MAX_BYTES = 10_000
AGENTS_MD_MIN_HEADROOM_BYTES = 1_024
SKILL_MD_TARGET_MAX_BYTES = 14_000
REFERENCE_SHARD_MAX_BYTES = 20_000
UTF8_BOM = b"\xef\xbb\xbf"

VALID_TRIGGERS = frozenset({"always_on", "model_decision", "glob", "manual"})
EXPECTED_RULE_FILES = frozenset({
    "benchmarks.md",
    "cpp-and-c23.md",
    "crubit-interop.md",
    "python.md",
    "rust.md",
    "spark-katas.md",
    "systems-engineering.md",
})
EPHEMERAL_AGENTS_SUBDIRS = frozenset({
    "scratch",
    "swarm",
    "teamwork",
    "tmp",
    "workflows",
})
NEGATIVE_TRIGGER_SUBSTRINGS = ("do not use for", "don't use for")
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SUBFOLDER_RULE_SCAN_ROOTS = (
    "src",
    "test",
    "examples",
    "benchmarks",
    "docs",
    "notebooks",
    "scripts",
)
SUBFOLDER_RULE_NAMES = frozenset({"AGENTS.md", "GEMINI.md"})
FENCED_CODE_BLOCK_RE = re.compile(r"(?m)^```.*?^```[ \t]*$", re.DOTALL)
INLINE_CODE_SPAN_RE = re.compile(r"`[^`\n]+`")
INLINE_INCLUDE_RE = re.compile(r"@\[[^\]]*\]\(([^)]+)\)")


def _is_ephemeral_agents_path(path: Path) -> bool:
    """Checks whether ``path`` lies under an untracked/ephemeral ``.agents/`` folder.

    Args:
        path: Candidate path inside ``.agents/``.

    Returns:
        ``True`` if the immediate ``.agents/<subdir>`` segment is ephemeral.
    """
    rel_parts = path.relative_to(AGENTS_DIR).parts
    return bool(rel_parts) and rel_parts[0] in EPHEMERAL_AGENTS_SUBDIRS


def _discover_skill_files() -> list[Path]:
    """Discovers all active ``.agents/**/SKILL.md`` files in deterministic order.

    Returns:
        Sorted list of ``SKILL.md`` paths under ``.agents/``.
    """
    if not AGENTS_DIR.is_dir():
        return []
    return sorted(
        path
        for path in AGENTS_DIR.rglob("SKILL.md")
        if not _is_ephemeral_agents_path(path)
    )


def _discover_reference_files() -> list[Path]:
    """Discovers all ``.agents/**/references/**/*.md`` shards in deterministic order.

    Returns:
        Sorted list of Markdown reference shard paths under ``.agents/``.
    """
    if not AGENTS_DIR.is_dir():
        return []
    return sorted(
        path
        for path in AGENTS_DIR.rglob("*.md")
        if not _is_ephemeral_agents_path(path)
        and "references" in path.relative_to(AGENTS_DIR).parts
    )


def _relative_repo_id(path: Path) -> str:
    """Formats a repository-relative pytest parametrization identifier.

    Args:
        path: Absolute path inside ``REPO_ROOT``.

    Returns:
        POSIX-formatted relative path string.
    """
    return path.relative_to(REPO_ROOT).as_posix()


def _split_frontmatter(text: str) -> tuple[dict[str, object] | None, str]:
    """Splits optional leading YAML frontmatter from Markdown body text.

    Args:
        text: UTF-8 Markdown document text.

    Returns:
        Tuple of ``(frontmatter_mapping, body_text)`` where ``frontmatter_mapping``
        is ``None`` if the document does not start with ``---`` frontmatter.

    Raises:
        ValueError: If frontmatter is unclosed or does not parse as a YAML mapping.
    """
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return None, text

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


def _resolve_inline_include(
    raw_target: str,
    base_dir: Path,
    seen: frozenset[Path],
) -> str:
    """Resolves and recursively expands a single ``@[label](path)`` include.

    Args:
        raw_target: Target path string extracted from ``@[label](path)``.
        base_dir: Directory used to resolve relative include paths.
        seen: Set of already-visited resolved paths to prevent include cycles.

    Returns:
        Expanded Markdown body of the included file (with frontmatter stripped).

    Raises:
        FileNotFoundError: If the included target file does not exist.
        ValueError: If a cyclic include is detected.
    """
    target_path = Path(raw_target)
    if not target_path.is_absolute():
        target_path = (base_dir / target_path).resolve()
    if target_path in seen:
        msg = f"Cyclic inline include detected: {target_path}"
        raise ValueError(msg)
    if not target_path.is_file():
        msg = f"Inline include target does not exist: {raw_target}"
        raise FileNotFoundError(msg)
    included_text = target_path.read_text(encoding="utf-8")
    _, included_body = _split_frontmatter(included_text)
    return _expand_inline_includes(
        included_body,
        target_path.parent,
        seen=seen | {target_path},
    )


def _expand_inline_includes(
    text: str,
    base_dir: Path,
    *,
    seen: frozenset[Path] = frozenset(),
) -> str:
    """Expands Antigravity ``@[label](path)`` inline file includes recursively.

    Mirrors Antigravity's pre-cap expansion behavior by stripping frontmatter from
    included files and guarding against cycles.

    Args:
        text: Raw Markdown text potentially containing ``@[label](path)`` directives.
        base_dir: Directory used to resolve relative include paths.
        seen: Set of already-visited resolved paths to prevent include cycles.

    Returns:
        Markdown text with all active inline includes outside code blocks/spans
        replaced by their body contents.
    """
    preserved_spans: list[str] = []

    def _stash(match: re.Match[str]) -> str:
        placeholder = f"\x00CODE_SPAN_{len(preserved_spans)}\x00"
        preserved_spans.append(match.group(0))
        return placeholder

    masked = FENCED_CODE_BLOCK_RE.sub(_stash, text)
    masked = INLINE_CODE_SPAN_RE.sub(_stash, masked)
    expanded = INLINE_INCLUDE_RE.sub(
        lambda match: _resolve_inline_include(
            match.group(1).strip(),
            base_dir,
            seen,
        ),
        masked,
    )
    for idx, original in enumerate(preserved_spans):
        expanded = expanded.replace(f"\x00CODE_SPAN_{idx}\x00", original)
    return expanded


def _validate_glob_field(raw_globs: object) -> list[str]:
    """Validates an Antigravity ``globs`` frontmatter value.

    Args:
        raw_globs: Parsed YAML value of ``globs`` (or ``glob``).

    Returns:
        List of stripped non-empty glob patterns.

    Raises:
        ValueError: If ``raw_globs`` is missing, empty, or uses brace expansion.
    """
    if not isinstance(raw_globs, str) or not raw_globs.strip():
        msg = "glob-triggered rule must define a non-empty string 'globs' field"
        raise ValueError(msg)

    patterns = [part.strip() for part in raw_globs.split(",")]
    if not patterns or any(not pattern for pattern in patterns):
        msg = f"Invalid empty pattern in globs string: {raw_globs!r}"
        raise ValueError(msg)

    for pattern in patterns:
        if "{" in pattern or "}" in pattern:
            msg = (
                f"Brace expansion is disallowed in Antigravity rule globs for "
                f"portability: {pattern!r}"
            )
            raise ValueError(msg)

    return patterns


def _validate_rule_document(
    content: bytes,
    base_dir: Path,
) -> dict[str, object]:
    """Validates a Google Antigravity ``.agents/rules/*.md`` document.

    Args:
        content: Raw file bytes of the rule document.
        base_dir: Parent directory for resolving any ``@[label](path)`` includes.

    Returns:
        Validated frontmatter dictionary.

    Raises:
        ValueError: If any Google Antigravity rule invariant is violated.
    """
    if content.startswith(UTF8_BOM):
        msg = "Rule file must not contain a UTF-8 BOM"
        raise ValueError(msg)

    if len(content) >= ANTIGRAVITY_MAX_BYTES:
        msg = (
            f"Rule file size ({len(content)} bytes) must be strictly less than "
            f"{ANTIGRAVITY_MAX_BYTES} bytes"
        )
        raise ValueError(msg)

    text = content.decode("utf-8")
    frontmatter, _ = _split_frontmatter(text)
    if frontmatter is None:
        msg = "Rule file must begin with YAML frontmatter delimited by '---'"
        raise ValueError(msg)

    trigger = frontmatter.get("trigger")
    if not isinstance(trigger, str) or trigger not in VALID_TRIGGERS:
        msg = f"Invalid trigger {trigger!r}; expected one of {sorted(VALID_TRIGGERS)}"
        raise ValueError(msg)

    description = frontmatter.get("description")
    if not isinstance(description, str) or not description.strip():
        msg = "Rule frontmatter must include a non-empty string 'description'"
        raise ValueError(msg)

    if trigger == "glob":
        raw_globs = frontmatter.get("globs", frontmatter.get("glob"))
        _validate_glob_field(raw_globs)

    expanded_bytes = len(_expand_inline_includes(text, base_dir).encode("utf-8"))
    if expanded_bytes >= ANTIGRAVITY_MAX_BYTES:
        msg = (
            f"Expanded rule size ({expanded_bytes} bytes) exceeds "
            f"{ANTIGRAVITY_MAX_BYTES}-byte Antigravity limit"
        )
        raise ValueError(msg)

    return frontmatter


def _validate_skill_document(
    content: bytes,
    base_dir: Path,
    *,
    expected_name: str | None = None,
    max_target_bytes: int = SKILL_MD_TARGET_MAX_BYTES,
) -> dict[str, object]:
    """Validates a Google Antigravity ``SKILL.md`` document and negative trigger.

    Args:
        content: Raw file bytes of ``SKILL.md``.
        base_dir: Skill directory for resolving ``@[label](path)`` includes.
        expected_name: Optional expected ``name`` matching the parent directory.
        max_target_bytes: Repository per-skill byte ceiling (must be ``<= 24,000``).

    Returns:
        Validated frontmatter dictionary.

    Raises:
        ValueError: If frontmatter, negative trigger, or byte budgets fail.
    """
    if content.startswith(UTF8_BOM):
        msg = "SKILL.md must not contain a UTF-8 BOM"
        raise ValueError(msg)

    if len(content) >= ANTIGRAVITY_MAX_BYTES:
        msg = (
            f"SKILL.md size ({len(content)} bytes) exceeds "
            f"{ANTIGRAVITY_MAX_BYTES}-byte hard Antigravity cap"
        )
        raise ValueError(msg)

    text = content.decode("utf-8")
    frontmatter, _ = _split_frontmatter(text)
    if frontmatter is None:
        msg = "SKILL.md must begin with YAML frontmatter delimited by '---'"
        raise ValueError(msg)

    name = frontmatter.get("name")
    if not isinstance(name, str) or not SKILL_NAME_RE.fullmatch(name):
        msg = f"SKILL.md frontmatter 'name' must be lowercase hyphenated (got {name!r})"
        raise ValueError(msg)

    if expected_name is not None and name != expected_name:
        msg = f"SKILL.md name {name!r} must match directory {expected_name!r}"
        raise ValueError(msg)

    description = frontmatter.get("description")
    if not isinstance(description, str) or not description.strip():
        msg = "SKILL.md frontmatter must include a non-empty string 'description'"
        raise ValueError(msg)

    normalized_desc = " ".join(description.lower().split())
    if not any(token in normalized_desc for token in NEGATIVE_TRIGGER_SUBSTRINGS):
        msg = (
            f"SKILL.md ({name}) YAML 'description' must include an explicit "
            "'Do NOT use for...' or \"Don't use for...\" negative trigger"
        )
        raise ValueError(msg)

    expanded_bytes = len(_expand_inline_includes(text, base_dir).encode("utf-8"))
    if expanded_bytes >= ANTIGRAVITY_MAX_BYTES:
        msg = (
            f"Expanded SKILL.md size ({expanded_bytes} bytes) exceeds "
            f"{ANTIGRAVITY_MAX_BYTES}-byte hard Antigravity cap"
        )
        raise ValueError(msg)

    if expanded_bytes >= max_target_bytes:
        msg = (
            f"Expanded SKILL.md size ({expanded_bytes} bytes) must stay strictly "
            f"under {max_target_bytes} bytes via references/ sharding"
        )
        raise ValueError(msg)

    return frontmatter


def _validate_reference_shard(
    content: bytes,
    base_dir: Path,
) -> int:
    """Validates a ``.agents/**/references/**/*.md`` shard against the 20,000-byte cap.

    Args:
        content: Raw file bytes of the Markdown reference shard.
        base_dir: Parent directory for resolving any ``@[label](path)`` includes.

    Returns:
        Expanded UTF-8 byte count of the shard.

    Raises:
        ValueError: If a UTF-8 BOM is present or the shard is ``>= 20,000`` bytes.
    """
    if content.startswith(UTF8_BOM):
        msg = "Reference shard must not contain a UTF-8 BOM"
        raise ValueError(msg)

    if len(content) >= REFERENCE_SHARD_MAX_BYTES:
        msg = (
            f"Reference shard size ({len(content)} bytes) must be strictly less "
            f"than {REFERENCE_SHARD_MAX_BYTES} bytes"
        )
        raise ValueError(msg)

    text = content.decode("utf-8")
    expanded_bytes = len(_expand_inline_includes(text, base_dir).encode("utf-8"))
    if expanded_bytes >= REFERENCE_SHARD_MAX_BYTES:
        msg = (
            f"Expanded reference shard size ({expanded_bytes} bytes) must be "
            f"strictly less than {REFERENCE_SHARD_MAX_BYTES} bytes"
        )
        raise ValueError(msg)
    return expanded_bytes


@pytest.mark.unit
class TestRepositoryAgentRules:
    """Verifies live repository AGENTS.md, rules, skills, and reference shards."""

    def test_agents_md_has_no_frontmatter_and_respects_budget(self) -> None:
        """Verify root AGENTS.md is plain Markdown under 10,000 B (and < 24,000 B)."""
        assert AGENTS_MD_PATH.is_file(), "Root AGENTS.md must exist"
        raw_bytes = AGENTS_MD_PATH.read_bytes()
        assert not raw_bytes.startswith(UTF8_BOM), "AGENTS.md must not have a UTF-8 BOM"

        text = raw_bytes.decode("utf-8")
        frontmatter, _ = _split_frontmatter(text)
        assert frontmatter is None, "Root AGENTS.md must not contain YAML frontmatter"

        expanded_bytes = len(
            _expand_inline_includes(text, AGENTS_MD_PATH.parent).encode("utf-8")
        )
        assert expanded_bytes < ANTIGRAVITY_MAX_BYTES, (
            f"AGENTS.md expanded size ({expanded_bytes} bytes) exceeds "
            f"{ANTIGRAVITY_MAX_BYTES} bytes"
        )
        assert expanded_bytes < AGENTS_MD_TARGET_MAX_BYTES, (
            f"AGENTS.md expanded size ({expanded_bytes} bytes) exceeds "
            f"{AGENTS_MD_TARGET_MAX_BYTES}-byte always_on target"
        )
        headroom = ANTIGRAVITY_MAX_BYTES - expanded_bytes
        assert headroom >= AGENTS_MD_MIN_HEADROOM_BYTES, (
            f"AGENTS.md headroom ({headroom} bytes) is below "
            f"{AGENTS_MD_MIN_HEADROOM_BYTES} bytes"
        )

    def test_agents_md_aligns_github_mcp_gh_partner_and_mit_license(self) -> None:
        """Verify AGENTS.md resolves the 'Never use gh' conflict and cites MIT LICENSE."""
        text = AGENTS_MD_PATH.read_text(encoding="utf-8")
        lower_text = text.lower()
        assert "never use gh" not in lower_text, (
            "AGENTS.md must not contradict global mimir-agent-kit/rules/AGENTS.md "
            "with 'Never use gh'"
        )
        assert "github-mcp-server" in text
        assert "mimir-agent-kit_github" in text
        assert "--body-file -" in text
        assert "LICENSE" in text
        assert "MIT" in text

    def test_agents_md_documents_live_cooldowns_evergreen(self) -> None:
        """Verify AGENTS.md documents live Pixi 3d & Renovate 4d cooldowns cleanly."""
        text = AGENTS_MD_PATH.read_text(encoding="utf-8")
        assert "exclude-newer" in text
        assert "pypi-exclude-newer" in text
        assert "renovate.json5" in text
        assert "4 days" in text
        assert "2026-12-31" not in text
        assert "Pixi `exclude-newer` in #135" not in text

        findings: list[Finding] = []
        scan_evergreen_and_secrets(
            text,
            "AGENTS.md",
            findings,
            check_evg003=True,
        )
        assert not findings, f"AGENTS.md failed evergreen/secret hygiene: {findings!r}"

    def test_retired_go_rule_is_absent(self) -> None:
        """Verify retired .agents/rules/go.md rule has been removed."""
        assert not (RULES_DIR / "go.md").exists(), (
            ".agents/rules/go.md must not exist after Go track pruning"
        )

    def test_retired_nebius_plugin_is_absent(self) -> None:
        """Verify retired .agents/plugins/nebius plugin directory does not exist."""
        assert not (AGENTS_DIR / "plugins" / "nebius").exists(), (
            ".agents/plugins/nebius must not exist after Nebius pruning"
        )

    def test_no_duplicate_skills_json_or_workspace_spark_safety_rule(self) -> None:
        """Verify F-9 remediations: no .agents/skills.json or duplicate spark-safety.md."""
        assert not (AGENTS_DIR / "skills.json").exists(), (
            ".agents/skills.json must not exist alongside plugin.json discovery"
        )
        assert not (RULES_DIR / "spark-safety.md").exists(), (
            ".agents/rules/spark-safety.md must not duplicate global mimir-agent-kit"
        )

    def test_rules_directory_is_flat_one_level(self) -> None:
        """Verify .agents/rules/ contains only immediate .md files (no subdirs)."""
        assert RULES_DIR.is_dir(), ".agents/rules/ directory must exist"

        entries = sorted(RULES_DIR.iterdir())
        assert entries, ".agents/rules/ must contain at least one rule file"

        subdirs = [entry for entry in entries if entry.is_dir()]
        assert not subdirs, (
            f".agents/rules/ must be flat (no nested directories): {subdirs}"
        )

        non_markdown = [entry for entry in entries if entry.suffix != ".md"]
        assert not non_markdown, (
            f".agents/rules/ must contain only .md files: {non_markdown}"
        )

        actual_names = {entry.name for entry in entries}
        missing = EXPECTED_RULE_FILES - actual_names
        assert not missing, f"Missing expected rule files: {sorted(missing)}"

    def test_no_nested_subfolder_agents_or_gemini_md(self) -> None:
        """Verify no subfolder AGENTS.md or GEMINI.md files exist under workspace."""
        nested_files = [
            candidate
            for root_name in SUBFOLDER_RULE_SCAN_ROOTS
            if (REPO_ROOT / root_name).is_dir()
            for candidate in (REPO_ROOT / root_name).rglob("*.md")
            if candidate.name in SUBFOLDER_RULE_NAMES
        ]
        assert not nested_files, (
            "Antigravity does not auto-load subfolder AGENTS.md/GEMINI.md below "
            f"workspace root; move into .agents/rules/: {nested_files}"
        )

    def test_every_workspace_rule_passes_antigravity_contract(self) -> None:
        """Verify every .agents/rules/*.md satisfies frontmatter, globs, and limits."""
        rule_files = sorted(RULES_DIR.glob("*.md"))
        assert rule_files, "Expected at least one rule in .agents/rules/"

        for rule_path in rule_files:
            frontmatter = _validate_rule_document(
                rule_path.read_bytes(),
                rule_path.parent,
            )
            assert frontmatter["trigger"] in VALID_TRIGGERS

    def test_agents_md_indexes_every_workspace_rule(self) -> None:
        """Verify root AGENTS.md references every scoped rule in .agents/rules/."""
        agents_text = AGENTS_MD_PATH.read_text(encoding="utf-8")
        for rule_path in sorted(RULES_DIR.glob("*.md")):
            relative_ref = f".agents/rules/{rule_path.name}"
            assert relative_ref in agents_text, (
                f"AGENTS.md progressive-disclosure index must reference {relative_ref}"
            )

    def test_discovers_workspace_skills_and_references(self) -> None:
        """Verify skill and reference discovery finds active workspace files."""
        assert _discover_skill_files(), "Expected at least one .agents/**/SKILL.md"
        assert _discover_reference_files(), (
            "Expected at least one .agents/**/references/*.md shard"
        )

    @pytest.mark.parametrize(
        "skill_path",
        _discover_skill_files(),
        ids=_relative_repo_id,
    )
    def test_workspace_skill_passes_antigravity_contract(
        self,
        skill_path: Path,
    ) -> None:
        """Verify every .agents/**/SKILL.md is < 14,000 B (< 24,000 B) with negative trigger."""
        frontmatter = _validate_skill_document(
            skill_path.read_bytes(),
            skill_path.parent,
            expected_name=skill_path.parent.name,
        )
        assert frontmatter["name"] == skill_path.parent.name

    @pytest.mark.parametrize(
        "reference_path",
        _discover_reference_files(),
        ids=_relative_repo_id,
    )
    def test_skill_reference_shard_respects_budget(
        self,
        reference_path: Path,
    ) -> None:
        """Verify every .agents/**/references/**/*.md shard stays < 20,000 bytes."""
        expanded_bytes = _validate_reference_shard(
            reference_path.read_bytes(),
            reference_path.parent,
        )
        assert expanded_bytes < REFERENCE_SHARD_MAX_BYTES


@pytest.mark.unit
class TestAgentRuleValidatorBoundaryCases:
    """Unit tests covering edge cases and failure modes of customization validation."""

    def test_rejects_missing_frontmatter(self, tmp_path: Path) -> None:
        """Reject a rule file that omits YAML frontmatter."""
        with pytest.raises(ValueError, match="YAML frontmatter"):
            _validate_rule_document(b"# Missing frontmatter\n", tmp_path)

    def test_rejects_camelcase_or_unknown_trigger(self, tmp_path: Path) -> None:
        """Reject unrecognized or camelCase triggers that Antigravity discards."""
        doc = b"---\ntrigger: alwaysOn\ndescription: Invalid camelCase trigger.\n---\n\n# Body\n"
        with pytest.raises(ValueError, match="Invalid trigger"):
            _validate_rule_document(doc, tmp_path)

    def test_rejects_brace_expansion_in_globs(self, tmp_path: Path) -> None:
        """Reject glob brace expansion syntax such as ``{hpp,cpp}``."""
        doc = (
            b"---\n"
            b"trigger: glob\n"
            b"description: Non-portable glob.\n"
            b'globs: "src/**/*.{hpp,cpp}"\n'
            b"---\n\n# Body\n"
        )
        with pytest.raises(ValueError, match="Brace expansion"):
            _validate_rule_document(doc, tmp_path)

    def test_rejects_inline_include_overflowing_24000_bytes(
        self,
        tmp_path: Path,
    ) -> None:
        """Reject a small rule whose @[label](path) include exceeds 24,000 bytes."""
        large_file = tmp_path / "bloated.md"
        large_file.write_bytes(b"x" * ANTIGRAVITY_MAX_BYTES)
        doc = (
            b"---\n"
            b"trigger: model_decision\n"
            b"description: Pulls in oversized file.\n"
            b"---\n\n"
            b"@[bloat](bloated.md)\n"
        )
        with pytest.raises(ValueError, match="Expanded rule size"):
            _validate_rule_document(doc, tmp_path)

    def test_ignores_inline_include_syntax_inside_code_spans(
        self,
        tmp_path: Path,
    ) -> None:
        """Ignore literal ``@[label](path)`` examples inside Markdown code spans."""
        doc = (
            b"---\n"
            b"trigger: model_decision\n"
            b"description: Mentions include syntax in backticks.\n"
            b"---\n\n"
            b"Do not use `@[label](nonexistent.md)` to split rules.\n"
        )
        frontmatter = _validate_rule_document(doc, tmp_path)
        assert frontmatter["trigger"] == "model_decision"

    def test_rejects_utf8_bom_in_rule(self, tmp_path: Path) -> None:
        """Reject rule files prefixed with a UTF-8 BOM."""
        doc = (
            UTF8_BOM + b"---\ntrigger: manual\ndescription: BOM test.\n---\n\n# Body\n"
        )
        with pytest.raises(ValueError, match="UTF-8 BOM"):
            _validate_rule_document(doc, tmp_path)

    def test_rejects_skill_missing_negative_trigger(self, tmp_path: Path) -> None:
        """Reject a SKILL.md YAML description lacking 'Do NOT use for...'."""
        doc = (
            b"---\n"
            b"name: demo-skill\n"
            b"description: Scaffolds demo widgets when asked.\n"
            b"---\n\n# Demo\n"
        )
        with pytest.raises(ValueError, match="negative trigger"):
            _validate_skill_document(doc, tmp_path, expected_name="demo-skill")

    @pytest.mark.parametrize(
        "neg_phrase",
        [
            "Do NOT use for production deployments.",
            "Don't use for legacy Python 2 scripts.",
        ],
    )
    def test_accepts_skill_with_explicit_negative_triggers(
        self,
        tmp_path: Path,
        neg_phrase: str,
    ) -> None:
        """Accept both 'Do NOT use for...' and "Don't use for..." negative triggers."""
        doc = (
            f"---\nname: demo-skill\ndescription: Runs demo checks. {neg_phrase}\n---\n\n# Demo\n"
        ).encode()
        frontmatter = _validate_skill_document(
            doc,
            tmp_path,
            expected_name="demo-skill",
        )
        assert frontmatter["name"] == "demo-skill"

    def test_rejects_oversized_skill_and_reference_shard(self, tmp_path: Path) -> None:
        """Reject SKILL.md >= 14,000 B (or >= 24,000 B) and references/*.md >= 20,000 B."""
        skill_header = (
            b"---\n"
            b"name: bloated-skill\n"
            b"description: Runs checks. Do NOT use for unrelated work.\n"
            b"---\n\n"
        )
        bloated_skill = skill_header + b"x" * SKILL_MD_TARGET_MAX_BYTES
        with pytest.raises(ValueError, match=r"Expanded SKILL\.md size"):
            _validate_skill_document(
                bloated_skill,
                tmp_path,
                expected_name="bloated-skill",
            )

        hard_cap_skill = skill_header + b"x" * ANTIGRAVITY_MAX_BYTES
        with pytest.raises(ValueError, match="hard Antigravity cap"):
            _validate_skill_document(
                hard_cap_skill,
                tmp_path,
                expected_name="bloated-skill",
            )

        bloated_ref = b"# Oversized Reference\n\n" + b"y" * REFERENCE_SHARD_MAX_BYTES
        with pytest.raises(ValueError, match="Reference shard size"):
            _validate_reference_shard(bloated_ref, tmp_path)


@pytest.mark.unit
class TestAgenticHygieneToolchainGuards:
    """Verifies check_agentic_hygiene.py covers Pixi-hosted mise and decoupled CLIs."""

    def test_known_executables_and_ignored_dirs_cover_toolchain_clis(self) -> None:
        """Verify mise, tombi, and cargo-* CLIs and .mise dir are registered."""
        assert ".mise" in DEFAULT_IGNORED_DIRS
        expected_executables = {
            "mise",
            "tombi",
            "cargo-audit",
            "cargo-deny",
            "cargo-llvm-cov",
        }
        assert expected_executables <= KNOWN_PIXI_EXECUTABLES

    @pytest.mark.parametrize(
        "pinned_text",
        [
            "Install mise 2026.12.21 via Pixi.",
            "Format TOML with tombi >=1.12.10.",
            "Audit workflows with zizmor 1.33.1.",
            "Run cargo-audit 0.23.0 via mise.",
            "Enforce cargo-deny 0.22.3 bans.",
            "Collect coverage with cargo-llvm-cov 0.9.4.",
            "Pin alr 2.1.1 in CI.",
        ],
    )
    def test_evg003_rejects_volatile_toolchain_pins(self, pinned_text: str) -> None:
        """Reject hardcoded minor/patch pins for mise, tombi, zizmor, cargo-*, and alr."""
        assert EVG003_TOOL_PIN_RE.search(pinned_text) is not None
        findings: list[Finding] = []
        scan_evergreen_and_secrets(
            pinned_text,
            "AGENTS.md",
            findings,
            check_evg003=True,
        )
        assert any(finding.code is HygieneCode.EVG003 for finding in findings)

    def test_evg003_allows_evergreen_unversioned_toolchain_references(self) -> None:
        """Allow evergreen references to mise, tombi, zizmor, cargo-*, alr, and cooldowns."""
        evergreen = (
            "Pixi-hosted mise pins cargo-audit, cargo-deny, and cargo-llvm-cov in "
            "mise.toml/mise.lock (3d cooldown); pixi.toml enforces 3d exclude-newer "
            "and pypi-exclude-newer cutoffs alongside Renovate's 4 days buffer; "
            "tombi formats TOML, zizmor audits workflows, and alr drives SPARK Ada "
            "2022 katas.\n"
        )
        findings: list[Finding] = []
        scan_evergreen_and_secrets(
            evergreen,
            "AGENTS.md",
            findings,
            check_evg003=True,
        )
        assert not findings
