"""Unit and integration tests for scripts/examples/run_go_examples.py."""

import shutil
import subprocess
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from hypothesis import given
from hypothesis import strategies as st

from scripts.examples import run_go_examples as runner


if TYPE_CHECKING:
    from collections.abc import Mapping


REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[3]

SAMPLE_FABRIC_LOG: Final[str] = (
    "[GO_DEMO] demo=fabric_rollout scenario=healthy_rollout status=ok "
    "waves=canary,rack_wave,full_fabric ops=4 drift=0\n"
    "[GO_DEMO] demo=fabric_rollout scenario=rollback_and_drift status=ok "
    "failed_wave=rack_wave rolled_back=3 drift_findings=2\n"
)

SAMPLE_REDFISH_LOG: Final[str] = (
    "[GO_DEMO] demo=redfish_probe scenario=fleet_health_and_etag status=ok "
    "nodes=6 healthy=5 degraded=1 etag_retries=1 task_polls=2 max_concurrency=2\n"
    "[GO_DEMO] demo=redfish_probe scenario=etag_conflict_exhausted status=ok "
    "node=gpu-r02-conflict code=412 retries=2 attempts=3\n"
)

SAMPLE_DEMO_LOGS: Final[frozendict[str, str]] = frozendict[str, str]() | {
    "fabric_rollout": SAMPLE_FABRIC_LOG,
    "redfish_probe": SAMPLE_REDFISH_LOG,
}


# Tier 1: canonical behavior


def test_parse_demo_log_extracts_scenarios_and_fields() -> None:
    """Parser extracts structured Go demo scenarios, status, and key-value fields."""
    noisy = f"compiler note ignored\n{SAMPLE_FABRIC_LOG}trailing note\n"
    records = runner.parse_demo_log(noisy)
    assert len(records) == 2
    assert records[0].demo == "fabric_rollout"
    assert records[0].scenario == "healthy_rollout"
    assert records[0].status == "ok"
    assert records[0].fields["waves"] == "canary,rack_wave,full_fabric"
    assert records[1].scenario == "rollback_and_drift"
    assert records[1].fields["rolled_back"] == "3"


def test_verify_demo_logs_passes_on_valid_outputs() -> None:
    """Canonical outputs for both Go 1.27.4+ demos pass all invariant checks."""
    verdict = runner.verify_demo_logs(SAMPLE_DEMO_LOGS)
    assert verdict.passed is True
    assert verdict.errors == []
    assert len(verdict.records) == 4

    table = runner.format_summary_table(verdict)
    assert "fabric_rollout" in table
    assert "redfish_probe" in table
    assert "fleet_health_and_etag" in table


def test_main_runs_both_demos_and_prints_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Mocked CLI run executes both Go demos with GOTOOLCHAIN=local and exits 0."""
    fake_go = tmp_path / "go"
    fake_go.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake_go.chmod(0o755)

    def fake_which(name: str) -> str | None:
        return str(fake_go) if name == "go" else None

    monkeypatch.setattr(shutil, "which", fake_which)

    def fake_run(
        cmd: list[str],
        *,
        cwd: Path | None = None,
        env: Mapping[str, str] | None = None,
        **kwargs: object,
    ) -> subprocess.CompletedProcess[str]:
        assert cwd == tmp_path.resolve()
        assert env is not None
        assert env.get("CGO_ENABLED") == "0"
        assert env.get("GOTOOLCHAIN") == "local"
        assert kwargs["capture_output"] is True
        assert kwargs["text"] is True
        assert isinstance(kwargs["timeout"], float)
        assert kwargs["timeout"] > 0.0
        assert kwargs["check"] is False
        assert cmd[1] == "run"
        pkg = cmd[2]
        if pkg.endswith("fabric_rollout_demo"):
            return subprocess.CompletedProcess(
                cmd, 0, stdout=SAMPLE_FABRIC_LOG, stderr=""
            )
        if pkg.endswith("redfish_probe_demo"):
            return subprocess.CompletedProcess(
                cmd, 0, stdout=SAMPLE_REDFISH_LOG, stderr=""
            )
        raise AssertionError(f"Unexpected Go target: {pkg}")

    monkeypatch.setattr(subprocess, "run", fake_run)
    exit_code = runner.main(["--timeout", "15.0", "--repo-root", str(tmp_path)])
    captured = capsys.readouterr()

    assert exit_code == 0, captured.err
    assert "Go 1.27.4+ Infrastructure Showcase Summary" in captured.out
    assert (
        "GO EXAMPLES PASSED (2/2 Go 1.27.4+ infrastructure demos verified)"
        in captured.out
    )


@pytest.mark.integration
def test_live_go_run_executes_real_showcase_demos(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """When Go >= 1.27.4 is on PATH, executes both Go CLI demos end-to-end."""
    if shutil.which("go") is None:
        pytest.skip("go toolchain not on PATH in isolated Python environment")

    (tmp_path / "go.mod").write_text(
        "module github.com/jamielapointe/lc_dsa_practice\n\ngo 1.27.4\n",
        encoding="utf-8",
    )
    (tmp_path / "examples").symlink_to(REPO_ROOT / "examples", target_is_directory=True)

    exit_code = runner.run_go_examples(repo_root=tmp_path, timeout_sec=60.0)
    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert "GO EXAMPLES PASSED" in captured.out


# Tier 2: boundary and error cases


def test_verify_demo_logs_detects_missing_and_mismatched_invariants() -> None:
    """Missing demo logs, non-ok statuses, and altered counters fail verification."""
    tampered_redfish = SAMPLE_REDFISH_LOG.replace("healthy=5", "healthy=4").replace(
        "status=ok node=gpu-r02-conflict",
        "status=fail node=gpu-r02-conflict",
    )
    verdict = runner.verify_demo_logs({
        "fabric_rollout": "",
        "redfish_probe": tampered_redfish,
    })
    assert verdict.passed is False
    assert any("fabric_rollout" in err for err in verdict.errors)
    assert any("healthy" in err for err in verdict.errors)
    assert any("non-ok status" in err for err in verdict.errors)


def test_run_go_examples_fails_cleanly_when_go_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Missing `go` binary on PATH logs an actionable error and returns exit code 1."""

    def missing_which(_name: str) -> str | None:
        return None

    monkeypatch.setattr(shutil, "which", missing_which)
    assert runner.run_go_examples(repo_root=tmp_path) == 1
    assert "GO EXAMPLES FAILED" in capsys.readouterr().err


