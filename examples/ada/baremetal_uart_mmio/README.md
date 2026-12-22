# Bare-Metal ARM64 PL011 Volatile MMIO & Simplex HSM Kata

Standalone bare-metal **ARMv8-A (`cortex-a72`, `aarch64-elf`)** formal verification and
hardware Memory-Mapped I/O (MMIO) kata written in **SPARK 2014 Gold** and **ISO Ada 2022**,
paired with `boot.S` EL2-to-EL1 startup assembly and QEMU `virt` semihosting.

## Key Architectural & License Invariants

- **5-Property SPARK Volatile MMIO (`src/pl011_registers.ads`, `src/uart0_mmio.ad{s,b}`)**:
  Models the ARM PrimeCell PL011 UART0 peripheral at `0x0900_0000` with bit-exact 32-bit
  record representation clauses (`Size => 32`, `Object_Size => 32`, `Low_Order_First`),
  Ada 2022 `Full_Access_Only`, bounded transmit polling (`Max_Tx_Poll_Spins`), and SPARK
  flow-verified `Async_Readers` / `Async_Writers` / `Effective_Writes` contracts.
- **Zero Tracked Copyleft RTS Files (`MIT` Repository Compliance)**:
  No FSF `GPL-3.0-or-later` GNAT runtime files (`system.ads`, `s-*.ad*`, `a-*.ad*`) are
  stored in git. `build_baremetal.py` synthesizes a minimal Zero-Footprint (ZFP)
  `aarch64-elf` runtime overlay strictly out-of-tree under `build/baremetal_uart_mmio/rts/`
  from the locally installed Alire GNAT toolchain at build time.

## Verification & Execution

```bash
python examples/ada/baremetal_uart_mmio/build_baremetal.py
```

This single command:

1. Proves `100%` of Silver/Gold VCs at `--mode=all --level=4` (`0` unproved VCs).
2. Synthesizes `build/baremetal_uart_mmio/rts/` and cross-compiles `libgnat.a` +
   `build/baremetal_uart_mmio/bin/baremetal_uart_mmio.elf` via Alire `gnat_aarch64_elf`.
3. Verifies the `ELF64` little-endian `EM_AARCH64` image header.
4. Boots the ELF image on headless `qemu-system-aarch64 -M virt -cpu cortex-a72` and
   verifies sequential PL011 UART0 output and clean semihosting exit (`0`).
