#!/usr/bin/env python3
"""Out-of-tree bare-metal ARM64 PL011 MMIO proof, RTS overlay builder, and QEMU runner.

Preserves strict MIT repository licensing by keeping zero FSF GPLv3 GNAT runtime
files tracked in git. At build time, this script:
1. Runs GNATprove Level 4 Gold formal verification on ``baremetal_uart_mmio.gpr``.
2. Populates an out-of-tree Zero-Footprint (ZFP) ``aarch64-elf`` runtime overlay
   under ``build/baremetal_uart_mmio/rts/`` from the locally installed Alire GNAT
   toolchain's ``adainclude`` directory.
3. Cross-compiles the RTS static archive and links ``baremetal_uart_mmio.elf`` via
   Alire ``gnat_aarch64_elf >= 16.1.0``.
4. Verifies ELF64 ``EM_AARCH64`` binary headers and optionally executes a headless
   ``qemu-system-aarch64`` Cortex-A72 smoke test over PL011 UART0.
"""

import argparse
import os
import re
import shutil
import struct
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import sys
from pathlib import Path


EXAMPLE_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXAMPLE_DIR.parents[2]

ELF_MAGIC = b"\x7fELF"
ELF_MIN_HEADER_BYTES = 20
ELFCLASS64 = 2
ELFDATA2LSB = 1
EM_AARCH64 = 183

EXPECTED_UART_TOKENS: tuple[str, ...] = (
    "[SPARK_MMIO] Booting bare-metal ARM64 PL011 safety kata",
    "SIMPLEX_HSM: NOMINAL OK",
    "SIMPLEX_HSM: DWELL RECOVERY OK",
    "SIMPLEX_HSM: FAULT_ESTOP LATCHED",
)

QEMU_MACHINE_ARGS: tuple[str, ...] = (
    "-M",
    "virt",
    "-cpu",
    "cortex-a72",
    "-nographic",
    "-nic",
    "none",
    "-m",
    "128M",
    "-icount",
    "shift=auto",
    "-semihosting",
    "-semihosting-config",
    "enable=on,target=native",
)

COPIED_GNAT_ADAINCLUDE_UNITS: tuple[str, ...] = (
    "a-assert.adb",
    "a-assert.ads",
    "a-unccon.ads",
    "a-uncdea.ads",
    "ada.ads",
    "g-souinf.ads",
    "gnat.ads",
    "interfac.ads",
    "s-assert.ads",
    "s-atacco.adb",
    "s-atacco.ads",
    "s-fatflt.ads",
    "s-fatgen.adb",
    "s-fatgen.ads",
    "s-fatlfl.ads",
    "s-fatllf.ads",
    "s-maccod.ads",
    "s-stoele.adb",
    "s-stoele.ads",
    "s-unstyp.ads",
)

ZFP_RESTRICTIONS_HEADER = """\
pragma Restrictions (No_Exception_Propagation);
pragma Restrictions (No_Exception_Registration);
pragma Restrictions (No_Implicit_Dynamic_Code);
pragma Restrictions (No_Finalization);
pragma Restrictions (No_Tasking);

"""

CLEANROOM_S_ASSERT_ADB = """\
package body System.Assertions is
   procedure Raise_Assert_Failure (Msg : String) is
   begin
      raise Assert_Failure with Msg;
   end Raise_Assert_Failure;
end System.Assertions;
"""

CLEANROOM_S_PARAME_ADS = """\
package System.Parameters is
   pragma Pure;
   type Size_Type is range
     -(2 ** (Integer'(Standard'Address_Size) - 1)) ..
     +(2 ** (Integer'(Standard'Address_Size) - 1)) - 1;
   Unspecified_Size : constant Size_Type := Size_Type'First;
   Runtime_Default_Sec_Stack_Size : constant Size_Type := 0;
   Stack_Grows_Down : constant Boolean := True;
   long_bits : constant := Long_Integer'Size;
   ptr_bits  : constant := Standard'Address_Size;
   subtype C_Address is System.Address;
   C_Malloc_Linkname : constant String := "__gnat_malloc";
end System.Parameters;
"""

