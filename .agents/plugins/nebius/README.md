# Nebius AI Infrastructure & Live Coding Prep Plugin

End-to-end interview preparation bundle for **Nebius GPUaaS** Senior and Staff Software Engineering loops across **AI Infra / GPU Clusters** (bare-metal
provisioning, Redfish/OpenBMC, ARM64 Grace Blackwell and Vera Rubin NVL72, KubeVirt/VFIO, DCGM/NCCL burn-in, YDB/ClickHouse) and **AI Infrastructure Networks**
(rail-optimized InfiniBand and RoCEv2 Clos fabrics, SONiC/FRR, VPP/SRv6 uSID, gNMI/UFM streaming telemetry, staged rollouts, and Go/Python automation).

The plugin combines two progressive-disclosure skills (`nebius-coding-proctor` and `nebius-practice`) with a typed **Python 3.15** CLI (`pixi run nebius-prep`)
and integrates directly with the sibling `leetcode` workspace plugin (`/leetcode-setup` + `leetcode` MCP `get_problem`).

## Architecture

```text
.agents/plugins/nebius/
├── plugin.json                              # Antigravity plugin manifest (3 starter prompts)
├── README.md                                # User-facing plugin & CLI documentation
├── assets/logo.svg                          # Transparent 128x128 GPU mesh + terminal icon
├── skills/
│   ├── nebius-coding-proctor/
│   │   ├── SKILL.md                         # 3-mode router: scaffold, strict no-AI proctor, follow-ups
│   │   └── references/
│   │       ├── nebius-problem-bank.md       # 64 curated Free & LeetCode Premium problems across 6 categories
│   │       └── proctor-rubric-and-traps.md  # Round 1 & 2 rubric, dry-run nudges, 5-language checklists
│   └── nebius-practice/
│       ├── SKILL.md                         # Incident labs, infra katas, corpus sync & oral drills
│       ├── blueprints/
│       │   ├── gcp-vm-labs.md               # Authoring & safety contract for broken GCP VM labs
│       │   └── coding-katas.md              # Multi-language TDD-red kata authoring contract
│       ├── workflows/
│       │   └── synthesize_from_references.py # Antigravity run_workflow pipeline for new corpus docs
│       └── references/
│           ├── corpus-index.md              # Drop-in Markdown schema for auto-ingested study notes
│           ├── gpu-fleet-architecture.md    # Bare-metal boot, Redfish, burn-in, NVL72, YDB fencing
│           ├── nebius-infrastructure-prep.md # Preliminary SWE technical manual & follow-up traps
│           ├── nebius-interview-playbook.md # Loop strategy, 90-min deep dive & 60-min system design
│           └── ai-cluster-network-engineering.md # IB/RoCEv2 Clos, SRv6/VPP, Go 1.27+ (1.27.4) & eBPF/mlx5
├── src/nebius_prep/                         # Typed Python 3.15 package (`pixi run nebius-prep`)
└── tests/                                   # Unit, bash syntax, workstation-guard & kata tests
```

Like `.agents/plugins/leetcode`, there is no separate plugin virtualenv: `nebius_prep` and its test suite execute inside the root Pixi workspace (`pixi.toml`
and `pyproject.toml`), with `PYTHONPATH` configured automatically on activation. Generated troubleshooting labs and coding katas write exclusively to
gitignored `.agents/scratch/nebius_labs/` and `.agents/scratch/nebius_katas/` directories so intentionally broken configs and TDD-red stubs never pollute
repository CI gates.

## Bundled Skills

### 1. `nebius-coding-proctor`

Covers algorithmic and production-code preparation for Nebius's **Round 1 (60-minute Preliminary SWE screen)** and **Round 2 (90-minute Technical Live Coding,
80% Medium / 20% Hard, plain browser editor, zero AI assistance)** across three explicit modes:

- **Mode 1: Nebius-Targeted `/leetcode-setup` Problem Scaffolding**: Selects or recommends curated Free and **LeetCode Premium** (`is_paid_only: false` and
  `true`) problems mapped to Nebius's six high-frequency pattern categories, confirms the target language (`cpp`, `python`, or `rust`), delegates repository
  scaffolding to `leetcode-setup` + `leetcode` MCP `get_problem`, and optionally appends a spoiler-free **Nebius Production Constraints Brief** (auxiliary space
  ceilings, naming discipline, and explicit boundary contracts).
