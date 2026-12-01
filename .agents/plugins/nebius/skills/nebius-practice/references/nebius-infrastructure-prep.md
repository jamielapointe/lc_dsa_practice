---
id: nebius-infrastructure-prep
category: systems-and-linux-internals
tracks:
  - ai-infra
  - networks
round_targets:
  - round-1-preliminary
  - round-2-coding
  - round-3-system-design
tags:
  - bare-metal-reboot
  - redfish
  - dhcp-ipxe
  - dnssec
  - linux-tcp-napi
  - ssh-triage
  - psi
  - kubevirt
  - vfio-iommu
  - virtio-fs
  - postgresql
  - lsm-ydb
  - python-3-15-nogil
  - hgx-gb200
source_doc_id: 14t-_5FYGXVHcgLkrXRAQACSoXJ_tF7l6Rr-nEdbOFyM
---

# Nebius Preliminary Infrastructure Software Engineer Technical Reference Manual

This reference manual prepares a Staff-level systems and silicon platform architect for the 1-hour Preliminary Infrastructure Software Engineer interview at
Nebius on December 7, 2026. Across both target tracks, **GPUaaS AI Infrastructure** (Python backend services, bare-metal lifecycle automation,
IPv4/IPv6/DHCP/DNS/network boot, BMC protocols, NoSQL orchestration state stores, and ARM64 bring-up) and **GPUaaS Networks** (Go and Python network-as-code
services, switch/VLAN/BGP automation, staged CI/CD rollouts, and kernel/eBPF/DPDK datapath observability), Nebius evaluates candidates on two axes in the
preliminary screen: live algorithmic and data-structure coding inside Nebius's online code editor, and practical systems interrogation across Linux internals,
packet-level networking, virtualization, databases, and GPU cluster hardware. Nebius custom-designs server motherboards and racks while operating a cloud-native
software stack where multi-tenant VMs run via **KubeVirt** with **VFIO** PCIe passthrough for NVIDIA GPUs and ConnectX InfiniBand NICs, encrypted shared
filesystems mount via **virtio-fs**, managed Slurm clusters run on Kubernetes via **Soperator**, and fleet services rely on **PostgreSQL** and distributed
LSM/NoSQL architectures. Your experience defining Debug, Trace, Analytics, and Recovery (DTAR) and memory coherency subsystems on Google Tensor SoCs, rescuing
bare-metal-to-ARM64 PCIe platforms and orchestrating a 2,000+ node Linux HPC cluster at Raytheon, and administering enterprise and tactical L2/L3 networks,
VLANs, DHCP, DNS, and PXE boot in the USAF and Honeywell maps directly onto these production domains.

| Nebius Preliminary Evaluation Domain | Nebius Production Stack Anchor | Candidate Experience Bridge (Jamie LaPointe) | Target Modules |
| :---- | :---- | :---- | :---- |
| **Bare-Metal Provisioning & OOB Control** | Redfish/OpenBMC, UEFI/SMMUv3, iPXE, dcgmi/SuperBench validation gates | Raytheon 2,000+ node HPC automation, PowerPC-to-ARM64 bring-up, USAF/Honeywell PXE/DHCP | Module 1, Module 7 |
| **L2-L7 Networking & Datapath Debugging** | VPC BGP Route Distinguishers, IP alias delegation, 400G/800G IB/RoCEv2, UFM API | USAF/Honeywell VLAN/routing/DNS admin, Northrop degraded-link sync, OpenSSL vs. ASIC benchmarks | Module 2, Module 3 |
| **Virtualization & Multi-Tenant Isolation** | KubeVirt (virt-launcher), vfio-pci / iommufd, virtio-fs, Soperator SPANK pivot_root | Google Silicon HAL/OSAL & coherency, Raytheon QEMU hardware emulation & lock-free shared-memory IPC | Module 4 |
| **Fleet State & High-Throughput Backend** | Python/Go control planes, PostgreSQL + PgBouncer, distributed NoSQL / LSM engines (e.g., YDB) | Google Research Python/Spanner/Borg telemetry pipelines, PeopleCube SQL schemas, C++23/Rust | Module 5, Module 6 |

## Module 1: End-to-End Bare-Metal Reboot Button Lifecycle

Clicking "Reboot" on a bare-metal or single-tenant GPU host initiates a distributed state-machine workflow that crosses from public multi-tenant API ingress
into an isolated Out-of-Band (OOB) management network, cycles motherboard voltage rails, trains terabytes of DDR5/LPDDR5X and HBM memory, enumerates PCIe Gen5
trees, chainloads a network boot image over HTTP, and executes hardware sanity gates before returning the node to SSH Ready.

```mermaid
flowchart LR
    API["POST /v1/instances/{id}:reboot (Idempotency + RBAC)"] --> CAS["State Store CAS (RUNNING -> REBOOTING + Epoch Fencing Token)"]
    CAS --> VRF["Worker via Isolated OOB VRF (1GbE BMC / NCSI)"]
    VRF --> RF["Redfish Reset Escalation (GracefulRestart -> ForceRestart -> PowerCycle -> PDU G3)"]
    RF --> POST["VRM SIOPWRGD -> UEFI MRC + PCIe Gen5 FLR + SMMUv3/DMAR + TPM PCRs 0,2,7"]
    POST --> PXE["UEFI PXE/HTTP (Opt 93 Arch + Opt 77 iPXE Loop-Break) -> vmlinuz + initramfs"]
    PXE --> OS["initramfs (PCR 9/12) -> pivot_root systemd PID 1 -> dcgmi Sanity Gate -> SSH Ready"]
```

### Control Plane Ingress, Fencing Tokens, and Out-of-Band VRF Routing

When an operator or auto-remediation controller calls POST /v1/instances/{id}:reboot, the Control Plane API Gateway authenticates the bearer token, evaluates
Role-Based Access Control (RBAC) permissions against the project hierarchy, and checks X-Idempotency-Token. Deduplicating on the idempotency key ensures client
network retries return the existing asynchronous operation handle rather than queueing back-to-back hardware resets. Next, the service executes an atomic
Compare-And-Swap (CAS) mutation against the central state store, transitioning the host record from RUNNING to REBOOTING and acquiring a lease guarded by a
monotonically increasing **fencing token** (epoch sequence ID). If another workflow holds an active lease, the CAS fails immediately with 409 Conflict. A
background workflow worker consumes the queued job and routes outbound management traffic through a dedicated Out-of-Band (OOB) Virtual Routing and Forwarding
(**VRF**) network physically and logically isolated from customer VPC data planes. Routing via the OOB VRF guarantees reachability to the server's Baseboard
Management Controller (BMC) dedicated 1GbE RJ45 port (or NCSI sideband channel) even when the host kernel has panicked or tenant NICs are unconfigured.

### Redfish vs. IPMI and Hardware Power Sequencing (ACPI S0, G2, G3)

Modern fleet controllers target the server's BMC (such as an ASPEED AST2600 running OpenBMC, or the BMC/HMC microcontroller pair on NVIDIA compute trays) over
**DMTF Redfish** (HTTPS/TLS over TCP port 443 with JSON/OData schemas) rather than legacy **IPMI v2.0** (lanplus over UDP port 623). Redfish replaces IPMI's
unencrypted/weakly authenticated UDP datagrams with TLS, advertises supported reset semantics dynamically via <ResetType@Redfish.AllowableValues> and
/redfish/v1/Systems/1/ResetActionInfo, and tracks asynchronous task state cleanly:

```http
POST /redfish/v1/Systems/1/Actions/ComputerSystem.Reset HTTP/1.1
Host: bmc-mgmt-node-042.internal.net
Content-Type: application/json

{
  "ResetType": "GracefulRestart"
}
```

```bash
# Legacy IPMI v2.0 RMCP+ cold power cycle over UDP port 623:
ipmitool -I lanplus -H 10.240.12.84 -U admin -P <secret> chassis power cycle
```

Orchestration escalates across distinct Redfish ResetType actions and hardware ACPI states (S0 working, G2/S5 soft off, and G3 mechanical off) depending on host
responsiveness:

| Redfish ResetType / Action | IPMI / Hardware Equivalent | Electrical, Signal, and ACPI State Mechanics | Orchestration Trigger Condition |
| :---- | :---- | :---- | :---- |
| **GracefulRestart** | ACPI soft reboot | BMC pulses an ACPI System Control Interrupt (SIOSCI# / virtual power button). Host systemd stops units, syncs NVMe caches, unmounts filesystems, and triggers a warm reset inside **S0**. | Default initial reboot path when host OS is responsive. |
| **Nmi** | Hardware diagnostic interrupt | BMC asserts a Non-Maskable Interrupt directly to the host CPU so kdump can capture a crash dump prior to reset. | Hung kernel when SRE debugging requires post-mortem crash state before forcing reset. |
| **ForceRestart** | IPMI hard reset (or power cycle on some BMCs) | Immediate non-graceful shutdown and restart. In DMTF ComputerSystem schemas, performs ForceOff followed by On (asserting LRESET# / PLTRST# latches without necessarily removing main power on all boards, though many OEMs drop power). | Fallback when GracefulRestart times out due to kernel panic or hung storage/D-Bus. |
| **PowerCycle** | ipmitool chassis power cycle | Explicit cold reboot: BMC instructs voltage sequencers/PSUs to cut primary DC rails (12V, VCORE, VDD_CPU, VDD_MEM, 3.3V), dropping **S0 -> G2/S5** (only +3.3VSB / 3.3VAUX standby rail stays active for BMC) before re-sequencing back to **S0**. | Escalation when PCIe Gen5 switches, GPUs, or NICs latch into bus errors surviving warm PLTRST#1. |
| **ToR PDU Outlet Cycle** | Rack smart PDU SNMP/SSH/Redfish | Full **G3 (Mechanical Off)**: cuts AC or 50V DC feed completely, draining +3.3VSB standby power and cold-resetting the BMC, CPLDs, and ERoT silicon before restoring **S0**. | Ultimate fallback when the BMC itself locks up or power-sequencer state machines hang. |

When transitioning back to S0, motherboard voltage regulator modules (VRMs) ramp rails (VDD_MEM, VDD_CPU, VCORE, PCIe 12V/3.3V) in dependency order until
SIOPWRGD (Power Good) stabilizes, after which the BMC de-asserts LRESET# / PLTRST# across the CPU, host bridge, and PCIe root complexes.

### UEFI POST, PCIe Enumeration, IOMMU Tables, and Network Boot

Upon reset release, the primary CPU fetches UEFI firmware from SPI NOR flash. During Pre-EFI Initialization, the Memory Reference Code (**MRC**) executes
impedance calibration and channel training across DDR5 (or LPDDR5X on Grace) and HBM subsystems and initializes inter-socket links (Intel UPI, AMD Infinity
Fabric, or NVLink-C2C). Next, UEFI enumerates the PCIe hierarchy across switches and retimers, issuing Function Level Resets (**FLR**) to clear device state and
building ACPI **DMAR** (Intel VT-d) or ARM64 **SMMUv3** tables for hardware DMA translation. Across POST, UEFI extends SHA-256 measurements into **TPM 2.0**
Platform Configuration Registers: **PCR 0** (core firmware blobs), **PCR 1** (UEFI settings, boot order, SMBIOS), **PCR 2** (PCIe Option ROMs such as NIC boot
drivers), and **PCR 7** (Secure Boot policy and PK/KEK/db/dbx certificates), followed by separator digests prior to OS loader handoff. For network boot, UEFI
executes the NIC Option ROM (such as Mellanox FlexBoot) or native UEFI HTTP Boot:

```text
[1. UEFI PXE ROM] -- DHCPDISCOVER (Broadcast, Opt 60="PXEClient", Opt 93=0x0007/0x000b) --> [DHCP Server]
[2. UEFI PXE ROM] <-- DHCPOFFER/ACK (IP + Opt 66 next-server + Opt 67 "ipxe.efi") --------- [DHCP Server]
[3. UEFI PXE ROM] -- TFTP RRQ ("ipxe.efi", measured into TPM PCR 4) ----------------------> [TFTP Server]
[4. iPXE Stack  ] -- DHCPDISCOVER (Opt 77 user-class="iPXE", Opt 175 iPXE-encap) ---------> [DHCP Server]
[5. iPXE Stack  ] <-- DHCPOFFER/ACK (Opt 176 no-pxedhcp=1, Opt 67="http://.../boot.ipxe") - [DHCP Server]
[6. iPXE Stack  ] -- HTTP/HTTPS GET vmlinuz + initramfs (PCR 9 / PCR 12) -> start_kernel() -> [Boot Server]
```

Two DHCP mechanics govern reliable multi-architecture iPXE chainloading:

1. **Architecture Matching (Option 93, RFC 4578)**: Every PXE client sends its 16-bit architecture code in Option 93: 0x0000 for Legacy x86 BIOS
   (undionly.kpxe), 0x0007 or 0x0009 for x86_64 UEFI (ipxe.efi), 0x000b (11) for ARM64 UEFI (arm64-efi/ipxe.efi), and 0x0010 (16) for x86_64 UEFI HTTP Boot
   (HTTPClient).
2. **Breaking the Chainloading Loop (Option 77 & Option 176)**: When TFTP-loaded ipxe.efi starts, it issues a fresh DHCP request. If the DHCP server hands out
   ipxe.efi again, the server loops forever. Evaluating **Option 77** (user-class = "iPXE") *first* breaks the loop by returning an HTTP boot script URI, while
   **Option 176** (option ipxe.no-pxedhcp 1) eliminates the multi-second ProxyDHCP wait delay.

### Initramfs, Kernel Initialization, Systemd, and Fleet Readiness

Once iPXE downloads vmlinuz and initramfs into RAM and jumps to start_kernel(), the Linux kernel mounts a temporary rootfs, unpacks initramfs (measured by the
kernel into **TPM PCR 9**, with the kernel command line in **PCR 12**, or **PCR 11** for Unified Kernel Images), and runs /init. /init loads storage and network
drivers (nvme, mlx5_core, virtio-net, virtio-blk, virtio-fs), mounts the persistent root filesystem, and transitions root (pivot_root / switch_root) to execute
systemd as PID 1. systemd activates target dependencies up to multi-user.target, running cloud-init to pull instance metadata, configure networking, and inject
SSH keys. On Nebius GPU clusters, before returning a node to production pools, deployment and virtualization sanity checks validate GPU count, ECC mode, VBIOS,
PCIe MaxReadReq, NVLink topology, ConnectX-7 port state and pkeys, and dcgmi health before the node agent posts its readiness heartbeat (SSH Ready).

### Failure Modes and Automated Recovery Matrix

| Failure Hop | Root Cause | Detection Mechanism | Automated Orchestration Recovery |
| :---- | :---- | :---- | :---- |
| **. Hung BMC** | OpenBMC kernel lockup, Redfish web server crash, or AST2600 firmware hang. | OOB ICMP timeout, TCP/443 RST, or Redfish request timeout (>10s). | Issue out-of-band raw IPMI mc reset cold; if unresponsive, command the ToR smart PDU via SNMP/SSH to toggle outlet power (G3 cycle). |
| **. Stuck PCIe GPU / NIC Bus Reset** | GPU or NIC fails Function Level Reset (FLR) or Secondary Bus Reset (SBR), or NVSwitch fabric loses state sync. | UEFI POST halts on Serial-Over-LAN (SOL), or Linux logs Device shutdown failed during PCI probe. | Trigger kernel SBR (echo 1 > /sys/bus/pci/devices/$DEV/reset) or full 8-GPU reset + nvidia-fabricmanager restart; if PCIe link will not retrain, isolate host and issue cold PowerCycle (G3/G2 rail drop). |
| **. PXE VLAN Mismatch / Boot Loop** | ToR switch port on wrong VLAN, DHCP pool exhausted, Option 77 missing, or Option 93 serving wrong binary. | Reboot SLA exceeded (>15m); SOL shows DHCP timeout; or TFTP logs repeated completed transfers with zero HTTP follow-ups. | Reconcile ToR port VLAN and DHCP Option 66/67/77/93 config against network Source-of-Truth API and re-trigger PXE reset. |
| **. Initramfs Missing NVMe / NIC Module** | Kernel image built without nvme, mlx5_core, RAID, or virtiofs driver inside initramfs. | SOL captures Kernel panic - not syncing: VFS: Unable to mount root fs on unknown-block(0,0). | Orchestrator rewrites the host's dynamic iPXE HTTP target to boot an immutable RAM-backed rescue image for automated re-imaging or remote triage. |

### Interviewer Follow-Up Traps

1. **Split-Brain Reboot Workers:** *"How do you ensure a reboot API call never triggers a split-brain reset if a control-plane worker stalls mid-flight, loses
   its lease, and wakes up after the node has already rebooted and accepted a customer job?"* **Answer:** Guard the state machine with
   **lease locks paired with monotonic fencing tokens** (incrementing epoch sequence IDs) enforced via atomic Compare-And-Swap mutations. Every state-store
   transition and outbound BMC proxy command carries the worker's epoch token; if Worker A stalls and Worker B acquires epoch N+1, any late BMC reset command
   carrying stale epoch N is rejected before reaching the OOB network.
2. **ISC dhcpd Option 93 Silent Binary Mismatch:** *"In ISC dhcpd, you write option arch code 93 = unsigned integer 16; if option arch = 7 { filename
   "ipxe.efi"; } else { filename "undionly.kpxe"; }. dhcpd -t reports zero errors and TFTP logs 100% completed transfers, yet UEFI hosts hang silently and never
   issue a second DHCP request. Why?"* **Answer:** ISC dhcpd's = operator compares raw wire option bytes rather than integers in data expressions. Option 93
   arrives on the wire as two bytes (00:07), so comparing against a bare 7 evaluates to false for every client, falling through to else and serving the Legacy
   BIOS binary undionly.kpxe to 64-bit UEFI firmware. TFTP completes cleanly, UEFI cannot execute a non-PE/COFF image, and no iPXE DHCP request ever fires;
   always compare against two-byte hex (00:07, 00:09, 00:0b) *after* checking option user-class = "iPXE".

## Module 2: Network Stack Underneath HTTPS and DNS Mechanics

An outbound HTTPS request traverses seven distinct subsystems from user space down to PCIe DMA hardware queues and back up via NAPI softirq polling.

```text
[User Space] getaddrinfo() -> /etc/hosts & stub cache -> UDP:53 + EDNS0 (if TC=1 -> TCP:53) + DNSSEC
     |
[L2 / Route] ip route FIB lookup -> Neighbor lookup: IPv4 ARP Broadcast / IPv6 NDP Solicited-Node Multicast
     |
[Socket/TCP] socket() + connect() -> struct sk_buff -> SYN -> Server reqsk_queue (or SYN Cookie) -> SYN-ACK
             -> Client ACK -> Server accept_queue (somaxconn) -> CUBIC (loss-based) vs BBR (model-based)
     |
[TLS 1.3   ] 1-RTT: ClientHello (X25519 key_share, SNI, ALPN) -> ServerHello (key_share + encrypted cert/Finished)
     |
[L7 HTTP   ] ALPN "h2" (binary frames over TCP) vs Alt-Svc "h3" (QUIC streams over UDP:443, no transport HoL)
     |
[TX/RX NIC ] TX: sk_buff -> DMA map -> TX Descriptor Ring -> MMIO Doorbell -> PCIe DMA read -> Wire
             RX: Wire CRC/RSS -> PCIe DMA to RX Ring -> MSI-X Hard IRQ (smp_affinity) -> NET_RX_SOFTIRQ
                 -> NAPI .poll() (netdev_budget=300 / 2000us) -> napi_gro_receive() -> Socket receive queue
```

### Stub, Recursive, and Authoritative DNS, DNSSEC, and Negative Caching

When user space calls getaddrinfo(), the libc stub resolver checks /etc/hosts and any local OS stub cache (such as systemd-resolved) before sending queries to
recursive resolvers listed in /etc/resolv.conf. To avoid classic 512-byte UDP truncation on DNSSEC responses, the client appends an **EDNS0** pseudo-record
advertising an extended UDP receive buffer (such as 4096 bytes). If the authoritative or recursive payload still exceeds the path/buffer limit, the responder
sets the TrunCation flag (**TC=1**), causing the client to immediately retry over **TCP port 53**. With **DNSSEC**, validating resolvers verify cryptographic
signatures (RRSIG) over record sets against zone DNSKEY records up the delegation chain to the root trust anchor (and NSEC records for authenticated proof of
nonexistence). For missing records, **RFC 2308** distinguishes **NXDOMAIN** (RCODE 3, the domain name does not exist for any type) from **NODATA** (RCODE 0
NOERROR with zero answer records, meaning the name exists for other types, such as having A but no AAAA). Because no answer record exists to supply a TTL, the
authoritative server places the zone's **SOA** record in the Authority section; per RFC 2308 Section 5, the negative cache TTL is strictly
**min(SOA record TTL, SOA.MINIMUM field)**, further capped by resolver ceilings (e.g., 1 hour default in Unbound, 3 hours in BIND). Querying a new host record
*before* creating it caches NXDOMAIN across resolvers for that negative TTL window.

### L2 Neighbor Discovery, Kernel sk_buff Geometry, and the TCP Handshake

After DNS returns an IP, the kernel consults the routing table (ip route) to choose the egress interface and next-hop IP. On a neighbor cache miss, **IPv4 ARP**
broadcasts an ARP Request to ff:ff:ff:ff:ff:ff and receives a unicast ARP Reply carrying the gateway's MAC, whereas **IPv6 NDP** eliminates broadcast storms by
sending an **ICMPv6 Type 135 Neighbor Solicitation** to the target's Solicited-Node Multicast group and receiving an **ICMPv6 Type 136 Neighbor Advertisement**.
Calling socket(AF_INET, SOCK_STREAM, 0) instantiates struct socket and struct sock, representing packet buffers via **struct sk_buff**. struct sk_buff is pure
control metadata whose head pointer addresses a linear buffer containing headers/payload bounded by data, tail (skb->tail = skb->data - skb->head offset), and
end, followed immediately at end by **struct skb_shared_info**, which holds scatter-gather (page, offset, length) fragments. Helpers like skb_reserve(),
skb_put(), and skb_pull() adjust offsets without copying bytes, while skb_clone() duplicates only the sk_buff metadata and splits skb_shared_info.dataref (using
bit 30 to flag payload-only nohdr buffers via __skb_header_release()) so TCP can hold payload pages for retransmission while lower layers prepend fresh L3/L2
headers. During the **TCP 3-way handshake**, connect() moves the client socket to TCP_SYN_SENT and sends **SYN** (Seq=X, negotiating MSS, Window Scale, SACK,
and TSopt timestamps). The server places an incomplete entry into reqsk_queue (bounded by tcp_max_syn_backlog) and replies **SYN-ACK** (Seq=Y, Ack=X+1); if a
SYN flood fills reqsk_queue, **SYN Cookies** encode handshake parameters cryptographically into Seq=Y to avoid stateful allocation. When the client replies
**ACK** (Ack=Y+1) and enters TCP_ESTABLISHED, the server moves the full socket into accept_queue (bounded by net.core.somaxconn). Once established, **CUBIC**
(loss-based) grows cwnd until packet loss occurs, mistaking deep-queue bufferbloat for link capacity and collapsing throughput on lossy WANs, whereas **BBR**
(model-based) tracks bottleneck bandwidth and minimum RTT to pace transmissions at line rate while keeping switch queues near empty.

### TLS 1.3 (1-RTT), HTTP/2 vs. HTTP/3, and NIC DMA / NAPI Polling

In **TLS 1.3**, the client immediately sends ClientHello carrying key shares (e.g., X25519 public keys) alongside cipher suites (TLS_AES_256_GCM_SHA384),
cleartext **SNI** (virtual host routing), and **ALPN** (h2, http/1.1). The server replies with ServerHello (its key share), derives handshake keys via **HKDF**,
and encrypts the rest of its flight (EncryptedExtensions confirming ALPN, X.509 certificate chain, signature proof, and Finished MAC). The client validates the
X.509 chain against its root store and transmits Finished plus encrypted HTTP request frames in **1-RTT** (or **0-RTT** via resumption). **HTTP/2** multiplexes
binary HEADERS and DATA frames over a single TCP socket, meaning one lost TCP segment stalls all streams at the kernel socket buffer (transport Head-of-Line
blocking); **HTTP/3** runs over **QUIC** (UDP/443) with native TLS 1.3 encryption and independent per-stream retransmission, eliminating transport HoL blocking.
At the hardware boundary, **TX** maps sk_buff memory for DMA, writes descriptors into the NIC TX Ring, and writes the tail pointer to a PCIe MMIO **Doorbell**
register so the NIC DMA engine fetches and transmits frames (offloading checksums and LSO/TSO). On **RX**, the NIC verifies wire CRC, hashes flows via RSS, DMAs
frames directly into host RAM addresses pre-populated in the **RX Descriptor Ring**, and raises a hardware **MSI-X** interrupt pinned via
/proc/irq/N/smp_affinity. The top-half IRQ handler masks further hardware interrupts on that queue and schedules **NET_RX_SOFTIRQ**. The **NAPI .poll()** loop
then drains packets in batches without per-packet IRQ overhead, coalescing segments via **napi_gro_receive()** (GRO) until either the RX ring empties
(re-enabling hardware IRQs) or the softirq hits **net.core.netdev_budget** (default **300 packets**) or **net.core.netdev_budget_usecs** (default **2000 µs**).

### Interviewer Follow-Up Traps

1. **Full accept_queue Behavior Under Load:**
   *"When a backend server's accept_queue hits somaxconn under heavy load, what happens when a new client sends the final ACK of the TCP 3-way handshake?"*
   **Answer:** It is controlled by /proc/sys/net/ipv4/tcp_abort_on_overflow. At the default value of 0, the Linux kernel **silently drops** the client's
   incoming ACK so the client remains in ESTABLISHED and retransmits its ACK/data while giving the application brief headroom to drain accept(). Setting
   tcp_abort_on_overflow = 1 instructs the kernel to immediately abort the connection with a TCP RST.
2. **Diagnosing NAPI SoftIRQ Starvation vs. Hardware Ring Drops:** "Throughput stalls on a 100G/400G Linux router, `ip -s link` shows RX drops, and one CPU core
   is pinned in `ksoftirqd`. Where do you check if `netdev_budget` is exhausted, and how do you tune it safely?" **Answer:** Inspect **/proc/net/softnet_stat**
   alongside `ethtool -S <iface>` and `ethtool -g <iface>`. First rule out small hardware RX rings (ethtool -G) and unbalanced IRQ/RSS core pinning
   (/proc/irq/N/smp_affinity). In /proc/net/softnet_stat (one hex line per CPU), if the **third column (squeezed)** climbs continuously under load, NAPI polling
   cycles are terminating with packets still queued because net.core.netdev_budget (300) or net.core.netdev_budget_usecs (2000) ran out; raise netdev_budget
   incrementally (e.g., 600) and netdev_budget_usecs (e.g., 4000) via sysctl.

## Module 3: Interactive SSH Slowness, Tunnel Lag, and VM Troubleshooting Runbook

Effective SSH and VM triage immediately classifies the symptom into one of three non-overlapping phases: **Phase A (Session/Login Setup Delay)**,
**Phase B (Interactive Keystroke Lag)**, or **Phase C (Bulk/Tunnel Throughput Collapse)**.

```text
Symptom Reported on Cloud VM / SSH Session
+-- Phase A: 10-30s delay BEFORE shell prompt appears (interactive typing is fast afterward)
|   +-- Client trace: ssh -vvv user@target
|   |   +-- Hangs before/at auth list -> Server reverse DNS PTR timeout -> Set "UseDNS no" in sshd_config
|   |   +-- Hangs at "gssapi-with-mic" -> Unreachable KDC timeout -> Set "GSSAPIAuthentication no"
|   +-- Hangs AFTER "Authenticated to target" -> Server trace: strace -tt -T -p <sshd_pid>
|       +-- Stalls in poll/ppoll on /run/dbus/system_bus_socket -> pam_systemd.so / systemd-logind hang
|
+-- Phase B: Every keystroke echo lags/stutters (200ms - 2,000ms) in an established shell
|   +-- Path & TCP state: mtr --report --report-cycles 100 && ss -tin 'sport = :22 or dport = :22'
|   |   +-- Persistent loss to final hop, high rttvar / rto, collapsed cwnd -> Network loss / bufferbloat
|   +-- Hypervisor & CPU contention: vmstat 1 && pidstat -u -w 1 && perf record -F 99 -a -g -- sleep 5
|   |   +-- High %st (CPU steal on noisy host) or cgroup cpu.pressure full (cpu.max CFS quota throttling)
|   +-- Memory / Disk stall (even at 0% CPU): iostat -xz 1 && cat /proc/pressure/{cpu,memory,io}
|       +-- High %wa, aqu-sz / await spikes, io/memory PSI full > 5% -> Swap thrashing or D-state I/O block
|
+-- Phase C: Typing is instant, but scp / git / ls -la / SSH tunnel freezes or collapses
    +-- Overlay MTU / PMTUD blackhole: ip -s link && ping -M do -s 1472
    |   +-- Capture blocked ICMP: tcpdump -n -i any icmp and 'icmp[0] == 3 and icmp[1] == 4'
    |   +-- Fix: iptables -A FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
    +-- Encapsulated TCP-over-TCP retransmission meltdown -> Replace TCP tunnel with UDP (WireGuard / QUIC)
    +-- Stateful firewall / NIC ring drops:
        +-- dmesg -T | grep -i "nf_conntrack: table full" -> sysctl net.netfilter.nf_conntrack_{count,max}
        +-- ethtool -S | grep -E "drop|overflow|miss" -> Enlarge RX rings (ethtool -G) / check BGP routes
```

### Command-to-Output Reference Table

| Tool & Exact Invocation | Target Fields / Expected Failure Signature | Root Cause Identified |
| :---- | :---- | :---- |
| ssh -vvv user@10.128.0.42 | Pause at Next authentication method: gssapi-with-mic or pause right after Authentication succeeded (publickey). | GSSAPIAuthentication yes KDC timeout, UseDNS yes reverse PTR lookup stall, or post-auth PAM session block. |
| `strace -tt -T -f -p <sshd_pid>` | <25.012408> duration suffix on poll()/ppoll() over UDP :53 socket or /run/dbus/system_bus_socket. | Pinpoints exact blocking syscall wall-time (-T) with microsecond timestamps (-tt) inside sshd / pam_systemd.so. |
| ss -tin 'sport = :22 or dport = :22' | bbr rtt:4.12/0.05 cwnd:10 rto:204 mss:1460 (healthy) vs rto:1200 rtt:180/95 cwnd:1 retrans:2/19. | Exposes live kernel socket RTT variance (rttvar), retransmission backoff (rto), MSS/PMTU, and collapsed cwnd. |
| `mtr --report --report-cycles 100 <ip>` | Loss% > 0% starting at Hop K and **continuing through the final destination hop**. | Distinguishes real transit packet loss from harmless intermediate router ICMP control-plane rate-limiting. |
| `ping -M do -s 1472 <ip>` + `ip link` | 1472B (+28B IP/ICMP = 1500B) drops/hangs while -s 1422 (1450B) succeeds; ip link shows mtu 1500 over overlay. | **Path MTU Discovery (PMTUD) Blackhole** across VXLAN/Geneve/WireGuard tunnel when DF=1 frames exceed underlay MTU. |
| tcpdump -n -i any icmp and 'icmp[0] == 3 and icmp[1] == 4' | Zero ICMP Type 3 Code 4 (Fragmentation Needed and DF Set) packets arriving back at sender during stalled transfer. | Intermediate firewall/security group dropping ICMP Type 3 Code 4, breaking PMTUD; clamp MSS via TCPMSS --clamp-mss-to-pmtu. |
| vmstat 1 & pidstat -u -d -w 1 | vmstat %st > 5-10 (Steal), %wa > 25, si/so > 0; pidstat shows high involuntary context switches (nvcswch/s). | Noisy-neighbor hypervisor CPU oversubscription (%st), memory swap thrashing, or process blocked in uninterruptible D state. |
| iostat -xz 1 & perf top / perf record -g | iostat %util ~ 100%, elevated await and queue depth (aqu-sz); perf reveals hot kernel spinlocks or kswapd reclaim. | Storage IOPS/bandwidth throttling on boot/scratch volume or kernel CPU contention (unwound cleanly via -fno-omit-frame-pointer). |
| `cat /proc/pressure/{cpu,memory,io}` | some avg10=24.50 ... total=8473920 and full avg10=8.20 ... (plus `/sys/fs/cgroup/<slice>/*.pressure`). | Quantifies exact percentage of wall time tasks stalled waiting for CPU, RAM reclaim, or block I/O. |
| dmesg -T & ethtool -S eth0 | nf_conntrack: table full, dropping packet in dmesg -T; climbing rx_missed / drop / overflow in ethtool -S. | Stateful netfilter nf_conntrack_max exhaustion dropping new flows, or NIC RX ring buffer overflow. |

### Deep-Dive Failure Mechanics: PSI, TCP-over-TCP, and VPC Control-Plane Drift

Linux **Pressure Stall Information (PSI)** solves the blindness of classic 1-minute load averages (which lump CPU runqueue wait and disk D-state wait into one
lagging number) by exporting 10s, 60s, and 300s stall percentages plus cumulative microseconds (total). **some** tracks the share of time *at least one* task
was delayed on the resource (tail-latency impact), while **full** tracks the share of time **all non-idle tasks** stalled simultaneously, wasting CPU cycles
completely. At the host system level, /proc/pressure/cpu full is undefined and always reports 0.00 (since kernel 5.13), whereas inside cgroup2 (cpu.pressure),
full spikes whenever every runnable task in the container/VM slice is throttled by cpu.max or starved by outside host threads. Daemons can also write
`"<some|full> <stall_us> <window_us>"` (for example, "full 50000 1000000" for a 50 ms stall in a 1s window) to /proc/pressure/* and wait on epoll() for POLLPRI
without polling loops. Inside encapsulated tunnels, **TCP-over-TCP meltdown** occurs when an inner TCP stream runs inside an outer TCP tunnel (such as ssh -w
tun/tap forwarding) over a lossy link: when one outer packet drops, the outer TCP stack stalls delivery to retransmit in order while the inner TCP timer expires
and queues duplicate retransmissions into the stalled outer buffer, causing cascading congestion collapse. Finally, in cloud environments, always correlate host
packet drops with **VPC BGP control-plane state**: for example, in Nebius's March 13, 2025 Managed Kubernetes networking post-mortem, a host VPC control-plane
bug partially ignored BGP **Route Distinguishers** on VM IP alias (prefix delegation) updates, causing two route announcements followed by a single withdrawal
to erase both active data-plane routes (and making naive release rollback fail because reversing the Route Distinguisher values replayed the exact same
route-erasing BGP sequence), highlighting why monitoring active data-plane route counts and drop counters is essential.

### Interviewer Follow-Up Traps

1. **0% CPU Usage in top, Yet Every SSH Keystroke Freezes for 2 Seconds:** *"You manage to log into a VM and run top, which shows 99.5% id (idle CPU) and 0.0%
   us, yet typing every character in bash stutters by 2 seconds. What are your top three suspects and exact verification commands?"* **Answer:** First, check
   **uninterruptible synchronous I/O or memory stalls** via cat /proc/pressure/io /proc/pressure/memory and iostat -xz 1 (e.g., bash history sync, audit
   logging, or NSS/PAM blocked on a wedged disk or shared filesystem mount putting tasks into D state while CPU sits idle). Second, if inspecting from inside a
   containerized pod/login node, check **cgroup CFS bandwidth throttling** (cpu.stat throttled_usec and /sys/fs/cgroup/cpu.pressure full), where host CPUs are
   99% idle globally while the specific cgroup quota is exhausted. Third, check **network packet loss or RX ring drops** (ss -tin retrans/rto and ethtool -S
   eth0), which stalls TCP echo packets on the wire without consuming guest CPU.

## Module 4: Virtualization vs. Containerization and Nebius's KubeVirt Architecture

Operating a multi-tenant AI cloud requires delivering bare-metal GPU and InfiniBand RDMA performance while enforcing strict hardware isolation between untrusted
customer kernels and orchestrating capacity through a unified Kubernetes control plane.

### Architectural Comparison Matrix

| Dimension | Type-1 Hypervisor (Bare-Metal) | Type-2 Hypervisor (Hosted) | KVM (kvm.ko) + QEMU | Linux Containers (OCI / runc) | MicroVMs (Firecracker / Kata) | Nebius KubeVirt GPU Pattern |
| :---- | :---- | :---- | :---- | :---- | :---- | :---- |
| **Execution Model** | Microkernel hypervisor runs directly on hardware. | User-space VMM runs atop general-purpose host OS. | kvm.ko turns Linux into a Type-1 hypervisor; QEMU runs as a host process. | Processes execute natively on the shared host Linux kernel. | KVM paired with minimal VMM (Firecracker strips legacy BIOS/PCI; Cloud Hypervisor keeps slim PCI). | Kubernetes CRDs schedule QEMU/KVM VMs inside virt-launcher Pods. |
| **CPU & Memory Translation** | VT-x/AMD-V + hardware EPT/NPT. | Host OS scheduling + VT-x or software translation. | VT-x **VMCS** / AMD **VMCB** / ARM **EL2** + 2D **EPT/NPT/Stage-2**. | None (direct host page tables, 0% translation overhead). | VT-x/AMD-V/EL2 + EPT/NPT. | VT-x/AMD-V/EL2 + HugePages + NUMA pinning + EPT/SMMUv3. |
| **Isolation Boundary** | Hardware VMX Non-Root + IOMMU. | Host user-space process + VMX. | VMX Non-Root + containerized/sandboxed QEMU process. | Software kernel isolation: namespaces, cgroups v2, seccomp-bpf, Capabilities. | VMX Non-Root + minimal jailer user-space surface. | Dual boundary: Hardware VMX Non-Root + IOMMU DMA guard inside isolated K8s Pod. |
| **I/O Datapath** | Native hypervisor drivers / SR-IOV. | Emulated software devices; high context-switch cost. | virtio-net/virtio-blk (vhost-net kernel thread, vhost-user shared memory). | Host veth / eBPF routing + OverlayFS union mounts. | virtio-mmio (Firecracker lacks arbitrary PCIe GPU passthrough). | **VFIO** direct PCIe passthrough for GPUs & ConnectX IB; **virtio-fs** (virtiofsd) for shared filesystems. |
| **Footprint & Startup** | Static RAM reservation; tens of seconds to minutes. | High per-VM overhead; seconds. | Static (or ballooned) guest RAM; boots in seconds. | Milliseconds; near-zero memory overhead. | <50 ms boot; ~5 MB VMM memory overhead. | Pinned guest RAM for VFIO DMA; boots in seconds. |

### Kernel Mechanics: KVM, virtio / vhost, VFIO, and Containers

Under **KVM (kvm.ko)**, Intel VT-x and AMD-V divide execution into **VMX Root** (hypervisor) and **VMX Non-Root** (guest VM), storing per-vCPU guest/host
register and exit controls inside a 4 KB hardware **VMCS** (Virtual Machine Control Structure). kvm.ko enters the guest via VMLAUNCH/VMRESUME; instructions
execute natively on the CPU until a privileged operation (such as INVD, CPUID, I/O port access, or unmapped MMIO) triggers a **VM-Exit** back to kvm.ko. Memory
translation uses **Two-Dimensional Page Tables** (Intel **EPT**, AMD **NPT**, or ARM **Stage-2**), where guest CR3 maps Guest Virtual Address (GVA) to Guest
Physical Address (GPA) and hardware EPT maps GPA to Host Physical Address (HPA), backed by **HugePages** on GPU hosts to minimize TLB miss page-walk latency.
For paravirtualized I/O, **virtio** exposes shared-memory split/packed ring buffers (**Virtqueues**: Available Ring and Used Ring). Standard QEMU virtio
emulation bounces every I/O kick out to user-space QEMU, incurring expensive context switches. **vhost-net** moves ring processing into a host kernel thread
(`vhost-<pid>`) signaled via eventfd, bypassing QEMU on packet data paths. **vhost-user** shifts ring processing over shared mmap memory to an external,
independently sandboxed user-space daemon on the host, such as DPDK for networking or **virtiofsd** for shared filesystems. Conversely, **Linux Containers**
share the single host Linux kernel, isolating workloads via **namespaces** (pid, net, mnt, ipc, uts, user, cgroup), **cgroups v2** unified resource controllers
in /sys/fs/cgroup, **seccomp-bpf** syscall filters (rejecting blocked syscalls with EPERM), dropped POSIX **Capabilities**, and **OverlayFS** layered
filesystems. Even in Nebius's open-source **Soperator** (which runs Slurm login, controller, and worker nodes as Kubernetes Pods inside a *single* tenant's
cluster using a ReadWriteMany shared root "jail", a custom Slurm **SPANK plugin** that enters mount namespaces and calls pivot_root with bind-mounted host /dev,
/proc, /tmp, and /run, and OpenSSH ChrootDirectory), Nebius explicitly notes that GPU worker pods require privileged container permissions, explaining why
untrusted multi-tenant cloud compute requires hardware-virtualized VMs rather than plain containers.

### Nebius's KubeVirt + VFIO + virtio-fs GPUaaS Architecture

```text
+---------------------------------------------------------------------------------------------------+
| Nebius Bare-Metal GPU Worker Node                                                                 |
| +-----------------------------------------------------------------------------------------------+ |
| | Kubernetes virt-launcher Pod                                                                  | |
| | +-----------------------------------------------------+ +-----------------------------------+ | |
| | | QEMU / KVM Process -> Customer Guest VM             | | Sandboxed virtiofsd Daemon        | | |
| | | [Native CUDA Driver]   [InfiniBand libibverbs]      | | (Hardened untrusted-FUSE server)  | | |
| | |          |                        |                 | +-----------------+-----------------+ | |
| | |          |                        |                 |   ^ vhost-user    | ^ DAX Window      | |
| | |          |                        |                 |   | Virtqueue     | | (PCI BAR)       | |
| | |          |                        |                 | +-----------------+-----------------+ | |
| | |          |                        |                 | | [Guest Linux FUSE / virtiofs]     | | |
| | +----------+------------------------+-----------------+ +-----------------+-----------------+ | |
| +------------|------------------------|-------------------------------------|-------------------+ |
|              | Zero-Copy VFIO DMA     | Zero-Copy GPUDirect RDMA            | Host VFS Syscalls   |
| +------------v------------------------v-------------------------------------v-------------------+ |
| | Host Linux Kernel (kvm.ko + vfio-pci / iommufd + Hardware IOMMU / SMMUv3 DMA Guard)           | |
| +------------+------------------------+-------------------------------------+-------------------+ |
|              v                        v                                     v                     |
|    [Physical NVIDIA GPU]   [Physical ConnectX-7/8 IB NIC]       [Encrypted Host Storage Mount]    |
+---------------------------------------------------------------------------------------------------+
```

Nebius has been a production **KubeVirt** adopter since 2023, using Kubernetes Custom Resources, Operators, and Dynamic Resource Allocation (**DRA**,
dra-driver-nvidia-gpu mounting /dev/vfio/* via CDI and device PCI metadata into virt-launcher, including KubeVirt v1.9.0's /dev/vfio/devices/vfioN IOMMUFD fix
for ARM64 SMMUv3 GPU passthrough) to schedule VMs across tens of thousands of GPUs:

1. **Direct Hardware Access via vfio-pci / iommufd**: Host preparation enables BIOS and kernel IOMMU (intel_iommu=on or amd_iommu=on with iommu=pt), ensures
   host daemons (nvidia-persistenced, dcgm v4.5.0+) release /dev/nvidia* handles, and binds whole physical GPUs and dedicated ConnectX-7 InfiniBand NICs to
   vfio-pci. QEMU boots **OVMF** (UEFI) on the q35 chipset with an enlarged 64-bit PCIe MMIO aperture (q35-pcihost.pci-hole64-size / X-PciMmio64Mb or dynamic
   EDK2 MMIO sizing) to map multi-hundred-gigabyte GPU BAR1 HBM apertures, validates MaxReadReq, and attaches a **pvpanic** device (port 0x505 / PCI BAR0
   emitting QMP GUEST_PANICKED or GUEST_CRASHLOADED events when crash_kexec_post_notifiers is set). Inside the VM, guest CUDA drivers and InfiniBand verbs
   (libibverbs) execute native GPUDirect RDMA at near-100% bare-metal throughput without host kernel traps.
2. **Encrypted Shared Storage via virtio-fs (virtiofsd)**: Training clusters require shared POSIX filesystems mounted across many VMs for datasets and
   checkpoints. Rather than exposing storage networks or storage cluster credentials inside untrusted guest VMs, the host mounts the encrypted shared filesystem
   (backed by high-speed parallel engines such as WEKA/VAST tiers) and exports a named mount tag into the guest (modprobe virtiofs, Linux >= 5.4) via a
   hardened, sandboxed **virtiofsd** daemon over **vhost-user**.
3. **Exact Isolation and Performance Trade-Offs**:
   - *Static Memory Pinning, Whole-Device Granularity, & No Live Migration*: VFIO DMA requires pinning guest physical pages in host RAM, preventing memory
     overcommit and live migration, while whole-GPU vfio-pci passthrough allocates complete physical GPUs rather than host-sliced MIG/time-slicing (and
     attaching a new shared filesystem to an existing Nebius Compute VM requires a stop/start cycle).
   - *virtio-fs IPC Overhead vs. DAX Window Address-Space Cost*: Without DAX, file operations traverse vhost-user FUSE requests to virtiofsd. Enabling the
     **virtio-fs DAX Window** exposes a shared-memory PCI BAR coordinated between virtiofsd and QEMU mmap, mapping host page-cache frames directly into guest
     address space (bypassing guest page cache and virtiofsd on mapped reads/writes), at the trade-off of larger VM address-space reservation and QEMU mapping
     setup/teardown cost when cycling a small DAX window.

### Interviewer Follow-Up Traps

1. **Malicious DMA Escape from a VFIO-Assigned GPU:** *"If a tenant has root inside a KubeVirt VM with raw VFIO access to an H100 GPU, can they program the
   GPU's DMA engine to read another tenant's VM RAM on the same host?"* **Answer:** No, provided **Hardware IOMMU isolation** and
   **PCIe Access Control Services (ACS)** are enforced. Every device in the VM's IOMMU group is bound to an isolated hardware IOMMU translation table (DMAR /
   AMD-Vi / SMMUv3) mapping *only* that guest's GPA -> HPA memory; out-of-bounds DMA accesses trigger an immediate hardware IOMMU translation fault. On
   fractional multi-tenant nodes sharing a PCIe switch, PCIe ACS must also remain enabled on switch downstream ports so peer-to-peer TLPs cannot bypass the Root
   Complex IOMMU (or all devices in that IOMMU group must be assigned exclusively together).
2. **Guest Kernel Panics Silently Disappearing When kdump Is Enabled:** "Your virtualization platform attaches QEMU `-device pvpanic-pci` to detect crashed
   customer VMs via QMP `GUEST_PANICKED` events, yet VMs with Linux `kdump` enabled reboot on crash without ever firing a `pvpanic` event to your orchestrator.
   Why?" **Answer:** By default in the Linux kernel, when kdump (crash_kexec) is armed, panic() jumps directly into the crash kernel *before* executing
   panic_notifier_list callbacks (which is where the guest pvpanic driver writes to port 0x505 / BAR0)! To emit GUEST_CRASHLOADED to QEMU/KubeVirt while still
   letting kdump capture a vmcore, the guest kernel must boot with crash_kexec_post_notifiers (or write Y to
   /sys/module/kernel/parameters/crash_kexec_post_notifiers).

## Module 5: Database Internals: Cursors, Indexing Data Structures, and Fleet State

Cloud control planes combine relational transactional stores (**PostgreSQL**) for strongly consistent resource metadata with distributed Log-Structured
Merge-tree (**LSM**) engines (**YDB**, **RocksDB**, **Cassandra**) for high-ingest fleet state and telemetry.

### Client-Side vs. Server-Side Cursors, PgBouncer Pitfalls, and Keyset Pagination

```text
Client-Side Cursor (Default psycopg behavior):
  [Worker] --- SELECT * (10M rows) ---> [PostgreSQL] === Streams entire 10M-row result into libpq RAM ===> OOM!

Server-Side Portal / Cursor (DECLARE cur NO SCROLL CURSOR / psycopg conn.cursor(name="cur")):
  [Worker] --- BEGIN; DECLARE cur ---> [PostgreSQL] (Pins MVCC backend_xmin snapshot -> blocks global VACUUM!)
  [Worker] --- FETCH 1000 FROM cur --> [PostgreSQL] === Streams 1,000 rows (flat O(batch) client RAM) ===> OK
```

Executing a large scan with a **client-side cursor** pulls the entire result set over the socket into client heap RAM before yielding rows, risking OOM-Killed
crashes on million-row state tables. A **server-side cursor** (DECLARE scan_cur CURSOR FOR ... + FETCH 1000, or conn.cursor(name="scan_cur") with itersize =
1000 in psycopg2/psycopg3) keeps memory flat on the client, but pins the transaction and its backend_xmin snapshot open in pg_stat_activity. Consuming a WITHOUT
HOLD cursor slowly over hours **blocks VACUUM from reclaiming dead tuples across the entire database** and risks termination by
idle_in_transaction_session_timeout. Adding **WITH HOLD** allows the cursor to survive COMMIT without holding back VACUUM afterward, at the upfront cost of
materializing the result on the server at COMMIT time. When routing through **PgBouncer in transaction pooling mode** (which assigns a backend PostgreSQL
connection to a client *only* from BEGIN to COMMIT and returns it to the pool immediately afterward), session-level features break across transaction
boundaries:

| PostgreSQL Feature | PgBouncer Session Pooling | PgBouncer Transaction Pooling | Production Safe Pattern |
| :---- | :---- | :---- | :---- |
| **WITHOUT HOLD CURSOR** | Yes | **Yes** *(strictly inside BEGIN ... COMMIT)* | Consume rapidly inside one short transaction, or use **Keyset Pagination**. |
| **WITH HOLD CURSOR** | Yes | **Never** *(backend rotates on COMMIT!)* | Replace cross-transaction cursors with stateless Keyset Pagination. |
| **Prepared Statements** | Yes | SQL PREPARE: **Never**; Protocol plans: **Yes if max_prepared_statements > 0** | Configure max_prepared_statements in PgBouncer, or disable client auto-prepare (prepare_threshold=None)75. |
| **SET / RESET & LISTEN** | Yes | **Never** (NOTIFY works; SET & LISTEN fail) | Use transaction-local SET LOCAL, and route LISTEN workers via direct/session-pooled ports. |
| **Temp Tables & Advisory Locks** | Yes | ON COMMIT DROP works; PRESERVE ROWS & session advisory locks: **Never** | Use CREATE TEMP TABLE ... ON COMMIT DROP and pg_advisory_xact_lock(). |

For API endpoints and background fleet sweeps across pooled connections, **Keyset (Cursor) Pagination** (WHERE (created_at, id) < ('2026-10-30 14:00:00',
'uuid-9482') ORDER BY created_at DESC, id DESC LIMIT 100) traverses a composite B+Tree index directly to the seek boundary in **O(log N)** time, whereas naive
LIMIT 100 OFFSET 500000 executes an **O(N)** scan that fetches and discards 500,000 tuples on every page.

### Indexing Data Structures and LSM Compaction Strategies

| Data Structure | Internal Storage Mechanics | Read Path & Complexity | Write Amplification & Maintenance Cost | Primary Infrastructure Use-Case |
| :---- | :---- | :---- | :---- | :---- |
| **B+Tree** *(PostgreSQL, InnoDB)* | Balanced n-ary tree of fixed-size pages (8 KB PG, 16 KB InnoDB); internal routing keys + doubly-linked leaf pages for sequential range scans. | O(log N) point lookups and ordered range scans. | **High on random writes**: modifying 1 row rewrites a whole 8 KB/16 KB page; full pages trigger **page splits** (mitigated by tuning fillfactor < 100). | Relational PKs, composite keyset pagination, range/expiration indexes. |
| **LSM-Tree + SSTables + Bloom** *(YDB, RocksDB, Cassandra)* | Append-only **WAL** + in-memory **MemTable** (SkipList) flushed sequentially into immutable sorted **SSTables** with **Bloom filters** (0% false negatives). | Checks MemTable + Bloom filters + overlapping SSTables across tiers/levels. | Sequential disk writes only; background **compaction** rewrites valid keys and purges deleted **tombstones** (WA ~4 in YDB size-tiered; 10–30 in RocksDB leveled). | High-ingest GPU telemetry, distributed key-range tablets (DataShards), event logs. |
| **Hash Index** *(PostgreSQL)* | Dynamic hash buckets mapping hash(key) to heap tuple pointers. | **O(1) exact equality (=) only**; cannot execute range queries or ORDER BY. | Low to moderate (O(1) updates, costly on bucket resize; no unique constraints). | Exact-match lookups on long high-cardinality strings or hashes. |
| **GiST** *(Generalized Search Tree)* | Extensible balanced search tree with potentially lossy bounding predicates (Recheck Cond). | O(log N) to O(N) depending on predicate overlap. | Moderate update cost; handles frequent updates much better than unbatched GIN. | IP subnet/CIDR containment, geometric/range overlap queries, pg_trgm similarity. |
| **GIN** *(Generalized Inverted Index)* | B-tree of unique extracted element keys pointing to TID **posting lists** or B-tree **posting trees** (unidirectional page links) + unsorted **fastupdate pending list**. | Fast Bitmap Index Scan across multi-key containment; slows if pending list grows large. | **Very high**: 1 heap row extracts many keys. fastupdate=on batches writes into pending list up to gin_pending_list_limit (4MB default). | Kubernetes/VM JSONB metadata labels (@> with compact jsonb_path_ops), arrays, tsvector full-text. |

Across production LSM engines, compaction strategy selection arbitrates between **Write Amplification (WA)**, **Read Amplification (RA)**, and
**Space Amplification (SA)**. In **YDB**, primary-key-sharded tablets (**DataShards**) use **Size-Tiered Compaction**, flushing 4 MB Generation-0 SSTables,
compacting them into 40 MB Generation-1 SSTables, and merging into 400 MB to multi-GB higher generations. Size-tiered compaction holds DataShard WA near **4x**,
at the cost of up to **30% garbage** (primarily tombstones from deleted rows) and checking up to **18 SSTables** on random reads, compared to **<10% garbage**
and **~13 SSTables** in **Leveled Compaction** (where RocksDB typically incurs 10–30x WA, trimmed by >10% in RocksDB 7.8+ via dynamic next-level file-boundary
alignment). Crucially, in distributed storage stacks, write amplification compounds across layers: in YDB production benchmarks, a **3.5 GB/s** user write
stream expands to **14 GB/s** leaving DataShards (4x WA) and reaches **90 GB/s** on physical NVMe/SSD drives after distributed storage replication and
lower-level LSM/drive amplification. Furthermore, because normal compaction stops when writes cease, YDB's central **SchemeShard** schedules throttled
**Background Compaction** every 3 days across 1M+ DataShards via dual round-robin Time and Read-Amplification queues (aided by MVCC per-version SST histograms),
cutting database disk footprint by up to **20%** while raising DataShard WA by just **12%** (from 2.8 to 3.2). Meanwhile, **Apache Cassandra 5.0+** introduced
the **Unified Compaction Strategy (UCS, CEP-26)**, which shards token ranges across parallel compactor threads (avoiding classic STCS's 2x-tier temporary disk
space spike) and accepts per-level scaling_parameters such as 'T4, T4, L10' to blend write-friendly tiered merges at shallow levels with read-optimized leveled
merges at deep levels online.

```text
YDB Compound Write Amplification & SchemeShard Background Compaction:
  [Logical Client Writes: 3.5 GB/s] --> [MemTable + WAL] --> [DataShard Size-Tiered SSTables: 4MB -> 40MB -> 400MB+]
                                                                     | (4x Logical DataShard WA = 14 GB/s)
                                                                     v
  [SchemeShard Coordinator] ----(3-day Time + RA Queues)---> [Distributed VDisk/PDisk Replication + NVMe WA = 90 GB/s]
  (Drip-feeds cold-shard tombstone purges: -20% disk footprint, +12% WA from 2.8 to 3.2, zero compaction storms)
```

### Interviewer Follow-Up Traps

1. **Latency Spikes on PostgreSQL JSONB GIN Indexes:** *"You add a GIN index on a JSONB node-metadata column. 99% of INSERT statements finish in under 1 ms, but
   occasionally a single foreground INSERT hangs for hundreds of milliseconds, and SELECT latency degrades between VACUUM runs. Why?"* **Answer:** By default,
   GIN enables fastupdate = on with gin_pending_list_limit = 4MB. Foreground INSERTs cheaply append extracted keys to an unsorted pending list (which every
   SELECT must linearly scan in addition to the main B-tree!), until
   **whichever foreground INSERT pushes the pending list past 4MB is forced to synchronously bulk-merge the entire list into the main GIN B-tree**. Mitigate by
   indexing with jsonb_path_ops (smaller hashed paths for @>), running aggressive autovacuum or scheduled gin_clean_pending_list() calls, or setting WITH
   (fastupdate = off) if deterministic tail write latency outweighs bulk write speed.
2. **Unreclaimed Tombstones on Cold Shards in LSM Databases:** *"In an LSM-backed fleet state store, you delete 80% of historical deployment records from a
   shard and stop writing to it. Why doesn't disk usage drop, and why wouldn't you just trigger simultaneous full compactions across all shards?"* **Answer:**
   Standard LSM deletes write **tombstone markers** into new SSTables, and normal compaction triggers only when active write streams violate SSTable count or
   size invariants; if writes stop, tombstones and shadowed records sit uncollected on disk indefinitely. However, triggering autonomous full compactions
   simultaneously across hundreds of thousands of shards causes a **compaction storm** that saturates distributed storage bandwidth (where 1 GB/s of logical
   writes can amplify >25x at physical disks). Production engines like YDB solve this via centralized coordinator queues (SchemeShard) that drip-feed background
   compactions across shards ordered by elapsed time and read-amplification severity.

## Module 6: Python Concurrency, Optimization, and Ecosystem Internals

Python powers Nebius's bare-metal provisioning controllers, network automation, and data pipelines. Understanding CPython's runtime evolution from
**Python 3.12 through Python 3.15** (released October 2026) is essential for designing non-blocking, multi-core infrastructure services.

### CPython 3.12 to 3.15 Evolution and PEP 703 Free-Threading (nogil)

| CPython Release | Core Concurrency, Interpreter, and Profiling Milestones | Single-Threaded nogil Penalty & ABI Status |
| :---- | :---- | :---- |
| **Python 3.12** *(Oct 2023)* | **PEP 684** per-interpreter GIL isolation at the C-API level, laying groundwork for parallel subinterpreters. | Standard GIL build only. |
| **Python 3.13** *(Oct 2024)* | **PEP 703** *experimental* free-threaded mode (--disable-gil) + initial experimental JIT. | **20–40% slowdown** on single-threaded code; scalability and thread-safety limits. |
| **Python 3.14** *(Oct 2025)* | **PEP 779** makes free-threading **officially supported**; **concurrent.interpreters** & **InterpreterPoolExecutor** (PEP 734); Unix ProcessPoolExecutor defaults to **'forkserver'**; **python -m asyncio ps / pstree PID** & sys.remote_exec() (PEP 768). | **0–10% slowdown** (**0% on ARM**, **~5–10% on Linux GCC**) via enabling the PEP 659 specializing adaptive interpreter in free-threaded mode. |
| **Python 3.15** *(Oct 2026)* | **Stable Free-Threaded C ABI (abi3t, Py_TARGET_ABI3T, PEP 803/820/793)**; **lazy import** soft keyword (PEP 810); default **-fno-omit-frame-pointer** (PEP 831) for perf/eBPF; **Tachyon** sampling profiler (profiling.sampling --async-aware, PEP 799); LLVM 21 tracing JIT with register allocation. | Unified/stable C ABI across GIL and free-threaded builds; free-threading installed by default on official macOS builds. |

Removing the **Global Interpreter Lock (GIL)** under **PEP 703** required replacing one coarse interpreter mutex with five fine-grained runtime invariants:

1. **Biased Reference Counting (Thread Ownership)**: Every object tracks an owning thread that updates a local reference count non-atomically on the fast path,
   while non-owning threads update a separate shared reference count via atomic CPU operations.
2. **Deferred & Speculative Reference Counting**: Top-level/immortal objects skip refcount churn during concurrent reads (deferring reclamation until GC runs),
   while list/dict reads speculatively increment refcounts and verify membership.
3. **mimalloc + Quiescent-State-Based Reclamation (QSBR)**: CPython replaced its allocator with thread-safe **mimalloc**, holding freed list/dict backing memory
   until all threads reach a quiescent safe point so lock-free readers never dereference dangling pointers.
4. **Per-Object Critical Sections & Stop-the-World Safe Points**: Lightweight deadlock-free critical sections protect concurrent container mutations locally,
   while rare structural mutations (like modifying a type) briefly pause running threads.
5. **C-Extension Compatibility Rules**: C extensions must protect C global state, keep legacy GIL acquire/release calls intact (repurposed by the runtime to
   track blocking states for stop-the-world pauses!), and explicitly declare free-threading support;
   **loading a single unmigrated C extension causes CPython to emit a warning and dynamically re-enable the GIL across the whole process**.

### Comparing threading, multiprocessing, subinterpreters, and asyncio

| Concurrency Model | Runtime / OS Mechanism | Target Bottleneck | Production Hazards & Mitigations |
| :---- | :---- | :---- | :---- |
| **asyncio (uvloop)** | Single-threaded cooperative event loop over epoll(7) / kqueue(2) (libuv in uvloop). | High-fanout network I/O (1,000s of BMCs, switches, SSH sessions, HTTP APIs). | **Blocking call starvation**: one synchronous I/O or CPU loop freezes all tasks. In 3.14+, get_event_loop() raises RuntimeError when no loop exists and EventLoopPolicy is deprecated; use asyncio.run(main(), loop_factory=uvloop.Loop)88. |
| **threading / ThreadPoolExecutor** | OS POSIX pthreads sharing process memory. | Blocking I/O libraries (paramiko), or parallel CPU in 3.14t/3.15t (nogil). | Zero pure-Python CPU speedup on GIL builds; requires explicit locks on shared state; use -X thread_inherit_context / -X context_aware_warnings when needed. |
| **InterpreterPoolExecutor** *(Python 3.14+)* | Isolated subinterpreters (PEP 684/734) running in parallel inside **one OS process**. | Multi-core CPU-bound Python tasks without multi-process RAM overhead. | Isolated share-nothing heaps (CSP/Actor model); requires C extensions to support multi-phase initialization. |
| **multiprocessing / ProcessPoolExecutor** | Separate OS processes via fork, forkserver (3.14+ Unix default), or spawn. | Heavy isolated CPU crunching; sandboxing crash-prone C/CUDA libraries. | **fork deadlocks & CoW memory bloat**: os.fork() in multi-threaded processes copies locked mutexes (deadlocking children), and CPython Py_INCREF writes dirty read-only Copy-on-Write pages! Use forkserver/spawn + multiprocessing.shared_memory to avoid pickle IPC tax. |

### Infrastructure Python Stack Idioms and Backpressure Control

```text
[HTTP Ingress] -> FastAPI (async def) -> Pydantic v2 (Rust pydantic-core JSON validation)
                                                  |
       +------------------------------------------+------------------------------------------+
       v                                          v                                          v
[httpx / aiohttp]                  [SQLAlchemy v2 Async + psycopg3]           [asyncssh + Semaphore]
(Singleton AsyncClient pool)       (Non-blocking DB pool, no sync ORM)        (1,000+ OOB/host nodes)
```

In production orchestrators, combine **FastAPI** with **Pydantic v2** (whose Rust pydantic-core engine validates JSON wire bytes without Python object loops),
**httpx** / **aiohttp** singleton connection pools, **SQLAlchemy v2** async sessions over **psycopg v3**, **asyncssh** (replacing thread-blocking paramiko to
manage thousands of hosts concurrently on one loop), and **pytest** (pytest-asyncio, Executor.map(..., buffersize=N) backpressure). For live production
debugging without restarting services, Python 3.14+ provides **`python -m asyncio ps <PID>`** (flat task/stack table) and **`python -m asyncio pstree <PID>`**
(hierarchical coroutine await tree showing exact deadlocks/blockers), while Python 3.15 adds **python -m profiling.sampling --async-aware --live** (Tachyon):

```python
import asyncio
import logging
import time
import asyncssh

log = logging.getLogger(__name__)


def start_loop_starvation_watchdog(threshold_sec: float = 0.1) -> asyncio.Task[None]:
    """Monitors epoll event-loop responsiveness for accidental CPU or sync-I/O blocks."""
    loop = asyncio.get_running_loop()

    async def _monitor() -> None:
        while True:
            t0 = time.monotonic()
            await asyncio.sleep(threshold_sec)
            elapsed = time.monotonic() - t0
            if elapsed > threshold_sec * 1.5:
                log.warning("Event loop blocked for %.4fs", elapsed - threshold_sec)

    return loop.create_task(_monitor(), name="loop-starvation-watchdog")


async def run_bounded_fleet_check(
    hosts: list[str], concurrency: int = 128
) -> dict[str, str]:
    """Applies Semaphore + Queue/TaskGroup backpressure over asyncssh connections."""
    sem = asyncio.Semaphore(concurrency)
    outputs: dict[str, str] = {}

    async def _probe(host: str) -> None:
        async with sem:
            async with asyncssh.connect(host, connect_timeout=3.0) as conn:
                res = await asyncio.wait_for(
                    conn.run("uname -r", check=True), timeout=5.0
                )
                outputs[host] = res.stdout.strip()

    async with asyncio.TaskGroup() as tg:
        for host in hosts:
            tg.create_task(_probe(host), name=f"probe-{host}")
    return outputs
```

### Interviewer Follow-Up Traps

1. **Executing CPU-Bound Code Inside an Async FastAPI Service:** *"How do you run a 300 ms pure-Python AST/topology graph computation inside a high-QPS FastAPI
   async def endpoint without stalling epoll I/O, and why did upgrading to Python 3.14 break a legacy ProcessPoolExecutor worker that relied on unpicklable
   global state?"* **Answer:** Offload the function via await asyncio.get_running_loop().run_in_executor(pool, compute_fn, arg) using **ProcessPoolExecutor** or
   Python 3.14's in-process **InterpreterPoolExecutor** (never ThreadPoolExecutor on a GIL-enabled build, because the worker thread will contend on the GIL and
   starve the event-loop thread!). In Python 3.14, Unix ProcessPoolExecutor changed its default start method from 'fork' (which inherited mutable globals
   without pickling, at the risk of multi-threaded mutex deadlocks) to **'forkserver'**, requiring all arguments and state passed to workers to be cleanly
   picklable (or shared via SharedMemory).
2. **Silent GIL Re-Activation in Free-Threaded Python (3.14t / 3.15t):** *"You deploy a multi-threaded telemetry parser on free-threaded Python 3.14t, verify 8x
   core scaling in unit tests, and then import a single third-party monitoring C extension in production. Suddenly throughput drops 8x back to 1 core without
   crashing. What happened?"* **Answer:** If any imported C extension module does not explicitly declare free-threading support (Py_MOD_GIL_NOT_USED / abi3t in
   3.15), **CPython emits a runtime warning and automatically re-enables the GIL globally across the entire interpreter process** to prevent C-level memory
   corruption! Always audit wheels in CI (sys._is_gil_enabled()) before rolling out nogil services.

## Module 7: Hardware Inside a Modern Datacenter GPU Server

Modern AI clouds deploy two distinct server architectures: **8-GPU SXM Baseboard Nodes** (HGX H100, HGX H200, and HGX B200 hosted by dual-socket x86 CPUs) and
**Rack-Scale Liquid-Cooled Superclusters** (GB200 NVL72, GB300 NVL72, and next-generation Vera Rubin NVL72 built around ARM64 CPUs coherently coupled to GPUs
over NVLink-C2C).

### Internal Datapath Topologies: 8-GPU HGX Node vs. GB200 NVL72 Compute Tray

```text
[A] 8-GPU HGX H100 / H200 / B200 Server Topology:
    [x86 CPU Socket 0 (DDR5)] <========= UPI / Infinity Fabric =========> [x86 CPU Socket 1 (DDR5)]
       |                 |                                                   |                 |
  [NVMe U.2/E1.S]  [2x PCIe Gen5 Switches + Retimers]              [2x PCIe Gen5 Switches]  [2x 100/200G North-South NICs]
                         | (1:1 Local PCIe Subtrees)                     | (1:1 Local PCIe Subtrees)
                   [GPUs 0..3] + [4x 400G CX-7 NICs]               [GPUs 4..7] + [4x 400G CX-7 NICs]
                         +--------------------\       /--------------------+
                                               v     v
                                [4x On-Board NVSwitch Crossbar (900 - 1,800 GB/s/GPU)]

[B] GB200 NVL72 1RU Compute Tray (18 Trays + 9 NVLink Switch Trays = 72-GPU Single NVLink Domain):
    [Superchip 0: 1x Grace ARM64 CPU (480GB LPDDR5X)]     [Superchip 1: 1x Grace ARM64 CPU (480GB LPDDR5X)]
                         |  900 GB/s Coherent NVLink-C2C                       |  900 GB/s Coherent NVLink-C2C
    [BlueField-3]  [Blackwell GPU 0] + [Blackwell GPU 1]  [Blackwell GPU 2] + [Blackwell GPU 3]  [BlueField-3]
    [+ E1.S SSDs]     | (400G CX-7)       | (400G CX-7)      | (400G CX-7)       | (400G CX-7)   [+ M.2 Boot ]
                      +-------------------+------------------+-------------------+
                                          v (Rear Blind-Mate Copper Backplane)
                      [9x 1RU NVLink Switch Trays (18x 72-Port NVSwitches = 130 TB/s Rack Fabric)]
```

### Subsystem-by-Subsystem Hardware Specifications

| Hardware Subsystem | 8-GPU HGX H100 / H200 / B200 Node | GB200 NVL72 1RU Compute Tray & Rack |
| :---- | :---- | :---- |
| **Host CPUs & System RAM** | **Dual-Socket x86_64** (4th/5th Gen Intel Xeon or AMD EPYC 9004); 24–32 DIMM slots up to 6–8 TB DDR5-4800/5600 across 2 NUMA sockets. | **2x Grace ARM64 CPUs per tray** (36/rack): 72 Arm Neoverse V2 cores each (aarch64, single-threaded, 3.1 GHz, 114–117 MB L3, SCF mesh) + **480 GB usable LPDDR5X ECC** (~512–546 GB/s) per CPU. *(Vera upgrades to Armv9.2 SMT + 1.5 TB LPDDR5X @ 1.2 TB/s)*. |
| **GPUs & HBM Memory** | **8x SXM GPUs**: H100 (80 GB HBM3), H200 (141 GB HBM3e), or B200 (**180 GB HBM3e @ 7.7 TB/s** = **1.4 TB/node**, up to 1,000W TDP). | **4x Blackwell GPUs per tray** (2x GB200 Superchips = **72 GPUs/rack**): **186 GB HBM3e @ 8 TB/s** each (**13.4 TB HBM3e** + **17 TB LPDDR5X** per rack), up to 1,200W TDP. *(GB300: 279 GB HBM3e; Rubin: 288 GB HBM4 @ 19.2 TB/s)*. |
| **PCIe Gen5 Switches, Retimers & NUMA** | **PCIe Gen5 (32 GT/s)** requires stricter PCB material purity and **PCIe Retimers** to counter signal loss, plus managed **PCIe Gen5 Switches** (e.g., 104-lane Broadcom PEX89104) fanning CPU x16/x32 roots out to GPUs, NICs, and NVMe. Cross-socket NUMA access incurs UPI/Infinity Fabric hops. | **Hardware-Coherent NVLink-C2C** (**900 GB/s** bidirectional per link; **1.8 TB/s** per superchip on Vera Rubin) replaces host-to-GPU PCIe! Up to 64x PCIe Gen5 lanes per Grace CPU feed NICs/DPUs/NVMe; R615/R620+ drivers default to **CDMM** (Coherent: driver in /proc/driver/nvidia/params). |
| **NVLink / NVSwitch Scale-Up** | **4x On-Board NVSwitches** forming an 8-GPU non-blocking crossbar: NVLink 4 (**900 GB/s**/GPU on H100/H200) or NVLink 5 (**1.8 TB/s**/GPU, **14.4 TB/s** total on HGX B200), managed by host nvidia-fabricmanager. | Rear **passive copper NVLink backplane** + **9x 1RU NVLink Switch Trays** (2x 72-port NVSwitches/tray = 57.6 Tbps full-duplex/tray, running **NVOS 2.0+**, out-of-band FM/SM, + compute-tray **IMEX** daemons) linking all **72 GPUs** at **1.8 TB/s/GPU** (**130 TB/s** total). |
| **East-West Scale-Out NICs** | **8x Dedicated 400 Gb/s ConnectX-7** (3.2 Tb/s aggregate; 1:1 per GPU on local PCIe switch for **GPUDirect RDMA**) or **800 Gb/s ConnectX-8 SuperNICs** (PCIe Gen6 x16 / dual Gen5 x16 MCIO, XDR IB / RoCEv2, SHARPv3). | **4x Single-Port 400G OSFP ConnectX-7** on DGX GB200 (**4x 800G ConnectX-8** on DGX GB300; **ConnectX-9** on Vera Rubin; 2x CX-7 on HPE variant), maintaining 1:1 GPU-to-NIC rail alignment. |
| **North-South Mgmt / Storage NICs** | Dual 100G/200G ConnectX-6/7 or **BlueField-3 DPU** on host CPU PCIe lanes for VPC, K8s orchestration, and shared storage. | **2x NVIDIA BlueField-3 DPUs** (dual-port 400G IB/Eth; hardware ASAP2 OVS/VXLAN/GENEVE/conntrack/NAT & crypto offloads) per tray. |
| **Local NVMe Storage** | Up to 16x hot-swap PCIe Gen5 **U.2** or **E1.S** NVMe SSDs for fast scratch/dataset caching + M.2 OS boot drives. | **4x or 8x 3.84 TB E1.S** SED/OPAL NVMe SSDs (RAID 0 scratch/checkpoint cache) + **1x 1.92–1.98 TB M.2** NVMe boot drive. |
| **Power Shelves & Redundancy** | Redundant N+N / N+1 hot-swap PSUs tested under simultaneous **8-GPU impulse stress** for transient peak wattage. | **6 to 8x 1RU 33 kW Power Shelves** (6x 5.5 kW air-cooled PSUs + PMC per shelf, N+N / N+1) feeding a **50V–51V DC rack busbar** (~120 kW load, 132 kW TDP, ~192 kW EDPp peak) backed by Li-ion UPS. |
| **Liquid Cooling & Thermals** | High-airflow 8U chassis or **Direct-to-Chip (DLC)** cold plates preventing 700W–1,000W thermal throttling. | Mandatory **Direct-to-Chip Liquid Cooling**: cold plates on CPUs, GPUs, and NVSwitches (~2 L/s cabinet flow) via **44U Rack Manifolds** + **1.3 MW in-row CDU** (up to 8 racks) + **leak detection**; fans cool OSFP optics (8–15W each), SSDs, and PSUs. |
| **AST2600 BMC, HMC & Security** | **ASPEED AST2600 BMC** (28nm, dual-core ARM Cortex-A7 @ 1.2 GHz + Cortex-M, DDR4-1600, SPI/eMMC, PCIe 2D VGA/iKVM, SOL, I2C/I3C/NCSI, TrustZone Secure Boot) + **TPM 2.0**. | Compute tray **BMC + HMC** (1GbE RJ45) + 2x **BlueField-3 OOB BMCs** + Switch Tray **BMC + CPU ERoT** (External Root of Trust + SPDM 1.1 hardware attestation) + **TPM 2.0**. |

