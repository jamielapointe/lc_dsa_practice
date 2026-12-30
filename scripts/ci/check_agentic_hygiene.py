#!/usr/bin/env python3
"""Canonical pure-stdlib Google Antigravity evergreen agentic hygiene checker.

Mirrored across all active repositories and parameterized via
``[tool.agentic-hygiene]`` in ``pyproject.toml``. Targets Python >= 3.14
(PEP 649 native deferred annotations, zero third-party dependencies).
"""

import argparse
import enum
import json
import os
import re
import shlex
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, cast


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


# ---------------------------------------------------------------------------
# Constants & Canonical Regex Patterns
# ---------------------------------------------------------------------------

DEFAULT_PLATFORM_MAX_BYTES = 24_000
DEFAULT_ALWAYS_ON_MAX_TOKENS = 20_000
DEFAULT_PLUGIN_ROOT_MAX_BYTES = 3_000
DEFAULT_REPO_ROOT_TARGET_BYTES = 6_500
DEFAULT_REPO_ROOT_MAX_BYTES = 10_000
DEFAULT_RULE_TARGET_BYTES = 7_600
DEFAULT_RULE_MAX_BYTES = 8_000
MAX_DESCRIPTION_CHARS = 1_024
MIN_DESCRIPTION_CHARS = 20
MIN_QUOTED_SCALAR_LEN = 2
MAX_INLINE_HOOK_COMMAND_CHARS = 200
CHARS_PER_TOKEN_DIVISOR = 4
UTF8_BOM = b"\xef\xbb\xbf"

VALID_TRIGGERS: frozenset[str] = frozenset({
    "always_on",
    "model_decision",
    "glob",
    "manual",
})
WORKSPACE_PROHIBITED_TRIGGERS: frozenset[str] = frozenset({"always_on", "manual"})
ALLOWED_ABSTRACT_MODELS: frozenset[str] = frozenset({
    "inherit",
    "flash_lite",
    "flash",
    "pro",
})
ALLOWED_COMMAND_POLICIES: frozenset[str] = frozenset({
    "off",
    "sandbox",
    "auto",
    "eager",
    "inherit",
    "allow",
    "ask",
    "deny",
})
VALID_HOOK_EVENTS: frozenset[str] = frozenset({
    "SessionStart",
    "PreToolUse",
    "PostToolUse",
    "PreInvocation",
    "PostInvocation",
    "Stop",
})
TOOL_HOOK_EVENTS: frozenset[str] = frozenset({"PreToolUse", "PostToolUse"})
FLAT_HOOK_EVENTS: frozenset[str] = frozenset({
    "SessionStart",
    "PreInvocation",
    "PostInvocation",
    "Stop",
})
VALID_PRE_TOOL_USE_DECISIONS: frozenset[str] = frozenset({
    "allow",
    "auto_approve",
    "deny",
    "ask",
    "force_ask",
    "deny_unless_prior_grant",
})
ACTIVE_AGENT_TOOLS: frozenset[str] = frozenset({
    "read_file",
    "write_file",
    "edit_file",
    "delete_file",
    "find_by_name",
    "grep_search",
    "list_dir",
    "run_command",
    "manage_task",
    "schedule",
    "search_web",
    "read_url_content",
    "open_browser_url",
    "browser_subagent",
    "send_message",
    "invoke_subagent",
    "define_subagent",
    "post_message",
    "read_board",
    "swarm",
    "swarm_wait",
    "update_focus",
    "run_workflow",
    "call_mcp_tool",
    "list_resources",
    "read_resource",
    "list_plugin_accounts",
})
RETIRED_TOOL_NAMES: frozenset[str] = frozenset({
    "view_file",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
    "multi_edit",
    "run_terminal_command",
    "command_status",
    "send_command_input",
    "view_file_outline",
    "view_code_item",
})
DEFAULT_IGNORED_DIRS: frozenset[str] = frozenset({
    ".basedpyright",
    ".direnv",
    ".gemini",
    ".git",
    ".idea",
    ".mise",
    ".mypy_cache",
    ".pixi",
    ".pytest_cache",
    ".ruff_cache",
    ".rumdl_cache",
    ".ty_cache",
    ".venv",
    ".vscode",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "obj",
    "target",
    "worktrees",
})
KNOWN_PIXI_EXECUTABLES: frozenset[str] = frozenset({
    "actionlint",
    "alr",
    "basedpyright",
    "bash",
    "cargo",
    "cargo-audit",
    "cargo-deny",
    "cargo-llvm-cov",
    "clang",
    "clang++",
    "clang-format",
    "clang-tidy",
    "cmake",
    "coverage",
    "ctest",
    "deptry",
    "dvc",
    "gersemi",
    "gh",
    "git",
    "gnatformat",
    "gnatprove",
    "gprbuild",
    "java",
    "make",
    "marimo",
    "mise",
    "mypy",
    "ninja",
    "node",
    "npm",
    "npx",
    "pip-audit",
    "pre-commit",
    "prek",
    "pytest",
    "python",
    "python3",
    "qemu-system-aarch64",
    "ruff",
    "rumdl",
    "rustc",
    "sh",
    "sphinx-build",
    "taplo",
    "tlc",
    "tombi",
    "ty",
    "uv",
    "zizmor",
})
PIXI_FLAGS_WITH_ARG: frozenset[str] = frozenset({
    "-e",
    "--environment",
    "-m",
    "--manifest-path",
    "--cwd",
})
CHECKABLE_PATH_EXTENSIONS: frozenset[str] = frozenset({
    ".adb",
    ".adc",
    ".ads",
    ".bash",
    ".c",
    ".cfg",
    ".cmake",
    ".cpp",
    ".gpr",
    ".h",
    ".hpp",
    ".ini",
    ".js",
    ".json",
    ".jsonc",
    ".md",
    ".mjs",
    ".py",
    ".rs",
    ".sh",
    ".tex",
    ".tla",
    ".toml",
    ".ts",
    ".txt",
    ".yaml",
    ".yml",
})
NON_REPO_PATH_PREFIXES: frozenset[str] = frozenset({
    "arpa",
    "asm",
    "bar",
    "bits",
    "build",
    "chore",
    "ci",
    "dojo",
    "example",
    "feat",
    "feature",
    "fix",
    "foo",
    "halos-sys-dojo",
    "hotfix",
    "jamielapointe",
    "lab",
    "linux",
    "mach",
    "mimir-agent-kit",
    "netinet",
    "origin",
    "panoptic-huginn",
    "path",
    "perf",
    "refactor",
    "release",
    "swarm",
    "sys",
    "upstream",
    "worktrees",
})
SCRIPT_EXTENSIONS: tuple[str, ...] = (
    ".py",
    ".sh",
    ".bash",
    ".js",
    ".mjs",
    ".ts",
    ".rb",
)

# EVG001: Hardcoded Antigravity / agy CLI version pins
EVG001_ANTIGRAVITY_VERSION_RE = re.compile(
    r"(?i)(?:\b(?:google\s+)?antigravity(?:\s+(?:app|cli|ide|sdk))?|\bagy(?:`|\b)(?:[\s_-]+cli)?)"
    r"[\s`'\":(-]*v?\d+\.\d+(?:\.\d+)?\+?"
)

# EVG002a: Explicit LLM model IDs, codenames, and parenthetical codename lists
# Explicitly allows evergreen phrasing such as "latest Gemini 4 models".
EVG002_MODEL_ID_RE = re.compile(
    r"(?i)(?:"
    r"\bgemini[-_ ]?(?:[1-5](?:\.\d+)?[-_ ]?)?(?:carbon|neon|hydrogen|helium|argon)(?:[-_ ][a-z0-9.]+)*\b|"
    r"\bgemini[-_ ]?(?:[1-5](?:\.\d+)?)\s*\([^)]*(?:carbon|neon|hydrogen|helium|argon)[^)]*\)|"
    r"\bgemini[-_ ]?[1-5](?:\.\d+)?[-_ ]?(?:pro|flash|ultra|lite)(?:[-_ ][a-z0-9.]+)*\b|"
    r"\bgemini-pro-orchestrator(?:-[a-z0-9]+)*\b|"
    r"\borchestrator\s*\(\s*(?:carbon|neon|hydrogen|helium|argon)\s*\)|"
    r"\bgemma[-_ ]?\d+[a-z0-9._-]*\b|"
    r"\b(?:claude-(?:[3-5]|sonnet|opus|haiku)|gpt-[45]|o[134]-(?:mini|pro|preview))[a-z0-9._-]*\b"
    r")"
)

# EVG002b: Case-sensitive short thinking-tier shorthands ("Carbon High", "Neon XHigh")
# Negative lookbehind + case sensitivity prevents false positives on
# "ARM NEON high throughput" and lowercase prose ("carbon high-temperature alloy").
EVG002_SHORT_TIER_RE = re.compile(
    r"(?<!ARM )(?<!Arm )\b(?:Carbon|Neon|Hydrogen|Helium|Argon)\s+(?:Low|Medium|High|Extra|XHigh)\b"
)

# EVG003: Volatile minor/patch tool, package, skill-version & GPU driver pins
# Explicitly allows stable standards: ISO C23, ISO C++23, SPARK Ada 2022,
# Rust Edition 2024, PEP 649, MathJax 4.
EVG003_TOOL_PIN_RE = re.compile(
    r"(?i)(?:"
    r"/[a-z0-9-]+-pro\s+v\d+(?:\.\d+)*|"
    r"\brequires-pixi\s*=|"
    r"\bdriver\s+\d{3}\.\d+(?:\.\d+)?|"
    r"\b(?:python|cmake|clang(?:\+\+)?|llvm|rust|marimo|pytest|pixi|uv|pymc|arviz|"
    r"eigen|corrosion|newton|warp|gnatprove|gnat_native|gprbuild|alr|direnv|"
    r"nanobind|scikit-build-core|nodejs|google\s+adk|adk|cuda|ruff|basedpyright|rumdl|prek|"
    r"mise|tombi|zizmor|cargo-audit|cargo-deny|cargo-llvm-cov)"
    r"[\s`]*[>=^~<]*[\s`]*v?\d+\.\d+(?:\.\d+)?\+?"
    r")"
)

# EVG004: Deprecated Antigravity syntax, directories, and retired tool names
EVG004_DEPRECATED_RE = re.compile(
    r"(?:"
    r"`@(?:\.?[A-Za-z0-9_.-]+/[^`\s]+|"
    r"[A-Za-z0-9_.-]+\.(?:md|py|toml|ya?ml|jsonc?|sh|bash|txt|cfg|ini|cmake|cpp|hpp|c|h|rs|ads|adb|gpr|tex|mjs|js|ts))`|"
    r"@\[[^\]]+\]\([^)]+\)|"
    r"@\[skills/[^\]]*\]|"
    r"\.agents/(?:teamwork|subagents|workflows)(?:/|\b)|"
    r"\bteamwork_preview_[A-Za-z0-9_]*\b|"
    r"\b(?:BRIEFING|DISPATCH)\.md\b|"
    r"(?<![A-Za-z0-9_.-])/teamwork\b|"
    r"\b(?:view_file|write_to_file|replace_file_content|multi_replace_file_content|run_terminal_command)\b"
    r")"
)

# SEC001: Host-local absolute home paths (/home/<user> or /Users/<user>)
# Excludes dot-only ellipsis placeholders such as /Users/... or /home/...
SEC001_HOME_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_])/(?:home|Users)/(?!\.+(?:[^A-Za-z0-9._-]|$))[A-Za-z0-9._-]+"
)

