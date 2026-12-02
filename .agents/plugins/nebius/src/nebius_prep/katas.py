"""Multi-language TDD-red Infrastructure Coding Kata generator (Python 3.15, C23, C++23, Go 1.27+)."""

from pathlib import Path

from nebius_prep._kata_polyglot import (
    C23_KATA_TEMPLATES,
    CPP23_KATA_TEMPLATES,
    GO_KATA_TEMPLATES,
    render_c23_cmake,
    render_cpp23_cmake,
    render_go_mod,
)
from nebius_prep._kata_python import PYTHON_KATA_TEMPLATES
from nebius_prep.models import GeneratedKataBundle, KataLanguage, KataSpec


DEFAULT_KATAS_OUTPUT_ROOT: Path = Path(".agents/scratch/nebius_katas")

NEBIUS_KATAS: tuple[KataSpec, ...] = (
    KataSpec(
        kata_id="fencing-token-cas-lease",
        title="Fencing Token CAS Lease & OOB Rack Redfish Proxy Guard",
        domain="Distributed Control-Plane Locks & Split-Brain Hardware Fencing",
        reference_anchor="gpu-fleet-architecture.md#53-optimistic-concurrency-control-cas-monotonic-fencing-tokens--async-ydb-reconciler",
        summary=(
            "Implement monotonic Compare-And-Swap lease acquisition and target-side "
            "Rack Redfish Proxy high-water token enforcement to block zombie reboots."
        ),
        invariants=(
            "Reject competing worker lease acquisition before TTL expiration.",
            "Increment fencing_token strictly monotonically across renewals and expired takeovers.",
            "Reject delayed OOB reset RPCs carrying token < proxy_high_water with 409/stale error.",
            "Block unforced power resets when lifecycle_state is ALLOCATED.",
        ),
    ),
    KataSpec(
        kata_id="resilient-redfish-etag-client",
        title="Resilient Redfish ETag, HTTP 202 Task Polling & Session Teardown",
        domain="Out-of-Band BMC Orchestration & Session Slot Conservation",
        reference_anchor="gpu-fleet-architecture.md#23-resilient-rate-limited-python-redfish-client",
        summary=(
            "Enforce If-Match optimistic concurrency (HTTP 412), poll asynchronous "
            "HTTP 202 TaskService states, and guarantee BMC session logout on every exit path."
        ),
        invariants=(
            "Refuse session creation when BMC active_sessions reaches the 8-slot ceiling.",
            "Abort PATCH with HTTP 412 precondition error when expected_etag != current_etag.",
            "Poll HTTP 202 TaskService states until Completed/Finished or fail on Exception/Killed.",
            "Release the acquired BMC session slot deterministically even when errors occur.",
        ),
    ),
    KataSpec(
        kata_id="bmc-ping-pong-credential-rotator",
        title="Dual-Account Admin_A / Admin_B Ping-Pong Credential Rotator",
        domain="Zero-Lockout Fleet Security Across 50,000 BMCs",
        reference_anchor="gpu-fleet-architecture.md#22-heterogeneous-bmc-failure-modes--automated-remediation",
        summary=(
            "Rotate BMC credentials atomically across standby/active slots so mid-flight "
            "network loss after SPI flash writes never locks out control-plane access."
        ),
        invariants=(
            "Authenticate using the currently active slot and mutate only the standby slot on BMC flash.",
            "Verify a fresh login against the standby slot before committing the vault pointer flip.",
            "Preserve the working active slot untouched if verification or vault commit fails mid-flight.",
        ),
    ),
    KataSpec(
        kata_id="dhcp-opt82-opt93-boot-resolver",
        title="Zero-Touch DHCP Option 82/18/37 & Option 93/77 Boot Resolver",
        domain="Bare-Metal Network Boot Topology & Chainload Loop Breaking",
        reference_anchor="nebius-infrastructure-prep.md#uefi-post-pcie-enumeration-iommu-tables-and-network-boot",
        summary=(
            "Map ToR switch relay ports to rack elevations and resolve UEFI x86_64/ARM64 "
            "PXE vs iPXE HTTP boot targets without infinite TFTP chainloading loops."
        ),
        invariants=(
            "Resolve physical (rack_id, slot) strictly from ToR Option 82 / DHCPv6 Option 18+37 metadata.",
            "Evaluate Option 77 (user-class == 'iPXE') strictly BEFORE Option 93 to break chainload loops.",
            "Match two-byte RFC 4578 Option 93 codes (0x0007/0x0009 x86_64, 0x000b ARM64, 0x0000 BIOS).",
            "Emit Option 176 (no-pxedhcp = 1) to eliminate multi-second ProxyDHCP timeouts.",
        ),
    ),
    KataSpec(
        kata_id="nccl-busbw-dcgm-health-gate",
        title="NCCL BusBW Math & Soperator DCGM Node Health State Machine",
        domain="Day-0 GPU Cluster Acceptance & Day-N Active Health Gating",
        reference_anchor="gpu-fleet-architecture.md#32-diagnostic-mechanics-dcgm-level-4-thermal-soak-pcie-degradation--nccl-busbw",
        summary=(
            "Compute collective NCCL busbw, validate 92% 400G/800G RDMA floors and PCIe Gen5 "
            "width, and route nodes into HEALTHY, [node_problem] suspicious, or [hardware_problem] RMA."
        ),
        invariants=(
            "Apply 2*(n-1)/n for AllReduce and (n-1)/n for AllGather/ReduceScatter/AllToAll.",
            "Compare busbw against 92% of actual NIC fabric speed so degraded 800G fabrics fail.",
            "Escalate remapped_rows_failure, SRAM UCE > 4, or >=2 Xid 79 drops to [hardware_problem] RMA.",
            "Route sub-floor busbw, PCIe lane degradation, or single Xid 79 to [node_problem] suspicious.",
        ),
    ),
    KataSpec(
        kata_id="keyset-cursor-lsm-amplification",
        title="Stateless Keyset Pagination & LSM Compaction Amplification",
        domain="PostgreSQL PgBouncer Safety & Distributed YDB/RocksDB LSM Storage",
        reference_anchor="nebius-infrastructure-prep.md#module-5-database-internals-cursors-indexing-data-structures-and-fleet-state",
        summary=(
            "Implement O(log N) composite descending keyset seeks without MVCC xmin bloat "
            "and compute multi-tier LSM write/space amplification compaction triggers."
        ),
        invariants=(
            "Seek composite (created_at_ms, event_id) < cursor via binary search in O(log N + limit).",
            "Handle duplicate timestamps deterministically via secondary event_id tie-breaking.",
            "Compute DataShard and physical NVMe write amplification plus tombstone space ratio.",
            "Trigger SchemeShard background compaction when tombstone ratio >= 20% or SST fanout >= 15.",
        ),
    ),
)

