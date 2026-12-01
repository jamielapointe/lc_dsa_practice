"""Cyclopts CLI entrypoint for ``python -m nebius_prep`` / ``pixi run nebius-prep``."""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter

from nebius_prep.catalog import (
    PREMIUM_AUTH_NOTE,
    build_mock_pair,
    language_support_note,
    list_problems,
    recommend_problems,
)
from nebius_prep.corpus import find_section, scan_corpus
from nebius_prep.katas import generate_kata, list_katas
from nebius_prep.labs import generate_lab, list_labs, scaffold_custom_lab
from nebius_prep.models import (
    Difficulty,
    InterviewRound,
    KataLanguage,
    ProblemCategory,
    TargetLanguage,
    VmArch,
)


# Retain runtime references for Cyclopts PEP 649 CLI parameter resolution.
_CYCLOPTS_RUNTIME_TYPES: tuple[object, ...] = (
    Path,
    Difficulty,
    InterviewRound,
    KataLanguage,
    ProblemCategory,
    TargetLanguage,
    VmArch,
)


app = App(
    name="nebius-prep",
    help=(
        "Nebius AI Infrastructure & Live Coding preparation toolkit: scan study "
        "corpora, recommend Free and LeetCode Premium drills, and generate GCP VM "
        "labs & Go 1.27+ / C++23 / C23 / Python 3.15 katas."
    ),
)


@Parameter(name="*")
@dataclass(slots=True, frozen=True, kw_only=True)
class ProblemQueryFlags:
    """Shared CLI filter flags for querying the Nebius Free + LeetCode Premium catalog.

    Attributes:
        interview_round: Optional Nebius round filter (1 or 2).
        category: Optional Nebius pattern category filter.
        difficulty: Optional LeetCode difficulty filter (`Easy`, `Medium`, `Hard`).
        language: Target implementation language (`cpp`, `python`, `rust`, `go`).
        free_only: Restrict results to public non-Premium (`is_paid_only=False`) problems.
        as_json: Emit machine-readable JSON instead of human-readable tables.
    """

    interview_round: Annotated[
        InterviewRound | None,
        Parameter(name=["--round", "-r"]),
    ] = None
    category: Annotated[
        ProblemCategory | None,
        Parameter(name=["--category", "-c"]),
    ] = None
    difficulty: Annotated[
        Difficulty | None,
        Parameter(name=["--difficulty", "-d"]),
    ] = None
    language: Annotated[
        TargetLanguage,
        Parameter(name=["--language", "--lang", "-l"]),
    ] = "python"
    free_only: Annotated[bool, Parameter(name="--free-only")] = False
    as_json: Annotated[bool, Parameter(name="--json")] = False


def _emit(text: str) -> None:
    """Writes a single trailing-newline block to standard output.

    Args:
        text: Rendered CLI text or JSON string.
    """
    sys.stdout.write(f"{text}\n")


def _emit_json(payload: object) -> None:
    """Serializes ``payload`` as indented UTF-8 JSON to standard output.

    Args:
        payload: JSON-serializable Python object.
    """
    _emit(json.dumps(payload, indent=2, sort_keys=False))


@app.command(name="corpus-scan")
def cli_corpus_scan(
    *,
    references_dir: Annotated[
        Path | None,
        Parameter(name=["--references-dir", "-r"]),
    ] = None,
    as_json: Annotated[bool, Parameter(name="--json")] = False,
) -> None:
    """Scans reference Markdown files for sections, tables, traps, and snippets.

    Args:
        references_dir: Optional directory override for ``references/*.md``.
        as_json: Emit full structured JSON snapshot.
    """
    snapshot = scan_corpus(references_dir)
    if as_json:
        _emit_json(snapshot.to_dict())
        return

    lines = [
        f"Nebius Corpus Snapshot ({snapshot.references_dir})",
        (
            f"Documents: {len(snapshot.documents)} | Sections: {snapshot.total_sections} | "
            f"Cmd Tables: {snapshot.total_command_tables} | "
            f"Failure Matrices: {snapshot.total_failure_matrices} | "
            f"Traps: {snapshot.total_traps} | Snippets: {snapshot.total_snippets}"
        ),
    ]
    lines.extend(
        f"  - {doc.file_name} ({doc.byte_size} B): {len(doc.sections)} sections, "
        f"{len(doc.interviewer_traps)} traps, {len(doc.code_snippets)} snippets"
        for doc in snapshot.documents
    )
    _emit("\n".join(lines))


