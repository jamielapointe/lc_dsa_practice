"""Catalog lookup, progression tracking, and disk scaffolding for spark_practice."""

import datetime
import json
from dataclasses import asdict
from pathlib import Path
from typing import cast

from scripts.tools.spark_practice_curriculum_a import MODULES_01_TO_06
from scripts.tools.spark_practice_curriculum_b import MODULES_07_TO_12
from scripts.tools.spark_practice_curriculum_c import MODULES_13_TO_14
from scripts.tools.spark_practice_models import (
    DEFAULT_SCRATCH_REL_DIR,
    STATE_FILENAME,
    TRACKS,
    CurriculumModule,
    PhaseName,
    PracticeState,
    TrackName,
)
from scripts.tools.spark_practice_templates import (
    assemble_module_files,
    build_custom_module,
)


REPO_ROOT = Path(__file__).resolve().parents[2]

CURRICULUM_MODULES: tuple[CurriculumModule, ...] = (
    *MODULES_01_TO_06,
    *MODULES_07_TO_12,
    *MODULES_13_TO_14,
)


def list_modules(track: TrackName | None = None) -> tuple[CurriculumModule, ...]:
    """Return all curriculum modules, optionally filtered by ``track``.

    Args:
        track: Optional track filter (``spark``, ``spark-c23``, ``spark-cpp23``, ``spark-c23-cpp23``).

    Returns:
        Ordered tuple of matching ``CurriculumModule`` definitions.
    """
    if track is None:
        return CURRICULUM_MODULES
    return tuple(mod for mod in CURRICULUM_MODULES if mod.track == track)


def resolve_curriculum_module(identifier: str) -> CurriculumModule:
    """Resolve a curriculum module by slug, 2-digit ID, integer ID, or short slug.

    Args:
        identifier: User-supplied module ID or slug (e.g. ``"01"``, ``"1"``, or full slug).

    Returns:
        Matching ``CurriculumModule`` record.

    Raises:
        ValueError: If no built-in curriculum module matches ``identifier``.
    """
    needle = identifier.strip().lower()
    padded_id = f"{int(needle):02d}" if needle.isdigit() else needle

    for mod in CURRICULUM_MODULES:
        short_slug = mod.slug.split("_", 1)[1] if "_" in mod.slug else mod.slug
        if needle in {mod.slug, mod.module_id.lower(), short_slug}:
            return mod
        if padded_id == mod.module_id.lower():
            return mod

    valid = ", ".join(f"{m.module_id} ({m.slug})" for m in CURRICULUM_MODULES)
    raise ValueError(
        f"Unknown curriculum module {identifier!r}. Available modules: {valid}"
    )


def resolve_scratch_root(
    output_dir: Path | None = None,
    *,
    repo_root: Path = REPO_ROOT,
) -> Path:
    """Resolve the base directory holding scaffolded practice exercises.

    Args:
        output_dir: Optional user-provided directory override.
        repo_root: Repository root path for resolving the default scratch directory.

    Returns:
        Resolved absolute ``Path`` to the practice scratch root.
    """
    if output_dir is not None:
        return output_dir.resolve()
    return (repo_root / DEFAULT_SCRATCH_REL_DIR).resolve()


def resolve_scaffold_target_dir(
    slug: str,
    output_dir: Path | None = None,
    *,
    repo_root: Path = REPO_ROOT,
) -> Path:
    """Resolve the exact destination directory for scaffolding ``slug``.

    Args:
        slug: Normalized exercise slug.
        output_dir: Optional ``--output-dir`` override (either parent root or leaf dir).
        repo_root: Repository root path.

    Returns:
        Absolute path to the target exercise directory.
    """
    if output_dir is None:
        return resolve_scratch_root(None, repo_root=repo_root) / slug
    resolved = output_dir.resolve()
    if resolved.name == slug or (resolved / "practice.gpr").is_file():
        return resolved
    return resolved / slug