def test_run_go_examples_handles_nonzero_exit_and_timeout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Non-zero `go run` exit codes and timeouts return exit code 1."""
    fake_go = tmp_path / "go"
    fake_go.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake_go.chmod(0o755)

    def fake_which(name: str) -> str | None:
        return str(fake_go) if name == "go" else None

    monkeypatch.setattr(shutil, "which", fake_which)

    def fake_nonzero(
        cmd: list[str], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        if cmd[2].endswith("fabric_rollout_demo"):
            return subprocess.CompletedProcess(
                cmd, 2, stdout="", stderr="compile error\n"
            )
        return subprocess.CompletedProcess(cmd, 0, stdout=SAMPLE_REDFISH_LOG, stderr="")

    monkeypatch.setattr(subprocess, "run", fake_nonzero)
    assert runner.run_go_examples(repo_root=tmp_path) == 1
    err_out = capsys.readouterr().err
    assert "exited with code 2" in err_out

    def fake_timeout(
        cmd: list[str], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(cmd, 1.5)

    monkeypatch.setattr(subprocess, "run", fake_timeout)
    assert runner.run_go_examples(repo_root=tmp_path, timeout_sec=1.5) == 1
    assert "timed out" in capsys.readouterr().err


def test_cli_rejects_non_positive_timeout() -> None:
    """Cyclopts validator rejects zero or negative --timeout values."""
    with pytest.raises(SystemExit):
        runner.main(["--timeout", "0"])


# Tier 3: property-based invariants


@given(
    key=st.from_regex(r"[a-z][a-z0-9_]{1,12}", fullmatch=True),
    val=st.from_regex(r"[a-zA-Z0-9_,.-]{1,16}", fullmatch=True),
)
def test_parse_demo_log_roundtrips_arbitrary_kv_tokens(key: str, val: str) -> None:
    """Any valid key=value token emitted on a [GO_DEMO] line parses losslessly."""
    line = f"[GO_DEMO] demo=fabric_rollout scenario=prop status=ok {key}={val}\n"
    records = runner.parse_demo_log(line)
    assert len(records) == 1
    assert records[0].fields[key] == val


def test_all_expected_invariants_reference_registered_demos() -> None:
    """Every invariant scenario belongs to a registered GO_DEMO_TARGETS entry."""
    registered = {demo for demo, _target in runner.GO_DEMO_TARGETS}
    for demo, _scenario, _pairs in runner.EXPECTED_INVARIANTS:
        assert demo in registered


# Tier 4: stress


@pytest.mark.stress
def test_log_verification_scales_over_large_logs() -> None:
    """Parsing and verifying 10,000 noisy log lines finishes well under 1 second."""
    noise = "\n".join(f"go: diagnostic line {idx}" for idx in range(5000))
    logs = {
        "fabric_rollout": f"{noise}\n{SAMPLE_FABRIC_LOG}\n{noise}",
        "redfish_probe": f"{noise}\n{SAMPLE_REDFISH_LOG}\n{noise}",
    }

    start = time.perf_counter()
    verdict = runner.verify_demo_logs(logs)
    elapsed = time.perf_counter() - start

    assert verdict.passed is True
    assert elapsed < 1.0
