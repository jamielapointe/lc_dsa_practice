#!/usr/bin/env python3
"""CLI for scaffolding and verifying SPARK Ada 2022 & C23/C++23 robotics katas.

Subcommands:
  - ``list [--track <track>] [--json]``
  - ``next [--track <track>] [--output-dir <dir>] [--json]``
  - ``scaffold <id-or-slug> [--output-dir <dir>] [--force] [--json]``
  - ``scaffold-custom <slug> --track <track> [--title "<Title>"] [--prefix <PREFIX>] [--output-dir <dir>] [--force] [--json]``
  - ``verify <slug-or-dir> --phase <red|green> [--level 2|4] [--output-dir <dir>] [--json]``
  - ``status [--output-dir <dir>] [--json]``
"""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, cast

from scripts.tools.spark_practice_catalog import (
    REPO_ROOT,
    collect_status_entries,
    list_modules,
    resolve_curriculum_module,
    scaffold_custom_exercise,
    scaffold_module,
    select_next_module,
)
from scripts.tools.spark_practice_models import (
    PHASES,
    PROOF_LEVELS,
    TRACKS,
    CurriculumModule,
    PhaseName,
    TrackName,
)
from scripts.tools.spark_practice_verify import verify_exercise


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


def _module_summary_dict(module: CurriculumModule) -> dict[str, object]:
    """Serialize a ``CurriculumModule`` into concise CLI metadata.

    Returns:
        JSON-serializable module summary dictionary.
    """
    return {
        "module_id": module.module_id,
        "order": module.order,
        "slug": module.slug,
        "title": module.title,
        "track": module.track,
        "prefix": module.prefix,
        "assurance_tier": module.assurance_tier,
        "uses_sparklib": module.uses_sparklib,
        "scenario_summary": module.scenario_summary,
        "spark_focus": module.spark_focus,
    }


def _emit_json(payload: object) -> None:
    """Write formatted JSON payload to stdout."""
    sys.stdout.write(json.dumps(payload, indent=2) + "\n")


def _build_parser() -> argparse.ArgumentParser:
    """Construct the ``spark-practice`` CLI parser and subcommands.

    Returns:
        Configured ``argparse.ArgumentParser``.
    """
    parser = argparse.ArgumentParser(
        prog="spark-practice",
        description=(
            "OS-agnostic SPARK Ada 2022 + ISO C23/C++23 robotics & autonomous "
            "vehicle TDD practice CLI."
        ),
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_list = sub.add_parser("list", help="List the 14 progressive curriculum modules.")
    p_list.add_argument(
        "--track", choices=TRACKS, default=None, help="Filter by track."
    )
    p_list.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_next = sub.add_parser(
        "next", help="Recommend the next unfinished curriculum module."
    )
    p_next.add_argument(
        "--track", choices=TRACKS, default=None, help="Filter by track."
    )
    p_next.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Practice scratch root override (defaults to .agents/scratch/spark_practice).",
    )
    p_next.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_scaf = sub.add_parser("scaffold", help="Scaffold a built-in curriculum module.")
    p_scaf.add_argument("identifier", help="Module ID (01..14) or slug.")
    p_scaf.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Destination root or leaf directory (defaults to .agents/scratch/spark_practice/<slug>/).",
    )
    p_scaf.add_argument(
        "--force", action="store_true", help="Overwrite existing files."
    )
    p_scaf.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_cust = sub.add_parser(
        "scaffold-custom",
        help="Scaffold a custom robotics/AV safety scenario across any track.",
    )
    p_cust.add_argument("slug", help="Snake_case slug for the custom scenario.")
    p_cust.add_argument(
        "--track",
        choices=TRACKS,
        required=True,
        help="Target language track (spark, spark-c23, spark-cpp23, spark-c23-cpp23).",
    )
    p_cust.add_argument("--title", type=str, default=None, help="Scenario title.")
    p_cust.add_argument(
        "--prefix",
        type=str,
        default=None,
        help="Traceable requirement prefix (e.g. AEB, LIDAR).",
    )
    p_cust.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Destination root or leaf directory.",
    )
    p_cust.add_argument(
        "--force", action="store_true", help="Overwrite existing files."
    )
    p_cust.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_ver = sub.add_parser(
        "verify",
        help="Verify red-phase anti-spoiler failure or green-phase Gold proof + tests.",
    )
    p_ver.add_argument("target", help="Exercise slug, numeric ID, or directory path.")
    p_ver.add_argument(
        "--phase",
        choices=PHASES,
        required=True,
        help="Verification phase: 'red' (compile + fail tests) or 'green' (gnatprove + pass tests).",
    )
    p_ver.add_argument(
        "--level",
        type=int,
        choices=PROOF_LEVELS,
        default=4,
        help="gnatprove proof level for --phase green (2 or 4; default 4).",
    )
    p_ver.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Optional practice scratch root for resolving slugs.",
    )
    p_ver.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_stat = sub.add_parser("status", help="Inspect local red/green exercise progress.")
    p_stat.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Practice scratch root override (defaults to .agents/scratch/spark_practice).",
    )
    p_stat.add_argument("--json", action="store_true", help="Emit JSON output.")

    return parser