CLEANROOM_A_EXCEPT_ADS = """\
with System;

package Ada.Exceptions is
   pragma Preelaborate;
   type Exception_Id is private;
   pragma Preelaborable_Initialization (Exception_Id);
   Null_Id : constant Exception_Id;
   procedure Raise_Exception (E : Exception_Id; Message : String := "");
   pragma No_Return (Raise_Exception);
private
   type Exception_Id is access all System.Address;
   Null_Id : constant Exception_Id := null;
   pragma Inline_Always (Raise_Exception);
end Ada.Exceptions;
"""

CLEANROOM_A_EXCEPT_ADB = """\
package body Ada.Exceptions is
   procedure Last_Chance_Handler (Msg : System.Address; Line : Integer);
   pragma Import (C, Last_Chance_Handler, "__gnat_last_chance_handler");
   pragma No_Return (Last_Chance_Handler);

   Empty_Msg : aliased constant String (1 .. 1) := (1 => Character'Val (0));

   procedure Forward_Truncated (Message : String);
   pragma No_Return (Forward_Truncated);

   procedure Forward_Truncated (Message : String) is
      Buf : String (1 .. 80) := (others => Character'Val (0));
      Len : constant Natural := Natural'Min (Message'Length, 79);
   begin
      if Len > 0 then
         Buf (1 .. Len) := Message (Message'First .. Message'First + Len - 1);
      end if;
      Last_Chance_Handler (Buf'Address, 0);
   end Forward_Truncated;

   procedure Raise_Exception (E : Exception_Id; Message : String := "") is
      pragma Unreferenced (E);
   begin
      if Message'Length = 0 then
         Last_Chance_Handler (Empty_Msg'Address, 0);
      else
         Forward_Truncated (Message);
      end if;
   end Raise_Exception;
end Ada.Exceptions;
"""

RTS_GPR_TEXT = """\
project RTS is
   for Target use "aarch64-elf";
   for Runtime ("Ada") use Project'Project_Dir & "..";
   for Languages use ("Ada");
   for Library_Name use "gnat";
   for Source_Dirs use ("adainclude");
   for Object_Dir use "obj";
   for Library_Dir use "adalib";
   for Library_Kind use "static";
   for Library_Auto_Init use "False";

   package Compiler is
      for Default_Switches ("Ada") use
        ("-gnatg",
         "-gnaty-M",
         "-nostdinc",
         "-nostdlib",
         "-fno-unwind-tables",
         "-O2",
         "-ffunction-sections",
         "-fdata-sections",
         "-march=armv8-a",
         "-mcpu=cortex-a72",
         "-mlittle-endian",
         "-mstrict-align");
   end Compiler;
end RTS;
"""

CROSS_ALIRE_TOML = """\
name = "baremetal_uart_cross_env"
description = "Out-of-tree Alire cross-toolchain helper for ARM64 PL011 MMIO kata"
version = "0.1.0-dev"
authors = ["lc_dsa_practice"]
maintainers = ["Jamie LaPointe <jamielapointe@users.noreply.github.com>"]
maintainers-logins = ["jamielapointe"]
licenses = "MIT"

[[depends-on]]
gnat_aarch64_elf = ">=16.1.0"
"""


