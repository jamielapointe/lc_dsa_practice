---
id: nebius-interview-playbook
category: interview-strategy-and-system-design
tracks:
  - ai-infra
  - networks
round_targets:
  - round-1-preliminary
  - round-2-coding
  - round-3-system-design
  - round-4-deep-dive
tags:
  - interview-playbook
  - live-coding
  - system-design
  - technical-deep-dive
  - clustermax
  - mlperf
  - kubevirt
  - soperator
  - srv6-vpp
  - ydb
  - clickhouse
source_doc_id: 16q6eO5HG6rQnEXHtdUtWcyuGpHeferqXFahqOIcrQls
---

# Nebius Staff and Senior Infrastructure Interview Execution Playbook

To clear the Nebius Hiring Committee at the Senior or Staff bar across both simultaneous remote US loops (Software Engineer - GPUaaS / AI Infra and Software
Engineer - GPUaaS / Networks), you must present yourself not as a defense generalist or a silicon specification writer, but as a full-stack hardware-software
reliability architect who owns the physical fault boundary between bare-metal GPU trays and lossless network fabrics. Your background contains four high-signal
assets that rarely coexist in one engineer: hands-on early-career L2/L3 switching and PXE boot administration in the US Air Force and Honeywell, a rescued
bare-metal PowerPC-to-ARM64 platform bring-up with custom lock-free 1,000 Hz IPC at Raytheon, 2,000-node Linux SLURM cluster automation, and cross-layer
accelerator Debug, Trace, Analytics, and Recovery (DTAR) architecture on Google's Tensor SoC paired with Borg and Spanner data pipelines. Translated into
cloud-native primitives, that trajectory maps directly onto Nebius's hardest 2026 operational problems: bringing up liquid-cooled ARM64 Grace Blackwell (GB200
and GB300 NVL72) and Vera Rubin NVL72 racks alongside amd64 HGX B200 and B300 fleets while keeping multi-site cluster operations automated and boring. Your
primary execution risks in these loops are equally clear and require disciplined preemption. First, Nebius enforces a strict no-AI rule across live coding,
system design, and deep-dive rounds, evaluating raw problem-solving and what CTO Danila Shtan calls "round-shaped" end-to-end operational ownership. Second, the
Networks role emphasizes Go alongside Python, and you have not shipped production Go services yet, requiring you to frame Go's CSP concurrency and
garbage-collected runtime through your C++20 lock-free atomics, Google memory/GC profiling, and Comprehensive Rust instruction. Third, Nebius's 90-minute
Technical Deep Dive stays relentlessly on a single past project to audit your individual code and design decisions; choosing your Google Tensor SoC work as that
anchor would trap you behind silicon NDA walls and specification-heavy scope, whereas anchoring on your Raytheon ARM64 bare-metal rescue (for AI Infra) and
2,000-node SLURM and telemetry platform (for Networks) gives you complete source-level transparency and clear individual ownership.

## Chapter 1: Nebius Architectural Intelligence and Role Positioning Narratives

### Nebius In-House Engineering Philosophy and 2026 Technical Stack

Headquartered in Amsterdam (Nasdaq: NBIS) with more than 1,500 employees including hundreds of hardware, software, and AI R&D engineers, Nebius operates as a
vertically integrated AI cloud rather than a reseller of off-the-shelf white-box servers. Unlike bare-metal-first GPU neoclouds, Nebius built a software-defined
architecture on layered Kubernetes clusters managing tenant virtual machines via KubeVirt, KVM, and QEMU, while reserving raw bare-metal clusters for massive
long-term customer rentals. By bypassing hypervisor emulation on the critical datapath through direct PCIe VFIO passthrough (with KubeVirt supporting IOMMUFD
/dev/vfio/devices/vfioN passthrough on ARM64), vCPU-to-pCPU NUMA pinning, and virtual Performance Monitoring Unit (vPMU) hardware counter inheritance, Nebius
achieves bare-metal-class compute and collective communication performance inside virtualized multi-tenant clusters.

```text
+---------------------------------------------------------------------------------------------------+
| Nebius Vertically Integrated AI Cloud Architecture (2026 Production Stack)                        |
| +-----------------------------------------------------------------------------------------------+ |
| | Orchestration & Workload Plane: Managed Soperator (Slurm-on-K8s + Topograph + <=10s Passive / | |
| | nccl-tests Active Checks) + KubeVirt Multi-Tenant VMs (IOMMUFD VFIO + NUMA Pinning + vPMU)    | |
| +-----------------------------------------------+-----------------------------------------------+ |
| | Storage Plane: YDB (10+ Regions, ACID Tablets)| Dual Network Fabrics:                         | |
| | + virtio-fs Shared Root (987 GB/s R / 442 W)  | - Backend: 3-Tier Quantum-2/X800 IB & RoCEv2  | |
| | + S3 Object Storage (2 GiB/s Write per GPU)   | - Frontend/WAN: SRv6 uSID + VPP + FRR + SONiC | |
| +-----------------------------------------------+-----------------------------------------------+ |
| | Custom ODM Hardware & Direct-to-Chip Liquid-Cooled Data Centers (Mantsala, Vineland, KC, UK): | |
| | amd64 8-GPU HGX H200/B200/B300 + arm64 72-GPU Grace Blackwell GB200/GB300 & Vera Rubin NVL72  | |
+---------------------------------------------------------------------------------------------------+
```

This vertical integration produced external benchmarks across 2025 and 2026 that anchor your technical talking points. On September 23, 2026, independent
analyst firm SemiAnalysis promoted Nebius from Gold (ClusterMAX 2.0, November 2025) to the top **Platinum** tier in **ClusterMAX 3.0**, placing Nebius alongside
CoreWeave across 77 rated providers and ahead of Google Cloud, Oracle, and Azure. During multi-month live evaluations on NVIDIA GB300 and HGX B300 clusters,
SemiAnalysis injected synthetic Nvidia kernel log errors and PCIe bridge hardware faults; according to Nebius's published ClusterMAX 3.0 summary, fault
detection on Nebius's GB300 rack was immediate and the compromised node was automatically restored to service in 8 hours and 40 minutes, whereas other tested
GB300 providers failed automatic restoration. Weeks prior to your loop, on November 16, 2026, Nebius also announced **MLPerf Training v6.1** submissions ranking
first at rack scale among Vera Rubin NVL72 entries (64-GPU scale on gpt-oss 20B and Qwen3.5-397B) and posting the fastest 64-GPU GB300 NVL72 result in the
Available cloud category on its virtualized platform, following earlier first-place submissions in MLPerf Inference v5.1 and v6.0 across GB200 NVL72, HGX B200,
and HGX B300 systems.

| Architectural Layer | Nebius In-House Implementation (2025 to 2026 Vintage) | Operational Impact and Relevance to Your Loops |
| :---- | :---- | :---- |
| **Hardware R&D and Data Centers** | In-house server, chassis, firmware, and direct-to-chip liquid-cooled rack co-design with ODM partners (which Nebius reports delivers ~20% more AI compute per watt). Operates flagship Mäntsälä, Finland facility (75 MW, district heat recovery heating ~2,500 homes; 310 MW Lappeenranta AI factory announced), Vineland, NJ (300 MW site backing a $17.4B to $19.4B Microsoft contract), Kansas City, MO, Paris, Iceland, the UK, and >200 MW contracted in Israel. | Owning board and firmware baselines from the contract manufacturer floor means the AI Infra team automates multi-stage acceptance tests (gpu_burn, PSU impulse load, 8 to 12 hr DCGM -4 EUD runs) from factory assembly through rack bring-up. |
| **Compute Fleet and CPU/GPU Mix** | Heterogeneous fleet spanning amd64 8-GPU servers (HGX H200, B200, B300) and liquid-cooled arm64 72-GPU racks (Grace Blackwell GB200 NVL72, GB300 NVL72, and Vera Rubin NVL72) unified via rack-scale NVLink 5/6 domains, nvidia-imex channels, and NVOS/NMX switch trays. | Directly explains why the AI Infra role calls for **ARM64 production support** and systems that get redesigned within weeks as new rack-scale GPU architectures arrive. |
| **Virtualization and Orchestration** | Private Nebius Kubernetes clusters managing customer VMs via **KubeVirt** (KVM/QEMU) with zero-overhead VFIO GPU and InfiniBand passthrough. Open-source **Soperator** (and self-service Managed Soperator) runs Slurm-on-Kubernetes with quick (<=10s) passive and nccl-tests active health checks plus NVIDIA Topograph topology scheduling. | Nebius reported reaching a weekly average MTBF of 168,000 GPU-hours on a 3,000-GPU cluster in Q2 2025 while enabling fast on-demand VM scaling, pre-emptible capacity, and graceful node draining. |
| **Storage Datapath** | Powered by open-source **YDB** across 10+ regions on NVMe and HDD. Worker VMs mount a shared root filesystem via **virtio-fs** (197 TB in ClusterMAX testing; Nebius reported 987 GB/s read and 442 GB/s write across 302 hosts), alongside S3 object storage rated up to 2 GiB/s write per GPU and third-party WEKA/VAST options. | SemiAnalysis measured a 22.1 GB PyTorch container pull in 45 to 60 seconds, cutting node startup from >10 minutes to 2 to 3 minutes and accelerating hot-spare replacement during automated repair. |
| **Dual Network Fabrics** | **Backend East-West Fabric:** Non-blocking 3-tier rail-optimized fat-tree (Scalable Unit Leaf, POD Core, Fabric Root) over NVIDIA Quantum-2 400G InfiniBand (Subnet Manager, UFM API rail checks, IBGDA GPUDirect Async) and Spectrum-X RoCEv2. **Frontend & WAN:** Open-source **VPP** cloud gateways ("traffic processors"), **FRR**, **SONiC**, and end-to-end **SRv6 uSID** (draft-filsfils-srv6ops-srv6-e2e-dc-frontend-wan-03), with **Vector** telemetry. | Explains the Networks role's charter: building Go and Python services between switches/VPP traffic processors and the cloud platform so day-0/day-N rollouts, drift detection, and multi-site observability stay "safe, scalable, and boring". |

### Concrete Answers to Why Nebius, Why This Team, and What You Expect

Nebius interviewers and hiring managers routinely ask a two-part motivation question in the preliminary and hiring-manager conversations:
*"Why did you pick this specific role at Nebius, and what do you expect once you join?"*. Generic enthusiasm about AI growth falls flat with Amsterdam and US
principal engineers. Your answers must connect specific Nebius architectural choices to your exact career arc while setting grounded expectations about pace,
ownership, and operational rigor.

#### Track 1 Spoken Framework: Software Engineer - GPUaaS / AI Infra

"Every stage of my career has converged on the fault line where physical hardware meets automated systems software. I started out in the Air Force and Honeywell
racking bare-metal servers and configuring switches, VLANs, DHCP, DNS, and PXE network boot by hand. At Raytheon, I paired that operational foundation with
low-level systems engineering: I stepped in as Integration Lead to rescue a bare-metal PowerPC-to-multi-core ARM64 platform migration using Linux and QEMU
hardware abstraction layers, while also building Python orchestration and telemetry triage tooling across a 2,000-node Linux SLURM cluster. Most recently at
Google Silicon, I moved down into accelerator platform architecture on the Tensor SoC, defining Debug, Trace, Analytics, and Recovery subsystems alongside
distributed Python telemetry pipelines on Borg and Spanner. I picked the Hardware and AI Infra role at Nebius because you refuse to treat GPU hardware as an
opaque vendor appliance, yet you also refuse to give up cloud-native software velocity. Running KubeVirt with direct VFIO passthrough and YDB-backed virtio-fs
shared roots on custom ODM server racks, and extending that stack from amd64 HGX B200s onto liquid-cooled arm64 Grace Blackwell and Vera Rubin NVL72 racks,
turns bare-metal provisioning, multi-stage DCGM burn-in, and auto-remediation into core software architecture problems. Seeing how your GB300 clusters handled
synthetic kernel and PCIe fault injection in SemiAnalysis's ClusterMAX 3.0 testing immediately clicked with my DTAR and ARM64 bring-up work. As for what I
expect day-to-day: your job posting was upfront that systems here often get redesigned within weeks because new NVIDIA rack generations land faster than
off-the-shelf tooling matures. I expect minimal bureaucracy, end-to-end ownership from Python services and NoSQL state stores down to Redfish BMCs, network
boot, and kernel dmesg logs, and tight collaboration across US and European engineers to turn hardware faults into fast, deterministic self-healing workflows."