_KATA_BY_ID: dict[str, KataSpec] = {spec.kata_id: spec for spec in NEBIUS_KATAS}

_RUN_COMMANDS: dict[KataLanguage, str] = {
    "python": "pixi run pytest <kata-dir>",
    "c23": "pixi run clang -std=c23 -Wall -Wextra -Wpedantic -Wstrict-prototypes -Werror <kata-dir>/kata.c <kata-dir>/test_kata.c -lm -o <kata-dir>/test_kata && <kata-dir>/test_kata",
    "cpp23": "pixi run clang++ -std=c++23 -Wall -Wextra -Wpedantic -Werror <kata-dir>/kata.cpp <kata-dir>/test_kata.cpp -o <kata-dir>/test_kata && <kata-dir>/test_kata",
    "go": "cd <kata-dir> && pixi run go test -race -v ./...",
}


def list_katas() -> tuple[KataSpec, ...]:
    """Returns all built-in Nebius infrastructure coding kata specifications.

    Returns:
        Tuple of ``KataSpec`` definitions.
    """
    return NEBIUS_KATAS


def get_kata_spec(kata_id: str) -> KataSpec:
    """Looks up a built-in coding kata specification by identifier.

    Args:
        kata_id: Kebab-case kata identifier.

    Returns:
        Matching ``KataSpec`` instance.

    Raises:
        ValueError: If ``kata_id`` does not match a built-in kata.
    """
    spec = _KATA_BY_ID.get(kata_id.strip())
    if spec is None:
        valid = ", ".join(sorted(_KATA_BY_ID))
        msg = f"Unknown kata_id {kata_id!r}. Valid built-in katas: {valid}"
        raise ValueError(msg)
    return spec


def _resolve_kata_dir(base_or_target: Path | None, leaf_name: str) -> Path:
    """Resolves output kata directory without duplicating ``leaf_name`` if trailing.

    Args:
        base_or_target: Optional output root or exact directory path.
        leaf_name: Expected ``<kata-id>-<lang>`` directory name.

    Returns:
        Destination directory ``Path``.
    """
    root = base_or_target if base_or_target is not None else DEFAULT_KATAS_OUTPUT_ROOT
    if root.name == leaf_name:
        return root
    return root / leaf_name


def _render_kata_readme(
    spec: KataSpec, language: KataLanguage, bundle_dir: Path
) -> str:
    """Renders ``README.md`` with problem statement, invariants, and test command.

    Args:
        spec: Kata specification metadata.
        language: Selected implementation language.
        bundle_dir: Destination directory path for command display.

    Returns:
        Markdown text for ``README.md``.
    """
    invariant_bullets = "\n".join(f"- {item}" for item in spec.invariants)
    cmd = _RUN_COMMANDS[language].replace("<kata-dir>", str(bundle_dir))
    return f"""# Nebius Infrastructure Kata: {spec.title} (`{language}`)

- **Kata ID**: `{spec.kata_id}`
- **Domain**: {spec.domain}
- **Corpus Reference**: `{spec.reference_anchor}`

## Problem Statement

{spec.summary}

## Required Production Invariants

{invariant_bullets}

## TDD Workflow (Red -> Green -> Refactor)

1. Run the test suite first and confirm the starter stub fails in **TDD-Red** state:

```bash
{cmd}
```

2. Implement the production logic in the stub file without opening `REFERENCE_SOLUTION.md`.
3. Re-run the test command until all assertions pass with zero compiler or linter warnings.
"""