# Auxiliary structural regexes
GLOB_BRACE_RE = re.compile(r"[{}]")
NEGATIVE_TRIGGER_RE = re.compile(
    r"(?i)\b(?:don'?t\s+use|do\s+not\s+use|not\s+for|avoid\s+using|never\s+use|skip\s+for)\b"
)
KEBAB_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)#\s]+)(?:#[^)]*)?\)")
PIXI_RUN_RE = re.compile(r"\bpixi\s+run\s+([^\n`;&|,()\"]+)")
INLINE_PYTHON_C_RE = re.compile(r"\bpython3?\s+(?:-[A-Za-z]+\s+)*-c\b")
HOOK_DECISION_LITERAL_RE = re.compile(
    r'["\'](?:decision|permissionDecision)["\']\s*:\s*["\']([A-Za-z0-9_-]+)["\']'
)
URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")
HOOK_MATCHER_RETIRED_RE = re.compile(
    r"\b(?:view_file|write_to_file|replace_file_content|multi_replace_file_content|multi_edit|run_terminal_command)\b"
)
PATH_SUFFIX_RE = re.compile(r"(?:::[A-Za-z0-9_.]+|:\d+(?:-\d+)?|#[^\s]+)$")


# ---------------------------------------------------------------------------
# Enums & Immutable Data Models
# ---------------------------------------------------------------------------


type YamlValue = str | int | bool | list[YamlValue] | dict[str, YamlValue] | None


class Severity(enum.StrEnum):
    """Finding severity level."""

    ERROR = "ERROR"
    WARNING = "WARNING"


class Profile(enum.StrEnum):
    """Target repository layout profile."""

    REPO = "repo"
    PLUGIN = "plugin"


class ScanScope(enum.StrEnum):
    """Configurable scan scopes toggled between Stage 1 and Stage 2."""

    ROOT = "root"
    RULES = "rules"
    AGENTS = "agents"
    SKILLS = "skills"
    HOOKS = "hooks"


class HygieneCode(enum.StrEnum):
    """Canonical agentic hygiene diagnostic codes."""

    EVG001 = "EVG001"
    EVG002 = "EVG002"
    EVG003 = "EVG003"
    EVG004 = "EVG004"
    RUL001 = "RUL001"
    RUL002 = "RUL002"
    RUL003 = "RUL003"
    RUL004 = "RUL004"
    RUL005 = "RUL005"
    RUL006 = "RUL006"
    RUL007 = "RUL007"
    RUL008 = "RUL008"
    RUL009 = "RUL009"
    AGT001 = "AGT001"
    AGT002 = "AGT002"
    AGT003 = "AGT003"
    AGT004 = "AGT004"
    AGT005 = "AGT005"
    HOK001 = "HOK001"
    HOK002 = "HOK002"
    HOK003 = "HOK003"
    HOK004 = "HOK004"
    HOK005 = "HOK005"
    HOK006 = "HOK006"
    HOK007 = "HOK007"
    SEC001 = "SEC001"


class FrontmatterError(ValueError):
    """Raised when YAML frontmatter cannot be parsed cleanly."""


