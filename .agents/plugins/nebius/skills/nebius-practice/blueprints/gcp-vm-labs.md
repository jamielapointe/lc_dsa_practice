# Authoring Blueprint: Broken GCP VM Troubleshooting Labs

Background synthesis agents (`workflows/synthesize_from_references.py` or `invoke_subagent`) MUST follow this blueprint whenever converting a Nebius reference
Markdown section (`references/*.md`) into an interactive Broken GCP VM Troubleshooting Lab.

## 1. Output Location & Repository Isolation

- Write generated lab bundles strictly inside `.agents/scratch/nebius_labs/<lab-id>/` (or an explicit caller-supplied `--output-dir` outside tracked repo
  paths).
- `.agents/scratch/` is gitignored and excluded from `ruff`, `rumdl`, `deptry`, and `prek` so intentionally broken `sshd`, `dhcpd`, `sysctl`, or `KubeVirt`
  configs never pollute repository CI.
- Every `<lab-id>` must be lowercase kebab-case (`<= 48` characters) so `nebius-lab-<lab-id>` forms a valid RFC 1035 GCP Compute Engine instance name.

## 2. Mandatory 6-File Bundle Contract

Every generated lab directory MUST contain these exact 6 files:

| File | Required Contents & Invariants |
| :--- | :--- |
| `MISSION_BRIEF.md` | Realistic PagerDuty / NOC incident ticket (`SEV-1` or `SEV-2`) describing observable symptoms, customer/cluster blast radius, and rules of engagement with **zero root-cause spoilers**. |
| `HINTS.md` | Progressive **Tier 1** (subsystem/phase isolation), **Tier 2** (exact Linux/network diagnostic commands), and **Tier 3** (concrete fix) hints, followed by a concise **Architectural Post-Mortem** linking back to `references/<file>.md#<section>`. |
| `inject_fault.sh` | Executable (`0755`), `bash -n`-clean, idempotent fault-injection script starting with `set -euo pipefail` and the **Dual-Layer Workstation Safety Gate** (see Section 3). |
| `verify_fix.sh` | Executable (`0755`), `bash -n`-clean deterministic grader checking live config/kernel state; prints `[PASS]` / `[FAIL]` diagnostics and exits `0` when fixed or `1` when broken. |
| `remediate_reference.sh` | Executable (`0755`), `bash -n`-clean reference remediation script (guarded by the same workstation safety gate) enabling automated closed-loop self-testing. |
| `gcloud_vm_lab.sh` | Executable (`0755`), `bash -n`-clean GCP VM lifecycle wrapper (`create`, `inject`, `ssh`, `grade`, `destroy`). |

Start from `pixi run nebius-prep scaffold-custom-lab "<section-id>"` so the safety preamble and `gcloud_vm_lab.sh` lifecycle wrapper are generated
deterministically, then customize the fault, grader, remediation, brief, and hints.

## 3. Non-Negotiable Workstation & Cloud Safety Guardrails

1. **Dual-Layer Workstation Lock (`inject_fault.sh` & `remediate_reference.sh`)**:
   - **Gate 1 (`--confirm-lab-vm`)**: If `--confirm-lab-vm` is not passed on the command line, print an explicit error to `stderr` and `exit 2` before running
     any mutating command.
   - **Gate 2 (VM Sentinel or Sandbox Root)**: When `NEBIUS_LAB_SANDBOX_ROOT` is empty, verify that either `/etc/nebius-lab-vm-sentinel` exists OR GCP instance
     metadata `http://metadata.google.internal/computeMetadata/v1/instance/attributes/nebius-lab` returns `"true"`; otherwise `exit 3`. Never allow a stray
     `--confirm-lab-vm` invocation on the user's Linux workstation to touch `/etc` or live interfaces!
2. **Hermetic Sandbox Root (`NEBIUS_LAB_SANDBOX_ROOT`)**:
   - Prefix every config and state file path with `${SYS_ROOT}` (`SYS_ROOT="${NEBIUS_LAB_SANDBOX_ROOT:-}"`) and gate `systemctl` / `sysctl --system` live daemon
     calls behind `if [[ -z "${SYS_ROOT}" ]]; then ... fi`.
   - This allows background synthesis agents and `pytest` suites to test the full fault -> fail -> remediate -> pass loop inside `mktemp -d` without root
     privileges.
3. **GCP Cost & Accidental-Data-Loss Protection (`gcloud_vm_lab.sh`)**:
   - Default to low-cost Ubuntu 24.04 LTS instances: `e2-standard-2` (`ubuntu-2404-lts-amd64`) for `x86_64` labs and `t2a-standard-2` (`ubuntu-2404-lts-arm64`)
     for Grace/ARM64 labs.
   - Tag every VM with `--labels="purpose=nebius-lab,auto-cleanup=true,lab-id=<lab-id>"` and `--metadata="nebius-lab=true"`.
   - Prompt interactively for confirmation before `create` (billable resource) and `destroy` (irreversible deletion) unless `--yes` is explicitly supplied.
   - Before `gcloud compute instances delete`, refuse empty/wildcard names and verify `labels.purpose == nebius-lab` via `gcloud compute instances describe` so
     non-lab instances can never be deleted.

## 4. Pre-Delivery Verification Checklist

Before marking a synthesized lab ready, run all four checks and remove any temporary sandbox directories:

```bash
LAB_DIR=".agents/scratch/nebius_labs/<lab-id>"
bash -n "${LAB_DIR}"/*.sh

# 1. Confirm workstation-safety refusal without --confirm-lab-vm (must exit 2)
! bash "${LAB_DIR}/inject_fault.sh"

# 2. Confirm closed-loop fault -> fail -> remediate -> pass in ephemeral sandbox
SANDBOX="$(mktemp -d)"
trap 'rm -rf "${SANDBOX}"' EXIT
NEBIUS_LAB_SANDBOX_ROOT="${SANDBOX}" bash "${LAB_DIR}/inject_fault.sh" --confirm-lab-vm
! NEBIUS_LAB_SANDBOX_ROOT="${SANDBOX}" bash "${LAB_DIR}/verify_fix.sh"
NEBIUS_LAB_SANDBOX_ROOT="${SANDBOX}" bash "${LAB_DIR}/remediate_reference.sh" --confirm-lab-vm
NEBIUS_LAB_SANDBOX_ROOT="${SANDBOX}" bash "${LAB_DIR}/verify_fix.sh"
```
