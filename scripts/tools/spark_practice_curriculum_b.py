"""Curriculum modules 07 through 12 (MMIO, Jorvik, C23, and C++23 FFI katas)."""

from scripts.tools.spark_practice_models import (
    CurriculumModule,
    ExerciseFile,
    RequirementItem,
    SyntaxDeltaRow,
)
from scripts.tools.spark_practice_templates import (
    render_aunit_runner_and_suite,
    render_polyglot_cmake,
)


def _module_07() -> CurriculumModule:
    """Build Module 07: Bit-Exact MMIO Record Clauses, Full_Access_Only & 5 Volatile Properties.

    Returns:
        Module 07 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "with System;\n"
        "\n"
        "package Mmio_Register_Hal\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   type UInt4 is mod 2**4 with Size => 4;\n"
        "   type UInt16 is mod 2**16 with Size => 16;\n"
        "   type UInt28 is mod 2**28 with Size => 28;\n"
        "\n"
        "   Healthy_Fifo_Magic : constant Unsigned_32 := 16#A55A_F00D#;\n"
        "\n"
        "   type Status_Register is record\n"
        "      Power_Good  : Boolean := True;\n"
        "      Over_Temp   : Boolean := False;\n"
        "      Over_Curr   : Boolean := False;\n"
        "      Watchdog_Ok : Boolean := True;\n"
        "      Reserved_Lo : UInt4 := 0;\n"
        "      Fault_Code  : Unsigned_8 := 0;\n"
        "      Reserved_Hi : UInt16 := 0;\n"
        "   end record\n"
        "   with Size => 32, Object_Size => 32, Alignment => 4, Bit_Order => System.Low_Order_First;\n"
        "\n"
        "   for Status_Register use\n"
        "     record\n"
        "       Power_Good at 0 range 0 .. 0;\n"
        "       Over_Temp at 0 range 1 .. 1;\n"
        "       Over_Curr at 0 range 2 .. 2;\n"
        "       Watchdog_Ok at 0 range 3 .. 3;\n"
        "       Reserved_Lo at 0 range 4 .. 7;\n"
        "       Fault_Code at 0 range 8 .. 15;\n"
        "       Reserved_Hi at 0 range 16 .. 31;\n"
        "     end record;\n"
        "\n"
        "   type Control_Register is record\n"
        "      Drive_Enable : Boolean := False;\n"
        "      Brake_Engage : Boolean := True;\n"
        "      Clear_Fault  : Boolean := False;\n"
        "      Heartbeat    : Boolean := False;\n"
        "      Reserved     : UInt28 := 0;\n"
        "   end record\n"
        "   with Size => 32, Object_Size => 32, Alignment => 4, Bit_Order => System.Low_Order_First;\n"
        "\n"
        "   for Control_Register use\n"
        "     record\n"
        "       Drive_Enable at 0 range 0 .. 0;\n"
        "       Brake_Engage at 0 range 1 .. 1;\n"
        "       Clear_Fault at 0 range 2 .. 2;\n"
        "       Heartbeat at 0 range 3 .. 3;\n"
        "       Reserved at 0 range 4 .. 31;\n"
        "     end record;\n"
        "\n"
        "   --  OS-agnostic RAM-backed mock MMIO registers (Full_Access_Only + 5 volatile properties)\n"
        "   Hw_Status_Reg : Status_Register := (others => <>)\n"
        "   with\n"
        "     Volatile,\n"
        "     Full_Access_Only,\n"
        "     Async_Writers    => True,\n"
        "     Async_Readers    => False,\n"
        "     Effective_Reads  => False,\n"
        "     Effective_Writes => False;\n"
        "\n"
        "   Hw_Diag_Fifo_Reg : Unsigned_32 := Healthy_Fifo_Magic\n"
        "   with\n"
        "     Volatile,\n"
        "     Full_Access_Only,\n"
        "     Async_Writers    => True,\n"
        "     Async_Readers    => False,\n"
        "     Effective_Reads  => True,\n"
        "     Effective_Writes => False;\n"
        "\n"
        "   Hw_Control_Reg : Control_Register := (others => <>)\n"
        "   with\n"
        "     Volatile,\n"
        "     Full_Access_Only,\n"
        "     Async_Writers    => False,\n"
        "     Async_Readers    => True,\n"
        "     Effective_Reads  => False,\n"
        "     Effective_Writes => True;\n"
        "\n"
        "   type Hal_Step_Outcome is (Hal_Drive_Armed, Hal_Fail_Safe_Braked, Hal_Unimplemented);\n"
        "\n"
        "   procedure Service_Actuator_Hal\n"
        "     (Commanded_Ctrl : out Control_Register;\n"
        "      Outcome        : out Hal_Step_Outcome;\n"
        "      Observed_Fault : out Unsigned_8)\n"
        "   with\n"
        "     Global  => (Input => Hw_Status_Reg, In_Out => Hw_Diag_Fifo_Reg, Output => Hw_Control_Reg),\n"
        "     Depends =>\n"
        "       (Commanded_Ctrl   => (Hw_Status_Reg, Hw_Diag_Fifo_Reg),\n"
        "        Outcome          => (Hw_Status_Reg, Hw_Diag_Fifo_Reg),\n"
        "        Observed_Fault   => Hw_Status_Reg,\n"
        "        Hw_Diag_Fifo_Reg => Hw_Diag_Fifo_Reg,\n"
        "        Hw_Control_Reg   => (Hw_Status_Reg, Hw_Diag_Fifo_Reg)),\n"
        "     Always_Terminates,\n"
        "     Post    =>\n"
        "       Outcome /= Hal_Unimplemented\n"
        "       and then (if Outcome = Hal_Drive_Armed\n"
        "                 then\n"
        "                   Commanded_Ctrl.Drive_Enable\n"
        "                   and then not Commanded_Ctrl.Brake_Engage\n"
        "                   and then Commanded_Ctrl.Heartbeat\n"
        "                 else not Commanded_Ctrl.Drive_Enable and then Commanded_Ctrl.Brake_Engage);\n"
        "end Mmio_Register_Hal;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Mmio_Register_Hal\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Service_Actuator_Hal\n"
        "     (Commanded_Ctrl : out Control_Register;\n"
        "      Outcome        : out Hal_Step_Outcome;\n"
        "      Observed_Fault : out Unsigned_8)\n"
        "   is\n"
        "      Snap_Status : Status_Register;\n"
        "      Fifo_Word   : Unsigned_32;\n"
        "      pragma Unreferenced (Fifo_Word);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Snapshot Hw_Status_Reg and pop Hw_Diag_Fifo_Reg\n"
        "      --  into local variables, then write Hw_Control_Reg.\n"
        "      Snap_Status := Hw_Status_Reg;\n"
        "      Fifo_Word := Hw_Diag_Fifo_Reg;\n"
        "      Observed_Fault := Snap_Status.Fault_Code;\n"
        "      Commanded_Ctrl :=\n"
        "        (Drive_Enable => False,\n"
        "         Brake_Engage => True,\n"
        "         Clear_Fault  => False,\n"
        "         Heartbeat    => False,\n"
        "         Reserved     => 0);\n"
        "      Hw_Control_Reg := Commanded_Ctrl;\n"
        "      Outcome := Hal_Unimplemented;\n"
        "   end Service_Actuator_Hal;\n"
        "\n"
        "end Mmio_Register_Hal;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Mmio_Register_Hal is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Nominal_Arm (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Bit_Layout (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Thermal_Fault (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Corrupt_Fifo (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Mmio_Register_Hal;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with Ada.Unchecked_Conversion;\n"
        "with AUnit.Assertions;  use AUnit.Assertions;\n"
        "with Interfaces;        use Interfaces;\n"
        "with Mmio_Register_Hal; use Mmio_Register_Hal;\n"
        "\n"
        "package body Test_Mmio_Register_Hal is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Nominal_Arm\'Access, "Tier 1: Nominal arm");\n'
        '      Register_Routine (T, Test_Tier2_Bit_Layout\'Access, "Tier 2: 32-bit layout");\n'
        '      Register_Routine (T, Test_Tier3_Thermal_Fault\'Access, "Tier 3: Over-temp");\n'
        '      Register_Routine (T, Test_Tier4_Corrupt_Fifo\'Access, "Tier 4: Bad FIFO");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("07 MMIO Volatile Register HAL");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Nominal_Arm (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Ctrl    : Control_Register;\n"
        "      Outcome : Hal_Step_Outcome;\n"
        "      Fault   : Unsigned_8;\n"
        "   begin\n"
        "      Hw_Status_Reg :=\n"
        "        (Power_Good  => True,\n"
        "         Over_Temp   => False,\n"
        "         Over_Curr   => False,\n"
        "         Watchdog_Ok => True,\n"
        "         Reserved_Lo => 0,\n"
        "         Fault_Code  => 0,\n"
        "         Reserved_Hi => 0);\n"
        "      Hw_Diag_Fifo_Reg := Healthy_Fifo_Magic;\n"
        "      Service_Actuator_Hal (Ctrl, Outcome, Fault);\n"
        '      Assert (Outcome = Hal_Drive_Armed, "Healthy hardware must arm drive");\n'
        '      Assert (Ctrl.Drive_Enable and then not Ctrl.Brake_Engage, "Drive enabled");\n'
        "   end Test_Tier1_Nominal_Arm;\n"
        "\n"
        "   procedure Test_Tier2_Bit_Layout (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      --  SAFETY: Bit-exact 32-bit Status_Register to Unsigned_32 layout check.\n"
        "      function To_U32 is new\n"
        "        Ada.Unchecked_Conversion (Source => Status_Register, Target => Unsigned_32);\n"
        "      Sample  : constant Status_Register :=\n"
        "        (Power_Good  => True,\n"
        "         Over_Temp   => False,\n"
        "         Over_Curr   => True,\n"
        "         Watchdog_Ok => False,\n"
        "         Reserved_Lo => 0,\n"
        "         Fault_Code  => 16#5A#,\n"
        "         Reserved_Hi => 0);\n"
        "      Ctrl    : Control_Register;\n"
        "      Outcome : Hal_Step_Outcome;\n"
        "      Fault   : Unsigned_8;\n"
        "   begin\n"
        '      Assert (To_U32 (Sample) = 16#0000_5A05#, "Exact 32-bit bitfield encoding");\n'
        "      Hw_Status_Reg := Sample;\n"
        "      Hw_Diag_Fifo_Reg := Healthy_Fifo_Magic;\n"
        "      Service_Actuator_Hal (Ctrl, Outcome, Fault);\n"
        '      Assert (Outcome = Hal_Fail_Safe_Braked and then Fault = 16#5A#, "Fault 0x5A");\n'
        "   end Test_Tier2_Bit_Layout;\n"
        "\n"
        "   procedure Test_Tier3_Thermal_Fault (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Ctrl    : Control_Register;\n"
        "      Outcome : Hal_Step_Outcome;\n"
        "      Fault   : Unsigned_8;\n"
        "   begin\n"
        "      Hw_Status_Reg :=\n"
        "        (Power_Good  => True,\n"
        "         Over_Temp   => True,\n"
        "         Over_Curr   => False,\n"
        "         Watchdog_Ok => True,\n"
        "         Reserved_Lo => 0,\n"
        "         Fault_Code  => 16#11#,\n"
        "         Reserved_Hi => 0);\n"
        "      Hw_Diag_Fifo_Reg := Healthy_Fifo_Magic;\n"
        "      Service_Actuator_Hal (Ctrl, Outcome, Fault);\n"
        '      Assert (Outcome = Hal_Fail_Safe_Braked, "Over_Temp must engage brake");\n'
        '      Assert (Ctrl.Brake_Engage and then not Ctrl.Drive_Enable, "Brake latched");\n'
        "   end Test_Tier3_Thermal_Fault;\n"
        "\n"
        "   procedure Test_Tier4_Corrupt_Fifo (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Ctrl    : Control_Register;\n"
        "      Outcome : Hal_Step_Outcome;\n"
        "      Fault   : Unsigned_8;\n"
        "   begin\n"
        "      Hw_Status_Reg := (others => <>);\n"
        "      Hw_Diag_Fifo_Reg := 16#0000_0000#;\n"
        "      Service_Actuator_Hal (Ctrl, Outcome, Fault);\n"
        '      Assert (Outcome = Hal_Fail_Safe_Braked, "Bad FIFO magic must brake");\n'
        '      Assert (Ctrl.Brake_Engage and then not Ctrl.Drive_Enable, "Brake active");\n'
        "   end Test_Tier4_Corrupt_Fifo;\n"
        "\n"
        "end Test_Mmio_Register_Hal;\n"
    )
    return CurriculumModule(
        module_id="07",
        order=7,
        slug="07_mmio_volatile_register_hal",
        title="Bit-Exact 32-Bit MMIO Registers, Full_Access_Only & SPARK 5 Volatile Properties",
        track="spark",
        prefix="MMIO",
        assurance_tier="Gold",
        ada_unit_names=("Mmio_Register_Hal",),
        scenario_summary=(
            "OS-agnostic RAM-backed safety actuator Hardware Abstraction Layer (HAL) "
            "modeling 32-bit status, side-effect diagnostic FIFO, and command registers."
        ),
        spark_focus=(
            "Exact `at 0 range ...` record representation clauses (`System.Low_Order_First`, "
            "`Size => 32`), Ada 2022 `Full_Access_Only`, and SPARK's 5 volatile properties "
            "(`Async_Writers`, `Async_Readers`, `Effective_Reads`, `Effective_Writes`, `No_Caching`; 9 legal combinations)."
        ),
        common_trap=(
            "Reading an `Effective_Reads => True` register inside an `if` condition "
            "(`if Hw_Diag_Fifo_Reg = ...`) or reading an `Async_Readers => True` "
            "write-only command register directly instead of snapshotting into a local variable."
        ),
        ug_citations=(
            "Sec. 5.3.4 Interfaces to the Physical World (`Volatile`, `Async_Readers`, `Async_Writers`, `Effective_Reads`, `Effective_Writes`, `No_Caching`): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/package_contracts.html#interfaces-to-the-physical-world",
        ),
        rm_citations=(
            "SPARK RM Sec. 7.1.2-7.1.3 External State (5 Volatile Properties) & ACAA LRM C.6 (`Full_Access_Only`): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#external-state-variables-and-types",
        ),
        requirements=(
            RequirementItem(
                req_id="MMIO-REQ-001",
                summary="Snapshot `Hw_Status_Reg` once and pop `Hw_Diag_Fifo_Reg` (`Effective_Reads`) into a local variable.",
                verification="SPARK volatile flow check + Tier 2 bitfield test",
            ),
            RequirementItem(
                req_id="MMIO-REQ-002",
                summary="Arm drive (`Drive_Enable=True, Brake_Engage=False, Heartbeat=True`) iff `Power_Good`, `Watchdog_Ok`, no `Over_Temp`/`Over_Curr`, `Fault_Code=0`, and `Fifo_Word=Healthy_Fifo_Magic`.",
                verification="Gold `Post` + Tier 1 test",
            ),
            RequirementItem(
                req_id="MMIO-REQ-003",
                summary="Engage fail-safe brake (`Drive_Enable=False, Brake_Engage=True`) on any status fault or FIFO mismatch.",
                verification="Gold `Post` + Tier 3 & Tier 4 tests",
            ),
            RequirementItem(
                req_id="MMIO-REQ-004",
                summary="Commit `Commanded_Ctrl` to `Hw_Control_Reg` (`Effective_Writes => True`) on every cycle.",
                verification="Bronze `Depends` flow proof + Tiers 1-4",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Bitfields",
                c_cpp_python_view="C bitfields have compiler/ABI-dependent bit order",
                ada2022_spark_idiom="`for Reg use record ... at 0 range 0 .. 0;` + `Low_Order_First`",
                safety_guarantee="Compiler verifies zero bit overlap and exact 32-bit layout.",
            ),
            SyntaxDeltaRow(
                concept="5-Property `Volatile`",
                c_cpp_python_view="Single C `volatile` keyword conflates all semantics",
                ada2022_spark_idiom="`Full_Access_Only` + `Async_*`, `Effective_*`, `No_Caching`",
                safety_guarantee="Flow proof enforces 9 legal hardware I/O & glitch-hardening modes.",
            ),
        ),
        primer_notes=(
            "Read `Snap_Status := Hw_Status_Reg;` and `Fifo_Word := Hw_Diag_Fifo_Reg;` into local variables first.",
            "Remove `pragma Unreferenced (Fifo_Word);` once you check `Fifo_Word = Healthy_Fifo_Magic`.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/mmio_register_hal.ads", content=ads),
            ExerciseFile(relative_path="src/mmio_register_hal.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_mmio_register_hal.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_mmio_register_hal.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Mmio_Register_Hal"),
        ),
    )


def _module_08() -> CurriculumModule:
    """Build Module 08: Jorvik Protected Actuator Command Bus.

    Returns:
        Module 08 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "with System;\n"
        "\n"
        "package Protected_Command_Bus\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   subtype Safe_Torque_Nm is Float range -200.0 .. 200.0;\n"
        "\n"
        "   type Bus_Status is\n"
        "     (Bus_Ok, Bus_Err_Stale_Sequence, Bus_Err_Estop_Latched, Bus_Err_Empty, Bus_Err_Unimplemented);\n"
        "\n"
        "   type Actuator_Frame is record\n"
        "      Sequence  : Unsigned_64 := 0;\n"
        "      Torque_Nm : Safe_Torque_Nm := 0.0;\n"
        "   end record;\n"
        "\n"
        "   Zero_Frame : constant Actuator_Frame := (Sequence => 0, Torque_Nm => 0.0);\n"
        "\n"
        "   protected type Command_Mailbox\n"
        "     (Ceiling : System.Priority := System.Priority'Last)\n"
        "     with Priority => Ceiling\n"
        "   is\n"
        "      function Is_Latched return Boolean;\n"
        "      function Has_Command return Boolean;\n"
        "      function Last_Sequence return Unsigned_64;\n"
        "\n"
        "      procedure Publish (Frame : Actuator_Frame; Status : out Bus_Status)\n"
        "      with Global => null, Always_Terminates, Post => Status /= Bus_Err_Unimplemented;\n"
        "\n"
        "      procedure Consume_Latest (Frame : out Actuator_Frame; Status : out Bus_Status)\n"
        "      with Global => null, Always_Terminates, Post => Status /= Bus_Err_Unimplemented;\n"
        "\n"
        "      procedure Trip_Emergency_Stop\n"
        "      with Global => null, Always_Terminates, Post => Is_Latched;\n"
        "\n"
        "      procedure Reset_For_Standby\n"
        "      with Global => null, Always_Terminates, Post => not Is_Latched and then not Has_Command;\n"
        "   private\n"
        "      Latest        : Actuator_Frame := Zero_Frame;\n"
        "      Valid_Present : Boolean := False;\n"
        "      Estop_Latched : Boolean := False;\n"
        "   end Command_Mailbox;\n"
        "end Protected_Command_Bus;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Protected_Command_Bus\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   protected body Command_Mailbox is\n"
        "\n"
        "      function Is_Latched return Boolean\n"
        "      is (Estop_Latched);\n"
        "\n"
        "      function Has_Command return Boolean\n"
        "      is (Valid_Present);\n"
        "\n"
        "      function Last_Sequence return Unsigned_64\n"
        "      is (Latest.Sequence);\n"
        "\n"
        "      procedure Publish (Frame : Actuator_Frame; Status : out Bus_Status) is\n"
        "         pragma Unreferenced (Frame);\n"
        "      begin\n"
        "         --  RED-PHASE STUB: Reject if Estop_Latched or non-increasing Sequence.\n"
        "         Status := Bus_Err_Unimplemented;\n"
        "      end Publish;\n"
        "\n"
        "      procedure Consume_Latest (Frame : out Actuator_Frame; Status : out Bus_Status) is\n"
        "      begin\n"
        "         --  RED-PHASE STUB: Return Zero_Frame on Estop/Empty, else Latest.\n"
        "         Frame := Zero_Frame;\n"
        "         Status := Bus_Err_Unimplemented;\n"
        "      end Consume_Latest;\n"
        "\n"
        "      procedure Trip_Emergency_Stop is\n"
        "      begin\n"
        "         --  RED-PHASE STUB: Latch Estop_Latched and zero Latest.\n"
        "         Estop_Latched := False;\n"
        "      end Trip_Emergency_Stop;\n"
        "\n"
        "      procedure Reset_For_Standby is\n"
        "      begin\n"
        "         Latest := Zero_Frame;\n"
        "         Valid_Present := False;\n"
        "         Estop_Latched := False;\n"
        "      end Reset_For_Standby;\n"
        "\n"
        "   end Command_Mailbox;\n"
        "\n"
        "end Protected_Command_Bus;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Protected_Command_Bus is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Publish_Consume (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Sequence_Monotonic (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Estop_Preemption (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Empty_Mailbox (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Protected_Command_Bus;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with AUnit.Assertions;      use AUnit.Assertions;\n"
        "with Protected_Command_Bus; use Protected_Command_Bus;\n"
        "\n"
        "package body Test_Protected_Command_Bus is\n"
        "\n"
        "   Shared_Bus : Command_Mailbox;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Publish_Consume\'Access, "Tier 1: Publish");\n'
        '      Register_Routine (T, Test_Tier2_Sequence_Monotonic\'Access, "Tier 2: Seq guard");\n'
        '      Register_Routine (T, Test_Tier3_Estop_Preemption\'Access, "Tier 3: E-Stop");\n'
        '      Register_Routine (T, Test_Tier4_Empty_Mailbox\'Access, "Tier 4: Empty read");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("08 Jorvik Protected Command Bus");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Publish_Consume (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      St    : Bus_Status;\n"
        "      Out_F : Actuator_Frame;\n"
        "   begin\n"
        "      Shared_Bus.Reset_For_Standby;\n"
        "      Shared_Bus.Publish ((Sequence => 1, Torque_Nm => 32.5), St);\n"
        '      Assert (St = Bus_Ok, "Publish Seq=1 must return Bus_Ok");\n'
        "      Shared_Bus.Consume_Latest (Out_F, St);\n"
        '      Assert (St = Bus_Ok and then Out_F.Torque_Nm = 32.5, "Consume latest 32.5");\n'
        "   end Test_Tier1_Publish_Consume;\n"
        "\n"
        "   procedure Test_Tier2_Sequence_Monotonic (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      St    : Bus_Status;\n"
        "      Out_F : Actuator_Frame;\n"
        "   begin\n"
        "      Shared_Bus.Reset_For_Standby;\n"
        "      Shared_Bus.Publish ((Sequence => 10, Torque_Nm => 15.0), St);\n"
        '      Assert (St = Bus_Ok, "Initial Seq=10 must succeed");\n'
        "      Shared_Bus.Publish ((Sequence => 10, Torque_Nm => 99.0), St);\n"
        '      Assert (St = Bus_Err_Stale_Sequence, "Duplicate Seq=10 must reject");\n'
        "      Shared_Bus.Consume_Latest (Out_F, St);\n"
        '      Assert (Out_F.Torque_Nm = 15.0, "Stale publish must not overwrite");\n'
        "   end Test_Tier2_Sequence_Monotonic;\n"
        "\n"
        "   procedure Test_Tier3_Estop_Preemption (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      St    : Bus_Status;\n"
        "      Out_F : Actuator_Frame;\n"
        "   begin\n"
        "      Shared_Bus.Reset_For_Standby;\n"
        "      Shared_Bus.Publish ((Sequence => 5, Torque_Nm => 40.0), St);\n"
        "      Shared_Bus.Trip_Emergency_Stop;\n"
        '      Assert (Shared_Bus.Is_Latched, "Trip_Emergency_Stop must set Is_Latched");\n'
        "      Shared_Bus.Consume_Latest (Out_F, St);\n"
        '      Assert (St = Bus_Err_Estop_Latched and then Out_F = Zero_Frame, "Zero on estop");\n'
        "      Shared_Bus.Publish ((Sequence => 6, Torque_Nm => 10.0), St);\n"
        '      Assert (St = Bus_Err_Estop_Latched, "Latched bus must reject Publish");\n'
        "   end Test_Tier3_Estop_Preemption;\n"
        "\n"
        "   procedure Test_Tier4_Empty_Mailbox (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      St    : Bus_Status;\n"
        "      Out_F : Actuator_Frame;\n"
        "   begin\n"
        "      Shared_Bus.Reset_For_Standby;\n"
        "      Shared_Bus.Consume_Latest (Out_F, St);\n"
        '      Assert (St = Bus_Err_Empty and then Out_F = Zero_Frame, "Empty mailbox");\n'
        "   end Test_Tier4_Empty_Mailbox;\n"
        "\n"
        "end Test_Protected_Command_Bus;\n"
    )
    return CurriculumModule(
        module_id="08",
        order=8,
        slug="08_jorvik_protected_command_bus",
        title="Jorvik Profile Ceiling-Priority Protected Actuator Command Bus",
        track="spark",
        prefix="JORVIK",
        assurance_tier="Gold",
        ada_unit_names=("Protected_Command_Bus",),
        scenario_summary=(
            "Deterministic ceiling-priority real-time actuator command mailbox "
            "synchronizing high-rate trajectory producers, control consumers, and "
            "emergency-stop preemption tasks without raw mutexes."
        ),
        spark_focus=(
            "Ada 2022 `pragma Profile (Jorvik)`, `Partition_Elaboration_Policy (Sequential)`, "
            "and `protected type` ceiling-priority locking proving race-and-deadlock freedom."
        ),
        common_trap=(
            "Attempting to mutate protected private fields inside a `protected function` "
            "(forbidden in Ada/SPARK; only `protected procedure` / `entry` may mutate state) "
            "or accepting `Frame.Sequence = 0` / duplicate sequence IDs."
        ),
        ug_citations=(
            "Sec. 5.10 Concurrency (`Ravenscar` & Ada 2022 `Jorvik` Profile): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/concurrency.html",
        ),
        rm_citations=(
            "SPARK RM Ch. 9 Tasks & Synchronization & Sec. 14.22 Real-Time Systems (`Jorvik`): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/tasks-and-synchronization.html",
        ),
        requirements=(
            RequirementItem(
                req_id="JORVIK-REQ-001",
                summary="Accept `Publish` iff `not Estop_Latched` and `(not Valid_Present and Frame.Sequence > 0) or (Valid_Present and Frame.Sequence > Latest.Sequence)`.",
                verification="Gold `Post` + Tier 1 & Tier 2 tests",
            ),
            RequirementItem(
                req_id="JORVIK-REQ-002",
                summary="Reject out-of-order or `0` sequence numbers with `Bus_Err_Stale_Sequence` without mutating `Latest`.",
                verification="Tier 2 sequence monotonicity test",
            ),
            RequirementItem(
                req_id="JORVIK-REQ-003",
                summary="`Trip_Emergency_Stop` sets `Estop_Latched := True`, `Latest := Zero_Frame`, and `Valid_Present := False`.",
                verification="Gold `Post => Is_Latched` + Tier 3 test",
            ),
            RequirementItem(
                req_id="JORVIK-REQ-004",
                summary="`Consume_Latest` outputs `Zero_Frame` with `Bus_Err_Estop_Latched` (if latched) or `Bus_Err_Empty` (if empty).",
                verification="Gold `Post` + Tier 3 & Tier 4 tests",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Concurrency Lock",
                c_cpp_python_view="`std::mutex` (runtime deadlock/inversion risk)",
                ada2022_spark_idiom="`protected type ... with Priority => Ceiling` (`Jorvik`)",
                safety_guarantee="`gnatprove` proves zero data races and zero deadlocks.",
            ),
            SyntaxDeltaRow(
                concept="Read vs Write Lock",
                c_cpp_python_view="`std::shared_mutex` manual discipline",
                ada2022_spark_idiom="`protected function` (read-only) vs `procedure` (mutating)",
                safety_guarantee="Compiler enforces pure read-only semantics on `protected function`.",
            ),
        ),
        primer_notes=(
            "Check `if Estop_Latched then` FIRST in both `Publish` and `Consume_Latest`.",
            "Require `Frame.Sequence > 0` on the very first publish, and `Frame.Sequence > Latest.Sequence` thereafter.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/protected_command_bus.ads", content=ads),
            ExerciseFile(relative_path="src/protected_command_bus.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_protected_command_bus.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_protected_command_bus.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Protected_Command_Bus"),
        ),
    )