def _render_reference_md(
    spec: KataSpec,
    fence_lang: str,
    code: str,
    notes: str,
) -> str:
    """Renders ``REFERENCE_SOLUTION.md`` sealing the reference code and notes.

    Args:
        spec: Kata specification metadata.
        fence_lang: Markdown code fence info tag (`python`, `c`, `cpp`, `go`).
        code: Complete reference solution code.
        notes: Architectural rationale summary.

    Returns:
        Markdown text for ``REFERENCE_SOLUTION.md``.
    """
    return f"""# Sealed Reference Solution: {spec.title}

> Do not open this file until your implementation passes all tests or you explicitly invoke `[SOLUTION]`.

## Architectural Rationale

{notes}

- **Corpus Anchor**: `{spec.reference_anchor}`

## Reference Implementation

```{fence_lang}
{code.rstrip()}
```
"""


def _write_language_files(
    spec: KataSpec,
    language: KataLanguage,
    bundle_dir: Path,
    py_notes: str,
) -> list[Path]:
    """Writes language-specific kata stub, test runner, and reference Markdown.

    Args:
        spec: Kata specification metadata.
        language: Selected implementation language.
        bundle_dir: Destination directory path.
        py_notes: Architectural rationale summary.

    Returns:
        Ordered list of language-specific file paths written into ``bundle_dir``.
    """
    ref_path = bundle_dir / "REFERENCE_SOLUTION.md"
    slug_under = spec.kata_id.replace("-", "_")

    if language == "python":
        tmpl = PYTHON_KATA_TEMPLATES[spec.kata_id]
        file_map = {
            "kata.py": tmpl.stub_py,
            "test_kata.py": tmpl.test_py,
            "REFERENCE_SOLUTION.md": _render_reference_md(
                spec, "python", tmpl.reference_py, tmpl.notes_md
            ),
        }
    elif language == "c23":
        c_tmpl = C23_KATA_TEMPLATES[spec.kata_id]
        file_map = {
            "CMakeLists.txt": render_c23_cmake(slug_under),
            "kata.h": c_tmpl.header_h,
            "kata.c": c_tmpl.stub_c,
            "test_kata.c": c_tmpl.test_c,
            "REFERENCE_SOLUTION.md": _render_reference_md(
                spec, "c", c_tmpl.reference_c, py_notes
            ),
        }
    elif language == "cpp23":
        cpp_tmpl = CPP23_KATA_TEMPLATES[spec.kata_id]
        file_map = {
            "CMakeLists.txt": render_cpp23_cmake(slug_under),
            "kata.hpp": cpp_tmpl.header_hpp,
            "kata.cpp": cpp_tmpl.stub_cpp,
            "test_kata.cpp": cpp_tmpl.test_cpp,
            "REFERENCE_SOLUTION.md": _render_reference_md(
                spec, "cpp", cpp_tmpl.reference_cpp, py_notes
            ),
        }
    else:
        go_tmpl = GO_KATA_TEMPLATES[spec.kata_id]
        file_map = {
            "go.mod": render_go_mod(spec.kata_id),
            "kata.go": go_tmpl.stub_go,
            "kata_test.go": go_tmpl.test_go,
            "REFERENCE_SOLUTION.md": _render_reference_md(
                spec, "go", go_tmpl.reference_go, py_notes
            ),
        }

    _ = ref_path
    written: list[Path] = []
    for rel_name, content in file_map.items():
        path = bundle_dir / rel_name
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written


def generate_kata(
    kata_id: str,
    language: KataLanguage = "python",
    output_dir: Path | None = None,
) -> GeneratedKataBundle:
    """Generates a self-contained TDD-red infrastructure kata bundle.

    Args:
        kata_id: Built-in kata identifier.
        language: Target language (`python`, `c23`, `cpp23`, or `go` targeting Go 1.27+ / 1.27.4).
        output_dir: Optional output root or directory override.

    Returns:
        ``GeneratedKataBundle`` manifest of written files.
    """
    spec = get_kata_spec(kata_id)
    bundle_dir = _resolve_kata_dir(output_dir, f"{spec.kata_id}-{language}")
    bundle_dir.mkdir(parents=True, exist_ok=True)

    readme_path = bundle_dir / "README.md"
    readme_path.write_text(
        _render_kata_readme(spec, language, bundle_dir),
        encoding="utf-8",
    )
    py_notes = PYTHON_KATA_TEMPLATES[spec.kata_id].notes_md
    lang_files = _write_language_files(spec, language, bundle_dir, py_notes)

    return GeneratedKataBundle(
        kata_id=spec.kata_id,
        language=language,
        output_dir=bundle_dir,
        files=(readme_path, *lang_files),
    )