#### Track 2 Spoken Framework: Software Engineer - GPUaaS / Networks

"My grounding in networking started hands-on in the Air Force and at Honeywell, where I managed switches, ports, VLANs, IPv4 routing, DHCP, and PXE boot across
enterprise and tactical sites, so I learned firsthand how fragile manual network changes are. Over the next twenty years, I moved into software engineering
focused on high-rate datapaths and fleet observability: building resilient state sync over degraded links at Northrop Grumman, engineering lock-free 1,000 Hz
shared-memory IPC and benchmarking OpenSSL against hardware crypto ASICs at Raytheon, and building automated regression and telemetry pipelines first across a
2,000-node HPC cluster and now across Borg, Spanner, and Bigstore at Google. I picked the GPUaaS Networks role because at multi-thousand-GPU scale, training
goodput lives or dies on the network fabric. What stands out about Nebius is that you engineer across two distinct high-performance network worlds at once:
rail-optimized InfiniBand and RoCEv2 backend fabrics where a single degraded optic or PFC pause storm can stall an entire collective job, alongside an
open-source SRv6 uSID and VPP gateway frontend scaling across sites like Mäntsälä, Kansas City, and Vineland. In ClusterMAX 3.0, SemiAnalysis remarked that 'a
good cluster is generally boring,' and your job description used that exact word: building the software services between switches, traffic processors, and the
cloud platform to make network operations safe, scalable, and boring. What I expect in this role, particularly as one of the first US hires in this engineering
tribe, is high autonomy and direct operational accountability. I expect to ramp quickly into your Go and Python codebases, sit directly with network engineers
and SREs to turn real operational pain into product-grade services, and own source-of-truth APIs, CI/CD pre-flight guardrails, staged rollouts, drift detection,
and high-signal multi-site telemetry that cut incident triage from hours to minutes."

### Positioning Simultaneous Dual-Track Loops as a Strategic Strength

If a recruiter, hiring manager, or Bar-Raiser asks why you are interviewing for both AI Infra and Networks simultaneously, never sound undecided. Frame both
loops as two halves of a unified physical failure boundary in rack-scale GPU clusters. In traditional CPU clouds, host lifecycle management and network
automation stopped cleanly at a Top-of-Rack Ethernet port. In Nebius's Blackwell and Vera Rubin clusters, that wall no longer exists. Each HGX or NVL72 tray
passes multiple 400G/800G ConnectX adapters via PCIe VFIO directly into guest workloads while coordinating rack-wide NVLink memory domains through nvidia-imex
daemons and NVOS/NMX switch trays. Nebius's own engineering blog on cross-rack NIXL-EP failures on GB300 illustrates this exact coupling: a multi-rack
collective setup failure initially blamed on a missing nvidia_peermem kernel module actually traced across dma-buf, IMEX domain boundaries, and InfiniBand
UCX/HPC-X compatibility. Similarly, when an AllReduce stalls in production, an isolated host daemon cannot tell without fabric correlation whether the root
cause is a host PCIe AER bus reset, an nvidia-imex version mismatch on an ARM64 compute tray, a degraded optical transceiver dropping Rx power, or a rail
assignment discrepancy in NVIDIA UFM. Present your dual-track candidacy using three crisp arguments:

1. **Unified Fault-Boundary Thesis:** State that at HGX B200/B300 and GB200/GB300 NVL72 scale, bare-metal lifecycle automation (BMC, PCIe, VFIO, kernel drivers,
   burn-in) and fabric automation (rail validation, gNMI/UFM telemetry, link cost-out) share a single operational blast radius.
2. **Cross-Layer Scar Tissue:** Point out that because you have configured physical switches and PXE boot, debugged bare-metal PCIe and ARM64 HAL layers, and
   built 2,000-node cluster telemetry pipelines, you prevent split-brain states and finger-pointing between host remediation workflows and network
   auto-mitigation workflows.