@dataclass(slots=True, frozen=True, kw_only=True)
class Finding:
    """Single hygiene diagnostic finding."""

    code: HygieneCode
    severity: Severity
    path: str
    message: str
    line: int | None = None
    suggestion: str | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize finding into a JSON-compatible dictionary.

        Returns:
            Dictionary representation of this finding.
        """
        return {
            "code": self.code.value,
            "severity": self.severity.value,
            "path": self.path,
            "line": self.line,
            "message": self.message,
            "suggestion": self.suggestion,
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class FileMetric:
    """Byte and token budget metric for a scanned agentic file."""

    path: str
    role: str
    size_bytes: int
    estimated_tokens: int
    trigger: str | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize metric into a JSON-compatible dictionary.

        Returns:
            Dictionary representation of this file metric.
        """
        return {
            "path": self.path,
            "role": self.role,
            "bytes": self.size_bytes,
            "estimatedTokens": self.estimated_tokens,
            "trigger": self.trigger,
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class HygieneConfig:
    """Resolved hygiene configuration from ``[tool.agentic-hygiene]``."""

    profile: Profile
    scan_scope: frozenset[ScanScope]
    max_root_bytes: int
    target_root_bytes: int
    evg003_scopes: frozenset[ScanScope] | None = None
    max_rule_bytes: int = DEFAULT_RULE_MAX_BYTES
    target_rule_bytes: int = DEFAULT_RULE_TARGET_BYTES
    max_platform_bytes: int = DEFAULT_PLATFORM_MAX_BYTES
    max_always_on_tokens: int = DEFAULT_ALWAYS_ON_MAX_TOKENS
    required_tokens: tuple[str, ...] = ()
    extra_ignore_paths: tuple[str, ...] = ()
    check_rule_index: bool = True
    check_live_paths: bool = True
    check_tasks: bool = True

    def evg003_enabled(self, scope: ScanScope) -> bool:
        """Return True when ``EVG003`` checks are enabled for ``scope``.

        Args:
            scope: Active scan scope being audited.

        Returns:
            True when ``EVG003`` applies to ``scope``.
        """
        active = self.scan_scope if self.evg003_scopes is None else self.evg003_scopes
        return scope in active


@dataclass(slots=True, frozen=True, kw_only=True)
class ParsedFrontmatter:
    """Parsed YAML frontmatter values, raw scalars, and body."""

    data: Mapping[str, YamlValue]
    raw_values: Mapping[str, str]
    body: str
    body_start_line: int


@dataclass(slots=True, kw_only=True)
class _AuditContext:
    """Mutable working context shared across scope validators in one audit run."""

    repo_root: Path
    config: HygieneConfig
    pixi_tasks: set[str]
    findings: list[Finding] = field(default_factory=list)
    metrics: list[FileMetric] = field(default_factory=list)


@dataclass(slots=True, frozen=True, kw_only=True)
class HygieneReport:
    """Aggregated hygiene audit result for a repository."""

    repo: str
    profile: Profile
    scan_scope: tuple[str, ...]
    strict: bool
    findings: tuple[Finding, ...]
    metrics: tuple[FileMetric, ...]
    always_on_tokens: int

    @property
    def error_count(self) -> int:
        """Total number of findings with ERROR severity."""
        return sum(1 for f in self.findings if f.severity is Severity.ERROR)

    @property
    def warning_count(self) -> int:
        """Total number of findings with WARNING severity."""
        return sum(1 for f in self.findings if f.severity is Severity.WARNING)

    @property
    def passed(self) -> bool:
        """Whether the repository passes under the active strictness."""
        if self.strict:
            return len(self.findings) == 0
        return self.error_count == 0

    def to_dict(self) -> dict[str, object]:
        """Convert report to a JSON-serializable dictionary.

        Returns:
            Dictionary containing summary counts, metrics, and findings.
        """
        return {
            "passed": self.passed,
            "repo": self.repo,
            "profile": self.profile.value,
            "scanScope": list(self.scan_scope),
            "strict": self.strict,
            "errorCount": self.error_count,
            "warningCount": self.warning_count,
            "totalFindings": len(self.findings),
            "alwaysOnTokens": self.always_on_tokens,
            "metrics": [m.to_dict() for m in self.metrics],
            "findings": [f.to_dict() for f in self.findings],
        }

    def to_json(self, indent: int = 2) -> str:
        """Render report as formatted JSON.

        Args:
            indent: Number of indentation spaces.

        Returns:
            JSON string representation of the report.
        """
        return json.dumps(self.to_dict(), indent=indent)

    def format_text(self) -> str:
        """Render report as deterministic plain-text output.

        Returns:
            Human-readable summary and finding listing.
        """
        scope_str = ",".join(self.scan_scope)
        if self.passed:
            return (
                f"[PASS] Agentic hygiene ({self.profile.value}, scope={scope_str}): "
                f"0 errors, 0 warnings ({len(self.metrics)} files, "
                f"{self.always_on_tokens} always-on tokens)."
            )

        lines: list[str] = [
            (
                f"[FAIL] Agentic hygiene ({self.profile.value}, scope={scope_str}): "
                f"{self.error_count} error(s), {self.warning_count} warning(s)."
            ),
            "",
        ]
        for finding in self.findings:
            loc = (
                f"{finding.path}:{finding.line}"
                if finding.line is not None
                else finding.path
            )
            lines.extend((
                f"  [{finding.severity.value}] [{finding.code.value}] {loc}",
                f"    {finding.message}",
            ))
            if finding.suggestion:
                lines.append(f"    Suggestion: {finding.suggestion}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Pure-Stdlib Frontmatter & Config Helpers
# ---------------------------------------------------------------------------


def estimate_tokens(text: str) -> int:
    """Estimate token count using the 4-characters-per-token heuristic.

    Args:
        text: Text to estimate.

    Returns:
        Estimated token count.
    """
    return max(1, len(text) // CHARS_PER_TOKEN_DIVISOR) if text else 0


def _strip_inline_comment(value: str) -> str:
    """Remove an unquoted inline ``# comment`` suffix from a YAML scalar.

    Args:
        value: Raw scalar value string.

    Returns:
        Scalar string without trailing comment.
    """
    in_single = False
    in_double = False
    for idx, ch in enumerate(value):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single and (idx == 0 or value[idx - 1] != "\\"):
            in_double = not in_double
        elif (
            ch == "#"
            and not in_single
            and not in_double
            and (idx == 0 or value[idx - 1].isspace())
        ):
            return value[:idx].rstrip()
    return value.strip()


def _parse_quoted_scalar(cleaned: str) -> str:
    """Unquote a single- or double-quoted YAML scalar string.

    Args:
        cleaned: Scalar string beginning with ``"`` or ``'``.

    Returns:
        Unquoted string value.

    Raises:
        FrontmatterError: If the closing quote is missing.
    """
    quote = cleaned[0]
    if len(cleaned) < MIN_QUOTED_SCALAR_LEN or not cleaned.endswith(quote):
        msg = f"Unclosed quoted scalar: {cleaned!r}"
        raise FrontmatterError(msg)
    inner = cleaned[1:-1]
    if quote == '"':
        return inner.replace('\\"', '"').replace("\\\\", "\\")
    return inner.replace("''", "'")


def _parse_yaml_scalar(raw: str) -> YamlValue:
    """Parse a single YAML scalar token into Python primitives.

    Args:
        raw: Stripped scalar text.

    Returns:
        Parsed bool, int, None, list, or string value.
    """
    cleaned = _strip_inline_comment(raw).strip()
    if not cleaned:
        return ""
    if cleaned[0] in {'"', "'"}:
        return _parse_quoted_scalar(cleaned)
    if cleaned.startswith("["):
        return _parse_inline_list(cleaned)
    lower = cleaned.lower()
    primitive_map: dict[str, bool | None] = {
        "true": True,
        "false": False,
        "null": None,
        "~": None,
    }
    if lower in primitive_map:
        return primitive_map[lower]
    if re.fullmatch(r"-?\d+", cleaned):
        return int(cleaned)
    return cleaned


def _parse_inline_list(raw: str) -> list[YamlValue]:
    """Parse a single-line YAML flow sequence such as ``[a, b]``.

    Args:
        raw: Flow sequence string starting with ``[``.

    Returns:
        List of parsed scalar items.

    Raises:
        FrontmatterError: If the closing ``]`` is missing.
    """
    if not raw.endswith("]"):
        msg = f"Unclosed inline YAML sequence: {raw!r}"
        raise FrontmatterError(msg)
    inner = raw[1:-1].strip()
    if not inner:
        return []
    items: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    for ch in inner:
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        if ch == "," and not in_single and not in_double:
            items.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    items.append("".join(buf).strip())
    return [_parse_yaml_scalar(item) for item in items if item]


def _consume_indented_block(
    lines: Sequence[str],
    start_idx: int,
    block_style: str | None,
) -> tuple[YamlValue, int]:
    """Consume an indented YAML block scalar, sequence, or nested mapping.

    Args:
        lines: Frontmatter lines.
        start_idx: Index of the first line after the parent key line.
        block_style: Optional YAML block scalar indicator (``|``, ``>``, etc.).

    Returns:
        Tuple of ``(parsed_value, next_line_index)``.

    Raises:
        FrontmatterError: If indented lines do not form a valid sequence or mapping.
    """
    block_lines: list[str] = []
    idx = start_idx
    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            block_lines.append("")
            idx += 1
            continue
        if line[0].isspace():
            block_lines.append(line)
            idx += 1
        else:
            break

    non_empty = [
        ln for ln in block_lines if ln.strip() and not ln.lstrip().startswith("#")
    ]
    if not non_empty:
        return ("", idx)

    if block_style is not None:
        min_indent = min(len(ln) - len(ln.lstrip(" ")) for ln in non_empty)
        stripped = [
            ln[min_indent:] if len(ln) >= min_indent else "" for ln in block_lines
        ]
        joiner = "\n" if block_style.startswith("|") else " "
        joined = joiner.join(
            part.strip() if joiner == " " else part for part in stripped
        ).strip()
        return (joined, idx)

    if non_empty[0].lstrip().startswith("- "):
        seq_values: list[YamlValue] = []
        for ln in non_empty:
            trimmed = ln.lstrip()
            if not trimmed.startswith("- "):
                msg = (
                    f"Expected sequence item '- ' inside indented list, got {trimmed!r}"
                )
                raise FrontmatterError(msg)
            seq_values.append(_parse_yaml_scalar(trimmed[2:]))
        return (seq_values, idx)

    nested: dict[str, YamlValue] = {}
    for ln in non_empty:
        trimmed = ln.lstrip()
        if ":" not in trimmed:
            msg = f"Expected nested 'key: value' mapping entry, got {trimmed!r}"
            raise FrontmatterError(msg)
        sub_key, sub_val = trimmed.split(":", 1)
        nested[sub_key.strip()] = _parse_yaml_scalar(sub_val)
    return (nested, idx)


def _collect_scalar_continuations(
    fm_lines: Sequence[str],
    start_idx: int,
) -> tuple[list[str], int]:
    """Collect indented continuation lines belonging to a wrapped YAML scalar.

    Args:
        fm_lines: Lines inside the YAML frontmatter block.
        start_idx: Index immediately following the key line.

    Returns:
        Tuple of ``(continuation_fragments, next_line_index)``.
    """
    continuations: list[str] = []
    idx = start_idx
    while idx < len(fm_lines):
        line = fm_lines[idx]
        stripped = line.strip()
        if not stripped:
            break
        if line[0].isspace() and not stripped.startswith(("- ", "#")):
            continuations.append(stripped)
            idx += 1
        else:
            break
    return (continuations, idx)


def _parse_frontmatter_lines(
    fm_lines: Sequence[str],
) -> tuple[dict[str, YamlValue], dict[str, str]]:
    """Parse key-value entries from the lines between ``---`` delimiters.

    Args:
        fm_lines: Lines inside the YAML frontmatter block.

    Returns:
        Tuple of ``(parsed_data, raw_scalar_values)``.

    Raises:
        FrontmatterError: If any frontmatter line violates mapping syntax.
    """
    data: dict[str, YamlValue] = {}
    raw_values: dict[str, str] = {}
    idx = 0
    while idx < len(fm_lines):
        line = fm_lines[idx]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            idx += 1
            continue
        if line[0].isspace() or stripped.startswith("- ") or ":" not in line:
            msg = f"Malformed YAML frontmatter mapping line: {stripped!r}"
            raise FrontmatterError(msg)

        key_raw, val_raw = line.split(":", 1)
        key = key_raw.strip()
        if not key:
            msg = f"Empty key in YAML frontmatter line: {stripped!r}"
            raise FrontmatterError(msg)

        val_stripped = val_raw.strip()
        if not val_stripped or val_stripped in {"|", "|-", "|+", ">", ">-", ">+"}:
            raw_values[key] = val_stripped
            parsed_val, idx = _consume_indented_block(
                fm_lines, idx + 1, val_stripped or None
            )
            data[key] = parsed_val
        else:
            next_idx = idx + 1
            if not val_stripped.startswith("["):
                continuations, next_idx = _collect_scalar_continuations(
                    fm_lines, next_idx
                )
                if continuations:
                    val_stripped = " ".join([val_stripped, *continuations])
            raw_values[key] = val_stripped
            data[key] = _parse_yaml_scalar(val_stripped)
            idx = next_idx
    return (data, raw_values)


def parse_frontmatter(text: str) -> ParsedFrontmatter:
    """Parse leading YAML frontmatter from a Markdown file using pure stdlib.

    Args:
        text: UTF-8 decoded file content (without BOM).

    Returns:
        ParsedFrontmatter containing parsed keys, raw scalar text, and body.

    Raises:
        FrontmatterError: If frontmatter framing or YAML syntax is invalid.
    """
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        msg = "Missing opening YAML frontmatter delimiter (---) on line 1."
        raise FrontmatterError(msg)

    all_lines = normalized.split("\n")
    close_idx = next(
        (i for i in range(1, len(all_lines)) if all_lines[i].strip() == "---"),
        None,
    )
    if close_idx is None:
        msg = "Missing closing YAML frontmatter delimiter (---)."
        raise FrontmatterError(msg)

    data, raw_values = _parse_frontmatter_lines(all_lines[1:close_idx])
    return ParsedFrontmatter(
        data=data,
        raw_values=raw_values,
        body="\n".join(all_lines[close_idx + 1 :]),
        body_start_line=close_idx + 2,
    )


def _as_str_object_dict(val: object) -> dict[str, object] | None:
    """Narrow an arbitrary object to ``dict[str, object]`` when all keys are strings.

    Args:
        val: Arbitrary parsed JSON/TOML value.

    Returns:
        String-keyed dictionary copy, or ``None`` if ``val`` is not a string-keyed dict.
    """
    if not isinstance(val, dict):
        return None
    raw_map = cast("dict[object, object]", val)
    if not all(isinstance(k, str) for k in raw_map):
        return None
    return {str(k): v for k, v in raw_map.items()}


def _as_object_list(val: object) -> list[object] | None:
    """Narrow an arbitrary object to ``list[object]`` when ``val`` is a list.

    Args:
        val: Arbitrary parsed JSON/TOML value.

    Returns:
        Typed list of objects, or ``None`` if ``val`` is not a list.
    """
    if not isinstance(val, list):
        return None
    return cast("list[object]", val)


def _as_bool(raw: Mapping[str, object], key: str, default: bool) -> bool:
    """Extract a validated boolean setting from a TOML mapping.

    Args:
        raw: Configuration table.
        key: Setting name.
        default: Fallback value when omitted.

    Returns:
        Boolean configuration value.

    Raises:
        ValueError: If the configured value is not a boolean.
    """
    if key not in raw:
        return default
    val = raw[key]
    if not isinstance(val, bool):
        msg = f"[tool.agentic-hygiene].{key} must be a boolean, got {val!r}."
        raise ValueError(msg)
    return val


def _as_positive_int(raw: Mapping[str, object], key: str, default: int) -> int:
    """Extract a validated positive integer setting from a TOML mapping.

    Args:
        raw: Configuration table.
        key: Setting name.
        default: Fallback value when omitted.

    Returns:
        Positive integer configuration value.

    Raises:
        ValueError: If the configured value is not a positive integer.
    """
    if key not in raw:
        return default
    val = raw[key]
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        msg = f"[tool.agentic-hygiene].{key} must be a positive integer, got {val!r}."
        raise ValueError(msg)
    return val


def _as_str_tuple(raw: Mapping[str, object], key: str) -> tuple[str, ...]:
    """Extract a validated tuple of strings from a TOML mapping.

    Args:
        raw: Configuration table.
        key: Setting name.

    Returns:
        Tuple of configured strings (empty if omitted).

    Raises:
        ValueError: If the configured value is not a list of strings.
    """
    if key not in raw:
        return ()
    items = _as_object_list(raw[key])
    if items is None or not all(isinstance(item, str) for item in items):
        msg = f"[tool.agentic-hygiene].{key} must be a list of strings."
        raise ValueError(msg)
    return tuple(item for item in items if isinstance(item, str))


def _parse_scope_list(
    raw_entries: object,
    field_name: str,
    *,
    allow_empty: bool = False,
) -> frozenset[ScanScope]:
    """Validate and parse a list of ``ScanScope`` names from TOML config.

    Args:
        raw_entries: Raw configuration value (expected list of scope strings).
        field_name: TOML key name for diagnostic error messages.
        allow_empty: Whether an empty list is permitted.

    Returns:
        Validated frozenset of ``ScanScope`` members.

    Raises:
        ValueError: If ``raw_entries`` is not a valid list of scope names.
    """
    items = _as_object_list(raw_entries)
    if items is None or (not allow_empty and not items):
        qualifier = "list" if allow_empty else "non-empty list"
        msg = f"[tool.agentic-hygiene].{field_name} must be a {qualifier}."
        raise ValueError(msg)

    parsed: set[ScanScope] = set()
    for entry in items:
        try:
            parsed.add(ScanScope(str(entry)))
        except ValueError as exc:
            msg = f"Invalid {field_name} entry {entry!r}."
            raise ValueError(msg) from exc
    return frozenset(parsed)


def load_config(
    repo_root: Path,
    scope_override: Sequence[str] | None = None,
) -> HygieneConfig:
    """Load ``[tool.agentic-hygiene]`` configuration from ``pyproject.toml``.

    Args:
        repo_root: Repository root directory.
        scope_override: Optional CLI scan-scope override.

    Returns:
        Resolved HygieneConfig instance.

    Raises:
        ValueError: If configuration values are invalid.
    """
    raw: dict[str, object] = {}
    pyproject = repo_root / "pyproject.toml"
    if pyproject.is_file():
        parsed: dict[str, object] = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        tool_tbl = _as_str_object_dict(parsed.get("tool"))
        if tool_tbl is not None:
            hygiene_tbl = _as_str_object_dict(tool_tbl.get("agentic-hygiene"))
            if hygiene_tbl is not None:
                raw = hygiene_tbl

    default_profile = (
        Profile.PLUGIN if (repo_root / "plugin.json").is_file() else Profile.REPO
    )
    raw_profile = raw.get("profile", default_profile.value)
    try:
        profile = Profile(str(raw_profile))
    except ValueError as exc:
        msg = f"Invalid [tool.agentic-hygiene].profile {raw_profile!r}; expected 'repo' or 'plugin'."
        raise ValueError(msg) from exc

    raw_scope: object = (
        list(scope_override)
        if scope_override is not None
        else raw.get("scan_scope", [ScanScope.ROOT.value, ScanScope.RULES.value])
    )
    parsed_scopes = _parse_scope_list(raw_scope, "scan_scope", allow_empty=False)
    parsed_evg003_scopes = (
        _parse_scope_list(raw["evg003_scopes"], "evg003_scopes", allow_empty=True)
        if "evg003_scopes" in raw
        else parsed_scopes
    )

    default_max_root = (
        DEFAULT_PLUGIN_ROOT_MAX_BYTES
        if profile is Profile.PLUGIN
        else DEFAULT_REPO_ROOT_MAX_BYTES
    )
    default_target_root = (
        DEFAULT_PLUGIN_ROOT_MAX_BYTES
        if profile is Profile.PLUGIN
        else DEFAULT_REPO_ROOT_TARGET_BYTES
    )

    return HygieneConfig(
        profile=profile,
        scan_scope=parsed_scopes,
        evg003_scopes=parsed_evg003_scopes,
        max_root_bytes=_as_positive_int(raw, "max_root_bytes", default_max_root),
        target_root_bytes=_as_positive_int(
            raw, "target_root_bytes", default_target_root
        ),
        max_rule_bytes=_as_positive_int(raw, "max_rule_bytes", DEFAULT_RULE_MAX_BYTES),
        target_rule_bytes=_as_positive_int(
            raw, "target_rule_bytes", DEFAULT_RULE_TARGET_BYTES
        ),
        max_platform_bytes=_as_positive_int(
            raw, "max_platform_bytes", DEFAULT_PLATFORM_MAX_BYTES
        ),
        max_always_on_tokens=_as_positive_int(
            raw, "max_always_on_tokens", DEFAULT_ALWAYS_ON_MAX_TOKENS
        ),
        required_tokens=_as_str_tuple(raw, "required_tokens"),
        extra_ignore_paths=_as_str_tuple(raw, "extra_ignore_paths"),
        check_rule_index=_as_bool(
            raw, "check_rule_index", default=(profile is Profile.REPO)
        ),
        check_live_paths=_as_bool(raw, "check_live_paths", default=True),
        check_tasks=_as_bool(raw, "check_tasks", default=True),
    )


# ---------------------------------------------------------------------------
# Content & Structural Check Helpers
# ---------------------------------------------------------------------------


def _rel_posix(path: Path, repo_root: Path) -> str:
    """Return a stable POSIX path relative to ``repo_root``.

    Args:
        path: File or directory path.
        repo_root: Repository root directory.

    Returns:
        POSIX relative path string.
    """
    try:
        return path.relative_to(repo_root).as_posix()
    except ValueError:
        return path.as_posix()


def _is_ignored(rel_posix: str, extra_ignores: Sequence[str]) -> bool:
    """Determine whether a relative POSIX path matches an extra ignore prefix.

    Args:
        rel_posix: Relative POSIX path.
        extra_ignores: Configured ignore prefixes.

    Returns:
        True when the path should be skipped.
    """
    for raw_prefix in extra_ignores:
        prefix = raw_prefix.strip().rstrip("/")
        if not prefix:
            continue
        if rel_posix == prefix or rel_posix.startswith(f"{prefix}/"):
            return True
    return False


def scan_evergreen_and_secrets(
    text: str,
    rel_path: str,
    findings: list[Finding],
    *,
    check_evg003: bool = True,
) -> None:
    """Check lines of a file for ``EVG001``-``EVG004`` and ``SEC001`` violations.

    Args:
        text: File content string.
        rel_path: Relative POSIX path for reporting.
        findings: Mutable list receiving discovered findings.
        check_evg003: Whether to enforce ``EVG003`` volatile tool-pin checks.
    """
    for line_no, line in enumerate(text.splitlines(), start=1):
        if match := EVG001_ANTIGRAVITY_VERSION_RE.search(line):
            findings.append(
                Finding(
                    code=HygieneCode.EVG001,
                    severity=Severity.ERROR,
                    path=rel_path,
                    line=line_no,
                    message=f"Hardcoded Antigravity / agy CLI version pin: {match.group(0)!r}.",
                    suggestion="Use evergreen phrasing ('Google Antigravity' / 'agy CLI') without version numbers.",
                )
            )
        if match := EVG002_MODEL_ID_RE.search(line):
            findings.append(
                Finding(
                    code=HygieneCode.EVG002,
                    severity=Severity.ERROR,
                    path=rel_path,
                    line=line_no,
                    message=f"Hardcoded LLM model ID or codename: {match.group(0)!r}.",
                    suggestion="Remove model-specific IDs/codenames or use abstract tiers (inherit/flash/pro).",
                )
            )
        elif match := EVG002_SHORT_TIER_RE.search(line):
            findings.append(
                Finding(
                    code=HygieneCode.EVG002,
                    severity=Severity.ERROR,
                    path=rel_path,
                    line=line_no,
                    message=f"Hardcoded model thinking-tier shorthand: {match.group(0)!r}.",
                    suggestion="Remove model thinking-tier shorthands; rely on native model defaults.",
                )
            )
        if check_evg003 and (match := EVG003_TOOL_PIN_RE.search(line)):
            findings.append(
                Finding(
                    code=HygieneCode.EVG003,
                    severity=Severity.ERROR,
                    path=rel_path,
                    line=line_no,
                    message=f"Volatile minor/patch tool, skill-version, or driver pin: {match.group(0)!r}.",
                    suggestion="Defer tool/package versions to manifests (pixi.toml, mise.toml, pyproject.toml, Cargo.toml, alire.toml).",
                )
            )
        if match := EVG004_DEPRECATED_RE.search(line):
            findings.append(
                Finding(
                    code=HygieneCode.EVG004,
                    severity=Severity.ERROR,
                    path=rel_path,
                    line=line_no,
                    message=f"Deprecated Antigravity syntax, directory, or retired tool: {match.group(0)!r}.",
                    suggestion="Use plain backticked relative paths, .agents/agents/, /swarm, and active tool names.",
                )
            )
        if match := SEC001_HOME_PATH_RE.search(line):
            findings.append(
                Finding(
                    code=HygieneCode.SEC001,
                    severity=Severity.ERROR,
                    path=rel_path,
                    line=line_no,
                    message=f"Host-local absolute user home path leaked: {match.group(0)!r}.",
                    suggestion="Replace machine-specific home paths with relative paths, '~/', or '${PLUGIN_ROOT}'.",
                )
            )


def _read_utf8_and_check_bom(
    file_path: Path,
    rel_path: str,
    findings: list[Finding],
    *,
    code_on_error: HygieneCode = HygieneCode.RUL002,
) -> tuple[bytes, str] | None:
    """Read raw bytes and UTF-8 text from ``file_path``, flagging any UTF-8 BOM.

    Args:
        file_path: Target file path.
        rel_path: Relative POSIX path for diagnostics.
        findings: Mutable findings list.
        code_on_error: Diagnostic code used on read/decode/BOM failures.

    Returns:
        Tuple of ``(raw_bytes, decoded_text_without_bom)`` or ``None`` on error.
    """
    try:
        raw_bytes = file_path.read_bytes()
    except OSError as exc:
        findings.append(
            Finding(
                code=code_on_error,
                severity=Severity.ERROR,
                path=rel_path,
                message=f"Failed to read file: {exc}",
            )
        )
        return None

    has_bom = raw_bytes.startswith(UTF8_BOM)
    if has_bom:
        findings.append(
            Finding(
                code=code_on_error,
                severity=Severity.ERROR,
                path=rel_path,
                line=1,
                message="Disallowed UTF-8 BOM detected at start of file.",
                suggestion="Save file as plain UTF-8 without BOM.",
            )
        )

    payload = raw_bytes[len(UTF8_BOM) :] if has_bom else raw_bytes
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        findings.append(
            Finding(
                code=code_on_error,
                severity=Severity.ERROR,
                path=rel_path,
                message=f"Invalid UTF-8 encoding: {exc}",
            )
        )
        return None

    return (raw_bytes, text)


def _load_pixi_tasks(repo_root: Path) -> set[str]:
    """Collect all defined Pixi task names from ``pixi.toml`` and ``pyproject.toml``.

    Args:
        repo_root: Repository root directory.

    Returns:
        Set of declared Pixi task names.
    """
    tasks: set[str] = set()
    pixi_toml = repo_root / "pixi.toml"
    if pixi_toml.is_file():
        try:
            data: dict[str, object] = tomllib.loads(
                pixi_toml.read_text(encoding="utf-8")
            )
        except OSError, tomllib.TOMLDecodeError:
            data = {}
        _collect_pixi_tasks_from_table(data, tasks)

    pyproject = repo_root / "pyproject.toml"
    if pyproject.is_file():
        try:
            py_data: dict[str, object] = tomllib.loads(
                pyproject.read_text(encoding="utf-8")
            )
        except OSError, tomllib.TOMLDecodeError:
            py_data = {}
        tool_tbl = _as_str_object_dict(py_data.get("tool"))
        if tool_tbl is not None:
            pixi_tbl = _as_str_object_dict(tool_tbl.get("pixi"))
            if pixi_tbl is not None:
                _collect_pixi_tasks_from_table(pixi_tbl, tasks)
    return tasks


def _collect_pixi_tasks_from_table(
    table: Mapping[str, object],
    dest: set[str],
) -> None:
    """Extract task names and declared dependency CLI names from a Pixi manifest table.

    Args:
        table: Pixi manifest mapping.
        dest: Set receiving discovered task and dependency names.
    """
    dep_keys = (
        "tasks",
        "dependencies",
        "pypi-dependencies",
        "host-dependencies",
        "build-dependencies",
    )
    for section in dep_keys:
        sub = _as_str_object_dict(table.get(section))
        if sub is not None:
            dest.update(sub.keys())
    features = _as_str_object_dict(table.get("feature"))
    if features is not None:
        for feat_raw in features.values():
            feat_cfg = _as_str_object_dict(feat_raw)
            if feat_cfg is None:
                continue
            for section in dep_keys:
                sub = _as_str_object_dict(feat_cfg.get(section))
                if sub is not None:
                    dest.update(sub.keys())


def _is_checkable_repo_path(candidate: str) -> bool:
    """Decide whether an inline backticked string is a concrete relative repo file path.

    Args:
        candidate: Cleaned inline code string.

    Returns:
        True when ``candidate`` should be verified for existence on disk.
    """
    if "/" not in candidate:
        return False
    if candidate.startswith((
        "!",
        "/",
        "~",
        "$",
        "-",
        "http://",
        "https://",
        "mailto:",
        "ftp://",
        "git@",
    )):
        return False
    forbidden_chars = set(" \t*?<>{}[]|='\",;()")
    if any(ch in forbidden_chars for ch in candidate) or "..." in candidate:
        return False
    first_seg = candidate.split("/", 1)[0].lower()
    if first_seg in NON_REPO_PATH_PREFIXES:
        return False
    suffix = Path(candidate).suffix.lower()
    return suffix in CHECKABLE_PATH_EXTENSIONS


def _check_live_paths_and_tasks(
    text: str,
    rel_path: str,
    file_parent: Path,
    ctx: _AuditContext,
) -> None:
    """Validate relative repo paths, markdown links, and ``pixi run`` tasks (``RUL008``).

    Args:
        text: File content string.
        rel_path: Relative POSIX path of the inspected file.
        file_parent: Parent directory of the inspected file.
        ctx: Shared audit context.
    """
    in_fence = False
    for line_no, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue

        if ctx.config.check_tasks and ctx.pixi_tasks:
            _check_pixi_tasks_on_line(line, line_no, rel_path, ctx)

        if not ctx.config.check_live_paths or in_fence:
            continue

        _check_links_and_inline_paths_on_line(line, line_no, rel_path, file_parent, ctx)


def _check_links_and_inline_paths_on_line(
    line: str,
    line_no: int,
    rel_path: str,
    file_parent: Path,
    ctx: _AuditContext,
) -> None:
    """Verify markdown links and concrete backticked relative paths on one line.

    Args:
        line: Source line text.
        line_no: 1-based line number.
        rel_path: Relative POSIX path of the inspected file.
        file_parent: Parent directory of the inspected file.
        ctx: Shared audit context.
    """
    line_without_code = INLINE_CODE_RE.sub("", line)
    for link_match in MARKDOWN_LINK_RE.finditer(line_without_code):
        target = link_match.group(2).strip()
        if URI_SCHEME_RE.match(target) or target.startswith(("mailto:", "#")):
            continue
        resolved = (file_parent / target).resolve()
        target_rel = _rel_posix(resolved, ctx.repo_root)
        if (
            not _is_ignored(target_rel, ctx.config.extra_ignore_paths)
            and not resolved.exists()
        ):
            ctx.findings.append(
                Finding(
                    code=HygieneCode.RUL008,
                    severity=Severity.ERROR,
                    path=rel_path,
                    line=line_no,
                    message=f"Broken relative markdown link: {target!r}.",
                    suggestion="Update or remove the broken relative path.",
                )
            )

    for code_match in INLINE_CODE_RE.finditer(line):
        cleaned = PATH_SUFFIX_RE.sub("", code_match.group(1).strip())
        if not _is_checkable_repo_path(cleaned):
            continue
        if _is_ignored(cleaned, ctx.config.extra_ignore_paths):
            continue
        if not (ctx.repo_root / cleaned).exists():
            ctx.findings.append(
                Finding(
                    code=HygieneCode.RUL008,
                    severity=Severity.ERROR,
                    path=rel_path,
                    line=line_no,
                    message=f"Referenced relative repository path does not exist: {cleaned!r}.",
                    suggestion="Fix the path or remove stale file references.",
                )
            )


def _check_pixi_tasks_on_line(
    line: str,
    line_no: int,
    rel_path: str,
    ctx: _AuditContext,
) -> None:
    """Verify ``pixi run <task>`` invocations on a single line exist in Pixi manifests.

    Args:
        line: Source line text.
        line_no: 1-based line number.
        rel_path: Relative POSIX path of the inspected file.
        ctx: Shared audit context.
    """
    for match in PIXI_RUN_RE.finditer(line):
        raw_tail = match.group(1).strip()
        try:
            tokens = shlex.split(raw_tail)
        except ValueError:
            tokens = raw_tail.split()

        raw_task_token = _extract_pixi_task_token(tokens)
        if raw_task_token is None:
            continue
        if any(ch in raw_task_token for ch in "<>*$/="):
            continue
        task_token = raw_task_token.rstrip(".,;:)]}'\"")
        if not task_token or "." in task_token:
            continue
        if task_token in KNOWN_PIXI_EXECUTABLES or task_token in ctx.pixi_tasks:
            continue
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL008,
                severity=Severity.ERROR,
                path=rel_path,
                line=line_no,
                message=f"Unknown pixi task {task_token!r} referenced in command.",
                suggestion="Align command with a defined [tasks] entry in pixi.toml or pyproject.toml.",
            )
        )


def _extract_pixi_task_token(tokens: Sequence[str]) -> str | None:
    """Skip leading ``pixi run`` CLI flags and return the task/command token.

    Args:
        tokens: Tokenized arguments following ``pixi run``.

    Returns:
        First positional token or ``None`` when no command token follows.
    """
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok in PIXI_FLAGS_WITH_ARG:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        return tok
    return None


def _check_root_size_caps(
    size_bytes: int,
    rel_path: str,
    ctx: _AuditContext,
) -> None:
    """Enforce L0 (plugin) and L1 (repo) root ``AGENTS.md`` byte caps.

    Args:
        size_bytes: Exact file size in bytes.
        rel_path: Relative POSIX path.
        ctx: Shared audit context.
    """
    config = ctx.config
    if config.profile is Profile.PLUGIN:
        if size_bytes > config.max_root_bytes:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.RUL004,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=(
                        f"Plugin rules/AGENTS.md size ({size_bytes} B) exceeds L0 cap "
                        f"({config.max_root_bytes} B)."
                    ),
                    suggestion=f"Keep plugin rules/AGENTS.md concise (<= {config.max_root_bytes} bytes).",
                )
            )
        elif size_bytes > config.target_root_bytes:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.RUL004,
                    severity=Severity.WARNING,
                    path=rel_path,
                    message=(
                        f"Plugin rules/AGENTS.md size ({size_bytes} B) exceeds L0 target "
                        f"({config.target_root_bytes} B)."
                    ),
                    suggestion=f"Trim plugin rules/AGENTS.md to <= {config.target_root_bytes} bytes.",
                )
            )
    elif size_bytes >= config.max_root_bytes:
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL004,
                severity=Severity.ERROR,
                path=rel_path,
                message=(
                    f"Root AGENTS.md size ({size_bytes} B) exceeds L1 hard cap "
                    f"({config.max_root_bytes} B)."
                ),
                suggestion="Move path/domain detail into scoped .agents/rules/*.md files.",
            )
        )
    elif size_bytes > config.target_root_bytes:
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL004,
                severity=Severity.WARNING,
                path=rel_path,
                message=(
                    f"Root AGENTS.md size ({size_bytes} B) exceeds L1 target "
                    f"({config.target_root_bytes} B)."
                ),
                suggestion="Trim root AGENTS.md to <= 6,500 bytes to protect always-on context budget.",
            )
        )


