"""Python 3.15 TDD-red stubs, pytest suites, and reference solutions for katas."""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True, kw_only=True)
class PythonKataTemplate:
    """Rendered file contents for a Python 3.15 infrastructure kata.

    Attributes:
        stub_py: TDD-red ``kata.py`` source (imports cleanly, fails assertions).
        test_py: ``test_kata.py`` suite supporting ``NEBIUS_KATA_VERIFY_REFERENCE=1``.
        reference_py: Reference implementation embedded inside ``REFERENCE_SOLUTION.md``.
        notes_md: Architectural rationale included in ``REFERENCE_SOLUTION.md``.
    """

    stub_py: str
    test_py: str
    reference_py: str
    notes_md: str


_LOADER_SNIPPET = '''import importlib.util
import os
import re
import types
from pathlib import Path


def _load_kata_module() -> types.ModuleType:
    """Loads either stub kata.py or the fenced solution in REFERENCE_SOLUTION.md."""
    kata_dir = Path(__file__).resolve().parent
    if os.environ.get("NEBIUS_KATA_VERIFY_REFERENCE") == "1":
        ref_md = (kata_dir / "REFERENCE_SOLUTION.md").read_text(encoding="utf-8")
        match = re.search(r"```python\\n(.*?)```", ref_md, re.DOTALL)
        assert match is not None, "Missing ```python block in REFERENCE_SOLUTION.md"
        mod = types.ModuleType("kata_ref")
        exec(compile(match.group(1), "REFERENCE_SOLUTION.md", "exec"), mod.__dict__)
        return mod

    stub_path = kata_dir / "kata.py"
    spec = importlib.util.spec_from_file_location("kata_stub", stub_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


kata = _load_kata_module()
'''