3. **Alignment with Nebius's Engineering Culture:** Reference CTO Danila Shtan's emphasis on "round-shaped" engineers who reason across hardware, OS,
   networking, and operations (reflected in Nebius's multi-team engineering bootcamp model), and tell each hiring manager plainly that whichever side of the
   host-fabric boundary you join, they gain a senior architect who already speaks the adjacent team's state machines and failure modes.

### Four-Stage Loop Structure and Strict No-AI Live Coding Execution Protocol

Across both Nebius US remote loops (**Software Engineer - GPUaaS / AI Infra** and **Software Engineer - GPUaaS / Networks**), the hiring pipeline runs four
stages with **zero take-home assignments** and a **strict ban on AI assistance** during every round:

| Stage | Format & Duration | Primary Evaluation Signals |
| :--- | :--- | :--- |
| **Round 1: Preliminary Screen** | 60-minute hybrid screen | Role motivation, Linux/networking/virtualization/database systems interrogation, and initial browser live coding. |
| **Round 2: Technical Live Coding** | 90-minute 2-problem live coding (80% Medium / 20% Hard) | Plain online code editor with autocomplete disabled; pre-code plan, explicit Big-O justification aloud, clean production identifiers, single-pass/in-place buffer discipline, and adversarial dry-run tracing. |
| **Round 3: System Design** | 60-minute architecture design | Quantitative scale math, autonomous regional cells, gRPC/Protobuf & YDB/ClickHouse state schemas, OOB vs in-band isolation, and blast-radius circuit breakers. |
| **Round 4: Technical Deep Dive** | 90-minute single-project audit | Relentless line-of-ownership audit of one complex production system: initiation, rejected alternatives, concurrency/memory internals you personally coded, empirical failure triage, and 2026 cloud-native redesign. |

For **Round 2 Live Coding** (`nebius.com/careers/interviews/backend`), focus timed plain-editor practice in Python 3.15, Go 1.27+ (`1.27.4`), C++23, or Rust
1.100+ on six infrastructure-mapped problem families:

1. **In-Place String/Buffer & Two-Pointer Compaction:** Zero extra buffer allocation (`O(1)` auxiliary space), explicit UTF-8 vs ASCII boundary checks, and zero
   throwaway identifiers (`tmp`, `arr2`, `res1`).
2. **Graph/Tree Traversals & Topological Dependencies:** Fabric rail/switch reachability, cycle detection in SONiC/systemd dependency graphs, and constrained
   binary-tree DFS.
3. **Sliding-Window Telemetry & Rate/Anomaly Trackers:** Monotonic deque / two-pointer windows over Xid/FEC error streams and per-tenant token-bucket /
   sliding-window rate limiters.
4. **Interval Merging, Slurm Reservation Scheduling & Heaps:** Gang-scheduled GPU allocation timelines, maintenance window coalescing, and min-heap rack
   capacity packing.
5. **Systems Data Structures:** LRU/LFU caches with TTL expiration (modeling 8-to-16 slot BMC Redfish session pools), time-based key-value snapshots, and
   Compare-And-Swap monotonic fencing leases.
6. **Bounded Concurrency & Binary Search on Capacity:** Semaphore-gated worker pools, `If-Match` `ETag` retry loops, and monotonic feasibility binary search
   over link/batch budgets.

## Chapter 2: 90-Minute Technical Deep Dive Blueprint

### Mechanics of the Nebius Deep Dive and Candidate Project Evaluation

Nebius's published interview documentation positions the **90-minute Technical Deep Dive** as a decisive evaluation gate for Senior and Staff engineers. Rather
than skimming three or four resume bullets, interviewers spend the entire 90 minutes dissecting **one complex production project**. They probe four specific
signals: who initiated the project and what operational or business constraint drove it; your strict individual contributions and rejected architectural
alternatives rather than team-wide accomplishments; how the software was deployed, tested, broken, and debugged in real operation; and what you learned and
would design differently today.

```mermaid
flowchart LR
    B1["0-10m: Initiation, Business Stakes & Scope Triage"] --> B2["10-30m: Architecture & Rejected Off-the-Shelf Alternatives"]
    B2 --> B3["30-60m: IC Code Internals (ARM64 LDAR/STLR, Ring Buffers, AST/Locks)"]
    B3 --> B4["60-75m: Production Failures & Empirical Crossover Benchmarks"]
    B4 --> B5["75-90m: Self-Critique & 2026 Cloud-Native Redesign (Rust/eBPF/YDB/ClickHouse)"]
```

Evaluating your three candidate projects against Nebius's rubric exposes a decisive trap in
**Project C (Google Tensor SoC DTAR Architecture and Hardware Trace/DMA Optimization)**. In your resume and work notes, your Google Silicon role centers on
writing platform architecture specifications and prototypes for Debug, Trace, Analytics, and Recovery (DTAR) and memory coherency subsystems, alongside C++
memory and Garbage Collection profiling harnesses across DV, SiVal, and Linux kernel teams. Notably, CoreSight is not even explicitly cited in your resume or
work-details notes (though standard ARM SoC trace pipelines rely on CoreSight STM/ETR AXI DMA sinks), and proprietary Tensor SoC RTL, memory maps, and
unreleased accelerator bugs are strictly bound by Google NDAs. If a Nebius Principal Engineer drills for 60 consecutive minutes into production deployment
rollbacks, exact C++/Python data structures you personally shipped, and operational failure metrics, anchoring on NDA-restricted silicon architecture specs will
force you to decline deep implementation questions. Keep Project C as a high-credibility 5-minute supporting analogy, and anchor your 90-minute Deep Dives on
your two Raytheon production platforms where you personally authored the core software engines.

| Candidate Flagship Project | Core Technical Scope (Verified from Resume and Work Notes) | AI Infra Fit | Networks Fit | Bar-Raiser Verdict and Track Assignment |
| :---- | :---- | :---- | :---- | :---- |
| **Project A: Raytheon Bare-Metal PowerPC to Multi-Core ARM64 Rescue, Lock-Free Pub/Sub, QEMU HAL, & CastXML Codegen** | Rescued schedule of a struggling migration from a 3-card single-core bare-metal PowerPC unit to a 2-card multi-core ARM64 unit running VxWorks RTOS. Engineered lock-free shared-memory Pub/Sub IPC (700 to 1,000 Hz), Linux/QEMU HAL/OSAL staging, Python LLVM/CastXML AST-to-Ada/DDF codegen (weeks to <1 hr), real-time Ethernet event-ID logging, and OpenSSL vs ASIC crypto benchmarks. | **Primary #1 Choice** (Direct match for bare-metal bring-up, ARM64 memory ordering, Linux/QEMU emulation, PCIe faults, and CI/CD guardrails). | **Strong Co-Anchor** (Use if a single shared Deep Dive covers both tracks, spotlighting 1,000 Hz wire serialization, Ethernet binary telemetry, and CastXML source-of-truth generation). | **#1 Story for AI Infra Loop.** Unmatched C++ and Python IC depth, real hardware failure debugging, and clear impact on a ~$500M program. |
| **Project B: Raytheon 2,000+ Node Linux SLURM HPC Orchestrator, Redis Locking, & Multi-Rate Telemetry Triage** | Designed and built full-stack Python automation services, operator GUIs, Redis-backed distributed file locking for concurrent master batch statistics files, and automated scalar baseline + multi-rate (30 to 1,000 Hz) time-series triage across 2,000+ Linux nodes (100,000+ jobs; 1M+ points/run), cutting triage from hours to minutes. | **Secondary Backup** (Strong 2,000-node Linux scale and Python/NoSQL state orchestration, though lighter on low-level hardware management than Project A). | **Primary #1 Choice** (Directly mirrors multi-site observability pipelines, signal-quality regression filtering, distributed state coordination, and operator toil reduction). | **#1 Story for Networks Loop** (if running separate Deep Dives; weave in CastXML schema codegen and Northrop Grumman degraded-link sync when discussing source-of-truth contracts). |
| **Project C: Google Silicon Tensor SoC DTAR & Trace/Memory Coherency Architecture** | Defined DTAR and Memory Coherency platform software architecture specs and prototypes for Tensor SoC hardware accelerators; led cross-layer C++ memory and GC profiling under heavy load across silicon validation and Linux kernel teams. | **Supporting Reference Only** (Strong modern accelerator credibility, but specification-heavy and NDA-restricted for a 90-min code/ops audit). | **Supporting Reference Only** (Effective 3-minute comparison between hardware trace FIFO/AXI DMA backpressure and switch telemetry backpressure). | **Do Not Use as 90-Min Anchor.** Cite briefly when connecting historical embedded observability to modern accelerator/cloud telemetry. |

### 90-Minute Defense Outline and Strict IC Ownership Boundaries

Nebius Principal Engineers rapidly downgrade senior candidates who say *"we built"* across a ~60-engineer program without isolating their own commits and design
decisions. Drive the 90-minute session proactively across five structured blocks, stating upfront what you personally architected and coded versus what adjacent
teams executed.

1. **Minutes 0 to 10 (Problem Initiation, Business Stakes, and Triage Scope):** Establish why the project existed and what was broken when you stepped in. For
   **Project A (AI Infra)**, explain that a ~$500M program porting operational algorithms from a 3-card single-core bare-metal PowerPC stack to a 2-card
   multi-core ARM64 VxWorks unit was slipping schedule with a relatively new software team; you were brought in as Integration Lead, triaged what features had
   to be cut from the initial release versus what low-level memory and communication bugs had to be fixed immediately, and architected the core platform
   abstractions. For **Project B (Networks)**, explain how 60+ engineers running 100,000+ batch simulation jobs across a 2,000+ node Linux SLURM cluster
   suffered master summary file corruption under concurrent writes and spent hours manually sifting through 1M+ telemetry points per run to diagnose
   regressions.
2. **Minutes 10 to 30 (System Architecture and Rejected Alternatives):** Sketch the end-to-end block diagram on the digital whiteboard and explicitly contrast
   your design against off-the-shelf alternatives you rejected (such as kernel-trapping POSIX queues or heap-allocating middleware at 1,000 Hz in Project A, or
   networked POSIX flock/fcntl locks across 2,000 NFS/Lustre clients in Project B).
3. **Minutes 30 to 60 (Deep Individual Implementation Internals):** Walk directly into memory layouts, concurrency invariants, failure atomicity, and AST/schema
   code paths that *you* wrote. Keep the discussion concrete: ARM64 weak memory ordering (acquire/release), cache-aligned double/ring buffering, QEMU HAL
   link-time seams, CastXML Clang AST bit-offset extraction, or Redis TTL lease locking and two-tier scalar-versus-time-series triage.
4. **Minutes 60 to 75 (Production Failure Modes, Empirical Benchmarks, and Rollout):** Walk through a high-stakes failure you caught with hard telemetry. In
   Project A, detail your geometric-progression packet-size benchmark proving that vendor hardware encryption ASIC calls failed 700 to 1,000 Hz budgets on small
   messages due to dynamic memory allocations per key rotation and setup overhead, giving security and program leadership empirical proof to adopt software
   OpenSSL. In Project B, detail handling crashed SLURM workers, lock lease expiration, and automated baseline regression grading.
5. **Minutes 75 to 90 (2026 Cloud-Native Redesign):** Critique your own historical design flaws before the interviewer has to dig for them, showing how you
   would rebuild the system today using FlatBuffers/Protobuf, Rust, Linux eBPF ring buffers, YDB, and ClickHouse.

| Project Track | Strictly "I Architected and Personally Coded" (Claim 100% IC Ownership) | "I Co-Developed, Guided, or The Team Executed" (Credit Cleanly) |
| :---- | :---- | :---- |
| **Project A (AI Infra Anchor): ARM64 Bare-Metal Rescue** | 1. **Lock-Free Shared-Memory Pub/Sub Datastore (C++):** Designed and wrote the thread- and process-safe shared-memory IPC engine supporting dynamic runtime endpoint registration and 700 to 1,000 Hz streaming across multi-core ARM64. 2. **Linux Host HAL/OSAL & QEMU Emulation:** Engineered the Hardware and OS Abstraction Layers enabling core embedded software to run natively on Linux x86 hosts and inside QEMU using simulated or recorded hardware telemetry. 3. **LLVM/CastXML AST Telemetry & Ada Codegen (Python):** Built the Python + CastXML pipeline scanning C++ ASTs to auto-generate Ada records and bit-packed/multiplexed telemetry Data Definition Files (DDFs), cutting release integration from weeks to under 1 hour. 4. **Event-ID Ethernet Logger, Kalman Optimization & Crypto Benchmarks:** Coded the low-latency binary event-ID logger with off-device formatting; executed the geometric-size OpenSSL vs hardware ASIC benchmark; refactored the Kalman update into a double-buffered background task (6 IMU frames down to 1); authored C++20/Python standards and Git/CMake/Clang sanitizer CI gates. | 1. **PCIe Inter-Board Link:** Collaborated across a multidisciplinary team (EE, firmware, low-level device drivers, GNC) to bring up and debug board-to-board PCIe communications (claim cross-layer integration and memory/bus fault debugging, not solo PCB or driver authorship). 2. **Broader Application Modules:** Ported tasking/signaling glue and optimized critical math/ML kernels, while ~60 engineers across the three IPT sections (System SW, Algorithm Application SW, Simulation SW) delivered feature modules. 3. **Release Scope Triage:** Partnered with program management to defer non-critical scope from the initial release. |
| **Project B (Networks Anchor): 2,000-Node HPC & Telemetry Platform** | 1. **HPC Automation Services & Operator GUI (Python):** Architected and coded the full-stack Python configuration, submission, monitoring, and batch orchestration tooling across the 2,000+ node SLURM cluster (100,000+ jobs). 2. **Redis Distributed File-Locking Mechanism (Python + Redis):** Designed and implemented the Redis in-memory distributed lock service coordinating concurrent worker updates to per-batch master statistics files. 3. **Two-Tier Statistical & Time-Series Triage Engine:** Built the automated first-pass scalar regression analyzer (Pk, Pg, Acq %, Acq time, false acquisitions compared against baselines) paired with deep-dive 30 to 1,000 Hz time-series extraction (1M+ points/run), cutting triage from hours to minutes. | 1. **Physical HPC Cluster & Base SLURM Operations:** Enterprise IT and HPC administrators maintained physical compute racks, storage arrays, network switches, and base SLURM daemons. 2. **Underlying Physics & Sensor Models:** Domain simulation engineers authored the broader engagement environment models run by the batch orchestrator (alongside GNC filters and 6-DOF kinematics you authored in your systems role). |

### The 15 Hardest Skeptical Principal Engineer Questions and Defenses

Prepare for Nebius principal engineers to bypass surface narratives and probe concurrency edge cases, hardware memory models, and distributed failure modes.
Master these 15 high-probability questions (Questions 1 to 10 target Project A and low-level datapaths; Questions 11 to 14 target Project B and distributed
telemetry; Question 15 addresses what you would design differently today across both).

1. **"Why build a custom shared-memory Pub/Sub datastore on VxWorks instead of using POSIX message queues, DDS, or ZeroMQ?"** At 700 to 1,000 Hz (a 1.0 to 1.43
   ms frame budget), kernel-mediated POSIX message queues incur system-call context switches and per-subscriber buffer copies, while general-purpose DDS or
   ZeroMQ stacks perform dynamic heap allocations (malloc/free) and socket framing that introduce non-deterministic tail-latency spikes. Your datastore resolved
   endpoint registrations during initialization/mode setup, backed topics with statically pre-allocated shared-memory slots, and published frames via lock-free
   atomic index/sequence updates with zero heap allocations on the real-time path.
2. **"PowerPC and x86 hide concurrency bugs that blow up on multi-core ARM64. What exact memory-ordering and alignment bugs hit you during the port, and how did
   your Pub/Sub prevent torn reads?"** On the legacy single-core bare-metal PowerPC cards, tasks ran sequentially on one CPU where interrupt masking serialized
   shared-data access and hardware tolerated many unaligned loads. Moving to multi-core ARMv8-A (such as Cortex-A76) introduced true multi-core concurrency over
   a weakly ordered memory architecture where payload stores can be observed out of order relative to an index update without explicit barriers, plus strict
   alignment traps on device/strongly-ordered memory. Producers wrote complete frame bytes into an inactive buffer slot first, executed a C++ std::atomic store
   with std::memory_order_release (emitting stlr on ARM64) on the published index/sequence word, and subscribers loaded that word with std::memory_order_acquire
   (ldar), guaranteeing full payload visibility without mutex contention.
3. **"If a producer writes at 1,000 Hz and a lower-priority reader stalls for 4 ms, a simple two-slot double buffer will tear when the writer laps the reader.
   How did you prevent that without ever blocking the 1,000 Hz publisher?"** Acknowledge directly that a naive two-buffer ping-pong fails if a reader stalls
   across two write cycles. Explain using a multi-slot lock-free ring (3+ slots) or seqlock-style odd/even monotonic sequence counter (seq): the publisher never
   waits for readers, advances to the next non-published slot, increments seq around the payload write with release fences, and updates the latest slot index;
   the subscriber snapshots seq before and after reading its local copy, retrying on the newest slot and incrementing an atomic overrun_count metric if lapped,
   because real-time guidance requires the freshest state rather than stale queued backlog.
4. **"How did you eliminate L1/L2 cache-line bouncing (false sharing) across ARM64 cores at 1,000 Hz?"** ARM64 Cortex cores operate on 64-byte cache lines. If
   two high-rate producers' atomic sequence words or a producer write counter and subscriber diagnostic counter sit inside the same 64-byte line, core
   interconnects thrash on cache-coherency invalidations. You aligned topic control headers and atomic sequence counters to 64-byte cache-line boundaries
   (alignas(64)) and separated static endpoint metadata from write-hot publication indices.
5. **"QEMU on an x86 Linux host cannot reproduce ARM64 bus timing or real DMA cache-coherency bugs. What did QEMU actually prove, and what still broke on
   physical hardware?"** Be blunt about QEMU's limits: QEMU + your Linux HAL/OSAL solved functional logic verification, RTOS task/signal orchestration, IPC
   schema integration, and deterministic replay of simulated or captured flight telemetry on every developer's workstation without bottlenecking on scarce
   hardware benches. What QEMU *cannot* catch are physical PCIe link training/timing faults, non-coherent DMA cache-flush omissions, and cycle-accurate
   worst-case execution time (WCET) overruns; catching those required automated hardware-on-loop testing (ADVT), generated ARM64 assembly inspection, and your
   low-overhead Ethernet event-ID logger running on target cards.
6. **"Did your HAL/OSAL introduce virtual-function (vtable) overhead inside 1,000 Hz inner loops?"** Separate initialization/control-rate abstractions from
   1,000 Hz data/register loops. Task creation, startup endpoint registration, and socket setup ran at initialization where clean interface boundaries cost
   nothing, whereas hot-path hardware and compute interfaces bound target implementations at compile/link time via CMake target libraries, inline/constexpr
   wrappers, and templates so target builds emitted direct load/store and NEON instructions with zero indirect branch penalty.
7. **"Walk me through your CastXML/LLVM codegen pipeline. How did you guarantee C++ struct padding, bit-packing, and endianness matched legacy Ada records and
   telemetry DDFs byte-for-byte?"** Regex or hand-written C++ header parsers always break on implicit compiler padding, typedef chains, and target ABI rules,
   especially across legacy big-endian PowerPC, little-endian ARM64, and x86 analysis servers. Because CastXML runs the real Clang/LLVM frontend using the exact
   target compiler flags and ABI layout rules, its XML AST output exposes exact compiler-computed field byte offsets, bit-widths, alignments, and struct sizes.
   Your Python generator consumed those exact bit offsets to emit explicit Ada record representation clauses (at Byte range Bit_Low .. Bit_High) and
   bit-packed/multiplexed telemetry DDFs, guarded by static_assert(sizeof(...)) checks in CI, shrinking release integration from weeks of manual transcription
   bugs to under an hour.
8. **"Why did a dedicated hardware encryption ASIC lose to software OpenSSL on your 1,000 Hz link, and how did you convince security leadership to approve
   software crypto?"** Hardware crypto offload engines optimize bulk throughput on large DMA buffers, where call setup latency is amortized. On small messages
   transmitted at 700 to 1,000 Hz, the vendor-supplied ASIC API performed dynamic memory allocations per key rotation on top of bus/driver setup overhead,
   blowing past sub-millisecond frame budgets. You designed a hardware-on-loop benchmark sweeping payload sizes across a **geometric progression** comparing the
   vendor ASIC against software OpenSSL, pinpointing the exact packet-size crossover curve where hardware offload failed real-time deadlines. Presenting hard
   empirical telemetry early gave security and program management the evidence needed to adopt OpenSSL within system anti-tamper boundaries instead of hitting a
   late integration failure.
9. **"How did you guarantee your Ethernet diagnostic logger could never stall real-time flight threads if the external log server dropped off the network?"**
   Enforce two strict decoupling invariants: first, zero string formatting (printf/snprintf) on target; real-time threads wrote compact binary event structs
   (timestamp, unique_event_id, fixed numeric arguments) into a pre-allocated lock-free ring buffer in nanoseconds. Second, a lower-priority background thread
   drained binary chunks over non-blocking Ethernet sockets to an off-device log server that performed all string formatting; if the link saturated or
   disconnected, the ring buffer dropped diagnostic events and incremented a drop counter rather than ever blocking real-time producers. (Note how this mirrors
   ARM CoreSight STM/ETR trace designs on Tensor SoC where trace backpressure must drop trace packets rather than stalling AXI functional buses in production.)
10. **"You reduced the Kalman navigation update from 6 IMU interrupt frames down to 1 frame. Why was a 6-frame split harmful, and what exact optimizations gave
    a 6x speedup?"** Previously, the matrix math was too slow to fit inside a single high-rate IMU interrupt window, so legacy software manually sliced one
    Kalman update across 6 consecutive IMU frames, introducing measurement staleness and fragile multi-frame state machines. You moved the Kalman update into an
    asynchronous background task communicating via **shared-memory double buffering**, precomputed shared invariant terms, and hyper-optimized the C++ linear
    algebra routines via cache-hierarchy tiling, ARM NEON SIMD intrinsics, loop unrolling, optimal register blocking, and assembly inspection so the entire
    update finished inside 1 IMU frame.
11. **"In your 2,000-node SLURM orchestrator (Project B), why use Redis to lock a shared master statistics file instead of writing 100,000 separate per-job
    files and running a single reduce job at the end?"** Existing downstream grading pipelines and live engineering monitors expected an incrementally updated
    per-batch master statistics summary file during long multi-hour campaigns, and native POSIX file locks (flock/fcntl) across shared HPC network filesystems
    hung or corrupted under 2,000-node completion bursts. Introducing an in-memory Redis lock service (SET lock_key client_token NX PX ttl_ms) serialized those
    tiny scalar summary appends in sub-millisecond latency without breaking legacy consumers, while keeping heavy time-series outputs isolated in per-run files.
12. **"Basic Redis TTL locks without storage-enforced fencing tokens can still corrupt a shared file if a Python process pauses longer than its TTL mid-write.
    How did you bound that risk?"** Demonstrate Staff-level distributed-systems honesty here rather than overclaiming SETNX is linearizable! Explain that you
    minimized the vulnerability window by computing all summary scalars (Pk, Pg, Acq %, Acq time, false acquisitions) locally first so lock critical sections
    only performed a single buffered append, validated token ownership via atomic check-and-delete on unlock, and verified output integrity in the batch report
    generator. Then state proactively that because POSIX shared files cannot reject stale fencing tokens natively, in any greenfield cloud system today you
    would eliminate shared-file locks altogether in favor of idempotent (batch_id, job_id) upserts into a transactional store like YDB or ClickHouse.
13. **"How did your pipeline cut telemetry triage from hours to minutes when 100,000 jobs generated 30 to 1,000 Hz time-series streams (1M+ data points per
    run)?"** By enforcing a strict **two-tier signal hierarchy**. Every job emitted two distinct artifacts: a compact scalar summary record (acquisition
    percentage/time, miss/hit graders, state counters) and a detailed multi-rate (30 to 1,000 Hz) binary time-series file. The automated batch pipeline
    immediately aggregated Tier 1 scalars across all runs and diffed statistical distributions against known-good historical baselines to pinpoint exact
    regression seeds in minutes, so engineers only opened heavy Tier 2 time-series traces on the handful of anomalous runs.
