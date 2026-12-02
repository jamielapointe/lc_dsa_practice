---
name: nebius-practice
description: Generate and proctor Broken GCP VM Troubleshooting Labs, multi-language (Python 3.15, C23, C++23, Go 1.27+ / 1.27.4) infrastructure coding katas, dynamic reference corpus scans, background-agent lab/kata synthesis, and Socratic oral systems interrogation for Nebius GPUaaS AI Infrastructure and Network SWE interviews.
---

# Nebius Systems Practice, Broken GCP VM Labs & Infrastructure Katas

Run hands-on infrastructure drills, TDD coding katas, background-agent material synthesis, and Socratic systems interrogation grounded in
`.agents/plugins/nebius/skills/nebius-practice/references/*.md` and the `pixi run nebius-prep` CLI.

> **Routing Note**: For timed Round 1 (60-min) / Round 2 (90-min) pure algorithmic LeetCode live-coding proctoring or `/leetcode-setup` scaffolding across
> `cpp`, `python`, `rust`, or `go` (`golang`), pair this skill with **`nebius-coding-proctor`** (using `pixi run nebius-prep recommend` or
> `pixi run nebius-prep mock-pair`).

## Quick CLI Reference (`pixi run nebius-prep`)

```bash
pixi run nebius-prep corpus-scan [--references-dir <dir>] [--json]
pixi run nebius-prep list-problems [--round 1|2] [--category <cat>] [--language cpp|python|rust|go] [--free-only]
pixi run nebius-prep recommend --round 2 --language <cpp|python|rust|go> [--category <cat>] [--seed 42] [--free-only]
pixi run nebius-prep mock-pair --language <cpp|python|rust|go> [--seed 42] [--free-only]
pixi run nebius-prep list-labs [--json]
pixi run nebius-prep generate-lab <lab-id> [--arch x86_64|arm64] [--output-dir <dir>]
pixi run nebius-prep scaffold-custom-lab "<section-id-or-heading>" [--lab-id <id>] [--arch x86_64|arm64]
pixi run nebius-prep list-katas [--json]
pixi run nebius-prep generate-kata <kata-id> --lang python|c23|cpp23|go [--output-dir <dir>]
```

---

## Mode 1: Corpus Ingestion & Sync (`references/*.md`)

`nebius_prep.corpus` dynamically scans every `*.md` file inside `.agents/plugins/nebius/skills/nebius-practice/references/` — extracting YAML frontmatter,
chapters/modules, command-to-output tables, failure matrices, Interviewer Follow-Up Traps, and code snippets without hardcoded file lists.

1. **Inspect Active Study Corpus**:
   - Run `pixi run nebius-prep corpus-scan` (or `--json`) to inventory all active reference modules, failure tables, and oral follow-up traps.
   - Read `references/corpus-index.md` (when present) and target only the relevant module inside `references/*.md` rather than loading the entire corpus into
     context at once.
2. **Ingest New Gemini Notebook / Google Drive Study Docs**:
   - When the user drops new Gemini Notebook / NotebookLM `.md` files into `references/` or asks to pull fresh Google Docs via `gdrive`
     (`gdrive readonly export <doc_id> /tmp/export.md --format md`), strip any `[imageN]: <data:image/...>` base64 blobs, normalize escaped punctuation, add
     clean YAML frontmatter (`id`, `title`, `category`, `tracks`, `round_targets`, `tags`), validate with
     `pixi run rumdl check .agents/plugins/nebius/skills/nebius-practice/references`, and re-run `pixi run nebius-prep corpus-scan`.

---

## Mode 2: Autonomous Background-Agent Lab & Kata Synthesis

Whenever the user adds new research notes to `references/*.md` or asks to turn reference chapters into fresh hands-on drills in the background:

