"""Antigravity run_workflow script for parallel SPARK practice scenario synthesis.

Orchestrates multi-agent synthesis and `--phase red` verification of OS-agnostic
physical robotics and autonomous vehicle SPARK Ada 2022 + ISO C23 / C++23 FFI
practice katas inside `.agents/scratch/spark_practice/<slug>/`.

Invoke via Antigravity's `run_workflow` tool:
  - ScriptPath:
      "/abs/path/to/.agents/plugins/spark-practice/skills/spark-tdd-coach/workflows/synthesize_scenarios.py"
  - Description:
      "Synthesize and red-verify parallel SPARK Ada 2022 robotics/AV katas"
  - Args (optional):
      {
        "topics": [
          "AV steer-by-wire rate limiter with NaN ingress guard",
          "6-DOF collaborative arm power-envelope C23 to SPARK gate"
        ],
        "tracks": ["spark", "spark-c23"],
        "max_scenarios": 2,
        "output_root": ".agents/scratch/spark_practice"
      }
"""

import builtins
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, cast


if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence


VALID_TRACKS: tuple[str, ...] = (
    "spark",
    "spark-c23",
    "spark-cpp23",
    "spark-c23-cpp23",
)
DEFAULT_OUTPUT_ROOT = ".agents/scratch/spark_practice"
DEFAULT_MAX_SCENARIOS = 3
MAX_ALLOWED_SCENARIOS = 8

PLAN_SCHEMA: dict[str, object] = {
    "type": "array",
    "items": {
        "type": "object",
        "required": ["slug", "track", "title", "prefix", "topic"],
        "properties": {
            "slug": {"type": "string"},
            "track": {"type": "string", "enum": list(VALID_TRACKS)},
            "title": {"type": "string"},
            "prefix": {"type": "string"},
            "topic": {"type": "string"},
        },
        "additionalProperties": False,
    },
}

SCENARIO_RESULT_SCHEMA: dict[str, object] = {
    "type": "object",
    "required": [
        "slug",
        "track",
        "output_dir",
        "red_verified",
        "requirements",
        "summary",
    ],
    "properties": {
        "slug": {"type": "string"},
        "track": {"type": "string", "enum": list(VALID_TRACKS)},
        "output_dir": {"type": "string"},
        "red_verified": {"type": "boolean"},
        "requirements": {
            "type": "array",
            "items": {"type": "string"},
        },
        "summary": {"type": "string"},
    },
    "additionalProperties": False,
}


def _runtime_symbol(name: str, default: object = None) -> object:
    """Resolve a `run_workflow` runtime primitive from globals or builtins.

    Args:
        name: Name of the runtime symbol injected by `run_workflow`.
        default: Fallback value when the symbol is absent.

    Returns:
        The resolved runtime object or `default`.
    """
    if name in globals():
        return globals()[name]
    return getattr(builtins, name, default)


def _resolve_output_root(raw_output_root: str) -> str:
    """Resolve ``output_root`` against the primary workspace so ``workspace="share"`` persists katas.

    Args:
        raw_output_root: Relative or absolute scratch directory string.

    Returns:
        Resolved absolute output root path string when ``WORKSPACES`` is available.
    """
    candidate = Path(raw_output_root)
    if candidate.is_absolute():
        return str(candidate)

    workspaces_obj = _runtime_symbol("WORKSPACES", ())
    if isinstance(workspaces_obj, list | tuple) and workspaces_obj:
        primary_ws = Path(str(workspaces_obj[0]))
        return str((primary_ws / candidate).resolve())
    return str(candidate.resolve())


def _slugify(raw_text: str, fallback_index: int) -> str:
    """Convert free-form topic text into a clean `snake_case` exercise slug.

    Args:
        raw_text: Raw slug or topic string.
        fallback_index: 1-based index used if `raw_text` contains no ASCII words.

    Returns:
        Normalized `snake_case` slug limited to 48 characters.
    """
    tokens = re.findall(r"[a-z0-9]+", raw_text.lower())
    if not tokens:
        return f"robotics_scenario_{fallback_index:02d}"
    joined = "_".join(tokens)[:48].strip("_")
    if joined[0].isdigit():
        return f"kata_{joined}"[:48].strip("_")
    return joined


