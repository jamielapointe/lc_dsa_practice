---
id: gpu-fleet-architecture
category: bare-metal-and-gpu-lifecycle
tracks:
  - ai-infra
  - networks
round_targets:
  - round-1-preliminary
  - round-2-coding
  - round-3-system-design
  - round-4-deep-dive
tags:
  - bare-metal
  - ipxe
  - tpm2
  - redfish
  - openbmc
  - dcgm
  - nccl
  - xid
  - silent-data-corruption
  - arm64
  - gb200-nvl72
  - ydb
  - fencing-tokens
source_doc_id: 1ocQOzq7nGvC6HDWBgdSPi_ry1En6zjIL
---

# Production GPUaaS & Bare-Metal AI Infrastructure: Staff Architectural Specification & Study Guide

Architecting automated hardware lifecycle platforms for bare-metal and virtualized GPU-as-a-Service (GPUaaS) fleets exceeding 10,000 nodes (scaling to 50,000
physical servers and 400,000 accelerators across NVIDIA HGX H200, HGX B200, and ARM64-based Grace Blackwell GB200 NVL72 racks) requires operating physical
datacenters as deterministic, software-defined state machines. At this scale, manual or script-driven server administration breaks down under correlated
component failure rates, out-of-band management network bottlenecks, and multi-tier fabric dependencies. During Meta's 54-day Llama 3 405B pre-training run
across 16,384 H100 GPUs, unplanned job interruptions occurred roughly once every three hours (419 total interruptions, with 58.7% attributed to GPU and HBM3
memory issues and 1.4%, or 6 interruptions, caused by silent data corruption). Reaching hyperscale cluster stability, exemplified by
[Nebius AI Cloud's reported 167,000 GPU-hour Mean Time Between Failures (MTBF)](https://nebius.com/blog/posts/achieving-nvidia-exemplar-status-on-h200-gpus) on
a 3,000-GPU H200 cluster (September 2025) and
[bare-metal-class MLPerf Inference v5.1 throughput](https://nebius.com/blog/posts/bare-metal-class-performance-mlperf-inference) achieved by exposing GPUs and
ConnectX InfiniBand adapters without device virtualization, depends on five integrated engineering systems:

1. Custom Python (`asyncio`) and Go network-boot and staged firmware controllers.
2. Rate-limited, `ETag`-safe DMTF Redfish and OpenBMC out-of-band orchestration.
3. Automated Day-0 burn-in, `nccl-tests` fabric verification, and active Silent Data Corruption (SDC) detection.
4. Dual-profile AArch64 (Grace CPU) kernel page-size management, weak-memory concurrency safety, and NVLink-C2C coherency tuning.
5. Strictly serializable distributed state stores ([YDB](https://ydb.tech/docs/en/contributor/distributed-storage)) protected by monotonic fencing tokens.

This multi-chapter engineering specification addresses every domain in the AI Infrastructure / GPU Clusters scope and maps each subsystem directly to Jamie
LaPointe's production background in 2,000-node Linux HPC automation, bare-metal ARM64 bring-up, and Google Tensor SoC Debug, Trace, Analytics, and Recovery
(DTAR) observability. A foundational architectural constraint governs every chapter that follows:
**high-density GPU servers cannot be managed as independent failure units**. Power-cycling, flashing, or cordoning a single 1RU compute tray inside an
[NVIDIA GB200 NVL72 rack](https://nebius.com/blog/posts/leveraging-nvidia-gb200-nvl72-gpu-interconnect) interacts directly with nine external NVSwitch trays,
Multi-Node NVLink (MNNVL) `nvidia-imex` shared-memory domains, Quantum-2 InfiniBand Scalable Units (SUs), and 120 kW liquid-cooled 50V DC power shelves. Every
control-plane state transition must therefore coordinate host boot state, out-of-band management controller state, and fabric partition health atomically.

---

## Chapter 1: Bare-Metal Provisioning, Network Boot & Zero-Touch Fleet Lifecycle

### 1.1 Open-Source Bare-Metal Provisioners vs. Custom State-Machine Controllers

Open-source bare-metal provisioners offer solid building blocks for general-purpose compute clusters, yet each hits structural scaling or workflow limits when
managing 10,000 to 50,000 heterogeneous GPU servers subject to rapid tenant turnover, custom kernel swaps, and multi-rail fabric verification (no independent
vendor-neutral benchmark directly compares these provisioners at 10,000-node GPU scale; architectural limits below reflect documented component designs and
hyperscale operational patterns).

| Provisioning Platform | Core Architecture & Components | Strengths in Standard Deployments | Hyperscale GPUaaS Bottlenecks (10,000+ Nodes) |
| :--- | :--- | :--- | :--- |
| **CNCF Tinkerbell** | Kubernetes CRD control plane (`Tink` server, controller, and gRPC worker), `Smee` (DHCP/iPXE), `Rufio` / `PBnJ` (BMC actions), `Tootles` (metadata), and `Hook` (in-memory OSIE). | Declarative Kubernetes API workflows; clean in-memory installation environment (`Hook`); modular gRPC execution. | Kubernetes API server and `etcd` write/watch amplification during mass rack re-imaging; linear template workflows struggle with cyclic Day-0 burn-in retries and dynamic fabric quarantine branches. |
| **Metal3 / OpenStack Ironic** | Kubernetes Cluster API (`CAPM3`) backed by `ironic-conductor`, SQL database, vendor hardware managers, and RAM-disk `ironic-python-agent` (IPA). | Mature multi-vendor Redfish/IPMI hardware compatibility; tight integration with Cluster API. | Heavy `ironic-conductor` database locking under high concurrency; booting full IPA Python discovery/cleaning RAM disks adds minutes of idle GPU setup latency between tenant allocations. |
| **Canonical MAAS** | Centralized Region Controllers (PostgreSQL + REST API) paired with Rack Controllers providing DHCP, TFTP, HTTP, and DNS. | Integrated IPAM, DNS, PXE caching, and turnkey Ubuntu image deployment. | Rigid internal relational schema and Ubuntu ecosystem coupling; lacks native state-machine hooks for InfiniBand P-Key isolation, NVSwitch `NMX-C` partitioning, or `nvfwupd` orchestration. |
| **Poseidon Matchbox** | Stateless HTTP/gRPC daemon matching machine labels (MAC, UUID, serial) to static boot profiles, iPXE scripts, and Ignition templates. | Minimal resource footprint; fast stateless HTTP rendering for immutable Linux OS profiles. | File-backed or static profile tree; provides zero BMC power orchestration, no firmware lifecycle management, and no distributed lease or fencing-lock primitives. |

AI neoclouds where lifecycle stacks evolve within weeks to onboard new architectures (HGX H200, HGX B200, GB200, GB300, and Vera Rubin NVL72) typically write
custom event-driven state-machine controllers in Python (`asyncio`) and Go while reusing focused open-source components such as iPXE and `fwupd`. Custom
controllers solve three problems simultaneously:

1. **Unified Server & Fabric Reconciliation:** Before booting a node into a customer KubeVirt hypervisor or Slurm pool, the controller validates Redfish
   power/thermal health, Top-of-Rack (ToR) VLAN state, InfiniBand Subnet Manager P-Key assignments, and `nvidia-imex` domain status inside a single atomic
   reconciliation loop.
2. **Instantaneous Database-Driven Boot Switching:** Backing the HTTP boot service directly with a distributed NewSQL database (such as YDB) lets dynamic iPXE
   endpoints switch boot targets instantaneously upon a single ACID state commit (`BURN_IN` -> `READY_POOL` -> `PROVISIONING` -> `CORDONED`) without reloading
   static files or hitting `etcd` database size caps.
3. **Non-Linear Remediation Branching:** Bespoke controllers natively express complex hardware fault branches, automatically routing a node that throws an
   NVIDIA Xid 48 or PCIe lane drop during pre-boot straight into an isolated diagnostic RAM disk rather than stalling in a failed installer state.

### 1.2 IPv4 vs. IPv6 Network Boot Flows, Option 82 / 18 / 37 Port Discovery & UEFI HTTP Boot

Zero-touch bare-metal lifecycle automation starts the instant datacenter technicians blind-mate a server or compute tray into rack power and liquid manifolds,
eliminating manual MAC-address inventory spreadsheets. Physical rack and elevation auto-discovery relies on DHCP relay options injected directly by Top-of-Rack
switches.

| Protocol & Mode | Discovery & Lease Handshake | Switch Port & Rack Topology Identification | Network Boot Payload Options | Fleet Scale Trade-Offs (50,000+ Hosts) |
| :--- | :--- | :--- | :--- | :--- |
| **IPv4 DHCP Relay** | Broadcast `DHCPDISCOVER` -> ToR `ip helper-address` unicasts to DHCP API -> `DHCPOFFER` -> `DHCPREQUEST` -> `DHCPACK`. | **DHCP Option 82 (Relay Agent Info):** `Circuit ID` encodes switch chassis, module, and port; `Remote ID` encodes ToR switch MAC/hostname. | Option 66/67 or UEFI HTTP Boot URL when Option 60 (`Vendor Class`) equals `HTTPClient`. | Private IPv4 subnet fragmentation across 50,000 hosts, 50,000+ BMCs/HMCs, and multi-rail interfaces; ARP broadcast overhead if L2 domains span racks. |
| **IPv6 SLAAC + Stateless DHCPv6** | Host sends ICMPv6 Router Solicitation; ToR Router Advertisement (RA) sets `M=0, O=1` -> Host self-assigns SLAAC IP and sends `Information-Request`. | **DHCPv6 Relay-Forward Header:** Hop-0 relay injects **Option 18 (`Interface-ID`)** and **Option 37 (`Remote-ID`)** pinpointing physical switch port. | **Option 59 (`OPT_BOOTFILE_URL`)**, **Option 60 (`OPT_BOOTFILE_PARAM`)**, and **Option 16 (`Vendor Class`)**. | Eliminates stateful lease table tracking, but heterogeneous vendor UEFI PXE/HTTP implementations frequently ignore boot options unless stateful `M=1` address assignment is active. |
| **IPv6 Stateful DHCPv6** | ToR RA sets `M=1` -> UEFI sends `Solicit` -> ToR Relay wraps with Options 18 & 37 -> `Advertise` -> `Request` -> `Reply` with `IA_NA` address. | **Option 18 (`Interface-ID`)** + **Option 37 (`Remote-ID`)** matched deterministically against the rack cable-plan source of truth. | **Option 59 (`OPT_BOOTFILE_URL`)** serving regional HTTPS `ipxe.efi` endpoint. | Preferred hyperscale architecture: clean `/64` per-rack addressing, zero broadcast domains, and consistent UEFI HTTP Boot behavior across x86_64 and ARM64. |

Legacy PXE network boot depends on Trivial File Transfer Protocol (TFTP, RFC 1350) over UDP port 69, which lacks native TCP sliding-window congestion control
and stalls severely under packet loss, high latency, or UDP socket exhaustion. Payload arithmetic illustrates why TFTP fails during GPU cluster turn-up: an
immutable Linux OS image bundling NVIDIA GPU kernel modules, Mellanox OFED/DOCA RDMA drivers, DCGM diagnostics, and container/hypervisor agents measures roughly
3.5 GiB compressed. Simultaneously cold-booting 1,000 servers transfers 3.42 TiB of binary image data; delivering that payload within a 30-second window
requires over 933.3 Gbps (~1.0 Tbps including binary-to-decimal bit conversion and TLS/TCP framing) of aggregate network throughput.

Production GPU fleets abolish TFTP in favor of native **UEFI HTTP(S) Boot** chained into a custom-compiled, Secure-Boot-signed **iPXE** binary served from
POD-local HTTP caching proxies. Once loaded over TLS, the embedded iPXE script queries the lifecycle controller over HTTP GET with SMBIOS and NIC identifiers so
boot targets resolve dynamically from database state without touching static files:

```bash
#!ipxe
dhcp || goto retry_dhcp
set boot-api https://boot.dc1.infra.internal/v1/ipxe
chain --replace ${boot-api}?uuid=${uuid}&mac=${net0/mac:hexhyph}&serial=${serial:uristring}&arch=${buildarch} || goto reboot_fallback

:retry_dhcp
sleep 3
chain --replace ${boot-api}?retry=1

:reboot_fallback
sleep 10
reboot
```

#### Architecture Diagram: Zero-Touch Bare-Metal Boot, Attestation & Dual-Bank Firmware Pipeline

```text
+-----------------------+     DHCPv4 Opt 82 / DHCPv6 Opt 18,37      +----------------------------------+
| Bare-Metal GPU Host   | ----------------------------------------> | ToR Switch Relay                 |
| (UEFI HTTP Boot +     |                                           | (Port-to-Rack Topology Tagging)  |
| Secure Boot + TPM2)   | <---------------------------------------- +-----------------+----------------+
+-----------+-----------+     Opt 59 HTTPS Boot URL (ipxe.efi)                        |
            |                                                                         v
            | 1. GET /v1/ipxe?uuid=...&mac=...                      +----------------------------------+
            +-----------------------------------------------------> | Custom Python/Go State Controller|
            | <---------------------------------------------------- | + YDB State Store (idx_boot_mac) |
            | 2. Stream vmlinuz + initramfs + OCI squashfs (HTTPS)  +-----------------+----------------+
            v                                                                         |
+-----------------------+     3. Nonce Challenge -> tpm2_quote                        |
| RAM-Disk OS (tmpfs    | <-----------------------------------------------------------+
| overlay on squashfs)  | ------------------------------------------------------------>
+-----------+-----------+     4. Verify AK Sig + EventLog (PCRs 0,2,4,7,8,9) -> Issue Join Credentials
            |
            +---> [Staged Firmware Path]: Redfish UpdateService / nvfwupd -> Flash Inactive Bank B
                  -> ERoT Signature Check -> Aux Power Cycle + 600s Hardware Watchdog Rollback to Bank A
```

### 1.3 Immutable RAM-Disk OS Delivery, TPM 2.0 Measured Boot & Staged Firmware Updates

Block-copying OS images onto local NVMe SSDs across 50,000 GPU hosts causes unnecessary flash wear, slow re-provisioning cycles, configuration drift, and
persistent state risks between tenants. Instead, CI/CD pipelines build the host OS (stripped Ubuntu or RHEL with pinned GPU/OFED drivers and monitoring agents)
as a versioned OCI container image and export it into a compressed read-only `squashfs` archive paired with `vmlinuz` and `initramfs`. Over 25GbE/100GbE
management links, iPXE streams the kernel and `squashfs` directly into host RAM (mounting a writable `tmpfs` overlay atop read-only `squashfs`, consuming ~4 to
6 GiB on hosts equipped with 1,600 GB+ of system RAM), while reserving local NVMe drives (such as the 4x 3.84 TB E1.S cache SSDs on DGX GB200 trays) strictly
for ephemeral scratch storage wiped on tenant release.

Protecting bare-metal fleets from persistent firmware rootkits (such as modified UEFI images or tampered PCIe/GPU Option ROMs) combines preventive
**UEFI Secure Boot** with detective **TPM 2.0 Measured Boot** remote attestation (implemented via frameworks like Keylime or internal KMS verifiers):

1. **Preventive Signature Enforcement (UEFI Secure Boot):** System firmware checks cryptographic signatures of `shim`, `ipxe.efi`, `vmlinuz`, and kernel modules
   against enrolled Platform Keys (`PK`), Key Exchange Keys (`KEK`), and allowed/revoked signature databases (`db` / `dbx`), halting boot if an unauthenticated
   binary is encountered.
2. **Cryptographic Chain Measurement (TPM 2.0 PCR Extension):** Starting from the hardware Static Root of Trust for Measurement (SRTM) in Locality 0 (resettable
   only on physical host platform reset), each boot component hashes the next stage before execution and extends SHA-256 Platform Configuration Registers:

$$\text{PCR}_{\text{new}} = \text{SHA-256}(\text{PCR}_{\text{old}} \parallel \text{digest})$$

Specifically, `PCR 0` measures core UEFI/BIOS firmware executables; `PCR 1` measures SMBIOS/platform configuration (excluded from brittle sealing policies
because boot-order edits alter it); `PCR 2` measures external Option ROMs (GPU VBIOS, SmartNIC, and NVMe HBA firmware); `PCR 4` measures UEFI boot loaders
(`shim`, `ipxe`, kernel); `PCR 7` measures Secure Boot policy variables (`PK`, `KEK`, `db`, `dbx`) and signing authority certificates; `PCRs 8-9` measure
bootloader kernel command lines and `initramfs`; and `PCR 10` records runtime Linux Integrity Measurement Architecture (IMA) hashes. Firmware extends a
separator digest (`00000000h`, or `00000001h` on error) into `PCRs 0-7` prior to `Ready to Boot`, separating firmware measurements from OS loader events.

3. **Nonce-Bound Quote & Event-Log Verification:** Before handing a node cluster credentials or mounting tenant storage, the remote verifier sends a fresh
   20-byte random nonce to the host. The TPM signs `PCRs 0, 2, 4, 7, 8, 9` plus the nonce using a hardware-restricted Attestation Key (`AK` created with
   `fixedtpm|fixedparent|restricted|sign`) via `tpm2_quote`. Because raw PCR hashes alone are opaque and discrete TPMs only prove boot-time state rather than
   continuous post-boot memory immunity, the verifier validates the `AK` signature (`tpm2_checkquote`), replays
   `/sys/kernel/security/tpm0/binary_bios_measurements` (`tpm2_eventlog`) to confirm the log matches the live PCRs, and diffs every component digest against the
   fleet's golden catalog. Any unexpected VBIOS or BIOS drift fences the server immediately.

Orchestrating firmware updates across BIOS/SBIOS, BMC, Host Management Controller (HMC), CPLD, Embedded Root of Trust (ERoT), ConnectX/BlueField NICs, LinkX
OSFP transceivers, GPU VBIOS, and NVSwitch `NVOS` without bricking fleets requires combining Redfish `UpdateService` (`SimpleUpdate`, `HttpPushUri`, and
`MultipartHttpPushUri` at `/redfish/v1/UpdateService/upload`), NVIDIA's `nvfwupd` (v2.0.5+ for GB200/GB300 `.fwpkg` PLDM bundles), in-band `fwupd` (inside the
diagnostic RAM disk), and Mellanox `mst`/`flint` under a five-step safety protocol:

1. **Drain, Lock & Pre-Flight Configuration Preservation:** Cordon and drain the node, reject duplicate jobs on active `(rack_id, node_id)` targets, and compare
   live Redfish/NVUE `FirmwareInventory` via read-only manifest checks (`CompareFirmwareObject`) so already-compliant BMCs skip unnecessary flashing. On
   AMI-based BMCs (such as Dell GB200), explicitly `PATCH` and read-back verify `UpdateService.Oem.AMIUpdateService.PreserveConfiguration` (`Authentication`,
   `IPMI`, `Network`, `REDFISH`) before uploading raw images, aborting on any mismatch so BMC network access is never wiped. Disable aggressive client socket
   timeouts (such as `reqwest`'s default 30-second Linux `TCP_USER_TIMEOUT`) during large HTTP uploads.
2. **Hardware-Ordered Staging to Inactive Dual Banks:** Write images strictly to standby SPI flash banks where hardware ERoT microcontrollers verify
   cryptographic signatures against fused silicon keys before staging. Enforce strict topological ordering across composite trays: for example, Supermicro GB300
   profiles sequence HMC (`*nosbios*.fwpkg`) -> CPU SBIOS (`BIOS*.bin`, compared against `FirmwareInventory` build numbers rather than
   `ComputerSystem.BiosVersion`) -> Host BMC (`*OBMC*.bin`), while LiteOn rack power shelves stage `LiteOnPMC` prior to `LiteOnPSU` via
   `UpdateService.HttpPushUri`.
3. **Deterministic Power Activation & Hardware Watchdog Rollback:** Activate staged HMC/BIOS/GPU bundles via controlled auxiliary power cycles (`PWR_OFF` ->
   `RF_AUX_PWR_CYCLE` with a 3-minute AC stabilization wait) while arming hardware countdown watchdogs (e.g., 600 seconds) that automatically revert the SPI
   flash mux to the primary golden bank if POST hangs. Run opt-in in-band LinkX OSFP transceiver updates (`flint` on connectors C1/C3/C5/C7) last with immediate
   module activation and no extra tray power cycle. Because GB200 NVL72 switch-tray activation (`NVUE_PWR_CYCLE` plus a 12 to 14 minute cold boot wait) takes
   down intra-rack NVLink, schedule switch-tray firmware strictly inside full-rack maintenance windows.
4. **Bounded Boot & MST Discovery Recovery:** Wait up to 6 minutes for host SSH/OS readiness; if boot or pre-flash `mst`/`flint` enumeration fails once, execute
   a single automated auxiliary AC recovery cycle and re-verify (never retrying mid-flash after `flint` writes begin).
5. **Canary Rings & Golden PCR Catalog Sync:** Promote firmware bundles through progressive blast-radius rings (Lab -> Single Tray -> 1 Scalable Unit ->
   Regional Fleet) and pre-register the new `PCR 0` and `PCR 2` digests in the attestation verifier prior to rebooting hosts.

### Interviewer Follow-Up Traps

1. **Sealing Secrets Against `PCR 1` Brittle Drift:** *"Why do TPM 2.0 Measured Boot verifiers verify `PCRs 0, 2, 4, 7, 8, 9` plus the replayed BIOS event log
   instead of sealing node join credentials directly against raw `PCR 0..7` hashes including `PCR 1`?"* **Answer:** `PCR 1` records host SMBIOS and UEFI
   boot-order configuration variables, so routine one-time Redfish `BootSourceOverrideEnabled=Once` network-boot toggles mutate `PCR 1` and break static sealed
   policies. Replaying `/sys/kernel/security/tpm0/binary_bios_measurements` against a golden component digest catalog (`PCR 0` UEFI code, `PCR 2` Option
   ROM/VBIOS, `PCR 4` bootloader, `PCR 7` Secure Boot keys, `PCRs 8-9` cmdline/initramfs) isolates genuine firmware drift from benign boot-order changes.
2. **Bricking OOB Network Config During AMI BMC Firmware Uploads:** *"What happens if an automation worker flashes a raw BMC image via Redfish
   `MultipartHttpPushUri` on an AMI-based GB200 tray without verifying OEM preservation flags?"* **Answer:** Raw BMC flash updates wipe `Authentication`,
   `IPMI`, `Network`, and `REDFISH` NVRAM blocks unless `UpdateService.Oem.AMIUpdateService.PreserveConfiguration` is explicitly `PATCH`ed and read-back
   verified prior to upload, stranding the tray off `ipminet` and requiring physical rack crash-cart recovery.

---

## Chapter 2: Hardware Management Controllers (BMC, OpenBMC, Redfish & IPMI) at Scale

### 2.1 Architectural Comparison: Legacy IPMI 2.0 vs. DMTF Redfish vs. OpenBMC

In modern GPU datacenters, out-of-band (OOB) management scales well beyond one BMC per server: 8-GPU HGX baseboards incorporate dedicated NVIDIA Host Management
Controllers (HMCs), while a single GB200 NVL72 rack exposes up to **81 management ports** on `ipminet` across two ToR management switches (18 compute trays x 3
RJ45 1GbE ports covering the host BMC and dual BlueField-3 BMCs, plus 9 NVSwitch trays x 3 ports, or 63 ports when cabling one BlueField-3 OOB port per tray).
Because automated liquid-leak detection relies on `ipminet` Redfish shutoff commands, OOB controller stability is a physical safety requirement.

| Architectural Dimension | Legacy IPMI 2.0 (RMCP+) | DMTF Redfish (HTTPS / OData) | OpenBMC (Linux Foundation) |
| :--- | :--- | :--- | :--- |
| **Transport & Payload Model** | Stateless UDP port 623 (`RMCP+`); compact binary request/response frames. | HTTPS over TCP (TLS 1.2/1.3); RESTful JSON resources defined by versioned OData schemas. | Embedded Linux stack exposing Redfish HTTPS front-end backed by asynchronous `systemd` D-Bus IPC. |
| **Security Posture** | Severe **Cipher 0** authentication-bypass flaws, offline password hash extraction, and coarse privilege tiers. | Session-based `X-Auth-Token`, OAuth2/JWT, granular RBAC, and TLS certificate management. | Linux process isolation (AppArmor, SELinux), signed firmware verification, and hardware TPM binding. |
| **Concurrency & Mutation Safety** | No concurrency guards; simultaneous UDP polls lock slow internal KCS/IPMB buses. | Optimistic concurrency via **`ETag`** and **`If-Match`** headers returning `HTTP 412` on conflicting writes. | Multi-threaded, event-driven D-Bus architecture decoupled from physical I2C/SMBus sensor polling. |
| **Telemetry & Long Operations** | Slow synchronous polling (`0.5 to 2.0 Hz`); blocks during power or flash commands. | Push streaming via **Server-Sent Events (`ServerSentEventUri`)** + `TelemetryService` `MetricReportDefinitions`; async **`TaskService`** (`HTTP 202`). | High-rate gRPC and Redfish SSE streaming; direct Linux kernel drivers for AST2600/AST2700 I2C/SMBus and GPU SMBPBI. |

Quantifying request rates highlights why polling fails at fleet scale: polling 6 Redfish endpoints per server every 10 seconds across 50,000 servers generates
**30,000 HTTPS requests/s**. On low-power BMC ARM processors, continuous TLS handshakes and JSON marshaling saturate CPU and RAM, triggering watchdog resets and
starving thermal control loops. Production telemetry pipelines configure Redfish `TelemetryService` (`MetricReportDefinitions` filtering power, thermal, and
out-of-band NVIDIA SMBPBI opcodes `0x1E` ECC and `0x20` row-remapping metrics) pushed over persistent **`ServerSentEventUri`** streams, cutting steady-state BMC
polling traffic by well over an order of magnitude.

### 2.2 Heterogeneous BMC Failure Modes & Automated Remediation

Operating multi-vendor racks across Supermicro, Gigabyte, Dell, Lenovo, and custom ODM trays surfaces four pervasive BMC failure modes that fleet tooling must
heal without disrupting active GPU training jobs:

1. **BMC Out-of-Memory (OOM) Hangs:** High-frequency polling or oversized `LogServices` / `FirmwareInventory` queries leak memory in vendor BMC daemons
   (`webserver`, `ipmid`), causing HTTPS endpoints to time out or return `500/503` while the host OS and GPUs continue executing customer workloads normally.
   Rather than power-cycling the server, automation backs off external requests and attempts a non-disruptive OOB daemon restart (`systemctl restart webserver`
   on OpenBMC SSH) or triggers an in-band cold BMC reset from the host Linux OS over the local Keyboard Controller Style (KCS) interface, rebooting only the BMC
   management chip while PCIe and GPU compute continue uninterrupted.
2. **Stale Redfish Sessions Exhausting Connection Slots:** Vendor BMCs typically cap active REST sessions to 8 to 16 slots. Unclosed client crashes leave
   orphaned tokens until idle expiration, causing subsequent calls to fail with `HTTP 503 Service Unavailable` or `401 Unauthorized`. Production architectures
   funnel all rack BMC calls through a persistent connection-pooled **Rack Redfish Proxy** that reuses a single `X-Auth-Token` per BMC, guarantees
   `DELETE /redfish/v1/SessionService/Sessions/{id}` execution inside `finally` blocks, and runs scheduled garbage-collection sweeps to evict aged orphaned
   sessions.
3. **Credential Rotation Drift:** Automated password rotation across 50,000 BMCs can encounter mid-flight network packet loss after the BMC writes a new
   password to flash but before the secret store acknowledges commit. Fleet security eliminates lockouts using a
   **Dual-Account Ping-Pong Scheme (`Admin_A` and `Admin_B`)**: the rotator authenticates via `Admin_A`, rotates `Admin_B`, verifies a fresh login session using
   `Admin_B` credentials, and only then promotes `Admin_B` to active primary before rotating `Admin_A` on the subsequent cycle. Vendor URI and payload quirks
   (such as Lenovo `.hpm` `ImageType` requirements or LiteOn's `/redfish/v1/Chassis/powershelf/Power/Oem/LiteOn/PowerUnits` OEM path) are isolated inside
   per-vendor adapter classes.
4. **Early-Boot Hangs and Kernel Panics Without Disk Logs:** PCIe bus fatal errors, NMI watchdog timeouts, or `Kernel panic - not syncing` crashes freeze the
   host before network logging flushes. Persistent rack-local collector agents stream **Serial-over-LAN (SoL)** consoles (`115200` baud via Redfish
   `/redfish/v1/Managers/1/SerialInterfaces/1` WebSockets/SSH or IPMI SoL) into an external ring-buffer log aggregator where automated pattern classifiers match
   panic stack traces, UEFI POST codes, and early Xid prints in real time.

### 2.3 Resilient Rate-Limited Python Redfish Client

The production Python `asyncio` client below implements per-BMC concurrency semaphores, jittered exponential backoff, `ETag` `If-Match` optimistic concurrency
control (`HTTP 412` detection), asynchronous `TaskService` (`HTTP 202`) polling, long-upload timeout overrides, and deterministic session slot teardown:

```python
import asyncio
import logging
import random
import time
from typing import Any, Dict, Optional
import aiohttp

logger = logging.getLogger("fleet.redfish")


class RedfishConcurrencyError(Exception):
    """Raised on HTTP 412 when If-Match ETag precondition fails."""


class RedfishTaskError(Exception):
    """Raised when an asynchronous Redfish TaskService operation fails or times out."""


class ResilientRedfishClient:
    """Rate-limited, ETag-aware async Redfish client for heterogeneous GPU fleet BMCs."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        max_concurrency: int = 2,
        timeout_sec: float = 20.0,
        upload_timeout_sec: float = 900.0,
        max_retries: int = 4,
    ) -> None:
        self.base_url = f"https://{host}"
        self._username = username
        self._password = password
        self._sem = asyncio.Semaphore(max_concurrency)
        self._auth_lock = asyncio.Lock()
        self._timeout = aiohttp.ClientTimeout(total=timeout_sec)
        # Extended sock_read avoids premature TCP abort on large BMC/PLDM firmware uploads
        self.upload_timeout = aiohttp.ClientTimeout(
            total=upload_timeout_sec, sock_connect=15.0, sock_read=upload_timeout_sec
        )
        self._max_retries = max_retries
        self._session: Optional[aiohttp.ClientSession] = None
        self._token: Optional[str] = None
        self._session_uri: Optional[str] = None
        self._system_uri: Optional[str] = None

    async def __aenter__(self) -> "ResilientRedfishClient":
        connector = aiohttp.TCPConnector(limit=4, ssl=False, keepalive_timeout=60.0)
        self._session = aiohttp.ClientSession(
            connector=connector, timeout=self._timeout
        )
        await self.authenticate()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.logout()

    async def _backoff(self, attempt: int, retry_after: Optional[str] = None) -> None:
        if retry_after and retry_after.isdigit():
            delay = float(retry_after)
        else:
            base = float(2 ** (attempt - 1))
            delay = min(30.0, base + random.uniform(0.1, 0.5 * base))
        await asyncio.sleep(delay)

    async def authenticate(self) -> None:
        """Creates a single Redfish session and caches X-Auth-Token + session Location URI."""
        async with self._auth_lock:
            assert self._session is not None
            url = f"{self.base_url}/redfish/v1/SessionService/Sessions"
            payload = {"UserName": self._username, "Password": self._password}

            for attempt in range(1, self._max_retries + 1):
                try:
                    async with self._sem:
                        async with self._session.post(url, json=payload) as resp:
                            if resp.status in (200, 201):
                                self._token = resp.headers.get("X-Auth-Token")
                                loc = resp.headers.get("Location", "")
                                self._session_uri = (
                                    loc
                                    if loc.startswith("/")
                                    else f"/{loc.split('/', 3)[-1]}"
                                )
                                return
                            if resp.status in (429, 500, 502, 503, 504):
                                await self._backoff(
                                    attempt, resp.headers.get("Retry-After")
                                )
                                continue
                            raise RuntimeError(
                                f"BMC auth failed ({resp.status}): {await resp.text()}"
                            )
                except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                    if attempt == self._max_retries:
                        raise RuntimeError(
                            f"Auth retries exhausted for {self.base_url}"
                        ) from err
                    await self._backoff(attempt)

    async def request(
        self,
        method: str,
        uri: str,
        *,
        json_payload: Optional[Dict[str, Any]] = None,
        etag: Optional[str] = None,
        custom_timeout: Optional[aiohttp.ClientTimeout] = None,
    ) -> Dict[str, Any]:
        """Executes a rate-limited Redfish HTTP call with re-auth, If-Match, and Task polling."""
        assert self._session is not None
        for attempt in range(1, self._max_retries + 1):
            headers: Dict[str, str] = {"Accept": "application/json"}
            if self._token:
                headers["X-Auth-Token"] = self._token
            if etag:
                headers["If-Match"] = etag

            try:
                async with self._sem:
                    async with self._session.request(
                        method,
                        f"{self.base_url}{uri}",
                        json=json_payload,
                        headers=headers,
                        timeout=custom_timeout or self._timeout,
                    ) as resp:
                        if resp.status == 412:
                            raise RedfishConcurrencyError(
                                f"ETag conflict (412) on {uri}"
                            )
                        if resp.status == 401 and attempt < self._max_retries:
                            await self.authenticate()
                            continue
                        if resp.status in (429, 500, 502, 503, 504):
                            await self._backoff(
                                attempt, resp.headers.get("Retry-After")
                            )
                            continue
                        if resp.status == 202:
                            task_loc = resp.headers.get("Location")
                            if not task_loc:
                                body = await resp.json(content_type=None)
                                task_loc = body.get("@odata.id", "")
                            return await self.wait_for_task(task_loc)
                        if resp.status == 204:
                            return {}
                        if 200 <= resp.status < 300:
                            data: Dict[str, Any] = await resp.json(content_type=None)
                            found_etag = resp.headers.get("ETag") or data.get(
                                "@odata.etag"
                            )
                            if found_etag:
                                data["@etag"] = found_etag
                            return data
                        raise RuntimeError(
                            f"{method} {uri} HTTP {resp.status}: {await resp.text()}"
                        )
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                if attempt == self._max_retries:
                    raise RuntimeError(
                        f"{method} {uri} failed after {self._max_retries} attempts"
                    ) from err
                await self._backoff(attempt)
        raise RuntimeError(f"Unexpected retry exit on {uri}")

    async def get_primary_system_uri(self) -> str:
        """Resolves vendor-specific ComputerSystem member paths dynamically."""
        if not self._system_uri:
            col = await self.request("GET", "/redfish/v1/Systems")
            members = col.get("Members", [])
            if not members:
                raise RuntimeError("BMC reported zero ComputerSystem members")
            self._system_uri = members[0]["@odata.id"]
        return self._system_uri

    async def stage_uefi_http_boot_once(self) -> Dict[str, Any]:
        """Patches one-time UEFI HTTP Boot guarded by ETag optimistic concurrency."""
        sys_uri = await self.get_primary_system_uri()
        current = await self.request("GET", sys_uri)
        boot_patch = {
            "Boot": {
                "BootSourceOverrideEnabled": "Once",
                "BootSourceOverrideTarget": "UefiHttp",
                "BootSourceOverrideMode": "UEFI",
            }
        }
        await self.request(
            "PATCH", sys_uri, json_payload=boot_patch, etag=current.get("@etag")
        )
        return await self.request(
            "POST",
            f"{sys_uri}/Actions/ComputerSystem.Reset",
            json_payload={"ResetType": "GracefulRestart"},
        )

    async def wait_for_task(
        self, task_uri: str, max_wait_sec: float = 600.0
    ) -> Dict[str, Any]:
        """Polls Redfish TaskService until terminal completion or error."""
        rel_uri = task_uri.replace(self.base_url, "")
        deadline = time.monotonic() + max_wait_sec
        while time.monotonic() < deadline:
            task = await self.request("GET", rel_uri)
            state = task.get("TaskState", "")
            if state in ("Completed", "Finished"):
                if task.get("TaskStatus") not in (None, "OK", "Warning"):
                    raise RedfishTaskError(
                        f"Task {rel_uri} completed with fault: {task}"
                    )
                return task
            if state in ("Exception", "Killed", "Cancelled", "Suspended"):
                raise RedfishTaskError(f"Task {rel_uri} aborted ({state}): {task}")
            await asyncio.sleep(5.0)
        raise RedfishTaskError(f"Task {rel_uri} exceeded {max_wait_sec}s timeout")

    async def logout(self) -> None:
        """Explicitly frees BMC session slot to prevent 8-to-16 slot exhaustion."""
        if self._session and not self._session.closed:
            if self._token and self._session_uri:
                try:
                    async with self._sem:
                        await self._session.delete(
                            f"{self.base_url}{self._session_uri}",
                            headers={"X-Auth-Token": self._token},
                        )
                except Exception as err:
                    logger.warning(
                        "Session cleanup failed on %s: %s", self._session_uri, err
                    )
            await self._session.close()
```

### Interviewer Follow-Up Traps

1. **Healing a Hung BMC Without Interrupting Active GPU Training:** *"A vendor BMC web daemon OOMs and returns HTTP 503 on Redfish while an 8-GPU customer job
   is mid-epoch on the host. Why must automation never default to PDU outlet cycling, and how do you recover OOB access non-disruptively?"* **Answer:** Toggling
   the rack PDU outlet drops the chassis to ACPI `G3` (Mechanical Off), killing the live GPU job. Instead, pause external polling against that BMC and issue an
   in-band cold BMC reset from the host Linux OS over the local Keyboard Controller Style (KCS) interface (or restart `webserver` over OpenBMC SSH), rebooting
   only the AST2600 management controller while host CPUs, PCIe switches, and GPUs continue running uninterrupted.
2. **Mid-Flight Packet Loss During Fleet-Wide BMC Password Rotation:** *"If a rotator updates a BMC password via Redfish `PATCH` and crashes or loses TCP ACK
   before persisting the new secret to Vault, how do you prevent permanent lockout across 50,000 BMCs?"* **Answer:** Maintain a
   **Dual-Account Ping-Pong Scheme (`Admin_A` and `Admin_B`)**: authenticate with `Admin_A`, rotate `Admin_B`, verify a fresh `SessionService` login using
   `Admin_B`, and only then promote `Admin_B` to active primary in the secret store before rotating `Admin_A` on the next cycle.

---

## Chapter 3: GPU Hardware Validation, Factory Burn-In & Silent Data Corruption (SDC) Detection

### 3.1 Automated Day-0 Acceptance & Day-N Cordon/Drain Validation Pipeline

Delivering predictable frontier training and inference performance at scale requires treating GPU health and numerical fidelity as an expiring lease rather than
a one-time factory checkbox. In Nebius's public engineering disclosures (September 2025), achieving
[NVIDIA Exemplar Status on H200 clusters](https://nebius.com/blog/posts/achieving-nvidia-exemplar-status-on-h200-gpus) (>97% benchmark performance, tuned within
95% of NVIDIA reference architecture, and 167,000 GPU-hours MTBF across 3,000 GPUs) relied on a mandatory **three-stage cluster acceptance pipeline** (hardware
burn-in, NVIDIA reference architecture validation, and long-haul stress tests), while
[MLPerf Inference v5.1](https://nebius.com/blog/posts/bare-metal-class-performance-mlperf-inference) single-host submissions demonstrated 1,660 tokens/s offline
and 1,280 tokens/s server on 8-GPU HGX B200 hosts (3x and 4.3x over HGX H200) and 855.82 tokens/s offline / 596.11 tokens/s server on 4-GPU GB200 NVL72 trays (a
3.1x normalized per-chip gain over HGX H200). While Nebius's MLPerf v5.1 blog confirms virtual instances bypass GPU and ConnectX virtualization overhead, it
omits specific internal QEMU/KVM/KubeVirt hypervisor tuning parameters.

Production lifecycle platforms unite **Day-0 Rack Acceptance** with **Day-N Continuous Health Gating** (as implemented in
[Nebius's open-source Soperator](https://docs.nebius.com/slurm-soperator/worker-nodes-health) and `soperator-activechecks` framework) across five sequential
stages before admitting or returning nodes to KubeVirt or Slurm scheduling pools:

1. **Day-0 Stage 1 (Topology, Firmware & Link Enumeration, ~5 mins):** Booted into an isolated diagnostic RAM disk, the agent verifies CPU/RAM capacity and RAM
   bandwidth/latency, checks firmware compliance (`CompareFirmwareObject`), audits PCIe Gen5 speed/width (`LnkSta` vs `LnkCap`), verifies all NVLink lanes (18
   active links at 50 GB/s per GPU on GB200), confirms InfiniBand `ibstat` link rates and P-Keys, and checks `nvidia-imex` daemon readiness.
2. **Day-0 Stage 2 (Extended Component Burn-In & Thermal Soak, 2 to 4 hours):** Runs `dcgmi diag -r 4` alongside sustained 60-minute HPL / dense GEMM thermal
   soak workloads (`sudo nvsm stress-test --force` ~20 minutes after CRU repairs) and CUDA sample checks (`deviceQuery`, `vectorAdd`, `simpleMultiGPU`,
   `p2pBandwidthLatencyTest`) to expose infant-mortality HBM3e cells, VRM droop, cold-plate TIM defects, and PDU/PSU power-rail instabilities.
3. **Day-0 Stage 3 (Hierarchical Interconnect & Reference Validation, 1 to 2 hours):** Runs isolated point-to-point RDMA rail tests (`ib_write_bw` /
   `ib_read_bw`) followed by hierarchical `nccl-tests` (`all_reduce_perf` intra-node -> pairwise 2-node hops -> 4, 8, 16, 32-node Scalable Unit power-of-2
   sweeps -> full-cluster runs, executed both inside and outside Docker containers and with/without InfiniBand).
4. **Day-0 Stage 4 (Long-Haul Reference Training & Deterministic SDC Soak, 12 to 24 hours):** Runs multi-hour distributed training burn-in recipes (such as
   3D-parallel Nemotron-4 or Llama pre-training) paired with deterministic replay checksums to catch load-dependent Silent Data Corruption before customer
   release.
5. **Day-N Continuous Prolog/Epilog & Suspicious Reservation Workflow:** In live clusters, passive telemetry (`dcgm-exporter`, kernel `NVRM: Xid` monitors, and
   upstream Compute hardware maintenance events) runs alongside fast Slurm `Prolog`/`Epilog` checks before and after every job plus scheduled
   `soperator-activechecks` jobs. When a node fails a critical check, automation drains it with reason prefix `[node_problem]` (allowing running jobs to finish
   cleanly unless an uncontained hardware fault forces immediate eviction), moves the node into an isolated **`suspicious` reservation**, and launches the
   extensive hardware diagnostic suite. Passing nodes rejoin the active pool; failing nodes (or nodes receiving an upstream Compute maintenance event mid-test)
   are marked `[hardware_problem]`, drained/recreated at the VM/Kubernetes layer, and routed to bare-metal quarantine and automated RMA.

#### Benchmark Reference Scorecard: Reliability, MLPerf v5.1 & Scale-Up vs. Scale-Out Bandwidth

| Validation Layer / Metric | Platform / Scope | Validated Baseline / Target | Operational Engineering Notes |
| :--- | :--- | :--- | :--- |
| **Cluster Reliability (MTBF)** | Nebius H200 Cluster (3,000 GPUs) | **167,000 GPU-hours** | Achieved via mandatory 3-stage burn-in, NVIDIA ref-arch validation (>97% benchmark), and long-haul soak. |
| **MLPerf v5.1 Llama 3.1 405B (Offline)** | HGX B200 (8x GPU Host) | **1,660 tokens/s** | 3.0x throughput gain over Nebius 8-GPU HGX H200 baseline; direct GPU/ConnectX passthrough. |
| **MLPerf v5.1 Llama 3.1 405B (Server)** | HGX B200 (8x GPU Host) | **1,280 tokens/s** | 4.3x throughput gain over Nebius 8-GPU HGX H200 baseline under interactive server latency bounds. |
| **MLPerf v5.1 Llama 3.1 405B (Offline)** | GB200 NVL72 (4x GPU Compute Tray) | **855.82 tokens/s** | +6.7% over v5.0 best (801.91 tok/s); +54.8% per-host and **3.1x per-chip** gain vs. 8-GPU HGX H200. |
| **MLPerf v5.1 Llama 3.1 405B (Server)** | GB200 NVL72 (4x GPU Compute Tray) | **596.11 tokens/s** | +14.2% over v5.0 best (522.12 tok/s) on a single 2-Grace / 4-Blackwell 1RU compute tray. |
| **NVLink 5 Scale-Up Bandwidth** | B200 / GB200 (Per-GPU Bidir) | **1,800 GB/s** (130 TB/s rack) | 18 NVLink 5 lanes x 50 GB/s per direction (900 GB/s uni / 1.8 TB/s bidir); 2x H200 NVLink 4 (900 GB/s). |
| **Scale-Out RDMA Acceptance (400G)** | HGX H200 / B200 (8x ConnectX-7) | **~368 GB/s `busbw`** (92% of 400 GB/s) | Multi-node MPI `all_reduce_perf` acceptance floor (4.9x slower than a single GPU's NVLink 5 domain). |
| **Scale-Out RDMA Acceptance (800G)** | GB200 / GB300 800G (8-GPU Equiv) | **~736 GB/s `busbw`** (92% of 800 GB/s) | Verify 400G vs 800G NIC speed via `ibstat` first so degraded 800G fabrics never pass a 400G gate. |

### 3.2 Diagnostic Mechanics: DCGM Level 4, Thermal Soak, PCIe Degradation & NCCL BusBW

While `dcgmi diag -r 2` (~2 minutes) and `-r 3` (~10 minutes on an 8-GPU server) suffice for quick operational triage, Day-0 hardware acceptance mandates
**DCGM Level 4 (`dcgmi diag -r 4 --json`, >1 hour)** to sweep full HBM3e frame buffers, PCIe host-device paths, NVLink fabrics, and transient pulse-power
stability alongside a 60-minute concurrent FP8/FP64 HPL or GEMM thermal soak. During the thermal soak, telemetry agents verify that GPU core clocks hold above
rated base clocks with zero thermal throttling flags (`dcgmi dmon -e 150 == 0`), junction temperatures remain below liquid/air thermal thresholds (e.g., <78
degrees C under full 700W H200 or 1,000W+ Blackwell TDP), and 50V power shelves exhibit zero current-imbalance or power-brake events. Simultaneously, host
scripts audit PCIe link negotiation via `lspci -vvv` across all GPUs (`10de:`) and ConnectX NICs (`15b3:`): mechanical riser creep or thermal expansion
frequently causes PCIe Gen5 slots (`32GT/s`) to down-train silently from `Width x16` to `x8` or drop link speed, immediately failing node acceptance (on GB200
trays, GPUs use coherent NVLink-C2C rather than PCIe host x16 slots, while the 4x ConnectX-7/8 NICs still require PCIe link width/speed validation).

Validating GPU fabrics requires understanding how `nccl-tests` computes **bus bandwidth (`busbw`)** from raw **algorithm bandwidth (`algbw` = bytes / time)**
across `n` participating GPUs:

$$\text{busbw}_{\text{AllReduce}} = \text{algbw} \times \frac{2(n - 1)}{n}, \qquad \text{busbw}_{\text{AllGather / ReduceScatter / AllToAll}} = \text{algbw} \times \frac{n - 1}{n}$$

For `n = 8` GPUs, the AllReduce factor is 1.7500; for `n = 72` GPUs in a full GB200 NVL72 rack, it is 1.9722; and for `n = 512` GPUs, it is 1.9961. Engineers
must evaluate plateau `busbw` at large message sizes (1 GiB to 16 GiB) rather than `Avg bus bandwidth` (which averages tiny latency-bound transfers with large
transfers), verify `# Out of bounds values : 0 OK`, and beware of two-node runs mixing ultra-fast NVLink with slower InfiniBand where the single rank-correction
formula can slightly overestimate physical InfiniBand load. On
[Nebius Soperator clusters](https://docs.nebius.com/slurm-soperator/jobs/examples/nccl-all-reduce), multi-node benchmarks tune `NCCL_IB_QPS_PER_CONNECTION=2`
(for ECMP/fat-tree routing entropy), `NCCL_NVLS_ENABLE=1` (NVLink SHARP switch offload), `NCCL_BUFFSIZE=8388608`, and explicit 8-rail `UCX_NET_DEVICES`
(`mlx5_0:1..mlx5_7:1` on H200; `mlx5_4:1..mlx5_11:1` on B200/B300 with `--cpus-per-task` scaled from 16 to 20 and 24). Practitioner acceptance gates (such as
Together AI's 92% target and ClusterMAX power-of-2 sweeps) require >=90% of intra-node/MNNVL NVLink ceiling (e.g., NVIDIA's internal NVKE GB300 2-tray 8-GPU
MNNVL run recorded **840.7 GB/s `busbw`** at 16 GiB with `nvlsRanks 8`, while NVCRE rack benchmarks target >=900 GB/s) and **~92% of scale-out RDMA ceiling**
(**~368 GB/s** on 8x400G ConnectX-7 HGX H100/H200/B200 nodes, or **~736 GB/s** on 800G scale-out configurations). Low multi-node `busbw` (35 to 100 GB/s)
immediately diagnoses TCP socket fallback (`NET/Socket` instead of `Using network IB`), missing InfiniBand P-Keys, or disabled GPUDirect RDMA (`nvidia-peermem`
/ `DMA-BUF` missing or PCIe ACS enabled). Furthermore,
[topology-aware scheduling across Nebius's three-layer InfiniBand hierarchy](https://docs.nebius.com/compute/clusters/gpu/topology) (Fabric Root switches ->
Point of Delivery Core switches -> 32-node Scalable Unit Leaf switches) improves multi-node `all_reduce_perf` throughput by up to **20%**.

### 3.3 NVIDIA Xid Taxonomy, Row Remapping vs. SRAM ECC & Silent Data Corruption (SDC)

Automated Day-N triage correlates kernel `NVRM: Xid` events (and NVSwitch `SXid` events) with InfoROM row-remapping counters and active numerical correctness
audits.

| Xid Code | Hardware / Driver Meaning | NVIDIA Severity & Action Class | Production Fleet Remediation Policy |
| :--- | :--- | :--- | :--- |
| **Xid 13 / 31** | Graphics Engine Exception / GPU MMU Fault (invalid user memory access or allocator bug). | `WARNING` (`restart_app`) | Do not replace hardware on single faults; guide user to `Compute Sanitizer memcheck`; cordon only if repeating across distinct tenant jobs. |
| **Xid 48 (+ 171 / 172)** | **Double Bit ECC (DBE) Error** (`Xid 171` = HBM DRAM; `Xid 172` = SRAM). | `CRITICAL` (`drain` -> `reset_gpu` -> `service_required`) | Cordon immediately; inspect `remapped_rows.failure` and aggregate SRAM UCE count. Reset GPU to activate spare HBM row or RMA if bank/SRAM limits exceeded. |
| **Xid 63 / 64** | **Row-Remapping InfoROM Entry Recorded (`63`) / InfoROM Recording Failed (`64`)**. | `INFO` (`63`) / `CRITICAL` (`64`) | `63`: schedule post-job `nvidia-smi -r` to commit hardware row remap (required before incoming live VM migration). `64`: cordon and file RMA ticket. |
| **Xid 74 / 144-150** | **NVLink Faults:** Legacy `74` or granular `144` (SAW), `145` (RLW), `146` (TLW), `147` (TREX), `148` (NVLPW_CTRL), `149` (NETIR link down subcodes), `150` (MSE). | `CRITICAL` if `Fatal` (`reset_gpu` -> `service_required`); `WARNING` if `Nonfatal` | ~95% of `Fatal` Xid 144-150 rows recover via GPU reset; correlate with NVSwitch `SXid` logs to isolate GPU vs switch tray / backplane cable faults. |
| **Xid 79** | **GPU Has Fallen Off the Bus:** Host PCIe root complex lost electrical/protocol contact with GPU. | `CRITICAL` (`drain` -> cold power cycle -> `service_required`) | Software reset fails on a missing PCIe endpoint; drain node and issue BMC auxiliary power cycle (`RF_AUX_PWR_CYCLE`). RMA motherboard/tray if missing post-POST or >=2 events in 24h. |
| **Xid 94 / 95** | **Contained ECC Error (`94`)** vs **Uncontained ECC Error (`95`)**. | `WARNING` (`94`) / `CRITICAL` (`95`) | `94`: affected process terminated cleanly, sibling workloads safe until scheduled reset. `95`: containment failed; immediately fence node and force GPU/OS reset. |
| **Xid 119 / 120** | **GSP RPC Timeout (`119`, hang) / GSP Error (`120`, crash)** in GPU System Processor firmware. | `CRITICAL` (`drain` -> `reset_gpu` -> `service_required`) | Collect `nvidia-bug-report.sh --safe-mode --extra-system-data` prior to reset/reboot; verify driver/vGPU fixes (e.g., 550.144.03+ / vGPU 16.6+) and RMA if recurring. |
| **Xid 121 / 159** | **C2C Link Corrected Error (`121`) / CHI Non-Data Error (`159`)** on Grace coherent bus. | `INFO` (`121`) / `CRITICAL` (`159`) | Track `121` error rates for Grace-GPU package margin loss; immediately drain, power-cycle, and RMA tray if `159` persists. |
| **Xid 154** | **GPU Recovery Action Changed:** Companion message stating `None`, `GPU Reset`, or `Node Reboot Required`. | `INFO` (Derived action pointer) | Follow the accompanying primary Xid + `Xid 154` recovery directive; on GB200, retry `nvidia-smi -r` once to bypass the known 0.006% (1-in-17,000) incomplete NVLink reset bug. |

Starting with Ampere and continuing on Hopper (H200) and Blackwell (B200/GB200), NVIDIA replaced legacy Volta permanent software page retirement with
**Hardware Row Remapping** paired with temporary **Dynamic Page Offlining**. When an HBM DRAM error occurs (`Xid 48` + `Xid 171`), dynamic page offlining
prevents new allocations from landing on the damaged OS page, InfoROM logs a remap entry (`Xid 63` / `Xid 160`), and `remapped_rows.pending` flips to `Yes`.
Upon the next GPU reset (`nvidia-smi -r`), hardware permanently substitutes one of 8 reserved spare rows in that HBM bank (across ~640 banks, up to 512 total
uncorrectable remaps) and reclaims the offlined page without leaving holes in physical memory. By contrast, on-die **SRAM** (caches, register files, copy
engines, SEC2-RISC-V; flagged by `Xid 172`) has no row-remapper spare banks. Per NVIDIA's official RMA thresholds (exposed in-band via NVML and out-of-band via
SMBPBI opcodes `0x1E` and `0x20`), automated RMA ticketing triggers immediately when **`remapped_rows.failure == Yes`** (caused by exhausting all 8 spare rows
in any single HBM bank so its bucketized count hits `None`, a second UCE on an already-remapped row, or exceeding 512 total UCE remaps) **or** when
**aggregate SRAM uncorrectable errors exceed 4**.

Hardware **Silent Data Corruption (SDC)** poses an orthogonal hazard: marginal or aging multiply-accumulate lanes inside Tensor Cores lack arithmetic ECC,
allowing voltage droop, high temperature, or specific FP8/FP16 bit patterns to produce plausible-looking wrong floats with **zero Xid messages** and clean DCGM
counters. Fault-injection research (April 2026) shows forward-output and backward-input-gradient faults propagate locally before cross-rank averaging can dilute
them by `1/N`, pushing 95th-percentile model perplexity from 28.58 to 192.4 without crashing the run, while
[AWS SageMaker HyperPod SDC benchmarks](https://aws.amazon.com/blogs/machine-learning/detecting-and-recovering-from-silent-data-corruption-on-amazon-sagemaker-hyperpod/)
showed statistical gradient-norm Median Absolute Deviation (MAD) filters fail because healthy DDP variance spans >1,240 MADs whereas severe finite tensor
corruptions score <6.9 MADs. Effective fleet SDC defense therefore combines periodic out-of-job **deterministic golden GEMM hash checks** during
burn-in/active-checks with three lightweight **in-job active checks**:

1. **Pre-AllReduce Non-Finite (`NaN`/`Inf`) Local Gradient Check:** Names the exact failing rank before collective reduction poisons sibling GPUs.
2. **Ring Replay Audits:** On scheduled audit steps, Rank `me` recomputes the micro-batch of Rank `(me + offset) mod n` on a different physical server using
   deterministic GEMM kernels and compares compact tensor fingerprints.
3. **Post-Optimizer Weight Fingerprint Majority Voting:** Compares parameter weight hashes across data-parallel replicas prior to checkpoint writes.

If a single ring audit mismatches, an automated **3-node `confirm` triangulation** re-evaluates the target micro-batch on a third physical node to isolate
persistent target SDC vs transient upset vs replayer fault, immediately cordoning the faulty server and rolling back to the last verified checkpoint.

```python
from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class GpuHealthRecord:
    server_id: str
    gpu_uuid: str
    pci_bus_id: str
    lnk_cap_speed_gts: int
    lnk_sta_speed_gts: int
    lnk_cap_width: int
    lnk_sta_width: int
    expected_nvlinks: int
    active_nvlinks: int
    remapped_rows_pending: bool
    remapped_rows_failure: bool
    exhausted_hbm_banks: int
    sram_uce_aggregate: int
    xid_counts_24h: Dict[int, int]
    fatal_nvlink_xids_24h: int
    confirmed_sdc_fault: bool


def evaluate_automated_rma_policy(rec: GpuHealthRecord) -> Tuple[str, str]:
    """Maps NVIDIA RMA policy, PCIe/NVLink health, and SDC triangulation to fleet actions."""
    if rec.confirmed_sdc_fault:
        return (
            "QUARANTINE_AND_RMA",
            f"Confirmed Tensor Core SDC fault on {rec.gpu_uuid}",
        )
    if rec.remapped_rows_failure or rec.exhausted_hbm_banks > 0:
        return ("QUARANTINE_AND_RMA", f"HBM row-remapper exhausted on {rec.gpu_uuid}")
    if rec.sram_uce_aggregate > 4:
        return (
            "QUARANTINE_AND_RMA",
            f"Aggregate SRAM UCE ({rec.sram_uce_aggregate} > 4) on {rec.gpu_uuid}",
        )
    if rec.xid_counts_24h.get(64, 0) > 0 or rec.xid_counts_24h.get(142, 0) > 0:
        return (
            "QUARANTINE_AND_RMA",
            f"Unrecoverable InfoROM/NVENC Xid on {rec.gpu_uuid}",
        )
    if rec.xid_counts_24h.get(79, 0) >= 2:
        return (
            "QUARANTINE_AND_RMA",
            f"Recurring Xid 79 PCIe bus drop on {rec.pci_bus_id}",
        )

    if rec.xid_counts_24h.get(79, 0) == 1:
        return (
            "DRAIN_AND_AUX_POWER_CYCLE",
            f"Single Xid 79 bus drop on {rec.pci_bus_id}",
        )
    if (rec.lnk_sta_speed_gts < rec.lnk_cap_speed_gts) or (
        rec.lnk_sta_width < rec.lnk_cap_width
    ):
        return (
            "DRAIN_AND_AUX_POWER_CYCLE",
            f"PCIe degraded ({rec.lnk_sta_speed_gts}GT/s x{rec.lnk_sta_width} vs "
            f"{rec.lnk_cap_speed_gts}GT/s x{rec.lnk_cap_width})",
        )

    if (
        rec.remapped_rows_pending
        or rec.xid_counts_24h.get(95, 0) > 0
        or rec.xid_counts_24h.get(119, 0) > 0
        or rec.xid_counts_24h.get(120, 0) > 0
        or rec.fatal_nvlink_xids_24h > 0
        or rec.active_nvlinks < rec.expected_nvlinks
    ):
        return (
            "DRAIN_GPU_RESET_AND_EXTENSIVE_CHECK",
            f"Recoverable fault/pending remap on {rec.gpu_uuid}",
        )

    return ("HEALTHY", "All DCGM, ECC, PCIe, NVLink, and SDC invariants nominal")
```

### Interviewer Follow-Up Traps

1. **HBM Row Remapping vs. On-Die SRAM Uncorrectable ECC:** *"Both `Xid 171` and `Xid 172` accompany `Xid 48` Double-Bit ECC events. Why does one usually
   recover cleanly after `nvidia-smi -r` while >4 occurrences of the other force immediate hardware RMA?"* **Answer:** `Xid 171` indicates HBM DRAM bank errors,
   where hardware dynamically offlines the 4 KB/64 KB page and permanently substitutes one of 8 reserved spare rows per HBM bank upon the next GPU reset
   (`remapped_rows.failure == Yes` triggers only if a bank exhausts all 8 spares or total UCE remaps exceed 512). `Xid 172` hits on-die **SRAM** (L1/L2 caches,
   register files, copy engines), which lacks row-remapper spare banks; per NVIDIA RMA thresholds, aggregate SRAM UCE > 4 mandates immediate quarantine and RMA.
2. **Why Gradient-Norm Outlier Filters Miss Silent Data Corruption:**
   *"Why can't you catch Tensor Core Silent Data Corruption cheaply by rejecting ranks whose DDP gradient norm exceeds 5 Median Absolute Deviations (MADs)?"*
   **Answer:** Marginal Tensor Core MAC lanes lack arithmetic ECC and emit plausible finite floats that corrupt perplexity without spiking `NaN`/`Inf` or
   exceeding natural DDP gradient-norm variance (which spans >1,240 MADs in healthy runs while severe finite corruptions score <6.9 MADs). Reliable detection
   requires deterministic golden GEMM hashes out-of-job plus periodic **Ring Replay** micro-batch audits with **3-node triangulation** in-job.

---

## Chapter 4: ARM64 in Production GPU Clusters (NVIDIA Grace Hopper & Grace Blackwell GB200)

### 4.1 AArch64 Exception Levels (EL0-EL3), UEFI + ACPI/SBSA & GB200 NVL72 Failure Domains

Supporting ARM64 (NVIDIA Grace Hopper GH200, Grace Blackwell GB200, and GB300) alongside x86_64 HGX servers requires adapting kernel, hypervisor, and
rack-management tooling to AArch64 hardware privilege and boot standards. AArch64 replaces x86 protection rings and SMM with four strict
**Exception Levels (`EL0-EL3`)**:

* `EL0`: Unprivileged user-space workloads (PyTorch, NCCL, containers).
* `EL1`: Linux host or guest OS kernel privilege.
* `EL2`: KVM hypervisor execution (`kvm-arm.mode=` / `kvm.mode=protected`), with Armv9 Realm Management Monitor (`RMM`) validating host page-size support when
  confidential realms are enabled.
* `EL3`: ARM Trusted Firmware (ATF) Secure Monitor firmware managing platform power and hardware error trapping.

Unlike embedded ARM boards that depend on static board-specific **DeviceTree (`.dtb`)** blobs, datacenter Grace servers comply with the
**ARM Server Base System Architecture (SBSA)**, booting standard **UEFI** firmware and dynamically enumerating CPUs, caches, NUMA proximity domains, and IO
topologies via standard **ACPI tables** (`MADT`, `PPTT`, `SRAT`, `SLIT`, `DSDT`), keeping network boot and hardware discovery consistent with x86_64 enterprise
flows.

#### Architecture Diagram: GB200 NVL72 Rack Topology, NVLink-C2C & External NVSwitch Fabric

```text
+---------------------------------------------------------------------------------------------------+
| NVIDIA GB200 NVL72 Rack (~120 kW, 50V DC, Liquid Cooled)                                          |
|                                                                                                   |
| 18x 1RU Compute Trays (36 Grace CPUs, 72 Blackwell GPUs, 13.4 TB HBM3e, 4x ConnectX-7/8 per tray)|
| +-----------------------------------------------------------------------------------------------+ |
| | Compute Tray [i] (Independent OS + nvidia-imex TCP/gRPC Memory Export/Import Daemon)          | |
| | +----------------------+  NVLink-C2C (900 GB/s)  +------------------------------------------+ | |
| | | Grace CPU 0 (LPDDR5X)| <---------------------> | Blackwell GPU 0 & GPU 1 (HBM3e)          | | |
| | | Grace CPU 1 (LPDDR5X)| <---------------------> | Blackwell GPU 2 & GPU 3 (HBM3e)          | | |
| | +----------------------+                         +--------------------+---------------------+ | |
| | [Zero Direct Intra-Tray GPU-to-GPU NVLink Traces]                     | 18x NVLink 5 / GPU    | |
| +-----------------------------------------------------------------------|-----------------------+ |
|                                                                         | (1,296 Links Total via  |
|                                                                         v  4 Copper Cartridges)   |
| 9x 1RU NVSwitch Trays (2 NVSwitch ASICs x 72 Ports = 144 Ports/Tray; 130 TB/s Aggregate NVLink)   |
| +-----------------------------------------------------------------------------------------------+ |
| | Runs NVOS 2.0+, Fabric Manager (FM), NVLSM, and 1 Leader Tray hosting NMX-C Control Plane     | |
| | Routing: Each GPU distributes 2 NVLink 5 lanes (50 GB/s each) to every one of the 9 switches  | |
| +-----------------------------------------------------------------------------------------------+ |
+---------------------------------------------------------------------------------------------------+
```

At the rack level, [NVIDIA IMEX documentation](https://docs.nvidia.com/multi-node-nvlink-systems/imex-guide/overview.html) and
[GB200 Day-2 operational analyses](https://gpusmith.com/articles/en/gb200-nvl72-day-2-operations-failure-domains) show how **GB200 NVL72** transforms bare-metal
blast radii: 18x 1RU liquid-cooled compute trays (each with 2 Grace CPUs, 4 Blackwell GPUs, and its own OS instance, totaling 13.4 TB of HBM3e per rack) have
**zero internal GPU-to-GPU NVLink traces**. Instead, all 18 NVLink 5 lanes per GPU traverse 4 passive copper backplane cartridges (>5,000 cables) into 9x 1RU
NVSwitch trays (2 NVSwitch ASICs x 72 ports = 144 ports/tray; 1,296 rack ports delivering 130 TB/s aggregate bandwidth) running `NVOS 2.0+`, Fabric Manager,
NVLink Subnet Manager (`NVLSM`), and a single leader **`NMX-C`** controller. Across OS instances, the **`nvidia-imex`** TCP/gRPC daemon orchestrates GPU P2P
memory export/import. Fleet controllers must enforce four rack-specific invariants:

1. **Explicit IMEX Health & Timeout Enforcement:** Set `IMEX_NODE_DISCONNECTED_GRACE_TIME` so crashed trays invalidate imported memory cleanly instead of
   hanging gang jobs indefinitely, and check `nvidia-imex` explicitly because Kubernetes DRA `ComputeDomain` `Ready` status does not verify host IMEX daemon
   health.
2. **Logical Out-For-Repair (`OFR`) Tray Isolation:** Isolate faulty compute trays into `OFR` partitions (`RemoveGpusFromPartition(..., reroute=false)`) without
   taking down the whole rack, and release active CUDA multicast teams before partition edits.
3. **Switch-Tray Resiliency & SHARP Reset Guards:** Account for switch-tray resiliency where NVOS 2.x tolerates losing 1 non-`NMX-C` switch tray by restarting
   jobs at ~8/9th (~89%) `DEGRADED_BANDWIDTH`, whereas losing the `NMX-C` leader tray or rebooting switch trays while an NVLink SHARP job runs drops the rack
   domain (and can force a rack power cycle if GPUs hit GSP timeouts).
4. **3D-Parallel Topology Rank Placement:** Map 3D parallelism (`TP=8` across 2 trays inside 1 rack, `DP=4` inside the same NVLink rack for fast gradient
   AllReduce, and low-bandwidth `PP=4` point-to-point stages across racks) via Slurm's block topology plugin (`--segment`).

### 4.2 4KB vs. 64KB Kernel Page Size Pitfalls, SMMU & NVLink-C2C Coherent Memory

Configuring the AArch64 Linux kernel page size (`CONFIG_ARM64_4K_PAGES=y` vs `CONFIG_ARM64_64K_PAGES=y`) creates an acute trade-off between raw AI memory
efficiency and container/VM compatibility.

| Engineering Dimension | 4KB Page Granule (`CONFIG_ARM64_4K_PAGES`) | 64KB Page Granule (`CONFIG_ARM64_64K_PAGES`, `-nvidia-64k`) |
| :--- | :--- | :--- |
| **TLB Reach & LLM Performance** | Deeper page tables (4+ levels) and higher TLB miss overhead across multi-hundred-GB unified workspaces. | **NVIDIA-recommended default for Grace bare-metal AI** (e.g., Ubuntu `7.0.0-1018-nvidia-64k`): up to 3 page-table levels, fewer page faults, higher TLB hit rate. |
| **Transparent Huge Pages (THP)** | Standard `2MB` and `1GB` hugepage sizes (`1GB/2MB/4KB` hierarchy). | Default THP leaps to **`512MB`** (`512MB/64KB`), risking severe memory bloat; requires Linux `>= 6.9` **2MB multi-size THP (`mTHP`)** and `CONFIG_PAGE_BLOCK_MAX_ORDER=5`. |
| **Container & Allocator Compatibility** | **Universal compatibility** with standard multi-arch OCI images compiled assuming 4,096-byte pages. | **Breaks 4KB-assuming binaries:** `jemalloc` builds hardcoded to 4KB (e.g., ArangoDB `#22177` on Grace GB300) crash with `Unsupported system page size`, and unaligned `mmap`/ELF segments fault with `SIGBUS`. |
| **KubeVirt / KVM & IOMMU (SMMU)** | **Required for standard 4KB Guest VMs:** Host physical page boundaries match 4KB guest kernels cleanly for KVM and VFIO passthrough. | **Incompatible with 4KB Guest VMs:** VFIO device passthrough and KVM cannot cleanly map 64KB host physical pages into 4KB-granule guest OS boundaries without translation mismatches. |

To serve both bare-metal AI labs and virtualized cloud tenants without compromise, the lifecycle state machine provisions **two distinct Grace host images**:
bare-metal Slurm and NVKE training pools boot the **`64KB` kernel (`-nvidia-64k`)** with `512MB` THP disabled and `2MB mTHP` enabled, whereas multi-tenant
KubeVirt hypervisors boot the **`4KB` kernel** so standard 4KB Linux guest VMs receive zero-overhead VFIO GPU and NIC passthrough. On the IOMMU datapath, ARM
platforms use the **System Memory Management Unit (SMMU)** in place of Intel's DMAR;
[NVIDIA's Grace OS tuning documentation](https://docs.nvidia.com/dccpu/grace-perf-tuning-guide/os-settings.html) recommends setting `iommu.passthrough=1` on the
kernel command line to bypass DMA translation overhead, alongside disabling `libvirtd`'s default `virbr0` bridge on bare metal or using direct NIC passthrough /
SR-IOV for VMs (NVIDIA's public OS settings guide omits deeper register-level SMMUv3 and PCIe ATS tuning parameters).

Across **NVLink-C2C** (providing 900 GB/s bidirectional hardware cache coherency between Grace LPDDR5X and Hopper/Blackwell HBM3e), engineers must manage two
operating modes in NVIDIA's driver:

* **NUMA Mode (Bare-Metal Default):** Linux onlines GPU HBM3e as CPU-less system NUMA nodes, enabling unified virtual addressing, zero-copy spillover
  (`numactl --cpunodebind=0 --membind=0,1`), and direct InfiniBand RDMA buffer placement without `cudaMemcpy` PCIe staging.
* **CDMM Mode (Coherent Driver-Based Memory Management - Recommended for Kubernetes):** Prevents OS NUMA-onlining of GPU HBM so GPU memory does not inflate
  total host RAM reported to `kubelet` or attract unexpected CPU memory migrations during short host memory pressure spikes.
* **Mandatory Grace Kernel Guardrails:** Enforce **`kernel.numa_balancing = 0`** (`numa_balancing=disable`, preventing Linux AutoNUMA page-migration faults from
  thrashing GPU performance) and **`init_on_alloc=0`** (preventing kernel page-zeroing on allocation from stalling `cudaMalloc()`).

### 4.3 Weak Memory Ordering Bugs & Native Multi-Arch CI/CD Pipelines

Porting native C++, Rust, or Python C-extensions from x86_64 to Grace ARM64 exposes subtle concurrency bugs rooted in CPU memory consistency models. Because
x86_64 implements **Total Store Order (TSO)**, hardware preserves store-to-store and load-to-load ordering automatically, hiding bugs in lock-free queues or
shared-memory telemetry buffers that publish pointers using plain variables or `memory_order_relaxed`. **AArch64 uses a weakly ordered memory model** that
freely reorders independent memory reads and writes across cores unless explicit barrier instructions (`DMB`, `DSB`, `ISB`) or acquire/release atomics (`LDAR`
Load-Acquire / `STLR` Store-Release) are emitted. All native fleet agents and Python extensions must therefore pair `memory_order_release` stores with
`memory_order_acquire` loads and run automated sanitizers (`ASan`, `MSan`, `TSan`) during CI:

```cpp
#include <atomic>
#include <cstdint>
#include <cstring>

struct alignas(64) SharedMetricFrame {
    std::atomic<uint64_t> epoch{0};
    double gpu_power_watts{0.0};
    uint32_t xid_last_code{0};
};

// Writer on Grace ARM64 Core 0: emits AArch64 STLR (Store-Release)
inline void write_frame(SharedMetricFrame& f, uint64_t next_epoch, double watts, uint32_t xid) noexcept {
    f.gpu_power_watts = watts;
    f.xid_last_code = xid;
    f.epoch.store(next_epoch, std::memory_order_release);
}

// Reader on Grace ARM64 Core 1: emits AArch64 LDAR (Load-Acquire)
inline bool read_frame(const SharedMetricFrame& f, uint64_t expected_epoch, double& watts, uint32_t& xid) noexcept {
    if (f.epoch.load(std::memory_order_acquire) != expected_epoch) {
        return false;
    }
    watts = f.gpu_power_watts;
    xid = f.xid_last_code;
    return true;
}
```

For multi-arch CI/CD (`linux/amd64` and `linux/arm64`), building ARM64 OCI containers, Python wheels, and `squashfs` OS images under QEMU user-mode emulation
(`qemu-user-static`) on x86_64 runners incurs a **10x to 30x build-time penalty** and fails to surface 64KB page-alignment faults (`jemalloc` / `mmap`) before
production. Production CI pipelines cross-compile Go binaries (`GOOS=linux GOARCH=arm64`) and dispatch C++/Rust builds, container packaging, and integration
tests directly onto **native bare-metal ARM64 CI runners** running both 4KB and 64KB kernels, publishing unified multi-arch OCI manifest lists.

### Interviewer Follow-Up Traps

1. **64KB Grace Host Kernel vs. 4KB KubeVirt Guest VMs:** *"NVIDIA recommends the `-nvidia-64k` (`CONFIG_ARM64_64K_PAGES`) kernel for Grace Blackwell bare-metal
   training. Why can't you boot your KubeVirt hypervisor nodes on `-nvidia-64k` when serving standard Ubuntu multi-tenant VMs?"* **Answer:** Standard multi-arch
   Linux guest images and allocators (`jemalloc`) assume 4KB (`4096`-byte) page alignment; KVM Stage-2 translation and VFIO/IOMMUFD passthrough cannot cleanly
   map 64KB host physical page granules into 4KB guest physical boundaries without translation mismatches, and 64KB kernels default to `512MB` THP unless
   `2MB mTHP` is configured. Fleet controllers must maintain dual Grace boot profiles: `4KB` for KubeVirt hypervisors and `64KB` (+ `2MB mTHP`,
   `numa_balancing=0`, `init_on_alloc=0`) for bare-metal Slurm pools.
2. **Kubernetes DRA `ComputeDomain` Ready While Multi-Node NVLink Hangs:** *"On a GB200 NVL72 rack, Kubernetes reports the `ComputeDomain` CRD is `Ready` and
   all 4-GPU trays pass `nvidia-smi`, yet cross-tray NCCL collectives hang at startup. What daemon is out of sync?"* **Answer:** Kubernetes DRA `ComputeDomain`
   readiness does not verify the host-level **`nvidia-imex`** TCP/gRPC memory export/import daemon or `IMEX_NODE_DISCONNECTED_GRACE_TIME` alignment across all
   participating trays in the NVLink partition.

---

## Chapter 5: Designing NoSQL & Distributed State Stores for Hardware Lifecycle Orchestration

### 5.1 Distributed Store Selection: Document/Wide-Column NoSQL vs. Raft KV vs. YDB NewSQL

Tracking 50,000 physical servers (~2 KiB/row), 400,000 GPUs (~4 KiB/row), ~450,000 management and RDMA NIC ports (~1 KiB/row), rack/SU/POD topologies, burn-in
leases, and maintenance locks occupies roughly **2.1 GiB of hot unreplicated state** (~6.3 GiB triple-replicated across three availability zones), alongside
high-rate append-only telemetry and state-transition audit streams. While no independent third-party benchmark compares DynamoDB, ScyllaDB, MongoDB, etcd, and
YDB on identical 50,000-node bare-metal lifecycle workloads, their documented consistency, indexing, and locking architectures establish clear selection
boundaries.

| Storage Class & Engines | Data & Index Model | Consistency & Locking Semantics | Fit & Failure Modes at 50k Servers / 400k GPUs |
| :--- | :--- | :--- | :--- |
| **Document & Wide-Column NoSQL** (DynamoDB, MongoDB, ScyllaDB) | Partitioned JSON documents or wide rows; Global Secondary Indexes (typically async). | Tunable eventual consistency (`LOCAL_QUORUM`), single-item conditional writes, or high-latency Paxos LWTs; cross-partition ACID either absent or costly. | Ideal for high-rate DCGM/audit event ingestion, but eventual GSI lag risks serving stale boot profiles on rapid MAC lookups, and multi-entity updates (1 server + 8 GPUs + rack lock) risk partial-failure drift. |
| **Distributed Raft KV** (`etcd`, `Consul`) | Flat hierarchical keyspace with prefix scans; no secondary indexes. | Linearizable single-Raft-group consensus; native TTL leases, ephemeral watches, and monotonic key revisions. | Excellent for small cluster coordination, but **hard-capped at 2 to 8 GiB total DB size**; 400,000 GPU health updates plus thousands of watch streams overload the single Raft leader. |
| **Distributed NewSQL + Coordination** (**YDB**, Google Spanner) | Sharded relational/document tables (`JsonDocument`), `GLOBAL UNIQUE SYNC` & `GLOBAL ASYNC` indexes with `COVER` columns. | **Strict Serializable ACID** across DataShards via MVCC snapshots + OCC range locks, paired with native **YDB Coordination Service** semaphores. | **Optimal Control-Plane Core:** Keeps 6.3 GiB hot state in RAM across auto-split tablets, guarantees strongly consistent `O(1)` MAC boot lookups, and scales audit tables horizontally. |

Designing atop **[YDB](https://ydb.tech/docs/en/contributor/distributed-storage)** leverages both its distributed storage failure model and its
[DataShard transaction engine](https://ydb.tech/docs/en/contributor/datashard-locks-and-change-visibility). Beneath YDB tablets, immutable binary blobs (1 byte
to 10 MB, keyed by a 192-bit `BlobId` `[TabletId:Generation:Step:Channel:Cookie:BlobSize:PartId]`) route via per-node **DS proxy** and `BS_QUEUE` actors onto
**VDisks** (`VDISK[GroupId:GroupGeneration:FailRealm:FailDomain:VDisk]`) backed by raw NVMe **PDisks** (`NodeId:PDiskId`). Single-datacenter pools deploy
**`block-4-2`** erasure coding across >=9 fail domains (4 data disks, 2 parity disks, and 2 **handoff disks** that absorb writes during transient node outages,
with automatic VDisk reconfiguration starting 1 hour after hardware failure and completing in ~1 hour on NVMe), while global control planes deploy
**`mirror-3-dc`** across 3 datacenters (`3 x >=4` fail domains). Above storage, YDB DataShards serve read-only queries from lock-free global MVCC snapshots and
enforce **Serializable Isolation** on read-write transactions via Optimistic Concurrency Control (`SetLock` range locks tracked by tablet `Generation` and
`Counter` in `/sys/locks`, broken via `BreakLocks` on conflicting commits with `"transaction locks invalidated"`). Two YDB engineering constraints shape
controller design:

1. **Per-Shard Lock Ceiling (`~10,000` locks):** `/sys/locks` is hard-limited to ~10,000 locks per DataShard, so fleet-wide reconciler scans must execute under
   `QuerySnapshotReadOnly()` rather than holding open read-write transactions.
2. **Read-First Blind-Write Rule:** Issuing an uncommitted write followed by subsequent reads inside the same `LockTxId` creates a persistent `LocalDB` write
   lock that forces subsequent DataShard writes from fast **blind writes** into slower read-before-write checks. Every state-transition transaction therefore
   performs **all reads upfront and commits all `UPDATE`/`UPSERT` writes as a single final batch**.

### 5.2 Lifecycle State Machine, Reconciliation vs. Durable Workflows & YDB YQL Schema

Production fleet orchestration separates **level-triggered reconciliation** from **durable step workflows (such as Temporal)**. A level-triggered reconciler
continuously compares `desired_state` against `lifecycle_state` across all 50,000 servers, making recovery idempotent and self-healing if an event is dropped.
However, multi-hour imperative procedures with non-idempotent external side effects (such as sequencing Supermicro HMC -> BIOS -> BMC updates with 3-minute AC
stabilization waits, waiting 14 minutes for GB200 switch trays to cold-boot, or orchestrating a multi-node `nccl-tests` burn-in job) belong inside
**durable Temporal workflows** invoked by the reconciler while holding an active lease. Each Temporal activity heartbeats its lease and passes the current
**fencing token** downstream; when the workflow completes or fails, it writes the terminal observation back to YDB so the reconciler advances the top-level
state machine.

| Server State | Dynamic iPXE Boot Profile | Allowed Target States | Entry Preconditions & Operational Invariants |
| :--- | :--- | :--- | :--- |
| **`DISCOVERED`** | `ramdisk-hw-inventory` | `FIRMWARE_SYNC`, `CORDONED` | Auto-registered via ToR DHCP Option 82 / DHCPv6 Options 18 & 37; SMBIOS, NIC MACs, BMC IP, and GPUs recorded. |
| **`FIRMWARE_SYNC`** | `ramdisk-fw-stage` or OOB Redfish | `BURN_IN`, `CORDONED` | `CompareFirmwareObject` audits HMC/BIOS/BMC/NIC/VBIOS; stages dual-bank updates and updates expected TPM `PCR 0/2` digests. |
| **`BURN_IN`** | `ramdisk-burnin-cuda` | `READY_POOL`, `CORDONED` | Exclusive burn-in lease active; runs `dcgmi diag -r 4`, 60m HPL thermal soak, `ib_write_bw`, `all_reduce_perf`, and golden GEMM SDC checks. |
| **`READY_POOL`** | `standby-warm-boot` | `PROVISIONING`, `BURN_IN`, `CORDONED`, `MAINTENANCE` | Healthy spare pool (`correctness_lease_expires_at > NOW()`); local NVMe wiped; zero pending HBM row remaps (`remapped_rows.pending == false`). |
| **`PROVISIONING`** | `host-kubevirt-4k` or `host-slurm-64k` | `ALLOCATED`, `CORDONED` | Configures IB P-Key and ToR VLANs, starts `nvidia-imex`, and validates signed TPM 2.0 Measured Boot quote before releasing join credentials. |
| **`ALLOCATED`** | Local OS Guard (blocks unexpected PXE) | `DRAINING`, `CORDONED` | **Customer Live Workload:** Rack Redfish Proxy rejects automated `ForceOff`/`ForceRestart` calls unless `DRAINING` completes or tenant initiates reboot. |
| **`DRAINING`** | Unchanged during workload evacuation | `BURN_IN`, `FIRMWARE_SYNC`, `CORDONED`, `MAINTENANCE` | Triggered by `[node_problem]`, expiring SDC correctness lease, or Compute maintenance event; awaits Slurm job completion or VM drain. |
| **`CORDONED`** | `ramdisk-forensic-diag` | `BURN_IN`, `MAINTENANCE`, `DECOMMISSIONED` | Placed in `suspicious` / quarantine VLAN; collects `nvidia-bug-report.sh`, runs GPU reset + extensive checks, or files `[hardware_problem]` RMA. |
| **`MAINTENANCE`** | Powered Off / Technician Lock | `FIRMWARE_SYNC`, `DECOMMISSIONED` | Exclusive technician maintenance lock held; GB200 tray isolated in `OFR` partition (`RemoveGpusFromPartition`); automated power actions blocked. |
| **`DECOMMISSIONED`** | Rejected at DHCP / HTTP Boot | Terminal State | NVMe cryptographic erase + TPM clear verified; rack elevation and IPAM records retired. |

The **YDB YQL** schema below implements exact [YDB secondary index syntax](https://ydb.tech/docs/en/yql/reference/syntax/create_table/secondary_index):
`GLOBAL UNIQUE SYNC` secondary indexes (omitting `USING`, as required for unique indexes in YDB) with `COVER` columns allow the iPXE HTTP Boot server to resolve
boot profiles from a NIC MAC address in a single index read without touching the base table, while `GLOBAL ASYNC` indexes support fleet pool scheduling without
adding distributed transaction overhead to state updates:

```sql
CREATE TABLE `fleet/servers` (
    datacenter Utf8 NOT NULL,
    pod_id Utf8 NOT NULL,
    su_id Utf8 NOT NULL,
    rack_id Utf8 NOT NULL,
    server_id Utf8 NOT NULL,
    tray_type Utf8 NOT NULL,
    cpu_arch Utf8 NOT NULL,
    kernel_page_profile Utf8 NOT NULL,
    bmc_ip Utf8 NOT NULL,
    hmc_ip Utf8,
    primary_boot_mac Utf8 NOT NULL,
    tor_switch_port_id Utf8 NOT NULL,
    imex_domain_id Utf8,
    desired_state Utf8 NOT NULL,
    lifecycle_state Utf8 NOT NULL,
    active_boot_profile Utf8 NOT NULL,
    tenant_allocation_id Utf8,
    maintenance_locked Bool NOT NULL,
    correctness_lease_expires_at Timestamp,
    occ_version Uint64 NOT NULL,
    last_fencing_token Uint64 NOT NULL,
    updated_at Timestamp NOT NULL,

    INDEX idx_boot_mac GLOBAL UNIQUE SYNC
        ON (primary_boot_mac)
        COVER (lifecycle_state, active_boot_profile, cpu_arch, kernel_page_profile),

    INDEX idx_tor_port GLOBAL UNIQUE SYNC
        ON (tor_switch_port_id)
        COVER (server_id, lifecycle_state, bmc_ip),

    INDEX idx_pool_state GLOBAL ASYNC
        ON (datacenter, lifecycle_state, tray_type, kernel_page_profile)
        COVER (su_id, rack_id, correctness_lease_expires_at, occ_version),

    PRIMARY KEY (datacenter, rack_id, server_id)
) WITH (
    STORE = ROW,
    AUTO_PARTITIONING_BY_SIZE = ENABLED,
    AUTO_PARTITIONING_PARTITION_SIZE_MB = 512,
    AUTO_PARTITIONING_MIN_PARTITIONS_COUNT = 16
);

CREATE TABLE `fleet/gpus` (
    server_id Utf8 NOT NULL,
    gpu_index Uint32 NOT NULL,
    gpu_uuid Utf8 NOT NULL,
    pci_bus_id Utf8 NOT NULL,
    model Utf8 NOT NULL,
    vbios_version Utf8 NOT NULL,
    health_status Utf8 NOT NULL,
    lnk_sta_speed_gts Uint32 NOT NULL,
    lnk_sta_width Uint32 NOT NULL,
    nvlink_active_links Uint32 NOT NULL,
    remapped_rows_correctable Uint32 NOT NULL,
    remapped_rows_uncorrectable Uint32 NOT NULL,
    remapped_rows_pending Bool NOT NULL,
    remapped_rows_failure Bool NOT NULL,
    sram_uce_aggregate Uint32 NOT NULL,
    recent_xid_summary JsonDocument,
    last_burnin_pass_at Timestamp,

    INDEX idx_gpu_uuid GLOBAL UNIQUE SYNC ON (gpu_uuid) COVER (server_id, health_status),
    INDEX idx_gpu_rma GLOBAL ASYNC ON (health_status, model) COVER (server_id, pci_bus_id),

    PRIMARY KEY (server_id, gpu_index)
) WITH (
    STORE = ROW,
    AUTO_PARTITIONING_BY_SIZE = ENABLED,
    AUTO_PARTITIONING_PARTITION_SIZE_MB = 512,
    AUTO_PARTITIONING_MIN_PARTITIONS_COUNT = 32
);

CREATE TABLE `fleet/network_interfaces` (
    server_id Utf8 NOT NULL,
    nic_slot Utf8 NOT NULL,
    mac_or_guid Utf8 NOT NULL,
    rail_index Int32,
    ib_leaf_switch_id Utf8,
    ib_pkey Uint32,
    firmware_version Utf8,
    link_rate_gbps Uint32 NOT NULL,

    INDEX idx_mac_guid GLOBAL UNIQUE SYNC ON (mac_or_guid) COVER (server_id, nic_slot, ib_pkey),
    PRIMARY KEY (server_id, nic_slot)
) WITH (
    STORE = ROW,
    AUTO_PARTITIONING_BY_SIZE = ENABLED,
    AUTO_PARTITIONING_PARTITION_SIZE_MB = 512,
    AUTO_PARTITIONING_MIN_PARTITIONS_COUNT = 16
);

CREATE TABLE `fleet/fencing_leases` (
    resource_key Utf8 NOT NULL,
    holder_id Utf8 NOT NULL,
    lease_purpose Utf8 NOT NULL,
    fencing_token Uint64 NOT NULL,
    lease_expires_at Timestamp NOT NULL,
    PRIMARY KEY (resource_key)
) WITH (
    STORE = ROW,
    AUTO_PARTITIONING_BY_SIZE = ENABLED,
    AUTO_PARTITIONING_MIN_PARTITIONS_COUNT = 16
);
```

### 5.3 Optimistic Concurrency Control (CAS), Monotonic Fencing Tokens & Async YDB Reconciler

Time-bounded leases alone cannot stop a **zombie worker** from rebooting a live customer GPU server. If Worker `A` acquires a burn-in lease
(`fencing_token = 42`), prepares a Redfish `ForceRestart` payload, and stalls due to process scheduling starvation or an asymmetric network pause until its
lease expires, Worker `B` can acquire the lock (`fencing_token = 43`), transition the host to `ALLOCATED`, and launch a tenant's multi-node training job. When
Worker `A` wakes up and flushes its buffered TCP socket, **target-enforced monotonic fencing** prevents customer impact:

1. **Session-Bound Ephemeral Semaphores ([YDB Coordination Service](https://ydb.tech/docs/en/reference/ydb-sdk/coordination)):** Workers open a gRPC session to
   a YDB Coordination Node (`SelfCheckPeriod = 1s`, `SessionGracePeriod = 10s`, `AttachConsistencyMode = STRICT`) and call
   `session.semaphore(f"server:{server_id}", 1).acquire()` so crashed workers lose lock ownership automatically within seconds.
2. **Monotonic Token Increment & Read-First OCC:** Inside a `QuerySerializableReadWrite()` transaction, the worker increments `fencing_token` in
   `fleet/fencing_leases` and commits state changes in `fleet/servers` using Compare-And-Swap (`occ_version == expected_version` and `NOT maintenance_locked`),
   keeping all `SELECT` reads strictly ahead of the final `UPDATE` write.
3. **Rack Redfish Proxy High-Water Token Gate:** Workers have zero direct L3 routing to `ipminet`; every BMC/HMC RPC traverses the Rack Redfish Proxy carrying
   `X-Fencing-Token`. The proxy persists the highest token seen per host (`Token 43`) and rejects Worker `A`'s delayed `Token 42` packet (`42 < 43`) with
   `HTTP 409 Conflict`, while also blocking destructive power actions whenever `lifecycle_state == 'ALLOCATED'`.

#### Split-Brain Monotonic Fencing Sequence (`t1` -> `t4`)

| Step | Actor & Event | Token / State | Rack Redfish Proxy Verdict |
| :--- | :--- | :--- | :--- |
| **`t1`** | **Worker A** acquires YDB Coordination semaphore lease and stalls in a 14s GC / network pause before sending reset. | `fencing_token = 42` | Lease #42 issued (no BMC call yet). |
| **`t2`** | `SessionGracePeriod` (10s) expires; YDB marks Worker A session `EXPIRED`. **Worker B** acquires semaphore and increments token. | `fencing_token = 43` | Lease #43 active (`Worker B`). |
| **`t3`** | **Worker B** provisions node into `ALLOCATED` via Redfish Proxy (`token = 43`). Proxy updates persistent `high_water_token = 43`. | `43 >= 43` (`ALLOCATED`) | **ACCEPTED (`HTTP 200`)** - Live tenant GPUs running. |
| **`t4`** | **Zombie Worker A** wakes from pause and flushes delayed `ForceRestart(token = 42)`. Proxy evaluates `42 < 43` and drops reset. | `42 < 43` (Stale) | **REJECTED (`HTTP 409 Conflict`)** - Tenant GPUs safe. |

```python
import datetime
import logging
from typing import Optional
import ydb
import ydb.aio

logger = logging.getLogger("fleet.ydb_reconciler")

ISSUE_FENCING_TOKEN_YQL = """
DECLARE $resource_key AS Utf8;
DECLARE $holder_id AS Utf8;
DECLARE $purpose AS Utf8;
DECLARE $now AS Timestamp;
DECLARE $expires_at AS Timestamp;

$cur = (
    SELECT fencing_token, holder_id, lease_expires_at
    FROM `fleet/fencing_leases`
    WHERE resource_key = $resource_key
);

$allowed = COALESCE(
    Unwrap($cur.lease_expires_at) < $now OR Unwrap($cur.holder_id) == $holder_id,
    true
);
$next_token = COALESCE(Unwrap($cur.fencing_token), 0ul) + 1ul;

UPSERT INTO `fleet/fencing_leases` (
    resource_key, holder_id, lease_purpose, fencing_token, lease_expires_at
)
SELECT $resource_key, $holder_id, $purpose, $next_token, $expires_at
WHERE $allowed;

SELECT $next_token AS fencing_token, $allowed AS acquired;
"""

TRANSITION_SERVER_STATE_OCC_YQL = """
DECLARE $dc AS Utf8;
DECLARE $rack_id AS Utf8;
DECLARE $server_id AS Utf8;
DECLARE $expected_version AS Uint64;
DECLARE $fencing_token AS Uint64;
DECLARE $new_state AS Utf8;
DECLARE $new_boot_profile AS Utf8;
DECLARE $now AS Timestamp;

-- Read-first validation avoids YDB DataShard non-blind write penalty
$row = (
    SELECT occ_version, last_fencing_token, maintenance_locked, lifecycle_state
    FROM `fleet/servers`
    WHERE datacenter = $dc AND rack_id = $rack_id AND server_id = $server_id
);

$can_commit = (
    $row IS NOT NULL
    AND Unwrap($row.occ_version) == $expected_version
    AND $fencing_token >= Unwrap($row.last_fencing_token)
    AND NOT Unwrap($row.maintenance_locked)
    AND Unwrap($row.lifecycle_state) != "ALLOCATED"
);

UPDATE `fleet/servers`
SET
    lifecycle_state = $new_state,
    active_boot_profile = $new_boot_profile,
    occ_version = $expected_version + 1ul,
    last_fencing_token = $fencing_token,
    updated_at = $now
WHERE
    datacenter = $dc
    AND rack_id = $rack_id
    AND server_id = $server_id
    AND $can_commit;

SELECT $can_commit AS committed;
"""


class HardwareLifecycleReconciler:
    """Async YDB hardware reconciler combining Coordination leases, OCC CAS, and BMC fencing."""

    def __init__(
        self,
        driver: ydb.aio.Driver,
        pool: ydb.aio.QuerySessionPool,
        coord_path: str,
        worker_id: str,
        redfish_proxy: object,
    ) -> None:
        self._driver = driver
        self._pool = pool
        self._coord_path = coord_path
        self._worker_id = worker_id
        self._proxy = redfish_proxy

    async def complete_burnin_cycle(
        self, dc: str, rack_id: str, server_id: str, expected_version: int, passed: bool
    ) -> bool:
        coord_client = self._driver.coordination_client
        res_key = f"server:{server_id}"

        async with coord_client.session(self._coord_path) as session:
            sem = session.semaphore(res_key, 1)
            await sem.acquire(count=1)
            try:
                token = await self._next_fencing_token(res_key, ttl_seconds=45)
                if token is None:
                    logger.warning("Fencing lease denied for %s", server_id)
                    return False

                next_state = "READY_POOL" if passed else "CORDONED"
                boot_profile = (
                    "standby-warm-boot" if passed else "ramdisk-forensic-diag"
                )

                # Rack Redfish Proxy enforces token >= high_water_mark before touching BMC
                await self._proxy.apply_boot_profile_fenced(
                    server_id=server_id,
                    boot_profile=boot_profile,
                    fencing_token=token,
                )

                return await self._commit_state_occ(
                    dc,
                    rack_id,
                    server_id,
                    expected_version,
                    token,
                    next_state,
                    boot_profile,
                )
            finally:
                await sem.release()

    async def _next_fencing_token(
        self, resource_key: str, ttl_seconds: int
    ) -> Optional[int]:
        now = datetime.datetime.now(datetime.timezone.utc)
        expires = now + datetime.timedelta(seconds=ttl_seconds)

        async def _callee(session: ydb.aio.QuerySession) -> Optional[int]:
            tx = session.transaction(ydb.QuerySerializableReadWrite())
            params = {
                "$resource_key": (resource_key, ydb.PrimitiveType.Utf8),
                "$holder_id": (self._worker_id, ydb.PrimitiveType.Utf8),
                "$purpose": ("RECONCILE", ydb.PrimitiveType.Utf8),
                "$now": (int(now.timestamp() * 1_000_000), ydb.PrimitiveType.Timestamp),
                "$expires_at": (
                    int(expires.timestamp() * 1_000_000),
                    ydb.PrimitiveType.Timestamp,
                ),
            }
            async with await tx.execute(
                ISSUE_FENCING_TOKEN_YQL, parameters=params, commit_tx=True
            ) as sets:
                async for rs in sets:
                    if rs.rows and rs.rows[0]["acquired"]:
                        return int(rs.rows[0]["fencing_token"])
            return None

        return await self._pool.retry_operation_async(
            _callee, retry_settings=ydb.RetrySettings(max_retries=5)
        )

    async def _commit_state_occ(
        self,
        dc: str,
        rack_id: str,
        server_id: str,
        expected_version: int,
        token: int,
        new_state: str,
        boot_profile: str,
    ) -> bool:
        now = datetime.datetime.now(datetime.timezone.utc)

        async def _callee(session: ydb.aio.QuerySession) -> bool:
            tx = session.transaction(ydb.QuerySerializableReadWrite())
            params = {
                "$dc": (dc, ydb.PrimitiveType.Utf8),
                "$rack_id": (rack_id, ydb.PrimitiveType.Utf8),
                "$server_id": (server_id, ydb.PrimitiveType.Utf8),
                "$expected_version": (expected_version, ydb.PrimitiveType.Uint64),
                "$fencing_token": (token, ydb.PrimitiveType.Uint64),
                "$new_state": (new_state, ydb.PrimitiveType.Utf8),
                "$new_boot_profile": (boot_profile, ydb.PrimitiveType.Utf8),
                "$now": (int(now.timestamp() * 1_000_000), ydb.PrimitiveType.Timestamp),
            }
            async with await tx.execute(
                TRANSITION_SERVER_STATE_OCC_YQL, parameters=params, commit_tx=True
            ) as sets:
                async for rs in sets:
                    if rs.rows and rs.rows[0]["committed"]:
                        return True
            return False

        return await self._pool.retry_operation_async(
            _callee, retry_settings=ydb.RetrySettings(max_retries=5)
        )
```

### Interviewer Follow-Up Traps

1. **Why `etcd` Lease TTLs Alone Cannot Protect Bare-Metal BMC Resets:**
   *"Why not store all 50,000 server states and 400,000 GPU health records in `etcd` and rely on `etcd` TTL leases before calling Redfish `ForceRestart`?"*
   **Answer:** First, `etcd` is a single-Raft-group store capped at 2 to 8 GiB where high-rate 400,000-GPU health writes and watches overload the single Raft
   leader. Second, client-side TTL checks cannot stop a paused **zombie worker** whose TCP buffer flushes after lease expiration; preventing split-brain reboots
   requires passing a monotonically increasing **`X-Fencing-Token`** to a **Rack Redfish Proxy** that persists `high_water_token` per server and rejects any
   stale `token < high_water_token` with `HTTP 409 Conflict`.
2. **YDB DataShard Lock Invalidation & Read-After-Write Penalty:** *"Your fleet reconciler scans `fleet/servers` inside a `QuerySerializableReadWrite()`
   transaction and updates rows mid-loop, causing massive latency spikes and `transaction locks invalidated` aborts. What two YDB DataShard rules did it
   violate?"* **Answer:** Each YDB DataShard enforces a ~10,000 `/sys/locks` ceiling (so fleet scans must use lock-free `QuerySnapshotReadOnly()` MVCC
   snapshots), and issuing a `SELECT` *after* an uncommitted `UPDATE`/`UPSERT` inside one transaction creates a `LocalDB` write lock that downgrades fast blind
   writes into slow read-before-write checks. Always batch all reads upfront and execute writes once at commit.

---

## Chapter 6: Candidate Architectural Alignment Matrix (Jamie LaPointe Experience Mapping)

Every technical requirement across the AI Infra / GPU Clusters specification (and companion GPU Network Software Engineering scope) aligns directly with
production systems Jamie LaPointe has built across Google Silicon, Google Research, Raytheon, Northrop Grumman, and USAF/Honeywell network administration.

| AI Infra / GPUaaS JD Responsibility | Jamie LaPointe's Verified Production Experience | Direct Translation to 10,000+ H200, B200 & GB200 Clusters |
| :--- | :--- | :--- |
| **Python Backend Services & Cluster Lifecycle Automation** | **Raytheon Infrastructure & Systems Software Lead:** Designed full-stack Python automation services to configure, provision, submit, monitor, and triage **100,000+ batch jobs and 1M+ telemetry points per run across a 2,000+ node Linux HPC cluster**, cutting incident triage from hours to minutes (with C++/Rust expertise and rapid transition to Go). | Directly translates to architecting async Python/Go fleet state-machine controllers, Day-0 acceptance orchestrators, and Soperator-style `[node_problem]` drain, quarantine, and auto-replacement pipelines. |
| **ARM64 Production Support, Coherency & Bare-Metal Bring-Up** | **Raytheon ARM64 Integration Lead & `microkernel-labs`:** Rescued critical migration from 3-card bare-metal PowerPC to a **2-card multi-core ARM64 system**, debugging PCIe board-to-board links, bus timing, and low-level memory corruption; achieved 282x Cortex-A76 NEON speedups; architected **Google Tensor SoC Memory Coherency** interfaces. | Directly translates to bringing up and operating **NVIDIA Grace Hopper & Grace Blackwell GB200 (ARM64)** trays: resolving PCIe Gen5 lane drops, 4KB vs 64KB page-size pitfalls, AArch64 weak memory ordering (`LDAR`/`STLR`), and **NVLink-C2C** LPDDR5X-to-HBM3e coherency. |
| **Hardware Validation, Burn-In, Telemetry & SDC Triage** | **Google Senior SWE (Tensor SoC DTAR) & Raytheon ASIC Benchmarking:** Defined Debug, Trace, Analytics, and Recovery (**DTAR**) observability across silicon accelerators alongside DV, SiVal, and Linux kernel teams; designed 1,000 Hz hardware-in-loop benchmarks catching hidden dynamic-allocation latency spikes in vendor cryptographic ASICs. | Directly translates to building Day-0/Day-N **DCGM Level 4, HPL thermal soak, NCCL `busbw`, Xid 48/79/119/154 triage, HBM row-remapping vs SRAM RMA engines, and deterministic Ring Replay SDC detection**. |
| **Networking (IPv4/IPv6, DHCP, DNS, PXE) & Hardware Controllers** | **USAF (305th CSAR / 355th) & Honeywell Network/SysAdmin + Raytheon HAL/QEMU:** Hands-on ownership of switches, ports, VLANs, IPv4 routing, DHCP, DNS, **PXE/network boot**, and bare-metal provisioning; built **HAL/OSAL + QEMU** staging on Linux hosts and **LLVM/CastXML AST codegen** cutting release integration from weeks to <1 hour. | Directly translates to **ToR DHCP Option 82 / DHCPv6 Options 18 & 37** auto-discovery, UEFI HTTP Boot + iPXE, normalizing heterogeneous vendor Redfish schemas behind clean HAL adapters, and pre-deployment QEMU hardware emulation. |
| **NoSQL & Distributed State Stores for Orchestration** | **Google Research (Spanner, Bigstore, Borg) + Raytheon Lock-Free IPC + Northrop Grumman:** Architected real-time satellite telemetry pipelines on **Google Spanner** and Cloudflare R2 (`heimdall-astro`), lock-free 700 to 1,000 Hz shared-memory Pub/Sub stores, and checksum-verified sync over degraded tactical links. | Directly translates to designing **YDB (Spanner-architecture NewSQL)** schemas, `GLOBAL UNIQUE SYNC` `COVER` indexes, Read-First Serializable OCC transactions, and **monotonic fencing tokens** across intermittent OOB `ipminet` links. |
| **Linux Low-Level Tooling, Sanitizers & Infrastructure CI/CD** | **Raytheon Build/Infra Lead & Google Rust Instructor:** Spearheaded ~60-engineer migration to Git, CMake, Clang/LLVM, **ASan/MSan**, Clang-Tidy, automated benchmark regression gates, C++20/Python 3 safety standards, and OSS Rust contributions. | Directly translates to building multi-arch x86_64/ARM64 OCI `squashfs` RAM-disk pipelines, sanitizer-gated native Python/C++/Rust agents, and canary firmware rollouts with automated rollback. |

Across the four-stage interview loop (Preliminary -> Technical Coding -> Final Technical Deep Dive -> System Design, with zero take-home assignments), pair each
stage with concrete production evidence:

* **Technical Coding:** Demonstrate clean async Python concurrency (`asyncio.Semaphore`, jittered retries, `ETag` `If-Match` preconditions, guaranteed session
  cleanup).
* **Final Technical Deep Dive:** Walk through the Raytheon bare-metal PowerPC-to-ARM64 PCIe/memory-corruption rescue, 1,000 Hz cryptographic ASIC latency
  isolation, and Google Tensor DTAR silicon-to-kernel co-debugging.
* **System Design:** Anchor around GB200 NVL72 rack failure domains, YDB Read-First OCC + Coordination semaphores, and Rack Redfish Proxy monotonic fencing
  gates.

---

## Chapter 7: Operational CLI Diagnostic & Triage Cheat Sheet

### 7.1 PCIe Gen5 Link Integrity, AER Bus Faults & NUMA/NVSwitch Topology

```bash
# Verify NVIDIA GPUs (10de:) and ConnectX NICs (15b3:) negotiate full PCIe speed (32GT/s) and width (x16)
sudo lspci -vvv | awk '/^[0-9a-f]{2}:[0-9a-f]{2}\.[0-9]/ {dev=$0} /10de:|15b3:/ {nv=1} nv && /LnkCap:|LnkSta:|DevSta:/ {print dev "\n  " $0} /^$/ {nv=0}'

# Inspect kernel logs for PCIe Advanced Error Reporting (AER) uncorrectable faults or bus drops
sudo dmesg -T | grep -E -i "AER:|PCIe Bus Error|fallen off the bus"

# Display GPU-to-NIC-to-NVSwitch affinity and NUMA placement matrix
nvidia-smi topo -m
```

### 7.2 DCGM Validation, HBM Row Remapping, SRAM ECC & Xid / SXid Forensics

```bash
# Execute Level 2 fast pre-flight (~2m) vs Level 4 extended burn-in/SDC diagnostic (>1h)
dcgmi diag -r 2 --json
dcgmi diag -r 4 --json

# Query HBM Row Remapping pending/failure flags and correctable/uncorrectable counts per GPU
nvidia-smi --query-remapped-rows=gpu_uuid,gpu_bus_id,remapped_rows.pending,remapped_rows.failure,remapped_rows.correctable,remapped_rows.uncorrectable --format=csv
nvidia-smi -q -d ROW_REMAPPER

# Inspect volatile/aggregate ECC counters (RMA if aggregate SRAM UCE > 4) and Xid 154 GPU Recovery Action
nvidia-smi -q -d ECC,GPU_RECOVERY_ACTION

# Audit kernel journal for GPU Xid and NVSwitch SXid hardware faults since boot
sudo journalctl -k -b -o short-iso | grep -E "NVRM: Xid|SXid"

# Check NVLink active lane count and per-lane 50 GB/s transfer speed
nvidia-smi nvlink --status

# Reset a drained GPU to activate pending HBM row remappings (requires zero active processes)
sudo nvidia-smi -r -i 0

# Collect safe-mode diagnostic archive when GSP hangs (Xid 119/120) without hanging log collection
sudo nvidia-bug-report.sh --safe-mode --extra-system-data
```

### 7.3 InfiniBand Rail Verification & Multi-Node NCCL (`all_reduce_perf_mpi`)

```bash
# Confirm InfiniBand HCA LinkUp status, 400G/800G rate, and tenant P-Key isolation
ibstat
cat /sys/class/infiniband/mlx5_0/ports/1/pkeys/* | grep -v "0x0000"

# Verify multi-node NVLink IMEX memory-sharing daemon on GB200 NVL72 compute trays
systemctl status nvidia-imex

# Launch Nebius Soperator multi-node NCCL AllReduce check (H100/H200 8-rail configuration)
NCCL_DEBUG=INFO \
NCCL_IB_QPS_PER_CONNECTION=2 \
NCCL_NVLS_ENABLE=1 \
NCCL_BUFFSIZE=8388608 \
UCX_NET_DEVICES=mlx5_0:1,mlx5_1:1,mlx5_2:1,mlx5_3:1,mlx5_4:1,mlx5_5:1,mlx5_6:1,mlx5_7:1 \
srun --nodes=8 --gpus-per-node=8 --ntasks-per-node=8 --cpus-per-task=16 --mpi=pmix \
  all_reduce_perf_mpi -b 512M -e 16G -f 2 -g 1
```

### 7.4 ARM64 (Grace Hopper / Grace Blackwell) Page Size, ACPI SBSA & Coherent Memory

```bash
# Check active kernel page size (4096 for KubeVirt hosts vs 65536 for bare-metal -nvidia-64k pools)
getconf PAGE_SIZE

# Verify Grace OS guardrails: AutoNUMA disabled (0), init_on_alloc=0, iommu.passthrough=1, and 2MB mTHP
cat /proc/sys/kernel/numa_balancing
cat /proc/cmdline
cat /sys/kernel/mm/transparent_hugepage/hugepages-2048kB/enabled

# Inspect NUMA memory topology (CPU LPDDR5X vs GPU HBM3e visibility in NUMA mode vs Kubernetes CDMM mode)
numactl --hardware

# Dump ARM SBSA UEFI ACPI tables (MADT, SRAT, SLIT, PPTT)
sudo acpidump -t | grep -E "(MADT|SRAT|SLIT|PPTT)"
```

### 7.5 Redfish Out-of-Band Control, SSE Telemetry & TPM 2.0 Measured Boot Attestation

```bash
# Inspect live Redfish FirmwareInventory and retrieve current ComputerSystem ETag
curl -sk -H "X-Auth-Token: ${RF_TOKEN}" "https://${BMC_IP}/redfish/v1/UpdateService/FirmwareInventory"
curl -skI -H "X-Auth-Token: ${RF_TOKEN}" "https://${BMC_IP}/redfish/v1/Systems/1" | grep -i "^etag:"

# Patch one-time UEFI HTTP Boot safely using If-Match ETag optimistic concurrency
curl -sk -X PATCH "https://${BMC_IP}/redfish/v1/Systems/1" \
  -H "X-Auth-Token: ${RF_TOKEN}" \
  -H "If-Match: ${CURRENT_ETAG}" \
  -H "Content-Type: application/json" \
  -d '{"Boot":{"BootSourceOverrideEnabled":"Once","BootSourceOverrideTarget":"UefiHttp"}}'

# Stream push-based Redfish Server-Sent Events (SSE) filtered to PowerMetrics instead of polling
curl -skN -H "X-Auth-Token: ${RF_TOKEN}" -H "Accept: text/event-stream" \
  "https://${BMC_IP}/redfish/v1/EventService/SSE?\$filter=MetricReportDefinition%20eq%20'/redfish/v1/TelemetryService/MetricReportDefinitions/PowerMetrics'"

# Read TPM 2.0 SHA-256 Measured Boot PCRs (0,2,4,7,8,9), replay BIOS event log, and verify signed quote
sudo tpm2_pcrread sha256:0,2,4,7,8,9
sudo tpm2_eventlog /sys/kernel/security/tpm0/binary_bios_measurements > /tmp/eventlog.yaml
tpm2_checkquote -u ak.pem -m quote.msg -s quote.sig -f quote.pcrs -q "${NONCE}" -g sha256
```

---

## Primary Technical References

* [Nebius Blog: Leveraging NVIDIA GB200 NVL72 GPU Interconnect](https://nebius.com/blog/posts/leveraging-nvidia-gb200-nvl72-gpu-interconnect)
* [Nebius Blog: Bare-Metal-Class Performance in MLPerf Inference v5.1](https://nebius.com/blog/posts/bare-metal-class-performance-mlperf-inference)
* [Nebius Blog: Achieving NVIDIA Exemplar Status on H200 GPUs](https://nebius.com/blog/posts/achieving-nvidia-exemplar-status-on-h200-gpus)
* [Nebius Docs: Worker Nodes Health Management in Soperator](https://docs.nebius.com/slurm-soperator/worker-nodes-health)
* [Nebius Docs: Running NCCL AllReduce Performance Tests on Soperator](https://docs.nebius.com/slurm-soperator/jobs/examples/nccl-all-reduce)
* [Nebius Docs: InfiniBand Topology in GPU Clusters](https://docs.nebius.com/compute/clusters/gpu/topology)
* [YDB Docs: Distributed Storage Architecture](https://ydb.tech/docs/en/contributor/distributed-storage)
* [YDB Docs: DataShard Locks and Change Visibility](https://ydb.tech/docs/en/contributor/datashard-locks-and-change-visibility)
* [YDB Docs: Coordination Service & Semaphores (Python SDK)](https://ydb.tech/docs/en/reference/ydb-sdk/coordination)
* [YDB Docs: Secondary Index YQL Syntax](https://ydb.tech/docs/en/yql/reference/syntax/create_table/secondary_index)
* [NVIDIA Docs: Grace CPU Performance Tuning Guide (OS Settings, 4K vs 64K, CDMM)](https://docs.nvidia.com/dccpu/grace-perf-tuning-guide/os-settings.html)
* [NVIDIA Docs: IMEX Service for Multi-Node NVLink Networks](https://docs.nvidia.com/multi-node-nvlink-systems/imex-guide/overview.html)
* [NVIDIA Docs: Health Validation Xid Reference & Remediation](https://docs.nvidia.com/health-validation/reference/checks/xid)
* [NVIDIA Docs: GPU Memory Error Management & Row Remapping](https://docs.nvidia.com/deploy/a100-gpu-mem-error-mgmt/latest/user-visible-statistics.html)
* [NVIDIA Docs: Rack Management Firmware Operations (`nvfwupd` & Redfish `UpdateService`)](https://docs.nvidia.com/rms/documentation/operations/firmware)
* [GPUSmith: GB200 NVL72 Day-2 Operations and Failure Domains](https://gpusmith.com/articles/en/gb200-nvl72-day-2-operations-failure-domains)
* [AWS Machine Learning Blog: Detecting and Recovering from GPU Silent Data Corruption](https://aws.amazon.com/blogs/machine-learning/detecting-and-recovering-from-silent-data-corruption-on-amazon-sagemaker-hyperpod/)