def _module_09() -> CurriculumModule:
    """Build Module 09: ISO C23 Planner Calling Gold-Proved SPARK ABI Gate.

    Returns:
        Module 09 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces;   use Interfaces;\n"
        "with Interfaces.C; use Interfaces.C;\n"
        "\n"
        "package Abi_Safety_Gate\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Max_Cmd_Age_Ns : constant Unsigned_64 := 5_000_000;\n"
        "   Max_Steer_Rad  : constant := 0.70;\n"
        "   Max_Accel_Mps2 : constant := 8.0;\n"
        "\n"
        "   subtype Safe_Steer_Rad is C_float range -Max_Steer_Rad .. Max_Steer_Rad;\n"
        "   subtype Safe_Accel_Mps2 is C_float range -Max_Accel_Mps2 .. Max_Accel_Mps2;\n"
        "   subtype Pos_Steer_Lim is C_float range 0.0 .. Max_Steer_Rad;\n"
        "   subtype Pos_Accel_Lim is C_float range 0.0 .. Max_Accel_Mps2;\n"
        "\n"
        "   Abi_Ok                 : constant int := 0;\n"
        "   Abi_Err_Null_Ptr       : constant int := -1;\n"
        "   Abi_Err_Stale_Cmd      : constant int := -2;\n"
        "   Abi_Err_Non_Finite     : constant int := -3;\n"
        "   Abi_Err_Envelope_Limit : constant int := -4;\n"
        "   Abi_Err_Fault_Latched  : constant int := -5;\n"
        "   Abi_Err_Unimplemented  : constant int := -99;\n"
        "\n"
        "   type Raw_Control_Cmd is record\n"
        "      Timestamp_Ns : Unsigned_64 := 0;\n"
        "      Steer_Rad    : C_float := 0.0;\n"
        "      Accel_Mps2   : C_float := 0.0;\n"
        "   end record\n"
        "   with Convention => C, Size => 128, Alignment => 8;\n"
        "\n"
        "   for Raw_Control_Cmd use\n"
        "     record\n"
        "       Timestamp_Ns at 0 range 0 .. 63;\n"
        "       Steer_Rad at 8 range 0 .. 31;\n"
        "       Accel_Mps2 at 12 range 0 .. 31;\n"
        "     end record;\n"
        "\n"
        "   type Safe_Control_Out is record\n"
        "      Steer_Rad  : C_float := 0.0;\n"
        "      Accel_Mps2 : C_float := 0.0;\n"
        "   end record\n"
        "   with Convention => C, Size => 64, Alignment => 4;\n"
        "\n"
        "   for Safe_Control_Out use\n"
        "     record\n"
        "       Steer_Rad at 0 range 0 .. 31;\n"
        "       Accel_Mps2 at 4 range 0 .. 31;\n"
        "     end record;\n"
        "\n"
        "   type Safety_Envelope is record\n"
        "      Max_Steer   : Pos_Steer_Lim := 0.50;\n"
        "      Max_Accel   : Pos_Accel_Lim := 4.0;\n"
        "      Fault_Latch : Unsigned_32 := 0;\n"
        "      Reserved    : Unsigned_32 := 0;\n"
        "   end record\n"
        "   with Convention => C, Size => 128, Alignment => 4;\n"
        "\n"
        "   for Safety_Envelope use\n"
        "     record\n"
        "       Max_Steer at 0 range 0 .. 31;\n"
        "       Max_Accel at 4 range 0 .. 31;\n"
        "       Fault_Latch at 8 range 0 .. 31;\n"
        "       Reserved at 12 range 0 .. 31;\n"
        "     end record;\n"
        "\n"
        "   procedure Verify_Core\n"
        "     (Env       : in out Safety_Envelope;\n"
        "      Cmd_Ns    : Unsigned_64;\n"
        "      Now_Ns    : Unsigned_64;\n"
        "      Steer     : Safe_Steer_Rad;\n"
        "      Accel     : Safe_Accel_Mps2;\n"
        "      Out_Steer : out Safe_Steer_Rad;\n"
        "      Out_Accel : out Safe_Accel_Mps2;\n"
        "      Status    : out int)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       Status /= Abi_Err_Unimplemented\n"
        "       and then Env.Max_Steer = Env'Old.Max_Steer\n"
        "       and then Env.Max_Accel = Env'Old.Max_Accel\n"
        "       and then (if Status = Abi_Ok\n"
        "                 then\n"
        "                   Env.Fault_Latch = 0\n"
        "                   and then Out_Steer = Steer\n"
        "                   and then Out_Accel = Accel\n"
        "                   and then abs (Out_Steer) <= Env.Max_Steer\n"
        "                   and then abs (Out_Accel) <= Env.Max_Accel\n"
        "                 else Env.Fault_Latch /= 0 and then Out_Steer = 0.0 and then Out_Accel = 0.0);\n"
        "\n"
        "   procedure Spark_Intercept_Actuation\n"
        "     (Env      : in out Safety_Envelope;\n"
        "      Cmd_In   : Raw_Control_Cmd;\n"
        "      Now_Ns   : Unsigned_64;\n"
        "      Safe_Out : out Safe_Control_Out;\n"
        "      Status   : out int)\n"
        "   with\n"
        "     Export              => True,\n"
        "     Convention          => C,\n"
        '     External_Name       => "spark_intercept_actuation",\n'
        "     --  SAFETY: Zero-Trust C23 FFI boundary; Env and Cmd_In are validated\n"
        "     --  via 'Valid_Scalars before constrained subtype conversion.\n"
        "     Potentially_Invalid => (Env, Cmd_In),\n"
        "     Global              => null,\n"
        "     Always_Terminates,\n"
        "     Post                => Status /= Abi_Err_Unimplemented;\n"
        "end Abi_Safety_Gate;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Abi_Safety_Gate\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Verify_Core\n"
        "     (Env       : in out Safety_Envelope;\n"
        "      Cmd_Ns    : Unsigned_64;\n"
        "      Now_Ns    : Unsigned_64;\n"
        "      Steer     : Safe_Steer_Rad;\n"
        "      Accel     : Safe_Accel_Mps2;\n"
        "      Out_Steer : out Safe_Steer_Rad;\n"
        "      Out_Accel : out Safe_Accel_Mps2;\n"
        "      Status    : out int)\n"
        "   is\n"
        "      pragma Unreferenced (Cmd_Ns, Now_Ns, Steer, Accel);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Implement Gold-proved latch, freshness, and limit checks.\n"
        "      Env.Reserved := 0;\n"
        "      Out_Steer := 0.0;\n"
        "      Out_Accel := 0.0;\n"
        "      Status := Abi_Err_Unimplemented;\n"
        "   end Verify_Core;\n"
        "\n"
        "   procedure Spark_Intercept_Actuation\n"
        "     (Env      : in out Safety_Envelope;\n"
        "      Cmd_In   : Raw_Control_Cmd;\n"
        "      Now_Ns   : Unsigned_64;\n"
        "      Safe_Out : out Safe_Control_Out;\n"
        "      Status   : out int)\n"
        "   is\n"
        "      pragma Unreferenced (Cmd_In, Now_Ns);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Validate Env'Valid_Scalars, Cmd_In'Valid_Scalars +\n"
        "      --  subtype bounds, latch on invalid/out-of-range floats, or call Verify_Core.\n"
        "      Env.Reserved := 0;\n"
        "      Safe_Out := (Steer_Rad => 0.0, Accel_Mps2 => 0.0);\n"
        "      Status := Abi_Err_Unimplemented;\n"
        "   end Spark_Intercept_Actuation;\n"
        "\n"
        "end Abi_Safety_Gate;\n"
    )
    c23_h = (
        "#pragma once\n"
        "\n"
        "#include <stddef.h>\n"
        "#include <stdint.h>\n"
        "\n"
        "#ifdef __cplusplus\n"
        'extern "C" {\n'
        "#endif\n"
        "\n"
        "static constexpr uint64_t ABI_MAX_CMD_AGE_NS = 5'000'000ULL;\n"
        "\n"
        "enum abi_gate_status : int32_t {\n"
        "  ABI_OK = 0,\n"
        "  ABI_ERR_NULL_PTR = -1,\n"
        "  ABI_ERR_STALE_CMD = -2,\n"
        "  ABI_ERR_NON_FINITE = -3,\n"
        "  ABI_ERR_ENVELOPE_LIMIT = -4,\n"
        "  ABI_ERR_FAULT_LATCHED = -5,\n"
        "  ABI_ERR_UNIMPLEMENTED = -99,\n"
        "};\n"
        "\n"
        "struct raw_control_cmd {\n"
        "  uint64_t timestamp_ns;\n"
        "  float steer_rad;\n"
        "  float accel_mps2;\n"
        "};\n"
        "\n"
        "struct safe_control_out {\n"
        "  float steer_rad;\n"
        "  float accel_mps2;\n"
        "};\n"
        "\n"
        "struct safety_envelope {\n"
        "  float max_steer;\n"
        "  float max_accel;\n"
        "  uint32_t fault_latch;\n"
        "  uint32_t reserved;\n"
        "};\n"
        "\n"
        'static_assert(sizeof(enum abi_gate_status) == 4U, "32-bit status ABI");\n'
        'static_assert(sizeof(struct raw_control_cmd) == 16U, "raw_control_cmd size");\n'
        'static_assert(offsetof(struct raw_control_cmd, steer_rad) == 8U, "offset");\n'
        'static_assert(sizeof(struct safe_control_out) == 8U, "safe_control_out size");\n'
        'static_assert(sizeof(struct safety_envelope) == 16U, "safety_envelope size");\n'
        'static_assert(offsetof(struct safety_envelope, fault_latch) == 8U, "offset");\n'
        "\n"
        "void spark_intercept_actuation(struct safety_envelope* env,\n"
        "                               const struct raw_control_cmd* cmd_in,\n"
        "                               uint64_t now_ns,\n"
        "                               struct safe_control_out* safe_out,\n"
        "                               int32_t* status);\n"
        "\n"
        "[[nodiscard]] enum abi_gate_status c23_submit_control_cmd(\n"
        "    struct safety_envelope* env, const struct raw_control_cmd* cmd_in,\n"
        "    uint64_t now_ns, struct safe_control_out* safe_out);\n"
        "\n"
        "#ifdef __cplusplus\n"
        '}  // extern "C"\n'
        "#endif\n"
    )
    c23_c = (
        '#include "c23_abi_gate.h"\n'
        "\n"
        "#include <stdckdint.h>\n"
        "\n"
        "enum abi_gate_status c23_submit_control_cmd(\n"
        "    struct safety_envelope* env, const struct raw_control_cmd* cmd_in,\n"
        "    uint64_t now_ns, struct safe_control_out* safe_out) {\n"
        "  if (env == nullptr || cmd_in == nullptr || safe_out == nullptr) {\n"
        "    return ABI_ERR_NULL_PTR;\n"
        "  }\n"
        "  *safe_out = (struct safe_control_out){};\n"
        "  uint64_t age_ns = 0ULL;\n"
        "  if (ckd_sub(&age_ns, now_ns, cmd_in->timestamp_ns) ||\n"
        "      age_ns > ABI_MAX_CMD_AGE_NS) {\n"
        "    int32_t status = ABI_ERR_UNIMPLEMENTED;\n"
        "    spark_intercept_actuation(env, cmd_in, now_ns, safe_out, &status);\n"
        "    return (enum abi_gate_status)status;\n"
        "  }\n"
        "  int32_t status = ABI_ERR_UNIMPLEMENTED;\n"
        "  spark_intercept_actuation(env, cmd_in, now_ns, safe_out, &status);\n"
        "  return (enum abi_gate_status)status;\n"
        "}\n"
    )
    gtest_cpp = (
        "#include <gtest/gtest.h>\n"
        "\n"
        "#include <cstdint>\n"
        "#include <limits>\n"
        "\n"
        '#include "c23_abi_gate.h"\n'
        "\n"
        "TEST(C23ToSparkAbiGateTest, Tier1NominalCommandPassThrough) {\n"
        "  safety_envelope env{\n"
        "      .max_steer = 0.50F, .max_accel = 4.0F, .fault_latch = 0U, .reserved = 0U};\n"
        "  raw_control_cmd const cmd{\n"
        "      .timestamp_ns = 1'000'000ULL, .steer_rad = 0.25F, .accel_mps2 = 2.5F};\n"
        "  safe_control_out out{.steer_rad = -9.0F, .accel_mps2 = -9.0F};\n"
        "  EXPECT_EQ(c23_submit_control_cmd(&env, &cmd, 2'000'000ULL, &out), ABI_OK);\n"
        "  EXPECT_FLOAT_EQ(out.steer_rad, 0.25F);\n"
        "  EXPECT_FLOAT_EQ(out.accel_mps2, 2.5F);\n"
        "  EXPECT_EQ(env.fault_latch, 0U);\n"
        "}\n"
        "\n"
        "TEST(C23ToSparkAbiGateTest, Tier2ExactBoundaryAndNullPtrGuard) {\n"
        "  EXPECT_EQ(c23_submit_control_cmd(nullptr, nullptr, 0ULL, nullptr),\n"
        "            ABI_ERR_NULL_PTR);\n"
        "  safety_envelope env{\n"
        "      .max_steer = 0.50F, .max_accel = 4.0F, .fault_latch = 0U, .reserved = 0U};\n"
        "  raw_control_cmd const cmd{\n"
        "      .timestamp_ns = 1'000'000ULL, .steer_rad = -0.50F, .accel_mps2 = 4.0F};\n"
        "  safe_control_out out{};\n"
        "  EXPECT_EQ(c23_submit_control_cmd(&env, &cmd, 6'000'000ULL, &out), ABI_OK);\n"
        "  EXPECT_FLOAT_EQ(out.steer_rad, -0.50F);\n"
        "}\n"
        "\n"
        "TEST(C23ToSparkAbiGateTest, Tier3NanIngressDefenseLatchesFault) {\n"
        "  safety_envelope env{\n"
        "      .max_steer = 0.50F, .max_accel = 4.0F, .fault_latch = 0U, .reserved = 0U};\n"
        "  raw_control_cmd const cmd{\n"
        "      .timestamp_ns = 1'000'000ULL,\n"
        "      .steer_rad = std::numeric_limits<float>::quiet_NaN(),\n"
        "      .accel_mps2 = 1.0F};\n"
        "  safe_control_out out{.steer_rad = 1.0F, .accel_mps2 = 1.0F};\n"
        "  EXPECT_EQ(c23_submit_control_cmd(&env, &cmd, 2'000'000ULL, &out),\n"
        "            ABI_ERR_NON_FINITE);\n"
        "  EXPECT_FLOAT_EQ(out.steer_rad, 0.0F);\n"
        "  EXPECT_FLOAT_EQ(out.accel_mps2, 0.0F);\n"
        "  EXPECT_NE(env.fault_latch, 0U);\n"
        "}\n"
        "\n"
        "TEST(C23ToSparkAbiGateTest, Tier4StaleWatchdogAndPersistentLatch) {\n"
        "  safety_envelope env{\n"
        "      .max_steer = 0.50F, .max_accel = 4.0F, .fault_latch = 0U, .reserved = 0U};\n"
        "  raw_control_cmd const stale{\n"
        "      .timestamp_ns = 1'000'000ULL, .steer_rad = 0.1F, .accel_mps2 = 1.0F};\n"
        "  safe_control_out out{};\n"
        "  EXPECT_EQ(c23_submit_control_cmd(&env, &stale, 6'000'001ULL, &out),\n"
        "            ABI_ERR_STALE_CMD);\n"
        "  raw_control_cmd const fresh{\n"
        "      .timestamp_ns = 7'000'000ULL, .steer_rad = 0.1F, .accel_mps2 = 1.0F};\n"
        "  EXPECT_EQ(c23_submit_control_cmd(&env, &fresh, 7'500'000ULL, &out),\n"
        "            ABI_ERR_FAULT_LATCHED);\n"
        "}\n"
    )
    cmake = render_polyglot_cmake(
        project_name="Practice09C23ToSparkAbiGate",
        c23_sources=["c_src/c23_planner.c"],
        cpp23_sources=[],
        gtest_sources=["tests/test_abi_gate.cpp"],
        include_dirs=["c_src"],
    )
    return CurriculumModule(
        module_id="09",
        order=9,
        slug="09_c23_to_spark_abi_gate",
        title="ISO C23 Planner Calling Gold-Proved SPARK Actuation Gate",
        track="spark-c23",
        prefix="C23ABI",
        assurance_tier="Gold",
        ada_unit_names=("Abi_Safety_Gate",),
        scenario_summary=(
            "Untrusted ISO C23 autonomous vehicle steering/acceleration planner "
            "invoking a `Convention => C`, `Export => True` Gold-proved SPARK safety "
            "interceptor across a zero-copy ABI boundary."
        ),
        spark_focus=(
            "2-layer FFI ingress pattern (`Potentially_Invalid` raw C packet checking "
            "`'Valid_Scalars` before calling Gold-proved `Verify_Core`), paired with "
            "C23 `nullptr`, `static_assert`, `offsetof`, `<stdckdint.h>`, and `[[nodiscard]]`."
        ),
        common_trap=(
            "Putting constrained `Safe_Steer_Rad` fields directly on the `Convention => C` "
            "ingress record without `Potentially_Invalid` / `'Valid_Scalars` checks: "
            "`gnatprove` cannot trust external C callers not to pass `NaN` or `999.0`!"
        ),
        ug_citations=(
            "Ch. 4 Identifying SPARK Code (`SPARK_Mode`) & Sec. 5.5.5 `Potentially_Invalid`: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid",
        ),
        rm_citations=(
            "SPARK RM Sec. 13.9.1 Data Validity & Sec. 14.20 Interface to C (Annex B): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/the-standard-library.html#interface-to-other-languages-annex-b",
        ),
        requirements=(
            RequirementItem(
                req_id="C23ABI-REQ-001",
                summary="Prove exact `sizeof`/`offsetof` ABI parity between C23 structs and SPARK representation clauses.",
                verification="C23 `static_assert` + GNAT record layout check",
            ),
            RequirementItem(
                req_id="C23ABI-REQ-002",
                summary="Reject `NaN`/`±Inf` in `Spark_Intercept_Actuation` with `Abi_Err_Non_Finite` and latch `Fault_Latch := 1`.",
                verification="`Potentially_Invalid` VC + Tier 3 test",
            ),
            RequirementItem(
                req_id="C23ABI-REQ-003",
                summary="Reject hardware-exceeding (`> 0.70` or `> 8.0`) or envelope-exceeding commands with `Abi_Err_Envelope_Limit`.",
                verification="Gold `Verify_Core` `Post` + Tier 1 & Tier 2 tests",
            ),
            RequirementItem(
                req_id="C23ABI-REQ-004",
                summary="Reject stale (`> 5 ms`) or rewound timestamps (`Abi_Err_Stale_Cmd`) and keep latched (`Abi_Err_Fault_Latched`).",
                verification="Gold `Post` + Tier 4 test",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Fixed-Width Enum",
                c_cpp_python_view="C23 `enum abi_gate_status : int32_t`",
                ada2022_spark_idiom="`Interfaces.C.int` / `with Convention => C, Size => 32`",
                safety_guarantee="Eliminates implementation-defined enum width drift.",
            ),
            SyntaxDeltaRow(
                concept="Record Layout",
                c_cpp_python_view="`static_assert(offsetof(...) == ...)`",
                ada2022_spark_idiom="`for Rec use record Field at Byte range b0 .. b1;`",
                safety_guarantee="Bit-for-bit deterministic cross-language struct layout.",
            ),
            SyntaxDeltaRow(
                concept="2-Layer Ingress",
                c_cpp_python_view="`std::isfinite` before math",
                ada2022_spark_idiom="`Potentially_Invalid` wrapper -> Gold `Verify_Core`",
                safety_guarantee="Combines runtime FFI defense with deductive core proof.",
            ),
        ),
        primer_notes=(
            "In `Spark_Intercept_Actuation`, check `not Env'Valid_Scalars` first (reset `Env` with `Fault_Latch => 1` and return `Abi_Err_Non_Finite`), then `Env.Fault_Latch /= 0` (`Abi_Err_Fault_Latched`), then `not Cmd_In'Valid_Scalars` (`Abi_Err_Non_Finite`).",
            "Next check `Cmd_In.Steer_Rad in Safe_Steer_Rad and then Cmd_In.Accel_Mps2 in Safe_Accel_Mps2` (else latch & return `Abi_Err_Envelope_Limit`), then delegate to `Verify_Core`.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/abi_safety_gate.ads", content=ads),
            ExerciseFile(relative_path="src/abi_safety_gate.adb", content=adb),
            ExerciseFile(relative_path="c_src/c23_abi_gate.h", content=c23_h),
            ExerciseFile(relative_path="c_src/c23_planner.c", content=c23_c),
            ExerciseFile(relative_path="tests/test_abi_gate.cpp", content=gtest_cpp),
            ExerciseFile(relative_path="CMakeLists.txt", content=cmake),
        ),
    )


def _module_10() -> CurriculumModule:
    """Build Module 10: SPARK Importing ISO C23 CRC-32C Leaf Driver.

    Returns:
        Module 10 ``CurriculumModule`` specification.
    """
    binding_ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "\n"
        "package Crc_C23_Binding\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Payload_Bytes : constant := 16;\n"
        "   type Byte_Index is range 0 .. Payload_Bytes - 1;\n"
        "   type Payload_Array is array (Byte_Index) of Unsigned_8\n"
        "   with Convention => C, Size => 128, Alignment => 1;\n"
        "\n"
        "   function Compute_Crc32c (Payload : Payload_Array) return Unsigned_32\n"
        "   with Global => null;\n"
        "end Crc_C23_Binding;\n"
    )
    binding_adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Crc_C23_Binding\n"
        "--  SAFETY: Thin FFI body isolating pure, zero-heap ISO C23 Castagnoli CRC-32C leaf.\n"
        "  with SPARK_Mode => Off\n"
        "is\n"
        "   --  SAFETY: Pure bounded-loop C23 function over 16-byte array with no globals.\n"
        "   function C23_Crc32c_U8_16 (Data : Payload_Array) return Unsigned_32\n"
        '   with Import => True, Convention => C, External_Name => "c23_crc32c_u8_16";\n'
        "\n"
        "   function Compute_Crc32c (Payload : Payload_Array) return Unsigned_32 is\n"
        "   begin\n"
        "      return C23_Crc32c_U8_16 (Payload);\n"
        "   end Compute_Crc32c;\n"
        "end Crc_C23_Binding;\n"
    )
    verifier_ads = (
        "pragma Ada_2022;\n"
        "with Crc_C23_Binding; use Crc_C23_Binding;\n"
        "with Interfaces;      use Interfaces;\n"
        "with Interfaces.C;    use Interfaces.C;\n"
        "\n"
        "package Crc_Frame_Verifier\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        '   Frame_Magic : constant Unsigned_32 := 16#4145_4753#; --  ASCII "AEGS"\n'
        "\n"
        "   Crc_Ok                : constant int := 0;\n"
        "   Crc_Err_Bad_Magic     : constant int := 1;\n"
        "   Crc_Err_Seq_Order     : constant int := 2;\n"
        "   Crc_Err_Mismatch      : constant int := 3;\n"
        "   Crc_Err_Unimplemented : constant int := -99;\n"
        "\n"
        "   type Telemetry_Wire_Frame is record\n"
        "      Magic        : Unsigned_32 := 0;\n"
        "      Sequence     : Unsigned_32 := 0;\n"
        "      Expected_Crc : Unsigned_32 := 0;\n"
        "      Reserved     : Unsigned_32 := 0;\n"
        "      Payload      : Payload_Array := [others => 0];\n"
        "   end record\n"
        "   with Convention => C, Size => 256, Alignment => 4;\n"
        "\n"
        "   for Telemetry_Wire_Frame use\n"
        "     record\n"
        "       Magic at 0 range 0 .. 31;\n"
        "       Sequence at 4 range 0 .. 31;\n"
        "       Expected_Crc at 8 range 0 .. 31;\n"
        "       Reserved at 12 range 0 .. 31;\n"
        "       Payload at 16 range 0 .. 127;\n"
        "     end record;\n"
        "\n"
        "   type Receiver_State is record\n"
        "      Last_Seq   : Unsigned_32 := 0;\n"
        "      Bad_Frames : Unsigned_32 := 0;\n"
        "   end record\n"
        "   with Convention => C, Size => 64, Alignment => 4;\n"
        "\n"
        "   for Receiver_State use\n"
        "     record\n"
        "       Last_Seq at 0 range 0 .. 31;\n"
        "       Bad_Frames at 4 range 0 .. 31;\n"
        "     end record;\n"
        "\n"
        "   procedure Verify_Wire_Frame\n"
        "     (State : in out Receiver_State; Frame : Telemetry_Wire_Frame; Status : out int)\n"
        "   with\n"
        "     Export        => True,\n"
        "     Convention    => C,\n"
        '     External_Name => "spark_verify_wire_frame",\n'
        "     Global        => null,\n"
        "     Always_Terminates,\n"
        "     Post          =>\n"
        "       Status /= Crc_Err_Unimplemented\n"
        "       and then (if Status = Crc_Ok\n"
        "                 then\n"
        "                   Frame.Magic = Frame_Magic\n"
        "                   and then Frame.Sequence > State'Old.Last_Seq\n"
        "                   and then State.Last_Seq = Frame.Sequence\n"
        "                   and then State.Bad_Frames = State'Old.Bad_Frames\n"
        "                 else State.Last_Seq = State'Old.Last_Seq);\n"
        "end Crc_Frame_Verifier;\n"
    )
    verifier_adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Crc_Frame_Verifier\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Verify_Wire_Frame\n"
        "     (State : in out Receiver_State; Frame : Telemetry_Wire_Frame; Status : out int)\n"
        "   is\n"
        "      pragma Unreferenced (Frame);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Check Magic, monotonic Sequence > State.Last_Seq,\n"
        "      --  and Compute_Crc32c (Frame.Payload) = Frame.Expected_Crc (saturating\n"
        "      --  State.Bad_Frames on error).\n"
        "      State.Bad_Frames := 0;\n"
        "      Status := Crc_Err_Unimplemented;\n"
        "   end Verify_Wire_Frame;\n"
        "\n"
        "end Crc_Frame_Verifier;\n"
    )
    crc_h = (
        "#pragma once\n"
        "\n"
        "#include <stddef.h>\n"
        "#include <stdint.h>\n"
        "\n"
        "#ifdef __cplusplus\n"
        'extern "C" {\n'
        "#endif\n"
        "\n"
        "static constexpr size_t CRC_PAYLOAD_BYTES = 16U;\n"
        "static constexpr uint32_t CRC_FRAME_MAGIC = 0x41454753U;\n"
        "\n"
        "enum crc_verify_status : int32_t {\n"
        "  CRC_OK = 0,\n"
        "  CRC_ERR_BAD_MAGIC = 1,\n"
        "  CRC_ERR_SEQ_ORDER = 2,\n"
        "  CRC_ERR_MISMATCH = 3,\n"
        "  CRC_ERR_UNIMPLEMENTED = -99,\n"
        "};\n"
        "\n"
        "struct telemetry_wire_frame {\n"
        "  uint32_t magic;\n"
        "  uint32_t sequence;\n"
        "  uint32_t expected_crc;\n"
        "  uint32_t reserved;\n"
        "  uint8_t payload[CRC_PAYLOAD_BYTES];\n"
        "};\n"
        "\n"
        "struct receiver_state {\n"
        "  uint32_t last_seq;\n"
        "  uint32_t bad_frames;\n"
        "};\n"
        "\n"
        'static_assert(sizeof(struct telemetry_wire_frame) == 32U, "frame size");\n'
        'static_assert(offsetof(struct telemetry_wire_frame, payload) == 16U, "offset");\n'
        'static_assert(sizeof(struct receiver_state) == 8U, "state size");\n'
        "\n"
        "[[nodiscard]] uint32_t c23_crc32c_u8_16(\n"
        "    const uint8_t data[CRC_PAYLOAD_BYTES]);\n"
        "\n"
        "void spark_verify_wire_frame(struct receiver_state* state,\n"
        "                             const struct telemetry_wire_frame* frame,\n"
        "                             int32_t* status);\n"
        "\n"
        "#ifdef __cplusplus\n"
        '}  // extern "C"\n'
        "#endif\n"
    )
    crc_c = (
        '#include "crc32c_driver.h"\n'
        "\n"
        "static constexpr uint32_t CRC32C_CASTAGNOLI_POLY = 0x82F63B78U;\n"
        "\n"
        "uint32_t c23_crc32c_u8_16(const uint8_t data[CRC_PAYLOAD_BYTES]) {\n"
        "  if (data == nullptr) {\n"
        "    return 0U;\n"
        "  }\n"
        "  // RED-PHASE STUB: Implement bitwise Castagnoli CRC-32C (init 0xFFFFFFFFU,\n"
        "  // reflected poly 0x82F63B78U, final XOR 0xFFFFFFFFU) over 16 bytes.\n"
        "  (void)CRC32C_CASTAGNOLI_POLY;\n"
        "  return 0U;\n"
        "}\n"
    )
    gtest_cpp = (
        "#include <gtest/gtest.h>\n"
        "\n"
        "#include <cstdint>\n"
        "\n"
        '#include "crc32c_driver.h"\n'
        "\n"
        "TEST(SparkCallingC23CrcTest, Tier1Crc32cNonTrivialAndValidFramePass) {\n"
        "  telemetry_wire_frame frame{};\n"
        "  frame.magic = CRC_FRAME_MAGIC;\n"
        "  frame.sequence = 1U;\n"
        "  for (size_t i = 0; i < CRC_PAYLOAD_BYTES; ++i) {\n"
        "    frame.payload[i] = static_cast<uint8_t>(i + 1U);\n"
        "  }\n"
        "  uint32_t const crc = c23_crc32c_u8_16(frame.payload);\n"
        "  EXPECT_NE(crc, 0U);\n"
        "  frame.expected_crc = crc;\n"
        "\n"
        "  receiver_state state{.last_seq = 0U, .bad_frames = 0U};\n"
        "  int32_t status = CRC_ERR_UNIMPLEMENTED;\n"
        "  spark_verify_wire_frame(&state, &frame, &status);\n"
        "  EXPECT_EQ(status, CRC_OK);\n"
        "  EXPECT_EQ(state.last_seq, 1U);\n"
        "  EXPECT_EQ(state.bad_frames, 0U);\n"
        "}\n"
        "\n"
        "TEST(SparkCallingC23CrcTest, Tier2SingleBitCorruptionDetected) {\n"
        "  telemetry_wire_frame frame{};\n"
        "  frame.magic = CRC_FRAME_MAGIC;\n"
        "  frame.sequence = 2U;\n"
        "  frame.payload[0] = 0xAAU;\n"
        "  frame.expected_crc = c23_crc32c_u8_16(frame.payload);\n"
        "  frame.payload[7] ^= 0x01U;  // Flip 1 bit in transit\n"
        "\n"
        "  receiver_state state{.last_seq = 1U, .bad_frames = 0U};\n"
        "  int32_t status = CRC_OK;\n"
        "  spark_verify_wire_frame(&state, &frame, &status);\n"
        "  EXPECT_EQ(status, CRC_ERR_MISMATCH);\n"
        "  EXPECT_EQ(state.last_seq, 1U);\n"
        "  EXPECT_EQ(state.bad_frames, 1U);\n"
        "}\n"
        "\n"
        "TEST(SparkCallingC23CrcTest, Tier3RejectsCorruptMagicHeader) {\n"
        "  telemetry_wire_frame frame{};\n"
        "  frame.magic = 0xDEADBEEFU;\n"
        "  frame.sequence = 3U;\n"
        "  frame.expected_crc = c23_crc32c_u8_16(frame.payload);\n"
        "\n"
        "  receiver_state state{.last_seq = 1U, .bad_frames = 0U};\n"
        "  int32_t status = CRC_OK;\n"
        "  spark_verify_wire_frame(&state, &frame, &status);\n"
        "  EXPECT_EQ(status, CRC_ERR_BAD_MAGIC);\n"
        "  EXPECT_EQ(state.bad_frames, 1U);\n"
        "}\n"
        "\n"
        "TEST(SparkCallingC23CrcTest, Tier4RejectsReplaySequenceAndSaturatesCounter) {\n"
        "  telemetry_wire_frame frame{};\n"
        "  frame.magic = CRC_FRAME_MAGIC;\n"
        "  frame.sequence = 5U;\n"
        "  frame.expected_crc = c23_crc32c_u8_16(frame.payload);\n"
        "\n"
        "  receiver_state state{.last_seq = 5U, .bad_frames = 0xFFFF'FFFFU};\n"
        "  int32_t status = CRC_OK;\n"
        "  spark_verify_wire_frame(&state, &frame, &status);\n"
        "  EXPECT_EQ(status, CRC_ERR_SEQ_ORDER);\n"
        "  EXPECT_EQ(state.bad_frames, 0xFFFF'FFFFU);\n"
        "}\n"
    )
    cmake = render_polyglot_cmake(
        project_name="Practice10SparkCallingC23Crc",
        c23_sources=["c_src/crc32c_driver.c"],
        cpp23_sources=[],
        gtest_sources=["tests/test_crc_driver.cpp"],
        include_dirs=["c_src"],
    )
    return CurriculumModule(
        module_id="10",
        order=10,
        slug="10_spark_calling_c23_crc_driver",
        title="SPARK Importing ISO C23 CRC-32C Leaf Driver via SPARK_Mode => Off Body",
        track="spark-c23",
        prefix="CRC32C",
        assurance_tier="Gold",
        ada_unit_names=("Crc_C23_Binding", "Crc_Frame_Verifier"),
        scenario_summary=(
            "Safety-island sensor frame verifier keeping 95% of protocol validation "
            "in Gold-proved `SPARK_Mode => On` while delegating Castagnoli CRC-32C "
            "computation to a pure ISO C23 leaf primitive behind a thin `SPARK_Mode => Off` body."
        ),
        spark_focus=(
            "Isolating `Import => True, Convention => C` inside a thin `SPARK_Mode => Off` "
            "`.adb` body while declaring truthful `Global => null, Always_Terminates` "
            "contracts on the `SPARK_Mode => On` `.ads` specification (`SPARK UG 7.4.7`)."
        ),
        common_trap=(
            "Marking the `.ads` package specification `SPARK_Mode => Off` (which "
            "poisons every SPARK caller!) instead of keeping `.ads` `SPARK_Mode => On` "
            "and restricting `SPARK_Mode => Off` strictly to `crc_c23_binding.adb`."
        ),
        ug_citations=(
            "Ch. 4 Mixing SPARK Code and Ada/C Code (`SPARK_Mode => Off` body boundary): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/spark_mode.html#mixing-spark-code-and-ada-code",
            "Sec. 7.4.7 Writing Contracts on Imported Subprograms (`Global`, `Always_Terminates`): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_subprogram_contracts.html#writing-contracts-on-imported-subprograms",
        ),
        rm_citations=(
            "SPARK RM Sec. 14.20 Interface to Other Languages (Annex B): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/the-standard-library.html#interface-to-other-languages-annex-b",
        ),
        requirements=(
            RequirementItem(
                req_id="CRC32C-REQ-001",
                summary="Implement Castagnoli CRC-32C (`0x82F63B78U`) over 16 bytes in ISO C23 (`c23_crc32c_u8_16`).",
                verification="Clang 23 `-std=c23 -Werror` + Tier 1 & Tier 2 bit-flip tests",
            ),
            RequirementItem(
                req_id="CRC32C-REQ-002",
                summary="Keep `Crc_C23_Binding` `.ads` in `SPARK_Mode => On` and `.adb` in `SPARK_Mode => Off`.",
                verification="`spark-practice verify` contract hygiene gate + `gnatprove`",
            ),
            RequirementItem(
                req_id="CRC32C-REQ-003",
                summary="Verify `Magic = Frame_Magic`, `Sequence > Last_Seq`, and `Compute_Crc32c (Payload) = Expected_Crc`.",
                verification="Gold `Post` + Tiers 1-4 GoogleTest suite",
            ),
            RequirementItem(
                req_id="CRC32C-REQ-004",
                summary="Saturate `State.Bad_Frames` at `Unsigned_32'Last` on any rejected frame without advancing `Last_Seq`.",
                verification="Gold `Post` + Tier 4 saturation test",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="C Import Boundary",
                c_cpp_python_view='`extern "C" uint32_t fn(const uint8_t[16]);`',
                ada2022_spark_idiom="`.ads` `SPARK_Mode => On` + `.adb` `SPARK_Mode => Off` `Import => C`",
                safety_guarantee="Callers remain 100% formally provable via spec contracts.",
            ),
            SyntaxDeltaRow(
                concept="Modular Saturating Increment",
                c_cpp_python_view="`if (cnt < UINT32_MAX) ++cnt;`",
                ada2022_spark_idiom="`if State.Bad_Frames < Unsigned_32'Last then @ + 1`",
                safety_guarantee="Prevents wrap-around to `0` on sustained error storms.",
            ),
        ),
        primer_notes=(
            "Implement `c23_crc32c_u8_16` in `c_src/crc32c_driver.c` AND `Verify_Wire_Frame` in `src/crc_frame_verifier.adb`.",
            "`src/crc_c23_binding.ads` and `.adb` already demonstrate the canonical thin `SPARK_Mode => Off` import wrapper.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/crc_c23_binding.ads", content=binding_ads),
            ExerciseFile(relative_path="src/crc_c23_binding.adb", content=binding_adb),
            ExerciseFile(
                relative_path="src/crc_frame_verifier.ads", content=verifier_ads
            ),
            ExerciseFile(
                relative_path="src/crc_frame_verifier.adb", content=verifier_adb
            ),
            ExerciseFile(relative_path="c_src/crc32c_driver.h", content=crc_h),
            ExerciseFile(relative_path="c_src/crc32c_driver.c", content=crc_c),
            ExerciseFile(relative_path="tests/test_crc_driver.cpp", content=gtest_cpp),
            ExerciseFile(relative_path="CMakeLists.txt", content=cmake),
        ),
    )


def _module_11() -> CurriculumModule:
    """Build Module 11: ISO C++23 RAII + std::expected Bridge to SPARK Library.

    Returns:
        Module 11 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces;   use Interfaces;\n"
        "with Interfaces.C; use Interfaces.C;\n"
        "\n"
        "package Trajectory_Gate\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Max_Speed_Mps      : constant := 40.0;\n"
        "   Max_Curvature_Inv  : constant := 0.50;\n"
        "   Max_Lat_Accel_Mps2 : constant := 8.0;\n"
        "\n"
        "   subtype Speed_Scalar is C_float range 0.0 .. Max_Speed_Mps;\n"
        "   subtype Curvature_Scalar is C_float range -Max_Curvature_Inv .. Max_Curvature_Inv;\n"
        "   subtype Lat_Accel_Limit is C_float range 0.5 .. Max_Lat_Accel_Mps2;\n"
        "\n"
        "   Traj_Ok                : constant int := 0;\n"
        "   Traj_Err_Non_Finite    : constant int := 1;\n"
        "   Traj_Err_Speed_Bounds  : constant int := 2;\n"
        "   Traj_Err_Lateral_Accel : constant int := 3;\n"
        "   Traj_Err_Latched       : constant int := 4;\n"
        "   Traj_Err_Unimplemented : constant int := -99;\n"
        "\n"
        "   type Raw_Waypoint is record\n"
        "      Target_Speed_Mps : C_float := 0.0;\n"
        "      Curvature_Inv_M  : C_float := 0.0;\n"
        "   end record\n"
        "   with Convention => C, Size => 64, Alignment => 4;\n"
        "\n"
        "   for Raw_Waypoint use\n"
        "     record\n"
        "       Target_Speed_Mps at 0 range 0 .. 31;\n"
        "       Curvature_Inv_M at 4 range 0 .. 31;\n"
        "     end record;\n"
        "\n"
        "   type Controller_Context is record\n"
        "      Max_Lat_Accel : Lat_Accel_Limit := 6.0;\n"
        "      Latched       : Unsigned_32 := 0;\n"
        "   end record\n"
        "   with Convention => C, Size => 64, Alignment => 4;\n"
        "\n"
        "   for Controller_Context use\n"
        "     record\n"
        "       Max_Lat_Accel at 0 range 0 .. 31;\n"
        "       Latched at 4 range 0 .. 31;\n"
        "     end record;\n"
        "\n"
        "   procedure Validate_Waypoint_Core\n"
        "     (Ctx        : in out Controller_Context;\n"
        "      Speed      : Speed_Scalar;\n"
        "      Curvature  : Curvature_Scalar;\n"
        "      Safe_Speed : out Speed_Scalar;\n"
        "      Status     : out int)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       Status /= Traj_Err_Unimplemented\n"
        "       and then Ctx.Max_Lat_Accel = Ctx'Old.Max_Lat_Accel\n"
        "       and then (if Status = Traj_Ok\n"
        "                 then Ctx.Latched = 0 and then Safe_Speed = Speed\n"
        "                 else Ctx.Latched /= 0 and then Safe_Speed = 0.0);\n"
        "\n"
        "   procedure Spark_Eval_Waypoint\n"
        "     (Ctx        : in out Controller_Context;\n"
        "      Wp         : Raw_Waypoint;\n"
        "      Safe_Speed : out C_float;\n"
        "      Status     : out int)\n"
        "   with\n"
        "     Export              => True,\n"
        "     Convention          => C,\n"
        '     External_Name       => "spark_eval_waypoint",\n'
        "     --  SAFETY: Zero-Trust C++23 FFI boundary; Ctx and Wp are validated\n"
        "     --  via 'Valid_Scalars before constrained subtype conversion.\n"
        "     Potentially_Invalid => (Ctx, Wp),\n"
        "     Global              => null,\n"
        "     Always_Terminates,\n"
        "     Post                => Status /= Traj_Err_Unimplemented;\n"
        "end Trajectory_Gate;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Trajectory_Gate\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Validate_Waypoint_Core\n"
        "     (Ctx        : in out Controller_Context;\n"
        "      Speed      : Speed_Scalar;\n"
        "      Curvature  : Curvature_Scalar;\n"
        "      Safe_Speed : out Speed_Scalar;\n"
        "      Status     : out int)\n"
        "   is\n"
        "      pragma Unreferenced (Speed, Curvature);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Check Latched, verify Speed * Speed * abs (Curvature)\n"
        "      --  <= Ctx.Max_Lat_Accel, and latch Ctx.Latched := 1 on violation.\n"
        "      Ctx.Latched := 0;\n"
        "      Safe_Speed := 0.0;\n"
        "      Status := Traj_Err_Unimplemented;\n"
        "   end Validate_Waypoint_Core;\n"
        "\n"
        "   procedure Spark_Eval_Waypoint\n"
        "     (Ctx        : in out Controller_Context;\n"
        "      Wp         : Raw_Waypoint;\n"
        "      Safe_Speed : out C_float;\n"
        "      Status     : out int)\n"
        "   is\n"
        "      pragma Unreferenced (Wp);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Check Ctx'Valid_Scalars, Ctx.Latched, Wp'Valid_Scalars,\n"
        "      --  and subtype ranges before delegating to Validate_Waypoint_Core.\n"
        "      Ctx.Latched := 0;\n"
        "      Safe_Speed := 0.0;\n"
        "      Status := Traj_Err_Unimplemented;\n"
        "   end Spark_Eval_Waypoint;\n"
        "\n"
        "end Trajectory_Gate;\n"
    )
    abi_h = (
        "#pragma once\n"
        "\n"
        "#include <stddef.h>\n"
        "#include <stdint.h>\n"
        "\n"
        "#ifdef __cplusplus\n"
        'extern "C" {\n'
        "#endif\n"
        "\n"
        "struct spark_raw_waypoint {\n"
        "  float target_speed_mps;\n"
        "  float curvature_inv_m;\n"
        "};\n"
        "\n"
        "struct spark_controller_context {\n"
        "  float max_lat_accel;\n"
        "  uint32_t latched;\n"
        "};\n"
        "\n"
        'static_assert(sizeof(struct spark_raw_waypoint) == 8U, "waypoint ABI");\n'
        'static_assert(sizeof(struct spark_controller_context) == 8U, "ctx ABI");\n'
        'static_assert(offsetof(struct spark_controller_context, latched) == 4U, "off");\n'
        "\n"
        "void spark_eval_waypoint(struct spark_controller_context* ctx,\n"
        "                         const struct spark_raw_waypoint* wp,\n"
        "                         float* safe_speed, int32_t* status);\n"
        "\n"
        "#ifdef __cplusplus\n"
        '}  // extern "C"\n'
        "#endif\n"
    )
    cpp_hpp = (
        "#pragma once\n"
        "\n"
        "#include <cstdint>\n"
        "#include <expected>\n"
        "#include <span>\n"
        "\n"
        '#include "trajectory_gate_abi.h"\n'
        "\n"
        "namespace aegis::av {\n"
        "\n"
        "enum class TrajectoryError : int32_t {\n"
        "  kNonFiniteInput = 1,\n"
        "  kSpeedOutOfBounds = 2,\n"
        "  kLateralAccelExceeded = 3,\n"
        "  kFaultLatched = 4,\n"
        "  kEmptyHorizon = 5,\n"
        "  kUnimplemented = -99,\n"
        "};\n"
        "\n"
        "struct HorizonSummary {\n"
        "  float max_approved_speed_mps;\n"
        "  uint32_t approved_count;\n"
        "};\n"
        "\n"
        "class SparkTrajectoryController {\n"
        " public:\n"
        "  explicit SparkTrajectoryController(float max_lat_accel_mps2) noexcept;\n"
        "  SparkTrajectoryController(const SparkTrajectoryController&) = delete;\n"
        "  SparkTrajectoryController& operator=(const SparkTrajectoryController&) =\n"
        "      delete;\n"
        "  SparkTrajectoryController(SparkTrajectoryController&&) noexcept = default;\n"
        "  SparkTrajectoryController& operator=(SparkTrajectoryController&&) noexcept =\n"
        "      default;\n"
        "  ~SparkTrajectoryController() = default;\n"
        "\n"
        "  [[nodiscard]] std::expected<HorizonSummary, TrajectoryError> EvaluateHorizon(\n"
        "      std::span<const spark_raw_waypoint> waypoints) noexcept;\n"
        "\n"
        "  [[nodiscard]] bool IsLatched() const noexcept;\n"
        "\n"
        " private:\n"
        "  spark_controller_context ctx_{};\n"
        "};\n"
        "\n"
        "}  // namespace aegis::av\n"
    )
    cpp_cpp = (
        '#include "trajectory_controller.hpp"\n'
        "\n"
        "namespace aegis::av {\n"
        "\n"
        "SparkTrajectoryController::SparkTrajectoryController(\n"
        "    float max_lat_accel_mps2) noexcept\n"
        "    : ctx_{.max_lat_accel = max_lat_accel_mps2, .latched = 0U} {}\n"
        "\n"
        "std::expected<HorizonSummary, TrajectoryError>\n"
        "SparkTrajectoryController::EvaluateHorizon(\n"
        "    std::span<const spark_raw_waypoint> waypoints) noexcept {\n"
        "  // RED-PHASE STUB: Reject empty span with kEmptyHorizon, otherwise evaluate\n"
        "  // each waypoint via spark_eval_waypoint without exceptions or RTTI.\n"
        "  (void)waypoints;\n"
        "  return std::unexpected(TrajectoryError::kUnimplemented);\n"
        "}\n"
        "\n"
        "bool SparkTrajectoryController::IsLatched() const noexcept {\n"
        "  return ctx_.latched != 0U;\n"
        "}\n"
        "\n"
        "}  // namespace aegis::av\n"
    )
    gtest_cpp = (
        "#include <gtest/gtest.h>\n"
        "\n"
        "#include <array>\n"
        "#include <limits>\n"
        "\n"
        '#include "trajectory_controller.hpp"\n'
        "\n"
        "using aegis::av::SparkTrajectoryController;\n"
        "using aegis::av::TrajectoryError;\n"
        "\n"
        "TEST(Cpp23SparkTrajectoryBridgeTest, Tier1NominalHorizonApproved) {\n"
        "  SparkTrajectoryController ctrl(6.0F);\n"
        "  std::array<spark_raw_waypoint, 3> const horizon{{\n"
        "      {.target_speed_mps = 10.0F, .curvature_inv_m = 0.02F},\n"
        "      {.target_speed_mps = 15.0F, .curvature_inv_m = 0.02F},\n"
        "      {.target_speed_mps = 12.0F, .curvature_inv_m = -0.01F},\n"
        "  }};\n"
        "  auto const res = ctrl.EvaluateHorizon(horizon);\n"
        "  ASSERT_TRUE(res.has_value());\n"
        "  EXPECT_EQ(res->approved_count, 3U);\n"
        "  EXPECT_FLOAT_EQ(res->max_approved_speed_mps, 15.0F);\n"
        "  EXPECT_FALSE(ctrl.IsLatched());\n"
        "}\n"
        "\n"
        "TEST(Cpp23SparkTrajectoryBridgeTest, Tier2EmptySpanAndExactLateralGBound) {\n"
        "  SparkTrajectoryController ctrl(6.0F);\n"
        "  auto const empty_res =\n"
        "      ctrl.EvaluateHorizon(std::span<const spark_raw_waypoint>{});\n"
        "  ASSERT_FALSE(empty_res.has_value());\n"
        "  EXPECT_EQ(empty_res.error(), TrajectoryError::kEmptyHorizon);\n"
        "\n"
        "  std::array<spark_raw_waypoint, 1> const exact{{\n"
        "      {.target_speed_mps = 20.0F, .curvature_inv_m = 0.015F},  // 400*0.015 = 6.0\n"
        "  }};\n"
        "  auto const ok_res = ctrl.EvaluateHorizon(exact);\n"
        "  ASSERT_TRUE(ok_res.has_value());\n"
        "  EXPECT_FLOAT_EQ(ok_res->max_approved_speed_mps, 20.0F);\n"
        "}\n"
        "\n"
        "TEST(Cpp23SparkTrajectoryBridgeTest, Tier3LateralAccelViolationLatches) {\n"
        "  SparkTrajectoryController ctrl(6.0F);\n"
        "  std::array<spark_raw_waypoint, 2> const sharp_turn{{\n"
        "      {.target_speed_mps = 10.0F, .curvature_inv_m = 0.01F},\n"
        "      {.target_speed_mps = 25.0F, .curvature_inv_m = 0.02F},  // 625*0.02 = 12.5 > 6\n"
        "  }};\n"
        "  auto const res = ctrl.EvaluateHorizon(sharp_turn);\n"
        "  ASSERT_FALSE(res.has_value());\n"
        "  EXPECT_EQ(res.error(), TrajectoryError::kLateralAccelExceeded);\n"
        "  EXPECT_TRUE(ctrl.IsLatched());\n"
        "\n"
        "  std::array<spark_raw_waypoint, 1> const gentle{{\n"
        "      {.target_speed_mps = 5.0F, .curvature_inv_m = 0.0F},\n"
        "  }};\n"
        "  auto const after = ctrl.EvaluateHorizon(gentle);\n"
        "  ASSERT_FALSE(after.has_value());\n"
        "  EXPECT_EQ(after.error(), TrajectoryError::kFaultLatched);\n"
        "}\n"
        "\n"
        "TEST(Cpp23SparkTrajectoryBridgeTest, Tier4NanWaypointRejectedCleanly) {\n"
        "  SparkTrajectoryController ctrl(6.0F);\n"
        "  std::array<spark_raw_waypoint, 1> const corrupted{{\n"
        "      {.target_speed_mps = std::numeric_limits<float>::quiet_NaN(),\n"
        "       .curvature_inv_m = 0.0F},\n"
        "  }};\n"
        "  auto const res = ctrl.EvaluateHorizon(corrupted);\n"
        "  ASSERT_FALSE(res.has_value());\n"
        "  EXPECT_EQ(res.error(), TrajectoryError::kNonFiniteInput);\n"
        "  EXPECT_TRUE(ctrl.IsLatched());\n"
        "}\n"
    )
    cmake = render_polyglot_cmake(
        project_name="Practice11Cpp23SparkBridge",
        c23_sources=[],
        cpp23_sources=["cpp_src/trajectory_controller.cpp"],
        gtest_sources=["tests/test_trajectory_bridge.cpp"],
        include_dirs=["include", "cpp_src"],
    )
    return CurriculumModule(
        module_id="11",
        order=11,
        slug="11_cpp23_raii_expected_spark_bridge",
        title="ISO C++23 RAII & std::expected Facade Wrapping Stand-Alone SPARK Library",
        track="spark-cpp23",
        prefix="CPP23",
        assurance_tier="Gold",
        ada_unit_names=("Trajectory_Gate",),
        scenario_summary=(
            "ISO C++23 autonomous vehicle horizon evaluator (`-fno-exceptions -fno-rtti`) "
            "wrapping a Stand-Alone Gold-proved SPARK lateral-acceleration safety library "
            '(`Library_Auto_Init => "True"`) behind `std::span` and `std::expected`.'
        ),
        spark_focus=(
            "Stand-Alone SPARK library auto-elaboration (`Library_Auto_Init`), bounded "
            "quadratic lateral-acceleration AoRTE (`v^2 * |k| <= 40^2 * 0.5 = 800.0`, "
            "zero float overflow!), and C++23 `std::expected` without exceptions."
        ),
        common_trap=(
            "Calling throwing `std::expected::value()` under `-fno-exceptions` (which "
            "fails compilation or aborts!) instead of checking `if (res)` / `*res`, "
            "or forgetting `Speed * Speed` overflow bounds if `Speed` were unconstrained."
        ),
        ug_citations=(
            "Sec. 5.1.3 Data Validity & Sec. 5.5.5 `Potentially_Invalid`: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid",
        ),
        rm_citations=(
            "SPARK RM Sec. 14.20 Interface to Other Languages (Annex B): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/the-standard-library.html#interface-to-other-languages-annex-b",
        ),
        requirements=(
            RequirementItem(
                req_id="CPP23-REQ-001",
                summary="Prove `Speed * Speed * abs (Curvature)` overflow-freedom and enforce `<= Max_Lat_Accel` in SPARK.",
                verification="Silver float AoRTE + Gold `Post` + Tier 1 & Tier 2 tests",
            ),
            RequirementItem(
                req_id="CPP23-REQ-002",
                summary="Reject `NaN`/`±Inf` with `Traj_Err_Non_Finite` (`1`) and out-of-range speed/curvature with `Traj_Err_Speed_Bounds` (`2`), latching `Ctx.Latched := 1`.",
                verification="`Potentially_Invalid` VC + Tier 4 test",
            ),
            RequirementItem(
                req_id="CPP23-REQ-003",
                summary="Compile `SparkTrajectoryController` under `-std=c++23 -fno-exceptions -fno-rtti` accepting `std::span` by value.",
                verification="Clang++ 23 `-fno-exceptions -fno-rtti -Werror`",
            ),
            RequirementItem(
                req_id="CPP23-REQ-004",
                summary="Return `std::unexpected(TrajectoryError::kEmptyHorizon)` on empty span and map SPARK status codes cleanly.",
                verification="Tiers 1-4 GoogleTest suite",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Error Propagation",
                c_cpp_python_view="C++23 `std::expected<T, E>` (`-fno-exceptions`)",
                ada2022_spark_idiom="Explicit `Status : out int` + Gold `Post` contract",
                safety_guarantee='Zero stack unwinding across `extern "C"` FFI boundary.',
            ),
            SyntaxDeltaRow(
                concept="Non-Owning View",
                c_cpp_python_view="`std::span<const spark_raw_waypoint>`",
                ada2022_spark_idiom="Element-by-element zero-copy `Convention => C` record pass",
                safety_guarantee="Zero heap allocation across entire trajectory horizon.",
            ),
        ),
        primer_notes=(
            "Implement `Validate_Waypoint_Core` & `Spark_Eval_Waypoint` in `src/trajectory_gate.adb`, plus `EvaluateHorizon` in `cpp_src/trajectory_controller.cpp`.",
            "In `Spark_Eval_Waypoint`: check `not Ctx'Valid_Scalars` first (reset `Ctx := (Max_Lat_Accel => 6.0, Latched => 1)` and return `Traj_Err_Non_Finite`), then `Ctx.Latched /= 0` (`Traj_Err_Latched`), then `not Wp'Valid_Scalars` (`Traj_Err_Non_Finite`), then `Wp.Target_Speed_Mps in Speed_Scalar and then Wp.Curvature_Inv_M in Curvature_Scalar` (`Traj_Err_Speed_Bounds`).",
        ),
        source_files=(
            ExerciseFile(relative_path="src/trajectory_gate.ads", content=ads),
            ExerciseFile(relative_path="src/trajectory_gate.adb", content=adb),
            ExerciseFile(relative_path="include/trajectory_gate_abi.h", content=abi_h),
            ExerciseFile(
                relative_path="cpp_src/trajectory_controller.hpp", content=cpp_hpp
            ),
            ExerciseFile(
                relative_path="cpp_src/trajectory_controller.cpp", content=cpp_cpp
            ),
            ExerciseFile(
                relative_path="tests/test_trajectory_bridge.cpp", content=gtest_cpp
            ),
            ExerciseFile(relative_path="CMakeLists.txt", content=cmake),
        ),
    )