def _check_size_caps(
    size_bytes: int,
    rel_path: str,
    *,
    role: str,
    ctx: _AuditContext,
) -> None:
    """Enforce platform cliff and L0/L1/L2 file byte budgets (``RUL004``).

    Args:
        size_bytes: Exact file size in bytes.
        rel_path: Relative POSIX path.
        role: File role (``"root"`` or ``"rule"``).
        ctx: Shared audit context.
    """
    config = ctx.config
    if size_bytes >= config.max_platform_bytes:
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL004,
                severity=Severity.ERROR,
                path=rel_path,
                message=(
                    f"File size ({size_bytes} B) reaches/exceeds platform truncation cliff "
                    f"({config.max_platform_bytes} B)."
                ),
                suggestion="Condense or split content well below 24,000 bytes.",
            )
        )
        return

    if role == "root":
        _check_root_size_caps(size_bytes, rel_path, ctx)
    elif role == "rule":
        if size_bytes >= config.max_rule_bytes:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.RUL004,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=(
                        f"Scoped rule size ({size_bytes} B) reaches/exceeds L2 hard cap "
                        f"({config.max_rule_bytes} B)."
                    ),
                    suggestion="Trim scoped rule below 7,600 bytes (hard cap < 8,000 B).",
                )
            )
        elif size_bytes >= config.target_rule_bytes:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.RUL004,
                    severity=Severity.WARNING,
                    path=rel_path,
                    message=(
                        f"Scoped rule size ({size_bytes} B) reaches/exceeds L2 target "
                        f"({config.target_rule_bytes} B)."
                    ),
                    suggestion="Keep modular rules below 7,600 bytes.",
                )
            )


