# Zero-Copy SPARK Ada 2022 <-> ISO C23 ABI Layout & 2-Layer Ingress Guide

Binary-interface layout parity, Zero-Trust `Potentially_Invalid` ingress, and C23 leaf import rules under **GNAT FSF 16
(`SPARK 25 + SPARK 26`)** and port-80 ACAA **ISO Ada 2022 + 2025 Amd. 1**
([SPARK RM 14.20 Annex B](https://docs.adacore.com/spark2014-docs/html/lrm/the-standard-library.html#interface-to-other-languages-annex-b),
[SPARK UG 5.5.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid),
[SPARK UG 7.4.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_subprogram_contracts.html#writing-contracts-on-imported-subprograms),
[ACAA LRM B.3](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-B-3.html) — plain `http://` port 80 only, never
`https://`).

For Stand-Alone SPARK static libraries, CMake 4.5+ integration, and `-fno-exceptions` C++23 `std::expected` wrappers,
see [cpp23_sal_cmake_and_sanitizers.md](./cpp23_sal_cmake_and_sanitizers.md).

---

## 1. `Interfaces.C` Scalar, Fixed-Width Enum & Zero-Copy Record Parity

### 1.1 Canonical Scalar & Fixed-Width Type Mapping

| SPARK Ada 2022 Type | ISO C23 (`-std=c23`) | ISO C++23 (`-std=c++23`) | ABI Width & Portability Notes |
| :--- | :--- | :--- | :--- |
| `Interfaces.Unsigned_8` | `uint8_t` | `uint8_t` | Exact 8-bit unsigned byte |
| `Interfaces.Unsigned_32` | `uint32_t` | `uint32_t` | Exact 32-bit unsigned (prefer over `unsigned_long`!) |
| `Interfaces.Unsigned_64` | `uint64_t` | `uint64_t` | Exact 64-bit unsigned nanosecond timestamps & masks |
| `Interfaces.Integer_32` | `int32_t` | `int32_t` | Exact 32-bit signed two's-complement integer |
| `Interfaces.C.int` | `int` | `int` | 32-bit C `int` on LP64/LLP64 |
| `Interfaces.C.size_t` | `size_t` | `size_t` | Pointer-sized unsigned count (`0UZ` in C++23) |
| `Interfaces.C.C_float` | `float` | `float` | IEEE-754 `binary32` (validate `'Valid` before constrained subtype!) |
| `Interfaces.C.double` / `IEEE_Float_64` | `double` | `double` | IEEE-754 `binary64` (`-ffp-contract=off` for CBF parity) |
| `Interfaces.C.C_bool` | `bool` | `bool` | 1-byte C23/C++23 boolean (`0` or `1`; never raw Ada `Boolean` in C structs!) |

### 1.2 Fixed-Width Enum Parity (Ada `Size => 32` <-> C23 `enum ... : int32_t`)

```ada
type Gate_Status is
  (Gate_Ok, Gate_Err_Null_Ptr, Gate_Err_Not_Active,
   Gate_Err_Stale_Heartbeat, Gate_Err_Non_Finite_Input, Gate_Err_Limit_Exceeded)
   with Convention => C, Size => 32;

for Gate_Status use
  (Gate_Ok                   => 0,
   Gate_Err_Null_Ptr         => 1,
   Gate_Err_Not_Active       => 2,
   Gate_Err_Stale_Heartbeat  => 3,
   Gate_Err_Non_Finite_Input => 4,
   Gate_Err_Limit_Exceeded   => 5);
```

```c
enum gate_status : int32_t {
  GATE_OK = 0,
  GATE_ERR_NULL_PTR = 1,
  GATE_ERR_NOT_ACTIVE = 2,
  GATE_ERR_STALE_HEARTBEAT = 3,
  GATE_ERR_NON_FINITE_INPUT = 4,
  GATE_ERR_LIMIT_EXCEEDED = 5,
};
static_assert(sizeof(enum gate_status) == 4U, "ABI requires 32-bit gate_status");
```

### 1.3 Zero-Copy Array & Record Layout Parity (`Convention => C` + `-gnatR2jms` + `static_assert`)

1. **Constrained 0-Based Arrays**: `type Raw_Float_Array is array (0 .. 5) of C_float with Convention => C, Size => 192, Component_Size => 32;` omits
   fat-pointer descriptors and matches C `float[6]`.
2. **Explicit Padding & Record Representation Clauses**: Include explicit `Reserved_Pad` fields, `Size`, `Alignment`,
   and `at Byte range Lo .. Hi` clauses (audited by GNAT `-gnatR2jms` JSON layout output and C23 `static_assert(sizeof/alignof/offsetof)`):

```ada
type Raw_Joint_Cmd is record
   Timestamp_Ns      : Unsigned_64;
   Desired_Torque_Nm : Raw_Float_Array;
   Sequence_Id       : Unsigned_32;
   Reserved_Pad      : Unsigned_32;
end record
   with Convention => C, Size => 40 * 8, Alignment => 8;

for Raw_Joint_Cmd use record
   Timestamp_Ns      at 0  range 0 .. 63;
   Desired_Torque_Nm at 8  range 0 .. 191;
   Sequence_Id       at 32 range 0 .. 31;
   Reserved_Pad      at 36 range 0 .. 31;
end record;
```

```c
struct fsi_joint_cmd {
  uint64_t timestamp_ns;
  float desired_torque_nm[6];
  uint32_t sequence_id;
  uint32_t reserved_pad;
};
static_assert(sizeof(struct fsi_joint_cmd) == 40U, "ABI size mismatch");
static_assert(alignof(struct fsi_joint_cmd) == 8U, "ABI align mismatch");
static_assert(offsetof(struct fsi_joint_cmd, sequence_id) == 32U, "offset mismatch");
```

---

## 2. Exporting SPARK Gates to C23: The 2-Layer Zero-Trust Ingress Pattern

Across an `Export => True, Convention => C` boundary, a buggy C23 caller or corrupted shared-memory buffer can pass
IEEE-754 `NaN`, `±Inf`, out-of-range floats, corrupt enum integers, or `nullptr`. Without `Potentially_Invalid`,
`gnatprove` assumes incoming bits already satisfy Ada subtype constraints—making `'Valid` checks vacuous in proof while
risking unhandled runtime `Constraint_Error` across C stack frames!

Separate **Layer 2 (Pure Gold SPARK Core)** from **Layer 1 (Zero-Trust C ABI Ingress Wrapper)**:

```ada
--  LAYER 2: Pure Gold SPARK Core (called strictly with validated constrained types)
procedure Intercept_Core
  (Env      : in out Safety_Envelope;
   Cmd      :        Joint_Cmd;
   Now_Ns   :        Unsigned_64;
   Safe_Out :    out Safe_Torque_Array;
   Status   :    out Gate_Status)
   with Global => null, Always_Terminates;

--  LAYER 1: Exported Zero-Trust C ABI Ingress Wrapper
procedure C_Intercept_Joint_Cmd
  (Env      : in out Safety_Envelope;
   Raw_Cmd  :        Raw_Joint_Cmd;
   Now_Ns   :        Unsigned_64;
   Safe_Out :    out Safe_Torque_Array;
   Status   :    out Gate_Status)
   with Export              => True,
        Convention          => C,
        External_Name       => "fsi_spark_intercept_joint_cmd",
        --  SAFETY: Zero-Trust C23 FFI ingress; Env and Raw_Cmd reside in caller memory
        --  and are validated via 'Valid_Scalars before constrained subtype conversion.
        Potentially_Invalid => (Env, Raw_Cmd),
        Global              => null,
        Always_Terminates;
```

Inside `C_Intercept_Joint_Cmd`:

1. Initialize `Safe_Out := [others => 0.0];` immediately.
2. Check `if not Env'Valid_Scalars then` and `if not Raw_Cmd'Valid_Scalars then` **before** reading any scalar values. Because `Raw_Cmd.Desired_Torque` uses raw
   unconstrained `C_float`, `'Valid_Scalars` rejects `NaN` and `±Inf` (`Gate_Err_Non_Finite_Input`) while letting finite `600.0F` reach step 3!
3. Check `if Raw_Cmd.Desired_Torque (J) not in Safe_Torque_Nm then` (`Gate_Err_Limit_Exceeded`), populate validated
   `Clean_Torque`, and delegate to `Intercept_Core`.
4. Wrap the C header declaration in a `[[nodiscard]] static inline` C23 shim that rejects `nullptr` pointers before
   crossing into Ada's pass-by-reference record ABI!

---

## 3. Importing ISO C23 Leaf Primitives into SPARK (`SPARK UG 7.4.7`)

When a Gold SPARK unit calls a deterministic ISO C23 leaf primitive (e.g., Castagnoli CRC-32C in Module 10), **never
mark the `.ads` specification `SPARK_Mode => Off`**:

1. **Specification (`.ads`)**: Keep **`with SPARK_Mode => On`** with truthful `Global => null`, `Always_Terminates`, and
   `Post` contracts so callers remain 100% provable.
2. **Body (`.adb`)**: Mark **`with SPARK_Mode => Off`** (with `--  SAFETY:` rationale within 3 lines above both
   `SPARK_Mode => Off` and `with Import => True, Convention => C`).
3. **C23 Leaf Verification**: Compile the C23 leaf under `-std=c23 -Wall -Wextra -Wpedantic -Werror -ffp-contract=off`
   and verify under ASan/UBSan to discharge the axiom trusted by `gnatprove`:

```ada
--  fsi_crc32c.ads (SPARK_Mode => On)
pragma Ada_2022;
with Interfaces; use Interfaces;

package Fsi_Crc32c with SPARK_Mode => On is
   type Frame_Byte_Array is array (0 .. 63) of Unsigned_8 with Convention => C;
   function Compute_Crc32c (Payload : Frame_Byte_Array) return Unsigned_32
      with Global => null, Always_Terminates;
end Fsi_Crc32c;
```

```ada
--  fsi_crc32c.adb (Thin SPARK_Mode => Off FFI wrapper)
pragma Ada_2022;
with Interfaces.C; use Interfaces.C;

package body Fsi_Crc32c
  --  SAFETY: Minimal FFI body isolating pure, bounded-loop ISO C23 CRC-32C leaf.
  with SPARK_Mode => Off
is
   --  SAFETY: Pure zero-heap C23 function reading 64 bytes with zero global state.
   function C_Crc32c (Buf : Frame_Byte_Array; Len : size_t) return Unsigned_32
      with Import => True, Convention => C, External_Name => "fsi_c23_crc32c_compute";

   function Compute_Crc32c (Payload : Frame_Byte_Array) return Unsigned_32 is
     (C_Crc32c (Payload, 64));
end Fsi_Crc32c;
```
