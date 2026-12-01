"""CLI tests for `nebius_prep.cli` and `python -m nebius_prep`."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from nebius_prep.cli import main


@pytest.mark.unit
class TestNebiusPrepCli:
    """Exercises all Cyclopts subcommands in human-readable and `--json` modes."""

    def test_corpus_scan_and_custom_lab_cli(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """`corpus-scan` and `scaffold-custom-lab` succeed in text and JSON modes."""
        refs = tmp_path / "refs"
        refs.mkdir()
        (refs / "doc.md").write_text(
            "# Sample Doc\n\n## Custom Section\nSummary.\n",
            encoding="utf-8",
        )

        main(["corpus-scan", "--references-dir", str(refs)])
        text_out = capsys.readouterr().out
        assert "Nebius Corpus Snapshot" in text_out

        main(["corpus-scan", "--references-dir", str(refs), "--json"])
        parsed = json.loads(capsys.readouterr().out)
        assert parsed["document_count"] == 1

        out_dir = tmp_path / "custom_out"
        main([
            "scaffold-custom-lab",
            "custom-section",
            "--references-dir",
            str(refs),
            "--output-dir",
            str(out_dir),
            "--json",
        ])
        lab_json = json.loads(capsys.readouterr().out)
        assert Path(lab_json["output_dir"]).is_dir()

        synth_target = tmp_path / "synth-custom-section"
        main([
            "scaffold-custom-lab",
            "custom-section",
            "--lab-id",
            "synth-custom-section",
            "--references-dir",
            str(refs),
            "--output-dir",
            str(synth_target),
            "--json",
        ])
        synth_json = json.loads(capsys.readouterr().out)
        assert Path(synth_json["output_dir"]) == synth_target
        assert (synth_target / "MISSION_BRIEF.md").is_file()

        main([
            "scaffold-custom-lab",
            "custom-section",
            "--references-dir",
            str(refs),
            "--output-dir",
            str(tmp_path / "custom_text"),
        ])
        assert "Scaffolded custom lab" in capsys.readouterr().out

    def test_problem_commands_text_and_json(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """`list-problems`, `recommend`, and `mock-pair` render cleanly."""
        main(["list-problems", "--round", "1", "--language", "cpp"])
        assert "/leetcode-setup" in capsys.readouterr().out

        main(["list-problems", "--category", "sliding-window", "--json"])
        items = json.loads(capsys.readouterr().out)
        assert len(items) == 6

        main(["recommend", "--round", "2", "--language", "go", "--seed", "11"])
        rec_text = capsys.readouterr().out
        assert "Nebius Recommendation" in rec_text
        assert "Go 1.24+" in rec_text

        main(["recommend", "--round", "2", "--language", "python", "--json"])
        rec_json = json.loads(capsys.readouterr().out)
        assert len(rec_json["recommendations"]) == 1

        main(["mock-pair", "--language", "rust", "--seed", "5"])
        assert "90-Minute Round 2" in capsys.readouterr().out

        main(["mock-pair", "--language", "python", "--seed", "5", "--json"])
        pair_json = json.loads(capsys.readouterr().out)
        assert pair_json["problem_one"]["difficulty"] == "Medium"
        assert pair_json["problem_two"]["difficulty"] == "Hard"

    def test_labs_and_katas_cli_commands(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """`list-labs`, `generate-lab`, `list-katas`, and `generate-kata` work end-to-end."""
        main(["list-labs"])
        assert "ssh-phase-a-pam-dns-stall" in capsys.readouterr().out

        main(["list-labs", "--json"])
        assert len(json.loads(capsys.readouterr().out)) == 6

        main(["generate-lab", "ssh-phase-a-pam-dns-stall", "-o", str(tmp_path)])
        assert "Generated Nebius Lab" in capsys.readouterr().out

        main([
            "generate-lab",
            "pxe-dhcp-opt93-opt77-boot-loop",
            "-o",
            str(tmp_path),
            "--json",
        ])
        assert (
            "pxe-dhcp-opt93-opt77-boot-loop"
            in json.loads(capsys.readouterr().out)["lab_id"]
        )

        main(["list-katas"])
        assert "fencing-token-cas-lease" in capsys.readouterr().out

        main(["list-katas", "--json"])
        assert len(json.loads(capsys.readouterr().out)) == 6

        main([
            "generate-kata",
            "fencing-token-cas-lease",
            "--lang",
            "python",
            "-o",
            str(tmp_path),
        ])
        assert "Generated Nebius Kata" in capsys.readouterr().out

        main([
            "generate-kata",
            "nccl-busbw-dcgm-health-gate",
            "--lang",
            "go",
            "-o",
            str(tmp_path),
            "--json",
        ])
        assert json.loads(capsys.readouterr().out)["language"] == "go"

    def test_module_entrypoint_emits_zero_runtime_warnings(self) -> None:
        """Running `python -W error -m nebius_prep list-katas` emits zero warnings."""
        src_root = str(Path(__file__).resolve().parents[1] / "src")
        env = {**os.environ, "PYTHONPATH": src_root}
        proc = subprocess.run(
            [sys.executable, "-W", "error", "-m", "nebius_prep", "list-katas"],
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stderr
        assert "fencing-token-cas-lease" in proc.stdout
