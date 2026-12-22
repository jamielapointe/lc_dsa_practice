"""Typed domain models and constants for the lc_dsa_practice SPARK TDD CLI."""

from dataclasses import dataclass
from typing import Literal


TOOL_VERSION = "1.0.0"

ADACORE_SPARK_UG_URL = "https://docs.adacore.com/spark2014-docs/html/ug/index.html"
ADACORE_SPARK_RM_URL = "https://docs.adacore.com/spark2014-docs/html/lrm/index.html"
ACAA_ADA22_AMD1_URL = "http://www.ada-auth.org/standards/ada22_w_amd1.html"
ACAA_ADA22_LRM_TOC_URL = (
    "http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html"
)

type TrackName = Literal[
    "spark",
    "spark-c23",
    "spark-cpp23",
    "spark-c23-cpp23",
]
type PhaseName = Literal["red", "green"]
type AssuranceTier = Literal["Bronze", "Silver", "Gold"]
type ProofLevel = Literal[2, 4]

TRACKS: tuple[TrackName, ...] = (
    "spark",
    "spark-c23",
    "spark-cpp23",
    "spark-c23-cpp23",
)

PHASES: tuple[PhaseName, ...] = ("red", "green")
PROOF_LEVELS: tuple[ProofLevel, ...] = (2, 4)

DEFAULT_SCRATCH_REL_DIR = ".agents/scratch/spark_practice"
STATE_FILENAME = ".practice_state.json"


@dataclass(slots=True, frozen=True, kw_only=True)
class RequirementItem:
    """Single traceable safety requirement rendered inside SPEC.md."""

    req_id: str
    summary: str
    verification: str


@dataclass(slots=True, frozen=True, kw_only=True)
class SyntaxDeltaRow:
    """Side-by-side mental model delta row rendered inside SYNTAX_PRIMER.md."""

    concept: str
    c_cpp_python_view: str
    ada2022_spark_idiom: str
    safety_guarantee: str


@dataclass(slots=True, frozen=True, kw_only=True)
class ExerciseFile:
    """Single UTF-8 file emitted when scaffolding a practice exercise."""

    relative_path: str
    content: str


@dataclass(slots=True, frozen=True, kw_only=True)
class CurriculumModule:
    """Declarative specification for one curriculum or custom practice module."""

    module_id: str
    order: int
    slug: str
    title: str
    track: TrackName
    prefix: str
    assurance_tier: AssuranceTier
    ada_unit_names: tuple[str, ...]
    uses_sparklib: bool = False
    scenario_summary: str
    spark_focus: str
    common_trap: str
    ug_citations: tuple[str, ...]
    rm_citations: tuple[str, ...]
    requirements: tuple[RequirementItem, ...]
    syntax_rows: tuple[SyntaxDeltaRow, ...]
    primer_notes: tuple[str, ...]
    source_files: tuple[ExerciseFile, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class PracticeState:
    """Persisted local exercise progress inside gitignored scratch directories."""

    slug: str
    module_id: str
    title: str
    track: TrackName
    prefix: str
    is_custom: bool
    scaffolded_at: str
    red_verified: bool = False
    green_verified: bool = False
    green_level: int | None = None
    last_phase: PhaseName | None = None
    last_verified_at: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class StepResult:
    """Outcome of a single build, proof, hygiene, or test verification stage."""

    name: str
    passed: bool
    returncode: int
    command: tuple[str, ...]
    summary: str
    diagnostics: str = ""


@dataclass(slots=True, frozen=True, kw_only=True)
class VerifyReport:
    """Structured result emitted by ``spark-practice verify``."""

    slug: str
    exercise_dir: str
    track: TrackName
    phase: PhaseName
    level: int
    passed: bool
    unproved_vcs: int
    steps: tuple[StepResult, ...]