# ---------------------------------------------------------------------------
# Scope Validators: Root, Rules, Agents, Skills, Hooks
# ---------------------------------------------------------------------------


def _scan_repo_tree_for_dead_instruction_files(ctx: _AuditContext) -> None:
    """Detect dead nested ``AGENTS.md`` files and dual ``GEMINI.md`` files (``RUL007``).

    Args:
        ctx: Shared audit context.
    """
    allowed_agents_rel = (
        "rules/AGENTS.md" if ctx.config.profile is Profile.PLUGIN else "AGENTS.md"
    )

    for dirpath_str, dirnames, filenames in os.walk(ctx.repo_root):
        current_dir = Path(dirpath_str)
        rel_dir = _rel_posix(current_dir, ctx.repo_root)
        rel_prefix = "" if rel_dir == "." else f"{rel_dir}/"

        pruned: list[str] = []
        for dname in dirnames:
            child_rel = f"{rel_prefix}{dname}"
            if dname in DEFAULT_IGNORED_DIRS:
                continue
            if child_rel in {".agents/plugins", ".agents/teamwork"}:
                continue
            if _is_ignored(child_rel, ctx.config.extra_ignore_paths):
                continue
            pruned.append(dname)
        dirnames[:] = pruned

        for fname in filenames:
            file_rel = f"{rel_prefix}{fname}"
            if _is_ignored(file_rel, ctx.config.extra_ignore_paths):
                continue
            if fname == "GEMINI.md":
                ctx.findings.append(
                    Finding(
                        code=HygieneCode.RUL007,
                        severity=Severity.ERROR,
                        path=file_rel,
                        message="Dual/legacy GEMINI.md detected; standardize exclusively on AGENTS.md.",
                        suggestion="Consolidate instructions into AGENTS.md and remove GEMINI.md.",
                    )
                )
            elif fname == "AGENTS.md" and file_rel != allowed_agents_rel:
                if ctx.config.profile is Profile.PLUGIN and file_rel == "AGENTS.md":
                    continue
                ctx.findings.append(
                    Finding(
                        code=HygieneCode.RUL007,
                        severity=Severity.ERROR,
                        path=file_rel,
                        message=(
                            "Nested subdirectory AGENTS.md is silently ignored from repository root "
                            "(Antigravity walks upward only)."
                        ),
                        suggestion="Migrate subdirectory rules into 1-level .agents/rules/*.md with trigger: glob.",
                    )
                )


def _validate_root_scope(ctx: _AuditContext) -> tuple[str | None, int]:
    """Validate root/plugin ``AGENTS.md`` and discovery layout.

    Args:
        ctx: Shared audit context.

    Returns:
        Tuple of ``(root_text_or_none, always_on_tokens)``.
    """
    _scan_repo_tree_for_dead_instruction_files(ctx)

    if ctx.config.profile is Profile.PLUGIN:
        plugin_root_agents = ctx.repo_root / "AGENTS.md"
        if plugin_root_agents.is_file():
            ctx.findings.append(
                Finding(
                    code=HygieneCode.RUL001,
                    severity=Severity.ERROR,
                    path="AGENTS.md",
                    message="Top-level AGENTS.md at plugin root is ignored by Google Antigravity plugin runtime.",
                    suggestion="Move instructions into rules/AGENTS.md.",
                )
            )
        target_file = ctx.repo_root / "rules" / "AGENTS.md"
        rel_target = "rules/AGENTS.md"
    else:
        target_file = ctx.repo_root / "AGENTS.md"
        rel_target = "AGENTS.md"

    if not target_file.is_file():
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL001,
                severity=Severity.ERROR,
                path=rel_target,
                message=f"Missing required root instruction file {rel_target!r}.",
                suggestion=f"Create plain Markdown {rel_target} without YAML frontmatter.",
            )
        )
        return (None, 0)

    loaded = _read_utf8_and_check_bom(target_file, rel_target, ctx.findings)
    if loaded is None:
        return (None, 0)

    raw_bytes, text = loaded
    if text.replace("\r\n", "\n").startswith("---\n"):
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL002,
                severity=Severity.ERROR,
                path=rel_target,
                line=1,
                message=f"{rel_target} must be plain Markdown without YAML frontmatter.",
                suggestion=f"Remove leading '---' YAML frontmatter block from {rel_target}.",
            )
        )

    size_bytes = len(raw_bytes)
    tokens = estimate_tokens(text)
    ctx.metrics.append(
        FileMetric(
            path=rel_target,
            role="root",
            size_bytes=size_bytes,
            estimated_tokens=tokens,
            trigger="always_on",
        )
    )
    _check_size_caps(size_bytes, rel_target, role="root", ctx=ctx)
    scan_evergreen_and_secrets(
        text,
        rel_target,
        ctx.findings,
        check_evg003=ctx.config.evg003_enabled(ScanScope.ROOT),
    )
    _check_live_paths_and_tasks(text, rel_target, target_file.parent, ctx)

    ctx.findings.extend(
        Finding(
            code=HygieneCode.RUL009,
            severity=Severity.ERROR,
            path=rel_target,
            message=f"Required governance token missing from {rel_target}: {token!r}.",
            suggestion=f"Restore required invariant token {token!r} in {rel_target}.",
        )
        for token in ctx.config.required_tokens
        if token not in text
    )

    return (text, tokens)