def _module_12() -> CurriculumModule:
    """Build Module 12: Tri-Language Zero-Copy C23 -> SPARK -> C++23 Pipeline.

    Returns:
        Module 12 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces;   use Interfaces;\n"
        "with Interfaces.C; use Interfaces.C;\n"
        "\n"
        "package Braking_Envelope_Gate\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Max_Telemetry_Age_Ns : constant Unsigned_64 := 10_000_000; --  10 ms\n"
        "   Max_Ego_Speed_Mps    : constant := 50.0;\n"
        "   Max_Obstacle_Gap_M   : constant := 500.0;\n"
        "   Min_Decel_Mps2       : constant := 1.0;\n"
        "   Max_Decel_Mps2       : constant := 12.0;\n"
        "\n"
        "   subtype Ego_Speed_Scalar is C_float range 0.0 .. Max_Ego_Speed_Mps;\n"
        "   subtype Gap_Scalar is C_float range 0.0 .. Max_Obstacle_Gap_M;\n"
        "   subtype Decel_Limit is C_float range Min_Decel_Mps2 .. Max_Decel_Mps2;\n"
        "\n"
        "   Pipe_Ok                    : constant int := 0;\n"
        "   Pipe_Err_Non_Finite        : constant int := 1;\n"
        "   Pipe_Err_Out_Of_Range      : constant int := 2;\n"
        "   Pipe_Err_Stale_Frame       : constant int := 3;\n"
        "   Pipe_Err_Stopping_Envelope : constant int := 4;\n"
        "   Pipe_Err_Latched_Estop     : constant int := 5;\n"
        "   Pipe_Err_Unimplemented     : constant int := -99;\n"
        "\n"
        "   type Padding_Bytes is array (0 .. 35) of Unsigned_8\n"
        "   with Convention => C, Size => 288, Alignment => 1;\n"
        "\n"
        "   --  64-byte cache-line-sized zero-copy telemetry frame matching C23 alignas(64)\n"
        "   type Telemetry_Frame_64 is record\n"
        "      Timestamp_Ns    : Unsigned_64 := 0;\n"
        "      Sequence_Id     : Unsigned_32 := 0;\n"
        "      Ego_Speed_Mps   : C_float := 0.0;\n"
        "      Obstacle_Gap_M  : C_float := 0.0;\n"
        "      Requested_Accel : C_float := 0.0;\n"
        "      Max_Brake_Decel : C_float := 8.0;\n"
        "      Pad             : Padding_Bytes := [others => 0];\n"
        "   end record\n"
        "   with Convention => C, Size => 512, Alignment => 64;\n"
        "\n"
        "   for Telemetry_Frame_64 use\n"
        "     record\n"
        "       Timestamp_Ns at 0 range 0 .. 63;\n"
        "       Sequence_Id at 8 range 0 .. 31;\n"
        "       Ego_Speed_Mps at 12 range 0 .. 31;\n"
        "       Obstacle_Gap_M at 16 range 0 .. 31;\n"
        "       Requested_Accel at 20 range 0 .. 31;\n"
        "       Max_Brake_Decel at 24 range 0 .. 31;\n"
        "       Pad at 28 range 0 .. 287;\n"
        "     end record;\n"
        "\n"
        "   type Supervisor_State is record\n"
        "      Estop_Latched   : Unsigned_32 := 0;\n"
        "      Processed_Count : Unsigned_32 := 0;\n"
        "   end record\n"
        "   with Convention => C, Size => 64, Alignment => 4;\n"
        "\n"
        "   for Supervisor_State use\n"
        "     record\n"
        "       Estop_Latched at 0 range 0 .. 31;\n"
        "       Processed_Count at 4 range 0 .. 31;\n"
        "     end record;\n"
        "\n"
        "   procedure Evaluate_Kinematic_Envelope\n"
        "     (Sup        : in out Supervisor_State;\n"
        "      Frame_Ns   : Unsigned_64;\n"
        "      Now_Ns     : Unsigned_64;\n"
        "      Speed      : Ego_Speed_Scalar;\n"
        "      Gap        : Gap_Scalar;\n"
        "      Req_Accel  : Decel_Limit;\n"
        "      Max_Decel  : Decel_Limit;\n"
        "      Safe_Accel : out C_float;\n"
        "      Status     : out int)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       Status /= Pipe_Err_Unimplemented\n"
        "       and then (if Status = Pipe_Ok\n"
        "                 then\n"
        "                   Sup.Estop_Latched = 0\n"
        "                   and then Safe_Accel = Req_Accel\n"
        "                   and then Speed * Speed <= 2.0 * Max_Decel * Gap\n"
        "                 else Sup.Estop_Latched /= 0 and then Safe_Accel = -Max_Decel);\n"
        "\n"
        "   procedure Spark_Supervise_Frame\n"
        "     (Sup        : in out Supervisor_State;\n"
        "      Frame      : Telemetry_Frame_64;\n"
        "      Now_Ns     : Unsigned_64;\n"
        "      Safe_Accel : out C_float;\n"
        "      Status     : out int)\n"
        "   with\n"
        "     Export              => True,\n"
        "     Convention          => C,\n"
        '     External_Name       => "spark_supervise_frame",\n'
        "     --  SAFETY: Zero-Trust C23/C++23 FFI boundary; Sup and Frame reside\n"
        "     --  in caller memory and Frame scalars are validated via 'Valid_Scalars.\n"
        "     Potentially_Invalid => (Sup, Frame),\n"
        "     Global              => null,\n"
        "     Always_Terminates,\n"
        "     Post                => Status /= Pipe_Err_Unimplemented;\n"
        "end Braking_Envelope_Gate;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Braking_Envelope_Gate\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Evaluate_Kinematic_Envelope\n"
        "     (Sup        : in out Supervisor_State;\n"
        "      Frame_Ns   : Unsigned_64;\n"
        "      Now_Ns     : Unsigned_64;\n"
        "      Speed      : Ego_Speed_Scalar;\n"
        "      Gap        : Gap_Scalar;\n"
        "      Req_Accel  : Decel_Limit;\n"
        "      Max_Decel  : Decel_Limit;\n"
        "      Safe_Accel : out C_float;\n"
        "      Status     : out int)\n"
        "   is\n"
        "      pragma Unreferenced (Frame_Ns, Now_Ns, Speed, Gap, Req_Accel);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Verify latch, 10 ms freshness, and kinematic\n"
        "      --  stopping-distance invariant Speed^2 <= 2.0 * Max_Decel * Gap.\n"
        "      Sup.Processed_Count := 0;\n"
        "      Safe_Accel := -Max_Decel;\n"
        "      Status := Pipe_Err_Unimplemented;\n"
        "   end Evaluate_Kinematic_Envelope;\n"
        "\n"
        "   procedure Spark_Supervise_Frame\n"
        "     (Sup        : in out Supervisor_State;\n"
        "      Frame      : Telemetry_Frame_64;\n"
        "      Now_Ns     : Unsigned_64;\n"
        "      Safe_Accel : out C_float;\n"
        "      Status     : out int)\n"
        "   is\n"
        "      pragma Unreferenced (Frame, Now_Ns);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Check Estop_Latched, Frame'Valid_Scalars, and\n"
        "      --  subtype ranges before delegating to Evaluate_Kinematic_Envelope.\n"
        "      Sup.Processed_Count := 0;\n"
        "      Safe_Accel := -Max_Decel_Mps2;\n"
        "      Status := Pipe_Err_Unimplemented;\n"
        "   end Spark_Supervise_Frame;\n"
        "\n"
        "end Braking_Envelope_Gate;\n"
    )
    c23_h = (
        "#pragma once\n"
        "\n"
        "#include <stddef.h>\n"
        "#include <stdint.h>\n"
        "\n"
        "#ifdef __cplusplus\n"
        'extern "C" {\n'
        "#endif\n"
        "\n"
        "static constexpr size_t PIPE_RING_CAPACITY = 8U;\n"
        "\n"
        "enum pipe_status : int32_t {\n"
        "  PIPE_OK = 0,\n"
        "  PIPE_ERR_NON_FINITE = 1,\n"
        "  PIPE_ERR_OUT_OF_RANGE = 2,\n"
        "  PIPE_ERR_STALE_FRAME = 3,\n"
        "  PIPE_ERR_STOPPING_ENVELOPE = 4,\n"
        "  PIPE_ERR_LATCHED_ESTOP = 5,\n"
        "  PIPE_ERR_RING_EMPTY = 6,\n"
        "  PIPE_ERR_RING_FULL = 7,\n"
        "  PIPE_ERR_UNIMPLEMENTED = -99,\n"
        "};\n"
        "\n"
        "struct pipe_telemetry_frame_64 {\n"
        "  alignas(64) uint64_t timestamp_ns;\n"
        "  uint32_t sequence_id;\n"
        "  float ego_speed_mps;\n"
        "  float obstacle_gap_m;\n"
        "  float requested_accel;\n"
        "  float max_brake_decel;\n"
        "  uint8_t pad[36];\n"
        "};\n"
        "\n"
        "struct spark_supervisor_state {\n"
        "  uint32_t estop_latched;\n"
        "  uint32_t processed_count;\n"
        "};\n"
        "\n"
        "struct pipe_frame_ring {\n"
        "  size_t head;\n"
        "  size_t tail;\n"
        "  size_t count;\n"
        "  alignas(64) struct pipe_telemetry_frame_64 slots[PIPE_RING_CAPACITY];\n"
        "};\n"
        "\n"
        'static_assert(sizeof(struct pipe_telemetry_frame_64) == 64U, "64B cache line");\n'
        'static_assert(alignof(struct pipe_telemetry_frame_64) == 64U, "64B align");\n'
        "static_assert(offsetof(struct pipe_telemetry_frame_64, obstacle_gap_m) == 16U,\n"
        '              "obstacle_gap_m offset");\n'
        'static_assert(sizeof(struct spark_supervisor_state) == 8U, "supervisor ABI");\n'
        "\n"
        "void pipe_ring_init(struct pipe_frame_ring* ring);\n"
        "\n"
        "[[nodiscard]] bool pipe_ring_push(\n"
        "    struct pipe_frame_ring* ring,\n"
        "    const struct pipe_telemetry_frame_64* frame);\n"
        "\n"
        "[[nodiscard]] const struct pipe_telemetry_frame_64* pipe_ring_peek(\n"
        "    const struct pipe_frame_ring* ring);\n"
        "\n"
        "void pipe_ring_pop_commit(struct pipe_frame_ring* ring);\n"
        "\n"
        "void spark_supervise_frame(struct spark_supervisor_state* sup,\n"
        "                           const struct pipe_telemetry_frame_64* frame,\n"
        "                           uint64_t now_ns, float* safe_accel,\n"
        "                           int32_t* status);\n"
        "\n"
        "#ifdef __cplusplus\n"
        '}  // extern "C"\n'
        "#endif\n"
    )
    c23_c = (
        '#include "telemetry_ring.h"\n'
        "\n"
        "#include <stdckdint.h>\n"
        "\n"
        "void pipe_ring_init(struct pipe_frame_ring* ring) {\n"
        "  if (ring == nullptr) {\n"
        "    return;\n"
        "  }\n"
        "  *ring = (struct pipe_frame_ring){};\n"
        "}\n"
        "\n"
        "bool pipe_ring_push(struct pipe_frame_ring* ring,\n"
        "                    const struct pipe_telemetry_frame_64* frame) {\n"
        "  // RED-PHASE STUB: Enqueue 64B frame without heap allocation.\n"
        "  (void)ring;\n"
        "  (void)frame;\n"
        "  return false;\n"
        "}\n"
        "\n"
        "const struct pipe_telemetry_frame_64* pipe_ring_peek(\n"
        "    const struct pipe_frame_ring* ring) {\n"
        "  // RED-PHASE STUB: Return zero-copy pointer to oldest slot or nullptr.\n"
        "  (void)ring;\n"
        "  return nullptr;\n"
        "}\n"
        "\n"
        "void pipe_ring_pop_commit(struct pipe_frame_ring* ring) {\n"
        "  // RED-PHASE STUB: Advance head modulo PIPE_RING_CAPACITY and decrement count.\n"
        "  (void)ring;\n"
        "}\n"
    )
    cpp_hpp = (
        "#pragma once\n"
        "\n"
        "#include <cstdint>\n"
        "#include <expected>\n"
        "\n"
        '#include "telemetry_ring.h"\n'
        "\n"
        "namespace aegis::pipeline {\n"
        "\n"
        "struct ActuationDecision {\n"
        "  uint32_t sequence_id;\n"
        "  float commanded_accel_mps2;\n"
        "};\n"
        "\n"
        "class ZeroCopySafetyPipeline {\n"
        " public:\n"
        "  ZeroCopySafetyPipeline() noexcept;\n"
        "\n"
        "  [[nodiscard]] bool IngestFrame(\n"
        "      const pipe_telemetry_frame_64& frame) noexcept;\n"
        "\n"
        "  [[nodiscard]] std::expected<ActuationDecision, pipe_status> StepNext(\n"
        "      uint64_t now_ns) noexcept;\n"
        "\n"
        "  [[nodiscard]] bool IsEstopLatched() const noexcept;\n"
        "  [[nodiscard]] uint32_t ProcessedCount() const noexcept;\n"
        "\n"
        " private:\n"
        "  pipe_frame_ring ring_{};\n"
        "  spark_supervisor_state sup_{};\n"
        "};\n"
        "\n"
        "}  // namespace aegis::pipeline\n"
    )
    cpp_cpp = (
        '#include "pipeline_executive.hpp"\n'
        "\n"
        "namespace aegis::pipeline {\n"
        "\n"
        "ZeroCopySafetyPipeline::ZeroCopySafetyPipeline() noexcept {\n"
        "  pipe_ring_init(&ring_);\n"
        "}\n"
        "\n"
        "bool ZeroCopySafetyPipeline::IngestFrame(\n"
        "    const pipe_telemetry_frame_64& frame) noexcept {\n"
        "  return pipe_ring_push(&ring_, &frame);\n"
        "}\n"
        "\n"
        "std::expected<ActuationDecision, pipe_status>\n"
        "ZeroCopySafetyPipeline::StepNext(uint64_t now_ns) noexcept {\n"
        "  // RED-PHASE STUB: Peek zero-copy 64B slot from C23 ring, pass directly to\n"
        "  // spark_supervise_frame, commit pop, and return ActuationDecision or error.\n"
        "  (void)now_ns;\n"
        "  return std::unexpected(PIPE_ERR_UNIMPLEMENTED);\n"
        "}\n"
        "\n"
        "bool ZeroCopySafetyPipeline::IsEstopLatched() const noexcept {\n"
        "  return sup_.estop_latched != 0U;\n"
        "}\n"
        "\n"
        "uint32_t ZeroCopySafetyPipeline::ProcessedCount() const noexcept {\n"
        "  return sup_.processed_count;\n"
        "}\n"
        "\n"
        "}  // namespace aegis::pipeline\n"
    )
    gtest_cpp = (
        "#include <gtest/gtest.h>\n"
        "\n"
        "#include <cstdint>\n"
        "#include <limits>\n"
        "\n"
        '#include "pipeline_executive.hpp"\n'
        "\n"
        "using aegis::pipeline::ZeroCopySafetyPipeline;\n"
        "\n"
        "namespace {\n"
        "\n"
        "pipe_telemetry_frame_64 MakeFrame(uint64_t ts_ns, uint32_t seq, float speed,\n"
        "                                  float gap, float accel, float max_decel) {\n"
        "  pipe_telemetry_frame_64 f{};\n"
        "  f.timestamp_ns = ts_ns;\n"
        "  f.sequence_id = seq;\n"
        "  f.ego_speed_mps = speed;\n"
        "  f.obstacle_gap_m = gap;\n"
        "  f.requested_accel = accel;\n"
        "  f.max_brake_decel = max_decel;\n"
        "  return f;\n"
        "}\n"
        "\n"
        "}  // namespace\n"
        "\n"
        "TEST(TriLanguageZeroCopyPipelineTest, Tier1NominalZeroCopyFlow) {\n"
        "  ZeroCopySafetyPipeline pipe;\n"
        "  ASSERT_TRUE(\n"
        "      pipe.IngestFrame(MakeFrame(1'000'000ULL, 11U, 20.0F, 60.0F, 2.5F, 8.0F)));\n"
        "  auto const res = pipe.StepNext(5'000'000ULL);\n"
        "  ASSERT_TRUE(res.has_value());\n"
        "  EXPECT_EQ(res->sequence_id, 11U);\n"
        "  EXPECT_FLOAT_EQ(res->commanded_accel_mps2, 2.5F);\n"
        "  EXPECT_EQ(pipe.ProcessedCount(), 1U);\n"
        "  EXPECT_FALSE(pipe.IsEstopLatched());\n"
        "}\n"
        "\n"
        "TEST(TriLanguageZeroCopyPipelineTest, Tier2EmptyRingAndCapacitySaturation) {\n"
        "  ZeroCopySafetyPipeline pipe;\n"
        "  auto const empty_res = pipe.StepNext(1'000ULL);\n"
        "  ASSERT_FALSE(empty_res.has_value());\n"
        "  EXPECT_EQ(empty_res.error(), PIPE_ERR_RING_EMPTY);\n"
        "\n"
        "  for (uint32_t i = 0U; i < PIPE_RING_CAPACITY; ++i) {\n"
        "    EXPECT_TRUE(pipe.IngestFrame(\n"
        "        MakeFrame(1'000ULL, i + 1U, 10.0F, 50.0F, 1.5F, 8.0F)));\n"
        "  }\n"
        "  EXPECT_FALSE(\n"
        "      pipe.IngestFrame(MakeFrame(1'000ULL, 99U, 10.0F, 50.0F, 1.5F, 8.0F)));\n"
        "}\n"
        "\n"
        "TEST(TriLanguageZeroCopyPipelineTest, Tier3StoppingDistanceViolationLatches) {\n"
        "  ZeroCopySafetyPipeline pipe;\n"
        "  // v=30 -> v^2=900 > 2*8*40 = 640 -> violates kinematic stopping envelope\n"
        "  ASSERT_TRUE(\n"
        "      pipe.IngestFrame(MakeFrame(2'000'000ULL, 1U, 30.0F, 40.0F, 2.0F, 8.0F)));\n"
        "  ASSERT_TRUE(\n"
        "      pipe.IngestFrame(MakeFrame(3'000'000ULL, 2U, 5.0F, 100.0F, 1.0F, 8.0F)));\n"
        "  auto const trip = pipe.StepNext(4'000'000ULL);\n"
        "  ASSERT_FALSE(trip.has_value());\n"
        "  EXPECT_EQ(trip.error(), PIPE_ERR_STOPPING_ENVELOPE);\n"
        "  EXPECT_TRUE(pipe.IsEstopLatched());\n"
        "\n"
        "  auto const after = pipe.StepNext(4'500'000ULL);\n"
        "  ASSERT_FALSE(after.has_value());\n"
        "  EXPECT_EQ(after.error(), PIPE_ERR_LATCHED_ESTOP);\n"
        "}\n"
        "\n"
        "TEST(TriLanguageZeroCopyPipelineTest, Tier4NanTelemetryFaultInjection) {\n"
        "  ZeroCopySafetyPipeline pipe;\n"
        "  float const nan_v = std::numeric_limits<float>::quiet_NaN();\n"
        "  ASSERT_TRUE(\n"
        "      pipe.IngestFrame(MakeFrame(1'000'000ULL, 7U, nan_v, 80.0F, 1.5F, 8.0F)));\n"
        "  auto const res = pipe.StepNext(2'000'000ULL);\n"
        "  ASSERT_FALSE(res.has_value());\n"
        "  EXPECT_EQ(res.error(), PIPE_ERR_NON_FINITE);\n"
        "  EXPECT_TRUE(pipe.IsEstopLatched());\n"
        "}\n"
    )
    cmake = render_polyglot_cmake(
        project_name="Practice12TriLanguageZeroCopyPipeline",
        c23_sources=["c_src/telemetry_ring.c"],
        cpp23_sources=["cpp_src/pipeline_executive.cpp"],
        gtest_sources=["tests/test_tri_language_pipeline.cpp"],
        include_dirs=["c_src", "cpp_src"],
    )
    return CurriculumModule(
        module_id="12",
        order=12,
        slug="12_tri_language_zero_copy_pipeline",
        title="Tri-Language Zero-Copy C23 Ring -> SPARK Braking Supervisor -> C++23 Executive",
        track="spark-c23-cpp23",
        prefix="PIPE",
        assurance_tier="Gold",
        ada_unit_names=("Braking_Envelope_Gate",),
        scenario_summary=(
            "End-to-end autonomous vehicle safety pipeline: an `alignas(64)` ISO C23 "
            "telemetry frame ring passes zero-copy 64-byte cache-line frames into a "
            "Gold-proved SPARK kinematic stopping-distance supervisor driven by a "
            "C++23 `-fno-exceptions -fno-rtti` `std::expected` executive."
        ),
        spark_focus=(
            "64-byte cache-line record layout parity (`Size => 512, Alignment => 64` <-> "
            "`alignas(64)`), kinematic stopping-distance AoRTE (`Speed^2 <= 2 * Max_Decel * Gap`), "
            "`Potentially_Invalid` zero-copy frame inspection, and C23/SPARK/C++23 integration."
        ),
        common_trap=(
            "Copying or deserializing the 64-byte frame on the hot path instead of "
            "peeking `const pipe_telemetry_frame_64*` directly from the C23 ring into "
            "`spark_supervise_frame`, or forgetting to commit pop before returning error."
        ),
        ug_citations=(
            "Sec. 5.5.5 Aspect `Potentially_Invalid` & Sec. 8.1.5 Gold Assurance Level: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/usage_scenarios.html#software-assurance-with-spark",
        ),
        rm_citations=(
            "SPARK RM Sec. 13.9.1 Data Validity & Sec. 14.20 Interface to C (Annex B): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity",
        ),
        requirements=(
            RequirementItem(
                req_id="PIPE-REQ-001",
                summary="Implement zero-heap 8-slot `alignas(64)` C23 ring (`pipe_ring_push`, `pipe_ring_peek`, `pipe_ring_pop_commit`).",
                verification="Clang 23 `-std=c23 -Werror` + Tier 1 & Tier 2 tests",
            ),
            RequirementItem(
                req_id="PIPE-REQ-002",
                summary="Prove `Speed * Speed <= 2.0 * Max_Decel * Gap` kinematic stopping envelope and 10 ms watchdog in SPARK.",
                verification="Silver AoRTE + Gold `Post` + Tier 1 & Tier 3 tests",
            ),
            RequirementItem(
                req_id="PIPE-REQ-003",
                summary="Defend `Spark_Supervise_Frame` with `Frame'Valid_Scalars`, subtype bounds, and monotonic `Estop_Latched`.",
                verification="`Potentially_Invalid` VC + Tier 3 & Tier 4 tests",
            ),
            RequirementItem(
                req_id="PIPE-REQ-004",
                summary="Drain zero-copy frames in C++23 `ZeroCopySafetyPipeline::StepNext` using `std::expected` (`-fno-exceptions`).",
                verification="Clang++ 23 `-fno-exceptions -fno-rtti` + Tiers 1-4 GoogleTest",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Cache-Line Frame",
                c_cpp_python_view="C23 `struct alignas(64) frame` (`sizeof == 64`)",
                ada2022_spark_idiom="`with Convention => C, Size => 512, Alignment => 64`",
                safety_guarantee="Zero false sharing and zero marshaling copies across FFI.",
            ),
            SyntaxDeltaRow(
                concept="Kinematic Proof",
                c_cpp_python_view="`v*v / (2*a)` risks divide-by-zero & `NaN`",
                ada2022_spark_idiom="`Speed * Speed <= 2.0 * Max_Decel * Gap` on bounded floats",
                safety_guarantee="Proves zero float overflow (`<= 12_000.0`) and zero division.",
            ),
        ),
        primer_notes=(
            "Implement `c_src/telemetry_ring.c`, `src/braking_envelope_gate.adb`, and `cpp_src/pipeline_executive.cpp`.",
            "In `StepNext`, return `std::unexpected(PIPE_ERR_RING_EMPTY)` when `pipe_ring_peek` returns `nullptr`, otherwise supervise and `pipe_ring_pop_commit(&ring_)`.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/braking_envelope_gate.ads", content=ads),
            ExerciseFile(relative_path="src/braking_envelope_gate.adb", content=adb),
            ExerciseFile(relative_path="c_src/telemetry_ring.h", content=c23_h),
            ExerciseFile(relative_path="c_src/telemetry_ring.c", content=c23_c),
            ExerciseFile(
                relative_path="cpp_src/pipeline_executive.hpp", content=cpp_hpp
            ),
            ExerciseFile(
                relative_path="cpp_src/pipeline_executive.cpp", content=cpp_cpp
            ),
            ExerciseFile(
                relative_path="tests/test_tri_language_pipeline.cpp",
                content=gtest_cpp,
            ),
            ExerciseFile(relative_path="CMakeLists.txt", content=cmake),
        ),
    )


MODULES_07_TO_12: tuple[CurriculumModule, ...] = (
    _module_07(),
    _module_08(),
    _module_09(),
    _module_10(),
    _module_11(),
    _module_12(),
)