MIN_PREFIX_LEN = 3
MAX_PREFIX_LEN = 6


def _derive_prefix(slug: str, raw_prefix: str | None = None) -> str:
    """Derive a 3-6 uppercase letter requirement ID prefix (`<PREFIX>-REQ-NNN`).

    Args:
        slug: Normalized scenario slug.
        raw_prefix: Optional caller-supplied prefix.

    Returns:
        Uppercase alphabetic requirement prefix of length 3..6.
    """
    if raw_prefix:
        cleaned = "".join(ch for ch in raw_prefix.upper() if ch.isalpha())
        if MIN_PREFIX_LEN <= len(cleaned) <= MAX_PREFIX_LEN:
            return cleaned
        if len(cleaned) > MAX_PREFIX_LEN:
            return cleaned[:MAX_PREFIX_LEN]
    parts = [part for part in slug.split("_") if part]
    initials = "".join(part[0].upper() for part in parts if part[0].isalpha())
    if len(initials) >= MIN_PREFIX_LEN:
        return initials[:MAX_PREFIX_LEN]
    letters = "".join(ch.upper() for ch in slug if ch.isalpha())
    return (letters + "SPK")[:4]


def _normalize_tracks(raw_tracks: object) -> list[str]:
    """Validate and normalize requested scenario tracks.

    Args:
        raw_tracks: Raw `tracks` entry from `args`.

    Returns:
        Non-empty list of valid track identifiers.
    """
    if isinstance(raw_tracks, list):
        valid = [str(item) for item in raw_tracks if str(item) in VALID_TRACKS]
        if valid:
            return valid
    return ["spark", "spark-c23"]


def _normalize_explicit_specs(
    raw_items: list[object],
    tracks: list[str],
    max_scenarios: int,
) -> list[dict[str, str]]:
    """Normalize explicit `scenarios` or `topics` inputs with unique slugs.

    Args:
        raw_items: List of topic strings or scenario dictionaries from `args`.
        tracks: Validated fallback tracks cycled across topics.
        max_scenarios: Maximum number of scenarios to retain.

    Returns:
        Deduplicated list of normalized scenario specification dicts.
    """
    normalized: list[dict[str, str]] = []
    seen_slugs: set[str] = set()

    for idx, entry in enumerate(raw_items[:max_scenarios], start=1):
        default_track = tracks[(idx - 1) % len(tracks)]
        if isinstance(entry, dict):
            entry_map = cast("dict[str, object]", entry)
            topic = str(entry_map.get("topic") or entry_map.get("title") or "")
            title = str(entry_map.get("title") or topic or f"Scenario {idx}")
            raw_slug = str(entry_map.get("slug") or title)
            candidate_track = str(entry_map.get("track") or default_track)
            track = (
                candidate_track if candidate_track in VALID_TRACKS else default_track
            )
            raw_prefix = str(entry_map["prefix"]) if "prefix" in entry_map else None
        else:
            topic = str(entry).strip()
            title = topic or f"Robotics Safety Scenario {idx}"
            raw_slug = title
            track = default_track
            raw_prefix = None

        base_slug = _slugify(raw_slug, idx)
        slug = base_slug
        suffix = 2
        while slug in seen_slugs:
            slug = f"{base_slug[:44]}_{suffix}"
            suffix += 1
        seen_slugs.add(slug)

        normalized.append({
            "slug": slug,
            "track": track,
            "title": title,
            "prefix": _derive_prefix(slug, raw_prefix),
            "topic": topic or title,
        })

    return normalized


