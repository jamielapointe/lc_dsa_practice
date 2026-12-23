"""Curriculum modules 01 through 06 (pure SPARK Ada 2022 robotics & AV katas)."""

from scripts.tools.spark_practice_models import (
    CurriculumModule,
    ExerciseFile,
    RequirementItem,
    SyntaxDeltaRow,
)
from scripts.tools.spark_practice_templates import render_aunit_runner_and_suite


def _module_01() -> CurriculumModule:
    """Build Module 01: Strong Types, Fixed-Point & Static NaN Shield.

    Returns:
        Module 01 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "\n"
        "package Av_Telemetry_Shield\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   --  Constrained IEEE-754 binary32 & binary64 subtypes statically forbid NaN and +/-Inf\n"
        "   subtype Wheel_Speed_Mps is Float range -15.0 .. 75.0;\n"
        "   subtype Steer_Angle_Rad is Float range -0.75 .. 0.75;\n"
        "\n"
        "   Max_Torque_Limit_64 : constant := 500.0;\n"
        "   subtype Safe_Torque_64 is IEEE_Float_64 range -Max_Torque_Limit_64 .. Max_Torque_Limit_64;\n"
        "   subtype Positive_Torque_Bound_64 is IEEE_Float_64 range 0.0 .. Max_Torque_Limit_64;\n"
        "\n"
        "   --  Deterministic fixed-point hydraulic brake pressure (0.01 bar exact Small)\n"
        "   type Brake_Pressure_Bar is delta 0.01 range 0.0 .. 250.0 with Small => 0.01;\n"
        "\n"
        "   --  Wrap-around 16-bit CAN/Ethernet frame sequence counter\n"
        "   type Frame_Counter is mod 2**16;\n"
        "\n"
        "   type Sanitize_Status is\n"
        "     (Telemetry_Ok,\n"
        "      Telemetry_Err_Invalid_Float,\n"
        "      Telemetry_Err_Out_Of_Range,\n"
        "      Telemetry_Err_Unimplemented);\n"
        "\n"
        "   type Raw_Sensor_Packet is record\n"
        "      Raw_Speed_Mps  : Float := 0.0;\n"
        "      Raw_Steer_Rad  : Float := 0.0;\n"
        "      Raw_Brake_Cbar : Integer := 0;\n"
        "      Seq            : Frame_Counter := 0;\n"
        "   end record;\n"
        "\n"
        "   type Safe_Chassis_State is record\n"
        "      Speed_Mps : Wheel_Speed_Mps := 0.0;\n"
        "      Steer_Rad : Steer_Angle_Rad := 0.0;\n"
        "      Brake_Bar : Brake_Pressure_Bar := 0.0;\n"
        "      Next_Seq  : Frame_Counter := 0;\n"
        "   end record;\n"
        "\n"
        "   type Raw_Binary64_Packet is record\n"
        "      Raw_Torque : IEEE_Float_64 := 0.0;\n"
        "   end record;\n"
        "\n"
        "   Zero_Safe_State : constant Safe_Chassis_State :=\n"
        "     (Speed_Mps => 0.0, Steer_Rad => 0.0, Brake_Bar => 0.0, Next_Seq => 0);\n"
        "\n"
        "   procedure Sanitize_Packet\n"
        "     (Pkt : Raw_Sensor_Packet; Safe_Out : out Safe_Chassis_State; Status : out Sanitize_Status)\n"
        "   with\n"
        "     --  SAFETY: Untrusted chassis telemetry packet checked via 'Valid_Scalars and 'Valid\n"
        "     --  before physical range predicates so IEEE-754 NaN/Inf bit patterns cannot bypass guards.\n"
        "     Potentially_Invalid => Pkt,\n"
        "     Global              => null,\n"
        "     Always_Terminates,\n"
        "     Post                =>\n"
        "       Status /= Telemetry_Err_Unimplemented\n"
        "       and then (if not Pkt'Valid_Scalars then Status = Telemetry_Err_Invalid_Float)\n"
        "       and then (if Status = Telemetry_Ok\n"
        "                 then\n"
        "                   Pkt'Valid_Scalars\n"
        "                   and then Safe_Out.Speed_Mps = Pkt.Raw_Speed_Mps\n"
        "                   and then Safe_Out.Steer_Rad = Pkt.Raw_Steer_Rad\n"
        "                   and then Safe_Out.Next_Seq = Pkt.Seq + 1\n"
        "                 else Safe_Out = Zero_Safe_State);\n"
        "\n"
        "   procedure Sanitize_Binary64_Command\n"
        "     (Pkt         : Raw_Binary64_Packet;\n"
        "      Bound       : Positive_Torque_Bound_64;\n"
        "      Safe_Torque : out Safe_Torque_64;\n"
        "      Status      : out Sanitize_Status)\n"
        "   with\n"
        "     --  SAFETY: Untrusted IEEE-754 binary64 actuation packet checked via 'Valid_Scalars and\n"
        "     --  'Valid prior to range comparisons so NaN and +/-Inf never bypass envelope bounds.\n"
        "     Potentially_Invalid => Pkt,\n"
        "     Global              => null,\n"
        "     Always_Terminates,\n"
        "     Post                =>\n"
        "       Status /= Telemetry_Err_Unimplemented\n"
        "       and then (if not Pkt'Valid_Scalars then Status = Telemetry_Err_Invalid_Float)\n"
        "       and then (if Status = Telemetry_Ok\n"
        "                 then\n"
        "                   Pkt'Valid_Scalars\n"
        "                   and then Safe_Torque = Pkt.Raw_Torque\n"
        "                   and then Safe_Torque in -Bound .. Bound\n"
        "                 else Safe_Torque = 0.0);\n"
        "end Av_Telemetry_Shield;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Av_Telemetry_Shield\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Sanitize_Packet\n"
        "     (Pkt : Raw_Sensor_Packet; Safe_Out : out Safe_Chassis_State; Status : out Sanitize_Status)\n"
        "   is\n"
        "      pragma Unreferenced (Pkt);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Check Pkt'Valid_Scalars & field 'Valid, verify physical bounds\n"
        "      --  (-15.0..75.0, -0.75..0.75, 0..25_000 centibar), and populate Safe_Out.\n"
        "      Safe_Out := Zero_Safe_State;\n"
        "      Status := Telemetry_Err_Unimplemented;\n"
        "   end Sanitize_Packet;\n"
        "\n"
        "   procedure Sanitize_Binary64_Command\n"
        "     (Pkt         : Raw_Binary64_Packet;\n"
        "      Bound       : Positive_Torque_Bound_64;\n"
        "      Safe_Torque : out Safe_Torque_64;\n"
        "      Status      : out Sanitize_Status)\n"
        "   is\n"
        "      pragma Unreferenced (Pkt, Bound);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Check Pkt'Valid_Scalars & Pkt.Raw_Torque'Valid prior to -Bound .. Bound.\n"
        "      Safe_Torque := 0.0;\n"
        "      Status := Telemetry_Err_Unimplemented;\n"
        "   end Sanitize_Binary64_Command;\n"
        "\n"
        "end Av_Telemetry_Shield;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Av_Telemetry_Shield is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Boundaries (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Nan_Shield (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Range_Guard (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Av_Telemetry_Shield;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with Ada.Unchecked_Conversion;\n"
        "with AUnit.Assertions;    use AUnit.Assertions;\n"
        "with Av_Telemetry_Shield; use Av_Telemetry_Shield;\n"
        "with Interfaces;          use Interfaces;\n"
        "\n"
        "package body Test_Av_Telemetry_Shield is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Nominal\'Access, "Tier 1: Nominal packet");\n'
        '      Register_Routine (T, Test_Tier2_Boundaries\'Access, "Tier 2: Exact bounds");\n'
        '      Register_Routine (T, Test_Tier3_Nan_Shield\'Access, "Tier 3: IEEE-754 NaN");\n'
        '      Register_Routine (T, Test_Tier4_Range_Guard\'Access, "Tier 4: Out-of-range");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("01 Strong Types & NaN Shield");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Pkt      : constant Raw_Sensor_Packet :=\n"
        "        (Raw_Speed_Mps => 22.5, Raw_Steer_Rad => -0.15, Raw_Brake_Cbar => 1_250, Seq => 65_535);\n"
        "      Safe_Out : Safe_Chassis_State;\n"
        "      Status   : Sanitize_Status;\n"
        "   begin\n"
        "      Sanitize_Packet (Pkt, Safe_Out, Status);\n"
        '      Assert (Status = Telemetry_Ok, "Nominal packet must return Telemetry_Ok");\n'
        '      Assert (Safe_Out.Speed_Mps = 22.5, "Speed must match 22.5 m/s");\n'
        '      Assert (Safe_Out.Steer_Rad = -0.15, "Steering must match -0.15 rad");\n'
        '      Assert (Safe_Out.Brake_Bar = 12.50, "Fixed-point brake pressure mismatch");\n'
        '      Assert (Safe_Out.Next_Seq = 0, "16-bit modular counter must wrap to 0");\n'
        "   end Test_Tier1_Nominal;\n"
        "\n"
        "   procedure Test_Tier2_Boundaries (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Pkt      : constant Raw_Sensor_Packet :=\n"
        "        (Raw_Speed_Mps => 75.0, Raw_Steer_Rad => 0.75, Raw_Brake_Cbar => 25_000, Seq => 41);\n"
        "      Safe_Out : Safe_Chassis_State;\n"
        "      Status   : Sanitize_Status;\n"
        "   begin\n"
        "      Sanitize_Packet (Pkt, Safe_Out, Status);\n"
        '      Assert (Status = Telemetry_Ok, "Exact upper boundaries must succeed");\n'
        '      Assert (Safe_Out.Speed_Mps = 75.0, "Max wheel speed 75.0 must pass");\n'
        '      Assert (Safe_Out.Brake_Bar = 250.0, "Max brake pressure 250.0 must pass");\n'
        '      Assert (Safe_Out.Next_Seq = 42, "Sequence must increment to 42");\n'
        "   end Test_Tier2_Boundaries;\n"
        "\n"
        "   procedure Test_Tier3_Nan_Shield (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      --  SAFETY: Suppress caller-side -gnatVa validity checks on NaN/Inf test fixtures.\n"
        "      pragma Suppress (Validity_Check);\n"
        "      --  SAFETY: Inject IEEE-754 binary32 & binary64 NaN/Inf bit patterns for Tier-3 test.\n"
        "      function Bits_To_Float is new\n"
        "        Ada.Unchecked_Conversion (Source => Unsigned_32, Target => Float);\n"
        "      --  SAFETY: Inject IEEE-754 binary64 NaN/Inf bit patterns into IEEE_Float_64.\n"
        "      function Bits_To_F64 is new\n"
        "        Ada.Unchecked_Conversion (Source => Unsigned_64, Target => IEEE_Float_64);\n"
        "      Quiet_Nan  : constant Float := Bits_To_Float (16#7FC0_0001#);\n"
        "      Neg_Inf_32 : constant Float := Bits_To_Float (16#FF80_0000#);\n"
        "      Nan_64     : constant IEEE_Float_64 := Bits_To_F64 (16#7FF8_0000_0000_0001#);\n"
        "      Pos_Inf_64 : constant IEEE_Float_64 := Bits_To_F64 (16#7FF0_0000_0000_0000#);\n"
        "      Pkt_Nan    : constant Raw_Sensor_Packet :=\n"
        "        (Raw_Speed_Mps => Quiet_Nan, Raw_Steer_Rad => 0.1, Raw_Brake_Cbar => 500, Seq => 10);\n"
        "      Pkt_Inf    : constant Raw_Sensor_Packet :=\n"
        "        (Raw_Speed_Mps => 10.0, Raw_Steer_Rad => Neg_Inf_32, Raw_Brake_Cbar => 500, Seq => 11);\n"
        "      Safe_Out   : Safe_Chassis_State;\n"
        "      Safe_Tau   : Safe_Torque_64;\n"
        "      Status     : Sanitize_Status;\n"
        "   begin\n"
        "      Sanitize_Packet (Pkt_Nan, Safe_Out, Status);\n"
        '      Assert (Status = Telemetry_Err_Invalid_Float, "Float NaN must trigger invalid");\n'
        '      Assert (Safe_Out = Zero_Safe_State, "Float NaN must force Zero_Safe_State");\n'
        "\n"
        "      Sanitize_Packet (Pkt_Inf, Safe_Out, Status);\n"
        '      Assert (Status = Telemetry_Err_Invalid_Float, "Float -Inf must trigger invalid");\n'
        "\n"
        "      Sanitize_Binary64_Command ((Raw_Torque => Nan_64), 120.0, Safe_Tau, Status);\n"
        '      Assert (Status = Telemetry_Err_Invalid_Float, "binary64 NaN must trigger invalid");\n'
        '      Assert (Safe_Tau = 0.0, "binary64 NaN must force zero torque");\n'
        "\n"
        "      Sanitize_Binary64_Command ((Raw_Torque => Pos_Inf_64), 120.0, Safe_Tau, Status);\n"
        '      Assert (Status = Telemetry_Err_Invalid_Float, "binary64 +Inf must trigger invalid");\n'
        "   end Test_Tier3_Nan_Shield;\n"
        "\n"
        "   procedure Test_Tier4_Range_Guard (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Pkt      : constant Raw_Sensor_Packet :=\n"
        "        (Raw_Speed_Mps => 95.0, Raw_Steer_Rad => 0.0, Raw_Brake_Cbar => 1_000, Seq => 7);\n"
        "      Safe_Out : Safe_Chassis_State;\n"
        "      Status   : Sanitize_Status;\n"
        "   begin\n"
        "      Sanitize_Packet (Pkt, Safe_Out, Status);\n"
        '      Assert (Status = Telemetry_Err_Out_Of_Range, "95 m/s exceeds 75 m/s cap");\n'
        '      Assert (Safe_Out = Zero_Safe_State, "Out-of-range must zero outputs");\n'
        "   end Test_Tier4_Range_Guard;\n"
        "\n"
        "end Test_Av_Telemetry_Shield;\n"
    )
    return CurriculumModule(
        module_id="01",
        order=1,
        slug="01_strong_types_nan_shield",
        title="Strong Types, Fixed-Point & Static NaN Shield",
        track="spark",
        prefix="NAN",
        assurance_tier="Gold",
        ada_unit_names=("Av_Telemetry_Shield",),
        scenario_summary=(
            "Autonomous vehicle chassis ingress gate sanitizing untrusted CAN/Ethernet "
            "wheel-speed, steering-angle, hydraulic brake-pressure, and modular packet "
            "counter telemetry before closed-loop actuation."
        ),
        spark_focus=(
            "Ada 2022 syntax refresh (`:=`, `/=`, `in`), constrained `Float range` "
            "subtypes statically banning `NaN`/`±Inf`, fixed-point `delta`, `mod 2**16` "
            "counters, and `Potentially_Invalid` + `'Valid_Scalars` ingress defense."
        ),
        common_trap=(
            "Testing range bounds (`Pkt.Raw_Speed_Mps in Wheel_Speed_Mps`) BEFORE "
            "checking `Pkt'Valid_Scalars` (or `.Raw_Speed_Mps'Valid`): reading an "
            "unvalidated `NaN` bit pattern fails SPARK's `Potentially_Invalid` validity check."
        ),
        ug_citations=(
            "Sec. 5.1.3 Data Validity & Sec. 5.5.5 Aspect Potentially_Invalid: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid",
            "Sec. 8.1 Software Assurance with SPARK (Silver AoRTE & Gold Contracts): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/usage_scenarios.html#software-assurance-with-spark",
        ),
        rm_citations=(
            "SPARK RM Sec. 13.9.1 Data Validity (`'Valid`, `'Valid_Scalars`, `Potentially_Invalid`): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity",
        ),
        requirements=(
            RequirementItem(
                req_id="NAN-REQ-001",
                summary="Reject non-finite IEEE-754 floats (`NaN`, `±Inf`) with `Telemetry_Err_Invalid_Float`.",
                verification="`Potentially_Invalid` VC + Tier 3 `NaN` bit-injection test",
            ),
            RequirementItem(
                req_id="NAN-REQ-002",
                summary="Reject finite readings outside physical speed/steer/brake envelopes with `Telemetry_Err_Out_Of_Range`.",
                verification="Silver range check proof + Tier 4 test",
            ),
            RequirementItem(
                req_id="NAN-REQ-003",
                summary="Convert validated brake float to fixed-point `Brake_Pressure_Bar` and wrap `Seq + 1` modulo `2**16`.",
                verification="Gold `Post` + Tier 1 & Tier 2 tests",
            ),
            RequirementItem(
                req_id="NAN-REQ-004",
                summary="Drive `Safe_Out` to `Zero_Safe_State` on every non-`Telemetry_Ok` path.",
                verification="Gold `Post` + Tier 3 & Tier 4 tests",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Constrained Float",
                c_cpp_python_view="`float` includes `NaN`/`±Inf` silently",
                ada2022_spark_idiom="`subtype Wheel_Speed_Mps is Float range -15.0 .. 75.0;`",
                safety_guarantee="Statically excludes `NaN`/`±Inf` in all SPARK operations.",
            ),
            SyntaxDeltaRow(
                concept="Fixed-Point & Modular",
                c_cpp_python_view="Manual integer scaling & `uint16_t` wrap",
                ada2022_spark_idiom="`type B is delta 0.01 range ...;` / `mod 2**16`",
                safety_guarantee="Deterministic resolution & well-defined wrap arithmetic.",
            ),
            SyntaxDeltaRow(
                concept="Validity Guard",
                c_cpp_python_view="`std::isfinite(x)` in C/C++",
                ada2022_spark_idiom="`if not Pkt'Valid_Scalars then ...`",
                safety_guarantee="Proves invalid bit patterns never enter typed SPARK domain.",
            ),
        ),
        primer_notes=(
            "Check `if not Pkt'Valid_Scalars then` FIRST so `gnatprove` proves all fields are finite valid scalars.",
            "Test range membership via `Pkt.Raw_Speed_Mps in Wheel_Speed_Mps` and `Pkt.Raw_Brake_Cbar in 0 .. 25_000`.",
            "Scale CAN centibars to fixed-point via integer multiplication: `Brake_Pressure_Bar'(0.01) * Pkt.Raw_Brake_Cbar` (SPARK forbids float-to-fixed casts).",
        ),
        source_files=(
            ExerciseFile(relative_path="src/av_telemetry_shield.ads", content=ads),
            ExerciseFile(relative_path="src/av_telemetry_shield.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_av_telemetry_shield.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_av_telemetry_shield.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Av_Telemetry_Shield"),
        ),
    )


def _module_02() -> CurriculumModule:
    """Build Module 02: Flow Contracts, Ada 2022 @ / with delta & State Latch.

    Returns:
        Module 02 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "\n"
        "package Estop_State_Latch\n"
        "  with SPARK_Mode => On, Abstract_State => null, Initializes => Global_Latch\n"
        "is\n"
        "   Reset_Auth_Magic : constant Unsigned_32 := 16#5AFE_C1EA#;\n"
        "   Max_Fault_Count  : constant := 1_000_000;\n"
        "\n"
        "   subtype Fault_Counter is Natural range 0 .. Max_Fault_Count;\n"
        "\n"
        "   type Drive_Mode is (Mode_Standby, Mode_Armed, Mode_Active, Mode_Fault_Estop);\n"
        "\n"
        "   type Supervisor_Event is (Ev_Arm_Request, Ev_Activate_Request, Ev_Disarm_Standby, Ev_Fault_Trip);\n"
        "\n"
        "   type Latch_Status is\n"
        "     (Latch_Ok, Latch_Err_Invalid_Transition, Latch_Err_Bad_Reset_Key, Latch_Err_Unimplemented);\n"
        "\n"
        "   type Latch_Record is record\n"
        "      Mode        : Drive_Mode := Mode_Standby;\n"
        "      Fault_Count : Fault_Counter := 0;\n"
        "      Torque_Perm : Boolean := False;\n"
        "   end record;\n"
        "\n"
        "   Global_Latch : Latch_Record := (others => <>);\n"
        "\n"
        "   procedure Apply_Event\n"
        "     (Latch : in out Latch_Record; Event : Supervisor_Event; Status : out Latch_Status)\n"
        "   with\n"
        "     Global  => null,\n"
        "     Depends => (Latch => (Latch, Event), Status => (Latch, Event)),\n"
        "     Always_Terminates,\n"
        "     Post    =>\n"
        "       Status /= Latch_Err_Unimplemented\n"
        "       and then (Latch.Torque_Perm = (Latch.Mode = Mode_Active))\n"
        "       and then (if Latch'Old.Mode = Mode_Fault_Estop\n"
        "                 then Latch.Mode = Mode_Fault_Estop and then not Latch.Torque_Perm\n"
        "                 elsif Event = Ev_Fault_Trip\n"
        "                 then\n"
        "                   Latch\n"
        "                   = (Latch'Old\n"
        "                      with delta\n"
        "                        Mode        => Mode_Fault_Estop,\n"
        "                        Fault_Count =>\n"
        "                          (if Latch'Old.Fault_Count < Max_Fault_Count\n"
        "                           then Latch'Old.Fault_Count + 1\n"
        "                           else Max_Fault_Count),\n"
        "                        Torque_Perm => False)\n"
        "                   and then Status = Latch_Ok);\n"
        "\n"
        "   procedure Reset_Fault_Latch\n"
        "     (Latch : in out Latch_Record; Auth_Key : Unsigned_32; Status : out Latch_Status)\n"
        "   with\n"
        "     Global  => null,\n"
        "     Depends => (Latch => (Latch, Auth_Key), Status => (Latch, Auth_Key)),\n"
        "     Always_Terminates,\n"
        "     Post    =>\n"
        "       Status /= Latch_Err_Unimplemented\n"
        "       and then (if Auth_Key = Reset_Auth_Magic and then Latch'Old.Mode = Mode_Fault_Estop\n"
        "                 then\n"
        "                   Latch = (Latch'Old with delta Mode => Mode_Standby, Torque_Perm => False)\n"
        "                   and then Status = Latch_Ok\n"
        "                 else Latch = Latch'Old and then Status /= Latch_Ok);\n"
        "\n"
        "   procedure Step_Global_Supervisor (Event : Supervisor_Event; Status : out Latch_Status)\n"
        "   with\n"
        "     Global  => (In_Out => Global_Latch),\n"
        "     Depends => (Global_Latch => (Global_Latch, Event), Status => (Global_Latch, Event)),\n"
        "     Always_Terminates;\n"
        "end Estop_State_Latch;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Estop_State_Latch\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Apply_Event\n"
        "     (Latch : in out Latch_Record; Event : Supervisor_Event; Status : out Latch_Status)\n"
        "   is\n"
        "      pragma Unreferenced (Event);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Implement Standby -> Armed -> Active transitions\n"
        "      --  and monotonic Mode_Fault_Estop latching using Ada 2022 '@' / 'with delta'.\n"
        "      Latch.Torque_Perm := False;\n"
        "      Status := Latch_Err_Unimplemented;\n"
        "   end Apply_Event;\n"
        "\n"
        "   procedure Reset_Fault_Latch\n"
        "     (Latch : in out Latch_Record; Auth_Key : Unsigned_32; Status : out Latch_Status)\n"
        "   is\n"
        "      pragma Unreferenced (Auth_Key);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Require Reset_Auth_Magic while in Mode_Fault_Estop.\n"
        "      Latch.Torque_Perm := Latch.Mode = Mode_Active;\n"
        "      Status := Latch_Err_Unimplemented;\n"
        "   end Reset_Fault_Latch;\n"
        "\n"
        "   procedure Step_Global_Supervisor (Event : Supervisor_Event; Status : out Latch_Status) is\n"
        "   begin\n"
        "      Apply_Event (Global_Latch, Event, Status);\n"
        "   end Step_Global_Supervisor;\n"
        "\n"
        "end Estop_State_Latch;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Estop_State_Latch is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Lifecycle (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Counter_Saturation (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Monotonic_Latch (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Authenticated_Reset (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Estop_State_Latch;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with AUnit.Assertions;  use AUnit.Assertions;\n"
        "with Estop_State_Latch; use Estop_State_Latch;\n"
        "\n"
        "package body Test_Estop_State_Latch is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Lifecycle\'Access, "Tier 1: Lifecycle");\n'
        '      Register_Routine (T, Test_Tier2_Counter_Saturation\'Access, "Tier 2: Saturation");\n'
        '      Register_Routine (T, Test_Tier3_Monotonic_Latch\'Access, "Tier 3: Fault latch");\n'
        '      Register_Routine (T, Test_Tier4_Authenticated_Reset\'Access, "Tier 4: Auth reset");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("02 Flow Contracts & E-Stop Latch");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Lifecycle (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      L  : Latch_Record := (others => <>);\n"
        "      St : Latch_Status;\n"
        "   begin\n"
        "      Apply_Event (L, Ev_Arm_Request, St);\n"
        '      Assert (St = Latch_Ok and then L.Mode = Mode_Armed, "Standby -> Armed");\n'
        "      Apply_Event (L, Ev_Activate_Request, St);\n"
        '      Assert (St = Latch_Ok and then L.Mode = Mode_Active, "Armed -> Active");\n'
        '      Assert (L.Torque_Perm, "Active mode must enable Torque_Perm");\n'
        "   end Test_Tier1_Lifecycle;\n"
        "\n"
        "   procedure Test_Tier2_Counter_Saturation (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      L  : Latch_Record :=\n"
        "        (Mode => Mode_Active, Fault_Count => Max_Fault_Count, Torque_Perm => True);\n"
        "      St : Latch_Status;\n"
        "   begin\n"
        "      Apply_Event (L, Ev_Fault_Trip, St);\n"
        '      Assert (St = Latch_Ok, "Fault trip at Max_Fault_Count must succeed");\n'
        '      Assert (L.Fault_Count = Max_Fault_Count, "Fault_Count must saturate");\n'
        '      Assert (L.Mode = Mode_Fault_Estop and then not L.Torque_Perm, "Must latch");\n'
        "   end Test_Tier2_Counter_Saturation;\n"
        "\n"
        "   procedure Test_Tier3_Monotonic_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      L  : Latch_Record := (Mode => Mode_Active, Fault_Count => 0, Torque_Perm => True);\n"
        "      St : Latch_Status;\n"
        "   begin\n"
        "      Apply_Event (L, Ev_Fault_Trip, St);\n"
        '      Assert (L.Mode = Mode_Fault_Estop, "Must enter Mode_Fault_Estop");\n'
        "      Apply_Event (L, Ev_Arm_Request, St);\n"
        '      Assert (L.Mode = Mode_Fault_Estop, "Latched E-Stop must ignore arming");\n'
        '      Assert (not L.Torque_Perm, "Latched E-Stop must keep Torque_Perm False");\n'
        "   end Test_Tier3_Monotonic_Latch;\n"
        "\n"
        "   procedure Test_Tier4_Authenticated_Reset (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      L  : Latch_Record := (Mode => Mode_Fault_Estop, Fault_Count => 2, Torque_Perm => False);\n"
        "      St : Latch_Status;\n"
        "   begin\n"
        "      Reset_Fault_Latch (L, 16#DEAD_BEEF#, St);\n"
        '      Assert (St /= Latch_Ok and then L.Mode = Mode_Fault_Estop, "Reject bad key");\n'
        "      Reset_Fault_Latch (L, Reset_Auth_Magic, St);\n"
        '      Assert (St = Latch_Ok and then L.Mode = Mode_Standby, "Reset to Standby");\n'
        '      Assert (L.Fault_Count = 2, "Historical Fault_Count must be preserved");\n'
        "   end Test_Tier4_Authenticated_Reset;\n"
        "\n"
        "end Test_Estop_State_Latch;\n"
    )
    return CurriculumModule(
        module_id="02",
        order=2,
        slug="02_flow_contracts_state_latch",
        title="Bronze Flow Contracts, Ada 2022 @ / with delta & Monotonic E-Stop Latch",
        track="spark",
        prefix="LATCH",
        assurance_tier="Gold",
        ada_unit_names=("Estop_State_Latch",),
        scenario_summary=(
            "Deterministic safety state machine governing actuator torque permission "
            "across `Standby -> Armed -> Active -> Fault_Estop` with saturating fault "
            "counters and authenticated reset tokens."
        ),
        spark_focus=(
            "Explicit `in` / `out` / `in out` parameter modes (note GNAT `-gnatyI` omits "
            "keyword `in` on read-only inputs), Bronze `Global` & `Depends` flow "
            "contracts, Ada 2022 target-name `@`, and `with delta` record updates."
        ),
        common_trap=(
            "Omitting an input dependency from `Depends => (Status => (Latch, Event))` "
            "(causing a Bronze flow error under `--warnings=error`) or forgetting to "
            "preserve `Fault_Count` during `Reset_Fault_Latch`."
        ),
        ug_citations=(
            "Sec. 5.2 Subprogram Contracts (`Global` & `Depends` Flow Contracts): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html",
            "Sec. 5.5.11.5 Delta Aggregates (`with delta`): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html",
        ),
        rm_citations=(
            "SPARK RM Sec. 4.3.4 Delta Aggregates & Sec. 5.2 Target Name `@`: "
            "https://docs.adacore.com/spark2014-docs/html/lrm/statements.html#assignment-statements",
        ),
        requirements=(
            RequirementItem(
                req_id="LATCH-REQ-001",
                summary="Allow `Standby -> Armed -> Active` and `Armed/Active -> Standby` only when unlatched.",
                verification="Gold `Post` + Tier 1 test",
            ),
            RequirementItem(
                req_id="LATCH-REQ-002",
                summary="Enable `Torque_Perm` if and only if `Mode = Mode_Active`.",
                verification="Gold `Post` invariant + Tier 1 & Tier 3 tests",
            ),
            RequirementItem(
                req_id="LATCH-REQ-003",
                summary="Latch `Mode_Fault_Estop` monotonically and saturate `Fault_Count` at `Max_Fault_Count`.",
                verification="Silver overflow proof + Gold `with delta` `Post` + Tier 2 & Tier 3 tests",
            ),
            RequirementItem(
                req_id="LATCH-REQ-004",
                summary="Clear `Mode_Fault_Estop` to `Mode_Standby` exclusively with `Reset_Auth_Magic`.",
                verification="Bronze `Depends` + Gold `Post` + Tier 4 test",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Target Name `@`",
                c_cpp_python_view="`latch.fault_count += 1;`",
                ada2022_spark_idiom="`Latch.Fault_Count := @ + 1;`",
                safety_guarantee="Eliminates duplicate LHS path typos without macros.",
            ),
            SyntaxDeltaRow(
                concept="Delta Aggregate",
                c_cpp_python_view="Copy struct then mutate fields imperatively",
                ada2022_spark_idiom="`(Latch'Old with delta Mode => Mode_Standby)`",
                safety_guarantee="Expresses exact frame condition over all untouched fields.",
            ),
            SyntaxDeltaRow(
                concept="Flow Contracts",
                c_cpp_python_view="Comments or `const` pointers only",
                ada2022_spark_idiom="`Global => (In_Out => ...), Depends => ...`",
                safety_guarantee="Bronze proof guarantees zero hidden globals or uninitialized outputs.",
            ),
        ),
        primer_notes=(
            "Under `-gnatyI`, write `Event : Supervisor_Event` (implicit `in`), never `Event : in Supervisor_Event`.",
            "Every branch of `Apply_Event` and `Reset_Fault_Latch` must read the inputs listed in `Depends`.",
            "Use `(Latch with delta Mode => ..., Torque_Perm => ...)` to keep updates concise and provable.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/estop_state_latch.ads", content=ads),
            ExerciseFile(relative_path="src/estop_state_latch.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_estop_state_latch.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_estop_state_latch.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Estop_State_Latch"),
        ),
    )