14. **"How did you migrate ~60 defense engineers off Rational Synergy and Makefiles onto Git, CMake, C++20, and Clang sanitizers without halting program delivery?"**
    By automating incremental CI guardrails rather than mandating a disruptive feature freeze. As Build Manager and Software Infrastructure Lead, you stood up
    Git/Azure DevOps and CMake alongside legacy C++11 modules, authored the organization's C++20 and Python 3 safety guidelines, and enforced clang-format,
    clang-tidy, Coverity, Google Test coverage, Google Benchmark latency gates, and dynamic sanitizers (ASan, LSan, MSan, UBSan) through Git hooks and automated
    CI pipelines so defects were blocked automatically before merge.
15. **"Looking back from 2026, what would you design completely differently in Project A and Project B today?"** Deliver a sharp three-part architectural
    critique showing modern cloud-native judgment. First, in Project A, you would retire the custom Python + CastXML Clang AST parser in favor of
    **FlatBuffers** or **Protobuf** schema contracts; FlatBuffers gives zero-copy, cache-aligned binary buffer access across C++, Rust, Go, and Python with
    built-in schema evolution and zero custom compiler-AST maintenance. Second, for host-local high-rate IPC and telemetry daemons, you would write the
    memory-critical ring buffers in **Rust** (using compile-time ownership and Send/Sync bounds to prevent data races structurally) backed by Linux
    **eBPF ring buffers** (BPF_MAP_TYPE_RINGBUF) and io_uring rather than hand-rolled C++ RTOS shared memory. Third, in Project B, you would eliminate shared
    master summary files and Redis distributed locks completely. Workers would publish idempotent completion events keyed by (batch_id, run_id, attempt_id) over
    gRPC/Kafka into **YDB** for transactional job orchestration state and **ClickHouse** for columnar storage of both scalar graders and compressed 1,000 Hz
    time-series points, enabling sub-second SQL percentile and baseline-regression queries across billions of samples without lock contention.

### Interviewer Follow-Up Traps

1. **Anchoring a 90-Minute Deep Dive on NDA-Bound Silicon Specs:**
   *"Why is choosing a specification-heavy, NDA-restricted silicon project fatal in Nebius's 90-minute Technical Deep Dive?"* **Answer:** Nebius Principal
   Engineers spend 60+ minutes auditing exact data structures, deployment rollbacks, concurrency bugs, and production metrics you personally authored; declining
   code-level questions due to silicon NDAs fails the IC ownership signal. Lead with full-source bare-metal ARM64 or 2,000-node Linux cluster production systems
   and cite silicon DTAR work strictly as a 3-minute architectural analogy.
2. **Overclaiming Linearizability on Plain Redis TTL Locks:**
   *"Does `SET lock_key token NX PX ttl` guarantee zero file corruption if a Python worker stalls in GC or I/O longer than `ttl`?"* **Answer:** No—without
   storage-enforced monotonic fencing tokens, a paused worker waking after TTL expiry can still append stale bytes. Acknowledge how critical-section
   minimization + atomic Lua token check-and-delete bounded legacy risk, and state proactively that greenfield designs replace shared-file locks with idempotent
   `(batch_id, run_id, attempt_id)` upserts into YDB and ClickHouse.

## Chapter 3: Dual-Role 60-Minute System Design Blueprints

Structure both 60-minute Nebius System Design interviews with crisp time discipline: Minutes 0 to 8 on functional/non-functional requirements and
back-of-the-envelope scale math; Minutes 8 to 20 on regional cell topology and control-plane/data-plane separation; Minutes 20 to 42 on gRPC API contracts, data
models, and state stores; and Minutes 42 to 60 on blast-radius circuit breakers and concrete hardware/fabric recovery workflows.

### Design Problem A (AI Infra): Bare-Metal Provisioning, Burn-In Validation, and Automated Repair Control Plane for 50,000 GPUs across 6 Global Regions

#### 1. Requirements and Back-of-the-Envelope Scale Math

Open by noting that a realistic 2026 Nebius 50,000-GPU fleet across 6 regions (~8,333 GPUs per region, such as Mäntsälä, Vineland, Kansas City, Paris, Iceland,
and the UK) is **heterogeneous across CPU architectures (amd64 vs arm64) and fault domains (8-GPU node vs 72-GPU NVLink rack)**. Lay out the sizing arithmetic
in a clean table on the whiteboard so every downstream storage, network, and concurrency choice is justified quantitatively.

