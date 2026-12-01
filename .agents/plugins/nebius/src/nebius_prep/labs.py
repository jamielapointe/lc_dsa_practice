"""Broken GCP VM Troubleshooting Lab generator and custom corpus scaffolder."""

import re
from pathlib import Path

from nebius_prep.models import (
    GeneratedLabBundle,
    LabScenario,
    ReferenceDocument,
    ReferenceSection,
    VmArch,
)


DEFAULT_LABS_OUTPUT_ROOT: Path = Path(".agents/scratch/nebius_labs")
_SCRIPT_MODE = 0o755
_SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")

_SAFETY_PREAMBLE = """#!/usr/bin/env bash
set -euo pipefail

# Workstation-protection guard: NEVER mutate a developer host accidentally.
CONFIRMED_LAB_VM=0
for arg in "$@"; do
  if [[ "${arg}" == "--confirm-lab-vm" ]]; then
    CONFIRMED_LAB_VM=1
  fi
done

if [[ "${CONFIRMED_LAB_VM}" -ne 1 ]]; then
  echo "ERROR: Workstation safety lock engaged. Pass --confirm-lab-vm inside an isolated GCP lab VM." >&2
  exit 2
fi

SYS_ROOT="${NEBIUS_LAB_SANDBOX_ROOT:-}"
if [[ -z "${SYS_ROOT}" ]]; then
  IS_GCP_LAB="false"
  if [[ -f "/etc/nebius-lab-vm-sentinel" ]]; then
    IS_GCP_LAB="true"
  elif command -v curl >/dev/null 2>&1; then
    META_VAL="$(curl -sf -m 2 -H 'Metadata-Flavor: Google' \\
      'http://metadata.google.internal/computeMetadata/v1/instance/attributes/nebius-lab' || true)"
    if [[ "${META_VAL}" == "true" ]]; then
      IS_GCP_LAB="true"
    fi
  fi
  if [[ "${IS_GCP_LAB}" != "true" ]]; then
    echo "ERROR: /etc/nebius-lab-vm-sentinel or GCP nebius-lab=true metadata missing; refusing host mutation." >&2
    exit 3
  fi
fi

STATE_DIR="${SYS_ROOT}/var/lib/nebius-lab"
mkdir -p "${STATE_DIR}"
"""

_VERIFY_PREAMBLE = """#!/usr/bin/env bash
set -euo pipefail

SYS_ROOT="${NEBIUS_LAB_SANDBOX_ROOT:-}"
STATE_DIR="${SYS_ROOT}/var/lib/nebius-lab"
FAILURES=0

fail_check() {
  echo "[FAIL] $1" >&2
  FAILURES=$((FAILURES + 1))
}

pass_check() {
  echo "[PASS] $1"
}
"""


def _render_gcloud_helper(lab_id: str, default_arch: VmArch) -> str:
    """Renders the turnkey GCP VM lifecycle script with safety confirmations.

    Args:
        lab_id: Kebab-case lab scenario identifier.
        default_arch: Default VM architecture (`x86_64` or `arm64`).

    Returns:
        Executable Bash script text for ``gcloud_vm_lab.sh``.
    """
    return f"""#!/usr/bin/env bash
set -euo pipefail

LAB_ID="{lab_id}"
ARCH="${{NEBIUS_LAB_ARCH:-{default_arch}}}"
ZONE="${{NEBIUS_GCP_ZONE:-us-central1-a}}"
PROJECT_FLAG=()
if [[ -n "${{NEBIUS_GCP_PROJECT:-}}" ]]; then
  PROJECT_FLAG=("--project=${{NEBIUS_GCP_PROJECT}}")
fi

VM_NAME="${{NEBIUS_VM_NAME:-nebius-lab-${{LAB_ID:0:28}}}}"
SCRIPT_DIR="$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)"

if [[ "${{ARCH}}" == "arm64" ]]; then
  MACHINE_TYPE="t2a-standard-2"
  IMAGE_FAMILY="ubuntu-2404-lts-arm64"
else
  MACHINE_TYPE="e2-standard-2"
  IMAGE_FAMILY="ubuntu-2404-lts-amd64"
fi

confirm_action() {{
  local prompt_msg="$1"
  local auto_yes="${{2:-0}}"
  if [[ "${{auto_yes}}" == "1" ]]; then
    return 0
  fi
  read -r -p "${{prompt_msg}} [y/N]: " reply
  if [[ ! "${{reply}}" =~ ^[Yy]$ ]]; then
    echo "Aborted by user." >&2
    exit 1
  fi
}}

usage() {{
  cat <<EOF
Usage: $(basename "$0") <create|inject|ssh|grade|destroy> [--yes] [--arch x86_64|arm64]

Commands:
  create   Provision ephemeral Ubuntu 24.04 LTS VM (${{MACHINE_TYPE}}) labeled purpose=nebius-lab
  inject   Upload lab bundle and execute inject_fault.sh --confirm-lab-vm inside the VM
  ssh      Open interactive troubleshooting shell via gcloud compute ssh
  grade    Run verify_fix.sh remotely inside the VM and report PASS/FAIL
  destroy  Verify purpose=nebius-lab label and delete the ephemeral VM cleanly
EOF
}}

ACTION="${{1:-}}"
shift || true
AUTO_YES=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --yes)
      AUTO_YES=1
      shift
      ;;
    --arch)
      ARCH="$2"
      if [[ "${{ARCH}}" == "arm64" ]]; then
        MACHINE_TYPE="t2a-standard-2"
        IMAGE_FAMILY="ubuntu-2404-lts-arm64"
      else
        MACHINE_TYPE="e2-standard-2"
        IMAGE_FAMILY="ubuntu-2404-lts-amd64"
      fi
      shift 2
      ;;
    *)
      echo "Unknown flag: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

case "${{ACTION}}" in
  create)
    echo "Target GCP VM: ${{VM_NAME}} (${{MACHINE_TYPE}}, ${{IMAGE_FAMILY}}, zone=${{ZONE}})"
    echo "Estimated hourly cost: low-cost standard 2-vCPU tier; remember to run 'destroy' when finished."
    confirm_action "Create billable GCP lab instance '${{VM_NAME}}'?" "${{AUTO_YES}}"
    gcloud compute instances create "${{VM_NAME}}" \\
      "${{PROJECT_FLAG[@]}}" \\
      --zone="${{ZONE}}" \\
      --machine-type="${{MACHINE_TYPE}}" \\
      --image-family="${{IMAGE_FAMILY}}" \\
      --image-project="ubuntu-os-cloud" \\
      --boot-disk-size="20GB" \\
      --boot-disk-type="pd-balanced" \\
      --labels="purpose=nebius-lab,auto-cleanup=true,lab-id=${{LAB_ID}}" \\
      --metadata="nebius-lab=true,startup-script=#!/usr/bin/env bash
touch /etc/nebius-lab-vm-sentinel"
    ;;
  inject)
    gcloud compute scp "${{PROJECT_FLAG[@]}}" --zone="${{ZONE}}" \\
      "${{SCRIPT_DIR}}/inject_fault.sh" \\
      "${{SCRIPT_DIR}}/verify_fix.sh" \\
      "${{VM_NAME}}:/tmp/"
    gcloud compute ssh "${{PROJECT_FLAG[@]}}" --zone="${{ZONE}}" "${{VM_NAME}}" -- \\
      "sudo bash /tmp/inject_fault.sh --confirm-lab-vm && sudo rm -f /tmp/inject_fault.sh"
    echo "Fault injected on ${{VM_NAME}}. Read MISSION_BRIEF.md and run '$(basename "$0") ssh'."
    ;;
  ssh)
    gcloud compute ssh "${{PROJECT_FLAG[@]}}" --zone="${{ZONE}}" "${{VM_NAME}}"
    ;;
  grade)
    gcloud compute scp "${{PROJECT_FLAG[@]}}" --zone="${{ZONE}}" \\
      "${{SCRIPT_DIR}}/verify_fix.sh" "${{VM_NAME}}:/tmp/verify_fix.sh"
    gcloud compute ssh "${{PROJECT_FLAG[@]}}" --zone="${{ZONE}}" "${{VM_NAME}}" -- \\
      "sudo bash /tmp/verify_fix.sh"
    ;;
  destroy)
    if [[ "${{VM_NAME}}" == *"*"* || -z "${{VM_NAME}}" ]]; then
      echo "ERROR: Refusing wildcard or empty VM deletion target '${{VM_NAME}}'." >&2
      exit 2
    fi
    PURPOSE_LABEL="$(gcloud compute instances describe "${{VM_NAME}}" \\
      "${{PROJECT_FLAG[@]}}" --zone="${{ZONE}}" \\
      --format='value(labels.purpose)')"
    if [[ "${{PURPOSE_LABEL}}" != "nebius-lab" ]]; then
      echo "ERROR: Instance '${{VM_NAME}}' lacks label purpose=nebius-lab; refusing deletion." >&2
      exit 3
    fi
    confirm_action "Permanently destroy GCP lab VM '${{VM_NAME}}' in zone '${{ZONE}}'?" "${{AUTO_YES}}"
    gcloud compute instances delete "${{VM_NAME}}" \\
      "${{PROJECT_FLAG[@]}}" --zone="${{ZONE}}" --quiet
    ;;
  *)
    usage >&2
    exit 2
    ;;
esac
"""


