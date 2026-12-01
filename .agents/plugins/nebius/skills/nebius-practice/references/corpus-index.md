---
id: corpus-index
category: corpus-schema-and-index
tracks:
  - ai-infra
  - networks
round_targets:
  - round-1-preliminary
  - round-2-coding
  - round-3-system-design
  - round-4-deep-dive
tags:
  - corpus-schema
  - gemini-notebook
  - google-drive
  - nebius-prep
  - lab-synthesis
  - kata-synthesis
---

# Nebius Infrastructure Study Corpus Index & Drop-In Schema

This directory (`.agents/plugins/nebius/skills/nebius-practice/references/`) stores the curated technical reference corpus for Nebius GPU-as-a-Service (GPUaaS)
interview preparation across both target loops: **Software Engineer - GPUaaS / AI Infra** (Python, Linux/shell, bare-metal lifecycle, BMC/Redfish,
IPv4/IPv6/DHCP/DNS/PXE, YDB/NoSQL, ARM64 Grace Blackwell) and **Software Engineer - GPUaaS / Networks** (Go 1.27+ / `1.27.4`, Python, dual-fabric InfiniBand &
RoCEv2/SRv6/VPP automation, CI/CD digital twins, multi-site gNMI telemetry, eBPF/XDP & `mlx5` bifurcated DPDK).

Both the `pixi run nebius-prep` CLI (`corpus.py`) and the `nebius-practice` background-agent synthesis workflow (`workflows/synthesize_from_references.py`)
dynamically scan every `*.md` file in this directory—requiring zero code changes when new Gemini Notebook or Google Docs study guides are dropped in.

## 1. Active Reference Modules

| File | Category | Target Tracks | Interview Stages | Core Technical Coverage & Lab/Kata Synthesis Anchors |
| :--- | :--- | :--- | :--- | :--- |
| `gpu-fleet-architecture.md` | `bare-metal-and-gpu-lifecycle` | `ai-infra`, `networks` | Rounds 1, 2, 3, 4 | 7-chapter Staff specification: Bare-metal provisioners vs custom Python/Go controllers, DHCPv4 Opt 82 / DHCPv6 Opt 18+37 & UEFI HTTP iPXE, TPM 2.0 Measured Boot & dual-bank firmware (`nvfwupd`), Redfish `ETag` `If-Match` & dual-account ping-pong rotation, Day-0/Day-N `dcgmi diag -r 4` / `nccl-tests` `busbw` / Xid & HBM row-remapping vs SRAM ECC / Ring-Replay SDC triangulation, ARM64 4K vs 64K kernels & NVLink-C2C (`LDAR`/`STLR`), and YDB Read-First OCC + Coordination monotonic fencing tokens. |
| `nebius-infrastructure-prep.md` | `systems-and-linux-internals` | `ai-infra`, `networks` | Rounds 1, 2, 3 | 7-module Preliminary & Systems Reference Manual: End-to-end bare-metal Reboot Button lifecycle (ACPI `S0`/`G2`/`G3`, Option 93/77 chainload loop breaking), L2-L7 HTTPS/DNSSEC/RFC 2308 negative caching/`sk_buff`/TCP `somaxconn`/NAPI `netdev_budget`, Phase A/B/C SSH & VM triage (PAM/DNS, PSI `some`/`full`, PMTUD blackhole, `nf_conntrack`, VPC BGP Route Distinguishers), KubeVirt + `vfio-pci`/`iommufd` + `virtio-fs` DAX + `pvpanic`/`kdump`, PostgreSQL cursors/PgBouncer/GIN `fastupdate`/YDB & RocksDB LSM compaction WA, CPython 3.12-3.15 free-threading (`nogil`, `abi3t`), and HGX B200 vs GB200 NVL72 hardware internals. |
| `nebius-interview-playbook.md` | `interview-strategy-and-system-design` | `ai-infra`, `networks` | Rounds 1, 2, 3, 4 | Full 4-stage execution playbook: Nebius 2026 stack intelligence (ClusterMAX 3.0 Platinum, MLPerf v6.1 Vera Rubin & GB300 NVL72, KubeVirt, Soperator, YDB, SRv6 uSID + VPP), Round 2 strict no-AI browser live-coding priorities, 90-minute single-project Technical Deep Dive structure + 15 Principal Engineer defenses, two 60-minute System Design blueprints (`nebius.gpuinfra.v1` 50k-GPU 6-region control plane & `nebius.netfabric.v1` staged canary rollout + 100 ms gNMI/UFM auto-mitigation), and Defense/Silicon-to-Cloud terminology & Bar-Raiser counter-scripts. |
| `ai-cluster-network-engineering.md` | `gpu-fabric-networking-and-go` | `networks`, `ai-infra` | Rounds 1, 2, 3, 4 | 7-chapter GPUaaS Network Software Architecture & Go Handbook: Dual-fabric Clos (RFC 5549 BGP Unnumbered, EVPN ESI-LAG) vs rail-optimized InfiniBand Quantum-2/X800, RoCEv2 PFC headroom physics, Spectrum-X & UEC 1.0 packet spraying/trimming, Ring AllReduce & DeepSeek-V3 MoE IBGDA physics, Day-0 ONIE/ZTP + LLDP/GUID isomorphism, Day-N `ygot` + Batfish + Containerlab + `gnmi_ext.Commit` + SONiC GCU + Break-Glass leases, NetBox 4.7/Cilium/Multus/Slurm `topology/block`, eBPF/XDP vs `mlx5` bifurcated DPDK, idiomatic Go 1.27+ (`1.27.4`) runtime/GC guide, and 3 fabric postmortems + production Go `remediation.Healer` controller. |