def _validate_rule_trigger_schema(
    trigger: str,
    fm: ParsedFrontmatter,
    rel_path: str,
    findings: list[Finding],
) -> None:
    """Validate trigger-specific ``globs:`` and ``description:`` fields (``RUL006``).

    Args:
        trigger: Validated ``snake_case`` trigger name.
        fm: Parsed frontmatter object.
        rel_path: Relative POSIX path of the rule file.
        findings: Mutable findings list.
    """
    if trigger == "glob":
        globs_val = fm.data.get("globs")
        raw_globs = fm.raw_values.get("globs", "")
        if not isinstance(globs_val, str) or not globs_val.strip():
            findings.append(
                Finding(
                    code=HygieneCode.RUL006,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message="Rule with trigger 'glob' must declare a non-empty quoted comma-string 'globs:' field (not a YAML list).",
                    suggestion='Set globs: "*.py, **/*.py" as a quoted string.',
                )
            )
            return
        if raw_globs.startswith("*"):
            findings.append(
                Finding(
                    code=HygieneCode.RUL006,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message="Unquoted 'globs:' starting with '*' is invalid YAML syntax.",
                    suggestion='Quote the globs string (e.g., globs: "*.py, **/*.py").',
                )
            )
        if GLOB_BRACE_RE.search(globs_val):
            findings.append(
                Finding(
                    code=HygieneCode.RUL006,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=f"Rule 'globs:' contains disallowed brace expansion syntax: {globs_val!r}.",
                    suggestion="Expand '{a,b}' into explicit comma-separated glob patterns.",
                )
            )
    elif trigger == "model_decision":
        desc_val = fm.data.get("description")
        if not isinstance(desc_val, str) or not desc_val.strip():
            findings.append(
                Finding(
                    code=HygieneCode.RUL006,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message="Rule with trigger 'model_decision' must declare a non-empty 'description' field.",
                    suggestion="Add a concise description (<= 1,024 chars) with an explicit 'Don't use for...' boundary.",
                )
            )
            return
        stripped_desc = desc_val.strip()
        if len(stripped_desc) > MAX_DESCRIPTION_CHARS:
            findings.append(
                Finding(
                    code=HygieneCode.RUL006,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=(
                        f"Rule 'description' length ({len(stripped_desc)} chars) exceeds "
                        f"{MAX_DESCRIPTION_CHARS}-character limit."
                    ),
                    suggestion="Shorten description to <= 1,024 characters.",
                )
            )
        if not NEGATIVE_TRIGGER_RE.search(stripped_desc):
            findings.append(
                Finding(
                    code=HygieneCode.RUL006,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message="Rule with trigger 'model_decision' description lacks an explicit negative trigger (e.g., \"Don't use for...\").",
                    suggestion='Append a negative boundary clause such as "Don\'t use for ..." to description.',
                )
            )


def _validate_single_rule_file(rule_file: Path, ctx: _AuditContext) -> int:
    """Validate one modular rule markdown file and return its always-on token count.

    Args:
        rule_file: Path to the rule file.
        ctx: Shared audit context.

    Returns:
        Estimated always-on tokens contributed by this file (0 if scoped).
    """
    rel_path = _rel_posix(rule_file, ctx.repo_root)
    loaded = _read_utf8_and_check_bom(rule_file, rel_path, ctx.findings)
    if loaded is None:
        return 0

    raw_bytes, text = loaded
    size_bytes = len(raw_bytes)
    _check_size_caps(size_bytes, rel_path, role="rule", ctx=ctx)
    scan_evergreen_and_secrets(
        text,
        rel_path,
        ctx.findings,
        check_evg003=ctx.config.evg003_enabled(ScanScope.RULES),
    )
    _check_live_paths_and_tasks(text, rel_path, rule_file.parent, ctx)

    try:
        fm = parse_frontmatter(text)
    except FrontmatterError as exc:
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL002,
                severity=Severity.ERROR,
                path=rel_path,
                line=1,
                message=str(exc),
                suggestion="Add valid YAML frontmatter with strict snake_case 'trigger'.",
            )
        )
        tokens = estimate_tokens(text)
        ctx.metrics.append(
            FileMetric(
                path=rel_path,
                role="rule",
                size_bytes=size_bytes,
                estimated_tokens=tokens,
                trigger="always_on",
            )
        )
        return tokens

    trigger_raw = fm.data.get("trigger")
    trigger = str(trigger_raw).strip() if trigger_raw is not None else ""
    if trigger not in VALID_TRIGGERS:
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL003,
                severity=Severity.ERROR,
                path=rel_path,
                message=(
                    f"Invalid or missing rule trigger {trigger!r}. "
                    f"Must be strict snake_case: {', '.join(sorted(VALID_TRIGGERS))}."
                ),
                suggestion="Use one of: always_on, model_decision, glob, manual.",
            )
        )
        ctx.metrics.append(
            FileMetric(
                path=rel_path,
                role="rule",
                size_bytes=size_bytes,
                estimated_tokens=estimate_tokens(fm.body),
                trigger=trigger or None,
            )
        )
        return 0

    if ctx.config.profile is Profile.REPO and trigger in WORKSPACE_PROHIBITED_TRIGGERS:
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL005,
                severity=Severity.ERROR,
                path=rel_path,
                message=(
                    f"Workspace rule under .agents/rules/ uses prohibited trigger {trigger!r}; "
                    "only root AGENTS.md may load unconditionally."
                ),
                suggestion="Convert to trigger: glob (preferred) or trigger: model_decision with negative trigger.",
            )
        )

    _validate_rule_trigger_schema(trigger, fm, rel_path, ctx.findings)

    body_tokens = estimate_tokens(fm.body)
    ctx.metrics.append(
        FileMetric(
            path=rel_path,
            role="rule",
            size_bytes=size_bytes,
            estimated_tokens=body_tokens,
            trigger=trigger,
        )
    )
    return body_tokens if trigger == "always_on" else 0


def _validate_rules_scope(root_text: str | None, ctx: _AuditContext) -> int:
    """Validate 1-level modular rules directory and root index coverage.

    Args:
        root_text: Text of root ``AGENTS.md`` when loaded, else ``None``.
        ctx: Shared audit context.

    Returns:
        Sum of always-on tokens contributed by modular rule files.
    """
    rules_dir = (
        ctx.repo_root / "rules"
        if ctx.config.profile is Profile.PLUGIN
        else ctx.repo_root / ".agents" / "rules"
    )
    if not rules_dir.is_dir():
        return 0

    always_on_tokens = 0
    discovered_rule_files: list[Path] = []

    for entry in sorted(rules_dir.iterdir()):
        rel_entry = _rel_posix(entry, ctx.repo_root)
        if entry.name.startswith(".") or _is_ignored(
            rel_entry, ctx.config.extra_ignore_paths
        ):
            continue
        if entry.is_dir():
            ctx.findings.append(
                Finding(
                    code=HygieneCode.RUL007,
                    severity=Severity.ERROR,
                    path=rel_entry,
                    message=(
                        "Nested subdirectory inside rules directory is ignored by Google Antigravity "
                        "(rules are scanned strictly 1 level deep)."
                    ),
                    suggestion="Flatten rule markdown files directly into the rules directory.",
                )
            )
            continue
        if not entry.is_file() or entry.suffix.lower() != ".md":
            continue
        if ctx.config.profile is Profile.PLUGIN and entry.name == "AGENTS.md":
            continue
        if entry.name == "GEMINI.md":
            continue
        discovered_rule_files.append(entry)
        always_on_tokens += _validate_single_rule_file(entry, ctx)

    if ctx.config.check_rule_index and root_text is not None:
        for rule_file in discovered_rule_files:
            rule_rel = _rel_posix(rule_file, ctx.repo_root)
            if rule_file.name not in root_text and rule_rel not in root_text:
                ctx.findings.append(
                    Finding(
                        code=HygieneCode.RUL009,
                        severity=Severity.ERROR,
                        path="AGENTS.md",
                        message=f"Scoped rule {rule_rel!r} is not indexed in root AGENTS.md.",
                        suggestion=f"Add {rule_file.name} to the Progressive-Disclosure Index in AGENTS.md.",
                    )
                )

    return always_on_tokens


def _validate_agents_scope(ctx: _AuditContext) -> None:
    """Validate custom subagents under ``agents/`` or ``.agents/agents/`` (Stage 2).

    Args:
        ctx: Shared audit context.
    """
    legacy_subagents = ctx.repo_root / ".agents" / "subagents"
    if legacy_subagents.is_dir():
        ctx.findings.append(
            Finding(
                code=HygieneCode.AGT001,
                severity=Severity.ERROR,
                path=".agents/subagents",
                message="Deprecated .agents/subagents/ directory is ignored by Google Antigravity.",
                suggestion="Migrate subagent definitions into canonical .agents/agents/*.md.",
            )
        )

    agents_dir = (
        ctx.repo_root / "agents"
        if ctx.config.profile is Profile.PLUGIN
        else ctx.repo_root / ".agents" / "agents"
    )
    if not agents_dir.is_dir():
        return

    for entry in sorted(agents_dir.iterdir()):
        rel_entry = _rel_posix(entry, ctx.repo_root)
        if entry.name.startswith(".") or _is_ignored(
            rel_entry, ctx.config.extra_ignore_paths
        ):
            continue
        if entry.is_dir():
            ctx.findings.append(
                Finding(
                    code=HygieneCode.AGT001,
                    severity=Severity.ERROR,
                    path=rel_entry,
                    message="Nested subdirectory inside agents directory is ignored (agents scan 1 level deep).",
                    suggestion="Place subagent markdown files directly inside the agents directory.",
                )
            )
            continue
        if not entry.is_file() or entry.suffix.lower() != ".md":
            continue
        _validate_single_agent_file(entry, rel_entry, ctx)


def _validate_agent_tools_and_policy(
    fm: ParsedFrontmatter,
    rel_path: str,
    findings: list[Finding],
) -> None:
    """Validate subagent ``tools:`` allowlist and ``commandExecutionPolicy`` (``AGT004``-``AGT005``).

    Args:
        fm: Parsed frontmatter object.
        rel_path: Relative POSIX path.
        findings: Mutable findings list.
    """
    tools = fm.data.get("tools")
    if tools is not None:
        if not isinstance(tools, list) or not all(isinstance(t, str) for t in tools):
            findings.append(
                Finding(
                    code=HygieneCode.AGT004,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message="Subagent 'tools' field must be a list of active tool names.",
                    suggestion="Declare tools as a YAML list of active canonical tool names.",
                )
            )
        else:
            findings.extend(
                Finding(
                    code=HygieneCode.AGT004,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=f"Disallowed or retired tool name {tool!r} in subagent tools list.",
                    suggestion="Replace with active canonical Antigravity tool names (e.g., read_file, edit_file, run_command).",
                )
                for tool in tools
                if isinstance(tool, str)
                and (
                    tool in RETIRED_TOOL_NAMES
                    or (tool not in ACTIVE_AGENT_TOOLS and not tool.startswith("mcp_"))
                )
            )

    policy = fm.data.get("commandExecutionPolicy")
    if policy is not None and (
        not isinstance(policy, str) or policy not in ALLOWED_COMMAND_POLICIES
    ):
        findings.append(
            Finding(
                code=HygieneCode.AGT005,
                severity=Severity.ERROR,
                path=rel_path,
                message=f"Invalid commandExecutionPolicy {policy!r}.",
                suggestion="Use a valid policy such as 'sandbox', 'off', 'auto', or 'eager'.",
            )
        )