### Cluster Topology Scheduling and Fleet Health Verification

At cluster scale, Nebius wires dedicated GPU NICs into a 3-tier non-blocking fat-tree InfiniBand fabric verified via NVIDIA's **UFM API**:
**Scalable Unit (SU)** Leaf switches -> **Point of Delivery (POD)** Core switches -> **InfiniBand Fabric Root** switches. Because crossing up to Root switches
increases hop latency and contention, topology-aware placement (topology.nebius.com/tier-0 node labels in Managed Kubernetes or topology/block in Slurm) yields
**up to 20% higher NCCL AllReduce performance** in Nebius benchmarks. Inside an NVL72 rack, extending 1.8 TB/s NVLink across 72 GPUs eliminates the 36x
bandwidth drop down to 400 Gb/s (50 GB/s) scale-out links when tensor-parallel or MoE expert-parallel groups span more than 8 GPUs.

### Interviewer Follow-Up Traps

1. **Why 8 Separate 400G NICs Instead of One 3.2 Tbps Host-Bonded Interface?:** *"Why do 8-GPU training nodes deploy eight separate 400G ConnectX NICs (1:1 per
   GPU) instead of bonding them into a single 3.2 Tbps LACP interface connected to the host CPUs?"* **Answer:** To preserve **GPUDirect RDMA (GDR)** without
   NUMA cross-socket hairpins or host CPU bottlenecks. Each ConnectX NIC sits under the exact same local PCIe Gen5 switch as its paired GPU, allowing RDMA
   reads/writes to move directly between the wire and GPU HBM over the local PCIe switch while bypassing the host CPU, DDR5 memory controllers, UPI/Infinity
   Fabric interconnects, and Linux kernel socket stack entirely.