## 2. Drop-In Schema for New Research Markdown Files

When adding new Gemini Notebook study guides, whitepaper digests, or postmortem notes into `references/*.md`, follow the frontmatter and section conventions
below so `nebius_prep.corpus` and background synthesis agents extract chapters, CLI tables, failure matrices, code snippets, and oral interrogation traps
automatically.

### 2.1 YAML Frontmatter Contract

Start each file with YAML frontmatter describing its routing metadata.

> [!IMPORTANT]
> Omit any top-level `title:` key inside YAML frontmatter when the Markdown body begins with a `# Heading`. Under the repository's `rumdl` configuration,
> `MD025` treats `title:` in frontmatter as a level-1 heading and flags a duplicate H1 if `# Heading` is also present. Use `# <Document Title>` on the first
> heading line as the canonical title.

```yaml
---
id: unique-kebab-case-slug
category: gpu-fabric-networking-and-go
tracks:
  - ai-infra
  - networks
round_targets:
  - round-1-preliminary
  - round-2-coding
  - round-3-system-design
  - round-4-deep-dive
tags:
  - kubevirt
  - soperator
  - infiniband
  - go
source_doc_id: optional-google-drive-doc-id
---
```

### 2.2 Canonical Heading & Table Conventions

Structure body sections using standard GitHub-Flavored Markdown (GFM) headings (plain text without wrapping bold `**...**` inside headings):

1. **Document H1 (`# <Title>`):** Exactly one top-level `#` heading per file.
2. **Primary Modules / Chapters (`## Module <N>: <Name>` or `## Chapter <N>: <Name>`):** Top-level topical units indexed by `pixi run nebius-prep corpus-scan`
   as discrete lab/kata candidates.
3. **Diagnostic & Failure Tables (`### Failure Modes and Automated Recovery Matrix` or `### Command-to-Output Reference Table`):** GFM pipe tables mapping
   symptoms, exact Linux/Redfish/InfiniBand commands, expected failure signatures, and deterministic remediations.