@app.command(name="list-problems")
def cli_list_problems(
    *,
    flags: ProblemQueryFlags = ProblemQueryFlags(),
) -> None:
    """Lists curated Free and LeetCode Premium problems mapped to Nebius Round 1 & 2.

    Args:
        flags: Optional round, category, difficulty, language, `--free-only`, and JSON flags.
    """
    entries = list_problems(
        interview_round=flags.interview_round,
        category=flags.category,
        difficulty=flags.difficulty,
        include_paid=not flags.free_only,
    )
    if flags.as_json:
        _emit_json([entry.to_dict(flags.language) for entry in entries])
        return

    scope_label = "Free-Only" if flags.free_only else "Free + Premium"
    lines = [
        f"Curated Nebius Problems ({len(entries)} matches, {scope_label}, language={flags.language}):",
    ]
    for entry in entries:
        rounds_label = ",".join(f"R{r}" for r in entry.rounds)
        access_badge = " [Premium]" if entry.is_paid_only else ""
        lines.append(
            f"  [{entry.frontend_id:>4}]{access_badge} {entry.slug} ({entry.difficulty}, "
            f"{entry.category}, {rounds_label}) -> {entry.leetcode_setup_prompt(flags.language)}"
        )
    if any(entry.is_paid_only for entry in entries):
        lines.append(f"Note: {PREMIUM_AUTH_NOTE}")
    _emit("\n".join(lines))


@app.command(name="recommend")
def cli_recommend(
    *,
    flags: ProblemQueryFlags = ProblemQueryFlags(),
    count: Annotated[int, Parameter(name=["--count", "-n"])] = 1,
    seed: Annotated[int | None, Parameter(name="--seed")] = None,
) -> None:
    """Recommends non-spoiler Nebius LeetCode drills with /leetcode-setup prompts.

    Args:
        flags: Round, category, difficulty, language, `--free-only`, and JSON output flags.
        count: Number of problems to recommend.
        seed: Optional integer seed for deterministic selection.
    """
    include_paid = not flags.free_only
    picks = recommend_problems(
        interview_round=flags.interview_round,
        category=flags.category,
        difficulty=flags.difficulty,
        include_paid=include_paid,
        count=count,
        seed=seed,
    )
    if flags.as_json:
        _emit_json({
            "language": flags.language,
            "include_paid": include_paid,
            "language_support_note": language_support_note(flags.language),
            "recommendations": [item.to_dict(flags.language) for item in picks],
        })
        return

    lines = [
        f"Nebius Recommendation ({len(picks)} selected, language={flags.language}):",
        f"Note: {language_support_note(flags.language)}",
    ]
    for item in picks:
        access_badge = " [Premium]" if item.is_paid_only else ""
        lines.extend([
            f"  - #{item.frontend_id}{access_badge} {item.title} (`{item.slug}`, {item.difficulty}, {item.category})",
            f"    Prompt: {item.leetcode_setup_prompt(flags.language)}",
        ])
        if item.is_paid_only:
            lines.append(f"    Auth Note: {PREMIUM_AUTH_NOTE}")
        lines.extend([
            f"    Why Nebius Asks: {item.nebius_rationale}",
            f"    Post-Solve Systems Follow-Up: {item.systems_followup_anchor}",
        ])
    _emit("\n".join(lines))


@Parameter(name="*")
@dataclass(slots=True, frozen=True, kw_only=True)
class MockPairFlags:
    """CLI options for ``mock-pair``.

    Attributes:
        language: Target implementation language (`cpp`, `python`, `rust`, `go`).
        category: Optional category constraint for Problem 1.
        pair_id: Optional curated pair identifier (`R2-P1` through `R2-P10`).
        free_only: Restrict pairing to public non-Premium (`is_paid_only=False`) problems.
        seed: Optional integer seed for reproducible pairing.
        as_json: Emit structured JSON output.
    """

    language: Annotated[
        TargetLanguage,
        Parameter(name=["--language", "--lang", "-l"]),
    ] = "python"
    category: Annotated[
        ProblemCategory | None,
        Parameter(name=["--category", "-c"]),
    ] = None
    pair_id: Annotated[
        str | None,
        Parameter(name="--pair-id"),
    ] = None
    free_only: Annotated[bool, Parameter(name="--free-only")] = False
    seed: Annotated[int | None, Parameter(name="--seed")] = None
    as_json: Annotated[bool, Parameter(name="--json")] = False