| Sizing Dimension | Explicit Calculation (50,000 GPUs / 6 Regions) | Resulting System Design Target |
| :---- | :---- | :---- |
| **Compute Hosts & BMC Endpoints** | Model 32,000 GPUs on amd64 8-GPU HGX B200/B300 nodes (4,000 hosts) + 18,000 GPUs on arm64 72-GPU GB200/GB300 NVL72 racks (250 racks = 4,500 four-GPU Grace compute trays + 2,250 NVOS/NMX switch trays + ~250 rack CDU/power BMCs). | **8,500 bare-metal Linux hosts** (~1,417/region) and **11,000 Redfish BMC endpoints** (~1,833/region). |
| **Fleet Fault & Auto-Repair Rate** | Using a conservative 30,000 GPU-hour MTBF baseline (within SemiAnalysis's ~26,446 to 50,677 GPU-hr range): 50,000 / 30,000 = 1.67 faults/hr. ClusterMAX 3.0 tests expect unhealthy node detection in **<=2 minutes**. | **~40 automated remediation workflows/day globally** (~6.7/day per region); sub-2-minute detection SLA. |
| **Health Telemetry & State Ingress** | 8,500 host agents streaming 4 KiB Protobuf frames at 1 Hz (DCGM ECC/XID/SXID, temps, PCIe AER, nvidia-imex, IB link state) + 11,000 BMCs streaming/polled via Redfish every 10s (2 KiB). | **9,600 msg/s globally** (~1,600 msg/s per region) = **35.35 MiB/s** (~5.89 MiB/s per region); **2.91 TiB/day raw**, or **14.56 TiB** for 30-day retention at 6x ZSTD compression. |
| **Burst OS/Driver Image Provisioning** | Re-imaging a 256-host Scalable Unit simultaneously with a 15 GiB immutable SquashFS/OCI host image (kernel + GPU/OFED drivers + KubeVirt) inside a 180s transfer window: `(256 * 15 GiB * 8) / 180s`. | **170.7 Gbps burst read**; rules out a single regional HTTP server and mandates **rack/AZ NVMe caching proxies or P2P OCI chunk distribution**. |

```text
+---------------------------------------------------------------------------------------------------+
| Regional Autonomous Bare-Metal Control Plane (1 of 6 Regions; ~1,417 Hosts & ~1,833 BMCs/Region)  |
|                                                                                                   |
|  [Discovery, Attestation & Boot]   [Level-Triggered Lifecycle Reconciler]   [Multi-Stage Burn-In] |
|  (DHCP Opt 82/18/37 + LLDP +       (FirmwareAlign -> BootRamdisk ->         (gpu_burn, PSU pulse, |
|   UEFI HTTP iPXE + TPM/SPDM Quote)  BurnInValidate -> AutoRemediate)         DCGM -4, nccl-tests) |
|                 |                                   |                                 |           |
|                 +-----------------------------------+---------------------------------+           |
|                                                     v                                             |
|       +---------------------------------------------+-------------------------------------+       |
|       | Regional YDB (CAS expected_version_id + Monotonic lease_epoch + 2%/15m Breaker)   |       |
|       | Regional Vector -> ClickHouse (1 Hz HostHealthReport + 10s Redfish = 5.89 MiB/s)  |       |
|       +----------------------+---------------------------------------------+--------------+       |
|                              | Strict L1/L3 Air-Gap                        | mTLS gRPC Stream     |
|                              v                                             v                      |
|       [Isolated OOB Management VRF]                         [In-Band Provisioning & Host Control] |
|       (Rack Redfish Proxy -> Host BMCs, NMX, CDUs)          (POD NVMe OCI Cache + FAIL_STATIC Agt)|
+---------------------------------------------------------------------------------------------------+
```

#### 2. Regional Cell Architecture and API Contracts

Architect **6 autonomous Regional Control Planes** with zero synchronous cross-region dependencies, topped by an asynchronous Global Inventory & Image Promotion
layer. Inside each region, enforce strict L1/L3 isolation between the **Out-of-Band (OOB) Management Network** (reaching host BMCs, NVSwitch NMX controllers,
and liquid-cooling CDUs; physically or logically unreachable from tenant VMs) and the **In-Band Host Control & Provisioning VLAN**. Build the regional
services in Python (matching the AI Infra JD) over mTLS gRPC: The **Discovery, Attestation & Boot Service** processes DHCPv4/DHCPv6 Option 82 switch-port
relays and LLDP neighbor records to verify physical rack and InfiniBand rail cabling against expected manifests, serves architecture-matched (amd64 vs arm64)
UEFI HTTP Boot / iPXE scripts, and enforces TPM 2.0 / Redfish SPDM firmware attestation plus mandatory GPU HBM/NVMe scrubbing before reallocation. The
**Lifecycle Reconciler** runs level-triggered state-machine workers executing idempotent step workflows (FirmwareAlign, BootRamdisk, BurnInValidate,
AutoRemediate). Finally, the **Multi-Stage Burn-In Runner** automates Nebius's documented acceptance gates: thermal gpu_burn stress, PSU impulse load testing, 8
to 12 hour DCGM -4 runs (with the EUD plugin) for new/remediated racks, SuperBench kernels, nccl-tests across InfiniBand and NVLink/IMEX, HPL (LINPACK), and a
synthetic JAX/PyTorch LLM training check while monitoring dmesg and IB/Ethernet link flaps.

```protobuf
syntax = "proto3";
package nebius.gpuinfra.v1;

enum CpuArch { CPU_ARCH_UNSPECIFIED = 0; CPU_ARCH_AMD64 = 1; CPU_ARCH_ARM64 = 2; }

enum LifecycleState {
  STATE_UNSPECIFIED = 0;
  STATE_DISCOVERED = 1;
  STATE_PROVISIONING_IPXE = 2;
  STATE_FIRMWARE_ALIGNING = 3;
  STATE_BURNIN_RUNNING = 4;
  STATE_READY_POOL = 5;
  STATE_ALLOCATED_ACTIVE = 6;
  STATE_CORDONED_DRAINING = 7;
  STATE_AUTO_REMEDIATING = 8;
  STATE_RMA_QUARANTINED = 9;
}

service BareMetalLifecycleService {
  // Invoked by initramfs agent with TPM quote and LLDP switch-port identity
  rpc AttestAndFetchBootSpec (BootSpecRequest) returns (BootSpecResponse);
  // Bidirectional stream: 1 Hz passive health up, drain/check directives down
  rpc StreamHostHealth (stream HostHealthReport) returns (stream HostDirective);
  // Optimistic-concurrency state transition with monotonic lease fencing
  rpc TransitionNodeState (StateTransitionRequest) returns (StateTransitionResponse);
}

message BootSpecRequest {
  string hardware_serial = 1;
  CpuArch cpu_arch = 2;               // Selects amd64 HGX vs arm64 Grace/Vera image
  string tor_switch_id = 3;           // Verified via LLDP against rack/rail manifest
  string tor_port_id = 4;
  bytes tpm_attestation_quote = 5;
}

message BootSpecResponse {
  string node_id = 1;
  string nvme_cache_oci_image_uri = 2;
  string kernel_cmdline = 3;          // IOMMUFD/VFIO bindings, hugepages, isolated cores
  string expected_bios_bmc_bundle = 4;
}

message HostHealthReport {
  string node_id = 1;
  string nvl_domain_id = 2;           // Populated for GB200/GB300/Rubin NVL72 racks
  int64 timestamp_unix_ms = 3;
  uint64 lease_epoch = 4;
  repeated uint32 xid_sxid_codes = 5; // GPU XIDs and NVSwitch SXIDs
  uint32 uncorrectable_ecc_count = 6;
  uint32 pcie_aer_fatal_count = 7;
  bool imex_channel_healthy = 8;
  repeated uint32 ib_link_down_ports = 9;
}

message HostDirective {
  string directive_id = 1;
  enum Action { NOOP = 0; RUN_QUICK_CHECK = 1; SIGNAL_EMERGENCY_CHECKPOINT = 2; CORDON_HOST = 3; }
  Action action = 2;
}

message StateTransitionRequest {
  string node_id = 1;
  LifecycleState expected_current_state = 2;
  LifecycleState desired_state = 3;
  uint64 expected_version_id = 4;     // Optimistic concurrency CAS guard
  string fault_signature = 5;
}

message StateTransitionResponse {
  bool committed = 1;
  uint64 new_version_id = 2;
}

```

#### 3. Data Model and State Store Choices

The AI Infra job description explicitly asks you to *"Design NoSQL data stores for system state and orchestration"*, while Nebius's production infrastructure
runs **YDB** and **ClickHouse**. Bridge both cleanly by separating transactional lifecycle state from high-volume time-series telemetry. Model node_lifecycle
and remediation_leases using a partitioned document/wide-column key pattern (region_id, rack_id, node_id) so single-node updates never create hot-partition
contention across the fleet. Every state mutation executes a conditional Compare-And-Swap (expected_version_id) and acquires a time-bounded
**monotonic fencing token** (lease_epoch) before any worker is permitted to issue a Redfish BMC power action, preventing split-brain workers from
double-rebooting an active host. Point out that while DynamoDB/Cassandra-style partitioned NoSQL stores satisfy horizontal scale, Nebius's in-house **YDB**
provides distributed ACID tablet transactions alongside document/key-value access, eliminating eventual-consistency anomalies during hot-spare allocation.
Meanwhile, route the 35.35 MiB/s stream of 1 Hz HostHealthReport payloads and Redfish sensor logs through regional Vector/Kafka buffers into **ClickHouse**
ordered by (region_id, fault_class, node_id, timestamp) for instant fleet-wide root-cause analytics.

#### 4. Control-Plane vs. Data-Plane Blast-Radius Isolation

Enforce three non-negotiable isolation mechanisms so that a control-plane bug, network partition, or database outage never interrupts running tenant training
jobs:

1. **Zero Control-Plane Involvement in the Execution Datapath:** Once a KubeVirt guest VM starts with direct PCIe VFIO device bindings (/dev/vfio/devices/vfioN)
   to physical GPUs and InfiniBand HCAs, all NVLink, nvidia-imex, GPUDirect RDMA, and virtio-fs I/O bypass the provisioning control plane completely.
2. **Fail-Static Autonomous Host Daemons:** If the on-node health agent loses gRPC heartbeats to its regional controller, it enters FAIL_STATIC mode, writing
   diagnostic events to a bounded local NVMe ring buffer and refusing any local reboot, VFIO unbind, or workload eviction until controller quorum recovers.
3. **Regional Remediation Circuit Breakers:** Enforce a hard token-bucket ceiling in the regional state store preventing automated remediation from cordoning or
   power-cycling more than **2% of a region's active hosts (or more than 1 rack per POD) within any 15-minute window**. If a buggy driver update or
   false-positive check triggers mass alerts, the 29th remediation request in a 1,417-host region trips the circuit breaker into HUMAN_APPROVAL_REQUIRED and
   pages SREs instead of taking down customer clusters.

#### 5. Failure Recovery Paths: 8-GPU HGX Nodes vs. 72-GPU NVL72 Racks

Demonstrate deep architectural awareness of SemiAnalysis's ClusterMAX 3.0 findings by walking through distinct recovery paths for Nebius's two hardware
topologies:

1. **Standard 8-GPU amd64 HGX Node Fault (e.g., XID 79 GPU Fallen Off Bus or Uncorrectable HBM ECC):** The host passive check (<=10s cadence) flags the
   kernel/DCGM error well inside the 2-minute detection SLA and atomically flips the node to CORDONED_DRAINING so Kubernetes/Soperator stops scheduling new
   pods. The controller dispatches an **emergency checkpointing signal** to the training framework to flush weights to 2 GiB/s S3/shared storage, allocates a
   pre-validated READY_POOL hot-spare node (ready in 2 to 3 minutes via virtio-fs root caching), and resumes the job. Concurrently, the isolated host runs
   stepped self-healing: first attempting an in-band GPU/PCIe Secondary Bus Reset; if PCIe enumeration remains wedged, issuing an out-of-band Redfish BMC cold
   power cycle (ForceOff followed by On), booting via HTTP iPXE into an isolated diagnostic image, passing a targeted DCGM -4 + nccl-tests gate before
   re-entering READY_POOL, or transitioning to RMA_QUARANTINED with a slot-specific hardware ticket.
2. **Rack-Scale arm64 GB200 / GB300 NVL72 Fault (e.g., Compute Tray Crash, nvidia-imex Desync, or NVSwitch SXID):** Because all 18 four-GPU ARM64 compute trays
   in an NVL72 rack share one 72-GPU NVLink fabric across 9 liquid-cooled NVSwitch trays managed by NMX, operators cannot blindly power-cycle shared switch
   trays or swap a single tray without coordinating rack-wide ComputeDomain and nvidia-imex channel state. When a single 4-GPU compute tray faults, the
   controller isolates that tray, shifts sub-rack workloads (such as a 64-GPU training slice running on a 72-GPU rack, matching Nebius's 64-GPU MLPerf
   configurations) onto the 2 healthy spare trays in the rack if available or checkpoints and migrates a full-rack job, remediates the faulted tray via Redfish
   BMC, verifies exact nvidia-imex --version and NMX partition alignment across all surviving trays, and runs a rack-domain NVLink bandwidth verification step
   before restoring full 72-GPU capacity.

### Design Problem B (Networks): Safe Multi-Site Network Configuration Rollout, Drift Detection, and Streaming Telemetry Anomaly Auto-Mitigation Platform for an AI GPU Fabric

#### 1. Requirements and Back-of-the-Envelope Scale Math

Ground your network platform design in Nebius's **dual-fabric architecture** across 6 sites (~8,333 GPUs per site): a lossless **Backend East-West GPU Fabric**
(3-tier rail-optimized InfiniBand and Spectrum-X/SONiC RoCEv2) paired with an **SRv6 uSID + VPP Gateway Frontend & WAN**. Present the fabric and streaming
telemetry arithmetic upfront so your choice of Go collectors, Vector pipelines, and ClickHouse storage follows naturally from the numbers.

| Fabric Dimension | Explicit Calculation (50,000 GPUs / 6 Sites) | Resulting System Design Target |
| :---- | :---- | :---- |
| **Switch & Gateway Inventory** | 50,000 1:1 non-blocking 400G/800G GPU backend ports across 64-port radix switches (32 down, 32 up) in Nebius's 3-tier Clos: 1,562 Scalable Unit Leaf + 1,562 POD Core/Spine + 781 Fabric Root = 3,905 backend switches, plus ~450 Frontend/Storage switches and VPP SRv6 gateway hosts. | **~4,355 managed network devices globally** (~725 devices/site) and **~250,000 high-speed switch ports**. |
| **Fast-Loop Telemetry Cadence** | 100 ms (10 Hz) switch-batched streaming via gNMI (ON_CHANGE link/BGP state + 100 ms SAMPLE PFC pause frames, ECN marks, symbol/CRC errors) and NVIDIA UFM Telemetry: 4,355 switches * 10 msg/s at ~6 KiB per 64-port batch. | **43,550 batched msgs/s** (~2.5M port samples/s) = **255.2 MiB/s globally** (~42.5 MiB/s per site). |
| **Hot Telemetry Retention** | 255.2 MiB/s * 86,400 s/day raw counter stream, compressed ~8x using Gorilla/Delta + ZSTD columnar encoding on monotonic port counters in ClickHouse, plus 5s optical DOM Rx/Tx dBm polling (<1 MiB/s). | **21.03 TiB/day raw**, or **36.80 TiB globally** for 14-day full-resolution incident replay. |
| **Tail-Latency & Drain SLA** | Adding 1 ms of tail latency or packet-loss retransmission to a synchronized AllReduce across 10,000 GPUs degrades training throughput by 5% to 15%. | **<2 second automated anomaly isolation** on single-link faults; **0% unvalidated multi-rail config pushes**. |

```text
+---------------------------------------------------------------------------------------------------+
| Site-Local Dual-Fabric Network Automation Plane (1 of 6 Sites; ~725 Switches & ~42.5 MiB/s)       |
|                                                                                                   |
|  SLOW DECLARATIVE CONFIG LOOP:                                                                    |
|  [Git + NetBox/YDB SoT] -> [ygot / OpenConfig / VPP / UFM Compiler] -> [Batfish + Containerlab]   |
|       -> [Progressive Canary Rollout (Go): Single Leaf -> SU Rail 0 -> Single POD -> Full Site]   |
|       -> [OOB gNMI Set + 60s Local Dead-Man Rollback Timer + YDB Rollout Audit Log]               |
|                                                                                                   |
|  FAST STREAMING TELEMETRY & AUTO-MITIGATION LOOP (<2s Drain SLA):                                 |
|  [100ms gNMI ON_CHANGE/SAMPLE + UFM + 5s DOM] -> [Vector + Stateless Go Topology Stream Joiner]   |
|       -> [ClickHouse Gorilla/ZSTD (1s/30s Slope Views)]                                           |
|       -> [Drift & Auto-Mitigation Executor (Go): Checks YDB breakglass_leases & POD 5% Floor      |
|           -> RoCE/SRv6: SONiC pfcwd + BGP GSHUT | InfiniBand: UFM LFT Port Isolate + Soperator]   |
+---------------------------------------------------------------------------------------------------+
```

#### 2. Go and Python Service Architecture and API Contracts

Align directly with the Networks job description by designing **Go and Python microservices** that sit between physical switches/VPP traffic processors and the
Nebius GPU cloud platform. Separate the architecture into a deliberate **Slow Declarative Config Loop** and a real-time **Fast Telemetry & Mitigation Loop** per
site: In the Slow Loop, the **Source-of-Truth (SoT) & Intent Compiler Service** (Python/Go) combines physical topology, port, VLAN, IPv6, and rail assignments
stored in NetBox/YDB with versioned Git policy definitions to generate vendor-neutral OpenConfig YANG payloads (for SONiC/FRR RoCE switches), VPP binary API /
SRv6 uSID routing programs (for frontend cloud gateways), and NVIDIA UFM / Subnet Manager rail policies, producing human-reviewable structural diffs. Before
any change touches production metal, a **Pre-Flight Digital Twin Gate** spins up a virtualized **Containerlab** + **Batfish** topology check in CI to validate
BGP/EVPN/SRv6 convergence, QoS/PFC buffer profiles, and ECMP symmetry. The **Progressive Canary Rollout Service** (Go) then advances updates through strict
fault-domain rings: Ring 1 (a single canary Leaf switch), Ring 2 (**Rail 0 only** within one Scalable Unit, ensuring 8-rail GPU servers retain 7 untouched rails
if a change misbehaves!), Ring 3 (one POD), and Ring 4 (one full site, never mutating two sites simultaneously). In the Fast Loop, site-local **Vector**
collectors (matching Nebius's documented production telemetry stack) and stateless Go stream evaluators ingest the 42.5 MiB/s per-site stream of gNMI and UFM
counters, joining switch port metrics in memory with SoT topology tags (pod_id, su_id, rail_id, gpu_node_id, slurm_job_id) before writing to **ClickHouse** and
signaling the **Drift & Auto-Mitigation Executor** (Go).

```protobuf
syntax = "proto3";
package nebius.netfabric.v1;

enum FabricDomain { DOMAIN_UNSPECIFIED = 0; DOMAIN_IB_BACKEND = 1; DOMAIN_ROCE_BACKEND = 2; DOMAIN_SRV6_VPP_FRONTEND = 3; }
enum CanaryRing { RING_DRYRUN_SIM = 0; RING_SINGLE_LEAF = 1; RING_SINGLE_SU_RAIL = 2; RING_SINGLE_POD = 3; RING_FULL_SITE = 4; }

service NetworkLifecycleService {
  rpc CompileAndDiffIntent (CompileIntentRequest) returns (CompileIntentResponse);
  rpc ExecuteStagedRollout (RolloutRequest) returns (RolloutStatus);
  rpc ReconcileDrift (DriftQuery) returns (DriftReport);
  rpc ProposeAutoMitigation (MitigationProposal) returns (MitigationResult);
}

message CompileIntentRequest {
  string git_commit_sha = 1;
  string site_id = 2;
  FabricDomain domain = 3;
}

message CompileIntentResponse {
  string intent_bundle_id = 1;
  string structured_diff_summary = 2;
  bool containerlab_preflight_passed = 3;
  repeated string impacted_devices = 4;
}

message RolloutRequest {
  string intent_bundle_id = 1;
  string site_id = 2;
  CanaryRing target_ring = 3;
  int32 bake_duration_seconds = 4;     // Must hold zero drop/flap regression during bake
  bool transactional_auto_rollback = 5;
}

message RolloutStatus {
  string rollout_id = 1;
  CanaryRing active_ring = 2;
  bool rollback_triggered = 3;
  string abort_reason = 4;
}

message DriftQuery { string site_id = 1; FabricDomain domain = 2; }

message DriftReport {
  message DeviceDrift {
    string device_id = 1;
    string path = 2;
    string intended_val = 3;
    string actual_val = 4;
    bool breakglass_lease_active = 5;  // Prevents clobbering active SRE incident work
  }
  repeated DeviceDrift drifts = 1;
}

message MitigationProposal {
  string site_id = 1;
  string device_id = 2;
  string interface_id = 3;
  uint32 rail_id = 4;
  enum Anomaly { ANOMALY_NONE = 0; ANOMALY_OPTICAL_RX_DROP = 1; ANOMALY_FEC_UNCORRECTABLE = 2; ANOMALY_PFC_STORM = 3; ANOMALY_LINK_FLAP = 4; }
  Anomaly anomaly = 5;
}

message MitigationResult {
  bool executed = 1;
  bool blocked_by_circuit_breaker = 2; // True if POD/Rail capacity floor would be breached
  string action_taken = 3;             // e.g., "UFM_ISOLATE_PORT", "BGP_GSHUT_COST_OUT"
}
```

#### 3. Data Model and State Store Choices

Keep transactional intent and safety guardrails in **YDB** while placing high-cardinality streaming metrics in **ClickHouse**. In regional **YDB**, maintain
four core tables: compiled_device_intent keyed by (site_id, device_id, generation_id) storing exact OpenConfig/VPP/UFM JSON payloads and SHA-256 digests;
rollout_audit_log recording every diff, approver, canary bake result, and rollback event; breakglass_leases tracking time-bounded SRE maintenance locks per
switch; and pod_capacity_budget keyed by (site_id, pod_id, rail_id) enforcing atomic ACID check-and-decrement invariants on active uplinks so concurrent
auto-mitigation workers can never drain a POD below its minimum bisection bandwidth floor. In **ClickHouse**, ingest the 255.2 MiB/s stream of port counters,
PFC/ECN watermarks, and 5-second optical DOM laser power curves using Gorilla/ZSTD compression, backed by materialized views computing 1-second and 30-second
error slopes for real-time canary rollback gates and post-incident triage.

#### 4. Control-Plane vs. Data-Plane Blast-Radius Isolation

Protect running GPU training and inference jobs from network automation failures using three strict architectural boundaries:

1. **Autonomous Hardware and Dataplane Forwarding:** Switch forwarding ASICs, SONiC/FRR FIB tables, VPP SRv6 worker threads, and InfiniBand Subnet Manager
   Linear Forwarding Tables (LFTs) forward packets entirely locally. A total outage of the Go rollout controller, Vector collectors, or YDB freezes Day-N config
   mutations without dropping a single in-flight RDMA or SRv6 packet.
2. **Out-of-Band Transactional Commit-Confirm:** Push switch updates over the dedicated OOB management network using transactional gNMI Set operations paired
   with a **device-local dead-man rollback timer** (60 seconds). If a bad ACL, BGP filter, or VPP SRv6 locator cuts management reachability or spikes canary
   drop/PFC counters during the bake window, either the controller triggers immediate rollback or the switch self-reverts locally when the confirmation
   heartbeat times out.
3. **POD and Rail Drain Circuit Breakers:** To prevent a buggy transceiver firmware metric or widespread power dip from tricking auto-mitigation into shutting
   down half the fabric, require every ProposeAutoMitigation call to pass a YDB transaction asserting that
   **at most 1 link per Leaf-to-Spine rail group and at most 5% of POD bisection capacity** may be auto-drained; any anomaly exceeding that blast radius
   automatically switches to ALERT_ONLY and pages NetEng/SRE.

#### 5. Drift Detection and Streaming Telemetry Auto-Mitigation Paths

Walk through how the platform handles manual emergency edits and sub-second link degradations safely in production. For **drift detection**, continuously
compare live device state (gNMI Subscribe/Get, VPP binary state dumps, and UFM rail assignments) against compiled_device_intent in YDB. Crucially, never
deploy a blind reconciliation loop that immediately overwrites an on-call network engineer debugging a live 3 AM incident! When drift appears on a switch with
an active breakglass_lease, the system suppresses auto-overwrite, logs the exact diff to the audit trail, and opens a morning Git reconciliation ticket when the
lease expires; when drift occurs *without* a lease (such as a forgotten manual CLI tweak or partial boot state), it flags high-priority drift immediately and
either stages a one-click verified revert or auto-reconciles safe idempotent leaves (NTP, syslog, telemetry collectors). For
**streaming anomaly auto-mitigation**, execute protocol-appropriate graceful isolation across Nebius's two fabrics before hard link failure drops collective
jobs. On **RoCEv2 and SRv6/VPP Ethernet links**, when 100 ms streaming telemetry catches rapidly rising uncorrectable FEC codewords, optical Rx power dropping
toward receiver sensitivity cliffs, or sustained PFC pause storms, switch-local hardware **PFC Watchdogs** prevent buffer-lock propagation in milliseconds while
the regional Go mitigation service issues a gNMI update applying **BGP Graceful Shutdown (GSHUT / max-metric cost-out)** or adjusting VPP SRv6 uSID weights so
ECMP/adaptive routing drains active flows onto parallel links cleanly before administratively disabling the port and dispatching a transceiver-swap ticket. On
**InfiniBand rails**, where routing is governed by the centralized Subnet Manager rather than BGP, the mitigation service invokes the **NVIDIA UFM API** to
isolate the unhealthy port from LFT routing tables (triggering Adaptive Routing / healthy-link re-routing of AllReduce traffic) and notifies the Nebius
Compute/Soperator control plane if a host-facing HCA port is degraded so the scheduler cordons the node after the current job or checkpoint completes.

### Interviewer Follow-Up Traps

1. **Buggy Health Check Triggering Fleet-Wide Mass Self-Reboot:** *"A buggy GPU driver update causes 40% of nodes in Vineland to log a synthetic Xid error
   simultaneously. How does your auto-remediation plane avoid taking down customer clusters?"* **Answer:** Enforce three blast-radius barriers: (a) zero
   control-plane involvement in active VFIO/RDMA guest datapaths, (b) `FAIL_STATIC` host agents when controller heartbeats drop, and (c) a hard regional YDB
   token-bucket circuit breaker capping automated cordons/power-cycles at **<=2% of regional hosts (or <=1 rack per POD) per 15 minutes**, flipping the 29th
   request in a 1,417-host region to `HUMAN_APPROVAL_REQUIRED`.
2. **Canary Switch Push Cutting Multi-Rail GPU Training Jobs:**
   *"Why must Ring 2 of a GPU fabric config rollout target `Rail 0` inside one Scalable Unit rather than updating all 8 leaf switches serving a rack?"*
   **Answer:** Updating only `Rail 0` ensures every 8-GPU server retains 7 untouched, healthy RDMA rails while baking; paired with an OOB `gNMI CommitRequest`
   60-second device-local dead-man rollback timer and a YDB `pod_capacity_budget` floor (<=1 link per Leaf-Spine rail group, <=5% POD bisection), a bad config
   reverts autonomously before stalling collective jobs.

## Chapter 4: Defense and Silicon-to-Cloud Terminology Translation and Vulnerability Matrix

### Defense, Embedded, and Google-Internal Terminology Translation Table

Nebius interviewers in Amsterdam and the US communicate in CNCF, Linux kernel, open-source networking, and NVIDIA cluster primitives. Never drop unexplained
Google-internal or defense acronyms (Borg, XManager, Bigstore, CNS, DTAR, CoreSight STM, CastXML DDF, VxWorks IPC) and force your interviewer to decode them.
Translate instantaneously using this exact table:

| Your Historical Term | Crisp Cloud-Native / Open-Source Equivalent | Nebius-Specific Context and Exact Interview Phrasing |
| :---- | :---- | :---- |
| **Borg** | **Kubernetes (K8s)** | *"Google's internal container cluster orchestrator, analogous to Nebius's underlying Kubernetes control planes managing KubeVirt VMs and platform services"*. |
| **XManager** | **Kubeflow / Argo Workflows / Managed Soperator** | *"Google's experiment and multi-node ML job launcher over Borg, playing the role that Kubeflow, Volcano, or Nebius Managed Soperator play for training jobs"*. |
| **Bigstore (GCS)** | **S3-Compatible Distributed Object Storage** | *"High-throughput object storage for datasets and model checkpoints, directly equivalent to Nebius S3 Object Storage backed by YDB"*. |
| **CNS (Colossus Name Service)** | **Distributed Cluster Filesystem (CephFS / Lustre)** | *"Google's distributed shared filesystem namespace, analogous to Nebius's YDB-backed virtio-fs shared filesystem or WEKA/VAST mounts"*. |
| **DTAR (Debug, Trace, Analytics, Recovery)** | **Hardware Observability & Auto-Remediation Plane** | *"End-to-end accelerator fault detection, low-level tracing, telemetry analytics, and automated reset/recovery: the silicon-level counterpart to Nebius's passive/active DCGM health checks and node auto-healing"*. |
| **CoreSight STM (System Trace Macrocell)** | **Hardware vPMU Counters & eBPF RingBuf** | *"Hardware-assisted trace macrocells streaming binary events via DMA to memory without stalling CPU/accelerator cores, analogous to KVM vPMU counters and zero-copy Linux eBPF ring buffers"*. |
| **CastXML DDF (Data Definition Files)** | **IDL Schema Codegen (Protobuf / FlatBuffers / YANG)** | *"Automated Clang-AST schema compiler generating cross-language binary wire serializers and eliminating struct drift, equivalent to protoc, FlatBuffers, or OpenConfig YANG codegen"*. |
| **VxWorks IPC (Shared-Memory Pub/Sub)** | **Lock-Free POSIX shm_open / vhost-user Ring** | *"Zero-copy, zero-heap-allocation shared-memory ring buffer using C++ acquire/release atomics at 1,000 Hz, matching vhost-user and virtio-fs shared-memory datapaths"*. |
| **Spanner & Blaze** | **YDB / CockroachDB & Bazel** | *"Spanner maps directly to YDB's distributed ACID SQL state store across regions, and Blaze is internal Bazel for reproducible polyglot CI builds"*. |

### Blunt Bar-Raiser Vulnerability Callouts and Counter-Narratives

During Nebius Hiring Committee debriefs, Bar-Raisers look specifically for day-one execution bottlenecks that could slow down a Staff or Senior external hire.
Anticipate blunt pushback on the four vulnerabilities below and disarm each one calmly and directly.

| Skeptical Interviewer Pushback | The Underlying Hiring Committee Fear | Your Blunt, High-Credibility Counter-Script |
| :---- | :---- | :---- |
| **. "Our Networks services are heavily written in Go, and you haven't shipped production Go yet."** | Fear that a C++/Python systems architect will write non-idiomatic C++/Java object hierarchies in Go, leak goroutines, or stall on basic tooling during hypergrowth. | "That is completely accurate: my production systems are in Python, modern C++20, and Rust, where I also taught Google's internal Comprehensive Rust course. Stepping from manual C++20 lock-free acquire/release atomics and Rust borrow-checking into Go is a reduction in language friction, not a climb up. The real operational traps in high-load Go services aren't syntax; they are goroutine leaks from missing context.Context cancellation, unbounded channel backpressure, typed-nil interface pitfalls, and GC tail-latency spikes under heavy telemetry allocation, which aligns directly with the C++ and GC memory profiling I just led at Google. I write boring, table-tested code and expect to ship idiomatic Go PRs in my first two weeks." |
| **. "Your hands-on sysadmin, VLAN, DHCP, and PXE boot work was back in 1995 to 2004. Cloud-scale bare-metal networking looks very different today."** | Worry that your bare-metal networking mental model stops at manual switch CLIs and legacy BIOS TFTP rather than API-driven Redfish, UEFI HTTP iPXE, SRv6, and gNMI. | "I never pitch 2004 sysadmin work as a substitute for modern Redfish, UEFI HTTP Boot, or gNMI automation. What nine years of Air Force and Honeywell network administration gave me is permanent intuition for Layer 1 to Layer 4 failure modes: VLAN trunk mismatches, DHCP relay drops, MTU blackholes, and dirty optics. I spent the twenty years after that building the software layers above and below those protocols: PCIe board bring-up, 2,000-node Linux cluster automation, and Borg/Spanner telemetry pipelines. When an automated iPXE boot or canary rollout fails silently, I don't stop at the JSON error; I inspect the packet flow and kernel log." |
| **. "You spent 14+ years at Raytheon and nearly 3 years at Google Silicon. At Nebius, we have flat structure and redesign systems within weeks. Won't our pace feel chaotic?"** | Fear of defense and big-tech inertia: needing slow architecture review boards and multi-quarter specs while GB300 and Vera Rubin clusters need working fixes *this week*. | "Look at the exact roles I gravitated toward inside both places: at Raytheon, management parachuted me in specifically when a critical ARM64 migration was failing schedule, where I cut non-essential scope immediately, built a CastXML generator to shrink multi-week integration cycles to under an hour, and moved ~60 engineers off legacy Rational Synergy onto Git, CMake, and automated sanitizer CI. Earlier at PeopleCube, I joined on a 90-day prove-yourself window. I am targeting Nebius specifically because I want to get away from big-tech spec cycles and ship end-to-end production code at hardware rollout speed." |
| **. "Can you solve live algorithmic/systems coding problems in a plain browser editor with zero AI assistance, and defend every detail of your Deep Dive without NDA walls?"** | Nebius strictly bans AI tools during interviews, runs live coding in an online editor, and rejects senior candidates who hand-wave code or hide behind confidentiality. | **Execution Protocol (Demonstrated Live):** Rehearse 45-minute timed Python (and Go) coding exercises in a plain browser editor with autocomplete disabled, focusing on Nebius's Backend Guide priorities: graph/tree traversals (fabric topology reachability), stacks/queues/cycle detection, sliding-window rate/anomaly trackers, async worker pools, and explicit Big-O complexity justification aloud. In the 90-minute Deep Dive, lead with **Raytheon Project A or Project B** so you never have to hide behind a Google Silicon NDA. |

### Interviewer Follow-Up Traps

1. **Ramping into Production Go Without Shipping C++/Java Anti-Patterns:**
   *"What are the top four runtime bugs experienced C++/Python engineers hit in high-throughput Go network services?"* **Answer:** (a) Leaked 2 KB goroutines
   from missing `context.Context` cancellation on gRPC/gNMI streams, (b) CPU cache-line contention on mutex-backed `chan T` (`runtime.hchan`) when sending
   individual structs instead of pooled `*[]Sample` slices, (c) typed-nil interface fat pointers (`var err *MyErr = nil; return err` evaluating `!= nil`), and
   (d) sub-slice `append` aliasing (`s[:n]` vs `s[:n:n]`) or 1 MiB frame pinning without `bytes.Clone`.

---

## Primary Technical References

- [https://www.ai.joaoqueiros.com/blog/nebius-cto-danila-shtan-engineering-skills-agents-hiring](https://www.ai.joaoqueiros.com/blog/nebius-cto-danila-shtan-engineering-skills-agents-hiring)
- GPU Preflight: check image GPU compatibility without a GPU,
  [https://nebius.com/blog/posts/gpu-preflight-container-image-compatibility](https://nebius.com/blog/posts/gpu-preflight-container-image-compatibility)
- MLPerf® Training v6.1: Nebius ranks 1st on NVIDIA Vera Rubin at,
  [https://nebius.com/blog/posts/mlperf-training-v6-1-results](https://nebius.com/blog/posts/mlperf-training-v6-1-results)
- Nebius Rated Platinum in SemiAnalysis ClusterMAX™ 3.0,
  [https://nebius.com/blog/posts/nebius-platinum-clustermax-3-0](https://nebius.com/blog/posts/nebius-platinum-clustermax-3-0)
- Nebius Interview: Deep Dive, SRE Rounds, Pay - Calibrd,
  [https://www.calibrd.com/interview-prep/nebius-interview](https://www.calibrd.com/interview-prep/nebius-interview)
- Engineering interviews at Nebius, [https://nebius.com/engineering-interviews](https://nebius.com/engineering-interviews)
- Nebius - Total technical solutions for a large-scale end-to-end liquid,
  [https://www.assemblincaverion.com/offering/customer-highlights/nebius/](https://www.assemblincaverion.com/offering/customer-highlights/nebius/)
- Data Center - QA Engineer at Nebius - Nebius Careers, [https://careers.nebius.com/job?gh_jid=4927589101](https://careers.nebius.com/job?gh_jid=4927589101)
- Field Deploy Engineer - Jobs, [https://in.jobsora.com/job-53861374446](https://in.jobsora.com/job-53861374446)
- Nebius Review 2026: Gold Tier GPU Cloud - ClusterMAX, [https://www.clustermax.ai/cloudreview/nebius](https://www.clustermax.ai/cloudreview/nebius)
- NUMA affinity for distributed training on Kubernetes - Nebius,
  [https://nebius.com/blog/posts/numa-affinity-distributed-training-kubernetes](https://nebius.com/blog/posts/numa-affinity-distributed-training-kubernetes)
- KubeVirt v1.9.0, [https://kubevirt.io/2026/changelog-v1.9.0.html](https://kubevirt.io/2026/changelog-v1.9.0.html)
- Releases · kubevirt/kubevirt - GitHub, [https://github.com/kubevirt/kubevirt/releases](https://github.com/kubevirt/kubevirt/releases)
- The Sell Math: How ClusterMAX 2.0 Ratings Translate Into Revenue,
  [https://hedgehog.cloud/blog/the-sell-math-how-clustermax-2.0-ratings-translate-into-revenue](https://hedgehog.cloud/blog/the-sell-math-how-clustermax-2.0-ratings-translate-into-revenue)
- [https://www.remio.ai/post/clustermax-3-0-ratings-return-and-cheap-gpu-clouds-face-a-harder-test](https://www.remio.ai/post/clustermax-3-0-ratings-return-and-cheap-gpu-clouds-face-a-harder-test)
- [https://nebiusatlas.com/customers/semianalysis](https://nebiusatlas.com/customers/semianalysis)
- Nebius proves bare-metal-class performance for AI inference,
  [https://nebius.com/blog/posts/bare-metal-class-performance-mlperf-inference](https://nebius.com/blog/posts/bare-metal-class-performance-mlperf-inference)
- MLPerf® Inference v6.0: Top-tier AI performance on NVIDIA,
  [https://nebius.com/blog/posts/mlperf-inference-v6-0-results](https://nebius.com/blog/posts/mlperf-inference-v6-0-results)
- MLPerf® Inference v6.1 Results: NVIDIA Vera Rubin NVL72 - Nebius,
  [https://nebius.com/blog/posts/mlperf-inference-v6-1-results](https://nebius.com/blog/posts/mlperf-inference-v6-1-results)
- Вакансия Data Center - QA Engineer — Nebius, Taiwan | UNjobs, [https://unjobs.ru/vacancy/vac-nebius-18b0f44c](https://unjobs.ru/vacancy/vac-nebius-18b0f44c)
- Nebius Details Energy Efficiency, AI Infrastructure and Workforce,
  [https://convergedigest.com/nebius-details-energy-efficiency-ai-infrastructure-and-workforce-initiatives/](https://convergedigest.com/nebius-details-energy-efficiency-ai-infrastructure-and-workforce-initiatives/)
- Fault-tolerant training: How we build reliable clusters for distributed,
  [https://nebius.com/blog/posts/how-we-build-reliable-clusters](https://nebius.com/blog/posts/how-we-build-reliable-clusters)
- Servers and racks: efficiency by design - Nebius AI Cloud,
  [https://nebius.com/sustainability/servers-and-racks](https://nebius.com/sustainability/servers-and-racks)
- Nebius to construct 310 MW AI factory in Finland,
  [https://nebius.com/newsroom/nebius-to-construct-310-mw-ai-factory-in-finland](https://nebius.com/newsroom/nebius-to-construct-310-mw-ai-factory-in-finland)
- We're introducing the 300 MW New Jersey region and expanding to,
  [https://nebius.com/blog/posts/300-mw-new-jersey-and-iceland-regions](https://nebius.com/blog/posts/300-mw-new-jersey-and-iceland-regions)
- How Nebius Builds Gigawatt AI Sustainably - WEKA, [https://www.weka.io/article/gigawatt-ai-zero-waste](https://www.weka.io/article/gigawatt-ai-zero-waste)
- NVIDIA Partners with Crusoe and Nebius for 200,000 GPU Buildout,
  [https://theenergymag.com/news/market-news/nvidia-partners-crusoe-nebius-200-000-gpu-israel](https://theenergymag.com/news/market-news/nvidia-partners-crusoe-nebius-200-000-gpu-israel)
- H200 vs B200 vs GB200: Specs and Benchmarks (2026) - Aquanode,
  [https://www.aquanode.io/blog/h200-vs-b200-vs-gb200](https://www.aquanode.io/blog/h200-vs-b200-vs-gb200)
- B300 vs GB300 NVL72: Price, Power & Which to Buy | Enzu, [https://enzu.com/nvidia-b300-vs-gb300.php](https://enzu.com/nvidia-b300-vs-gb300.php)
- NVIDIA Mission Control Software with NVIDIA GB200 NVL72 Systems,
  [https://docs.nvidia.com/pdf/nvidia-mission-control-software-with-nvidia-gb200-nvl72-systems-administration-guide.pdf](https://docs.nvidia.com/pdf/nvidia-mission-control-software-with-nvidia-gb200-nvl72-systems-administration-guide.pdf)
- Introducing Soperator: a Kubernetes Operator for Slurm - Nebius,
  [https://nebius.com/blog/posts/introducing-soperator](https://nebius.com/blog/posts/introducing-soperator)
- Introducing Managed Soperator: Your quick access to Slurm training,
  [https://nebius.com/blog/posts/introducing-managed-soperator](https://nebius.com/blog/posts/introducing-managed-soperator)
- Explaining Soperator, Nebius' open-source Kubernetes operator for,
  [https://nebius.com/blog/posts/soperator-in-open-source-explained](https://nebius.com/blog/posts/soperator-in-open-source-explained)
- Q2 2025: Nebius AI Cloud updates,
  [https://nebius.com/blog/posts/q2-2025-nebius-ai-cloud-updates](https://nebius.com/blog/posts/q2-2025-nebius-ai-cloud-updates)
- Senior Software Engineer (YDB Team) – Nebius - KamerJob,
  [https://kamerjob.com/offres/52d72dff-0dd0-47cf-8eed-400879e86530/senior-software-engineer-ydb-team-16e6d8eb](https://kamerjob.com/offres/52d72dff-0dd0-47cf-8eed-400879e86530/senior-software-engineer-ydb-team-16e6d8eb)
- Senior Software Engineer (YDB Team) at Nebius - Jobgether,
  [https://jobgether.com/offer/6a8120c1490731f1e1a76b92-senior-software-engineer-ydb-team](https://jobgether.com/offer/6a8120c1490731f1e1a76b92-senior-software-engineer-ydb-team)
- Inside the Nebius + PyTorch DeepSeek V3 recipe: NVSHMEM and,
  [https://nebius.com/blog/posts/inside-the-nebius-pytorch-deepseek-v3-recipe](https://nebius.com/blog/posts/inside-the-nebius-pytorch-deepseek-v3-recipe)
- InfiniBand™ topology of a GPU cluster - Nebius AI Cloud,
  [https://docs.nebius.com/compute/clusters/gpu/topology](https://docs.nebius.com/compute/clusters/gpu/topology)
- Leveraging high-speed, rack-scale GPU interconnect with NVIDIA,
  [https://nebius.com/blog/posts/leveraging-nvidia-gb200-nvl72-gpu-interconnect](https://nebius.com/blog/posts/leveraging-nvidia-gb200-nvl72-gpu-interconnect)
- draft-filsfils-srv6ops-srv6-e2e-dc-frontend-wan-02 - IETF Datatracker,
  [https://datatracker.ietf.org/doc/html/draft-filsfils-srv6ops-srv6-e2e-dc-frontend-wan-02](https://datatracker.ietf.org/doc/html/draft-filsfils-srv6ops-srv6-e2e-dc-frontend-wan-02)
- Introduction to Segment Routing - Cisco Live,
  [https://www.ciscolive.com/c/dam/r/ciscolive/emea/docs/2026/pdf/BRKSP-2551.pdf](https://www.ciscolive.com/c/dam/r/ciscolive/emea/docs/2026/pdf/BRKSP-2551.pdf)
- draft-filsfils-srv6ops-srv6-e2e-dc-frontend-wan-03 - IETF Datatracker,
  [https://datatracker.ietf.org/doc/draft-filsfils-srv6ops-srv6-e2e-dc-frontend-wan/](https://datatracker.ietf.org/doc/draft-filsfils-srv6ops-srv6-e2e-dc-frontend-wan/)
- Nebius Adopts SRv6 to Unify Data Center and WAN Traffic | Stream, [https://reducer.xgoose.org/items/2411](https://reducer.xgoose.org/items/2411)
- Interviews for backend engineers - Nebius AI Cloud, [https://nebius.com/careers/interviews/backend](https://nebius.com/careers/interviews/backend)
- The Network Architecture of Distributed AI Data Centers - Medium,
  [https://medium.com/@mynamsk/the-network-architecture-of-distributed-ai-from-gpu-fabrics-to-orbital-links-079cb74207c0](https://medium.com/@mynamsk/the-network-architecture-of-distributed-ai-from-gpu-fabrics-to-orbital-links-079cb74207c0)
- Running Cross-rack NIXL-EP on GB300 - Nebius,
  [https://nebius.com/blog/posts/cross-rack-nixl-ep-gb300-dma-buf](https://nebius.com/blog/posts/cross-rack-nixl-ep-gb300-dma-buf)
- Blog - Nebius AI Cloud, [https://nebius.com/blog](https://nebius.com/blog)
- GB200 NVL72 Day-2 Operations: Failure Domains | GPUSmith,
  [https://gpusmith.com/articles/en/gb200-nvl72-day-2-operations-failure-domains](https://gpusmith.com/articles/en/gb200-nvl72-day-2-operations-failure-domains)
- November 2026 - CoreSight - lists.linaro.org,
  [https://lists.linaro.org/archives/list/coresight@lists.linaro.org/2026/11/?count=25](https://lists.linaro.org/archives/list/coresight@lists.linaro.org/2026/11/?count=25)
- CoreSight System Trace Macrocell Technical Reference Manual r0p1,
  [https://developer.arm.com/documentation/ddi0444/b/CACEBJCA](https://developer.arm.com/documentation/ddi0444/b/CACEBJCA)
- Pre-installed drivers are now available for Kubernetes nodes - Nebius,
  [https://nebius.com/blog/posts/pre-installed-drivers-k8s-nodes](https://nebius.com/blog/posts/pre-installed-drivers-k8s-nodes)
- Why the enterprise AI security gap starts below the model,
  [https://venturebeat.com/video/why-the-enterprise-ai-security-gap-starts-below-the-model](https://venturebeat.com/video/why-the-enterprise-ai-security-gap-starts-below-the-model)
- Unbounded, [https://unbounded-cloud.io/](https://unbounded-cloud.io/)
- NixlConnector Usage Guide - vLLM docs,
  [https://docs.vllm.ai/en/stable/features/nixl_connector_usage/](https://docs.vllm.ai/en/stable/features/nixl_connector_usage/)
- nebius-solutions-library/k8s-training/README.md at main - GitHub,
  [https://github.com/nebius/nebius-solution-library/blob/main/k8s-training/README.md](https://github.com/nebius/nebius-solution-library/blob/main/k8s-training/README.md)
- InfiniBand in focus: bandwidth, speeds and high-performance,
  [https://nebius.com/blog/posts/what-is-infiniband](https://nebius.com/blog/posts/what-is-infiniband)
- From bare metal to diverse AI revenue streams: Navigating the GPU,
  [https://www.redhat.com/en/blog/bare-metal-diverse-ai-revenue-streams-navigating-gpu-cloud-platform-challenge](https://www.redhat.com/en/blog/bare-metal-diverse-ai-revenue-streams-navigating-gpu-cloud-platform-challenge)
- Incident post-mortem analysis: outage of the S3 service in the eu,
  [https://nebius.com/blog/posts/incident-post-mortem-analysis-outage-of-the-s3-service-in-the-eu-north](https://nebius.com/blog/posts/incident-post-mortem-analysis-outage-of-the-s3-service-in-the-eu-north)
- 10.5 Provisioning, Bring-Up & Infrastructure as Code - AI Data Centers,
  [https://aidatacenterguide.com/part-10-software-orchestration-and-service-delivery/10-5-provisioning-bring-up-and-infrastructure-as-code](https://aidatacenterguide.com/part-10-software-orchestration-and-service-delivery/10-5-provisioning-bring-up-and-infrastructure-as-code)