def _build_synthesis_prompt(
    spec: dict[str, str],
    output_root: str,
) -> str:
    """Build the self-contained prompt for a single scenario synthesis worker.

    Args:
        spec: Normalized scenario dictionary (`slug`, `track`, `title`, `prefix`, `topic`).
        output_root: Resolved scratch output root directory in the primary workspace.

    Returns:
        Prompt string instructing the worker agent to scaffold and red-verify one kata.
    """
    slug = spec["slug"]
    track = spec["track"]
    title = spec["title"]
    prefix = spec["prefix"]
    topic = spec["topic"]
    target_dir = f"{output_root.rstrip('/')}/{slug}"

    return (
        f"Synthesize and red-verify custom SPARK practice scenario `{slug}` (`{track}`).\n\n"
        "### Context & Strict File Scope\n"
        f"- You run in an isolated `share` workspace and own ONLY `{target_dir}/`. "
        f"Do NOT edit any repository source files outside `{target_dir}/` and do NOT "
        "run `git commit` or `git push`.\n"
        "- First read `.agents/plugins/spark-practice/skills/spark-tdd-coach/SKILL.md`, "
        "`.agents/plugins/spark-practice/skills/spark-tdd-coach/references/tdd_proof_protocol_and_rubric.md`, "
        "and (for FFI tracks) `.agents/plugins/spark-practice/skills/spark-tdd-coach/references/c23_spark_abi_and_ingress.md` "
        "plus `.agents/plugins/spark-practice/skills/spark-tdd-coach/references/cpp23_sal_cmake_and_sanitizers.md`.\n\n"
        "### Scenario Specification\n"
        f"- **Slug**: `{slug}`\n"
        f"- **Track**: `{track}`\n"
        f"- **Title**: {title}\n"
        f"- **Requirement Prefix**: `{prefix}`\n"
        f"- **Robotics / Autonomous Vehicle Safety Focus**: {topic}\n\n"
        "### Execution Steps\n"
        "1. Run:\n"
        f'   `pixi run spark-practice scaffold-custom {slug} --track {track} --title "{title}" '
        f"--prefix {prefix} --output-dir {target_dir} --force`\n"
        f"2. Tailor `{target_dir}/SPEC.md` (`{prefix}-REQ-001`..`{prefix}-REQ-004`+), "
        f"`{target_dir}/SYNTAX_PRIMER.md` (C23/C++23/Python -> Ada 2022 & SPARK syntax delta), "
        "the `.ads` specification (complete Silver/Gold `Global`, `Depends`, `Pre`, `Post` / "
        "`Contract_Cases`, `Always_Terminates` contracts), any C23/C++23 FFI headers (`static_assert` "
        "ABI checks, `-fno-exceptions` `std::expected`), and the 4-tier test suite.\n"
        "3. Keep ALL logic 100% **OS-agnostic** (no POSIX/Linux/RTOS syscalls; pass monotonic `Now_Ns` "
        "and mock hardware registers explicitly).\n"
        "4. **STRICT ANTI-SPOILER RULE**: `.adb` and C/C++ implementation bodies MUST remain clean "
        "red-phase sentinel stubs that compile with zero warnings under `-gnat2022 -gnatwa -gnatwe` "
        "and `-Wall -Wextra -Werror` without leaking algorithm or `Loop_Invariant` solutions!\n"
        f"5. Execute `pixi run spark-practice verify {target_dir} --phase red --json` and fix any "
        "compile/warning/harness defect until `--phase red` succeeds cleanly.\n"
        "6. Call `finish` matching the required JSON schema."
    )