1. **Multi-Module Fan-Out via `run_workflow` (Preferred for 2+ Modules)**:
   - Execute [workflows/synthesize_from_references.py](workflows/synthesize_from_references.py) using the `run_workflow` tool:
     - `ScriptPath`: absolute path to `.agents/plugins/nebius/skills/nebius-practice/workflows/synthesize_from_references.py`
     - `Description`: `"Synthesize verified GCP VM labs and coding katas from Nebius reference Markdown"`
     - `Args`: `{"module_filter": "<optional topic>", "languages": ["python", "go"], "max_modules": 3}`
   - The workflow discovers candidate sections via `corpus-scan --json` and fans out parallel synthesis agents adhering strictly to
     [blueprints/gcp-vm-labs.md](blueprints/gcp-vm-labs.md) and [blueprints/coding-katas.md](blueprints/coding-katas.md).
2. **Single-Module Synthesis via `invoke_subagent`**:
   - For a single newly added section, run `pixi run nebius-prep scaffold-custom-lab "<section>"` and delegate a background subagent instructed to read both
     files under `blueprints/`, flesh out the lab and katas inside `.agents/scratch/`, and run all sandbox/compiler verification checks before reporting back.

---

## Mode 3: Interactive Broken GCP VM Incident Proctor

Ship and proctor realistic production incident drills across **6 built-in Nebius scenarios** (plus any custom-synthesized labs):

| Lab ID | Default VM | Subsystem & Observable Incident Symptom |
| :--- | :--- | :--- |
| `ssh-phase-a-pam-dns-stall` | `x86_64` (`e2-standard-2`) | SSH login hangs 25-30s pre-prompt; post-login typing is instant. |
| `ssh-phase-b-cgroup-io-psi` | `x86_64` (`e2-standard-2`) | Host `top` shows 99% idle CPU, yet every shell keystroke lags 0.5-2s. |
| `ssh-phase-c-pmtud-conntrack-blackhole` | `x86_64` (`e2-standard-2`) | Typing is instant, but `scp`/`git`/bulk streams freeze mid-flight. |
| `pxe-dhcp-opt93-opt77-boot-loop` | `arm64` (`t2a-standard-2`) | TFTP succeeds 100%, yet UEFI x86_64/ARM64 trays hang or loop `ipxe.efi`. |
| `linux-napi-softirq-accept-overflow` | `x86_64` (`e2-standard-2`) | Burst traffic triggers `TCP RST` aborts and climbing `softnet_stat` `squeezed`. |
| `kubevirt-vfio-iommu-pvpanic-audit` | `arm64` (`t2a-standard-2`) | GPU BAR1 MMIO fails, PCIe ACS audit fails, and `kdump` drops `pvpanic` events. |

### Proctoring Protocol

1. **Generate Bundle into Gitignored Scratch**:
   - Run `pixi run nebius-prep generate-lab <lab-id>` -> `.agents/scratch/nebius_labs/<lab-id>/`.
   - Present **only** `MISSION_BRIEF.md` to the user. **Never** reveal `HINTS.md`, `inject_fault.sh`, or `remediate_reference.sh` upfront!
2. **Choose Execution Target**:
   - **Live Ephemeral GCP VM**: Guide the user through `./gcloud_vm_lab.sh create` (confirming low-cost `e2-standard-2` / `t2a-standard-2` billing first),
     `./gcloud_vm_lab.sh inject`, and `./gcloud_vm_lab.sh ssh`.
   - **Local Zero-Cost Sandbox Drill**: Set `export NEBIUS_LAB_SANDBOX_ROOT="$(mktemp -d)"` and run `bash inject_fault.sh --confirm-lab-vm` to practice config
     forensics locally with zero workstation risk (`inject_fault.sh` hard-refuses execution without `--confirm-lab-vm` and refuses host `/` mutation unless
     `/etc/nebius-lab-vm-sentinel` or GCP `nebius-lab=true` metadata is present).
3. **Coach Socratically & Grade Deterministically**:
   - Ask which telemetry commands the candidate is running (`ssh -vvv`, `strace -tt -T`, `ss -tin`, `ping -M do -s 1472`, `/proc/pressure/*`,
     `/proc/net/softnet_stat`) and release Tier 1 -> Tier 2 -> Tier 3 hints from `HINTS.md` only on request.
   - Grade via `./gcloud_vm_lab.sh grade` (or `NEBIUS_LAB_SANDBOX_ROOT=... bash verify_fix.sh`).