PYTHON_KATA_TEMPLATES: dict[str, PythonKataTemplate] = {
    # 1. fencing-token-cas-lease
    "fencing-token-cas-lease": PythonKataTemplate(
        stub_py='''"""Fencing Token CAS Lease & OOB Rack Redfish Proxy Guard (TDD-Red Stub)."""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True, kw_only=True)
class LeaseResult:
    """Result of attempting to acquire or renew a server lease."""

    acquired: bool
    fencing_token: int
    holder_id: str
    expires_at_ms: int


@dataclass(slots=True, frozen=True, kw_only=True)
class ProxyDecision:
    """Verdict returned by the Rack Redfish Proxy for a power command."""

    accepted: bool
    status_code: int
    reason: str
    high_water_token: int


class FencedControlPlane:
    """Coordinates monotonic CAS leases and target-side BMC token fencing."""

    def __init__(self) -> None:
        self._tokens: dict[str, int] = {}

    def acquire_lease(
        self,
        server_id: str,
        worker_id: str,
        now_ms: int,
        ttl_ms: int,
    ) -> LeaseResult:
        """Acquires or renews a lease and issues a monotonic fencing token."""
        if ttl_ms <= 0:
            msg = "ttl_ms must be positive"
            raise ValueError(msg)
        return LeaseResult(
            acquired=False,
            fencing_token=0,
            holder_id=worker_id,
            expires_at_ms=now_ms,
        )

    def execute_power_reset(
        self,
        server_id: str,
        fencing_token: int,
        lifecycle_state: str,
        *,
        force_allocated_drain: bool = False,
    ) -> ProxyDecision:
        """Evaluates a BMC reset command against high-water fencing and state guards."""
        _ = (server_id, fencing_token, lifecycle_state, force_allocated_drain)
        return ProxyDecision(
            accepted=False,
            status_code=501,
            reason="stub",
            high_water_token=0,
        )
''',
        reference_py='''"""Reference Solution: Monotonic CAS Lease & Rack Redfish Proxy Guard."""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True, kw_only=True)
class LeaseResult:
    """Result of attempting to acquire or renew a server lease."""

    acquired: bool
    fencing_token: int
    holder_id: str
    expires_at_ms: int


@dataclass(slots=True, frozen=True, kw_only=True)
class ProxyDecision:
    """Verdict returned by the Rack Redfish Proxy for a power command."""

    accepted: bool
    status_code: int
    reason: str
    high_water_token: int


@dataclass(slots=True, kw_only=True)
class _LeaseRecord:
    holder_id: str
    fencing_token: int
    expires_at_ms: int


class FencedControlPlane:
    """Coordinates monotonic CAS leases and target-side BMC token fencing."""

    def __init__(self) -> None:
        self._leases: dict[str, _LeaseRecord] = {}
        self._proxy_high_water: dict[str, int] = {}

    def acquire_lease(
        self,
        server_id: str,
        worker_id: str,
        now_ms: int,
        ttl_ms: int,
    ) -> LeaseResult:
        """Acquires or renews a lease and issues a monotonic fencing token."""
        if ttl_ms <= 0:
            msg = "ttl_ms must be positive"
            raise ValueError(msg)

        current = self._leases.get(server_id)
        if (
            current is not None
            and now_ms < current.expires_at_ms
            and current.holder_id != worker_id
        ):
            return LeaseResult(
                acquired=False,
                fencing_token=current.fencing_token,
                holder_id=current.holder_id,
                expires_at_ms=current.expires_at_ms,
            )

        prev_token = 0 if current is None else current.fencing_token
        next_token = prev_token + 1
        expires_at = now_ms + ttl_ms
        self._leases[server_id] = _LeaseRecord(
            holder_id=worker_id,
            fencing_token=next_token,
            expires_at_ms=expires_at,
        )
        return LeaseResult(
            acquired=True,
            fencing_token=next_token,
            holder_id=worker_id,
            expires_at_ms=expires_at,
        )

    def execute_power_reset(
        self,
        server_id: str,
        fencing_token: int,
        lifecycle_state: str,
        *,
        force_allocated_drain: bool = False,
    ) -> ProxyDecision:
        """Evaluates a BMC reset command against high-water fencing and state guards."""
        high_water = self._proxy_high_water.get(server_id, 0)
        if fencing_token <= 0 or fencing_token < high_water:
            return ProxyDecision(
                accepted=False,
                status_code=409,
                reason="stale_fencing_token",
                high_water_token=high_water,
            )

        if lifecycle_state == "ALLOCATED" and not force_allocated_drain:
            self._proxy_high_water[server_id] = fencing_token
            return ProxyDecision(
                accepted=False,
                status_code=409,
                reason="allocated_tenant_workload_guard",
                high_water_token=fencing_token,
            )

        self._proxy_high_water[server_id] = fencing_token
        return ProxyDecision(
            accepted=True,
            status_code=200,
            reason="ok",
            high_water_token=fencing_token,
        )
''',
        test_py=_LOADER_SNIPPET
        + """
import pytest


def test_split_brain_zombie_worker_rejected() -> None:
    cp = kata.FencedControlPlane()
    lease_a = cp.acquire_lease("srv-01", "worker-a", now_ms=1_000, ttl_ms=10_000)
    assert lease_a.acquired is True
    assert lease_a.fencing_token == 1

    # Contending worker-b denied before lease expiration
    denied = cp.acquire_lease("srv-01", "worker-b", now_ms=5_000, ttl_ms=10_000)
    assert denied.acquired is False
    assert denied.holder_id == "worker-a"

    # Worker A stalls past t=11_000; Worker B acquires epoch 2 and provisions node
    lease_b = cp.acquire_lease("srv-01", "worker-b", now_ms=11_000, ttl_ms=10_000)
    assert lease_b.acquired is True
    assert lease_b.fencing_token == 2

    ok_b = cp.execute_power_reset("srv-01", lease_b.fencing_token, "BURN_IN")
    assert ok_b.accepted is True
    assert ok_b.status_code == 200
    assert ok_b.high_water_token == 2

    # Zombie Worker A wakes up and flushes delayed ForceRestart(token=1)
    stale_a = cp.execute_power_reset("srv-01", lease_a.fencing_token, "BURN_IN")
    assert stale_a.accepted is False
    assert stale_a.status_code == 409
    assert stale_a.high_water_token == 2


def test_allocated_state_blocks_unforced_reset_and_same_holder_renews() -> None:
    cp = kata.FencedControlPlane()
    first = cp.acquire_lease("srv-02", "worker-a", now_ms=100, ttl_ms=500)
    renewed = cp.acquire_lease("srv-02", "worker-a", now_ms=300, ttl_ms=500)
    assert renewed.acquired is True
    assert renewed.fencing_token > first.fencing_token

    blocked = cp.execute_power_reset("srv-02", renewed.fencing_token, "ALLOCATED")
    assert blocked.accepted is False
    assert blocked.status_code == 409

    forced = cp.execute_power_reset(
        "srv-02",
        renewed.fencing_token,
        "ALLOCATED",
        force_allocated_drain=True,
    )
    assert forced.accepted is True
    assert forced.status_code == 200

    with pytest.raises(ValueError):
        cp.acquire_lease("srv-02", "worker-a", now_ms=500, ttl_ms=0)
""",
        notes_md=(
            "Time-bounded TTL leases alone never prevent split-brain hardware resets when a "
            "worker suffers a GC or network pause; pairing monotonic CAS tokens with a stateful "
            "high-water mark on the Rack Redfish Proxy guarantees delayed packets fail with 409."
        ),
    ),
    # 2. resilient-redfish-etag-client
    "resilient-redfish-etag-client": PythonKataTemplate(
        stub_py='''"""Resilient Redfish ETag, TaskService & Session Slot Guard (TDD-Red Stub)."""

from collections.abc import Callable
from dataclasses import dataclass


class RedfishPreconditionError(Exception):
    """Raised when HTTP 412 If-Match ETag validation fails."""


class RedfishSlotExhaustedError(Exception):
    """Raised when all BMC session slots are occupied."""


class RedfishTaskFailedError(Exception):
    """Raised when an HTTP 202 Redfish Task aborts or exceeds max polls."""


@dataclass(slots=True, frozen=True, kw_only=True)
class TaskPollFrame:
    """Simulated Redfish TaskService poll response."""

    task_state: str
    task_status: str = "OK"


class SimulatedBmcEndpoint:
    """Deterministic in-memory BMC endpoint tracking session slots and ETag."""

    def __init__(self, initial_etag: str = 'W/"rev-1"', max_slots: int = 8) -> None:
        self.current_etag = initial_etag
        self.max_slots = max_slots
        self.active_sessions: set[str] = set()
        self.boot_target = "None"
        self._seq = 0

    def create_session(self) -> str:
        if len(self.active_sessions) >= self.max_slots:
            msg = "BMC session slots exhausted (HTTP 503)"
            raise RedfishSlotExhaustedError(msg)
        self._seq += 1
        token = f"tok-{self._seq}"
        self.active_sessions.add(token)
        return token

    def delete_session(self, token: str) -> None:
        self.active_sessions.discard(token)


def patch_boot_override_resilient(
    bmc: SimulatedBmcEndpoint,
    expected_etag: str,
    boot_target: str,
    task_polls: tuple[TaskPollFrame, ...] = (),
    on_before_patch: Callable[[SimulatedBmcEndpoint], None] | None = None,
    max_task_polls: int = 10,
) -> str:
    """Authenticates, patches BootSourceOverrideTarget with If-Match, polls 202 task, and logs out."""
    _ = (bmc, expected_etag, boot_target, task_polls, on_before_patch, max_task_polls)
    return ""
''',
        reference_py='''"""Reference Solution: Resilient Redfish ETag, TaskService & Session Slot Teardown."""

from collections.abc import Callable
from dataclasses import dataclass


class RedfishPreconditionError(Exception):
    """Raised when HTTP 412 If-Match ETag validation fails."""


class RedfishSlotExhaustedError(Exception):
    """Raised when all BMC session slots are occupied."""


class RedfishTaskFailedError(Exception):
    """Raised when an HTTP 202 Redfish Task aborts or exceeds max polls."""


@dataclass(slots=True, frozen=True, kw_only=True)
class TaskPollFrame:
    """Simulated Redfish TaskService poll response."""

    task_state: str
    task_status: str = "OK"


class SimulatedBmcEndpoint:
    """Deterministic in-memory BMC endpoint tracking session slots and ETag."""

    def __init__(self, initial_etag: str = 'W/"rev-1"', max_slots: int = 8) -> None:
        self.current_etag = initial_etag
        self.max_slots = max_slots
        self.active_sessions: set[str] = set()
        self.boot_target = "None"
        self._seq = 0

    def create_session(self) -> str:
        if len(self.active_sessions) >= self.max_slots:
            msg = "BMC session slots exhausted (HTTP 503)"
            raise RedfishSlotExhaustedError(msg)
        self._seq += 1
        token = f"tok-{self._seq}"
        self.active_sessions.add(token)
        return token

    def delete_session(self, token: str) -> None:
        self.active_sessions.discard(token)


def patch_boot_override_resilient(
    bmc: SimulatedBmcEndpoint,
    expected_etag: str,
    boot_target: str,
    task_polls: tuple[TaskPollFrame, ...] = (),
    on_before_patch: Callable[[SimulatedBmcEndpoint], None] | None = None,
    max_task_polls: int = 10,
) -> str:
    """Authenticates, patches BootSourceOverrideTarget with If-Match, polls 202 task, and logs out."""
    token = bmc.create_session()
    try:
        if on_before_patch is not None:
            on_before_patch(bmc)

        if bmc.current_etag != expected_etag:
            msg = f"HTTP 412 Precondition Failed: expected {expected_etag}, got {bmc.current_etag}"
            raise RedfishPreconditionError(msg)

        if task_polls:
            polls_seen = 0
            completed = False
            for frame in task_polls:
                polls_seen += 1
                if polls_seen > max_task_polls:
                    msg = f"Task exceeded {max_task_polls} polls"
                    raise RedfishTaskFailedError(msg)
                if frame.task_state in {"Completed", "Finished"}:
                    if frame.task_status not in {"OK", "Warning"}:
                        msg = f"Task completed with bad status: {frame.task_status}"
                        raise RedfishTaskFailedError(msg)
                    completed = True
                    break
                if frame.task_state in {"Exception", "Killed", "Cancelled", "Suspended"}:
                    msg = f"Task aborted in state {frame.task_state}"
                    raise RedfishTaskFailedError(msg)
            if not completed:
                msg = "Task did not reach terminal Completed state"
                raise RedfishTaskFailedError(msg)

        bmc.boot_target = boot_target
        bmc.current_etag = f'W/"rev-{bmc._seq + 1}"'
        return bmc.current_etag
    finally:
        bmc.delete_session(token)
''',
        test_py=_LOADER_SNIPPET
        + """
import pytest


def test_successful_patch_and_202_task_polling_releases_session() -> None:
    bmc = kata.SimulatedBmcEndpoint(initial_etag='W/"rev-1"', max_slots=2)
    polls = (
        kata.TaskPollFrame(task_state="Running"),
        kata.TaskPollFrame(task_state="Completed", task_status="OK"),
    )
    new_etag = kata.patch_boot_override_resilient(
        bmc,
        expected_etag='W/"rev-1"',
        boot_target="UefiHttp",
        task_polls=polls,
    )
    assert new_etag != 'W/"rev-1"'
    assert new_etag != ""
    assert bmc.boot_target == "UefiHttp"
    assert len(bmc.active_sessions) == 0


def test_etag_412_and_task_exception_never_leak_bmc_session_slots() -> None:
    bmc = kata.SimulatedBmcEndpoint(initial_etag='W/"rev-1"', max_slots=2)

    def _concurrent_writer(ep: object) -> None:
        ep.current_etag = 'W/"rev-99"'  # type: ignore[attr-defined]

    for _ in range(5):
        with pytest.raises(kata.RedfishPreconditionError):
            kata.patch_boot_override_resilient(
                bmc,
                expected_etag='W/"rev-1"',
                boot_target="UefiHttp",
                on_before_patch=_concurrent_writer,
            )
        bmc.current_etag = 'W/"rev-1"'

    assert len(bmc.active_sessions) == 0

    with pytest.raises(kata.RedfishTaskFailedError):
        kata.patch_boot_override_resilient(
            bmc,
            expected_etag='W/"rev-1"',
            boot_target="UefiHttp",
            task_polls=(kata.TaskPollFrame(task_state="Exception", task_status="Critical"),),
        )
    assert len(bmc.active_sessions) == 0
""",
        notes_md=(
            "Vendor BMCs cap active Redfish sessions at 8 to 16 slots; wrapping every session "
            "lifecycle in a guaranteed `try ... finally` logout block prevents 503 slot lockouts "
            "across HTTP 412 ETag conflicts and HTTP 202 asynchronous task failures."
        ),
    ),
    # 3. bmc-ping-pong-credential-rotator
    "bmc-ping-pong-credential-rotator": PythonKataTemplate(
        stub_py='''"""Dual-Account Ping-Pong BMC Credential Rotator (TDD-Red Stub)."""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True, kw_only=True)
class RotationOutcome:
    """Result of a dual-account Admin_A / Admin_B rotation cycle."""

    committed: bool
    active_slot: str
    verified_login: bool


class DualSlotBmcVault:
    """Tracks BMC flash credentials and control-plane active pointer for Admin_A/Admin_B."""

    def __init__(self, initial_secret: str) -> None:
        self.bmc_flash_secrets: dict[str, str] = {
            "Admin_A": initial_secret,
            "Admin_B": initial_secret,
        }
        self.vault_active_slot = "Admin_A"
        self.vault_secrets: dict[str, str] = {
            "Admin_A": initial_secret,
            "Admin_B": initial_secret,
        }

    def can_login(self, slot: str, candidate_secret: str) -> bool:
        return self.bmc_flash_secrets.get(slot) == candidate_secret

    def rotate_once(
        self,
        candidate_secret: str,
        *,
        fail_verify_probe: bool = False,
        fail_vault_commit: bool = False,
    ) -> RotationOutcome:
        """Rotates standby slot, verifies login, and atomically flips active slot."""
        _ = (candidate_secret, fail_verify_probe, fail_vault_commit)
        return RotationOutcome(
            committed=False,
            active_slot=self.vault_active_slot,
            verified_login=False,
        )
''',
        reference_py='''"""Reference Solution: Dual-Account Ping-Pong BMC Credential Rotator."""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True, kw_only=True)
class RotationOutcome:
    """Result of a dual-account Admin_A / Admin_B rotation cycle."""

    committed: bool
    active_slot: str
    verified_login: bool


class DualSlotBmcVault:
    """Tracks BMC flash credentials and control-plane active pointer for Admin_A/Admin_B."""

    def __init__(self, initial_secret: str) -> None:
        self.bmc_flash_secrets: dict[str, str] = {
            "Admin_A": initial_secret,
            "Admin_B": initial_secret,
        }
        self.vault_active_slot = "Admin_A"
        self.vault_secrets: dict[str, str] = {
            "Admin_A": initial_secret,
            "Admin_B": initial_secret,
        }

    def can_login(self, slot: str, candidate_secret: str) -> bool:
        return self.bmc_flash_secrets.get(slot) == candidate_secret

    def rotate_once(
        self,
        candidate_secret: str,
        *,
        fail_verify_probe: bool = False,
        fail_vault_commit: bool = False,
    ) -> RotationOutcome:
        """Rotates standby slot, verifies login, and atomically flips active slot."""
        if not candidate_secret:
            msg = "candidate_secret must be non-empty"
            raise ValueError(msg)

        active = self.vault_active_slot
        active_secret = self.vault_secrets[active]
        if not self.can_login(active, active_secret):
            msg = f"Active slot {active} is out of sync with BMC flash"
            raise RuntimeError(msg)

        standby = "Admin_B" if active == "Admin_A" else "Admin_A"
        self.bmc_flash_secrets[standby] = candidate_secret

        if fail_verify_probe or not self.can_login(standby, candidate_secret):
            return RotationOutcome(
                committed=False,
                active_slot=active,
                verified_login=False,
            )

        if fail_vault_commit:
            return RotationOutcome(
                committed=False,
                active_slot=active,
                verified_login=True,
            )

        self.vault_secrets[standby] = candidate_secret
        self.vault_active_slot = standby
        return RotationOutcome(
            committed=True,
            active_slot=standby,
            verified_login=True,
        )
''',
        test_py=_LOADER_SNIPPET
        + """
def test_ping_pong_alternates_slots_and_survives_midflight_vault_drop() -> None:
    rotator = kata.DualSlotBmcVault(initial_secret="boot-seed-1")

    r1 = rotator.rotate_once("rot-secret-2")
    assert r1.committed is True
    assert r1.active_slot == "Admin_B"
    assert rotator.can_login("Admin_B", "rot-secret-2")

    # Mid-flight packet loss AFTER BMC flashes Admin_A, BEFORE vault commits!
    r2_failed = rotator.rotate_once("rot-secret-3-dropped", fail_vault_commit=True)
    assert r2_failed.committed is False
    assert r2_failed.active_slot == "Admin_B"
    # Zero lockout: Admin_B still authenticates cleanly with rot-secret-2!
    assert rotator.can_login(
        rotator.vault_active_slot,
        rotator.vault_secrets[rotator.vault_active_slot],
    )

    # Subsequent retry cleanly overwrites standby Admin_A and promotes it
    r3_recovered = rotator.rotate_once("rot-secret-4")
    assert r3_recovered.committed is True
    assert r3_recovered.active_slot == "Admin_A"
    assert rotator.can_login("Admin_A", "rot-secret-4")
""",
        notes_md=(
            "Never overwrite the currently active BMC account in-place: mutating only the standby "
            "account (`Admin_B` while authenticated as `Admin_A`) guarantees that mid-flight packet "
            "loss after SPI flash commit never bricks OOB access."
        ),
    ),
    # 4. dhcp-opt82-opt93-boot-resolver
    "dhcp-opt82-opt93-boot-resolver": PythonKataTemplate(
        stub_py='''"""Zero-Touch DHCP Option 82/18/37 & Option 93/77 Boot Resolver (TDD-Red Stub)."""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True, kw_only=True)
class BootDirective:
    """Resolved network boot payload returned to the ToR DHCP relay."""

    rack_id: str
    tray_slot: int
    boot_filename: str
    no_pxedhcp_opt176: int


def resolve_network_boot(
    topology_map: dict[tuple[str, str], tuple[str, int]],
    *,
    circuit_or_iface_id: str,
    remote_id: str,
    arch_code_opt93: int,
    user_class_opt77: str = "",
    boot_api_base: str = "http://boot.dc1.infra.internal/v1/boot.ipxe",
) -> BootDirective:
    """Resolves physical rack location and loop-free PXE/iPXE boot filename."""
    _ = (
        topology_map,
        circuit_or_iface_id,
        remote_id,
        arch_code_opt93,
        user_class_opt77,
        boot_api_base,
    )
    return BootDirective(
        rack_id="",
        tray_slot=0,
        boot_filename="undionly.kpxe",
        no_pxedhcp_opt176=0,
    )
''',
        reference_py='''"""Reference Solution: Zero-Touch DHCP Option 82/18/37 & Option 93/77 Boot Resolver."""

from dataclasses import dataclass


_ARCH_BOOTFILES: dict[int, str] = {
    0x0000: "undionly.kpxe",
    0x0007: "ipxe-x86_64.efi",
    0x0009: "ipxe-x86_64.efi",
    0x000B: "arm64-efi/ipxe.efi",
}


@dataclass(slots=True, frozen=True, kw_only=True)
class BootDirective:
    """Resolved network boot payload returned to the ToR DHCP relay."""

    rack_id: str
    tray_slot: int
    boot_filename: str
    no_pxedhcp_opt176: int


def resolve_network_boot(
    topology_map: dict[tuple[str, str], tuple[str, int]],
    *,
    circuit_or_iface_id: str,
    remote_id: str,
    arch_code_opt93: int,
    user_class_opt77: str = "",
    boot_api_base: str = "http://boot.dc1.infra.internal/v1/boot.ipxe",
) -> BootDirective:
    """Resolves physical rack location and loop-free PXE/iPXE boot filename."""
    port_key = (circuit_or_iface_id, remote_id)
    if port_key not in topology_map:
        msg = f"Unregistered ToR relay port: {port_key!r}"
        raise KeyError(msg)

    rack_id, tray_slot = topology_map[port_key]
    dynamic_uri = f"{boot_api_base}?rack={rack_id}&slot={tray_slot}"

    # Option 77 (user-class="iPXE") MUST precede Option 93 to break chainload loops!
    if user_class_opt77 == "iPXE" or arch_code_opt93 == 0x0010:
        return BootDirective(
            rack_id=rack_id,
            tray_slot=tray_slot,
            boot_filename=dynamic_uri,
            no_pxedhcp_opt176=1,
        )

    if arch_code_opt93 not in _ARCH_BOOTFILES:
        msg = f"Unsupported RFC 4578 Option 93 architecture code: {arch_code_opt93:#06x}"
        raise ValueError(msg)

    return BootDirective(
        rack_id=rack_id,
        tray_slot=tray_slot,
        boot_filename=_ARCH_BOOTFILES[arch_code_opt93],
        no_pxedhcp_opt176=1,
    )
''',
        test_py=_LOADER_SNIPPET
        + """
import pytest


def test_opt77_breaks_chainload_loop_and_opt93_matches_x86_and_arm64() -> None:
    topo = {
        ("Ethernet1/4", "tor-su12-leaf1"): ("rack-gb200-04", 4),
        ("Ethernet1/8", "tor-su12-leaf1"): ("rack-hgx-02", 8),
    }

    # Stage 1: ARM64 UEFI ROM requests TFTP ipxe binary via Option 93 = 0x000b
    stage1_arm = kata.resolve_network_boot(
        topo,
        circuit_or_iface_id="Ethernet1/4",
        remote_id="tor-su12-leaf1",
        arch_code_opt93=0x000B,
    )
    assert stage1_arm.rack_id == "rack-gb200-04"
    assert stage1_arm.tray_slot == 4
    assert stage1_arm.boot_filename == "arm64-efi/ipxe.efi"
    assert stage1_arm.no_pxedhcp_opt176 == 1

    # Stage 2: Loaded iPXE sends user_class="iPXE" alongside arch_code=0x000b -> HTTP URI!
    stage2_ipxe = kata.resolve_network_boot(
        topo,
        circuit_or_iface_id="Ethernet1/4",
        remote_id="tor-su12-leaf1",
        arch_code_opt93=0x000B,
        user_class_opt77="iPXE",
    )
    assert stage2_ipxe.boot_filename.startswith("http://boot.dc1.infra.internal/v1/boot.ipxe")
    assert "rack=rack-gb200-04" in stage2_ipxe.boot_filename

    # x86_64 UEFI ROM (0x0007)
    stage1_x86 = kata.resolve_network_boot(
        topo,
        circuit_or_iface_id="Ethernet1/8",
        remote_id="tor-su12-leaf1",
        arch_code_opt93=0x0007,
    )
    assert stage1_x86.boot_filename == "ipxe-x86_64.efi"

    with pytest.raises(KeyError):
        kata.resolve_network_boot(
            topo,
            circuit_or_iface_id="Ethernet99",
            remote_id="unknown-tor",
            arch_code_opt93=0x0007,
        )

    with pytest.raises(ValueError):
        kata.resolve_network_boot(
            topo,
            circuit_or_iface_id="Ethernet1/8",
            remote_id="tor-su12-leaf1",
            arch_code_opt93=0x9999,
        )
""",
        notes_md=(
            "Evaluating Option 77 (`user-class == 'iPXE'`) strictly before RFC 4578 Option 93 "
            "breaks infinite TFTP chainloading, while Option 82 / DHCPv6 Options 18+37 bind "
            "blind-mated trays to deterministic rack slots without manual MAC spreadsheets."
        ),
    ),
    # 5. nccl-busbw-dcgm-health-gate
    "nccl-busbw-dcgm-health-gate": PythonKataTemplate(
        stub_py='''"""NCCL BusBW & Soperator DCGM Node Health Gate (TDD-Red Stub)."""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True, kw_only=True)
class NodeTelemetry:
    """Day-0 / Day-N GPU & RDMA telemetry snapshot for a single GPU server."""

    collective: str
    algbw_gbps: float
    num_ranks: int
    fabric_line_rate_gbps: float
    out_of_bounds_count: int
    lnk_cap_speed_gts: int
    lnk_sta_speed_gts: int
    lnk_cap_width: int
    lnk_sta_width: int
    remapped_rows_failure: bool
    sram_uce_count: int
    xid_79_count_24h: int
    remapped_rows_pending: bool


@dataclass(slots=True, frozen=True, kw_only=True)
class HealthVerdict:
    """Computed NCCL busbw and Soperator drain/RMA classification."""

    busbw_gbps: float
    action: str
    drain_prefix: str


def compute_nccl_busbw(collective: str, algbw_gbps: float, num_ranks: int) -> float:
    """Computes NCCL bus bandwidth from algorithm bandwidth and rank count."""
    _ = (collective, algbw_gbps, num_ranks)
    return 0.0


def evaluate_node_health_gate(telemetry: NodeTelemetry) -> HealthVerdict:
    """Classifies node into HEALTHY, SUSPICIOUS_RESERVATION, or HARDWARE_RMA."""
    _ = telemetry
    return HealthVerdict(busbw_gbps=0.0, action="UNKNOWN", drain_prefix="")
''',
        reference_py='''"""Reference Solution: NCCL BusBW & Soperator DCGM Node Health Gate."""

from dataclasses import dataclass


_RDMA_ACCEPTANCE_FLOOR_RATIO = 0.92
_MAX_SRAM_UCE = 4
_RECURRING_XID79_THRESHOLD = 2


@dataclass(slots=True, frozen=True, kw_only=True)
class NodeTelemetry:
    """Day-0 / Day-N GPU & RDMA telemetry snapshot for a single GPU server."""

    collective: str
    algbw_gbps: float
    num_ranks: int
    fabric_line_rate_gbps: float
    out_of_bounds_count: int
    lnk_cap_speed_gts: int
    lnk_sta_speed_gts: int
    lnk_cap_width: int
    lnk_sta_width: int
    remapped_rows_failure: bool
    sram_uce_count: int
    xid_79_count_24h: int
    remapped_rows_pending: bool


@dataclass(slots=True, frozen=True, kw_only=True)
class HealthVerdict:
    """Computed NCCL busbw and Soperator drain/RMA classification."""

    busbw_gbps: float
    action: str
    drain_prefix: str


def compute_nccl_busbw(collective: str, algbw_gbps: float, num_ranks: int) -> float:
    """Computes NCCL bus bandwidth from algorithm bandwidth and rank count."""
    if num_ranks < 2 or algbw_gbps < 0.0:
        msg = "num_ranks must be >= 2 and algbw_gbps >= 0"
        raise ValueError(msg)

    key = collective.strip().lower()
    if key == "allreduce":
        factor = (2.0 * (num_ranks - 1)) / num_ranks
    elif key in {"allgather", "reducescatter", "alltoall"}:
        factor = (num_ranks - 1) / num_ranks
    else:
        msg = f"Unsupported collective {collective!r}"
        raise ValueError(msg)
    return algbw_gbps * factor


def evaluate_node_health_gate(telemetry: NodeTelemetry) -> HealthVerdict:
    """Classifies node into HEALTHY, SUSPICIOUS_RESERVATION, or HARDWARE_RMA."""
    busbw = compute_nccl_busbw(
        telemetry.collective,
        telemetry.algbw_gbps,
        telemetry.num_ranks,
    )

    if (
        telemetry.remapped_rows_failure
        or telemetry.sram_uce_count > _MAX_SRAM_UCE
        or telemetry.xid_79_count_24h >= _RECURRING_XID79_THRESHOLD
    ):
        return HealthVerdict(
            busbw_gbps=busbw,
            action="HARDWARE_RMA",
            drain_prefix="[hardware_problem]",
        )

    floor_gbps = telemetry.fabric_line_rate_gbps * _RDMA_ACCEPTANCE_FLOOR_RATIO
    pcie_degraded = (
        telemetry.lnk_sta_speed_gts < telemetry.lnk_cap_speed_gts
        or telemetry.lnk_sta_width < telemetry.lnk_cap_width
    )
    if (
        telemetry.out_of_bounds_count > 0
        or busbw < floor_gbps
        or pcie_degraded
        or telemetry.xid_79_count_24h == 1
        or telemetry.remapped_rows_pending
    ):
        return HealthVerdict(
            busbw_gbps=busbw,
            action="SUSPICIOUS_RESERVATION",
            drain_prefix="[node_problem]",
        )

    return HealthVerdict(
        busbw_gbps=busbw,
        action="HEALTHY",
        drain_prefix="",
    )
''',
        test_py=_LOADER_SNIPPET
        + """
import pytest


def test_busbw_math_and_800g_vs_400g_gate() -> None:
    # 8-GPU AllReduce factor = 1.75; 215 * 1.75 = 376.25 GB/s (>= 368 GB/s on 400G, < 736 GB/s on 800G!)
    bw = kata.compute_nccl_busbw("AllReduce", 215.0, 8)
    assert bw == pytest.approx(376.25)

    healthy_400g = kata.evaluate_node_health_gate(
        kata.NodeTelemetry(
            collective="AllReduce",
            algbw_gbps=215.0,
            num_ranks=8,
            fabric_line_rate_gbps=400.0,
            out_of_bounds_count=0,
            lnk_cap_speed_gts=32,
            lnk_sta_speed_gts=32,
            lnk_cap_width=16,
            lnk_sta_width=16,
            remapped_rows_failure=False,
            sram_uce_count=0,
            xid_79_count_24h=0,
            remapped_rows_pending=False,
        )
    )
    assert healthy_400g.action == "HEALTHY"

    # Same 376.25 GB/s MUST fail an 800G GB300 fabric check -> [node_problem] suspicious!
    degraded_800g = kata.evaluate_node_health_gate(
        kata.NodeTelemetry(
            collective="AllReduce",
            algbw_gbps=215.0,
            num_ranks=8,
            fabric_line_rate_gbps=800.0,
            out_of_bounds_count=0,
            lnk_cap_speed_gts=32,
            lnk_sta_speed_gts=32,
            lnk_cap_width=16,
            lnk_sta_width=16,
            remapped_rows_failure=False,
            sram_uce_count=0,
            xid_79_count_24h=0,
            remapped_rows_pending=False,
        )
    )
    assert degraded_800g.action == "SUSPICIOUS_RESERVATION"
    assert degraded_800g.drain_prefix == "[node_problem]"

    # SRAM UCE > 4 triggers immediate [hardware_problem] RMA
    rma = kata.evaluate_node_health_gate(
        kata.NodeTelemetry(
            collective="AllGather",
            algbw_gbps=850.0,
            num_ranks=8,
            fabric_line_rate_gbps=800.0,
            out_of_bounds_count=0,
            lnk_cap_speed_gts=32,
            lnk_sta_speed_gts=32,
            lnk_cap_width=16,
            lnk_sta_width=16,
            remapped_rows_failure=False,
            sram_uce_count=5,
            xid_79_count_24h=0,
            remapped_rows_pending=False,
        )
    )
    assert rma.action == "HARDWARE_RMA"
    assert rma.drain_prefix == "[hardware_problem]"
""",
        notes_md=(
            "Validating `ibstat` fabric speed (400G vs 800G) prior to applying the 92% NCCL "
            "`busbw` floor prevents degraded 800G ConnectX-8 nodes from sneaking past a 400G gate, "
            "while Soperator's `[node_problem]` -> `suspicious` -> `[hardware_problem]` pipeline "
            "isolates recoverable resets from terminal HBM/SRAM RMA faults."
        ),
    ),
    # 6. keyset-cursor-lsm-amplification
    "keyset-cursor-lsm-amplification": PythonKataTemplate(
        stub_py='''"""Stateless Keyset Pagination & LSM Compaction Calculator (TDD-Red Stub)."""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True, kw_only=True)
class FleetEventRow:
    """Immutable row ordered descending by ``(created_at_ms, event_id)``."""

    created_at_ms: int
    event_id: str
    server_id: str


@dataclass(slots=True, frozen=True, kw_only=True)
class LsmAmplificationReport:
    """Computed write/space amplification and background compaction trigger."""

    datashard_write_amp: float
    physical_disk_write_amp: float
    space_garbage_ratio: float
    schedule_background_compaction: bool


def paginate_keyset_desc(
    sorted_desc_rows: tuple[FleetEventRow, ...],
    *,
    limit: int,
    cursor: tuple[int, str] | None = None,
) -> tuple[tuple[FleetEventRow, ...], tuple[int, str] | None]:
    """Fetches next ``limit`` rows strictly older than ``cursor`` in O(log N + limit)."""
    _ = (sorted_desc_rows, limit, cursor)
    return (), None


def evaluate_lsm_amplification(
    *,
    logical_write_mbps: float,
    datashard_Compact_write_mbps: float,
    physical_nvme_write_mbps: float,
    live_bytes: int,
    garbage_tombstone_bytes: int,
    sstable_read_fanout: int,
) -> LsmAmplificationReport:
    """Computes DataShard/NVMe write amplification and cold-shard compaction urgency."""
    _ = (
        logical_write_mbps,
        datashard_Compact_write_mbps,
        physical_nvme_write_mbps,
        live_bytes,
        garbage_tombstone_bytes,
        sstable_read_fanout,
    )
    return LsmAmplificationReport(
        datashard_write_amp=0.0,
        physical_disk_write_amp=0.0,
        space_garbage_ratio=0.0,
        schedule_background_compaction=False,
    )
''',
        reference_py='''"""Reference Solution: Stateless Keyset Pagination & LSM Compaction Calculator."""

from dataclasses import dataclass


_GARBAGE_RATIO_COMPACT_TRIGGER = 0.20
_SSTABLE_FANOUT_COMPACT_TRIGGER = 15


@dataclass(slots=True, frozen=True, kw_only=True)
class FleetEventRow:
    """Immutable row ordered descending by ``(created_at_ms, event_id)``."""

    created_at_ms: int
    event_id: str
    server_id: str


@dataclass(slots=True, frozen=True, kw_only=True)
class LsmAmplificationReport:
    """Computed write/space amplification and background compaction trigger."""

    datashard_write_amp: float
    physical_disk_write_amp: float
    space_garbage_ratio: float
    schedule_background_compaction: bool


def paginate_keyset_desc(
    sorted_desc_rows: tuple[FleetEventRow, ...],
    *,
    limit: int,
    cursor: tuple[int, str] | None = None,
) -> tuple[tuple[FleetEventRow, ...], tuple[int, str] | None]:
    """Fetches next ``limit`` rows strictly older than ``cursor`` in O(log N + limit)."""
    if limit <= 0:
        msg = "limit must be >= 1"
        raise ValueError(msg)

    start_idx = 0
    if cursor is not None:
        lo = 0
        hi = len(sorted_desc_rows)
        while lo < hi:
            mid = (lo + hi) // 2
            row = sorted_desc_rows[mid]
            row_key = (row.created_at_ms, row.event_id)
            if row_key >= cursor:
                lo = mid + 1
            else:
                hi = mid
        start_idx = lo

    page = sorted_desc_rows[start_idx : start_idx + limit]
    if not page:
        return (), None
    tail = page[-1]
    return page, (tail.created_at_ms, tail.event_id)


def evaluate_lsm_amplification(
    *,
    logical_write_mbps: float,
    datashard_Compact_write_mbps: float,
    physical_nvme_write_mbps: float,
    live_bytes: int,
    garbage_tombstone_bytes: int,
    sstable_read_fanout: int,
) -> LsmAmplificationReport:
    """Computes DataShard/NVMe write amplification and cold-shard compaction urgency."""
    if logical_write_mbps <= 0.0 or live_bytes <= 0 or garbage_tombstone_bytes < 0:
        msg = "logical_write_mbps and live_bytes must be > 0; garbage_tombstone_bytes >= 0"
        raise ValueError(msg)

    ds_wa = datashard_Compact_write_mbps / logical_write_mbps
    phys_wa = physical_nvme_write_mbps / logical_write_mbps
    total_bytes = live_bytes + garbage_tombstone_bytes
    garbage_ratio = garbage_tombstone_bytes / total_bytes
    needs_bg = (
        garbage_ratio >= _GARBAGE_RATIO_COMPACT_TRIGGER
        or sstable_read_fanout >= _SSTABLE_FANOUT_COMPACT_TRIGGER
    )
    return LsmAmplificationReport(
        datashard_write_amp=ds_wa,
        physical_disk_write_amp=phys_wa,
        space_garbage_ratio=garbage_ratio,
        schedule_background_compaction=needs_bg,
    )
''',
        test_py=_LOADER_SNIPPET
        + """
import pytest


def test_keyset_pagination_ties_and_exhaustion() -> None:
    rows = (
        kata.FleetEventRow(created_at_ms=3000, event_id="ev-9", server_id="s1"),
        kata.FleetEventRow(created_at_ms=2000, event_id="ev-8", server_id="s2"),
        kata.FleetEventRow(created_at_ms=2000, event_id="ev-4", server_id="s3"),
        kata.FleetEventRow(created_at_ms=1000, event_id="ev-1", server_id="s4"),
    )
    p1, cur1 = kata.paginate_keyset_desc(rows, limit=2)
    assert [r.event_id for r in p1] == ["ev-9", "ev-8"]
    assert cur1 == (2000, "ev-8")

    p2, cur2 = kata.paginate_keyset_desc(rows, limit=2, cursor=cur1)
    assert [r.event_id for r in p2] == ["ev-4", "ev-1"]
    assert cur2 == (1000, "ev-1")

    p3, cur3 = kata.paginate_keyset_desc(rows, limit=2, cursor=cur2)
    assert p3 == ()
    assert cur3 is None


def test_ydb_lsm_amplification_and_cold_tombstone_compaction() -> None:
    # 3.5 GB/s logical -> 14 GB/s DataShard (4x WA) -> 90 GB/s NVMe (~25.71x WA)
    rep = kata.evaluate_lsm_amplification(
        logical_write_mbps=3500.0,
        datashard_Compact_write_mbps=14000.0,
        physical_nvme_write_mbps=90000.0,
        live_bytes=700_000_000,
        garbage_tombstone_bytes=300_000_000,
        sstable_read_fanout=18,
    )
    assert rep.datashard_write_amp == pytest.approx(4.0)
    assert rep.physical_disk_write_amp == pytest.approx(90000.0 / 3500.0)
    assert rep.space_garbage_ratio == pytest.approx(0.30)
    assert rep.schedule_background_compaction is True
""",
        notes_md=(
            "Stateless composite keyset pagination (`(created_at, id) < cursor`) runs safely over "
            "PgBouncer transaction pooling without pinning PostgreSQL `backend_xmin` VACUUM horizons, "
            "while SchemeShard-paced background compaction reclaims cold-shard tombstones without "
            "triggering 25x physical NVMe write-amplification storms."
        ),
    ),
}