def load_practice_state(exercise_dir: Path) -> PracticeState | None:
    """Load ``.practice_state.json`` from an exercise directory if present.

    Args:
        exercise_dir: Directory containing a scaffolded exercise.

    Returns:
        Parsed ``PracticeState`` instance, or ``None`` if absent or unreadable.
    """
    state_path = exercise_dir / STATE_FILENAME
    if not state_path.is_file():
        return None
    try:
        raw_obj: object = json.loads(state_path.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return None
    if not isinstance(raw_obj, dict):
        return None

    data = cast("dict[str, object]", raw_obj)
    track_raw = str(data.get("track", "spark"))
    track_val: TrackName = "spark"
    for candidate in TRACKS:
        if track_raw == candidate:
            track_val = candidate
            break
    last_phase_raw = data.get("last_phase")
    last_phase: PhaseName | None = (
        cast("PhaseName", last_phase_raw)
        if last_phase_raw in {"red", "green"}
        else None
    )
    green_lvl_raw = data.get("green_level")
    green_level = green_lvl_raw if isinstance(green_lvl_raw, int) else None
    last_ver_raw = data.get("last_verified_at")
    last_verified_at = last_ver_raw if isinstance(last_ver_raw, str) else None

    return PracticeState(
        slug=str(data.get("slug", exercise_dir.name)),
        module_id=str(data.get("module_id", "CUSTOM")),
        title=str(data.get("title", exercise_dir.name)),
        track=track_val,
        prefix=str(data.get("prefix", "CUSTOM")),
        is_custom=bool(data.get("is_custom", False)),
        scaffolded_at=str(data.get("scaffolded_at", "")),
        red_verified=bool(data.get("red_verified", False)),
        green_verified=bool(data.get("green_verified", False)),
        green_level=green_level,
        last_phase=last_phase,
        last_verified_at=last_verified_at,
    )


def save_practice_state(exercise_dir: Path, state: PracticeState) -> None:
    """Persist ``PracticeState`` into ``<exercise_dir>/.practice_state.json``.

    Args:
        exercise_dir: Directory containing the scaffolded exercise.
        state: State record to serialize.
    """
    state_path = exercise_dir / STATE_FILENAME
    state_path.write_text(
        json.dumps(asdict(state), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def scaffold_module(
    module: CurriculumModule,
    *,
    output_dir: Path | None = None,
    force: bool = False,
    is_custom: bool = False,
    repo_root: Path = REPO_ROOT,
) -> Path:
    """Write all files for ``module`` to disk and initialize ``.practice_state.json``.

    Args:
        module: Curriculum or custom exercise definition.
        output_dir: Optional destination override.
        force: Overwrite existing exercise files when ``True``.
        is_custom: Whether ``module`` was created via ``scaffold-custom``.
        repo_root: Repository root path.

    Returns:
        Absolute ``Path`` to the scaffolded exercise directory.

    Raises:
        FileExistsError: If ``practice.gpr`` or ``SPEC.md`` already exists without ``force``.
    """
    target_dir = resolve_scaffold_target_dir(
        module.slug,
        output_dir,
        repo_root=repo_root,
    )
    if not force and (
        (target_dir / "practice.gpr").exists() or (target_dir / "SPEC.md").exists()
    ):
        raise FileExistsError(
            f"Exercise directory already exists at {target_dir}; pass --force to overwrite."
        )

    target_dir.mkdir(parents=True, exist_ok=True)
    for item in assemble_module_files(module):
        dest = target_dir / item.relative_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(item.content, encoding="utf-8")

    now_iso = datetime.datetime.now(datetime.UTC).isoformat()
    state = PracticeState(
        slug=module.slug,
        module_id=module.module_id,
        title=module.title,
        track=module.track,
        prefix=module.prefix,
        is_custom=is_custom,
        scaffolded_at=now_iso,
    )
    save_practice_state(target_dir, state)
    return target_dir


def scaffold_custom_exercise(
    *,
    slug: str,
    track: TrackName,
    output_dir: Path | None = None,
    force: bool = False,
    meta: tuple[str | None, str | None] = (None, None),
) -> tuple[CurriculumModule, Path]:
    """Build and write a custom practice scenario across any of the 4 tracks.

    Args:
        slug: User-chosen slug for the custom scenario.
        track: Selected track name.
        output_dir: Optional output directory override.
        force: Overwrite existing files when ``True``.
        meta: Optional ``(title, prefix)`` overrides for the custom exercise.

    Returns:
        Tuple of ``(generated_module, exercise_dir)``.
    """
    title, prefix = meta
    custom_mod = build_custom_module(
        slug=slug,
        track=track,
        title=title,
        prefix=prefix,
    )
    target_dir = scaffold_module(
        custom_mod,
        output_dir=output_dir,
        force=force,
        is_custom=True,
        repo_root=REPO_ROOT,
    )
    return custom_mod, target_dir


def select_next_module(
    *,
    track: TrackName | None = None,
    output_dir: Path | None = None,
    repo_root: Path = REPO_ROOT,
) -> tuple[CurriculumModule | None, str]:
    """Identify the next unfinished curriculum module for the learner.

    Args:
        track: Optional track filter.
        output_dir: Optional practice root directory override.
        repo_root: Repository root path.

    Returns:
        Tuple ``(next_module_or_none, progression_state)`` where state is one of
        ``"not_started"``, ``"scaffolded"``, ``"red_verified"``, or ``"completed"``.
    """
    scratch_root = resolve_scratch_root(output_dir, repo_root=repo_root)
    candidates = list_modules(track)
    for mod in candidates:
        ex_dir = scratch_root / mod.slug
        if not (ex_dir / "practice.gpr").is_file():
            return mod, "not_started"
        state = load_practice_state(ex_dir)
        if state is None or not state.green_verified:
            status_label = (
                "red_verified"
                if state is not None and state.red_verified
                else "scaffolded"
            )
            return mod, status_label
    return None, "completed"


def _status_row_for_dir(
    ex_dir: Path,
    fallback_mod: CurriculumModule | None,
) -> dict[str, object]:
    """Build a serializable status dictionary for one curriculum or custom kata.

    Returns:
        JSON-serializable status dictionary for ``ex_dir``.
    """
    scaffolded = (ex_dir / "practice.gpr").is_file()
    state = load_practice_state(ex_dir) if scaffolded else None
    slug = (
        fallback_mod.slug
        if fallback_mod is not None
        else (state.slug if state is not None else ex_dir.name)
    )
    mod_id = (
        fallback_mod.module_id
        if fallback_mod is not None
        else (state.module_id if state is not None else "CUSTOM")
    )
    title = (
        fallback_mod.title
        if fallback_mod is not None
        else (state.title if state is not None else ex_dir.name)
    )
    track = (
        fallback_mod.track
        if fallback_mod is not None
        else (state.track if state is not None else "spark")
    )
    red_ok = state.red_verified if state is not None else False
    green_ok = state.green_verified if state is not None else False
    phase_status = (
        "green_verified"
        if green_ok
        else (
            "red_verified"
            if red_ok
            else ("scaffolded" if scaffolded else "not_started")
        )
    )
    return {
        "module_id": mod_id,
        "slug": slug,
        "title": title,
        "track": track,
        "is_custom": fallback_mod is None,
        "status": phase_status,
        "scaffolded": scaffolded,
        "red_verified": red_ok,
        "green_verified": green_ok,
        "green_level": state.green_level if state is not None else None,
        "last_phase": state.last_phase if state is not None else None,
        "last_verified_at": state.last_verified_at if state is not None else None,
        "exercise_dir": str(ex_dir),
    }


def collect_status_entries(
    output_dir: Path | None = None,
    *,
    repo_root: Path = REPO_ROOT,
) -> list[dict[str, object]]:
    """Collect progress records across all 14 curriculum modules and custom katas.

    Args:
        output_dir: Optional scratch root or single-exercise directory override.
        repo_root: Repository root path.

    Returns:
        Ordered list of status dictionaries suitable for table or JSON output.
    """
    scratch_root = resolve_scratch_root(output_dir, repo_root=repo_root)
    if (scratch_root / "practice.gpr").is_file():
        known = {m.slug: m for m in CURRICULUM_MODULES}.get(scratch_root.name)
        return [_status_row_for_dir(scratch_root, known)]

    rows: list[dict[str, object]] = []
    curriculum_slugs: set[str] = set()
    for mod in CURRICULUM_MODULES:
        curriculum_slugs.add(mod.slug)
        rows.append(_status_row_for_dir(scratch_root / mod.slug, mod))

    if scratch_root.is_dir():
        rows.extend(
            _status_row_for_dir(child, None)
            for child in sorted(scratch_root.iterdir())
            if child.is_dir()
            and child.name not in curriculum_slugs
            and (child / "practice.gpr").is_file()
        )
    return rows