4. **Mandatory Teardown**:
   - As soon as a GCP VM lab finishes, remind and assist the user to run `./gcloud_vm_lab.sh destroy` (which verifies `labels.purpose=nebius-lab` before
     deleting) so no billable VM stays orphaned.

---

## Mode 4: Infrastructure Kata TDD Coach (`python`, `c23`, `cpp23`, `go`)

Generate self-contained TDD-red katas modeling Nebius's core bare-metal, BMC, network-boot, GPU validation, and database internals:

1. `fencing-token-cas-lease` — YDB CAS lease + Rack Redfish Proxy monotonic high-water fencing (`409` zombie-worker guard & `ALLOCATED` workload lock).
2. `resilient-redfish-etag-client` — `If-Match` `ETag` (`HTTP 412`), `HTTP 202` `TaskService` polling, and leak-free 8-slot BMC session teardown.
3. `bmc-ping-pong-credential-rotator` — `Admin_A` / `Admin_B` dual-account atomic rotation surviving mid-flight packet loss after SPI flash writes.
4. `dhcp-opt82-opt93-boot-resolver` — ToR Option 82 / DHCPv6 Options 18+37 port mapping + Option 77 (`iPXE`) before Option 93 (`0x0007`/`0x000b`) loop breaker.
5. `nccl-busbw-dcgm-health-gate` — Collective `busbw` math (`2(n-1)/n` vs `(n-1)/n`), 400G vs 800G 92% RDMA floor, and Soperator `[node_problem]` ->
   `suspicious` -> `[hardware_problem]` RMA routing.
6. `keyset-cursor-lsm-amplification` — Stateless `O(log N)` composite keyset pagination (PgBouncer-safe, zero `backend_xmin` VACUUM stall) + YDB/RocksDB LSM
   write/space amplification and cold-shard compaction triggers.

### Coaching Workflow

1. Confirm target language (`python`, `c23`, `cpp23`, or `go`) and run `pixi run nebius-prep generate-kata <kata-id> --lang <lang>`.
2. Have the user execute the test runner shown in `<kata-dir>/README.md` first to observe the clean **TDD-Red** failure.
3. Review the user's implementation against production systems edge cases:
   - **Python 3.15**: `asyncio.Semaphore` backpressure, guaranteed `finally` cleanup, `ProcessPoolExecutor` `forkserver` picklability, `3.14t`/`3.15t`
     `Py_MOD_GIL_NOT_USED` safety.
   - **ISO C23 / C++23**: `<stdckdint.h>` overflow checks, `std::expected`, RAII session guards, AArch64 `memory_order_acquire`/`memory_order_release`
     (`LDAR`/`STLR`) vs x86 TSO.
   - **Go 1.27+ (`1.27.4`)**: `context.Context` cancellation, function-scoped `defer`, 3-index slice bounds (`s[:n:n]`), `bytes.Clone`, avoiding typed-nil
     interface traps, `new(expr)`, and `atomic.Pointer[Snapshot]` lock-free reads.
4. Keep `REFERENCE_SOLUTION.md` sealed unless the user passes all tests or explicitly writes `[SOLUTION]`.

---

## Mode 5: Oral Systems Interrogation Mock

Simulate the 60-minute Preliminary Infrastructure Screen, 60-minute System Design, or 90-minute Technical Deep Dive:

1. Run `pixi run nebius-prep corpus-scan --json` to pull Interviewer Follow-Up Traps and failure matrices across `references/*.md`.
2. Pose **one concrete production failure or architecture question at a time** without hinting at the answer (e.g., ISC `dhcpd` `option arch = 7` silent hang,
   `kdump` bypassing `pvpanic` without `crash_kexec_post_notifiers`, GIN `fastupdate` 4MB pending-list tail spikes, `mlx5` bifurcated DPDK `rdma-core` vs
   `vfio-pci`, GB200 NVL72 `nvidia-imex` / `4KB` KubeVirt vs `64KB` Slurm page granules, or SONiC `pfcwd` RoCEv2 PFC pause storms).
3. Challenge hand-wavy answers with quantitative follow-ups (exact syscalls, `/proc` counters, wire bytes, Big-O amplification, or blast-radius circuit
   breakers) before scoring clarity, depth, and operational realism.