def _validate_single_agent_file(
    agent_file: Path,
    rel_path: str,
    ctx: _AuditContext,
) -> None:
    """Validate a single subagent markdown file (``AGT002``-``AGT005``).

    Args:
        agent_file: Path to subagent markdown file.
        rel_path: Relative POSIX path.
        ctx: Shared audit context.
    """
    loaded = _read_utf8_and_check_bom(
        agent_file, rel_path, ctx.findings, code_on_error=HygieneCode.AGT002
    )
    if loaded is None:
        return

    raw_bytes, text = loaded
    size_bytes = len(raw_bytes)
    scan_evergreen_and_secrets(
        text,
        rel_path,
        ctx.findings,
        check_evg003=ctx.config.evg003_enabled(ScanScope.AGENTS),
    )

    if size_bytes >= ctx.config.max_platform_bytes:
        ctx.findings.append(
            Finding(
                code=HygieneCode.AGT005,
                severity=Severity.ERROR,
                path=rel_path,
                message=(
                    f"Subagent file size ({size_bytes} B) reaches/exceeds platform cap "
                    f"({ctx.config.max_platform_bytes} B)."
                ),
                suggestion="Keep subagent instructions concise (< 24,000 bytes).",
            )
        )

    try:
        fm = parse_frontmatter(text)
    except FrontmatterError as exc:
        ctx.findings.append(
            Finding(
                code=HygieneCode.AGT002,
                severity=Severity.ERROR,
                path=rel_path,
                line=1,
                message=str(exc),
                suggestion="Add valid YAML frontmatter defining name, description, and model: inherit.",
            )
        )
        return

    ctx.metrics.append(
        FileMetric(
            path=rel_path,
            role="agent",
            size_bytes=size_bytes,
            estimated_tokens=estimate_tokens(fm.body),
        )
    )

    name = fm.data.get("name")
    if (
        not isinstance(name, str)
        or not KEBAB_NAME_RE.match(name)
        or name != agent_file.stem
    ):
        ctx.findings.append(
            Finding(
                code=HygieneCode.AGT002,
                severity=Severity.ERROR,
                path=rel_path,
                message=f"Subagent name {name!r} must be kebab-case and match filename stem {agent_file.stem!r}.",
                suggestion=f"Set name: {agent_file.stem} in frontmatter.",
            )
        )

    desc = fm.data.get("description")
    if (
        not isinstance(desc, str)
        or len(desc.strip()) < MIN_DESCRIPTION_CHARS
        or len(desc.strip()) > MAX_DESCRIPTION_CHARS
    ):
        ctx.findings.append(
            Finding(
                code=HygieneCode.AGT002,
                severity=Severity.ERROR,
                path=rel_path,
                message=(
                    f"Subagent description must be {MIN_DESCRIPTION_CHARS}..{MAX_DESCRIPTION_CHARS} characters."
                ),
                suggestion="Provide a clear subagent description and scope boundary.",
            )
        )

    if "thinking_level" in fm.data:
        ctx.findings.append(
            Finding(
                code=HygieneCode.AGT002,
                severity=Severity.ERROR,
                path=rel_path,
                message="Deprecated frontmatter key 'thinking_level' is unsupported.",
                suggestion="Remove 'thinking_level' and rely on native model defaults.",
            )
        )

    model = fm.data.get("model")
    if model is not None and (
        not isinstance(model, str) or model not in ALLOWED_ABSTRACT_MODELS
    ):
        ctx.findings.append(
            Finding(
                code=HygieneCode.AGT003,
                severity=Severity.ERROR,
                path=rel_path,
                message=(
                    f"Subagent model {model!r} must be an evergreen abstract tier "
                    f"({', '.join(sorted(ALLOWED_ABSTRACT_MODELS))}) or omitted."
                ),
                suggestion="Set model: inherit (or flash_lite, flash, pro).",
            )
        )

    _validate_agent_tools_and_policy(fm, rel_path, ctx.findings)


def _validate_skills_scope(ctx: _AuditContext) -> None:
    """Validate skill markdown files for evergreen hygiene and platform caps (Stage 2).

    Args:
        ctx: Shared audit context.
    """
    legacy_workflows = ctx.repo_root / ".agents" / "workflows"
    if legacy_workflows.is_dir():
        ctx.findings.append(
            Finding(
                code=HygieneCode.EVG004,
                severity=Severity.ERROR,
                path=".agents/workflows",
                message="Deprecated .agents/workflows/ directory detected; migrate to skills.",
                suggestion="Convert legacy workflows into .agents/skills/*/SKILL.md.",
            )
        )

    skills_dir = (
        ctx.repo_root / "skills"
        if ctx.config.profile is Profile.PLUGIN
        else ctx.repo_root / ".agents" / "skills"
    )
    if not skills_dir.is_dir():
        return

    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir() or skill_dir.name.startswith("."):
            continue
        rel_dir = _rel_posix(skill_dir, ctx.repo_root)
        if _is_ignored(rel_dir, ctx.config.extra_ignore_paths):
            continue
        for md_file in sorted(skill_dir.rglob("*.md")):
            rel_md = _rel_posix(md_file, ctx.repo_root)
            if _is_ignored(rel_md, ctx.config.extra_ignore_paths):
                continue
            loaded = _read_utf8_and_check_bom(md_file, rel_md, ctx.findings)
            if loaded is None:
                continue
            raw_bytes, text = loaded
            size_bytes = len(raw_bytes)
            scan_evergreen_and_secrets(
                text,
                rel_md,
                ctx.findings,
                check_evg003=ctx.config.evg003_enabled(ScanScope.SKILLS),
            )
            if md_file.name == "SKILL.md":
                ctx.metrics.append(
                    FileMetric(
                        path=rel_md,
                        role="skill",
                        size_bytes=size_bytes,
                        estimated_tokens=estimate_tokens(text),
                    )
                )
                if size_bytes >= ctx.config.max_platform_bytes:
                    ctx.findings.append(
                        Finding(
                            code=HygieneCode.RUL004,
                            severity=Severity.ERROR,
                            path=rel_md,
                            message=(
                                f"SKILL.md size ({size_bytes} B) reaches/exceeds platform cap "
                                f"({ctx.config.max_platform_bytes} B)."
                            ),
                            suggestion="Move long reference sections into references/.",
                        )
                    )


def _validate_hooks_scope(ctx: _AuditContext) -> None:
    """Validate ``hooks.json`` / ``.agents/hooks.json`` (``HOK001``-``HOK007``).

    Args:
        ctx: Shared audit context.
    """
    candidates = [
        ctx.repo_root / "hooks.json",
        ctx.repo_root / ".agents" / "hooks.json",
    ]
    for hooks_file in candidates:
        if not hooks_file.is_file():
            continue
        rel_path = _rel_posix(hooks_file, ctx.repo_root)
        if _is_ignored(rel_path, ctx.config.extra_ignore_paths):
            continue
        _validate_hooks_file(hooks_file, rel_path, ctx)


def _validate_hooks_file(
    hooks_file: Path,
    rel_path: str,
    ctx: _AuditContext,
) -> None:
    """Validate one hooks JSON manifest and referenced local hook scripts.

    Args:
        hooks_file: Path to ``hooks.json``.
        rel_path: Relative POSIX path.
        ctx: Shared audit context.
    """
    loaded = _read_utf8_and_check_bom(
        hooks_file, rel_path, ctx.findings, code_on_error=HygieneCode.HOK001
    )
    if loaded is None:
        return

    raw_bytes, text = loaded
    scan_evergreen_and_secrets(
        text,
        rel_path,
        ctx.findings,
        check_evg003=ctx.config.evg003_enabled(ScanScope.HOOKS),
    )
    ctx.metrics.append(
        FileMetric(
            path=rel_path,
            role="hooks",
            size_bytes=len(raw_bytes),
            estimated_tokens=estimate_tokens(text),
        )
    )

    try:
        raw_json = cast("object", json.loads(text))
    except json.JSONDecodeError as exc:
        ctx.findings.append(
            Finding(
                code=HygieneCode.HOK001,
                severity=Severity.ERROR,
                path=rel_path,
                line=exc.lineno,
                message=f"Malformed JSON in hooks manifest: {exc}",
            )
        )
        return

    data = _as_str_object_dict(raw_json)
    if data is None:
        ctx.findings.append(
            Finding(
                code=HygieneCode.HOK001,
                severity=Severity.ERROR,
                path=rel_path,
                message="Hooks manifest root must be a JSON object.",
            )
        )
        return

    for group_name, group_raw in data.items():
        group_cfg = _as_str_object_dict(group_raw)
        if group_cfg is None:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.HOK001,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=f"Hook group {group_name!r} must be a JSON object.",
                )
            )
            continue
        _validate_hook_group(group_name, group_cfg, hooks_file, ctx)


def _validate_hook_group(
    group_name: str,
    group_cfg: Mapping[str, object],
    hooks_file: Path,
    ctx: _AuditContext,
) -> None:
    """Validate lifecycle events inside one hook group object.

    Args:
        group_name: Hook group key.
        group_cfg: Hook group mapping.
        hooks_file: Path to the hooks manifest file.
        ctx: Shared audit context.
    """
    rel_path = _rel_posix(hooks_file, ctx.repo_root)
    for event_key, event_val in group_cfg.items():
        if event_key == "enabled":
            if not isinstance(event_val, bool):
                ctx.findings.append(
                    Finding(
                        code=HygieneCode.HOK001,
                        severity=Severity.ERROR,
                        path=rel_path,
                        message=f"'enabled' in hook group {group_name!r} must be a boolean.",
                    )
                )
            continue
        if event_key not in VALID_HOOK_EVENTS:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.HOK002,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=f"Invalid lifecycle event {event_key!r} in hook group {group_name!r}.",
                    suggestion=f"Use one of: {', '.join(sorted(VALID_HOOK_EVENTS))}.",
                )
            )
            continue
        if event_key in TOOL_HOOK_EVENTS:
            _validate_tool_event_entries(event_key, event_val, hooks_file, ctx)
        elif event_key in FLAT_HOOK_EVENTS:
            flat_handlers = _as_object_list(event_val)
            if flat_handlers is None:
                ctx.findings.append(
                    Finding(
                        code=HygieneCode.HOK004,
                        severity=Severity.ERROR,
                        path=rel_path,
                        message=f"Event {event_key!r} in hook group {group_name!r} must be a list of handlers.",
                    )
                )
                continue
            for handler in flat_handlers:
                _validate_hook_handler(handler, event_key, hooks_file, ctx)


def _validate_tool_event_entries(
    event_key: str,
    event_val: object,
    hooks_file: Path,
    ctx: _AuditContext,
) -> None:
    """Validate ``PreToolUse`` / ``PostToolUse`` matcher objects (``HOK003``).

    Args:
        event_key: Tool event name.
        event_val: Parsed JSON value for the event.
        hooks_file: Path to the hooks manifest file.
        ctx: Shared audit context.
    """
    rel_path = _rel_posix(hooks_file, ctx.repo_root)
    entries = _as_object_list(event_val)
    if entries is None:
        ctx.findings.append(
            Finding(
                code=HygieneCode.HOK003,
                severity=Severity.ERROR,
                path=rel_path,
                message=f"Tool event {event_key!r} must be an array of matcher objects.",
            )
        )
        return

    for raw_item in entries:
        item = _as_str_object_dict(raw_item)
        if item is None or "matcher" not in item or "hooks" not in item:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.HOK003,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=f"Tool event {event_key!r} entry must contain 'matcher' and 'hooks'.",
                )
            )
            continue
        matcher = item["matcher"]
        if not isinstance(matcher, str) or not matcher.strip():
            ctx.findings.append(
                Finding(
                    code=HygieneCode.HOK003,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=f"Tool event {event_key!r} 'matcher' must be a non-empty regex string.",
                )
            )
        else:
            try:
                re.compile(matcher)
            except re.error as exc:
                ctx.findings.append(
                    Finding(
                        code=HygieneCode.HOK003,
                        severity=Severity.ERROR,
                        path=rel_path,
                        message=f"Invalid regex in {event_key!r} matcher {matcher!r}: {exc}",
                    )
                )
            if retired := HOOK_MATCHER_RETIRED_RE.search(matcher):
                ctx.findings.append(
                    Finding(
                        code=HygieneCode.HOK003,
                        severity=Severity.ERROR,
                        path=rel_path,
                        message=(
                            f"Tool event {event_key!r} matcher references retired tool name "
                            f"{retired.group(0)!r}."
                        ),
                        suggestion="Replace with active tool names (e.g., edit_file|write_file|run_command).",
                    )
                )

        handlers = _as_object_list(item["hooks"])
        if handlers is None:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.HOK003,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=f"'hooks' inside {event_key!r} matcher must be a list.",
                )
            )
            continue
        for handler in handlers:
            _validate_hook_handler(handler, event_key, hooks_file, ctx)