2. **Stopping nvidia-fabricmanager on a Live HGX Node:** *"An SRE restarts nvidia-fabricmanager on an 8-GPU bare-metal HGX node to pick up a config tweak while
   jobs are paused, and suddenly peer-to-peer NVLink transfers fail with fabric state out-of-sync errors. What is required to recover?"* **Answer:** Stopping
   nvidia-fabricmanager causes **NVLink fabric state loss** across the baseboard NVSwitches. Simply starting nvidia-fabricmanager again is insufficient if GPUs
   retain stale fabric state: recovering from fabric state loss or out-of-sync errors requires executing a
   **GPU reset across all GPUs participating in the NVLink fabric** (while idle) alongside restarting Fabric Manager, whereas passive background monitoring
   continuously watches dmesg and telemetry for GPU **XID** and NVSwitch **SXID** faults, ECC errors, and IB link flaps to automatically drain unhealthy nodes
   before synchronous multi-node training jobs stall.

---

## Primary Technical References

- [https://nebius.com/careers/interviews/sre](https://nebius.com/careers/interviews/sre)
- [https://nebius.com/careers/interviews/backend](https://nebius.com/careers/interviews/backend)
- Nebius (Nebius AI Cloud: GPU Compute, Managed Kubernetes and, [https://layer2c.com/assessment/nebius/](https://layer2c.com/assessment/nebius/)
- KubeVirt v1.9.0, [https://kubevirt.io/2026/changelog-v1.9.0.html](https://kubevirt.io/2026/changelog-v1.9.0.html)
- Explaining Soperator, Nebius' open-source Kubernetes operator for,
  [https://nebius.com/blog/posts/soperator-in-open-source-explained](https://nebius.com/blog/posts/soperator-in-open-source-explained)
- [https://nebius.com/blog/posts/designing-hardware-for-hosting-gpus](https://nebius.com/blog/posts/designing-hardware-for-hosting-gpus)
- [https://nebius.com/blog/posts/how-we-build-reliable-clusters](https://nebius.com/blog/posts/how-we-build-reliable-clusters)
- [https://nebius.com/blog/posts/incident-post-mortem-analysis-networking-issues-for-managed-services-for-kubernetes-march-13](https://nebius.com/blog/posts/incident-post-mortem-analysis-networking-issues-for-managed-services-for-kubernetes-march-13)
- NVIDIA ConnectX-8 SuperNIC,
  [https://resources.nvidia.com/en-us-accelerated-networking-resource-library/connectx-datasheet-c](https://resources.nvidia.com/en-us-accelerated-networking-resource-library/connectx-datasheet-c)
- Attaching and mounting Compute volumes to VMs - Nebius AI Cloud, [https://docs.nebius.com/compute/storage/use](https://docs.nebius.com/compute/storage/use)
- Background compaction in YDB,
  [https://blog.ydb.tech/background-compaction-in-ydb-738ae87c4747](https://blog.ydb.tech/background-compaction-in-ydb-738ae87c4747)
- Mounting shared filesystems to Pods in a Managed Service for,
  [https://docs.nebius.com/kubernetes/storage/filesystem-over-csi](https://docs.nebius.com/kubernetes/storage/filesystem-over-csi)
- Introduction | NVIDIA ConnectX-8 SuperNIC User Manual,
  [https://networking-docs.nvidia.com/connectx8hw/introduction](https://networking-docs.nvidia.com/connectx8hw/introduction)
- Hardware — NVIDIA DGX GB Rack Scale Systems User Guide,
  [https://docs.nvidia.com/dgx/dgxgb200-user-guide/hardware.html](https://docs.nvidia.com/dgx/dgxgb200-user-guide/hardware.html)
- AST2600 - ASPEED Technology, [https://www.aspeedtech.com/server_ast2600/](https://www.aspeedtech.com/server_ast2600/)
- How to use power on, power off, power cycle via Redfish on Linux,
  [https://advantech-ncg.zendesk.com/hc/en-us/articles/44142031579417-How-to-use-power-on-power-off-power-cycle-via-Redfish-on-Linux](https://advantech-ncg.zendesk.com/hc/en-us/articles/44142031579417-How-to-use-power-on-power-off-power-cycle-via-Redfish-on-Linux)
- Redfish Resource and Schema Guide, [http://redfish.dmtf.org/schemas/DSP2046_2020.1.html](http://redfish.dmtf.org/schemas/DSP2046_2020.1.html)
- [https://pubs.lenovo.com/xcc-restapi/server_reset_operations_post](https://pubs.lenovo.com/xcc-restapi/server_reset_operations_post)
- Computer System Reset action schema definition conflict,
  [https://redfishforum.com/thread/626/computer-system-action-definition-conflict](https://redfishforum.com/thread/626/computer-system-action-definition-conflict)
- AST2600 datasheet - VGA Museum,
  [https://www2.vgamuseum.info/images/doc/aspeed/ast2600_datasheet.pdf](https://www2.vgamuseum.info/images/doc/aspeed/ast2600_datasheet.pdf)
- Request to add "PowerCycle" in #Resource.ResetType,
  [https://redfishforum.com/thread/27/request-add-powercycle-resource-resettype](https://redfishforum.com/thread/27/request-add-powercycle-resource-resettype)
- Specifications | NVIDIA ConnectX-8 SuperNIC User Manual,
  [https://networking-docs.nvidia.com/connectx8hw/specifications](https://networking-docs.nvidia.com/connectx8hw/specifications)
- NVIDIA GB200 NVL72 by HPE QuickSpecs | HPE,
  [https://www.hpe.com/us/en/collaterals/collateral.a50009224enw.html](https://www.hpe.com/us/en/collaterals/collateral.a50009224enw.html)
- Aspeed family boards — QEMU documentation, [https://www.qemu.org/docs/master/system/arm/aspeed.html](https://www.qemu.org/docs/master/system/arm/aspeed.html)
- NVIDIA Grace Hopper Superchip Architecture In-Depth,
  [https://developer.nvidia.com/blog/nvidia-grace-hopper-superchip-architecture-in-depth/](https://developer.nvidia.com/blog/nvidia-grace-hopper-superchip-architecture-in-depth/)
- UAPI.7 Linux TPM PCR Registry,
  [https://uapi-group.org/specifications/specs/linux_tpm_pcr_registry/](https://uapi-group.org/specifications/specs/linux_tpm_pcr_registry/)
- TPM 2.0 PCRs Explained: What Each PCR Measures and the Boot,
  [https://safeguard.sh/resources/blog/tpm-2-0-pcrs-explained-what-each-pcr-measures-and-how-to-read-the-event-log](https://safeguard.sh/resources/blog/tpm-2-0-pcrs-explained-what-each-pcr-measures-and-how-to-read-the-event-log)
- NVIDIA ConnectX-8 InfiniBand SuperNIC Datasheet - FS,
  [https://resource.fs.com/mall/resource/connectx-8-supernic-datasheet.pdf](https://resource.fs.com/mall/resource/connectx-8-supernic-datasheet.pdf)
- PXE and UEFI HTTP Boot Explained: Network Booting, iPXE and,
  [https://safeguard.sh/resources/blog/pxe-and-uefi-http-boot-explained-network-booting-ipxe-and-how-to-secure-it](https://safeguard.sh/resources/blog/pxe-and-uefi-http-boot-explained-network-booting-ipxe-and-how-to-secure-it)
- Matching PXE Client Architecture in ISC dhcpd - fld.sh, [https://fld.sh/isc-dhcpd-pxe-client-architecture/](https://fld.sh/isc-dhcpd-pxe-client-architecture/)
- How to Support Both Legacy BIOS and UEFI in PXE Boot?,
  [https://tntcloud.io/news/pxe-dual-boot-legacy-bios-and-uefi](https://tntcloud.io/news/pxe-dual-boot-legacy-bios-and-uefi)
- open source boot firmware [howto:dhcpd] - iPXE, [https://ipxe.org/howto/dhcpd](https://ipxe.org/howto/dhcpd)
- open source boot firmware [howto:chainloading] - iPXE, [https://ipxe.org/howto/chainloading](https://ipxe.org/howto/chainloading)
- Dnsmasq documentation · ipxe ipxe · Discussion #810 - GitHub, [https://github.com/ipxe/ipxe/discussions/810](https://github.com/ipxe/ipxe/discussions/810)
- FAQ: What is a TPM and how can I use it on Linux?, [https://debugging.works/blog/tpm-explained/](https://debugging.works/blog/tpm-explained/)
- NVIDIA Fabric Manager,
  [https://docs.nvidia.com/datacenter/tesla/fabric-manager-user-guide/index.html](https://docs.nvidia.com/datacenter/tesla/fabric-manager-user-guide/index.html)
- Filesystems, Disks and Volumes - KubeVirt user guide,
  [https://kubevirt.io/user-guide/storage/disks_and_volumes/](https://kubevirt.io/user-guide/storage/disks_and_volumes/)
- DNS Propagation Explained: TTL, Caching and NS Changes,
  [https://opensystools.com/guides/dns-propagation-ttl/](https://opensystools.com/guides/dns-propagation-ttl/)
- Negative Caching (NXDOMAIN) 101: Using NSEC & TTLs to Your,
  [https://www.namesilo.com/blog/en/dns/negative-caching-nxdomain-101-using-nsec--ttls-to-your-advantage](https://www.namesilo.com/blog/en/dns/negative-caching-nxdomain-101-using-nsec--ttls-to-your-advantage)
- Why a new DNS record is still not found: negative caching,
  [https://safeguard.sh/resources/blog/dns-negative-caching-nxdomain-delay-explained](https://safeguard.sh/resources/blog/dns-negative-caching-nxdomain-delay-explained)
- Negative Caching of DNS Queries (DNS NCACHE) - RFC Editor, [https://www.rfc-editor.org/rfc/rfc2308.html](https://www.rfc-editor.org/rfc/rfc2308.html)
- DNS Caching and TTL: What Resolvers Remember and for How Long,
  [https://www.scoutdns.com/library/dns-caching-and-ttl/](https://www.scoutdns.com/library/dns-caching-and-ttl/)
- struct sk_buff - The Linux Kernel documentation, [https://docs.kernel.org/networking/skbuff.html](https://docs.kernel.org/networking/skbuff.html)
- include/linux/skbuff.h - kernel/common - Git at Google,
  [https://android.googlesource.com/kernel/common/+/61cfd264993d07540f60a5c53d77a14c818e54a9/include/linux/skbuff.h](https://android.googlesource.com/kernel/common/+/61cfd264993d07540f60a5c53d77a14c818e54a9/include/linux/skbuff.h)
- tcp_max_syn_backlog VS somaxconn - Introduction - Linux-OS,
  [https://dengking.github.io/Linux-OS/Network/Programming/Linux-TCP-impl/TCP-parameter/tcp_max_syn_backlog-VS-somaxcon/](https://dengking.github.io/Linux-OS/Network/Programming/Linux-TCP-impl/TCP-parameter/tcp_max_syn_backlog-VS-somaxcon/)
- Linux netdev_budget Tuning 2026: Fix Softnet Packet Drops, [https://akmatori.com/blog/netdev-budget-tuning](https://akmatori.com/blog/netdev-budget-tuning)
- 1min_netdev_budget_ran_outs - Alerts - Netdata Community Forums,
  [https://community.netdata.cloud/t/1min-netdev-budget-ran-outs/1818](https://community.netdata.cloud/t/1min-netdev-budget-ran-outs/1818)
- CPU Pressure Stall (PSI) on Linux and Proxmox | XorMon, [https://xormon.com/Linux-pressure.php](https://xormon.com/Linux-pressure.php)
- [https://docs.python.org/3/whatsnew/3.15.html](https://docs.python.org/3/whatsnew/3.15.html)
- [https://docs.kernel.org/accounting/psi.html](https://docs.kernel.org/accounting/psi.html)
- Getting Started with PSI, [https://facebookmicrosites.github.io/psi/docs/overview](https://facebookmicrosites.github.io/psi/docs/overview)
- Linux Pressure Stall Information (PSI) by Example - Unixism,
  [https://unixism.net/2019/08/linux-pressure-stall-information-psi-by-example/](https://unixism.net/2019/08/linux-pressure-stall-information-psi-by-example/)
- What PSI cpu full means? - Unix & Linux Stack Exchange,
  [https://unix.stackexchange.com/questions/684188/what-psi-cpu-full-means](https://unix.stackexchange.com/questions/684188/what-psi-cpu-full-means)
- Nebius Engineering, [https://nebius.com/careers-engineering](https://nebius.com/careers-engineering)
- Nebius: Kansas City Data Center - Datacenters.com, [https://www.datacenters.com/nebius-kansas-city](https://www.datacenters.com/nebius-kansas-city)
- Guide to Cloud Hypervisor in 2026: Modern VMM for cloud workloads,
  [https://northflank.com/blog/guide-to-cloud-hypervisor](https://northflank.com/blog/guide-to-cloud-hypervisor)
- Assigning GPUs with Dynamic Resource Allocation (DRA) - KubeVirt,
  [https://kubevirt.io/user-guide/compute/dra_gpu/](https://kubevirt.io/user-guide/compute/dra_gpu/)
- Host devices and GPU passthrough - vCluster,
  [https://www.vcluster.com/docs/platform/vmetal/drivers/virtual-machines/host-devices](https://www.vcluster.com/docs/platform/vmetal/drivers/virtual-machines/host-devices)
- Virtiofs Design Document, [https://virtio-fs.gitlab.io/design.html](https://virtio-fs.gitlab.io/design.html)
- GPU, USB and PCI Passthrough on Proxmox: IOMMU/VFIO Guide,
  [https://proxmox.rdem-systems.com/en/blog/proxmox-hardware-passthrough-gpu-usb-pci/](https://proxmox.rdem-systems.com/en/blog/proxmox-hardware-passthrough-gpu-usb-pci/)
- KubeVirt VFIO GPU passthrough - DRA Driver for NVIDIA GPUs,
  [https://dra-driver-nvidia-gpu.sigs.k8s.io/docs/guides/gpu-allocation/kubevirt-vfio-gpu-passthrough/](https://dra-driver-nvidia-gpu.sigs.k8s.io/docs/guides/gpu-allocation/kubevirt-vfio-gpu-passthrough/)
- Host Devices Assignment - KubeVirt user guide, [https://kubevirt.io/user-guide/compute/host-devices/](https://kubevirt.io/user-guide/compute/host-devices/)
- Could not install Nvidia driver in GPU-passthrough VM - Linux,
  [https://forums.developer.nvidia.com/t/could-not-install-nvidia-driver-in-gpu-passthrough-vm/286056](https://forums.developer.nvidia.com/t/could-not-install-nvidia-driver-in-gpu-passthrough-vm/286056)
- PVPANIC DEVICE — QEMU documentation, [https://www.qemu.org/docs/master/specs/pvpanic.html](https://www.qemu.org/docs/master/specs/pvpanic.html)
- An introduction to pvpanic | linux - Oracle Blogs,
  [https://blogs.oracle.com/linux/an-introduction-to-pvpanic](https://blogs.oracle.com/linux/an-introduction-to-pvpanic)
- Improve VM GPU passthrough support by enabling automatic OVMF, [https://github.com/canonical/lxd/issues/15872](https://github.com/canonical/lxd/issues/15872)
- virtiofs: Add DAX support - LWN.net, [https://lwn.net/Articles/813807/](https://lwn.net/Articles/813807/)
- Ethernet Networking Guide for NVIDIA H100 GPU Clusters, [https://docs.broadcom.com/docs/957608-AN3XX](https://docs.broadcom.com/docs/957608-AN3XX)
- AMD Ryzen 2 PCI Passthrough with OVMF+VFIO and libvirt on,
  [https://www.erianna.com/amd-ryzen2-pci-passthrough-vfio-libvirt-ubuntu1804-windows10/](https://www.erianna.com/amd-ryzen2-pci-passthrough-vfio-libvirt-ubuntu1804-windows10/)
- Postgres Cursors: DECLARE, FETCH, and When to Use Them,
  [https://chat2db.ai/resources/blog/postgres-cursors-guide](https://chat2db.ai/resources/blog/postgres-cursors-guide)
- Documentation: 19: DECLARE - PostgreSQL, [https://www.postgresql.org/docs/current/sql-declare.html](https://www.postgresql.org/docs/current/sql-declare.html)
- PgBouncer features, [https://www.pgbouncer.org/features.html](https://www.pgbouncer.org/features.html)
- RocksDB: Evolution of Development Priorities in a Key-value Store,
  [https://www.cs.princeton.edu/courses/archive/spring25/cos418/papers/rocksdb.pdf](https://www.cs.princeton.edu/courses/archive/spring25/cos418/papers/rocksdb.pdf)
- Gin Index in PostgreSQL: A guide. Written by - Mojtaba (MJ) Michael,
  [https://mjmichael.medium.com/gin-index-in-postgresql-a-guide-5ae07b33425f](https://mjmichael.medium.com/gin-index-in-postgresql-a-guide-5ae07b33425f)
- Indexes in PostgreSQL — 7 (GIN) - Postgres Professional, [https://postgrespro.com/blog/pgsql/4261647](https://postgrespro.com/blog/pgsql/4261647)
- Documentation: 19: 65.4. GIN Indexes - PostgreSQL, [https://www.postgresql.org/docs/current/gin.html](https://www.postgresql.org/docs/current/gin.html)
- PostgreSQL's indexes - GIN, [http://www.louisemeta.com/drafts/indexes-gin/](http://www.louisemeta.com/drafts/indexes-gin/)
- gin_pending_list_limit parameter - PostgreSQL Documentation,
  [https://postgresqlco.nf/doc/en/param/gin_pending_list_limit/](https://postgresqlco.nf/doc/en/param/gin_pending_list_limit/)
- Apache Cassandra® 5.0: Improving performance with Unified,
  [https://www.instaclustr.com/blog/apache-cassandra-5-0-improving-performance-with-unified-compaction-strategy/](https://www.instaclustr.com/blog/apache-cassandra-5-0-improving-performance-with-unified-compaction-strategy/)
- Reduce Write Amplification by Aligning Compaction Output File,
  [https://rocksdb.org/blog/2022/10/31/align-compaction-output-file.html](https://rocksdb.org/blog/2022/10/31/align-compaction-output-file.html)
- Multi-Version Concurrency Control (MVCC) - YDB.tech,
  [https://ydb.tech/docs/en/concepts/query_execution/mvcc](https://ydb.tech/docs/en/concepts/query_execution/mvcc)
- Cassandra Unified Compaction Strategy (UCS) - AxonOps,
  [https://axonops.com/docs/data-platforms/cassandra/architecture/storage-engine/compaction/ucs/](https://axonops.com/docs/data-platforms/cassandra/architecture/storage-engine/compaction/ucs/)
- Cassandra Compaction Strategies: STCS, LCS, and TWCS Explained,
  [https://www.jusdb.com/blog/cassandra-compaction-strategies-stcs-lcs-twcs](https://www.jusdb.com/blog/cassandra-compaction-strategies-stcs-lcs-twcs)
- How This parameter shapes GIN index insert performance,
  [https://techcommunity.microsoft.com/blog/adforpostgresql/mastering-gin-pending-list-limit-how-this-parameter-shapes-gin-index-insert-perf/4494203](https://techcommunity.microsoft.com/blog/adforpostgresql/mastering-gin-pending-list-limit-how-this-parameter-shapes-gin-index-insert-perf/4494203)
- What's new in Python 3.14 — Python 3.15.2 documentation, [https://docs.python.org/3/whatsnew/3.14.html](https://docs.python.org/3/whatsnew/3.14.html)
- Free-threaded Python: past, present, and future - LWN.net, [https://lwn.net/Articles/1078367/](https://lwn.net/Articles/1078367/)
- What's New in Python 3.14: Key Changes Explained - Arc.dev,
  [https://arc.dev/employer-blog/whats-new-in-python-3-14-key-changes/](https://arc.dev/employer-blog/whats-new-in-python-3-14-key-changes/)
- What's New in Python 3.14 | Better Stack Community,
  [https://betterstack.com/community/guides/scaling-python/python-3-14-new-features/](https://betterstack.com/community/guides/scaling-python/python-3-14-new-features/)
- Python 3.14's asyncio Inspection Tools Will Blow Your Mind - Medium,
  [https://medium.com/@anuraagkhare_/zero-effort-debugging-python-3-14s-asyncio-inspection-tools-will-blow-your-mind-cb5c0679319e](https://medium.com/@anuraagkhare_/zero-effort-debugging-python-3-14s-asyncio-inspection-tools-will-blow-your-mind-cb5c0679319e)
- GB200 NVL72 | NVIDIA, [https://www.nvidia.com/en-us/data-center/gb200-nvl72/](https://www.nvidia.com/en-us/data-center/gb200-nvl72/)
- NVIDIA HGX B200 on Nebius AI Cloud — Blackwell GPU Infrastructure, [https://nebius.com/compute/b200](https://nebius.com/compute/b200)
- [https://nebius.com/blog/posts/gb300-to-vera-rubin-migration](https://nebius.com/blog/posts/gb300-to-vera-rubin-migration)
- NVIDIA H200/H100 & L40 Tensor Core GPU Platforms for AI, Media,
  [https://www.supermicro.com/en/accelerators/nvidia/hopper-ada-lovelace](https://www.supermicro.com/en/accelerators/nvidia/hopper-ada-lovelace)
- NVIDIA GB200 GPU and NVL72: Specs and Price | QuantaCloud, [https://quantacloud.net/gpus/gb200](https://quantacloud.net/gpus/gb200)
- Datasheet for NVIDIA Blackwell Architecture - Nor-Tech,
  [https://nor-tech.com/wp-content/uploads/2026/03/blackwell-datasheet-B200.pdf](https://nor-tech.com/wp-content/uploads/2026/03/blackwell-datasheet-B200.pdf)
- PEX89104 - Broadcom Inc.,
  [https://www.broadcom.com/products/pcie-switches-retimers/expressfabric/gen5/pex89104](https://www.broadcom.com/products/pcie-switches-retimers/expressfabric/gen5/pex89104)
- HGX H100/H200 reference design — host PCIe topology clarification,
  [https://forums.developer.nvidia.com/t/hgx-h100-h200-reference-design-host-pcie-topology-clarification/370028](https://forums.developer.nvidia.com/t/hgx-h100-h200-reference-design-host-pcie-topology-clarification/370028)
- Firmware for the Nvidia HGX H100 80G 8-GPU Baseboard Assembly,
  [https://www.dell.com/support/home/en-lc/drivers/driversdetails?driverid=jjmrv](https://www.dell.com/support/home/en-lc/drivers/driversdetails?driverid=jjmrv)
- InfiniBand in focus: bandwidth, speeds and high-performance,
  [https://nebius.com/blog/posts/what-is-infiniband](https://nebius.com/blog/posts/what-is-infiniband)
- NVIDIA Blackwell HGX™ B300, B200 and GB200 NVL72 Solutions,
  [https://www.supermicro.com/en/accelerators/nvidia](https://www.supermicro.com/en/accelerators/nvidia)
- The Ultimate Guide to the NVIDIA ConnectX-8 SuperNIC - FiberMall,
  [https://www.fibermall.com/blog/connectx-8-supernic.htm](https://www.fibermall.com/blog/connectx-8-supernic.htm)
- NVIDIA GB200 Superchip Guide: Liquid-Cooled Racks and Servers,
  [https://www.fibermall.com/blog/nvidia-gb200-superchip.htm](https://www.fibermall.com/blog/nvidia-gb200-superchip.htm)
- [5/7] ARM: dts: aspeed: Add AST2600 SoC support - Patchwork, [https://patchwork.ozlabs.org/comment/2610542/](https://patchwork.ozlabs.org/comment/2610542/)
- InfiniBand™ topology of a GPU cluster - Nebius AI Cloud,
  [https://docs.nebius.com/compute/clusters/gpu/topology](https://docs.nebius.com/compute/clusters/gpu/topology)
- The role of compute cluster networking for AI training and inference,
  [https://nebius.com/blog/posts/cluster-networking-for-ai-training-inference](https://nebius.com/blog/posts/cluster-networking-for-ai-training-inference)
