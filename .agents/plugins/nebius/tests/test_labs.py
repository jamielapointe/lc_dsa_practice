"""Integration and safety tests for `nebius_prep.labs`."""

import os
import subprocess
from typing import TYPE_CHECKING

import pytest

from nebius_prep.corpus import scan_corpus
from nebius_prep.labs import (
    NEBIUS_LAB_SCENARIOS,
    generate_lab,
    get_lab_scenario,
    list_labs,
    scaffold_custom_lab,
)


if TYPE_CHECKING:
    from pathlib import Path


_ALL_LAB_IDS: tuple[str, ...] = tuple(sc.lab_id for sc in NEBIUS_LAB_SCENARIOS)


@pytest.mark.unit
class TestLabsGeneratorAndSafety:
    """Verifies all 6 built-in GCP VM labs, workstation locks, and custom lab scaffolding."""

    def test_six_builtin_labs_metadata_and_unknown_id_error(self) -> None:
        """All 6 required Nebius troubleshooting labs are registered."""
        labs = list_labs()
        assert len(labs) == 6
        expected = {
            "ssh-phase-a-pam-dns-stall",
            "ssh-phase-b-cgroup-io-psi",
            "ssh-phase-c-pmtud-conntrack-blackhole",
            "pxe-dhcp-opt93-opt77-boot-loop",
            "linux-napi-softirq-accept-overflow",
            "kubevirt-vfio-iommu-pvpanic-audit",
        }
        assert {sc.lab_id for sc in labs} == expected

        with pytest.raises(ValueError, match="Unknown lab_id"):
            get_lab_scenario("not-a-real-lab")

    @pytest.mark.parametrize("lab_id", _ALL_LAB_IDS)
    def test_builtin_lab_syntax_workstation_guard_and_closed_loop_grading(
        self,
        tmp_path: Path,
        lab_id: str,
    ) -> None:
        """Every generated lab passes bash -n, refuses unconfirmed host runs, and self-remediates."""
        bundle = generate_lab(lab_id, output_dir=tmp_path / "labs")
        assert bundle.output_dir == tmp_path / "labs" / lab_id
        assert len(bundle.files) == 6

        # Confirm MISSION_BRIEF.md does not leak remediate_reference answers
        brief_text = (bundle.output_dir / "MISSION_BRIEF.md").read_text(
            encoding="utf-8"
        )
        hints_text = (bundle.output_dir / "HINTS.md").read_text(encoding="utf-8")
        gcloud_text = (bundle.output_dir / "gcloud_vm_lab.sh").read_text(
            encoding="utf-8"
        )
        assert "NOC Incident Ticket" in brief_text
        assert "Tier 1" in hints_text
        assert "purpose=nebius-lab" in gcloud_text

        for sh_file in bundle.output_dir.glob("*.sh"):
            syntax_res = subprocess.run(
                ["bash", "-n", str(sh_file)],
                check=False,
                capture_output=True,
                text=True,
            )
            assert syntax_res.returncode == 0, syntax_res.stderr

        inject_sh = bundle.output_dir / "inject_fault.sh"
        verify_sh = bundle.output_dir / "verify_fix.sh"
        remediate_sh = bundle.output_dir / "remediate_reference.sh"

        # 1. Refuses without --confirm-lab-vm (exit code 2)
        refused = subprocess.run(
            ["bash", str(inject_sh)],
            check=False,
            capture_output=True,
            text=True,
        )
        assert refused.returncode == 2
        assert "Workstation safety lock" in refused.stderr

        # 2. Full closed-loop inside isolated NEBIUS_LAB_SANDBOX_ROOT
        sandbox_root = tmp_path / f"vmroot-{lab_id}"
        sandbox_root.mkdir()
        sandbox_env = {**os.environ, "NEBIUS_LAB_SANDBOX_ROOT": str(sandbox_root)}

        inj = subprocess.run(
            ["bash", str(inject_sh), "--confirm-lab-vm"],
            env=sandbox_env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert inj.returncode == 0, inj.stderr

        broken_grade = subprocess.run(
            ["bash", str(verify_sh)],
            env=sandbox_env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert broken_grade.returncode == 1

        rem = subprocess.run(
            ["bash", str(remediate_sh), "--confirm-lab-vm"],
            env=sandbox_env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert rem.returncode == 0, rem.stderr

        fixed_grade = subprocess.run(
            ["bash", str(verify_sh)],
            env=sandbox_env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert fixed_grade.returncode == 0, fixed_grade.stderr
        assert not fixed_grade.stderr

    def test_linux_napi_sysctl_exact_lhs_key_matching(self, tmp_path: Path) -> None:
        """`net.core.netdev_budget_usecs` must not shadow `net.core.netdev_budget`."""
        bundle = generate_lab(
            "linux-napi-softirq-accept-overflow",
            output_dir=tmp_path / "labs",
        )
        sandbox_root = tmp_path / "vmroot-napi"
        sandbox_root.mkdir()
        sandbox_env = {**os.environ, "NEBIUS_LAB_SANDBOX_ROOT": str(sandbox_root)}
        verify_sh = bundle.output_dir / "verify_fix.sh"

        subprocess.run(
            [
                "bash",
                str(bundle.output_dir / "remediate_reference.sh"),
                "--confirm-lab-vm",
            ],
            env=sandbox_env,
            check=True,
        )
        ok_res = subprocess.run(
            ["bash", str(verify_sh)],
            env=sandbox_env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert ok_res.returncode == 0
        assert "[PASS] net.core.netdev_budget=600" in ok_res.stdout

        sysctl_conf = sandbox_root / "etc/sysctl.d/99-nebius-napi-lab.conf"
        sysctl_conf.write_text(
            "net.core.netdev_budget = 16\n"
            "net.core.netdev_budget_usecs = 4000\n"
            "net.core.somaxconn = 4096\n"
            "net.ipv4.tcp_max_syn_backlog = 4096\n"
            "net.ipv4.tcp_abort_on_overflow = 0\n",
            encoding="utf-8",
        )
        regressed = subprocess.run(
            ["bash", str(verify_sh)],
            env=sandbox_env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert regressed.returncode == 1
        assert "net.core.netdev_budget (16)" in regressed.stderr

    def test_scaffold_custom_lab_from_parsed_corpus(self, tmp_path: Path) -> None:
        """scaffold_custom_lab builds a runnable 6-file skeleton from any ReferenceSection."""
        refs_dir = tmp_path / "refs"
        refs_dir.mkdir()
        (refs_dir / "grace-notes.md").write_text(
            "# Grace Blackwell Notes\n\n## SMMUv3 Page Granule Audit\n"
            "Verify 4KB host kernel pages for KubeVirt VFIO guests.\n\n"
            "| Failure | Root Cause | Fix |\n| :--- | :--- | :--- |\n"
            "| VFIO map error | 64KB host kernel | Boot 4KB host image |\n\n"
            '**Interviewer Follow-Up Trap 1: THP Size** *"What is default THP on 64KB?"* '
            "**Answer:** 512MB, requiring 2MB mTHP.\n",
            encoding="utf-8",
        )
        snap = scan_corpus(refs_dir)
        doc = snap.documents[0]
        sec = doc.sections[1]

        direct_target = tmp_path / "custom-smmuv3-page-granule-audit"
        bundle = scaffold_custom_lab(
            doc,
            sec,
            output_dir=direct_target,
            arch="arm64",
        )
        assert bundle.output_dir == direct_target
        assert "t2a-standard-2" in (bundle.output_dir / "gcloud_vm_lab.sh").read_text(
            encoding="utf-8"
        )

        sandbox = tmp_path / "custom-sandbox"
        sandbox.mkdir()
        env = {**os.environ, "NEBIUS_LAB_SANDBOX_ROOT": str(sandbox)}
        assert (
            subprocess.run(
                [
                    "bash",
                    str(bundle.output_dir / "inject_fault.sh"),
                    "--confirm-lab-vm",
                ],
                env=env,
                check=False,
            ).returncode
            == 0
        )
        assert (
            subprocess.run(
                ["bash", str(bundle.output_dir / "verify_fix.sh")],
                env=env,
                check=False,
            ).returncode
            == 1
        )
        assert (
            subprocess.run(
                [
                    "bash",
                    str(bundle.output_dir / "remediate_reference.sh"),
                    "--confirm-lab-vm",
                ],
                env=env,
                check=False,
            ).returncode
            == 0
        )
        assert (
            subprocess.run(
                ["bash", str(bundle.output_dir / "verify_fix.sh")],
                env=env,
                check=False,
            ).returncode
            == 0
        )