def _module_03() -> CurriculumModule:
    """Build Module 03: Bounded Arrays, Loop Invariants & Termination.

    Returns:
        Module 03 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "\n"
        "package Joint_Torque_Limiter\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Dof_Count     : constant := 6;\n"
        "   Max_Torque_Nm : constant := 500.0;\n"
        "\n"
        "   type Joint_Index is range 0 .. Dof_Count - 1;\n"
        "   subtype Torque_Nm is Float range -Max_Torque_Nm .. Max_Torque_Nm;\n"
        "   subtype Limit_Nm is Float range 0.0 .. Max_Torque_Nm;\n"
        "   subtype Sat_Count is Natural range 0 .. Dof_Count;\n"
        "\n"
        "   type Torque_Array is array (Joint_Index) of Torque_Nm;\n"
        "   type Limit_Array is array (Joint_Index) of Limit_Nm;\n"
        "\n"
        "   procedure Clamp_Torques\n"
        "     (Requested : Torque_Array;\n"
        "      Limits    : Limit_Array;\n"
        "      Clamped   : out Torque_Array;\n"
        "      Saturated : out Sat_Count;\n"
        "      Ready     : out Boolean)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       Ready\n"
        "       and then (for all J in Joint_Index =>\n"
        "                   Clamped (J) in -Limits (J) .. Limits (J)\n"
        "                   and then (if Requested (J) > Limits (J)\n"
        "                             then Clamped (J) = Limits (J)\n"
        "                             elsif Requested (J) < -Limits (J)\n"
        "                             then Clamped (J) = -Limits (J)\n"
        "                             else Clamped (J) = Requested (J)));\n"
        "\n"
        "   procedure Attenuate_Power_Budget\n"
        "     (Initial_Mw : Natural; Cap_Mw : Positive; Final_Mw : out Natural; Steps_Used : out Natural)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Pre    => Initial_Mw <= 1_000_000,\n"
        "     Post   => Final_Mw <= Cap_Mw and then Final_Mw <= Initial_Mw;\n"
        "end Joint_Torque_Limiter;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Joint_Torque_Limiter\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Clamp_Torques\n"
        "     (Requested : Torque_Array;\n"
        "      Limits    : Limit_Array;\n"
        "      Clamped   : out Torque_Array;\n"
        "      Saturated : out Sat_Count;\n"
        "      Ready     : out Boolean)\n"
        "   is\n"
        "      pragma Unreferenced (Requested, Limits);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Clamp each joint into [-Limits (J) .. Limits (J)]\n"
        "      --  with a pragma Loop_Invariant proving 0 .. J and Sat_Count bounds.\n"
        "      Clamped := [others => 0.0];\n"
        "      Saturated := 0;\n"
        "      Ready := False;\n"
        "   end Clamp_Torques;\n"
        "\n"
        "   procedure Attenuate_Power_Budget\n"
        "     (Initial_Mw : Natural; Cap_Mw : Positive; Final_Mw : out Natural; Steps_Used : out Natural)\n"
        "   is\n"
        "      pragma Unreferenced (Cap_Mw);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Halve Final_Mw in a while loop until <= Cap_Mw\n"
        "      --  with pragma Loop_Invariant and pragma Loop_Variant (Decreases => ...).\n"
        "      Final_Mw := Initial_Mw;\n"
        "      Steps_Used := 0;\n"
        "   end Attenuate_Power_Budget;\n"
        "\n"
        "end Joint_Torque_Limiter;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Joint_Torque_Limiter is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Exact_Limits (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Multi_Joint_Clamp (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Power_Attenuation (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Joint_Torque_Limiter;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with AUnit.Assertions;     use AUnit.Assertions;\n"
        "with Joint_Torque_Limiter; use Joint_Torque_Limiter;\n"
        "\n"
        "package body Test_Joint_Torque_Limiter is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Nominal\'Access, "Tier 1: Nominal 6-DOF");\n'
        '      Register_Routine (T, Test_Tier2_Exact_Limits\'Access, "Tier 2: Exact limits");\n'
        '      Register_Routine (T, Test_Tier3_Multi_Joint_Clamp\'Access, "Tier 3: Clamping");\n'
        '      Register_Routine (T, Test_Tier4_Power_Attenuation\'Access, "Tier 4: Budget");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("03 Bounded Arrays & Loop Invariants");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Req   : constant Torque_Array := [10.0, -15.0, 20.0, -5.0, 0.0, 12.0];\n"
        "      Lim   : constant Limit_Array := [others => 50.0];\n"
        "      Out_T : Torque_Array;\n"
        "      Sat   : Sat_Count;\n"
        "      Ready : Boolean;\n"
        "   begin\n"
        "      Clamp_Torques (Req, Lim, Out_T, Sat, Ready);\n"
        '      Assert (Ready and then Sat = 0, "Nominal torques must not saturate");\n'
        '      Assert (Out_T = Req, "Nominal torques must pass unchanged");\n'
        "   end Test_Tier1_Nominal;\n"
        "\n"
        "   procedure Test_Tier2_Exact_Limits (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Req   : constant Torque_Array := [40.0, -40.0, 0.0, 40.0, -40.0, 0.0];\n"
        "      Lim   : constant Limit_Array := [others => 40.0];\n"
        "      Out_T : Torque_Array;\n"
        "      Sat   : Sat_Count;\n"
        "      Ready : Boolean;\n"
        "   begin\n"
        "      Clamp_Torques (Req, Lim, Out_T, Sat, Ready);\n"
        '      Assert (Ready and then Sat = 0, "Exact +/-Limit must not count saturated");\n'
        '      Assert (Out_T (0) = 40.0 and then Out_T (1) = -40.0, "Exact boundary match");\n'
        "   end Test_Tier2_Exact_Limits;\n"
        "\n"
        "   procedure Test_Tier3_Multi_Joint_Clamp (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Req   : constant Torque_Array := [90.0, -80.0, 15.0, 60.0, -55.0, 10.0];\n"
        "      Lim   : constant Limit_Array := [others => 50.0];\n"
        "      Out_T : Torque_Array;\n"
        "      Sat   : Sat_Count;\n"
        "      Ready : Boolean;\n"
        "   begin\n"
        "      Clamp_Torques (Req, Lim, Out_T, Sat, Ready);\n"
        '      Assert (Ready and then Sat = 4, "Expected 4 saturated joints");\n'
        '      Assert (Out_T (0) = 50.0 and then Out_T (1) = -50.0, "Clamped J0/J1");\n'
        '      Assert (Out_T (2) = 15.0 and then Out_T (5) = 10.0, "Unclamped J2/J5");\n'
        "   end Test_Tier3_Multi_Joint_Clamp;\n"
        "\n"
        "   procedure Test_Tier4_Power_Attenuation (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Final_Mw : Natural;\n"
        "      Steps    : Natural;\n"
        "   begin\n"
        "      Attenuate_Power_Budget (800, 120, Final_Mw, Steps);\n"
        '      Assert (Final_Mw = 100 and then Steps = 3, "800 -> 400 -> 200 -> 100");\n'
        "   end Test_Tier4_Power_Attenuation;\n"
        "\n"
        "end Test_Joint_Torque_Limiter;\n"
    )
    return CurriculumModule(
        module_id="03",
        order=3,
        slug="03_bounded_arrays_loop_invariants",
        title="Bounded 6-DOF Arrays, Loop Invariants & Loop Variants",
        track="spark",
        prefix="LOOP",
        assurance_tier="Gold",
        ada_unit_names=("Joint_Torque_Limiter",),
        scenario_summary=(
            "6-DOF robotic arm joint torque saturation filter and iterative mechanical "
            "power-budget attenuator operating in bounded stack space."
        ),
        spark_focus=(
            "Constrained array index types (`0 .. 5`), Ada 2022 `[others => 0.0]` "
            "aggregates, `pragma Loop_Invariant` prefix + accumulator bounds, "
            "`pragma Loop_Variant (Decreases => ...)`, and `Always_Terminates`."
        ),
        common_trap=(
            "Assuming SMT solvers unroll `for J in Joint_Index loop` automatically "
            "without a `pragma Loop_Invariant` quantifying `for all K in 0 .. J`, or "
            "forgetting `Saturated <= Natural (J) + 1` to prove `Saturated + 1` cannot overflow `Sat_Count`."
        ),
        ug_citations=(
            "Sec. 5.6.3 Loop Invariants & Sec. 5.6.4 Loop Variants: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/assertion_pragmas.html",
            "Sec. 7.7 How to Write Loop Invariants: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_loop_invariants.html",
        ),
        rm_citations=(
            "SPARK RM Sec. 4.3.3 Array Aggregates (`[others => ...]`): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/names-and-expressions.html",
        ),
        requirements=(
            RequirementItem(
                req_id="LOOP-REQ-001",
                summary="Clamp every joint `J` into `[-Limits (J) .. Limits (J)]` without modifying in-bounds joints.",
                verification="`pragma Loop_Invariant` + Gold `Post` + Tiers 1-3",
            ),
            RequirementItem(
                req_id="LOOP-REQ-002",
                summary="Count exact number of strictly saturated joints (`abs (Requested (J)) > Limits (J)`).",
                verification="Silver `Sat_Count` range proof + Tier 2 & Tier 3 tests",
            ),
            RequirementItem(
                req_id="LOOP-REQ-003",
                summary="Iteratively halve `Final_Mw` while `Final_Mw > Cap_Mw` with proven loop termination.",
                verification="`pragma Loop_Variant (Decreases => Final_Mw)` + Tier 4 test",
            ),
            RequirementItem(
                req_id="LOOP-REQ-004",
                summary="Operate with zero heap or secondary-stack allocation.",
                verification="`gnat_practice.adc` Jorvik + `No_Secondary_Stack`",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Fixed Array Type",
                c_cpp_python_view="`std::array<float, 6>`",
                ada2022_spark_idiom="`type Torque_Array is array (Joint_Index) of Torque_Nm;`",
                safety_guarantee="Index type `Joint_Index` eliminates off-by-one indexing.",
            ),
            SyntaxDeltaRow(
                concept="Loop Invariant",
                c_cpp_python_view="No language-checked inductive loop invariant",
                ada2022_spark_idiom="`pragma Loop_Invariant (for all K in 0 .. J => ...);`",
                safety_guarantee="Inductively proves postconditions over arbitrary loop bounds.",
            ),
            SyntaxDeltaRow(
                concept="Loop Variant",
                c_cpp_python_view="Informal termination argument",
                ada2022_spark_idiom="`pragma Loop_Variant (Decreases => Final_Mw);`",
                safety_guarantee="Mathematically proves `while` loop cannot livelock.",
            ),
        ),
        primer_notes=(
            "Initialize `Clamped := [others => 0.0];` before the loop so `Clamped` is completely initialized.",
            "In `Clamp_Torques`, bound `Saturated <= Natural (J - Joint_Index'First) + 1` in `Loop_Invariant`.",
            "In `Attenuate_Power_Budget`, also bound `Steps_Used` in `Loop_Invariant` so `Steps_Used + 1` never overflows `Natural'Last`.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/joint_torque_limiter.ads", content=ads),
            ExerciseFile(relative_path="src/joint_torque_limiter.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_joint_torque_limiter.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_joint_torque_limiter.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Joint_Torque_Limiter"),
        ),
    )


def _module_04() -> CurriculumModule:
    """Build Module 04: Disjoint Contract_Cases, Watchdog & TTC Brake Gate.

    Returns:
        Module 04 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "\n"
        "package Watchdog_Ttc_Gate\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Max_Radar_Age_Ns : constant Unsigned_64 := 50_000_000; --  50 ms\n"
        "   Emergency_Ttc_Ms : constant := 1_200;\n"
        "   Caution_Ttc_Ms   : constant := 2_500;\n"
        "\n"
        "   subtype Distance_Mm is Natural range 0 .. 250_000;\n"
        "   subtype Closing_Mm_Per_S is Natural range 0 .. 80_000;\n"
        "   subtype Brake_Percent is Natural range 0 .. 100;\n"
        "\n"
        "   type Brake_Action is\n"
        "     (Action_Cruise,\n"
        "      Action_Caution_Brake,\n"
        "      Action_Emergency_Brake,\n"
        "      Action_Watchdog_Fault,\n"
        "      Action_Unimplemented);\n"
        "\n"
        "   function Is_Radar_Fresh (Sample_Ns : Unsigned_64; Now_Ns : Unsigned_64) return Boolean\n"
        "   is (Now_Ns >= Sample_Ns and then Now_Ns - Sample_Ns <= Max_Radar_Age_Ns);\n"
        "\n"
        "   function Ttc_At_Most_Ms\n"
        "     (Gap_Mm : Distance_Mm; Closing_Rate : Closing_Mm_Per_S; Threshold_Ms : Positive) return Boolean\n"
        "   is (declare\n"
        "         Scaled_Gap : constant Unsigned_64 := Unsigned_64 (Gap_Mm) * 1_000;\n"
        "         Limit_Prod : constant Unsigned_64 :=\n"
        "           Unsigned_64 (Closing_Rate) * Unsigned_64 (Threshold_Ms);\n"
        "       begin\n"
        "         Closing_Rate > 0 and then Scaled_Gap <= Limit_Prod)\n"
        "   with Pre => Threshold_Ms <= 10_000;\n"
        "\n"
        "   procedure Evaluate_Ttc\n"
        "     (Sample_Ns    : Unsigned_64;\n"
        "      Now_Ns       : Unsigned_64;\n"
        "      Gap_Mm       : Distance_Mm;\n"
        "      Closing_Rate : Closing_Mm_Per_S;\n"
        "      Action       : out Brake_Action;\n"
        "      Brake_Pct    : out Brake_Percent)\n"
        "   with\n"
        "     Global         => null,\n"
        "     Always_Terminates,\n"
        "     Contract_Cases =>\n"
        "       (not Is_Radar_Fresh (Sample_Ns, Now_Ns)                             =>\n"
        "          Action = Action_Watchdog_Fault and then Brake_Pct = 100,\n"
        "        Is_Radar_Fresh (Sample_Ns, Now_Ns)\n"
        "        and then Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Emergency_Ttc_Ms)   =>\n"
        "          Action = Action_Emergency_Brake and then Brake_Pct = 100,\n"
        "        Is_Radar_Fresh (Sample_Ns, Now_Ns)\n"
        "        and then not Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Emergency_Ttc_Ms)\n"
        "        and then Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Caution_Ttc_Ms)     =>\n"
        "          Action = Action_Caution_Brake and then Brake_Pct = 50,\n"
        "        Is_Radar_Fresh (Sample_Ns, Now_Ns)\n"
        "        and then not Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Caution_Ttc_Ms) =>\n"
        "          Action = Action_Cruise and then Brake_Pct = 0);\n"
        "end Watchdog_Ttc_Gate;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Watchdog_Ttc_Gate\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Evaluate_Ttc\n"
        "     (Sample_Ns    : Unsigned_64;\n"
        "      Now_Ns       : Unsigned_64;\n"
        "      Gap_Mm       : Distance_Mm;\n"
        "      Closing_Rate : Closing_Mm_Per_S;\n"
        "      Action       : out Brake_Action;\n"
        "      Brake_Pct    : out Brake_Percent)\n"
        "   is\n"
        "      pragma Unreferenced (Sample_Ns, Now_Ns, Gap_Mm, Closing_Rate);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Satisfy all 4 disjoint Contract_Cases.\n"
        "      Action := Action_Unimplemented;\n"
        "      Brake_Pct := 0;\n"
        "   end Evaluate_Ttc;\n"
        "\n"
        "end Watchdog_Ttc_Gate;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Watchdog_Ttc_Gate is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Cruise_Clear (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Caution_Boundary (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Emergency_Ttc (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Watchdog_Stale (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Watchdog_Ttc_Gate;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with AUnit.Assertions;  use AUnit.Assertions;\n"
        "with Watchdog_Ttc_Gate; use Watchdog_Ttc_Gate;\n"
        "\n"
        "package body Test_Watchdog_Ttc_Gate is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Cruise_Clear\'Access, "Tier 1: Clear cruise");\n'
        '      Register_Routine (T, Test_Tier2_Caution_Boundary\'Access, "Tier 2: Caution TTC");\n'
        '      Register_Routine (T, Test_Tier3_Emergency_Ttc\'Access, "Tier 3: Emergency TTC");\n'
        '      Register_Routine (T, Test_Tier4_Watchdog_Stale\'Access, "Tier 4: Watchdog");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("04 Contract_Cases Watchdog & TTC");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Cruise_Clear (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Act : Brake_Action;\n"
        "      Pct : Brake_Percent;\n"
        "   begin\n"
        "      Evaluate_Ttc (10_000_000, 20_000_000, 80_000, 20_000, Act, Pct);\n"
        '      Assert (Act = Action_Cruise and then Pct = 0, "4.0s TTC should cruise");\n'
        "   end Test_Tier1_Cruise_Clear;\n"
        "\n"
        "   procedure Test_Tier2_Caution_Boundary (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Act : Brake_Action;\n"
        "      Pct : Brake_Percent;\n"
        "   begin\n"
        "      Evaluate_Ttc (10_000_000, 60_000_000, 50_000, 20_000, Act, Pct);\n"
        '      Assert (Act = Action_Caution_Brake and then Pct = 50, "2.5s TTC caution");\n'
        "   end Test_Tier2_Caution_Boundary;\n"
        "\n"
        "   procedure Test_Tier3_Emergency_Ttc (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Act : Brake_Action;\n"
        "      Pct : Brake_Percent;\n"
        "   begin\n"
        "      Evaluate_Ttc (10_000_000, 20_000_000, 15_000, 20_000, Act, Pct);\n"
        '      Assert (Act = Action_Emergency_Brake and then Pct = 100, "0.75s TTC AEB");\n'
        "   end Test_Tier3_Emergency_Ttc;\n"
        "\n"
        "   procedure Test_Tier4_Watchdog_Stale (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Act : Brake_Action;\n"
        "      Pct : Brake_Percent;\n"
        "   begin\n"
        "      Evaluate_Ttc (10_000_000, 60_000_001, 100_000, 0, Act, Pct);\n"
        '      Assert (Act = Action_Watchdog_Fault and then Pct = 100, "Stale >50ms fault");\n'
        "      Evaluate_Ttc (20_000_000, 19_999_999, 100_000, 0, Act, Pct);\n"
        '      Assert (Act = Action_Watchdog_Fault and then Pct = 100, "Rewind fault");\n'
        "   end Test_Tier4_Watchdog_Stale;\n"
        "\n"
        "end Test_Watchdog_Ttc_Gate;\n"
    )
    return CurriculumModule(
        module_id="04",
        order=4,
        slug="04_contract_cases_watchdog_ttc",
        title="Disjoint Contract_Cases, Expression Functions & TTC Brake Gate",
        track="spark",
        prefix="TTC",
        assurance_tier="Gold",
        ada_unit_names=("Watchdog_Ttc_Gate",),
        scenario_summary=(
            "Autonomous Emergency Braking (AEB) radar supervisor combining a 50 ms "
            "64-bit monotonic timestamp watchdog with division-free Time-To-Collision "
            "(TTC) cross-multiplication thresholds."
        ),
        spark_focus=(
            "Disjoint and complete `Contract_Cases` (automatically verified by "
            "`gnatprove` to partition 100% of preconditions without overlap!), "
            "spec-inlined expression functions, and Ada 2022 `declare` expressions."
        ),
        common_trap=(
            "Dividing `Gap_Mm / Closing_Rate` directly (which raises divide-by-zero on "
            "`Closing_Rate = 0` and truncates sub-second precision) instead of "
            "64-bit cross-multiplication `Gap_Mm * 1000 <= Closing_Rate * Threshold_Ms`."
        ),
        ug_citations=(
            "Sec. 5.2.3 Contract Cases (`Contract_Cases` disjointness & completeness): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html",
            "Sec. 5.5.13 Declare Expressions: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html",
        ),
        rm_citations=(
            "SPARK RM Sec. 4.4 Declare Expressions & Sec. 6.1.3 Contract_Cases: "
            "https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html",
        ),
        requirements=(
            RequirementItem(
                req_id="TTC-REQ-001",
                summary="Command `Action_Watchdog_Fault` and `100%` brake on stale (`> 50 ms`) or rewound timestamps.",
                verification="`Contract_Cases` branch 1 + Tier 4 test",
            ),
            RequirementItem(
                req_id="TTC-REQ-002",
                summary="Command `Action_Emergency_Brake` (`100%`) when fresh radar shows `TTC <= 1_200 ms`.",
                verification="`Contract_Cases` branch 2 + Tier 3 test",
            ),
            RequirementItem(
                req_id="TTC-REQ-003",
                summary="Command `Action_Caution_Brake` (`50%`) when fresh radar shows `1_200 ms < TTC <= 2_500 ms`.",
                verification="`Contract_Cases` branch 3 + Tier 2 test",
            ),
            RequirementItem(
                req_id="TTC-REQ-004",
                summary="Command `Action_Cruise` (`0%`) when fresh radar shows `TTC > 2_500 ms` or zero closing rate.",
                verification="`Contract_Cases` branch 4 + Tier 1 test",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Expression Function",
                c_cpp_python_view="`constexpr bool is_fresh(...)` in header",
                ada2022_spark_idiom="`function Is_Fresh (...) return Boolean is (...);`",
                safety_guarantee="SMT solver automatically unfolds body into caller proofs.",
            ),
            SyntaxDeltaRow(
                concept="`declare` Expression",
                c_cpp_python_view="IIFE lambda `[&]{ auto x = ...; return ...; }()`",
                ada2022_spark_idiom="`(declare X : constant T := ...; begin Expr)`",
                safety_guarantee="Side-effect-free local bindings inside pure contracts.",
            ),
            SyntaxDeltaRow(
                concept="`Contract_Cases`",
                c_cpp_python_view="Unchecked comments or unit tests per branch",
                ada2022_spark_idiom="`Contract_Cases => (G1 => P1, G2 => P2, ...)`",
                safety_guarantee="Proves guards are mutually exclusive and cover 100% of inputs.",
            ),
        ),
        primer_notes=(
            "Reuse `Is_Radar_Fresh` and `Ttc_At_Most_Ms` directly in `Evaluate_Ttc` so proof aligns with the spec.",
            "Note how `Emergency_Ttc_Ms < Caution_Ttc_Ms` implies `Ttc_At_Most_Ms (..., 1200) => Ttc_At_Most_Ms (..., 2500)`.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/watchdog_ttc_gate.ads", content=ads),
            ExerciseFile(relative_path="src/watchdog_ttc_gate.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_watchdog_ttc_gate.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_watchdog_ttc_gate.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Watchdog_Ttc_Gate"),
        ),
    )