4. **Fenced Code & Diagram Blocks:** Always specify an explicit info string (`bash`, `python`, `go`, `c`, `cpp`, `sql`, `protobuf`, `http`, `yaml`, `text`, or
   `mermaid`). Never leave bare Google Docs language labels (`Bash`, `Python`, `Go`, `Protocol Buffers`) unfenced.
5. **Oral Drill Hooks (`### Interviewer Follow-Up Traps`):** Place a `### Interviewer Follow-Up Traps` subsection at the end of major modules/chapters
   containing numbered or bulleted **Trap / Question / Answer** entries so `nebius-practice` oral interrogation mocks and kata edge-case generators harvest them
   directly:

```markdown
### Interviewer Follow-Up Traps

1. **Trap Name:** *"Exact skeptical interviewer question?"* **Answer:** Crisp production root cause, kernel/protocol invariant, and exact verification command or architectural fix.
```

## 3. Export Sanitization & Repository Hygiene Rules

Raw Markdown exports from Google Docs (`gdrive readonly export <DOC_ID> out.md --format md`) and NotebookLM notes frequently contain artifacts that violate
repository CI gates. Before committing any new `references/*.md` file, enforce all five checks:

1. **Zero Base64 Image Bloat:** Strip all embedded base64 PNG/JPEG image reference definitions and inline base64 image URIs before saving files into
   `references/`.
2. **Replace Dangling Image Placeholders:** Convert inline equation placeholders back into explicit mathematical expressions and replace architecture diagram
   placeholders with aligned ```text``` ASCII diagrams or valid ```mermaid``` diagrams (`flowchart TD`/`LR`, `sequenceDiagram`, `stateDiagram-v2` with quoted
   special-character labels).
3. **Clean Google Docs Escapes & Footnote Concatenations:** Unescape backslash-escaped Markdown punctuation (`#`, `-`, `_`, `=`, `+`, `[`, `]`, `*`) and escaped
   URL schemes, and strip concatenated superscript footnote suffixes (such as `2026` + `1`, `PID 1` + `1`, `HBM` + `49`, or `Yes` + `75`) while preserving
   genuine hardware/protocol identifiers (`ARM64`, `NVL72`, `RoCEv2`, `SHARPv4`, `IPv6`).
4. **Strict File Size Ceiling:** Keep every reference file `< 250 KB` (repository automated test ceiling: `< 1,000,000` bytes). Split multi-hundred-kilobyte
   compendiums by architectural domain if needed.
5. **Zero-Warning `rumdl` Formatting:** Run `pixi run rumdl fmt .agents/plugins/nebius/skills/nebius-practice/references` followed by
   `pixi run rumdl check .agents/plugins/nebius/skills/nebius-practice/references` (`line-length = 160`, GFM flavor, single trailing newline).

## 4. Ingestion & Lab/Kata Synthesis Workflow

Once a clean `.md` file is saved in `references/`:

```bash
# 1. Validate Markdown hygiene and file byte budgets
pixi run rumdl check .agents/plugins/nebius/skills/nebius-practice/references
wc -c .agents/plugins/nebius/skills/nebius-practice/references/*.md

# 2. Scan corpus sections, tables, code blocks, and interviewer traps
pixi run nebius-prep corpus-scan

# 3. Generate Broken GCP VM Labs or multi-language TDD-red Katas into gitignored .agents/scratch/
pixi run nebius-prep list-labs
pixi run nebius-prep list-katas
```

For newly added Gemini Notebook modules that do not yet have hand-curated built-in scenarios, invoke `nebius-practice` Workflow 2
(`workflows/synthesize_from_references.py` via Antigravity `run_workflow` or background subagents) to convert parsed corpus sections into workstation-safe
Broken GCP VM Lab bundles (`MISSION_BRIEF.md`, `HINTS.md`, `inject_fault.sh`, `verify_fix.sh`, `remediate_reference.sh`, `gcloud_vm_lab.sh`) and TDD-red Katas
(`python`, `c23`, `cpp23`, `go` targeting Go 1.27+ / `go 1.27`).
