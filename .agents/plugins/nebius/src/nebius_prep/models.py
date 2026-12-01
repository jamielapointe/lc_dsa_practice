"""Typed domain models for the Nebius infrastructure prep toolkit."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal


if TYPE_CHECKING:
    from pathlib import Path


type ProblemCategory = Literal[
    "in-place-buffers",
    "sliding-window",
    "trees-graphs-dfs",
    "intervals-scheduling",
    "systems-design-ds",
    "binary-search-bitmask",
]
type Difficulty = Literal["Easy", "Medium", "Hard"]
type InterviewRound = Literal[1, 2]
type TargetLanguage = Literal["cpp", "python", "rust", "go"]
type KataLanguage = Literal["python", "c23", "cpp23", "go"]
type VmArch = Literal["x86_64", "arm64"]
type TableClassification = Literal["command_output", "failure_matrix", "general"]
type SeverityLevel = Literal["SEV-1", "SEV-2"]

PROBLEM_CATEGORIES: tuple[ProblemCategory, ...] = (
    "in-place-buffers",
    "sliding-window",
    "trees-graphs-dfs",
    "intervals-scheduling",
    "systems-design-ds",
    "binary-search-bitmask",
)
DIFFICULTIES: tuple[Difficulty, ...] = ("Easy", "Medium", "Hard")
TARGET_LANGUAGES: tuple[TargetLanguage, ...] = ("cpp", "python", "rust", "go")
KATA_LANGUAGES: tuple[KataLanguage, ...] = ("python", "c23", "cpp23", "go")
VM_ARCHITECTURES: tuple[VmArch, ...] = ("x86_64", "arm64")


@dataclass(slots=True, frozen=True, kw_only=True)
class MarkdownTable:
    """Structured Markdown table extracted from a study reference document.

    Attributes:
        headers: Column header labels in left-to-right order.
        rows: Data rows stripped of separator formatting.
        classification: Semantic role inferred from column headers.
        line_start: One-based starting line number in the source file.
    """

    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    classification: TableClassification
    line_start: int

    def to_dict(self) -> dict[str, object]:
        """Serializes the table into a JSON-compatible dictionary.

        Returns:
            Dictionary representation of the parsed Markdown table.
        """
        return {
            "headers": list(self.headers),
            "rows": [list(row) for row in self.rows],
            "classification": self.classification,
            "line_start": self.line_start,
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class CodeSnippet:
    """Fenced code block extracted from a reference Markdown document.

    Attributes:
        language: Normalized info-string language tag (or ``text`` if untagged).
        code: Raw code block contents without enclosing fences.
        line_start: One-based opening fence line number.
    """

    language: str
    code: str
    line_start: int

    def to_dict(self) -> dict[str, object]:
        """Serializes the code snippet into a JSON-compatible dictionary.

        Returns:
            Dictionary representation of the code snippet.
        """
        return {
            "language": self.language,
            "code": self.code,
            "line_start": self.line_start,
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class InterviewerTrap:
    """Socratic systems follow-up trap extracted from reference material.

    Attributes:
        title: Concise trap name or topic label.
        question: Adversarial follow-up question posed by the interviewer.
        answer_summary: Technical invariant and mitigation summary.
        source_heading: Enclosing Markdown section heading.
    """

    title: str
    question: str
    answer_summary: str
    source_heading: str

    def to_dict(self) -> dict[str, object]:
        """Serializes the interviewer trap into a JSON-compatible dictionary.

        Returns:
            Dictionary representation of the interviewer follow-up trap.
        """
        return {
            "title": self.title,
            "question": self.question,
            "answer_summary": self.answer_summary,
            "source_heading": self.source_heading,
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class ReferenceSection:
    """Parsed chapter or module section inside a reference Markdown file.

    Attributes:
        section_id: Deterministic kebab-case slug for CLI and workflow lookup.
        heading: Cleaned heading text without Markdown markers.
        level: ATX heading depth (1 through 6).
        line_start: One-based starting line of the section.
        line_end: One-based ending line (inclusive) of the section.
        summary: Opening technical prose summary for the section.
        tables: Markdown tables located directly within this section.
        code_snippets: Fenced code blocks located within this section.
        interviewer_traps: Follow-up traps extracted from this section.
    """

    section_id: str
    heading: str
    level: int
    line_start: int
    line_end: int
    summary: str
    tables: tuple[MarkdownTable, ...] = ()
    code_snippets: tuple[CodeSnippet, ...] = ()
    interviewer_traps: tuple[InterviewerTrap, ...] = ()

    def to_dict(self) -> dict[str, object]:
        """Serializes the section into a JSON-compatible dictionary.

        Returns:
            Dictionary representation of the reference section.
        """
        return {
            "section_id": self.section_id,
            "heading": self.heading,
            "level": self.level,
            "line_start": self.line_start,
            "line_end": self.line_end,
            "summary": self.summary,
            "tables": [table.to_dict() for table in self.tables],
            "code_snippets": [snippet.to_dict() for snippet in self.code_snippets],
            "interviewer_traps": [trap.to_dict() for trap in self.interviewer_traps],
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class ReferenceDocument:
    """Parsed representation of a single Markdown file in ``references/``.

    Attributes:
        file_name: Basename of the Markdown file.
        file_path: Resolved string path to the Markdown file.
        title: Document title from YAML frontmatter or top-level H1 heading.
        frontmatter: Optional parsed YAML frontmatter dictionary.
        byte_size: File size in bytes on disk.
        sections: Ordered tuple of sections extracted from the document.
        command_tables: Command-to-output tables aggregated across sections.
        failure_matrices: Failure-mode matrices aggregated across sections.
        interviewer_traps: Follow-up traps aggregated across sections.
        code_snippets: Fenced code snippets aggregated across sections.
    """

    file_name: str
    file_path: str
    title: str
    frontmatter: dict[str, object]
    byte_size: int
    sections: tuple[ReferenceSection, ...]
    command_tables: tuple[MarkdownTable, ...]
    failure_matrices: tuple[MarkdownTable, ...]
    interviewer_traps: tuple[InterviewerTrap, ...]
    code_snippets: tuple[CodeSnippet, ...]

    def to_dict(self) -> dict[str, object]:
        """Serializes the document metadata and extracted artifacts.

        Returns:
            Dictionary representation of the reference document.
        """
        return {
            "file_name": self.file_name,
            "file_path": self.file_path,
            "title": self.title,
            "frontmatter": dict(self.frontmatter),
            "byte_size": self.byte_size,
            "section_count": len(self.sections),
            "command_table_count": len(self.command_tables),
            "failure_matrix_count": len(self.failure_matrices),
            "interviewer_trap_count": len(self.interviewer_traps),
            "code_snippet_count": len(self.code_snippets),
            "sections": [sec.to_dict() for sec in self.sections],
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class CorpusSnapshot:
    """Aggregated result of scanning a reference Markdown directory.

    Attributes:
        references_dir: String path of the scanned directory.
        documents: Tuple of parsed Markdown documents sorted by filename.
    """

    references_dir: str
    documents: tuple[ReferenceDocument, ...]

    @property
    def total_sections(self) -> int:
        """Total number of sections across all scanned documents."""
        return sum(len(doc.sections) for doc in self.documents)

    @property
    def total_command_tables(self) -> int:
        """Total number of command-to-output tables across all documents."""
        return sum(len(doc.command_tables) for doc in self.documents)

    @property
    def total_failure_matrices(self) -> int:
        """Total number of failure matrices across all documents."""
        return sum(len(doc.failure_matrices) for doc in self.documents)

    @property
    def total_traps(self) -> int:
        """Total number of interviewer follow-up traps across all documents."""
        return sum(len(doc.interviewer_traps) for doc in self.documents)

    @property
    def total_snippets(self) -> int:
        """Total number of fenced code snippets across all documents."""
        return sum(len(doc.code_snippets) for doc in self.documents)

    def to_dict(self) -> dict[str, object]:
        """Serializes the corpus snapshot into a JSON-compatible dictionary.

        Returns:
            Dictionary summary and per-document breakdown of the corpus.
        """
        return {
            "references_dir": self.references_dir,
            "document_count": len(self.documents),
            "total_sections": self.total_sections,
            "total_command_tables": self.total_command_tables,
            "total_failure_matrices": self.total_failure_matrices,
            "total_traps": self.total_traps,
            "total_snippets": self.total_snippets,
            "documents": [doc.to_dict() for doc in self.documents],
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class ProblemEntry:
    """Curated Free or LeetCode Premium problem mapped to Nebius interview expectations.

    Attributes:
        frontend_id: Public LeetCode problem number.
        slug: Exact LeetCode URL slug.
        title: Public problem title.
        difficulty: Official LeetCode difficulty tier.
        category: Nebius Round 1 / Round 2 pattern bucket.
        rounds: Applicable Nebius interview rounds (1, 2, or both).
        is_paid_only: ``True`` when the problem requires LeetCode Premium (supported via
            ``LEETCODE_SESSION`` in ``~/.env``); ``False`` for public problems.
        nebius_rationale: Non-spoiler infrastructure context for asking this task.
        production_constraints: Non-spoiler production quality requirements.
        systems_followup_anchor: Post-solve Nebius infrastructure scale-up topic.
    """

    frontend_id: int
    slug: str
    title: str
    difficulty: Difficulty
    category: ProblemCategory
    rounds: tuple[InterviewRound, ...]
    is_paid_only: bool = False
    nebius_rationale: str
    production_constraints: tuple[str, ...]
    systems_followup_anchor: str

    def leetcode_setup_prompt(self, language: TargetLanguage) -> str:
        """Formats the exact ``/leetcode-setup`` slash prompt without spoilers.

        Args:
            language: Requested implementation language.

        Returns:
            Slash-command invocation string for ``leetcode-setup``.
        """
        return f"/leetcode-setup {self.slug} {language}"

    def to_dict(self, language: TargetLanguage = "python") -> dict[str, object]:
        """Serializes the problem entry without leaking algorithmic hints.

        Args:
            language: Target language used to render ``leetcode_setup_prompt``.

        Returns:
            JSON-compatible dictionary representation of the problem entry.
        """
        return {
            "frontend_id": self.frontend_id,
            "slug": self.slug,
            "title": self.title,
            "difficulty": self.difficulty,
            "category": self.category,
            "rounds": list(self.rounds),
            "is_paid_only": self.is_paid_only,
            "nebius_rationale": self.nebius_rationale,
            "production_constraints": list(self.production_constraints),
            "systems_followup_anchor": self.systems_followup_anchor,
            "leetcode_setup_prompt": self.leetcode_setup_prompt(language),
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class MockPairRecommendation:
    """Two-problem 90-minute Nebius Round 2 live-coding mock specification.

    Attributes:
        language: Selected implementation language.
        problem_one: Warm-up / core production Medium problem (~35-40 minutes).
        problem_two: Stretch Medium-Hard or Hard problem (~45-50 minutes).
        language_support_note: Toolchain integration guidance for ``language``.
    """

    language: TargetLanguage
    problem_one: ProblemEntry
    problem_two: ProblemEntry
    language_support_note: str

    def to_dict(self) -> dict[str, object]:
        """Serializes the two-problem Round 2 mock pair.

        Returns:
            JSON-compatible dictionary with zero algorithmic spoilers.
        """
        return {
            "language": self.language,
            "language_support_note": self.language_support_note,
            "time_budget_minutes": 90,
            "problem_one": self.problem_one.to_dict(self.language),
            "problem_two": self.problem_two.to_dict(self.language),
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class LabScenario:
    """Specification for a Broken GCP VM Troubleshooting Lab scenario.

    Attributes:
        lab_id: Kebab-case scenario identifier.
        title: Human-readable incident title.
        severity: Simulated NOC alert severity.
        domain: Infrastructure subsystem under test.
        default_arch: Default target CPU architecture (`x86_64` or `arm64`).
        gcp_machine_type: Low-cost Ubuntu 24.04 LTS machine family for GCP drills.
        reference_anchor: Nebius study corpus module/chapter anchor.
        summary: Non-spoiler symptom summary for catalog listing.
        mission_brief_md: PagerDuty/NOC incident brief with zero root-cause spoilers.
        hints_md: Progressive Tier 1/2/3 hints plus full post-mortem.
        inject_fault_body: Shell body executed after workstation safety checks pass.
        verify_fix_body: Deterministic grader body returning 0 when remediated.
        remediate_body: Reference remediation script body for self-testing.
    """

    lab_id: str
    title: str
    severity: SeverityLevel
    domain: str
    default_arch: VmArch
    gcp_machine_type: str
    reference_anchor: str
    summary: str
    mission_brief_md: str
    hints_md: str
    inject_fault_body: str
    verify_fix_body: str
    remediate_body: str

    def to_metadata_dict(self) -> dict[str, object]:
        """Serializes non-spoiler scenario metadata for ``list-labs``.

        Returns:
            JSON-compatible metadata dictionary without leaking hints.
        """
        return {
            "lab_id": self.lab_id,
            "title": self.title,
            "severity": self.severity,
            "domain": self.domain,
            "default_arch": self.default_arch,
            "gcp_machine_type": self.gcp_machine_type,
            "reference_anchor": self.reference_anchor,
            "summary": self.summary,
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class GeneratedLabBundle:
    """Filesystem manifest returned after generating a troubleshooting lab bundle.

    Attributes:
        lab_id: Scenario identifier written to disk.
        output_dir: Directory containing generated lab scripts and Markdown docs.
        files: Ordered tuple of generated file paths.
    """

    lab_id: str
    output_dir: Path
    files: tuple[Path, ...]

    def to_dict(self) -> dict[str, object]:
        """Serializes the generated bundle manifest.

        Returns:
            JSON-compatible dictionary listing the output path and files.
        """
        return {
            "lab_id": self.lab_id,
            "output_dir": str(self.output_dir),
            "files": [str(path) for path in self.files],
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class KataSpec:
    """Metadata and invariant contract for a Nebius infrastructure coding kata.

    Attributes:
        kata_id: Kebab-case kata identifier.
        title: Human-readable kata title.
        domain: Infrastructure subsystem modeled by the kata.
        reference_anchor: Nebius study corpus chapter/module anchor.
        summary: Concise problem description.
        invariants: Production engineering invariants enforced by the test suite.
    """

    kata_id: str
    title: str
    domain: str
    reference_anchor: str
    summary: str
    invariants: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        """Serializes kata metadata for ``list-katas``.

        Returns:
            JSON-compatible dictionary describing the kata.
        """
        return {
            "kata_id": self.kata_id,
            "title": self.title,
            "domain": self.domain,
            "reference_anchor": self.reference_anchor,
            "summary": self.summary,
            "invariants": list(self.invariants),
        }


@dataclass(slots=True, frozen=True, kw_only=True)
class GeneratedKataBundle:
    """Filesystem manifest returned after generating a TDD-red kata workspace.

    Attributes:
        kata_id: Kata identifier written to disk.
        language: Target language (`python`, `c23`, `cpp23`, or `go` for Go 1.27+ / 1.27.4).
        output_dir: Generated kata directory path.
        files: Ordered tuple of generated file paths.
    """

    kata_id: str
    language: KataLanguage
    output_dir: Path
    files: tuple[Path, ...]

    def to_dict(self) -> dict[str, object]:
        """Serializes the generated kata manifest.

        Returns:
            JSON-compatible dictionary listing output directory and files.
        """
        return {
            "kata_id": self.kata_id,
            "language": self.language,
            "output_dir": str(self.output_dir),
            "files": [str(path) for path in self.files],
        }