@app.command(name="mock-pair")
def cli_mock_pair(
    *,
    flags: MockPairFlags = MockPairFlags(),
) -> None:
    """Generates a 90-minute Round 2 pair with zero algorithmic spoilers.

    Args:
        flags: Language, category, optional curated `--pair-id`, `--free-only`, seed, and JSON flags.
    """
    pair = build_mock_pair(
        language=flags.language,
        category=flags.category,
        pair_id=flags.pair_id,
        include_paid=not flags.free_only,
        seed=flags.seed,
    )
    if flags.as_json:
        _emit_json(pair.to_dict())
        return

    p1 = pair.problem_one
    p2 = pair.problem_two
    p1_badge = " [Premium]" if p1.is_paid_only else ""
    p2_badge = " [Premium]" if p2.is_paid_only else ""
    lines = [
        f"Nebius 90-Minute Round 2 Live Coding Mock Pair (language={pair.language})",
        f"Note: {pair.language_support_note}",
        f"  Problem 1 (~35-40m, {p1.difficulty}): #{p1.frontend_id}{p1_badge} {p1.title} (`{p1.slug}`)",
        f"    Setup: {p1.leetcode_setup_prompt(pair.language)}",
        f"  Problem 2 (~45-50m, {p2.difficulty}): #{p2.frontend_id}{p2_badge} {p2.title} (`{p2.slug}`)",
        f"    Setup: {p2.leetcode_setup_prompt(pair.language)}",
    ]
    if p1.is_paid_only or p2.is_paid_only:
        lines.append(f"  Auth Note: {PREMIUM_AUTH_NOTE}")
    _emit("\n".join(lines))


@app.command(name="list-labs")
def cli_list_labs(
    *,
    as_json: Annotated[bool, Parameter(name="--json")] = False,
) -> None:
    """Lists the 6 built-in Nebius Broken GCP VM Troubleshooting Labs.

    Args:
        as_json: Emit structured JSON metadata.
    """
    scenarios = list_labs()
    if as_json:
        _emit_json([sc.to_metadata_dict() for sc in scenarios])
        return

    lines = [
        f"Built-In Nebius Broken GCP VM Labs ({len(scenarios)}):",
        *[
            f"  - {sc.lab_id} [{sc.severity}, default={sc.default_arch}/{sc.gcp_machine_type}]: {sc.summary}"
            for sc in scenarios
        ],
    ]
    _emit("\n".join(lines))


@app.command(name="generate-lab")
def cli_generate_lab(
    lab_id: str = "ssh-phase-a-pam-dns-stall",
    *,
    output_dir: Annotated[
        Path | None,
        Parameter(name=["--output-dir", "--out-dir", "-o"]),
    ] = None,
    arch: Annotated[VmArch | None, Parameter(name="--arch")] = None,
    as_json: Annotated[bool, Parameter(name="--json")] = False,
) -> None:
    """Generates a 6-file Broken GCP VM Troubleshooting Lab into scratch space.

    Args:
        lab_id: Built-in scenario identifier (defaults to ``ssh-phase-a-pam-dns-stall``).
        output_dir: Optional output directory override.
        arch: Optional VM architecture override (`x86_64` or `arm64`).
        as_json: Emit JSON manifest of generated files.
    """
    bundle = generate_lab(lab_id, output_dir=output_dir, arch=arch)
    if as_json:
        _emit_json(bundle.to_dict())
        return

    lines = [
        f"Generated Nebius Lab `{bundle.lab_id}` -> {bundle.output_dir}",
        *[f"  - {file_path.name}" for file_path in bundle.files],
    ]
    _emit("\n".join(lines))