def _cmd_list(args: argparse.Namespace) -> int:
    """Execute ``spark-practice list``.

    Returns:
        Exit code ``0``.
    """
    track = cast("TrackName | None", args.track)
    modules = list_modules(track)
    if bool(args.json):
        _emit_json({
            "track_filter": track,
            "count": len(modules),
            "modules": [_module_summary_dict(m) for m in modules],
        })
        return 0

    for mod in modules:
        sys.stdout.write(
            f"[{mod.module_id}] {mod.slug} ({mod.track}, {mod.assurance_tier}) — {mod.title}\n"
        )
    return 0


def _cmd_next(args: argparse.Namespace) -> int:
    """Execute ``spark-practice next``.

    Returns:
        Exit code ``0``.
    """
    track = cast("TrackName | None", args.track)
    out_dir = cast("Path | None", args.output_dir)
    next_mod, progress_state = select_next_module(
        track=track,
        output_dir=out_dir,
        repo_root=REPO_ROOT,
    )
    if bool(args.json):
        _emit_json({
            "track_filter": track,
            "progression_state": progress_state,
            "next_module": (
                _module_summary_dict(next_mod) if next_mod is not None else None
            ),
        })
        return 0

    if next_mod is None:
        sys.stdout.write("All matching curriculum modules are green_verified!\n")
        return 0
    sys.stdout.write(
        f"Next module ({progress_state}): [{next_mod.module_id}] {next_mod.slug} "
        f"({next_mod.track}) — {next_mod.title}\n"
    )
    return 0


def _cmd_scaffold(args: argparse.Namespace) -> int:
    """Execute ``spark-practice scaffold``.

    Returns:
        Exit code ``0``.
    """
    mod = resolve_curriculum_module(cast("str", args.identifier))
    target_dir = scaffold_module(
        mod,
        output_dir=cast("Path | None", args.output_dir),
        force=bool(args.force),
        is_custom=False,
        repo_root=REPO_ROOT,
    )
    if bool(args.json):
        _emit_json({
            "slug": mod.slug,
            "module_id": mod.module_id,
            "track": mod.track,
            "title": mod.title,
            "prefix": mod.prefix,
            "exercise_dir": str(target_dir),
        })
        return 0

    sys.stdout.write(
        f"Scaffolded [{mod.module_id}] {mod.slug} ({mod.track}) -> {target_dir}\n"
    )
    return 0


def _cmd_scaffold_custom(args: argparse.Namespace) -> int:
    """Execute ``spark-practice scaffold-custom``.

    Returns:
        Exit code ``0``.
    """
    mod, target_dir = scaffold_custom_exercise(
        slug=cast("str", args.slug),
        track=cast("TrackName", args.track),
        output_dir=cast("Path | None", args.output_dir),
        force=bool(args.force),
        meta=(cast("str | None", args.title), cast("str | None", args.prefix)),
    )
    if bool(args.json):
        _emit_json({
            "slug": mod.slug,
            "module_id": mod.module_id,
            "track": mod.track,
            "title": mod.title,
            "prefix": mod.prefix,
            "exercise_dir": str(target_dir),
        })
        return 0

    sys.stdout.write(
        f"Scaffolded custom scenario {mod.slug} ({mod.track}) -> {target_dir}\n"
    )
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    """Execute ``spark-practice verify``.

    Returns:
        Exit code ``0`` when verification passes, ``1`` otherwise.
    """
    report = verify_exercise(
        cast("str", args.target),
        phase=cast("PhaseName", args.phase),
        level=cast("int", args.level),
        output_dir=cast("Path | None", args.output_dir),
        repo_root=REPO_ROOT,
    )
    if bool(args.json):
        _emit_json(asdict(report))
        return 0 if report.passed else 1

    verdict = "PASS" if report.passed else "FAIL"
    sys.stdout.write(
        f"[{verdict}] {report.slug} ({report.track}) --phase {report.phase}\n"
    )
    for step in report.steps:
        tag = "OK" if step.passed else "FAIL"
        sys.stdout.write(f"  [{tag}] {step.name}: {step.summary}\n")
        if not step.passed and step.diagnostics:
            sys.stderr.write(f"{step.diagnostics}\n")
    return 0 if report.passed else 1


def _cmd_status(args: argparse.Namespace) -> int:
    """Execute ``spark-practice status``.

    Returns:
        Exit code ``0``.
    """
    entries = collect_status_entries(
        cast("Path | None", args.output_dir),
        repo_root=REPO_ROOT,
    )
    if bool(args.json):
        _emit_json({"count": len(entries), "exercises": entries})
        return 0

    for row in entries:
        sys.stdout.write(
            f"[{row['module_id']}] {row['slug']} ({row['track']}): {row['status']}\n"
        )
    return 0


_COMMAND_HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    "list": _cmd_list,
    "next": _cmd_next,
    "scaffold": _cmd_scaffold,
    "scaffold-custom": _cmd_scaffold_custom,
    "verify": _cmd_verify,
    "status": _cmd_status,
}


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for ``python -m scripts.tools.spark_practice``.

    Args:
        argv: Optional sequence of CLI arguments overriding ``sys.argv[1:]``.

    Returns:
        Process exit status code (``0`` on success, non-zero on error).
    """
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    handler = _COMMAND_HANDLERS.get(cast("str", args.subcommand))
    if handler is None:
        parser.print_help(sys.stderr)
        return 2

    try:
        return handler(args)
    except (FileExistsError, FileNotFoundError, RuntimeError, ValueError) as err:
        if bool(getattr(args, "json", False)):
            _emit_json({"error": str(err)})
        else:
            sys.stderr.write(f"[ERROR] {err}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