def _build_env() -> dict[str, str]:
    """Build an environment dictionary with Alire and Homebrew prefixes on PATH.

    Returns:
        Environment dictionary ready for subprocess invocation.
    """
    env = dict(os.environ)
    extra_dirs = [
        str(Path.home() / ".local" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
    ]
    parts = env.get("PATH", "").split(os.pathsep) if env.get("PATH") else []
    for candidate in extra_dirs:
        if candidate not in parts and Path(candidate).is_dir():
            parts.append(candidate)
    env["PATH"] = os.pathsep.join(parts)
    return env


def _run_checked(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    step_label: str,
) -> subprocess.CompletedProcess[str]:
    """Execute ``cmd`` and raise ``RuntimeError`` with diagnostics on non-zero exit.

    Args:
        cmd: Static command and argument list to execute.
        cwd: Working directory for command execution.
        env: Subprocess environment mapping.
        step_label: Human-readable label for failure diagnostics.

    Returns:
        Completed subprocess result with captured stdout and stderr.

    Raises:
        RuntimeError: If the subprocess exits with a non-zero status code.
    """
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        combined = "\n".join(
            part.strip() for part in (proc.stdout, proc.stderr) if part.strip()
        )
        msg = f"{step_label} failed (exit {proc.returncode}):\n{combined}"
        raise RuntimeError(msg)
    return proc


def locate_native_adainclude(repo_root: Path, env: dict[str, str]) -> Path:
    """Locate the installed Alire GNAT ``adainclude`` directory via ``gnatls -v``.

    Args:
        repo_root: Root directory containing the workspace ``alire.toml``.
        env: Subprocess environment mapping.

    Returns:
        Resolved path to the installed GNAT ``adainclude`` directory.

    Raises:
        RuntimeError: If ``gnatls -v`` fails or no ``adainclude`` path is found.
    """
    proc = _run_checked(
        ["alr", "--non-interactive", "exec", "--", "gnatls", "-v"],
        cwd=repo_root,
        env=env,
        step_label="Locate GNAT adainclude via gnatls",
    )
    for line in proc.stdout.splitlines():
        stripped = line.strip()
        if stripped.endswith("adainclude") and Path(stripped).is_dir():
            return Path(stripped).resolve()
    msg = f"Unable to parse adainclude path from gnatls output:\n{proc.stdout}"
    raise RuntimeError(msg)


def _adapt_system_ads_for_zfp(native_system_ads: str) -> str:
    """Transform native 64-bit ``system.ads`` into a bare-metal ARM64 ZFP profile.

    Args:
        native_system_ads: Source text of installed ``adainclude/system.ads``.

    Returns:
        Adapted ``system.ads`` text configured for bare-metal ARM64 ZFP.

    Raises:
        RuntimeError: If ``package System is`` cannot be located in ``native_system_ads``.
    """
    pkg_match = re.search(r"^package\s+System\s+is\b", native_system_ads, re.MULTILINE)
    if pkg_match is None:
        msg = "Malformed system.ads: missing 'package System is' declaration."
        raise RuntimeError(msg)

    adapted = (
        native_system_ads[: pkg_match.start()]
        + ZFP_RESTRICTIONS_HEADER
        + native_system_ads[pkg_match.start() :]
    )

    boolean_overrides: dict[str, str] = {
        "Command_Line_Args": "False",
        "Configurable_Run_Time": "True",
        "Exit_Status_Supported": "False",
        "Preallocated_Stacks": "False",
        "Stack_Check_Default": "False",
        "Stack_Check_Probes": "False",
        "Stack_Check_Limits": "False",
        "Suppress_Standard_Library": "True",
        "ZCX_By_Default": "False",
    }
    for param_name, target_bool in boolean_overrides.items():
        adapted = re.sub(
            rf"^(\s*{param_name}\s*:\s*constant\s+Boolean\s*:=\s*)(?:True|False)(\s*;)",
            rf"\g<1>{target_bool}\g<2>",
            adapted,
            flags=re.MULTILINE,
        )

    return re.sub(
        r"^(\s*Default_Bit_Order\s*:\s*constant\s+Bit_Order\s*:=\s*).*?;",
        r"\g<1>Low_Order_First;",
        adapted,
        flags=re.MULTILINE | re.DOTALL,
    )


def synthesize_out_of_tree_rts(rts_dir: Path, adainclude_dir: Path) -> Path:
    """Synthesize ``build/baremetal_uart_mmio/rts/`` from installed Alire GNAT.

    Args:
        rts_dir: Target out-of-tree runtime directory under ``build/``.
        adainclude_dir: Installed Alire GNAT ``adainclude`` directory.

    Returns:
        Path to the generated ``rts.gpr`` project file.

    Raises:
        FileNotFoundError: If a required leaf GNAT runtime file is absent.
    """
    rts_lib_dir = rts_dir / "lib"
    if rts_dir.exists():
        shutil.rmtree(rts_dir)
    dst_inc = rts_lib_dir / "adainclude"
    dst_adalib = rts_lib_dir / "adalib"
    dst_inc.mkdir(parents=True, exist_ok=True)
    dst_adalib.mkdir(parents=True, exist_ok=True)

    (rts_dir / "ada_source_path").write_text("lib/adainclude\n", encoding="utf-8")
    (rts_dir / "ada_object_path").write_text("lib/adalib\n", encoding="utf-8")
    (rts_lib_dir / "rts.gpr").write_text(RTS_GPR_TEXT, encoding="utf-8")

    for unit_name in COPIED_GNAT_ADAINCLUDE_UNITS:
        src_file = adainclude_dir / unit_name
        if not src_file.is_file():
            msg = f"Missing expected GNAT runtime unit in adainclude: {src_file}"
            raise FileNotFoundError(msg)
        shutil.copyfile(src_file, dst_inc / unit_name)

    native_sys_text = (adainclude_dir / "system.ads").read_text(encoding="utf-8")
    (dst_inc / "system.ads").write_text(
        _adapt_system_ads_for_zfp(native_sys_text),
        encoding="utf-8",
    )
    (dst_inc / "s-assert.adb").write_text(CLEANROOM_S_ASSERT_ADB, encoding="utf-8")
    (dst_inc / "s-parame.ads").write_text(CLEANROOM_S_PARAME_ADS, encoding="utf-8")
    (dst_inc / "a-except.ads").write_text(CLEANROOM_A_EXCEPT_ADS, encoding="utf-8")
    (dst_inc / "a-except.adb").write_text(CLEANROOM_A_EXCEPT_ADB, encoding="utf-8")
    return rts_lib_dir / "rts.gpr"


def verify_spark_proofs(
    repo_root: Path,
    build_dir: Path,
    env: dict[str, str],
) -> None:
    """Run Level 4 Gold ``gnatprove`` on ``baremetal_uart_mmio.gpr``.

    Args:
        repo_root: Repository root containing ``alire.toml``.
        build_dir: Out-of-tree build directory for proof artifacts.
        env: Subprocess environment mapping.

    Raises:
        RuntimeError: If ``gnatprove`` fails or any VC remains unproved.
    """
    gpr_path = EXAMPLE_DIR / "baremetal_uart_mmio.gpr"
    _run_checked(
        [
            "alr",
            "--non-interactive",
            "exec",
            "--",
            "gnatprove",
            "-P",
            str(gpr_path),
            "-XBAREMETAL_ADA_TARGET=",
            f"-XBAREMETAL_BUILD_DIR={build_dir}",
            "--mode=all",
            "--level=4",
            "--prover=cvc5,z3,altergo",
            "--checks-as-errors=on",
            "--proof-warnings=on",
            "--warnings=error",
            "--report=all",
            "-j0",
        ],
        cwd=repo_root,
        env=env,
        step_label="GNATprove Level 4 bare-metal MMIO proof",
    )
    gp_out = build_dir / "prove_obj" / "gnatprove" / "gnatprove.out"
    if not gp_out.is_file():
        msg = f"Expected GNATprove summary missing: {gp_out}"
        raise RuntimeError(msg)
    summary_text = gp_out.read_text(encoding="utf-8")
    for line in summary_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("Total"):
            cols = stripped.split()
            if cols and cols[-1] == ".":
                sys.stdout.write(
                    f"[OK] Bare-metal MMIO Gold proof verified: {stripped}\n"
                )
                return
            msg = f"Unproved VCs detected in bare-metal MMIO kata: {stripped}"
            raise RuntimeError(msg)
    msg = f"Could not find 'Total' row in {gp_out}"
    raise RuntimeError(msg)


def verify_elf64_aarch64(elf_path: Path) -> None:
    """Verify ``elf_path`` is a valid 64-bit little-endian ``EM_AARCH64`` ELF binary.

    Args:
        elf_path: Path to the compiled bare-metal ELF executable.

    Raises:
        RuntimeError: If the ELF magic, 64-bit class, endianness, or machine ID mismatches.
    """
    header = elf_path.read_bytes()[:ELF_MIN_HEADER_BYTES]
    if len(header) < ELF_MIN_HEADER_BYTES or header[:4] != ELF_MAGIC:
        msg = f"Invalid ELF magic header in {elf_path}"
        raise RuntimeError(msg)
    ei_class = header[4]
    ei_data = header[5]
    (_e_type, e_machine) = struct.unpack("<HH", header[16:ELF_MIN_HEADER_BYTES])
    if ei_class != ELFCLASS64 or ei_data != ELFDATA2LSB or e_machine != EM_AARCH64:
        msg = (
            f"Unexpected ELF architecture in {elf_path}: "
            f"class={ei_class}, data={ei_data}, e_machine={e_machine}"
        )
        raise RuntimeError(msg)
    sys.stdout.write(
        f"[OK] Verified ELF64 little-endian EM_AARCH64 image: {elf_path} "
        f"({elf_path.stat().st_size} bytes)\n"
    )


def find_qemu_aarch64(env: dict[str, str]) -> str | None:
    """Locate ``qemu-system-aarch64`` if installed on the host.

    Args:
        env: Subprocess environment mapping containing ``PATH``.

    Returns:
        Absolute path to ``qemu-system-aarch64``, or ``None`` if absent.
    """
    resolved = shutil.which("qemu-system-aarch64", path=env.get("PATH"))
    if resolved:
        return resolved
    for fallback in (
        "/opt/homebrew/bin/qemu-system-aarch64",
        "/usr/local/bin/qemu-system-aarch64",
        "/usr/bin/qemu-system-aarch64",
    ):
        if Path(fallback).is_file() and os.access(fallback, os.X_OK):
            return fallback
    return None


def run_qemu_smoke(elf_path: Path, qemu_bin: str, timeout_sec: float = 20.0) -> None:
    """Boot ``elf_path`` under headless QEMU ARM64 ``virt`` and verify UART0 tokens.

    Args:
        elf_path: Path to the bare-metal ARM64 ELF executable.
        qemu_bin: Path to ``qemu-system-aarch64``.
        timeout_sec: Maximum emulation wall-clock timeout in seconds.

    Raises:
        RuntimeError: If QEMU exits non-zero or misses expected UART0 telemetry tokens.
    """
    cmd = [qemu_bin, *QEMU_MACHINE_ARGS, "-kernel", str(elf_path)]
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    if proc.returncode != 0:
        msg = (
            f"QEMU exited with status {proc.returncode}:\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
        raise RuntimeError(msg)

    cursor = 0
    for token in EXPECTED_UART_TOKENS:
        pos = proc.stdout.find(token, cursor)
        if pos == -1:
            msg = (
                f"Missing expected PL011 UART0 token {token!r} in QEMU output:\n"
                f"{proc.stdout}"
            )
            raise RuntimeError(msg)
        cursor = pos + len(token)

    sys.stdout.write(
        f"[OK] QEMU Cortex-A72 bare-metal PL011 UART0 smoke test passed "
        f"({len(EXPECTED_UART_TOKENS)}/{len(EXPECTED_UART_TOKENS)} tokens, exit 0).\n"
    )


def build_and_verify(
    *,
    build_dir: Path,
    skip_proof: bool = False,
    allow_skip_qemu: bool = False,
    require_qemu: bool = False,
) -> Path:
    """Execute out-of-tree proof, RTS synthesis, ARM64 cross-build, and QEMU smoke test.

    Args:
        build_dir: Out-of-tree build directory (typically ``build/baremetal_uart_mmio``).
        skip_proof: Skip ``gnatprove`` step when ``True``.
        allow_skip_qemu: Succeed without emulation if ``qemu-system-aarch64`` is absent.
        require_qemu: Fail if ``qemu-system-aarch64`` is absent even when ``allow_skip_qemu``.

    Returns:
        Resolved path to the built ``baremetal_uart_mmio.elf`` binary.

    Raises:
        FileNotFoundError: If required GNAT runtime inputs or output ELF binary are missing.
        RuntimeError: If proof, cross-compilation, ELF verification, or QEMU emulation fails.
    """
    env = _build_env()
    resolved_build = build_dir.resolve()
    rts_dir = resolved_build / "rts"
    cross_ws = resolved_build / "alire" / "cross_ws"
    cross_ws.mkdir(parents=True, exist_ok=True)

    _run_checked(
        ["alr", "--non-interactive", "build", "--stop-after=post-fetch"],
        cwd=REPO_ROOT,
        env=env,
        step_label="Ensure root Alire toolchain and crate dependencies",
    )

    if not skip_proof:
        verify_spark_proofs(REPO_ROOT, resolved_build, env)

    adainclude_dir = locate_native_adainclude(REPO_ROOT, env)
    rts_gpr = synthesize_out_of_tree_rts(rts_dir, adainclude_dir)
    sys.stdout.write(f"[OK] Synthesized out-of-tree ARM64 ZFP RTS in {rts_dir}\n")

    (cross_ws / "alire.toml").write_text(CROSS_ALIRE_TOML, encoding="utf-8")

    _run_checked(
        ["alr", "--non-interactive", "build", "--stop-after=post-fetch"],
        cwd=cross_ws,
        env=env,
        step_label="Fetch Alire gnat_aarch64_elf cross toolchain",
    )

    _run_checked(
        [
            "alr",
            "--non-interactive",
            "exec",
            "--",
            "gprbuild",
            "-p",
            "--target=aarch64-elf",
            "-P",
            str(rts_gpr),
        ],
        cwd=cross_ws,
        env=env,
        step_label="Build out-of-tree ARM64 ZFP libgnat.a",
    )

    app_gpr = EXAMPLE_DIR / "baremetal_uart_mmio.gpr"
    _run_checked(
        [
            "alr",
            "--non-interactive",
            "exec",
            "--",
            "gprbuild",
            "-p",
            "--target=aarch64-elf",
            "-P",
            str(app_gpr),
            "-XBAREMETAL_ADA_TARGET=aarch64-elf",
            f"-XBAREMETAL_BUILD_DIR={resolved_build}",
            f"-XBAREMETAL_RTS_DIR={rts_dir}",
        ],
        cwd=cross_ws,
        env=env,
        step_label="Cross-compile baremetal_uart_mmio.elf",
    )

    elf_path = resolved_build / "bin" / "baremetal_uart_mmio.elf"
    if not elf_path.is_file():
        msg = f"Expected bare-metal ELF image missing: {elf_path}"
        raise FileNotFoundError(msg)

    verify_elf64_aarch64(elf_path)

    qemu_bin = find_qemu_aarch64(env)
    if qemu_bin is not None:
        run_qemu_smoke(elf_path, qemu_bin)
    elif require_qemu or not allow_skip_qemu:
        msg = (
            "qemu-system-aarch64 not found on PATH; install QEMU or pass "
            "--allow-skip-qemu when only verifying proof and ELF cross-compilation."
        )
        raise RuntimeError(msg)
    else:
        sys.stdout.write(
            "[WARN] qemu-system-aarch64 not installed; skipped live emulation "
            "(proof + ELF64 EM_AARCH64 cross-compilation succeeded).\n"
        )

    return elf_path


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for out-of-tree bare-metal ARM64 PL011 MMIO verification.

    Args:
        argv: Optional CLI argument vector.

    Returns:
        Process exit status code (``0`` on success, ``1`` on failure).
    """
    parser = argparse.ArgumentParser(
        description=(
            "Prove, synthesize out-of-tree ZFP RTS, cross-compile bare-metal ARM64 "
            "PL011 UART MMIO kata, and run headless QEMU smoke verification."
        ),
    )
    parser.add_argument(
        "--build-dir",
        type=Path,
        default=REPO_ROOT / "build" / "baremetal_uart_mmio",
        help="Out-of-tree build directory (default: build/baremetal_uart_mmio)",
    )
    parser.add_argument(
        "--skip-proof",
        action="store_true",
        help="Skip GNATprove Level 4 step when proofs were already checked",
    )
    parser.add_argument(
        "--allow-skip-qemu",
        action="store_true",
        help="Allow skipping QEMU execution only when qemu-system-aarch64 is absent",
    )
    parser.add_argument(
        "--require-qemu",
        action="store_true",
        help="Require qemu-system-aarch64 execution even if --allow-skip-qemu is set",
    )
    args = parser.parse_args(argv)

    try:
        build_and_verify(
            build_dir=args.build_dir,
            skip_proof=args.skip_proof,
            allow_skip_qemu=args.allow_skip_qemu,
            require_qemu=args.require_qemu,
        )
    except (FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as err:
        sys.stderr.write(f"[ERROR] {err}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