def _validate_hook_handler(
    handler_raw: object,
    event_key: str,
    hooks_file: Path,
    ctx: _AuditContext,
) -> None:
    """Validate one hook handler object (``HOK004``-``HOK007``).

    Args:
        handler_raw: Parsed handler object.
        event_key: Parent lifecycle event name.
        hooks_file: Path to the hooks manifest file.
        ctx: Shared audit context.
    """
    rel_path = _rel_posix(hooks_file, ctx.repo_root)
    handler = _as_str_object_dict(handler_raw)
    if handler is None:
        ctx.findings.append(
            Finding(
                code=HygieneCode.HOK004,
                severity=Severity.ERROR,
                path=rel_path,
                message=f"Handler in {event_key!r} must be a JSON object.",
            )
        )
        return

    command = handler.get("command")
    if not isinstance(command, str) or not command.strip():
        ctx.findings.append(
            Finding(
                code=HygieneCode.HOK004,
                severity=Severity.ERROR,
                path=rel_path,
                message=f"Handler in {event_key!r} missing non-empty 'command' string.",
            )
        )
        return

    if "timeout" in handler:
        timeout = handler["timeout"]
        if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.HOK005,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=f"Handler timeout in {event_key!r} must be a positive integer (got {timeout!r}).",
                )
            )

    if event_key == "PreToolUse":
        for decision_key in ("decision", "permissionDecision"):
            if decision_key in handler:
                decision_val = handler[decision_key]
                if (
                    not isinstance(decision_val, str)
                    or decision_val not in VALID_PRE_TOOL_USE_DECISIONS
                ):
                    ctx.findings.append(
                        Finding(
                            code=HygieneCode.HOK007,
                            severity=Severity.ERROR,
                            path=rel_path,
                            message=(
                                f"Invalid PreToolUse {decision_key} {decision_val!r}; expected one of: "
                                f"{', '.join(sorted(VALID_PRE_TOOL_USE_DECISIONS))}."
                            ),
                        )
                    )

    if (
        INLINE_PYTHON_C_RE.search(command)
        and len(command) > MAX_INLINE_HOOK_COMMAND_CHARS
    ):
        ctx.findings.append(
            Finding(
                code=HygieneCode.HOK006,
                severity=Severity.ERROR,
                path=rel_path,
                message=(
                    f"Oversized inline 'python -c' hook command ({len(command)} chars > "
                    f"{MAX_INLINE_HOOK_COMMAND_CHARS}) in {event_key!r}."
                ),
                suggestion="Extract inline hook logic into an external tested script under .agents/scripts/ or scripts/hooks/.",
            )
        )

    _validate_hook_referenced_scripts(command, event_key, hooks_file, ctx)


def _is_within_repo(candidate: Path, resolved_root: Path) -> bool:
    """Return True when ``candidate`` is contained within ``resolved_root``.

    Args:
        candidate: Resolved path to check.
        resolved_root: Resolved repository root path.

    Returns:
        True if ``candidate`` lies inside ``resolved_root``.
    """
    return resolved_root in candidate.parents or candidate.parent == resolved_root


def _validate_hook_referenced_scripts(
    command: str,
    event_key: str,
    hooks_file: Path,
    ctx: _AuditContext,
) -> None:
    """Verify local script paths referenced in a hook command exist, are executable, and use valid decisions.

    Resolves relative tokens against ``hooks_file.parent`` first (Antigravity's
    hook execution CWD for ``.agents/hooks.json``), falling back to ``repo_root``.

    Args:
        command: Shell command string from hook handler.
        event_key: Parent lifecycle event name.
        hooks_file: Path to the hooks manifest file.
        ctx: Shared audit context.
    """
    rel_path = _rel_posix(hooks_file, ctx.repo_root)
    try:
        tokens = shlex.split(command)
    except ValueError:
        tokens = command.split()

    resolved_root = ctx.repo_root.resolve()
    hooks_dir = hooks_file.parent.resolve()
    for token in tokens:
        if token.startswith("-") or "${" in token:
            continue
        if not (
            token.endswith(SCRIPT_EXTENSIONS)
            or token.startswith(("./", "scripts/", ".agents/scripts/"))
        ):
            continue
        hooks_rel_path = (hooks_dir / token).resolve()
        repo_rel_path = (resolved_root / token).resolve()
        in_repo_hooks = _is_within_repo(hooks_rel_path, resolved_root)
        in_repo_root = _is_within_repo(repo_rel_path, resolved_root)
        if not in_repo_hooks and not in_repo_root:
            continue

        script_path: Path | None = None
        if in_repo_hooks and hooks_rel_path.is_file():
            script_path = hooks_rel_path
        elif in_repo_root and repo_rel_path.is_file():
            script_path = repo_rel_path

        if script_path is None:
            ctx.findings.append(
                Finding(
                    code=HygieneCode.HOK006,
                    severity=Severity.ERROR,
                    path=rel_path,
                    message=f"Hook command in {event_key!r} references missing script {token!r}.",
                )
            )
            continue
        script_rel = _rel_posix(script_path, resolved_root)
        if not os.access(script_path, os.X_OK):
            ctx.findings.append(
                Finding(
                    code=HygieneCode.HOK006,
                    severity=Severity.ERROR,
                    path=script_rel,
                    message=f"Hook script {token!r} lacks executable bit (+x).",
                    suggestion=f"Run chmod +x {script_rel}",
                )
            )
        if event_key == "PreToolUse":
            _audit_pre_tool_use_script_decisions(script_path, script_rel, ctx.findings)


def _audit_pre_tool_use_script_decisions(
    script_path: Path,
    script_rel: str,
    findings: list[Finding],
) -> None:
    """Statically verify ``PreToolUse`` decision literals inside a local hook script (``HOK007``).

    Args:
        script_path: Path to local hook script.
        script_rel: Relative POSIX path for diagnostics.
        findings: Mutable findings list.
    """
    try:
        content = script_path.read_text(encoding="utf-8")
    except OSError, UnicodeDecodeError:
        return
    for line_no, line in enumerate(content.splitlines(), start=1):
        for match in HOOK_DECISION_LITERAL_RE.finditer(line):
            val = match.group(1)
            if val not in VALID_PRE_TOOL_USE_DECISIONS:
                findings.append(
                    Finding(
                        code=HygieneCode.HOK007,
                        severity=Severity.ERROR,
                        path=script_rel,
                        line=line_no,
                        message=(
                            f"Invalid PreToolUse decision literal {val!r}; expected one of: "
                            f"{', '.join(sorted(VALID_PRE_TOOL_USE_DECISIONS))}."
                        ),
                    )
                )


# ---------------------------------------------------------------------------
# Orchestration & CLI Entrypoint
# ---------------------------------------------------------------------------


def run_hygiene_check(
    repo_root: Path,
    *,
    strict: bool = False,
    config: HygieneConfig | None = None,
    scope_override: Sequence[str] | None = None,
) -> HygieneReport:
    """Execute the configured evergreen agentic hygiene audit against ``repo_root``.

    Args:
        repo_root: Target repository root directory.
        strict: Treat warnings as failures when True.
        config: Optional pre-built HygieneConfig (defaults to loading ``pyproject.toml``).
        scope_override: Optional scan-scope override passed to ``load_config``.

    Returns:
        Immutable HygieneReport summarizing findings and budget metrics.
    """
    resolved_root = repo_root.resolve()
    active_config = (
        config
        if config is not None
        else load_config(resolved_root, scope_override=scope_override)
    )
    pixi_tasks: set[str] = (
        _load_pixi_tasks(resolved_root) if active_config.check_tasks else set()
    )
    ctx = _AuditContext(
        repo_root=resolved_root,
        config=active_config,
        pixi_tasks=pixi_tasks,
    )

    always_on_tokens = 0
    root_text: str | None = None

    if ScanScope.ROOT in active_config.scan_scope:
        root_text, root_tokens = _validate_root_scope(ctx)
        always_on_tokens += root_tokens

    if ScanScope.RULES in active_config.scan_scope:
        always_on_tokens += _validate_rules_scope(root_text, ctx)

    if always_on_tokens > active_config.max_always_on_tokens:
        ctx.findings.append(
            Finding(
                code=HygieneCode.RUL004,
                severity=Severity.ERROR,
                path="rules"
                if active_config.profile is Profile.PLUGIN
                else "AGENTS.md",
                message=(
                    f"Aggregate always-on rules budget ({always_on_tokens} estimated tokens) "
                    f"exceeds Google Antigravity {active_config.max_always_on_tokens}-token limit."
                ),
                suggestion="Condense always-on rules or convert modular rules to trigger: glob.",
            )
        )

    if ScanScope.AGENTS in active_config.scan_scope:
        _validate_agents_scope(ctx)

    if ScanScope.SKILLS in active_config.scan_scope:
        _validate_skills_scope(ctx)

    if ScanScope.HOOKS in active_config.scan_scope:
        _validate_hooks_scope(ctx)

    sorted_findings = tuple(
        sorted(
            ctx.findings, key=lambda f: (f.path, f.line or 0, f.code.value, f.message)
        )
    )
    sorted_scope = tuple(sorted(scope.value for scope in active_config.scan_scope))
    return HygieneReport(
        repo=resolved_root.as_posix(),
        profile=active_config.profile,
        scan_scope=sorted_scope,
        strict=strict,
        findings=sorted_findings,
        metrics=tuple(ctx.metrics),
        always_on_tokens=always_on_tokens,
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser.

    Returns:
        Configured ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        prog="check_agentic_hygiene",
        description="Validate Google Antigravity evergreen agentic hygiene across a repository or plugin.",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path(),
        help="Target repository root directory (default: current directory).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        dest="output_format",
        help="Output format (text or json).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as validation failures.",
    )
    parser.add_argument(
        "--scope",
        nargs="+",
        choices=tuple(s.value for s in ScanScope),
        default=None,
        help="Optional override for [tool.agentic-hygiene].scan_scope.",
    )
    return parser


class _CliArgs(argparse.Namespace):
    """Typed argparse namespace for the agentic hygiene CLI."""

    repo: Path
    output_format: str
    strict: bool
    scope: list[str] | None


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the agentic hygiene CLI.

    Args:
        argv: Optional CLI argument sequence (defaults to ``sys.argv[1:]``).

    Returns:
        Process exit code (0 on pass, 1 on failure or invalid config).
    """
    parser = build_parser()
    args = parser.parse_args(argv, namespace=_CliArgs())
    try:
        report = run_hygiene_check(
            args.repo,
            strict=args.strict,
            scope_override=args.scope,
        )
    except (OSError, ValueError, tomllib.TOMLDecodeError) as exc:
        sys.stderr.write(f"[ERROR] Failed to run agentic hygiene check: {exc}\n")
        return 1

    output = (
        report.to_json(indent=2)
        if args.output_format == "json"
        else report.format_text()
    )
    sys.stdout.write(f"{output}\n")
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
