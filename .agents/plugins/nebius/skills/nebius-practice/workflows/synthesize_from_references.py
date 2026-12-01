"""Antigravity ``run_workflow`` script synthesizing labs & katas from references.

Targets Python 3.15, ISO C23, ISO C++23, and Go 1.27+ (1.27.4 stable, ``go 1.27``).
Launch via Antigravity's ``run_workflow`` tool:

    run_workflow(
        ScriptPath=".agents/plugins/nebius/skills/nebius-practice/workflows/synthesize_from_references.py",
        Description="Synthesize verified GCP VM labs and coding katas from Nebius reference Markdown",
        Args={
            "references_dir": ".agents/plugins/nebius/skills/nebius-practice/references",
            "module_filter": "",
            "languages": ["python", "go"],
            "max_modules": 3,
        },
    )
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast


if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    args: dict[str, object] = {}
    WORKSPACES: tuple[str, ...] = ()

    def log(*values: object) -> None:
        """Appends a workflow status line to the Antigravity UI."""

    def phase(name: str) -> None:
        """Starts a named workflow execution phase."""

    def agent(
        prompt: str | None = None,
        **kwargs: object,
    ) -> Awaitable[object]:
        """Defines an asynchronous Antigravity workflow agent."""

    def parallel[ItemT, ResultT](
        items: Sequence[ItemT],
        fn: Callable[[ItemT], Awaitable[ResultT]],
    ) -> Awaitable[list[ResultT]]:
        """Awaits per-item workflow promises concurrently in item order."""


_DISCOVERY_SCHEMA: dict[str, object] = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "file_name": {"type": "string"},
            "section_id": {"type": "string"},
            "heading": {"type": "string"},
            "lab_id": {"type": "string"},
            "kata_id": {"type": "string"},
            "arch": {"type": "string", "enum": ["x86_64", "arm64"]},
        },
        "required": [
            "file_name",
            "section_id",
            "heading",
            "lab_id",
            "kata_id",
            "arch",
        ],
    },
}

_SYNTHESIS_RESULT_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "lab_dir": {"type": "string"},
        "kata_dirs": {"type": "array", "items": {"type": "string"}},
        "verified": {"type": "boolean"},
        "summary": {"type": "string"},
    },
    "required": ["lab_dir", "kata_dirs", "verified", "summary"],
}


def _resolve_workflow_inputs() -> tuple[str, str, list[str], int]:
    """Extracts validated workflow arguments from ``args`` and ``WORKSPACES``.

    Returns:
        Tuple of ``(references_dir, module_filter, languages, max_modules)``.
    """
    workspace_root = Path(WORKSPACES[0]) if WORKSPACES else Path.cwd()
    default_refs = (
        workspace_root
        / ".agents"
        / "plugins"
        / "nebius"
        / "skills"
        / "nebius-practice"
        / "references"
    )
    raw_refs = args.get("references_dir")
    refs_dir = (
        str(raw_refs) if isinstance(raw_refs, str) and raw_refs else str(default_refs)
    )

    raw_filter = args.get("module_filter")
    mod_filter = str(raw_filter).strip() if isinstance(raw_filter, str) else ""

    raw_langs = args.get("languages")
    if isinstance(raw_langs, list) and raw_langs:
        langs = [str(item) for item in cast("list[object]", raw_langs)]
    else:
        langs = ["python", "go"]

    raw_max = args.get("max_modules")
    max_mods = int(raw_max) if isinstance(raw_max, int) and raw_max > 0 else 3
    return refs_dir, mod_filter, langs, max_mods


def _build_discover_prompt(
    refs_dir: str,
    mod_filter: str,
    max_mods: int,
) -> str:
    """Formats the Stage 1 corpus discovery prompt.

    Args:
        refs_dir: Reference Markdown directory path.
        mod_filter: Optional substring filter for target headings/files.
        max_mods: Maximum number of high-signal modules to select.

    Returns:
        Self-contained prompt string for the discovery agent.
    """
    filter_clause = (
        f"Filter strictly to sections matching '{mod_filter}'."
        if mod_filter
        else "Prioritize newly added or high-signal failure-mode / follow-up-trap sections."
    )
    return (
        f"Discover up to {max_mods} Nebius synthesis targets from `{refs_dir}`.\n"
        "1. Run `pixi run nebius-prep corpus-scan --references-dir "
        f'"{refs_dir}" --json`.\n'
        f"2. {filter_clause}\n"
        "3. Return up to the requested cap of distinct modules with unique kebab-case "
        "`lab_id` (`synth-<slug>`) and `kata_id` (`synth-<slug>`), choosing `arm64` "
        "when Grace/GB200/SMMUv3/AArch64 is the focus and `x86_64` otherwise."
    )


def _build_module_synthesis_prompt(
    item: dict[str, object],
    refs_dir: str,
    languages: list[str],
) -> str:
    """Formats the Stage 2 per-module lab & kata synthesis prompt.

    Args:
        item: Selected discovery dictionary for one reference section.
        refs_dir: Reference Markdown directory path.
        languages: Target kata languages (`python` 3.15, `c23`, `cpp23`, `go` 1.27+).

    Returns:
        Self-contained prompt string for a parallel synthesis worker.
    """
    file_name = str(item["file_name"])
    section_id = str(item["section_id"])
    heading = str(item["heading"])
    lab_id = str(item["lab_id"])
    kata_id = str(item["kata_id"])
    arch = str(item["arch"])
    langs_csv = ", ".join(languages)

    return (
        f"Synthesize lab `{lab_id}` and katas `{kata_id}` ({langs_csv}) from "
        f"`{refs_dir}/{file_name}` section `{section_id}` ({heading}).\n\n"
        "Follow these exact contracts:\n"
        "1. Read `.agents/plugins/nebius/skills/nebius-practice/blueprints/gcp-vm-labs.md` "
        "and `.agents/plugins/nebius/skills/nebius-practice/blueprints/coding-katas.md`.\n"
        "2. Write ONLY inside `.agents/scratch/nebius_labs/"
        f"{lab_id}/` and `.agents/scratch/nebius_katas/{kata_id}-<lang>/` "
        "(NEVER modify tracked repository files).\n"
        "3. Scaffold the initial lab bundle via:\n"
        f'   `pixi run nebius-prep scaffold-custom-lab "{section_id}" '
        f'--lab-id "{lab_id}" --references-dir "{refs_dir}" --arch {arch} '
        f'--output-dir ".agents/scratch/nebius_labs/{lab_id}"`\n'
        "4. Flesh out `MISSION_BRIEF.md` (zero root-cause spoilers), `HINTS.md` "
        "(Tier 1/2/3 + post-mortem), `inject_fault.sh` (retaining `--confirm-lab-vm` "
        "and `NEBIUS_LAB_SANDBOX_ROOT` workstation protection), `verify_fix.sh`, and "
        "`remediate_reference.sh`.\n"
        "5. Verify the lab end-to-end with `bash -n` on all `.sh` files, confirm "
        "execution without `--confirm-lab-vm` exits non-zero, and run the sandbox "
        "self-test (`NEBIUS_LAB_SANDBOX_ROOT=$(mktemp -d)`): `inject_fault.sh --confirm-lab-vm` "
        "-> `verify_fix.sh` exits 1 -> `remediate_reference.sh --confirm-lab-vm` -> "
        "`verify_fix.sh` exits 0.\n"
        f"6. Author TDD-red kata bundles for languages [{langs_csv}] (targeting "
        "Python 3.15, ISO C23, ISO C++23, and Go 1.27+ / 1.27.4 with `go 1.27` in "
        f"`go.mod`) under `.agents/scratch/nebius_katas/{kata_id}-<lang>/`, verifying "
        "stubs fail tests cleanly (TDD-red) and `REFERENCE_SOLUTION.md` "
        "implementations pass 100%."
    )


async def _orchestrate() -> list[dict[str, object]]:
    """Executes discovery and parallel lab/kata synthesis across reference modules.

    Returns:
        List of verified synthesis result manifests.
    """
    refs_dir, mod_filter, languages, max_mods = _resolve_workflow_inputs()

    phase("Discover Corpus Modules")
    log(f"Scanning reference corpus in {refs_dir} (max_modules={max_mods})")
    raw_targets = await agent(
        prompt=_build_discover_prompt(refs_dir, mod_filter, max_mods),
        schema=_DISCOVERY_SCHEMA,
        role="Corpus Module Selector",
        workspace="inherit",
        model="flash",
    )
    targets = cast("list[dict[str, object]]", raw_targets)
    log(f"Selected {len(targets)} module(s) for parallel lab/kata synthesis")

    if not targets:
        return []

    phase("Synthesize & Verify Labs and Katas")
    results = await parallel(
        targets,
        lambda item: agent(
            prompt=_build_module_synthesis_prompt(item, refs_dir, languages),
            schema=_SYNTHESIS_RESULT_SCHEMA,
            role=f"Synthesize {item['lab_id']}",
            workspace="inherit",
        ),
    )
    typed_results = cast("list[dict[str, object]]", results)
    for res in typed_results:
        log(f"[{res['verified']}] {res['lab_dir']} -> {res['summary']}")
    return typed_results


await _orchestrate()  # ruff: ignore[yield-outside-function, await-outside-async]