@Parameter(name="*")
@dataclass(slots=True, frozen=True, kw_only=True)
class CustomLabFlags:
    """CLI options for ``scaffold-custom-lab``.

    Attributes:
        references_dir: Optional directory override for ``references/*.md``.
        output_dir: Optional output directory override.
        custom_lab_id: Optional explicit kebab-case lab identifier (`--lab-id`).
        arch: Target GCP VM architecture (`x86_64` or `arm64`).
        as_json: Emit JSON manifest of generated files.
    """

    references_dir: Annotated[
        Path | None,
        Parameter(name=["--references-dir", "-r"]),
    ] = None
    output_dir: Annotated[
        Path | None,
        Parameter(name=["--output-dir", "--out-dir", "-o"]),
    ] = None
    custom_lab_id: Annotated[
        str | None,
        Parameter(name=["--lab-id", "--custom-lab-id"]),
    ] = None
    arch: Annotated[VmArch, Parameter(name="--arch")] = "x86_64"
    as_json: Annotated[bool, Parameter(name="--json")] = False


@app.command(name="scaffold-custom-lab")
def cli_scaffold_custom_lab(
    section_query: str,
    *,
    flags: CustomLabFlags = CustomLabFlags(),
) -> None:
    """Scaffolds a custom lab skeleton from any parsed reference corpus section.

    Args:
        section_query: Section ID slug or case-insensitive heading substring.
        flags: References directory, output path, custom lab ID, arch, and JSON flags.
    """
    snapshot = scan_corpus(flags.references_dir)
    doc, section = find_section(snapshot, section_query)
    bundle = scaffold_custom_lab(
        doc,
        section,
        output_dir=flags.output_dir,
        custom_lab_id=flags.custom_lab_id,
        arch=flags.arch,
    )
    if flags.as_json:
        _emit_json(bundle.to_dict())
        return
    _emit(f"Scaffolded custom lab `{bundle.lab_id}` -> {bundle.output_dir}")


@app.command(name="list-katas")
def cli_list_katas(
    *,
    as_json: Annotated[bool, Parameter(name="--json")] = False,
) -> None:
    """Lists the 6 built-in Nebius multi-language infrastructure coding katas.

    Args:
        as_json: Emit structured JSON metadata.
    """
    specs = list_katas()
    if as_json:
        _emit_json([spec.to_dict() for spec in specs])
        return

    lines = [
        f"Built-In Nebius Infrastructure Katas ({len(specs)}):",
        *[f"  - {spec.kata_id}: {spec.title} ({spec.domain})" for spec in specs],
    ]
    _emit("\n".join(lines))


@app.command(name="generate-kata")
def cli_generate_kata(
    kata_id: str = "fencing-token-cas-lease",
    *,
    language: Annotated[
        KataLanguage,
        Parameter(name=["--lang", "--language", "-l"]),
    ] = "python",
    output_dir: Annotated[
        Path | None,
        Parameter(name=["--output-dir", "--out-dir", "-o"]),
    ] = None,
    as_json: Annotated[bool, Parameter(name="--json")] = False,
) -> None:
    """Generates a TDD-red infrastructure kata in Python 3.15, C23, C++23, or Go 1.27+.

    Args:
        kata_id: Built-in kata identifier (defaults to ``fencing-token-cas-lease``).
        language: Target kata language (`python`, `c23`, `cpp23`, or `go` for Go 1.27+ / 1.27.4).
        output_dir: Optional output directory override.
        as_json: Emit JSON manifest of generated files.
    """
    bundle = generate_kata(kata_id, language=language, output_dir=output_dir)
    if as_json:
        _emit_json(bundle.to_dict())
        return

    lines = [
        f"Generated Nebius Kata `{bundle.kata_id}` ({bundle.language}) -> {bundle.output_dir}",
        *[f"  - {file_path.name}" for file_path in bundle.files],
    ]
    _emit("\n".join(lines))


def main(tokens: list[str] | None = None) -> None:
    """Executes the ``nebius-prep`` Cyclopts CLI application.

    Args:
        tokens: Optional explicit argument vector for programmatic testing.
    """
    if tokens is None:
        app()
    else:
        app(tokens, result_action="return_value")


if __name__ == "__main__":
    main()