async def _plan_scenarios(
    raw_args: dict[str, object],
    agent_fn: Callable[..., Awaitable[object]],
) -> tuple[list[dict[str, str]], str]:
    """Determine the list of scenarios to synthesize from `args` or a planner agent.

    Args:
        raw_args: Workflow `args` dictionary supplied to `run_workflow`.
        agent_fn: Runtime `agent` primitive from `run_workflow`.

    Returns:
        Tuple of `(normalized_scenarios, resolved_output_root)`.
    """
    tracks = _normalize_tracks(raw_args.get("tracks"))
    raw_max = raw_args.get("max_scenarios", DEFAULT_MAX_SCENARIOS)
    max_count = (
        int(raw_max)
        if isinstance(raw_max, int | str) and str(raw_max).isdigit()
        else DEFAULT_MAX_SCENARIOS
    )
    max_scenarios = max(1, min(max_count, MAX_ALLOWED_SCENARIOS))
    output_root = _resolve_output_root(
        str(raw_args.get("output_root") or DEFAULT_OUTPUT_ROOT)
    )

    explicit = raw_args.get("scenarios") or raw_args.get("topics")
    if isinstance(explicit, list) and explicit:
        return _normalize_explicit_specs(explicit, tracks, max_scenarios), output_root

    planner_prompt = (
        f"Propose {max_scenarios} fresh, non-duplicate OS-agnostic physical robotics and "
        "autonomous vehicle safety scenarios for SPARK Ada 2022 TDD practice.\n"
        "Read `.agents/plugins/spark-practice/skills/spark-tdd-coach/references/curriculum_pure_spark_katas.md`, "
        "`.agents/plugins/spark-practice/skills/spark-tdd-coach/references/curriculum_polyglot_ffi_katas.md`, "
        "and run `pixi run spark-practice list --json` so you do not duplicate the 14 built-in modules.\n"
        f"Distribute scenarios across these tracks: {tracks}.\n"
        "Keep every scenario 100% OS-agnostic (e.g., steer-by-wire torque/rate envelopes, battery "
        "thermal contactor interlocks, LiDAR time-of-flight range voting, quadrotor motor mixer "
        "saturation, or zero-copy C23/C++23 FFI actuation gates) and return the JSON array via `finish`."
    )
    planned_raw = await agent_fn(
        planner_prompt,
        schema=PLAN_SCHEMA,
        role="Plan robotics & AV SPARK scenarios",
        workspace="inherit",
    )
    planned_list = planned_raw if isinstance(planned_raw, list) else []
    return _normalize_explicit_specs(planned_list, tracks, max_scenarios), output_root


async def _run_workflow() -> dict[str, object]:
    """Execute the staged Plan -> Parallel Synthesize & Red-Verify -> Summary workflow.

    Returns:
        Aggregated workflow summary dictionary.
    """
    phase_fn = cast("Callable[[str], None]", _runtime_symbol("phase"))
    log_fn = cast("Callable[..., None]", _runtime_symbol("log"))
    agent_fn = cast(
        "Callable[..., Awaitable[object]]",
        _runtime_symbol("agent"),
    )
    parallel_fn = cast(
        "Callable[[Sequence[dict[str, str]], Callable[[dict[str, str]], Awaitable[object]]], Awaitable[list[object]]]",
        _runtime_symbol("parallel"),
    )
    raw_args_obj = _runtime_symbol("args", {})
    raw_args = (
        cast("dict[str, object]", raw_args_obj)
        if isinstance(raw_args_obj, dict)
        else {}
    )

    phase_fn("Plan Scenarios")
    scenarios, output_root = await _plan_scenarios(raw_args, agent_fn)
    log_fn(
        f"Planned {len(scenarios)} scenario(s) under {output_root}: "
        + ", ".join(f"{item['slug']} [{item['track']}]" for item in scenarios)
    )

    phase_fn("Synthesize & Red-Verify Scenarios")
    results = await parallel_fn(
        scenarios,
        lambda item: agent_fn(
            _build_synthesis_prompt(item, output_root),
            schema=SCENARIO_RESULT_SCHEMA,
            role=f"Synthesize {item['slug']} ({item['track']})",
            workspace="share",
        ),
    )

    phase_fn("Aggregate Summary")
    verified_count = 0
    for res in results:
        if isinstance(res, dict):
            res_map = cast("dict[str, object]", res)
            is_ok = bool(res_map.get("red_verified"))
            if is_ok:
                verified_count += 1
            status_tag = "RED-VERIFIED" if is_ok else "NEEDS-ATTENTION"
            log_fn(
                f"[{status_tag}] {res_map.get('slug')} ({res_map.get('track')}) -> "
                f"{res_map.get('output_dir')}: {res_map.get('summary')}"
            )

    report: dict[str, object] = {
        "output_root": output_root,
        "total_scenarios": len(results),
        "red_verified_count": verified_count,
        "scenarios": results,
    }
    log_fn(json.dumps(report, indent=2))
    return report


await _run_workflow()  # ruff: ignore[yield-outside-function, await-outside-async]