NEBIUS_LAB_SCENARIOS: tuple[LabScenario, ...] = (
    # 1. ssh-phase-a-pam-dns-stall
    LabScenario(
        lab_id="ssh-phase-a-pam-dns-stall",
        title="SSH Phase A: Pre-Prompt Login Setup & PAM/DNS Stall",
        severity="SEV-2",
        domain="Linux SSH Daemon, DNS Stub Resolution & PAM Session Hooks",
        default_arch="x86_64",
        gcp_machine_type="e2-standard-2",
        reference_anchor="nebius-infrastructure-prep.md#module-3-interactive-ssh-slowness-tunnel-lag-and-vm-troubleshooting-runbook",
        summary="SSH login hangs 25+ seconds before the shell prompt appears, while post-login keystrokes are instant.",
        mission_brief_md="""# NOC Incident Ticket: INC-4011 (SEV-2)

## Alert Summary

On-call SREs and Soperator health probes report that opening a new SSH session to node
`gpu-login-04` hangs for **25 to 30 seconds** before the shell prompt renders. Once the
prompt appears, interactive typing, `top`, and `nvidia-smi` execute with sub-millisecond
responsiveness.

## Rules of Engagement

1. Do **not** read `HINTS.md` or `remediate_reference.sh` unless requesting a tiered hint.
2. Diagnose using live client/daemon telemetry (`ssh -vvv`, `strace -tt -T`, `sshd -T`, PAM/NSS configs).
3. Apply a persistent configuration fix that survives service reloads without weakening SSH key authentication.
4. Validate your remediation by running `sudo bash verify_fix.sh` until it exits `0`.
""",
        hints_md="""# Progressive Hints & Architectural Post-Mortem: `ssh-phase-a-pam-dns-stall`

## Tier 1 Hint (Symptom Classification)

Classify the SSH failure phase: post-login keystrokes are fast, so TCP RTT, cgroup CPU quota,
and Path MTU are healthy. Focus strictly on **Phase A (Session/Login Setup)** between TCP
handshake, auth negotiation, and PAM session initialization (`ssh -vvv user@localhost`).

## Tier 2 Hint (Exact Isolation Commands)

Inspect effective `sshd` settings with `sudo sshd -T | grep -E "usedns|gssapiauthentication"`
and check drop-in overrides under `/etc/ssh/sshd_config.d/` plus PAM session hooks under
`/etc/pam.d/` or `/etc/nebius-pam-session-delay.conf`.

## Tier 3 Hint (Root Cause & Fix)

`/etc/ssh/sshd_config.d/99-nebius-lab-stall.conf` enables `UseDNS yes` (causing reverse PTR
timeouts against unreachable internal zones) and `GSSAPIAuthentication yes` (stalling on
Kerberos KDC discovery), paired with a blocking PAM login hook marker
`/etc/security/nebius-pam-dbus-stall.conf`. Set `UseDNS no` and `GSSAPIAuthentication no`,
remove the stalled PAM hook config, and reload `ssh` / `sshd`.

## Architectural Post-Mortem

In Nebius bare-metal and KubeVirt fleets, OOB/VPC management subnets frequently lack reverse
PTR zones or Kerberos KDCs, and `pam_systemd.so` stalls on wedged `/run/dbus/system_bus_socket`
sockets freeze logins *after* `Authenticated to target`. Tracing `sshd` children with
`strace -tt -T -f -p <sshd_pid>` immediately reveals `<25.01s>` `poll()`/`ppoll()` syscalls.

- **Reference Anchor**: `nebius-infrastructure-prep.md` (Module 3: Phase A SSH Triage & Command-to-Output Table).
""",
        inject_fault_body="""mkdir -p "${SYS_ROOT}/etc/ssh/sshd_config.d" "${SYS_ROOT}/etc/security"
cat > "${SYS_ROOT}/etc/ssh/sshd_config.d/99-nebius-lab-stall.conf" <<'EOF'
# Injected Nebius Lab Fault: Phase A reverse DNS + GSSAPI KDC stall
UseDNS yes
GSSAPIAuthentication yes
EOF

cat > "${SYS_ROOT}/etc/security/nebius-pam-dbus-stall.conf" <<'EOF'
# Simulated wedged post-auth PAM session bus wait
PAM_SYSTEMD_DBUS_TIMEOUT_SEC=25
EOF

if [[ -z "${SYS_ROOT}" ]] && command -v systemctl >/dev/null 2>&1; then
  systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || true
fi
echo "injected" > "${STATE_DIR}/ssh-phase-a-pam-dns-stall.state"
""",
        verify_fix_body="""DROPIN="${SYS_ROOT}/etc/ssh/sshd_config.d/99-nebius-lab-stall.conf"
PAM_STALL="${SYS_ROOT}/etc/security/nebius-pam-dbus-stall.conf"

if [[ -f "${DROPIN}" ]]; then
  if grep -Eiq "^[[:space:]]*UseDNS[[:space:]]+yes" "${DROPIN}"; then
    fail_check "UseDNS is still enabled in ${DROPIN}"
  else
    pass_check "UseDNS disabled in ${DROPIN}"
  fi
  if grep -Eiq "^[[:space:]]*GSSAPIAuthentication[[:space:]]+yes" "${DROPIN}"; then
    fail_check "GSSAPIAuthentication is still enabled in ${DROPIN}"
  else
    pass_check "GSSAPIAuthentication disabled in ${DROPIN}"
  fi
else
  pass_check "Faulty sshd drop-in ${DROPIN} removed cleanly"
fi

if [[ -f "${PAM_STALL}" ]]; then
  fail_check "Post-auth PAM stall configuration ${PAM_STALL} is still present"
else
  pass_check "Post-auth PAM session path cleared"
fi

if [[ "${FAILURES}" -gt 0 ]]; then
  exit 1
fi
exit 0
""",
        remediate_body="""DROPIN="${SYS_ROOT}/etc/ssh/sshd_config.d/99-nebius-lab-stall.conf"
mkdir -p "${SYS_ROOT}/etc/ssh/sshd_config.d"
cat > "${DROPIN}" <<'EOF'
UseDNS no
GSSAPIAuthentication no
EOF
rm -f "${SYS_ROOT}/etc/security/nebius-pam-dbus-stall.conf"
if [[ -z "${SYS_ROOT}" ]] && command -v systemctl >/dev/null 2>&1; then
  systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || true
fi
""",
    ),
    # 2. ssh-phase-b-cgroup-io-psi
    LabScenario(
        lab_id="ssh-phase-b-cgroup-io-psi",
        title="SSH Phase B: 99% Idle Host CPU Yet 2-Second Keystroke Lag",
        severity="SEV-2",
        domain="Linux cgroups v2 CFS Bandwidth, Block I/O Sync & PSI Telemetry",
        default_arch="x86_64",
        gcp_machine_type="e2-standard-2",
        reference_anchor="nebius-infrastructure-prep.md#deep-dive-failure-mechanics-psi-tcp-over-tcp-and-vpc-control-plane-drift",
        summary="Host CPU reads 99% idle in top, yet every interactive shell keystroke and command stutters severely.",
        mission_brief_md="""# NOC Incident Ticket: INC-4027 (SEV-2)

## Alert Summary

Tenants on shared Slurm login slice `nebius-login.slice` report severe **500 ms to 2,000 ms**
echo lag on every typed character in established SSH sessions. Paradoxically, host-wide `top`
reports **99% idle CPU (`%id`)** and normal free system RAM.

## Rules of Engagement

1. Do **not** inspect `HINTS.md` unless requesting a proctor hint.
2. Inspect Linux Pressure Stall Information (`/proc/pressure/{cpu,memory,io}`), cgroup v2 slice limits, and shell synchronous I/O hooks.
3. Restore unthrottled interactive responsiveness without rebooting the VM.
4. Verify your fix with `sudo bash verify_fix.sh`.
""",
        hints_md="""# Progressive Hints & Architectural Post-Mortem: `ssh-phase-b-cgroup-io-psi`

## Tier 1 Hint (Why `top` Lies Here)

Host-level `%id` in `top` can read 99% idle even while tasks inside a specific **cgroup v2 slice**
are throttled by `cpu.max` CFS bandwidth quotas or stalled in synchronous block I/O!

## Tier 2 Hint (Exact Inspection Paths)

Inspect `/etc/systemd/system/nebius-login.slice.d/` (or `/etc/nebius-cgroup-lab/nebius-login.slice.conf`)
for `CPUQuota` / `cpu.max` and `IOReadIOPSMax` / `IOWriteIOPSMax`, plus `/etc/profile.d/99-nebius-sync-history.sh`.

## Tier 3 Hint (Root Cause & Fix)

1. Remove or raise the punitive `CPUQuota=2%` (`cpu.max = 2000 100000`) and `IOWriteIOPSMax=5` cap in the login slice override.
2. Remove `/etc/profile.d/99-nebius-sync-history.sh` which forces synchronous `sync` + wedged journal flushes on every prompt.

## Architectural Post-Mortem

Since Linux 5.13, `/proc/pressure/cpu` `full` is always `0.00` at the root host level, whereas
`/sys/fs/cgroup/<slice>/cpu.pressure` `full` spikes whenever CFS `cpu.max` throttles every runnable
thread in a container/login slice despite idle host cores. Pairing cgroup `cpu.stat` (`nr_throttled`,
`throttled_usec`) with `/proc/pressure/io` immediately separates CPU quota starvation from D-state I/O stalls.

- **Reference Anchor**: `nebius-infrastructure-prep.md` (Module 3: PSI & Interviewer Follow-Up Trap on 99.5% idle CPU keystroke stutter).
""",
        inject_fault_body="""mkdir -p "${SYS_ROOT}/etc/nebius-cgroup-lab" "${SYS_ROOT}/etc/profile.d"
cat > "${SYS_ROOT}/etc/nebius-cgroup-lab/nebius-login.slice.conf" <<'EOF'
# Injected Nebius Lab Fault: punitive CFS cpu.max + IOPS cap causing PSI full stalls
CPUQuota=2%
cpu_max="2000 100000"
IOWriteIOPSMax=/dev/sda 5
EOF

cat > "${SYS_ROOT}/etc/profile.d/99-nebius-sync-history.sh" <<'EOF'
# Injected synchronous prompt stall
PROMPT_COMMAND="history -a && sync"
EOF
echo "injected" > "${STATE_DIR}/ssh-phase-b-cgroup-io-psi.state"
""",
        verify_fix_body="""SLICE_CONF="${SYS_ROOT}/etc/nebius-cgroup-lab/nebius-login.slice.conf"
PROFILE_HOOK="${SYS_ROOT}/etc/profile.d/99-nebius-sync-history.sh"

if [[ -f "${SLICE_CONF}" ]]; then
  if grep -Eq 'CPUQuota=2%|cpu_max="2000 100000"' "${SLICE_CONF}"; then
    fail_check "Punitive 2% CFS CPUQuota / cpu.max is still active in ${SLICE_CONF}"
  else
    pass_check "CFS CPUQuota throttle cleared in ${SLICE_CONF}"
  fi
  if grep -Eq "IOWriteIOPSMax=.* [0-9]$" "${SLICE_CONF}"; then
    fail_check "Punitive single-digit IOWriteIOPSMax throttle still active in ${SLICE_CONF}"
  else
    pass_check "Block I/O write IOPS cap cleared in ${SLICE_CONF}"
  fi
else
  pass_check "Punitive cgroup slice override ${SLICE_CONF} removed"
fi

if [[ -f "${PROFILE_HOOK}" ]]; then
  fail_check "Synchronous PROMPT_COMMAND disk sync hook ${PROFILE_HOOK} still present"
else
  pass_check "Synchronous shell prompt I/O hook removed"
fi

if [[ "${FAILURES}" -gt 0 ]]; then
  exit 1
fi
exit 0
""",
        remediate_body="""mkdir -p "${SYS_ROOT}/etc/nebius-cgroup-lab"
cat > "${SYS_ROOT}/etc/nebius-cgroup-lab/nebius-login.slice.conf" <<'EOF'
CPUQuota=100%
cpu_max="max 100000"
EOF
rm -f "${SYS_ROOT}/etc/profile.d/99-nebius-sync-history.sh"
""",
    ),
    # 3. ssh-phase-c-pmtud-conntrack-blackhole
    LabScenario(
        lab_id="ssh-phase-c-pmtud-conntrack-blackhole",
        title="SSH Phase C: Overlay PMTUD Blackhole & Conntrack Exhaustion",
        severity="SEV-1",
        domain="VPC Overlay Encapsulation, Path MTU Discovery & Netfilter Conntrack",
        default_arch="x86_64",
        gcp_machine_type="e2-standard-2",
        reference_anchor="nebius-infrastructure-prep.md#module-3-interactive-ssh-slowness-tunnel-lag-and-vm-troubleshooting-runbook",
        summary="Interactive SSH typing is fast, but scp, git clone, and large HTTP/gRPC payloads freeze mid-stream.",
        mission_brief_md="""# NOC Incident Ticket: INC-4053 (SEV-1)

## Alert Summary

Engineers connected to VPC gateway node `vpc-gw-eu-north1-02` can type short SSH commands
(`uptime`, `pwd`) instantaneously, but `scp`, `git pull`, `kubectl describe`, and large
Prometheus scrapes **freeze indefinitely** as soon as bulk frames transmit. Concurrent health
probes also intermittently fail to establish new flows under load.

## Rules of Engagement

1. Diagnose without reading `HINTS.md`.
2. Check overlay MTU framing, ICMP filtering, TCP MSS clamping, and stateful firewall sysctl parameters.
3. Remediate all persistent network/sysctl configurations and run `sudo bash verify_fix.sh`.
""",
        hints_md="""# Progressive Hints & Architectural Post-Mortem: `ssh-phase-c-pmtud-conntrack-blackhole`

## Tier 1 Hint (Small vs Full-Sized Frames)

Short keystrokes use `<100B` packets and succeed; bulk transfers fill `1500B` segments with
`DF=1` and freeze across encapsulated Geneve/VXLAN overlays (`1450B` inner ceiling). Meanwhile,
intermittent new-flow drops point to a stateful kernel table hitting its ceiling.

## Tier 2 Hint (Diagnostic Commands)

Test `ping -M do -s 1472` vs `ping -M do -s 1422`, inspect `/etc/nebius-network-lab/firewall-overlay.rules`,
and inspect `/etc/sysctl.d/99-nebius-conntrack-lab.conf` (`nf_conntrack_max`).

## Tier 3 Hint (Root Cause & Fix)

1. Allow **ICMP Type 3 Code 4** (`Fragmentation Needed and DF Set`) and enable
   `TCPMSS --clamp-mss-to-pmtu` in `/etc/nebius-network-lab/firewall-overlay.rules`.
2. Raise `net.netfilter.nf_conntrack_max` from `128` to `>= 65536` in
   `/etc/sysctl.d/99-nebius-conntrack-lab.conf` (and apply with `sysctl --system` on live VMs).

## Architectural Post-Mortem

Dropping ICMP Type 3 Code 4 across VXLAN/Geneve/WireGuard overlays creates a classic **PMTUD
blackhole**: TCP negotiates `MSS=1460` during the tiny `SYN`/`SYN-ACK` handshake, then stalls
forever when `1500B` `DF=1` data segments silently drop at the tunnel ingress. Pairing ICMP 3/4
delivery with `TCPMSS --clamp-mss-to-pmtu` and properly sized `nf_conntrack_max` prevents silent
bulk freezes.

- **Reference Anchor**: `nebius-infrastructure-prep.md` (Module 3: Phase C Overlay MTU / PMTUD & Conntrack).
""",
        inject_fault_body="""mkdir -p "${SYS_ROOT}/etc/nebius-network-lab" "${SYS_ROOT}/etc/sysctl.d"
cat > "${SYS_ROOT}/etc/nebius-network-lab/firewall-overlay.rules" <<'EOF'
# Injected Nebius Lab Fault: PMTUD blackhole over 1450-MTU Geneve overlay
OVERLAY_TUNNEL_MTU=1450
INNER_IFACE_MTU=1500
DROP_ICMP_FRAG_NEEDED=1
TCPMSS_CLAMP_PMTU=0
EOF

cat > "${SYS_ROOT}/etc/sysctl.d/99-nebius-conntrack-lab.conf" <<'EOF'
# Injected Nebius Lab Fault: tiny stateful conntrack ceiling
net.netfilter.nf_conntrack_max = 128
EOF
echo "injected" > "${STATE_DIR}/ssh-phase-c-pmtud-conntrack-blackhole.state"
""",
        verify_fix_body="""FW_RULES="${SYS_ROOT}/etc/nebius-network-lab/firewall-overlay.rules"
SYSCTL_CONF="${SYS_ROOT}/etc/sysctl.d/99-nebius-conntrack-lab.conf"

if [[ ! -f "${FW_RULES}" ]]; then
  fail_check "Missing overlay firewall policy file ${FW_RULES}"
else
  if grep -Eq "^DROP_ICMP_FRAG_NEEDED=1" "${FW_RULES}"; then
    fail_check "ICMP Type 3 Code 4 (Fragmentation Needed) is still blocked in ${FW_RULES}"
  else
    pass_check "ICMP Type 3 Code 4 permitted for Path MTU Discovery"
  fi
  if grep -Eq "^TCPMSS_CLAMP_PMTU=1" "${FW_RULES}"; then
    pass_check "TCPMSS --clamp-mss-to-pmtu enabled on overlay forwarding path"
  else
    fail_check "TCPMSS_CLAMP_PMTU=1 is not enabled in ${FW_RULES}"
  fi
fi

if [[ -f "${SYSCTL_CONF}" ]]; then
  CONN_MAX="$(awk -F'=' '/nf_conntrack_max/ {gsub(/[[:space:]]/, "", $2); print $2}' "${SYSCTL_CONF}" | tail -n1)"
  if [[ -z "${CONN_MAX}" || "${CONN_MAX}" -lt 65536 ]]; then
    fail_check "net.netfilter.nf_conntrack_max (${CONN_MAX:-unset}) is below 65536 in ${SYSCTL_CONF}"
  else
    pass_check "net.netfilter.nf_conntrack_max sized safely (${CONN_MAX})"
  fi
else
  fail_check "Missing ${SYSCTL_CONF} with explicit >=65536 nf_conntrack_max setting"
fi

if [[ "${FAILURES}" -gt 0 ]]; then
  exit 1
fi
exit 0
""",
        remediate_body="""mkdir -p "${SYS_ROOT}/etc/nebius-network-lab" "${SYS_ROOT}/etc/sysctl.d"
cat > "${SYS_ROOT}/etc/nebius-network-lab/firewall-overlay.rules" <<'EOF'
OVERLAY_TUNNEL_MTU=1450
INNER_IFACE_MTU=1450
DROP_ICMP_FRAG_NEEDED=0
TCPMSS_CLAMP_PMTU=1
EOF

cat > "${SYS_ROOT}/etc/sysctl.d/99-nebius-conntrack-lab.conf" <<'EOF'
net.netfilter.nf_conntrack_max = 262144
EOF
""",
    ),
    # 4. pxe-dhcp-opt93-opt77-boot-loop
    LabScenario(
        lab_id="pxe-dhcp-opt93-opt77-boot-loop",
        title="Bare-Metal PXE/iPXE: Option 93 Silent Hang & Option 77 Boot Loop",
        severity="SEV-1",
        domain="Zero-Touch Bare-Metal Network Boot (DHCPv4 Option 93, 77 & 176)",
        default_arch="arm64",
        gcp_machine_type="t2a-standard-2",
        reference_anchor="nebius-infrastructure-prep.md#uefi-post-pcie-enumeration-iommu-tables-and-network-boot",
        summary="TFTP transfers succeed 100%, yet UEFI x86_64/ARM64 trays hang silently or loop endlessly reloading ipxe.efi.",
        mission_brief_md="""# NOC Incident Ticket: INC-4102 (SEV-1)

## Alert Summary

During Day-0 turn-up of a mixed HGX B200 (`x86_64` UEFI) and GB200 (`ARM64` UEFI) rack, zero
compute trays reach the dynamic HTTP boot endpoint (`http://boot.dc1.infra.internal/v1/boot.ipxe`).
TFTP server counters show 100% completed binary transfers with zero errors:

- UEFI hosts booting from NIC PXE ROM download a binary over TFTP and freeze silently without
  sending a follow-up iPXE DHCP request.
- Test hosts pre-flashed with iPXE issue repeated DHCP requests and download `ipxe.efi` in an
  infinite loop, pausing several seconds for ProxyDHCP on every cycle.

## Rules of Engagement

1. Inspect `/etc/dhcp/nebius-pxe-dhcpd.conf` without reading `HINTS.md`.
2. Fix all architecture-matching, chainload loop-breaking, and ProxyDHCP delay bugs in `/etc/dhcp/nebius-pxe-dhcpd.conf`.
3. Validate with `sudo bash verify_fix.sh`.
""",
        hints_md="""# Progressive Hints & Architectural Post-Mortem: `pxe-dhcp-opt93-opt77-boot-loop`

## Tier 1 Hint (Two Distinct Bugs in `nebius-pxe-dhcpd.conf`)

Look closely at (1) *order of evaluation* when an already-running iPXE stack sends `DHCPDISCOVER`
(`user-class` Option 77), and (2) *wire byte representation* of DHCP Option 93 (`arch`) in ISC `dhcpd`.

## Tier 2 Hint (Why `option arch = 7` Always Evaluates False)

In ISC `dhcpd`, `option arch code 93 = unsigned integer 16;` still compares raw wire bytes under
`=`! On the wire, RFC 4578 Option 93 is 2 bytes (`00:07` or `00:09` for x86_64 UEFI, `00:0b` for
ARM64 UEFI). Comparing against bare `7` or `11` always fails and falls through to `else`, serving
16-bit Legacy BIOS `undionly.kpxe` to 64-bit UEFI firmware!

## Tier 3 Hint (Exact Configuration Fix)

1. Evaluate `if exists user-class and option user-class = "iPXE"` **first**, returning
   `filename "http://boot.dc1.infra.internal/v1/boot.ipxe";` and setting
   `option ipxe.no-pxedhcp 1;` (Option 176).
2. In `elsif` branches, match two-byte wire hex `option arch = 00:07` (and/or `00:09`) ->
   `"ipxe-x86_64.efi"` and `option arch = 00:0b` -> `"arm64-efi/ipxe.efi"`.

## Architectural Post-Mortem

`dhcpd -t` syntax validation passes cleanly on `option arch = 7`, making this one of Nebius's
classic bare-metal interview traps: TFTP succeeds 100%, UEFI rejects the non-PE/COFF `.kpxe`
image silently, and omitting top-priority Option 77 evaluation traps iPXE clients in an infinite
TFTP reload loop.

- **Reference Anchor**: `nebius-infrastructure-prep.md` (Module 1: Interviewer Follow-Up Trap 2 — ISC dhcpd Option 93 & Option 77/176).
""",
        inject_fault_body="""mkdir -p "${SYS_ROOT}/etc/dhcp"
cat > "${SYS_ROOT}/etc/dhcp/nebius-pxe-dhcpd.conf" <<'EOF'
# Injected Nebius Lab Fault: Option 93 integer comparison + missing Option 77 loop breaker
option arch code 93 = unsigned integer 16;
option space ipxe;
option ipxe.no-pxedhcp code 176 = unsigned integer 8;

subnet 10.240.0.0 netmask 255.255.240.0 {
  range 10.240.1.10 10.240.15.250;
  next-server 10.240.0.5;

  if option arch = 7 {
    filename "ipxe-x86_64.efi";
  } elsif option arch = 11 {
    filename "arm64-efi/ipxe.efi";
  } else {
    filename "undionly.kpxe";
  }
}
EOF
echo "injected" > "${STATE_DIR}/pxe-dhcp-opt93-opt77-boot-loop.state"
""",
        verify_fix_body="""DHCP_CONF="${SYS_ROOT}/etc/dhcp/nebius-pxe-dhcpd.conf"

if [[ ! -f "${DHCP_CONF}" ]]; then
  fail_check "Missing DHCP configuration ${DHCP_CONF}"
else
  USER_CLASS_LINE="$(grep -n 'user-class.*=.*"iPXE"' "${DHCP_CONF}" | head -n1 | cut -d: -f1 || true)"
  ARCH_LINE="$(grep -n 'option arch' "${DHCP_CONF}" | grep -v 'code 93' | head -n1 | cut -d: -f1 || true)"

  if [[ -z "${USER_CLASS_LINE}" ]]; then
    fail_check "Missing Option 77 user-class = 'iPXE' chainload loop-breaker check"
  elif [[ -n "${ARCH_LINE}" && "${USER_CLASS_LINE}" -gt "${ARCH_LINE}" ]]; then
    fail_check "Option 77 user-class = 'iPXE' must be evaluated BEFORE Option 93 arch branches"
  else
    pass_check "Option 77 user-class = 'iPXE' evaluated prior to architecture branches"
  fi

  if grep -Eq "option[[:space:]]+arch[[:space:]]*=[[:space:]]*(7|11)[[:space:]]*\\{" "${DHCP_CONF}"; then
    fail_check "Broken bare-integer Option 93 comparison (= 7 or = 11) still present"
  else
    pass_check "Bare-integer Option 93 bug removed"
  fi

  if grep -Eiq "00:07" "${DHCP_CONF}" && grep -Eiq "00:0b" "${DHCP_CONF}"; then
    pass_check "Two-byte RFC 4578 wire hex matched for x86_64 UEFI (00:07) and ARM64 UEFI (00:0b)"
  else
    fail_check "Must match two-byte hex 00:07 (x86_64 UEFI) and 00:0b (ARM64 UEFI)"
  fi

  if grep -Eq "http(s)?://.*/boot\\.ipxe|http(s)?://.*/v1/ipxe" "${DHCP_CONF}"; then
    pass_check "HTTP dynamic iPXE boot script URI configured for iPXE user-class"
  else
    fail_check "Missing HTTP/HTTPS boot script URI for iPXE clients"
  fi

  if grep -Eq "no-pxedhcp[[:space:]]+1" "${DHCP_CONF}"; then
    pass_check "Option 176 (ipxe.no-pxedhcp 1) configured to eliminate ProxyDHCP wait"
  else
    fail_check "Missing Option 176 (option ipxe.no-pxedhcp 1;)"
  fi
fi

if [[ "${FAILURES}" -gt 0 ]]; then
  exit 1
fi
exit 0
""",
        remediate_body="""mkdir -p "${SYS_ROOT}/etc/dhcp"
cat > "${SYS_ROOT}/etc/dhcp/nebius-pxe-dhcpd.conf" <<'EOF'
option arch code 93 = unsigned integer 16;
option space ipxe;
option ipxe.no-pxedhcp code 176 = unsigned integer 8;

subnet 10.240.0.0 netmask 255.255.240.0 {
  range 10.240.1.10 10.240.15.250;
  next-server 10.240.0.5;
  option ipxe.no-pxedhcp 1;

  if exists user-class and option user-class = "iPXE" {
    filename "http://boot.dc1.infra.internal/v1/boot.ipxe";
  } elsif option arch = 00:07 or option arch = 00:09 {
    filename "ipxe-x86_64.efi";
  } elsif option arch = 00:0b {
    filename "arm64-efi/ipxe.efi";
  } else {
    filename "undionly.kpxe";
  }
}
EOF
""",
    ),
    # 5. linux-napi-softirq-accept-overflow
    LabScenario(
        lab_id="linux-napi-softirq-accept-overflow",
        title="Linux Datapath: NAPI SoftIRQ Starvation & TCP Accept Queue RSTs",
        severity="SEV-1",
        domain="Kernel RX NAPI Polling Budget, Listen Backlog & TCP Handshake Queueing",
        default_arch="x86_64",
        gcp_machine_type="e2-standard-2",
        reference_anchor="nebius-infrastructure-prep.md#tls-13-1-rtt-http2-vs-http3-and-nic-dma-napi-polling",
        summary="High-fanout telemetry bursts trigger TCP RST connection aborts and climbing /proc/net/softnet_stat time_squeeze.",
        mission_brief_md="""# NOC Incident Ticket: INC-4149 (SEV-1)

## Alert Summary

Fleet telemetry collector `telemetry-ingest-07` suffers immediate `ECONNRESET` (`TCP RST`)
failures during 10-second Redfish/DCGM report bursts, while `ip -s link` and
`/proc/net/softnet_stat` show climbing `time_squeeze` (column 3) and softirq RX starvation.

## Rules of Engagement

1. Inspect `/etc/sysctl.d/99-nebius-napi-lab.conf` without consulting `HINTS.md`.
2. Tune NAPI RX polling budgets, TCP SYN/accept queue ceilings, and overflow behavior to production-safe values.
3. Verify with `sudo bash verify_fix.sh`.
""",
        hints_md="""# Progressive Hints & Architectural Post-Mortem: `linux-napi-softirq-accept-overflow`

## Tier 1 Hint (Two Kernel Subsystems Misconfigured)

Column 3 (`squeezed`) in `/proc/net/softnet_stat` tracks NAPI `.poll()` cycles terminating before
the RX ring empties. Meanwhile, immediate `TCP RST` on final handshake `ACK` indicates non-default
`accept_queue` overflow handling!

## Tier 2 Hint (Inspect Sysctl Keys)

Check `net.core.netdev_budget`, `net.core.netdev_budget_usecs`, `net.core.somaxconn`,
`net.ipv4.tcp_max_syn_backlog`, and `net.ipv4.tcp_abort_on_overflow` inside
`/etc/sysctl.d/99-nebius-napi-lab.conf`.

## Tier 3 Hint (Exact Production Values)

Set:
- `net.core.netdev_budget = 600` (at least `>= 300`)
- `net.core.netdev_budget_usecs = 4000` (at least `>= 2000`)
- `net.core.somaxconn = 4096`
- `net.ipv4.tcp_max_syn_backlog = 4096`
- `net.ipv4.tcp_abort_on_overflow = 0` (drop final ACK gracefully rather than sending fatal `RST`).

## Architectural Post-Mortem

At `tcp_abort_on_overflow = 1`, momentary `accept()` bursts immediately kill established client
handshakes with `TCP RST` instead of letting clients retransmit while the application drains its
accept queue. Simultaneously, starving `netdev_budget` / `netdev_budget_usecs` forces `ksoftirqd`
rescheduling churn and RX ring drops under 100G/400G bursts.

- **Reference Anchor**: `nebius-infrastructure-prep.md` (Module 2: Interviewer Follow-Up Traps 1 & 2).
""",
        inject_fault_body="""mkdir -p "${SYS_ROOT}/etc/sysctl.d"
cat > "${SYS_ROOT}/etc/sysctl.d/99-nebius-napi-lab.conf" <<'EOF'
# Injected Nebius Lab Fault: starved NAPI budget + tiny somaxconn + RST on overflow
net.core.netdev_budget = 16
net.core.netdev_budget_usecs = 100
net.core.somaxconn = 16
net.ipv4.tcp_max_syn_backlog = 32
net.ipv4.tcp_abort_on_overflow = 1
EOF
echo "injected" > "${STATE_DIR}/linux-napi-softirq-accept-overflow.state"
""",
        verify_fix_body="""SYSCTL_FILE="${SYS_ROOT}/etc/sysctl.d/99-nebius-napi-lab.conf"

read_sysctl_val() {
  local key="$1"
  awk -F'=' -v k="${key}" '{lhs=$1; gsub(/^[[:space:]]+|[[:space:]]+$/, "", lhs); if (lhs == k) {gsub(/[[:space:]]/, "", $2); val=$2}} END {print val}' "${SYSCTL_FILE}"
}

if [[ ! -f "${SYSCTL_FILE}" ]]; then
  fail_check "Missing ${SYSCTL_FILE}"
else
  BUDGET="$(read_sysctl_val "net.core.netdev_budget")"
  BUDGET_US="$(read_sysctl_val "net.core.netdev_budget_usecs")"
  SOMAXCONN="$(read_sysctl_val "net.core.somaxconn")"
  SYN_BACKLOG="$(read_sysctl_val "net.ipv4.tcp_max_syn_backlog")"
  ABORT_OVERFLOW="$(read_sysctl_val "net.ipv4.tcp_abort_on_overflow")"

  if [[ -n "${BUDGET}" && "${BUDGET}" -ge 300 ]]; then
    pass_check "net.core.netdev_budget=${BUDGET} (>= 300)"
  else
    fail_check "net.core.netdev_budget (${BUDGET:-unset}) must be >= 300"
  fi

  if [[ -n "${BUDGET_US}" && "${BUDGET_US}" -ge 2000 ]]; then
    pass_check "net.core.netdev_budget_usecs=${BUDGET_US} (>= 2000)"
  else
    fail_check "net.core.netdev_budget_usecs (${BUDGET_US:-unset}) must be >= 2000"
  fi

  if [[ -n "${SOMAXCONN}" && "${SOMAXCONN}" -ge 4096 ]]; then
    pass_check "net.core.somaxconn=${SOMAXCONN} (>= 4096)"
  else
    fail_check "net.core.somaxconn (${SOMAXCONN:-unset}) must be >= 4096"
  fi

  if [[ -n "${SYN_BACKLOG}" && "${SYN_BACKLOG}" -ge 4096 ]]; then
    pass_check "net.ipv4.tcp_max_syn_backlog=${SYN_BACKLOG} (>= 4096)"
  else
    fail_check "net.ipv4.tcp_max_syn_backlog (${SYN_BACKLOG:-unset}) must be >= 4096"
  fi

  if [[ "${ABORT_OVERFLOW}" == "0" ]]; then
    pass_check "net.ipv4.tcp_abort_on_overflow=0"
  else
    fail_check "net.ipv4.tcp_abort_on_overflow (${ABORT_OVERFLOW:-unset}) must be 0"
  fi
fi

if [[ "${FAILURES}" -gt 0 ]]; then
  exit 1
fi
exit 0
""",
        remediate_body="""mkdir -p "${SYS_ROOT}/etc/sysctl.d"
cat > "${SYS_ROOT}/etc/sysctl.d/99-nebius-napi-lab.conf" <<'EOF'
net.core.netdev_budget = 600
net.core.netdev_budget_usecs = 4000
net.core.somaxconn = 4096
net.ipv4.tcp_max_syn_backlog = 4096
net.ipv4.tcp_abort_on_overflow = 0
EOF
""",
    ),
    # 6. kubevirt-vfio-iommu-pvpanic-audit
    LabScenario(
        lab_id="kubevirt-vfio-iommu-pvpanic-audit",
        title="KubeVirt GPU Host Audit: VFIO IOMMU/ACS, 64-Bit BAR1 & kdump pvpanic",
        severity="SEV-1",
        domain="KubeVirt Multi-Tenant GPU Passthrough, SMMUv3/IOMMU Isolation & Crash Telemetry",
        default_arch="arm64",
        gcp_machine_type="t2a-standard-2",
        reference_anchor="nebius-infrastructure-prep.md#nebiuss-kubevirt--vfio--virtio-fs-gpuaas-architecture",
        summary="KubeVirt GPU VMs fail 180GB BAR1 mapping, violate multi-tenant PCIe ACS isolation, and drop pvpanic events under kdump.",
        mission_brief_md="""# NOC Incident Ticket: INC-4218 (SEV-1)

## Alert Summary

Pre-production security and reliability audit on KubeVirt hypervisor profile
`/etc/nebius-kubevirt-lab/` blocked cluster promotion due to four critical defects:

1. Host kernel/page-size configuration breaks standard `4KB` Linux guest VFIO passthrough on ARM64 Grace hypervisors and omits IOMMU passthrough mode.
2. PCIe switch downstream Access Control Services (ACS) override weakens multi-tenant peer-to-peer DMA isolation.
3. `virt-launcher` OVMF `q35` 64-bit PCIe MMIO hole (`pci_hole64_size_gib`) is too small to map 8x 180 GB HBM3e GPU BAR1 apertures.
4. Customer VMs armed with `kdump` reboot on kernel panic without firing `pvpanic` (`GUEST_CRASHLOADED`) notifications to KubeVirt.

## Rules of Engagement

1. Inspect `/etc/nebius-kubevirt-lab/hypervisor-profile.env` without reading `HINTS.md`.
2. Correct every host, PCIe, QEMU/OVMF, and guest kernel crash-notifier setting.
3. Run `sudo bash verify_fix.sh` until all checks pass (`exit 0`).
""",
        hints_md="""# Progressive Hints & Architectural Post-Mortem: `kubevirt-vfio-iommu-pvpanic-audit`

## Tier 1 Hint (Four Invariants Across Host, PCIe, QEMU & Guest)

Review (1) `4KB` vs `64KB` Grace host page granule for KubeVirt VFIO guests, (2) PCIe ACS vs
peer-to-peer TLP bypass, (3) 64-bit MMIO aperture sizing for multi-hundred-GB HBM BAR1, and
(4) Linux `panic()` execution order when `crash_kexec` (`kdump`) is loaded!

## Tier 2 Hint (Why `pvpanic` Disappears Under `kdump`)

By default in Linux, `panic()` invokes `crash_kexec()` *before* `panic_notifier_list` callbacks
(where the `pvpanic` driver writes to port `0x505` / PCI BAR0). Check what kernel parameter
changes that order!

## Tier 3 Hint (Exact Profile Remediation)

In `/etc/nebius-kubevirt-lab/hypervisor-profile.env`:
- `HOST_PAGE_SIZE_BYTES=4096` (KubeVirt hypervisors require 4KB host kernel granule to map 4KB guest VMs cleanly)
- `HOST_IOMMU_PASSTHROUGH=1` (`iommu.passthrough=1` / `iommu=pt`)
- `PCIE_ACS_ENFORCED=1` and `PCIE_ACS_UNSAFE_OVERRIDE=0`
- `Q35_PCI_HOLE64_SIZE_GIB=2048` (`>= 512` GiB for multi-GPU HBM BAR1 mapping)
- `QEMU_PVPANIC_ENABLED=1`
- `GUEST_CMDLINE_CRASH_KEXEC_POST_NOTIFIERS=1` (`crash_kexec_post_notifiers`)

## Architectural Post-Mortem

Nebius's KubeVirt GPUaaS architecture achieves near-100% bare-metal MLPerf v5.1 performance via
`vfio-pci` / `iommufd` passthrough while enforcing hardware IOMMU + PCIe ACS DMA isolation, 4KB
host kernel pages on virtualized Grace pools (reserving `64KB` `-nvidia-64k` kernels for bare-metal
Slurm), enlarged 64-bit OVMF MMIO apertures, and `crash_kexec_post_notifiers` so `kdump` VMs still
emit `GUEST_CRASHLOADED` via `pvpanic`.

- **Reference Anchor**: `nebius-infrastructure-prep.md` (Module 4: Traps 1 & 2) and `gpu-fleet-architecture.md` (Chapter 4.2: 4KB vs 64KB Grace Kernels).
""",
        inject_fault_body="""mkdir -p "${SYS_ROOT}/etc/nebius-kubevirt-lab"
cat > "${SYS_ROOT}/etc/nebius-kubevirt-lab/hypervisor-profile.env" <<'EOF'
# Injected Nebius Lab Fault: broken KubeVirt VFIO / IOMMU / BAR1 / pvpanic profile
HOST_PAGE_SIZE_BYTES=65536
HOST_IOMMU_PASSTHROUGH=0
PCIE_ACS_ENFORCED=0
PCIE_ACS_UNSAFE_OVERRIDE=1
Q35_PCI_HOLE64_SIZE_GIB=32
QEMU_PVPANIC_ENABLED=0
GUEST_CMDLINE_CRASH_KEXEC_POST_NOTIFIERS=0
EOF
echo "injected" > "${STATE_DIR}/kubevirt-vfio-iommu-pvpanic-audit.state"
""",
        verify_fix_body="""PROFILE="${SYS_ROOT}/etc/nebius-kubevirt-lab/hypervisor-profile.env"

if [[ ! -f "${PROFILE}" ]]; then
  fail_check "Missing hypervisor profile ${PROFILE}"
else
  # shellcheck disable=SC1090
  source "${PROFILE}"

  if [[ "${HOST_PAGE_SIZE_BYTES:-}" == "4096" ]]; then
    pass_check "HOST_PAGE_SIZE_BYTES=4096 matches 4KB guest VFIO/SMMUv3 mapping requirement"
  else
    fail_check "HOST_PAGE_SIZE_BYTES (${HOST_PAGE_SIZE_BYTES:-unset}) must be 4096 for KubeVirt 4KB guests"
  fi

  if [[ "${HOST_IOMMU_PASSTHROUGH:-}" == "1" ]]; then
    pass_check "HOST_IOMMU_PASSTHROUGH=1 enabled"
  else
    fail_check "HOST_IOMMU_PASSTHROUGH must be 1"
  fi

  if [[ "${PCIE_ACS_ENFORCED:-}" == "1" && "${PCIE_ACS_UNSAFE_OVERRIDE:-}" == "0" ]]; then
    pass_check "PCIe ACS isolation enforced without unsafe downstream override"
  else
    fail_check "PCIE_ACS_ENFORCED=1 and PCIE_ACS_UNSAFE_OVERRIDE=0 are required for multi-tenant DMA safety"
  fi

  if [[ "${Q35_PCI_HOLE64_SIZE_GIB:-0}" -ge 512 ]]; then
    pass_check "Q35_PCI_HOLE64_SIZE_GIB=${Q35_PCI_HOLE64_SIZE_GIB} (>= 512 GiB for GPU BAR1 apertures)"
  else
    fail_check "Q35_PCI_HOLE64_SIZE_GIB (${Q35_PCI_HOLE64_SIZE_GIB:-0}) must be >= 512"
  fi

  if [[ "${QEMU_PVPANIC_ENABLED:-}" == "1" && "${GUEST_CMDLINE_CRASH_KEXEC_POST_NOTIFIERS:-}" == "1" ]]; then
    pass_check "pvpanic device + crash_kexec_post_notifiers enabled for kdump GUEST_CRASHLOADED events"
  else
    fail_check "Both QEMU_PVPANIC_ENABLED=1 and GUEST_CMDLINE_CRASH_KEXEC_POST_NOTIFIERS=1 are required"
  fi
fi

if [[ "${FAILURES}" -gt 0 ]]; then
  exit 1
fi
exit 0
""",
        remediate_body="""mkdir -p "${SYS_ROOT}/etc/nebius-kubevirt-lab"
cat > "${SYS_ROOT}/etc/nebius-kubevirt-lab/hypervisor-profile.env" <<'EOF'
HOST_PAGE_SIZE_BYTES=4096
HOST_IOMMU_PASSTHROUGH=1
PCIE_ACS_ENFORCED=1
PCIE_ACS_UNSAFE_OVERRIDE=0
Q35_PCI_HOLE64_SIZE_GIB=2048
QEMU_PVPANIC_ENABLED=1
GUEST_CMDLINE_CRASH_KEXEC_POST_NOTIFIERS=1
EOF
""",
    ),
)