- **Mode 2: Strict No-AI Live Coding Proctor**: Simulates a 60-minute single-problem screen or 90-minute two-problem live coding session. Enforces a **Mandatory
  Pre-Code Plan Gate** (step-by-step outline, time and auxiliary space Big-O, and concrete edge cases), coaches bugs exclusively through **Adversarial Dry-Run
  Trace Nudges** without writing patches, audits production code quality across Python 3.15, Go 1.27+ (`1.27.4`), C++23, ISO C23, and Rust 1.100+, and reserves
  solution output strictly for the `[SOLUTION]` escape hatch.
- **Mode 3: Post-Solve Systems Follow-Up Interrogation**: Bridges a passing DSA solution into Nebius Senior/Staff production scale-up questions (for example,
  `LRU Cache` -> 16-slot OpenBMC Redfish session pool with `ETag` concurrency; `Merge Intervals` -> Soperator/Slurm reservation coalescing and NVL72 compute
  tray spare allocation; `Sliding Window Maximum` -> 10 Hz gNMI PFC/Xid burst detection).

### 2. `nebius-practice`

Covers hands-on Linux/network troubleshooting, distributed-systems concurrency katas, and architectural/deep-dive oral readiness:

- **Corpus Ingestion & Sync**: Scans `.agents/plugins/nebius/skills/nebius-practice/references/*.md` (including newly dropped Gemini Notebook or Google Drive
  Markdown exports) into structured topics, failure matrices, and interviewer follow-up traps.
- **Background-Agent Synthesis (`run_workflow`)**: Uses `workflows/synthesize_from_references.py` or subagents to turn newly added reference modules into
  verified broken GCP VM labs and multi-language TDD-red coding katas under `.agents/scratch/`.
- **Interactive Broken GCP VM Incident Proctor**: Provisions low-cost Ubuntu 24.04 LTS x86_64 (`e2-standard-2`) or Grace-like ARM64 (`t2a-standard-2`) lab VMs
  via `gcloud_vm_lab.sh`, injects realistic faults safely behind `--confirm-lab-vm`, coaches diagnosis without spoilers, grades live state with `verify_fix.sh`,
  and enforces VM teardown.
- **Infrastructure Kata TDD Coach & Oral Interrogation**: Generates self-contained TDD-red infrastructure katas (fencing leases, Redfish `If-Match` / HTTP 202
  clients, ping-pong BMC credential rotation, DHCP Opt 82/93 boot loop resolution, NCCL `busbw` health gates, and keyset/LSM amplification) and drills the
  Interviewer Follow-Up Traps from the corpus.

## Integration with the `leetcode` Plugin

`nebius-coding-proctor` and `nebius-prep` compose directly with `.agents/plugins/leetcode`:

1. Every entry in `references/nebius-problem-bank.md` and `nebius_prep.catalog` carries a verified `frontend_id`, `slug`, and `Access` tier (`Free` or
   `Premium`), supporting both public (`is_paid_only: false`) and **LeetCode Premium** (`is_paid_only: true`) problems first-class via `leetcode` MCP
   `get_problem`.
2. `leetcode-mcp` authenticates LeetCode Premium requests automatically by reading `LEETCODE_SESSION` and `LEETCODE_CSRFTOKEN` from `~/.env` (or
   `~/.config/leetcode/credentials.env`), saved safely via hidden `read -s` prompts (`chmod 600 ~/.env`) and hot-reloaded on the next call with zero MCP/IDE
   restart. Pass `--free-only` to `nebius-prep` commands only as an opt-in fallback when practicing without an active Premium session.
3. `pixi run nebius-prep recommend` and `pixi run nebius-prep mock-pair` emit ready-to-paste `/leetcode-setup` prompt strings (such as
   `/leetcode-setup meeting-rooms-ii python` or `/leetcode-setup lru-cache python`) with zero algorithm hints.
4. When invoked in Mode 1, `nebius-coding-proctor` enforces the `leetcode-setup` rule that **the user must explicitly choose the language** (`cpp`, `python`, or
   `rust`), never guessing a default and never running `git push` on TDD-red stubs.

## CLI Usage (`pixi run nebius-prep`)

Run all commands from the repository root via Pixi:

```bash
# 1. Scan the reference Markdown corpus (including any newly added notes in references/)
pixi run nebius-prep corpus-scan

# 2. Browse or recommend Free + LeetCode Premium Nebius problems and Round 2 pairs (--free-only is opt-in)
pixi run nebius-prep list-problems
pixi run nebius-prep recommend --round 2 --category systems-design-ds --language python
pixi run nebius-prep mock-pair --language python --seed 42

# 3. List and generate broken GCP VM troubleshooting labs into .agents/scratch/nebius_labs/
pixi run nebius-prep list-labs
pixi run nebius-prep generate-lab ssh-phase-a-pam-dns-stall
pixi run nebius-prep generate-lab pxe-dhcp-opt93-opt77-boot-loop

# 4. List and generate TDD-red infrastructure coding katas into .agents/scratch/nebius_katas/
pixi run nebius-prep list-katas
pixi run nebius-prep generate-kata fencing-token-cas-lease --lang python
pixi run nebius-prep generate-kata resilient-redfish-etag-client --lang go
pixi run nebius-prep generate-kata nccl-busbw-dcgm-health-gate --lang cpp23
pixi run nebius-prep generate-kata dhcp-opt82-opt93-boot-resolver --lang c23
```

> [!IMPORTANT]
> Every generated `inject_fault.sh` script refuses to run unless executed inside a designated lab VM with `--confirm-lab-vm`, protecting the host workstation.
> Always run `./gcloud_vm_lab.sh destroy` at the end of a cloud VM drill to avoid idle compute charges.

## Language Support & Go Track Forward-Compatibility

Nebius's **AI Infra** track centers on **Python** (plus Linux, C/C++ hardware/driver boundaries, and ARM64), while the **Networks** track emphasizes **Go** and
**Python** (plus eBPF/XDP and `mlx5` datapaths). Support across this repository and plugin is structured for immediate Go practice today and zero-friction
handoff when a root Go track is added to `lc_dsa_practice`:

| Workflow Surface | Available Today | Upcoming Root `go` Track Handoff |
| --- | --- | --- |
| **`/leetcode-setup` repo scaffolding** | `cpp` (C++23), `python` (Python 3.15), `rust` (Rust 1.100+ Ed. 2024) | Every problem in `nebius-problem-bank.md` already ships an official LeetCode `golang` snippet; once `leetcode-mcp` exposes `go_snippet` and `leetcode-setup` adds `references/go.md` (`src/go/leet_code/`), Mode 1 routes `go` directly without changing the catalog. |
| **`nebius-coding-proctor` live mocks & reviews** | **Python 3.15**, **Go 1.27+** (`1.27.4`), **C++23**, **ISO C23**, **Rust 1.100+** | Full Go 1.27+ (`1.27.4`) production review checklist (`context.Context` cancellation, `runtime.hchan` batching, `atomic.Pointer`, 3-index slices, typed-nil error traps, `new(expr)`, Green Tea GC + `GOMEMLIMIT`) is active today in Mode 2 and `proctor-rubric-and-traps.md`. |
| **`nebius-prep generate-kata`** | `--lang python`, `--lang c23`, `--lang cpp23`, `--lang go` (`Go 1.27+` / `1.27.4`) | `--lang go` already generates standalone `go.mod` (`go 1.27`) + `kata.go` + `kata_test.go` packages in `.agents/scratch/nebius_katas/` ready for `go test ./...`. |

## Adding New Research Notes for Autonomous Synthesis

Drop any new clean GFM Markdown study guide (for example, exported from Gemini Notebook or Google Drive without embedded base64 image blobs) into
`.agents/plugins/nebius/skills/nebius-practice/references/` following the conventions in `corpus-index.md`. Run `pixi run nebius-prep corpus-scan` to verify
section discovery, then invoke `nebius-practice` to run `workflows/synthesize_from_references.py` and synthesize fresh GCP VM labs and multi-language katas.

## Verification

```bash
pixi run python -m json.tool .agents/plugins/nebius/plugin.json > /dev/null
pixi run rumdl check .agents/plugins/nebius
pixi run ruff check .agents/plugins/nebius/src .agents/plugins/nebius/tests
pixi run typecheck
pixi run pytest .agents/plugins/nebius/tests test/python/scripts/test_nebius_plugin.py
```