def _module_05() -> CurriculumModule:
    """Build Module 05: Modular Ring Buffer, Type_Invariant & Ghost Functions.

    Returns:
        Module 05 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "\n"
        "package Sensor_Ring_Buffer\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Capacity : constant := 8;\n"
        "   subtype Ring_Count is Natural range 0 .. Capacity;\n"
        "\n"
        "   type Lidar_Sample is record\n"
        "      Timestamp_Ns : Unsigned_64 := 0;\n"
        "      Range_Mm     : Unsigned_32 := 0;\n"
        "   end record;\n"
        "\n"
        "   Zero_Sample : constant Lidar_Sample := (Timestamp_Ns => 0, Range_Mm => 0);\n"
        "\n"
        "   type Ring_Buffer is private with Default_Initial_Condition => Is_Empty (Ring_Buffer);\n"
        "\n"
        "   function Length (Ring : Ring_Buffer) return Ring_Count\n"
        "   with Global => null;\n"
        "\n"
        "   function Is_Empty (Ring : Ring_Buffer) return Boolean\n"
        "   is (Length (Ring) = 0)\n"
        "   with Global => null;\n"
        "\n"
        "   function Is_Full (Ring : Ring_Buffer) return Boolean\n"
        "   is (Length (Ring) = Capacity)\n"
        "   with Global => null;\n"
        "\n"
        "   function Ghost_Front (Ring : Ring_Buffer) return Lidar_Sample\n"
        "   with Ghost => Static, Global => null, Pre => not Is_Empty (Ring);\n"
        "\n"
        "   procedure Clear (Ring : out Ring_Buffer)\n"
        "   with Global => null, Always_Terminates, Post => Is_Empty (Ring);\n"
        "\n"
        "   procedure Try_Push (Ring : in out Ring_Buffer; Sample : Lidar_Sample; Pushed : out Boolean)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       (if Is_Full (Ring'Old)\n"
        "        then not Pushed and then Length (Ring) = Capacity\n"
        "        else\n"
        "          Pushed\n"
        "          and then Length (Ring) = Length (Ring'Old) + 1\n"
        "          and then (if Is_Empty (Ring'Old)\n"
        "                    then Ghost_Front (Ring) = Sample\n"
        "                    else Ghost_Front (Ring) = Ghost_Front (Ring'Old)));\n"
        "\n"
        "   procedure Try_Pop (Ring : in out Ring_Buffer; Sample : out Lidar_Sample; Popped : out Boolean)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       (if Is_Empty (Ring'Old)\n"
        "        then not Popped and then Sample = Zero_Sample and then Is_Empty (Ring)\n"
        "        else\n"
        "          Popped\n"
        "          and then Sample = Ghost_Front (Ring'Old)\n"
        "          and then Length (Ring) = Length (Ring'Old) - 1);\n"
        "\n"
        "private\n"
        "   type Slot_Index is mod Capacity;\n"
        "   type Sample_Storage is array (Slot_Index) of Lidar_Sample;\n"
        "\n"
        "   type Ring_Buffer is record\n"
        "      Slots : Sample_Storage := [others => Zero_Sample];\n"
        "      Head  : Slot_Index := 0;\n"
        "      Tail  : Slot_Index := 0;\n"
        "      Count : Ring_Count := 0;\n"
        "   end record\n"
        "   with\n"
        "     Type_Invariant =>\n"
        "       Ring_Buffer.Tail = Ring_Buffer.Head + Slot_Index (Ring_Buffer.Count mod Capacity);\n"
        "\n"
        "   function Length (Ring : Ring_Buffer) return Ring_Count\n"
        "   is (Ring.Count);\n"
        "\n"
        "   function Ghost_Front (Ring : Ring_Buffer) return Lidar_Sample\n"
        "   is (Ring.Slots (Ring.Head));\n"
        "\n"
        "end Sensor_Ring_Buffer;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Sensor_Ring_Buffer\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Clear (Ring : out Ring_Buffer) is\n"
        "   begin\n"
        "      Ring := (Slots => [others => Zero_Sample], Head => 0, Tail => 0, Count => 0);\n"
        "   end Clear;\n"
        "\n"
        "   procedure Try_Push (Ring : in out Ring_Buffer; Sample : Lidar_Sample; Pushed : out Boolean) is\n"
        "      pragma Unreferenced (Sample);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Enqueue at Ring.Tail using mod 2**3 arithmetic\n"
        "      --  while preserving Ring_Buffer's Type_Invariant.\n"
        "      Clear (Ring);\n"
        "      Pushed := False;\n"
        "   end Try_Push;\n"
        "\n"
        "   procedure Try_Pop (Ring : in out Ring_Buffer; Sample : out Lidar_Sample; Popped : out Boolean) is\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Dequeue from Ring.Head while preserving Type_Invariant.\n"
        "      Clear (Ring);\n"
        "      Sample := Zero_Sample;\n"
        "      Popped := False;\n"
        "   end Try_Pop;\n"
        "\n"
        "end Sensor_Ring_Buffer;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Sensor_Ring_Buffer is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Fifo_Order (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Full_Backpressure (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Empty_Underflow (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Modular_Wraparound (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Sensor_Ring_Buffer;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with AUnit.Assertions;   use AUnit.Assertions;\n"
        "with Interfaces;         use Interfaces;\n"
        "with Sensor_Ring_Buffer; use Sensor_Ring_Buffer;\n"
        "\n"
        "package body Test_Sensor_Ring_Buffer is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Fifo_Order\'Access, "Tier 1: FIFO order");\n'
        '      Register_Routine (T, Test_Tier2_Full_Backpressure\'Access, "Tier 2: Full ring");\n'
        '      Register_Routine (T, Test_Tier3_Empty_Underflow\'Access, "Tier 3: Empty pop");\n'
        '      Register_Routine (T, Test_Tier4_Modular_Wraparound\'Access, "Tier 4: Wrap");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("05 Ring Buffer Modular & Ghost");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Fifo_Order (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      R     : Ring_Buffer;\n"
        "      Ok    : Boolean;\n"
        "      Out_S : Lidar_Sample;\n"
        "   begin\n"
        "      Clear (R);\n"
        "      Try_Push (R, (Timestamp_Ns => 100, Range_Mm => 1_200), Ok);\n"
        '      Assert (Ok and then Length (R) = 1, "First push must succeed");\n'
        "      Try_Push (R, (Timestamp_Ns => 200, Range_Mm => 1_500), Ok);\n"
        '      Assert (Ok and then Length (R) = 2, "Second push must succeed");\n'
        "      Try_Pop (R, Out_S, Ok);\n"
        '      Assert (Ok and then Out_S.Range_Mm = 1_200, "FIFO pop first element");\n'
        "      Try_Pop (R, Out_S, Ok);\n"
        '      Assert (Ok and then Out_S.Range_Mm = 1_500, "FIFO pop second element");\n'
        "   end Test_Tier1_Fifo_Order;\n"
        "\n"
        "   procedure Test_Tier2_Full_Backpressure (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      R  : Ring_Buffer;\n"
        "      Ok : Boolean;\n"
        "   begin\n"
        "      Clear (R);\n"
        "      for I in 1 .. Capacity loop\n"
        "         Try_Push (R, (Timestamp_Ns => Unsigned_64 (I), Range_Mm => 900), Ok);\n"
        '         Assert (Ok, "Push within capacity must succeed");\n'
        "      end loop;\n"
        '      Assert (Is_Full (R), "Ring must report Is_Full at Capacity");\n'
        "      Try_Push (R, (Timestamp_Ns => 999, Range_Mm => 10), Ok);\n"
        '      Assert (not Ok and then Length (R) = Capacity, "9th push must reject");\n'
        "   end Test_Tier2_Full_Backpressure;\n"
        "\n"
        "   procedure Test_Tier3_Empty_Underflow (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      R     : Ring_Buffer;\n"
        "      Ok    : Boolean;\n"
        "      Out_S : Lidar_Sample;\n"
        "   begin\n"
        "      Clear (R);\n"
        "      Try_Pop (R, Out_S, Ok);\n"
        '      Assert (not Ok and then Out_S = Zero_Sample, "Empty pop must fail cleanly");\n'
        "   end Test_Tier3_Empty_Underflow;\n"
        "\n"
        "   procedure Test_Tier4_Modular_Wraparound (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      R     : Ring_Buffer;\n"
        "      Ok    : Boolean;\n"
        "      Out_S : Lidar_Sample;\n"
        "   begin\n"
        "      Clear (R);\n"
        "      for Step in Unsigned_32 range 1 .. 20 loop\n"
        "         Try_Push (R, (Timestamp_Ns => Unsigned_64 (Step), Range_Mm => Step), Ok);\n"
        '         Assert (Ok, "Wrap-around push failed");\n'
        "         Try_Pop (R, Out_S, Ok);\n"
        '         Assert (Ok and then Out_S.Range_Mm = Step, "Wrap-around pop mismatch");\n'
        "      end loop;\n"
        '      Assert (Is_Empty (R), "Ring must end empty after 20 push/pop pairs");\n'
        "   end Test_Tier4_Modular_Wraparound;\n"
        "\n"
        "end Test_Sensor_Ring_Buffer;\n"
    )
    return CurriculumModule(
        module_id="05",
        order=5,
        slug="05_ring_buffer_modular_ghost",
        title="Fixed-Capacity Modular Sensor Ring Buffer, Type_Invariant & Ghost Model",
        track="spark",
        prefix="RING",
        assurance_tier="Gold",
        ada_unit_names=("Sensor_Ring_Buffer",),
        scenario_summary=(
            "Zero-allocation LiDAR scan ring buffer with `mod 8` wrap-around indices, "
            "encapsulated representation invariants, and `Ghost` front-element contracts."
        ),
        spark_focus=(
            "Private record encapsulation, `Default_Initial_Condition`, `Type_Invariant` "
            "linking `Head`, `Tail`, and `Count` modulo `2**3`, and zero-footprint "
            "`with Ghost => Static` specification functions (`0` `_*___ghost_*` symbols)."
        ),
        common_trap=(
            "Mutating `Ring.Slots (Ring.Tail)` when `Ring.Count = 0` without proving "
            "`Ring.Tail = Ring.Head` (which follows automatically from `Type_Invariant` "
            "when `Count = 0`!), or breaking `Tail = Head + Slot_Index (Count mod Capacity)` on boundary exit."
        ),
        ug_citations=(
            "Sec. 5.3.2 Type Invariants & Default_Initial_Condition: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/package_contracts.html",
            "Sec. 5.5.15 Ghost Code (`with Ghost`): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html",
        ),
        rm_citations=(
            "SPARK RM Sec. 6.9 Ghost Entities & Sec. 7.3.2 Type Invariants: "
            "https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html",
        ),
        requirements=(
            RequirementItem(
                req_id="RING-REQ-001",
                summary="Maintain `Tail = Head + Slot_Index (Count mod Capacity)` across every public boundary.",
                verification="Gold `Type_Invariant` proof + Tier 4 wrap-around test",
            ),
            RequirementItem(
                req_id="RING-REQ-002",
                summary="Reject `Try_Push` cleanly with `Pushed = False` when `Is_Full (Ring)` holds.",
                verification="Gold `Post` + Tier 2 backpressure test",
            ),
            RequirementItem(
                req_id="RING-REQ-003",
                summary="Preserve `Ghost_Front` on non-empty push and set `Ghost_Front = Sample` on empty push.",
                verification="Gold `Ghost` `Post` + Tier 1 FIFO test",
            ),
            RequirementItem(
                req_id="RING-REQ-004",
                summary="Return `Ghost_Front (Ring'Old)` on non-empty `Try_Pop` and `Zero_Sample` when empty.",
                verification="Gold `Post` + Tier 1 & Tier 3 tests",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Modular Index",
                c_cpp_python_view="`(tail + 1) & (CAP - 1)` bitmask",
                ada2022_spark_idiom="`type Slot_Index is mod 8; Tail := @ + 1;`",
                safety_guarantee="Compiler lowers `+ 1` to bitmask and proves array bounds.",
            ),
            SyntaxDeltaRow(
                concept="`Type_Invariant`",
                c_cpp_python_view="`assert(check_rep())` debug-only check",
                ada2022_spark_idiom="`with Type_Invariant => Ring.Tail = ...`",
                safety_guarantee="Checked mathematically on exit of every public subprogram.",
            ),
            SyntaxDeltaRow(
                concept="`Ghost => Static` Function",
                c_cpp_python_view="Test-only observer method polluting binary",
                ada2022_spark_idiom="`function Ghost_Front (...) with Ghost => Static;`",
                safety_guarantee="Erased pre-codegen to 0 instructions and 0 `___ghost_` symbols.",
            ),
        ),
        primer_notes=(
            "When `Count in 1 .. Capacity - 1`, `Type_Invariant` guarantees `Tail /= Head`, so writing `Slots (Tail)` cannot overwrite `Slots (Head)`!",
            "Increment `Tail := @ + 1;` and `Count := @ + 1;` together before returning from `Try_Push`.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/sensor_ring_buffer.ads", content=ads),
            ExerciseFile(relative_path="src/sensor_ring_buffer.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_sensor_ring_buffer.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_sensor_ring_buffer.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Sensor_Ring_Buffer"),
        ),
    )


def _module_06() -> CurriculumModule:
    """Build Module 06: Redundant TMR Sensor Voter & SPARKlib Lemmas.

    Returns:
        Module 06 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "\n"
        "package Tmr_Sensor_Voter\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Max_Yaw_Mdeg_S : constant := 300_000;\n"
        "   subtype Yaw_Rate_Mdeg_S is Integer range -Max_Yaw_Mdeg_S .. Max_Yaw_Mdeg_S;\n"
        "   subtype Spread_Limit is Positive range 1 .. 50_000;\n"
        "   subtype Gain_Divisor is Positive range 1 .. 1_000;\n"
        "\n"
        "   type Voter_Health is\n"
        "     (Voter_Healthy_3oo3,\n"
        "      Voter_Degraded_Ab,\n"
        "      Voter_Degraded_Ac,\n"
        "      Voter_Degraded_Bc,\n"
        "      Voter_Fault_Disagree,\n"
        "      Voter_Unimplemented);\n"
        "\n"
        "   type Vote_Result is record\n"
        "      Voted_Rate : Yaw_Rate_Mdeg_S := 0;\n"
        "      Health     : Voter_Health := Voter_Fault_Disagree;\n"
        "   end record;\n"
        "\n"
        "   function Within_Tolerance\n"
        "     (X : Yaw_Rate_Mdeg_S; Y : Yaw_Rate_Mdeg_S; Tolerance : Spread_Limit) return Boolean\n"
        "   is (abs (X - Y) <= Tolerance);\n"
        "\n"
        "   procedure Vote_Triad\n"
        "     (Ch_A      : Yaw_Rate_Mdeg_S;\n"
        "      Ch_B      : Yaw_Rate_Mdeg_S;\n"
        "      Ch_C      : Yaw_Rate_Mdeg_S;\n"
        "      Tolerance : Spread_Limit;\n"
        "      Result    : out Vote_Result)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       Result.Health /= Voter_Unimplemented\n"
        "       and then (if Within_Tolerance (Ch_A, Ch_B, Tolerance)\n"
        "                   and then Within_Tolerance (Ch_B, Ch_C, Tolerance)\n"
        "                   and then Within_Tolerance (Ch_A, Ch_C, Tolerance)\n"
        "                 then\n"
        "                   Result.Health = Voter_Healthy_3oo3\n"
        "                   and then Result.Voted_Rate = (Ch_A + Ch_B + Ch_C) / 3\n"
        "                 elsif Within_Tolerance (Ch_A, Ch_B, Tolerance)\n"
        "                 then\n"
        "                   Result.Health = Voter_Degraded_Ab and then Result.Voted_Rate = (Ch_A + Ch_B) / 2\n"
        "                 elsif Within_Tolerance (Ch_A, Ch_C, Tolerance)\n"
        "                 then\n"
        "                   Result.Health = Voter_Degraded_Ac and then Result.Voted_Rate = (Ch_A + Ch_C) / 2\n"
        "                 elsif Within_Tolerance (Ch_B, Ch_C, Tolerance)\n"
        "                 then\n"
        "                   Result.Health = Voter_Degraded_Bc and then Result.Voted_Rate = (Ch_B + Ch_C) / 2\n"
        "                 else Result.Health = Voter_Fault_Disagree and then Result.Voted_Rate = 0);\n"
        "\n"
        "   procedure Scale_Monotonic_Pair\n"
        "     (Low_Rate    : Yaw_Rate_Mdeg_S;\n"
        "      High_Rate   : Yaw_Rate_Mdeg_S;\n"
        "      Divisor     : Gain_Divisor;\n"
        "      Scaled_Low  : out Yaw_Rate_Mdeg_S;\n"
        "      Scaled_High : out Yaw_Rate_Mdeg_S;\n"
        "      Valid       : out Boolean)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Pre    => Low_Rate <= High_Rate,\n"
        "     Post   =>\n"
        "       Valid\n"
        "       and then Scaled_Low = Low_Rate / Divisor\n"
        "       and then Scaled_High = High_Rate / Divisor\n"
        "       and then Scaled_Low <= Scaled_High;\n"
        "end Tmr_Sensor_Voter;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "with SPARK.Lemmas.Integer_Arithmetic;\n"
        "pragma Unreferenced (SPARK.Lemmas.Integer_Arithmetic);\n"
        "\n"
        "package body Tmr_Sensor_Voter\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Vote_Triad\n"
        "     (Ch_A      : Yaw_Rate_Mdeg_S;\n"
        "      Ch_B      : Yaw_Rate_Mdeg_S;\n"
        "      Ch_C      : Yaw_Rate_Mdeg_S;\n"
        "      Tolerance : Spread_Limit;\n"
        "      Result    : out Vote_Result)\n"
        "   is\n"
        "      pragma Unreferenced (Ch_A, Ch_B, Ch_C, Tolerance);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Implement 3oo3 / 2oo3 fault-tolerant TMR voter.\n"
        "      Result := (Voted_Rate => 0, Health => Voter_Unimplemented);\n"
        "   end Vote_Triad;\n"
        "\n"
        "   procedure Scale_Monotonic_Pair\n"
        "     (Low_Rate    : Yaw_Rate_Mdeg_S;\n"
        "      High_Rate   : Yaw_Rate_Mdeg_S;\n"
        "      Divisor     : Gain_Divisor;\n"
        "      Scaled_Low  : out Yaw_Rate_Mdeg_S;\n"
        "      Scaled_High : out Yaw_Rate_Mdeg_S;\n"
        "      Valid       : out Boolean)\n"
        "   is\n"
        "      pragma Unreferenced (Low_Rate, High_Rate, Divisor);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Invoke SPARK.Lemmas.Integer_Arithmetic.\n"
        "      --  Lemma_Div_Is_Monotonic (Low_Rate, High_Rate, Divisor) and scale.\n"
        "      Scaled_Low := 0;\n"
        "      Scaled_High := 0;\n"
        "      Valid := False;\n"
        "   end Scale_Monotonic_Pair;\n"
        "\n"
        "end Tmr_Sensor_Voter;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Tmr_Sensor_Voter is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Healthy_3oo3 (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Extreme_Bounds (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Degraded_2oo3 (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Total_Disagree (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Tmr_Sensor_Voter;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with AUnit.Assertions; use AUnit.Assertions;\n"
        "with Tmr_Sensor_Voter; use Tmr_Sensor_Voter;\n"
        "\n"
        "package body Test_Tmr_Sensor_Voter is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Healthy_3oo3\'Access, "Tier 1: 3oo3 healthy");\n'
        '      Register_Routine (T, Test_Tier2_Extreme_Bounds\'Access, "Tier 2: Max bounds");\n'
        '      Register_Routine (T, Test_Tier3_Degraded_2oo3\'Access, "Tier 3: 2oo3 voter");\n'
        '      Register_Routine (T, Test_Tier4_Total_Disagree\'Access, "Tier 4: 3-way fault");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("06 Redundant Sensor Voter & SPARKlib");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Healthy_3oo3 (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Res : Vote_Result;\n"
        "   begin\n"
        "      Vote_Triad (1_200, 1_230, 1_260, 100, Res);\n"
        '      Assert (Res.Health = Voter_Healthy_3oo3, "Expected 3oo3 healthy");\n'
        '      Assert (Res.Voted_Rate = 1_230, "Expected triad mean 1230");\n'
        "   end Test_Tier1_Healthy_3oo3;\n"
        "\n"
        "   procedure Test_Tier2_Extreme_Bounds (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Res : Vote_Result;\n"
        "      Lo  : Yaw_Rate_Mdeg_S;\n"
        "      Hi  : Yaw_Rate_Mdeg_S;\n"
        "      Ok  : Boolean;\n"
        "   begin\n"
        "      Vote_Triad (300_000, 300_000, 300_000, 50, Res);\n"
        "      Assert\n"
        "        (Res.Health = Voter_Healthy_3oo3 and then Res.Voted_Rate = 300_000,\n"
        '         "Max triad sum 900_000 must not overflow");\n'
        "      Scale_Monotonic_Pair (-250_000, 250_000, 10, Lo, Hi, Ok);\n"
        '      Assert (Ok and then Lo = -25_000 and then Hi = 25_000, "Monotonic scale");\n'
        "   end Test_Tier2_Extreme_Bounds;\n"
        "\n"
        "   procedure Test_Tier3_Degraded_2oo3 (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Res : Vote_Result;\n"
        "   begin\n"
        "      Vote_Triad (5_000, 290_000, 5_040, 100, Res);\n"
        '      Assert (Res.Health = Voter_Degraded_Ac, "Outlier Ch_B must isolate AC");\n'
        '      Assert (Res.Voted_Rate = 5_020, "Pair AC mean must be 5020");\n'
        "   end Test_Tier3_Degraded_2oo3;\n"
        "\n"
        "   procedure Test_Tier4_Total_Disagree (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Res : Vote_Result;\n"
        "   begin\n"
        "      Vote_Triad (-100_000, 0, 100_000, 500, Res);\n"
        '      Assert (Res.Health = Voter_Fault_Disagree, "3-way spread must fault");\n'
        '      Assert (Res.Voted_Rate = 0, "Disagreement must output fail-safe 0");\n'
        "   end Test_Tier4_Total_Disagree;\n"
        "\n"
        "end Test_Tmr_Sensor_Voter;\n"
    )
    return CurriculumModule(
        module_id="06",
        order=6,
        slug="06_redundant_sensor_voter_sparklib",
        title="Triple-Modular Redundancy (TMR) Sensor Voter & SPARKlib Lemmas",
        track="spark",
        prefix="TMR",
        assurance_tier="Gold",
        ada_unit_names=("Tmr_Sensor_Voter",),
        uses_sparklib=True,
        scenario_summary=(
            "Autonomous vehicle Triple-Modular Redundancy (TMR) IMU yaw-rate voter "
            "isolating single-sensor runaways (`2oo3`) and invoking `SPARKlib` "
            "division monotonicity lemmas."
        ),
        spark_focus=(
            "Overflow-checked triad summation (`±300_000 * 3` within 32-bit `Integer`), "
            "`2oo3` pair isolation precedence, and `SPARK.Lemmas.Integer_Arithmetic` "
            "(`Lemma_Div_Is_Monotonic`) from `sparklib.gpr`."
        ),
        common_trap=(
            "Summing wider sensor types without checking intermediate `Integer'Last` "
            "headroom (`3 * 300_000 = 900_000 << 2_147_483_647`), or leaving "
            "`pragma Unreferenced (SPARK.Lemmas.Integer_Arithmetic);` in place after calling the lemma."
        ),
        ug_citations=(
            "Sec. 5.11 SPARK Libraries & Sec. 5.11.7 SPARK Lemma Library (`SPARK.Lemmas`): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/spark_libraries.html",
        ),
        rm_citations=(
            "SPARK RM Sec. 6.9 Ghost Lemma Procedures: "
            "https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html",
        ),
        requirements=(
            RequirementItem(
                req_id="TMR-REQ-001",
                summary="Vote `(Ch_A + Ch_B + Ch_C) / 3` with `Voter_Healthy_3oo3` when all pairs lie within `Tolerance`.",
                verification="Silver overflow proof + Gold `Post` + Tier 1 & Tier 2 tests",
            ),
            RequirementItem(
                req_id="TMR-REQ-002",
                summary="Isolate single-channel outlier and vote agreeing pair mean (`AB`, `AC`, or `BC`).",
                verification="Gold `Post` + Tier 3 degraded-mode test",
            ),
            RequirementItem(
                req_id="TMR-REQ-003",
                summary="Output `0` and `Voter_Fault_Disagree` when no pair agrees within `Tolerance`.",
                verification="Gold `Post` + Tier 4 disagreement test",
            ),
            RequirementItem(
                req_id="TMR-REQ-004",
                summary="Prove `Low_Rate / Divisor <= High_Rate / Divisor` via `SPARK.Lemmas.Integer_Arithmetic`.",
                verification="`Lemma_Div_Is_Monotonic` + Gold `Post` + Tier 2 test",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Checked Arithmetic",
                c_cpp_python_view="Signed C/C++ overflow is UB; requires `<stdckdint.h>`",
                ada2022_spark_idiom="Silver AoRTE proves `Ch_A + Ch_B + Ch_C` cannot overflow",
                safety_guarantee="Compile-time proof that intermediate arithmetic fits 32-bit `Integer`.",
            ),
            SyntaxDeltaRow(
                concept="`SPARKlib` Lemmas",
                c_cpp_python_view="No non-linear integer division proof hints",
                ada2022_spark_idiom="`SPARK.Lemmas.Integer_Arithmetic.Lemma_Div_Is_Monotonic (...)`",
                safety_guarantee="Coq/SMT-proved ghost call discharges non-linear division VCs.",
            ),
        ),
        primer_notes=(
            "Remove `pragma Unreferenced (SPARK.Lemmas.Integer_Arithmetic);` when you call `Lemma_Div_Is_Monotonic`.",
            "Match the exact `if ... elsif ...` pair-agreement order (`AB`, `AC`, `BC`) specified in `Vote_Triad`'s `Post`.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/tmr_sensor_voter.ads", content=ads),
            ExerciseFile(relative_path="src/tmr_sensor_voter.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_tmr_sensor_voter.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_tmr_sensor_voter.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Tmr_Sensor_Voter"),
        ),
    )


MODULES_01_TO_06: tuple[CurriculumModule, ...] = (
    _module_01(),
    _module_02(),
    _module_03(),
    _module_04(),
    _module_05(),
    _module_06(),
)