_LAB_BY_ID: dict[str, LabScenario] = {
    scenario.lab_id: scenario for scenario in NEBIUS_LAB_SCENARIOS
}


def list_labs() -> tuple[LabScenario, ...]:
    """Returns all built-in Broken GCP VM Troubleshooting Lab scenarios.

    Returns:
        Tuple of built-in ``LabScenario`` definitions.
    """
    return NEBIUS_LAB_SCENARIOS


def get_lab_scenario(lab_id: str) -> LabScenario:
    """Looks up a built-in troubleshooting lab scenario by identifier.

    Args:
        lab_id: Kebab-case lab identifier.

    Returns:
        Matching ``LabScenario`` object.

    Raises:
        ValueError: If ``lab_id`` is not in ``NEBIUS_LAB_SCENARIOS``.
    """
    scenario = _LAB_BY_ID.get(lab_id.strip())
    if scenario is None:
        valid_ids = ", ".join(sorted(_LAB_BY_ID))
        msg = f"Unknown lab_id {lab_id!r}. Valid built-in labs: {valid_ids}"
        raise ValueError(msg)
    return scenario


def _resolve_bundle_dir(base_or_target: Path | None, leaf_name: str) -> Path:
    """Resolves output bundle path without duplicating ``leaf_name`` if trailing.

    Args:
        base_or_target: Optional root or leaf path; defaults to ``DEFAULT_LABS_OUTPUT_ROOT``.
        leaf_name: Bundle subdirectory name (e.g. ``lab_id``).

    Returns:
        Resolved bundle directory path.
    """
    root = base_or_target if base_or_target is not None else DEFAULT_LABS_OUTPUT_ROOT
    if root.name == leaf_name:
        return root
    return root / leaf_name


def _write_scenario_bundle(
    scenario: LabScenario,
    bundle_dir: Path,
    arch: VmArch | None = None,
) -> GeneratedLabBundle:
    """Writes all six standard lab files into ``bundle_dir``.

    Args:
        scenario: Scenario definition to render.
        bundle_dir: Destination directory for the generated bundle.
        arch: Optional VM architecture override (`x86_64` or `arm64`).

    Returns:
        ``GeneratedLabBundle`` manifest of written files.
    """
    bundle_dir.mkdir(parents=True, exist_ok=True)
    selected_arch = arch or scenario.default_arch

    mission_path = bundle_dir / "MISSION_BRIEF.md"
    hints_path = bundle_dir / "HINTS.md"
    inject_path = bundle_dir / "inject_fault.sh"
    verify_path = bundle_dir / "verify_fix.sh"
    remediate_path = bundle_dir / "remediate_reference.sh"
    gcloud_path = bundle_dir / "gcloud_vm_lab.sh"

    mission_path.write_text(scenario.mission_brief_md, encoding="utf-8")
    hints_path.write_text(scenario.hints_md, encoding="utf-8")
    inject_path.write_text(
        f"{_SAFETY_PREAMBLE}\n{scenario.inject_fault_body.lstrip()}",
        encoding="utf-8",
    )
    verify_path.write_text(
        f"{_VERIFY_PREAMBLE}\n{scenario.verify_fix_body.lstrip()}",
        encoding="utf-8",
    )
    remediate_path.write_text(
        f"{_SAFETY_PREAMBLE}\n{scenario.remediate_body.lstrip()}",
        encoding="utf-8",
    )
    gcloud_path.write_text(
        _render_gcloud_helper(scenario.lab_id, selected_arch),
        encoding="utf-8",
    )

    for script_path in (inject_path, verify_path, remediate_path, gcloud_path):
        script_path.chmod(_SCRIPT_MODE)

    return GeneratedLabBundle(
        lab_id=scenario.lab_id,
        output_dir=bundle_dir,
        files=(
            mission_path,
            hints_path,
            inject_path,
            verify_path,
            remediate_path,
            gcloud_path,
        ),
    )


def generate_lab(
    lab_id: str,
    output_dir: Path | None = None,
    *,
    arch: VmArch | None = None,
) -> GeneratedLabBundle:
    """Generates a complete 6-file Broken GCP VM Troubleshooting Lab bundle.

    Args:
        lab_id: Built-in lab scenario ID to generate.
        output_dir: Optional root or target directory override.
        arch: Optional VM architecture override (`x86_64` or `arm64`).

    Returns:
        ``GeneratedLabBundle`` describing the generated bundle on disk.
    """
    scenario = get_lab_scenario(lab_id)
    bundle_dir = _resolve_bundle_dir(output_dir, scenario.lab_id)
    return _write_scenario_bundle(scenario, bundle_dir, arch=arch)


def scaffold_custom_lab(
    document: ReferenceDocument,
    section: ReferenceSection,
    output_dir: Path | None = None,
    *,
    custom_lab_id: str | None = None,
    arch: VmArch = "x86_64",
) -> GeneratedLabBundle:
    """Converts any parsed corpus section into a structured custom lab skeleton.

    Background synthesis agents (`run_workflow` / `invoke_subagent`) call this
    generator first to get workstation-safe `inject_fault.sh`, `verify_fix.sh`,
    `remediate_reference.sh`, and `gcloud_vm_lab.sh` scaffolding anchored to a
    newly added Gemini Notebook or reference Markdown section.

    Args:
        document: Source ``ReferenceDocument`` from ``corpus.scan_corpus()``.
        section: Target ``ReferenceSection`` to convert into a lab skeleton.
        output_dir: Optional root or target directory override.
        custom_lab_id: Optional explicit kebab-case ID; defaults to ``custom-<section_id>``.
        arch: Target GCP VM architecture (`x86_64` or `arm64`).

    Returns:
        ``GeneratedLabBundle`` pointing to the newly scaffolded custom lab skeleton.
    """
    raw_id = custom_lab_id or f"custom-{section.section_id}"
    lab_id = _SLUG_CLEAN_RE.sub("-", raw_id.lower()).strip("-")[:48] or "custom-lab"
    machine_type = "t2a-standard-2" if arch == "arm64" else "e2-standard-2"
    anchor = f"{document.file_name}#{section.section_id}"

    trap_lines = [
        f"- **{trap.title}**: {trap.question} -> {trap.answer_summary}"
        for trap in section.interviewer_traps
    ]
    trap_block = (
        "\n".join(trap_lines)
        if trap_lines
        else "- Synthesize Socratic traps from section invariants."
    )

    table_notes = [
        f"- Table ({tbl.classification}, line {tbl.line_start}): {', '.join(tbl.headers)}"
        for tbl in section.tables
    ]
    table_block = (
        "\n".join(table_notes)
        if table_notes
        else "- No GFM tables in section; derive checks from prose."
    )

    mission_md = f"""# NOC Incident Ticket: Custom Synthesis Lab (`{lab_id}`)

## Alert Summary

Synthesized incident drill targeting **{section.heading}** (`{document.title}`).
Observe live telemetry symptoms on the lab VM and restore healthy subsystem invariants
without consulting `HINTS.md`.

## Context Excerpt (Non-Spoiler)

{section.summary or "Investigate subsystem degradation reported by cluster health checks."}

## Rules of Engagement

1. Diagnose using standard Linux/networking/fleet CLI inspection tools.
2. Remediate the root cause cleanly and verify via `sudo bash verify_fix.sh`.
"""

    hints_md = f"""# Progressive Hints & Corpus Blueprint: `{lab_id}`

## Source Corpus Anchor

- **Reference File**: `{anchor}` (lines {section.line_start}-{section.line_end})

## Extracted Tables & Failure Signals

{table_block}

## Extracted Interviewer Follow-Up Traps

{trap_block}

## Synthesis Note for Background Agents

Flesh out Tier 1/2/3 hints and concrete sysctl/daemon assertions matching `{anchor}` while
keeping `--confirm-lab-vm` workstation-protection intact in `inject_fault.sh`.
"""

    inject_body = f"""CFG_DIR="${{SYS_ROOT}}/etc/nebius-custom-lab"
mkdir -p "${{CFG_DIR}}"
cat > "${{CFG_DIR}}/{lab_id}.env" <<'EOF'
# Custom lab skeleton synthesized from {anchor}
SUBSYSTEM_HEALTHY=0
EOF
echo "injected" > "${{STATE_DIR}}/{lab_id}.state"
"""

    verify_body = f"""CFG_FILE="${{SYS_ROOT}}/etc/nebius-custom-lab/{lab_id}.env"
if [[ ! -f "${{CFG_FILE}}" ]]; then
  fail_check "Missing custom lab config ${{CFG_FILE}}"
elif grep -Eq "^SUBSYSTEM_HEALTHY=1$" "${{CFG_FILE}}"; then
  pass_check "Custom lab {lab_id} remediated cleanly"
else
  fail_check "SUBSYSTEM_HEALTHY=1 not yet satisfied in ${{CFG_FILE}}"
fi

if [[ "${{FAILURES}}" -gt 0 ]]; then
  exit 1
fi
exit 0
"""

    remediate_body = f"""CFG_DIR="${{SYS_ROOT}}/etc/nebius-custom-lab"
mkdir -p "${{CFG_DIR}}"
cat > "${{CFG_DIR}}/{lab_id}.env" <<'EOF'
SUBSYSTEM_HEALTHY=1
EOF
"""

    scenario = LabScenario(
        lab_id=lab_id,
        title=f"Custom Lab: {section.heading}",
        severity="SEV-2",
        domain=document.title,
        default_arch=arch,
        gcp_machine_type=machine_type,
        reference_anchor=anchor,
        summary=section.summary or f"Custom lab scaffolded from {anchor}.",
        mission_brief_md=mission_md,
        hints_md=hints_md,
        inject_fault_body=inject_body,
        verify_fix_body=verify_body,
        remediate_body=remediate_body,
    )
    bundle_dir = _resolve_bundle_dir(output_dir, lab_id)
    return _write_scenario_bundle(scenario, bundle_dir, arch=arch)
