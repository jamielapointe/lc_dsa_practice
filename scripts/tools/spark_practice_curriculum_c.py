"""Curriculum modules 13 and 14 (IEEE-754 binary64 CBF & Variant-Record Simplex HSM)."""

from scripts.tools.spark_practice_models import (
    CurriculumModule,
    ExerciseFile,
    RequirementItem,
    SyntaxDeltaRow,
)
from scripts.tools.spark_practice_templates import render_aunit_runner_and_suite


def _module_13() -> CurriculumModule:
    """Build Module 13: IEEE-754 binary64 CBF Float-Hygiene & Rounding-Slack Lemmas.

    Returns:
        Module 13 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "\n"
        "package Cbf_Float_Hygiene\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Max_Distance_M    : constant := 10_000.0;\n"
        "   Max_Speed_Mps     : constant := 200.0;\n"
        "   Min_Decel_Mps2    : constant := 0.5;\n"
        "   Max_Decel_Mps2    : constant := 50.0;\n"
        "   Min_Slack_64      : constant := 1.0E-9;\n"
        "   Max_Slack_64      : constant := 1.0;\n"
        "   Max_Barrier_Abs   : constant := 2.0E6;\n"
        "   Max_Cbf_State_Abs : constant := 1_000.0;\n"
        "   Max_Cbf_Gain_Abs  : constant := 100.0;\n"
        "   Max_Torque_Abs    : constant := 500.0;\n"
        "\n"
        "   subtype Signed_Distance_64 is IEEE_Float_64 range -Max_Distance_M .. Max_Distance_M;\n"
        "   subtype Velocity_64 is IEEE_Float_64 range -Max_Speed_Mps .. Max_Speed_Mps;\n"
        "   subtype Braking_Decel_64 is IEEE_Float_64 range Min_Decel_Mps2 .. Max_Decel_Mps2;\n"
        "   subtype Rounding_Slack_64 is IEEE_Float_64 range Min_Slack_64 .. Max_Slack_64;\n"
        "   subtype Barrier_Margin_64 is IEEE_Float_64 range -Max_Barrier_Abs .. Max_Barrier_Abs;\n"
        "\n"
        "   subtype Class_K_Alpha_64 is IEEE_Float_64 range 0.0 .. 1.0;\n"
        "   subtype Cbf_State_64 is IEEE_Float_64 range -Max_Cbf_State_Abs .. Max_Cbf_State_Abs;\n"
        "   subtype Cbf_Gain_64 is IEEE_Float_64 range -Max_Cbf_Gain_Abs .. Max_Cbf_Gain_Abs;\n"
        "   subtype Torque_64 is IEEE_Float_64 range -Max_Torque_Abs .. Max_Torque_Abs;\n"
        "\n"
        "   Conservative_Delta_Fp : constant Rounding_Slack_64 := 1.0E-6;\n"
        "\n"
        "   type Cbf_Gate_Status is\n"
        "     (Cbf_Pass_Nominal,\n"
        "      Cbf_Intervene_Backup,\n"
        "      Cbf_Fail_Hard_Envelope,\n"
        "      Cbf_Reject_Non_Finite,\n"
        "      Cbf_Reject_Out_Of_Bounds,\n"
        "      Cbf_Unimplemented);\n"
        "\n"
        "   type Raw_Affine_Cbf_Input is record\n"
        "      H_Now     : IEEE_Float_64 := 0.0;\n"
        "      Alpha     : IEEE_Float_64 := 0.2;\n"
        "      Lf_H      : IEEE_Float_64 := 0.0;\n"
        "      Lg_H      : IEEE_Float_64 := 0.0;\n"
        "      U_Nominal : IEEE_Float_64 := 0.0;\n"
        "      U_Backup  : IEEE_Float_64 := 0.0;\n"
        "      Delta_Fp  : IEEE_Float_64 := Conservative_Delta_Fp;\n"
        "   end record;\n"
        "\n"
        "   type Cbf_Gate_Decision is record\n"
        "      Status           : Cbf_Gate_Status := Cbf_Reject_Non_Finite;\n"
        "      Applied_Torque   : Torque_64 := 0.0;\n"
        "      Certified_Margin : Barrier_Margin_64 := 0.0;\n"
        "   end record;\n"
        "\n"
        "   procedure Lemma_Velocity_Square_Bounded (V : Velocity_64)\n"
        "   with\n"
        "     Ghost  => Static,\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   => V * V >= 0.0 and then V * V <= Max_Speed_Mps * Max_Speed_Mps;\n"
        "\n"
        "   procedure Lemma_Slack_Prevents_Zero_Absorption\n"
        "     (Raw_Margin : IEEE_Float_64; Slack : Rounding_Slack_64)\n"
        "   with\n"
        "     Ghost  => Static,\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Pre    => Raw_Margin in -1.5E6 .. 1.5E6,\n"
        "     Post   =>\n"
        "       Raw_Margin - Slack in Barrier_Margin_64\n"
        "       and then (if Raw_Margin - Slack >= 0.0 then Raw_Margin > 0.0);\n"
        "\n"
        "   procedure Lemma_Affine_Margin_Bounded\n"
        "     (Alpha : Class_K_Alpha_64;\n"
        "      H_Now : Cbf_State_64;\n"
        "      Lf_H  : Cbf_State_64;\n"
        "      Lg_H  : Cbf_Gain_64;\n"
        "      U_Cmd : Torque_64)\n"
        "   with\n"
        "     Ghost  => Static,\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   => ((Alpha * H_Now + Lf_H) + Lg_H * U_Cmd) in -52_000.0 .. 52_000.0;\n"
        "\n"
        "   procedure Evaluate_Stopping_Distance_Cbf\n"
        "     (Gap_M      : Signed_Distance_64;\n"
        "      Speed_Mps  : Velocity_64;\n"
        "      Max_Decel  : Braking_Decel_64;\n"
        "      Slack      : Rounding_Slack_64;\n"
        "      Margin_Out : out Barrier_Margin_64;\n"
        "      Is_Safe    : out Boolean)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       Margin_Out = (2.0 * Max_Decel * Gap_M - Speed_Mps * Speed_Mps) - Slack\n"
        "       and then Is_Safe = (Margin_Out >= 0.0)\n"
        "       and then (if Is_Safe then 2.0 * Max_Decel * Gap_M - Speed_Mps * Speed_Mps > 0.0);\n"
        "\n"
        "   procedure Evaluate_Affine_Cbf_Gate\n"
        "     (Raw_Sample : Raw_Affine_Cbf_Input; Decision : out Cbf_Gate_Decision)\n"
        "   with\n"
        "     --  SAFETY: Untrusted binary64 sensor/planner CBF packet checked via 'Valid_Scalars\n"
        "     --  before constrained IEEE_Float_64 arithmetic.\n"
        "     Potentially_Invalid => Raw_Sample,\n"
        "     Global              => null,\n"
        "     Always_Terminates,\n"
        "     Post                =>\n"
        "       Decision.Status /= Cbf_Unimplemented\n"
        "       and then (if not Raw_Sample'Valid_Scalars then Decision.Status = Cbf_Reject_Non_Finite)\n"
        "       and then (if Decision.Status = Cbf_Pass_Nominal\n"
        "                 then\n"
        "                   Raw_Sample'Valid_Scalars\n"
        "                   and then Decision.Applied_Torque = Raw_Sample.U_Nominal\n"
        "                   and then Decision.Certified_Margin >= 0.0\n"
        "                 elsif Decision.Status = Cbf_Intervene_Backup\n"
        "                 then\n"
        "                   Raw_Sample'Valid_Scalars\n"
        "                   and then Decision.Applied_Torque = Raw_Sample.U_Backup\n"
        "                   and then Decision.Certified_Margin >= 0.0\n"
        "                 elsif Decision.Status in Cbf_Reject_Non_Finite | Cbf_Reject_Out_Of_Bounds\n"
        "                 then Decision.Applied_Torque = 0.0 and then Decision.Certified_Margin = 0.0);\n"
        "end Cbf_Float_Hygiene;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Cbf_Float_Hygiene\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Lemma_Velocity_Square_Bounded (V : Velocity_64) is\n"
        "      pragma Unreferenced (V);\n"
        "   begin\n"
        "      null;\n"
        "   end Lemma_Velocity_Square_Bounded;\n"
        "\n"
        "   procedure Lemma_Slack_Prevents_Zero_Absorption\n"
        "     (Raw_Margin : IEEE_Float_64; Slack : Rounding_Slack_64)\n"
        "   is\n"
        "      pragma Unreferenced (Raw_Margin, Slack);\n"
        "   begin\n"
        "      null;\n"
        "   end Lemma_Slack_Prevents_Zero_Absorption;\n"
        "\n"
        "   procedure Lemma_Affine_Margin_Bounded\n"
        "     (Alpha : Class_K_Alpha_64;\n"
        "      H_Now : Cbf_State_64;\n"
        "      Lf_H  : Cbf_State_64;\n"
        "      Lg_H  : Cbf_Gain_64;\n"
        "      U_Cmd : Torque_64)\n"
        "   is\n"
        "      pragma Unreferenced (Alpha, H_Now, Lf_H, Lg_H, U_Cmd);\n"
        "   begin\n"
        "      null;\n"
        "   end Lemma_Affine_Margin_Bounded;\n"
        "\n"
        "   procedure Evaluate_Stopping_Distance_Cbf\n"
        "     (Gap_M      : Signed_Distance_64;\n"
        "      Speed_Mps  : Velocity_64;\n"
        "      Max_Decel  : Braking_Decel_64;\n"
        "      Slack      : Rounding_Slack_64;\n"
        "      Margin_Out : out Barrier_Margin_64;\n"
        "      Is_Safe    : out Boolean)\n"
        "   is\n"
        "      pragma Unreferenced (Gap_M, Speed_Mps, Max_Decel, Slack);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Invoke Ghost lemmas and compute conservative stopping margin.\n"
        "      Margin_Out := -1.0;\n"
        "      Is_Safe := False;\n"
        "   end Evaluate_Stopping_Distance_Cbf;\n"
        "\n"
        "   procedure Evaluate_Affine_Cbf_Gate\n"
        "     (Raw_Sample : Raw_Affine_Cbf_Input; Decision : out Cbf_Gate_Decision)\n"
        "   is\n"
        "      pragma Unreferenced (Raw_Sample);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Validate Raw_Sample'Valid_Scalars, check physical bounds,\n"
        "      --  and evaluate nominal vs dissipative backup CBF margins with Delta_Fp slack.\n"
        "      Decision := (Status => Cbf_Unimplemented, Applied_Torque => 0.0, Certified_Margin => 0.0);\n"
        "   end Evaluate_Affine_Cbf_Gate;\n"
        "\n"
        "end Cbf_Float_Hygiene;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Cbf_Float_Hygiene is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Nominal_Pass (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Slack_Boundary (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Backup_Fallback (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Nan_Inf_Ingress (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Cbf_Float_Hygiene;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with Ada.Unchecked_Conversion;\n"
        "with AUnit.Assertions;  use AUnit.Assertions;\n"
        "with Cbf_Float_Hygiene; use Cbf_Float_Hygiene;\n"
        "with Interfaces;        use Interfaces;\n"
        "\n"
        "package body Test_Cbf_Float_Hygiene is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Nominal_Pass\'Access, "Tier 1: Nominal CBF pass");\n'
        '      Register_Routine (T, Test_Tier2_Slack_Boundary\'Access, "Tier 2: FP64 slack boundary");\n'
        '      Register_Routine (T, Test_Tier3_Backup_Fallback\'Access, "Tier 3: Backup torque");\n'
        '      Register_Routine (T, Test_Tier4_Nan_Inf_Ingress\'Access, "Tier 4: FP64 NaN/Inf");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("13 IEEE-754 binary64 CBF Float Hygiene");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Nominal_Pass (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Margin  : Barrier_Margin_64;\n"
        "      Is_Safe : Boolean;\n"
        "      Sample  : constant Raw_Affine_Cbf_Input :=\n"
        "        (H_Now     => 2.0,\n"
        "         Alpha     => 0.5,\n"
        "         Lf_H      => -0.2,\n"
        "         Lg_H      => 0.1,\n"
        "         U_Nominal => 5.0,\n"
        "         U_Backup  => -10.0,\n"
        "         Delta_Fp  => 1.0E-6);\n"
        "      Dec     : Cbf_Gate_Decision;\n"
        "   begin\n"
        "      Evaluate_Stopping_Distance_Cbf (50.0, 20.0, 8.0, 1.0E-6, Margin, Is_Safe);\n"
        '      Assert (Is_Safe and then Margin > 399.0, "Stopping distance margin must be safe");\n'
        "      Evaluate_Affine_Cbf_Gate (Sample, Dec);\n"
        '      Assert (Dec.Status = Cbf_Pass_Nominal, "Nominal VLA torque must pass CBF");\n'
        '      Assert (Dec.Applied_Torque = 5.0, "Expected nominal torque pass-through");\n'
        "   end Test_Tier1_Nominal_Pass;\n"
        "\n"
        "   procedure Test_Tier2_Slack_Boundary (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Margin  : Barrier_Margin_64;\n"
        "      Is_Safe : Boolean;\n"
        "   begin\n"
        "      --  Exact zero raw margin (2 * 5 * 40 - 20^2 = 0.0) minus positive Slack must be unsafe!\n"
        "      Evaluate_Stopping_Distance_Cbf (40.0, 20.0, 5.0, 1.0E-6, Margin, Is_Safe);\n"
        '      Assert (not Is_Safe and then Margin < 0.0, "Zero margin minus slack must reject");\n'
        "   end Test_Tier2_Slack_Boundary;\n"
        "\n"
        "   procedure Test_Tier3_Backup_Fallback (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Sample : constant Raw_Affine_Cbf_Input :=\n"
        "        (H_Now     => 0.5,\n"
        "         Alpha     => 0.2,\n"
        "         Lf_H      => -1.0,\n"
        "         Lg_H      => -0.5,\n"
        "         U_Nominal => 10.0,\n"
        "         U_Backup  => -4.0,\n"
        "         Delta_Fp  => 1.0E-6);\n"
        "      Dec    : Cbf_Gate_Decision;\n"
        "   begin\n"
        "      Evaluate_Affine_Cbf_Gate (Sample, Dec);\n"
        '      Assert (Dec.Status = Cbf_Intervene_Backup, "Unsafe VLA must switch to backup");\n'
        '      Assert (Dec.Applied_Torque = -4.0, "Expected backup safe torque -4.0 Nm");\n'
        "   end Test_Tier3_Backup_Fallback;\n"
        "\n"
        "   procedure Test_Tier4_Nan_Inf_Ingress (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      --  SAFETY: Suppress caller-side -gnatVa checks while injecting binary64 NaN/Inf bits.\n"
        "      pragma Suppress (Validity_Check);\n"
        "      --  SAFETY: Construct IEEE-754 binary64 quiet-NaN and +Inf test fixtures.\n"
        "      function Bits_To_F64 is new\n"
        "        Ada.Unchecked_Conversion (Source => Unsigned_64, Target => IEEE_Float_64);\n"
        "      Nan_64  : constant IEEE_Float_64 := Bits_To_F64 (16#7FF8_0000_0000_0001#);\n"
        "      Inf_64  : constant IEEE_Float_64 := Bits_To_F64 (16#7FF0_0000_0000_0000#);\n"
        "      Bad_Nan : Raw_Affine_Cbf_Input := (others => <>);\n"
        "      Bad_Inf : Raw_Affine_Cbf_Input := (others => <>);\n"
        "      Dec     : Cbf_Gate_Decision;\n"
        "   begin\n"
        "      Bad_Nan.U_Nominal := Nan_64;\n"
        "      Evaluate_Affine_Cbf_Gate (Bad_Nan, Dec);\n"
        '      Assert (Dec.Status = Cbf_Reject_Non_Finite, "binary64 NaN must be rejected");\n'
        '      Assert (Dec.Applied_Torque = 0.0, "NaN must zero applied torque");\n'
        "\n"
        "      Bad_Inf.H_Now := Inf_64;\n"
        "      Evaluate_Affine_Cbf_Gate (Bad_Inf, Dec);\n"
        '      Assert (Dec.Status = Cbf_Reject_Non_Finite, "binary64 +Inf must be rejected");\n'
        "   end Test_Tier4_Nan_Inf_Ingress;\n"
        "\n"
        "end Test_Cbf_Float_Hygiene;\n"
    )
    return CurriculumModule(
        module_id="13",
        order=13,
        slug="13_ieee754_cbf_float_hygiene",
        title="IEEE-754 binary64 CBF Float-Hygiene & Conservative Rounding-Slack Lemmas",
        track="spark",
        prefix="CBF64",
        assurance_tier="Gold",
        ada_unit_names=("Cbf_Float_Hygiene",),
        scenario_summary=(
            "Discrete-time kinematic stopping-distance and affine Control Barrier Function "
            "(CBF) safety filter in IEEE-754 binary64 (`IEEE_Float_64`, `-ffp-contract=off`), "
            "switching between untrusted VLA nominal torque and dissipative backup torque."
        ),
        spark_focus=(
            "Constrained `IEEE_Float_64` subtypes statically excluding `NaN`/`±Inf`, "
            "`Ghost => Static` float-hygiene lemmas (`0` leaked `___ghost_` symbols), "
            "`Potentially_Invalid` + `'Valid_Scalars` ingress, and conservative rounding "
            "slack `Delta_Fp` preventing binary64 ULP absorption near `h(x) = 0`."
        ),
        common_trap=(
            "Evaluating `Margin >= 0.0` without subtracting conservative `Rounding_Slack_64` "
            "(`>= 1.0E-9`), or omitting intermediate `Ghost => Static` range assertions on "
            "`(Alpha * H_Now + Lf_H) + Lg_H * U_Cmd` so `float_overflow_check` times out."
        ),
        ug_citations=(
            "Appendix I Semantics of Floating Point Operations & Sec. 5.5.15 Ghost Code: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/appendix/semantics_of_floating_point_operations.html",
            "Sec. 5.5.5 Aspect Potentially_Invalid: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid",
        ),
        rm_citations=(
            "SPARK RM Sec. 6.9 Ghost Entities & Sec. 13.9.1 Data Validity: "
            "https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#ghost-entities",
        ),
        requirements=(
            RequirementItem(
                req_id="CBF64-REQ-001",
                summary="Prove `Ghost => Static` velocity-square, affine-bound, and ULP rounding-slack lemmas without `pragma Assume`.",
                verification="`gnatprove --level=4` + `0` `___ghost_` symbols",
            ),
            RequirementItem(
                req_id="CBF64-REQ-002",
                summary="Certify division-free stopping-distance margin `(2 * Max_Decel * Gap_M - Speed_Mps^2) - Slack >= 0.0`.",
                verification="Gold `Post` (`Raw_Margin > 0.0`) + Tier 1 & Tier 2 tests",
            ),
            RequirementItem(
                req_id="CBF64-REQ-003",
                summary="Reject `NaN`/`±Inf` (`Cbf_Reject_Non_Finite`) and out-of-envelope (`Cbf_Reject_Out_Of_Bounds`) `binary64` inputs with `0.0` torque.",
                verification="`Potentially_Invalid` VC + Tier 4 bit-injection tests",
            ),
            RequirementItem(
                req_id="CBF64-REQ-004",
                summary="Pass `U_Nominal` when `H_Now >= 0.0` and nominal CBF margin `>= 0.0`; otherwise intervene with `U_Backup`.",
                verification="Gold `Post` + Tier 1 & Tier 3 tests",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="IEEE-754 `binary64`",
                c_cpp_python_view="`double` allows FMA contraction & silent `NaN`",
                ada2022_spark_idiom="`subtype Torque_64 is IEEE_Float_64 range ...` + `-ffp-contract=off`",
                safety_guarantee="Matches SMT IEEE-754 FP64 bit-vector semantics across x86_64 & ARM64.",
            ),
            SyntaxDeltaRow(
                concept="ULP Rounding Slack",
                c_cpp_python_view="Raw `margin >= 0.0` can absorb negative ULP drift",
                ada2022_spark_idiom="`Margin := Raw_Margin - Slack;` (`Slack >= 1.0E-9`)",
                safety_guarantee="`Margin >= 0.0` deductively implies exact `Raw_Margin > 0.0`.",
            ),
        ),
        primer_notes=(
            "Prove the 3 `Ghost => Static` lemma bodies first using intermediate `pragma Assert (...)` bounds.",
            "Call `Lemma_Velocity_Square_Bounded`, `Lemma_Affine_Margin_Bounded`, and `Lemma_Slack_Prevents_Zero_Absorption` inside the runtime evaluators.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/cbf_float_hygiene.ads", content=ads),
            ExerciseFile(relative_path="src/cbf_float_hygiene.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_cbf_float_hygiene.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_cbf_float_hygiene.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Cbf_Float_Hygiene"),
        ),
    )


def _module_14() -> CurriculumModule:
    """Build Module 14: Discriminated Variant-Record Simplex HSM with Contract_Cases.

    Returns:
        Module 14 ``CurriculumModule`` specification.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "\n"
        "package Simplex_Variant_Hsm\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Max_Recovery_Ticks : constant := 1_000;\n"
        "   subtype Dwell_Target_Count is Positive range 1 .. Max_Recovery_Ticks;\n"
        "\n"
        "   type Simplex_Mode is (Nominal, Fallback, Recovery_Dwell, Fault_Estop);\n"
        "\n"
        "   type Fault_Reason is\n"
        "     (Fault_None,\n"
        "      Fault_Invalid_Envelope,\n"
        "      Fault_Plant_NaN_Or_Invalid,\n"
        "      Fault_Clock_Non_Monotonic,\n"
        "      Fault_Hard_Envelope_Breach);\n"
        "\n"
        "   type Actuation_Channel is (Channel_Primary_Vla, Channel_Backup_Safe_Pd, Channel_Zero_Brake_Hold);\n"
        "\n"
        "   type Simplex_Hsm_State (Mode : Simplex_Mode := Nominal) is record\n"
        "      Last_Plant_Ns : Unsigned_64 := 0;\n"
        "      Last_Vla_Seq  : Unsigned_64 := 0;\n"
        "      Last_Vla_Ns   : Unsigned_64 := 0;\n"
        "      Dwell_Target  : Dwell_Target_Count := 10;\n"
        "      case Mode is\n"
        "         when Nominal | Fallback =>\n"
        "            null;\n"
        "\n"
        "         when Recovery_Dwell =>\n"
        "            Dwell_Remaining : Dwell_Target_Count := 10;\n"
        "\n"
        "         when Fault_Estop =>\n"
        "            Latch_Reason : Fault_Reason := Fault_Plant_NaN_Or_Invalid;\n"
        "      end case;\n"
        "   end record\n"
        "   with\n"
        "     Dynamic_Predicate =>\n"
        "       (if Simplex_Hsm_State.Mode = Fault_Estop then Simplex_Hsm_State.Latch_Reason /= Fault_None)\n"
        "       and then (if Simplex_Hsm_State.Mode = Recovery_Dwell\n"
        "                 then Simplex_Hsm_State.Dwell_Remaining <= Simplex_Hsm_State.Dwell_Target);\n"
        "\n"
        "   function Has_Hard_Trip\n"
        "     (State : Simplex_Hsm_State; Plant_Ns : Unsigned_64; Hard_Fault : Fault_Reason) return Boolean\n"
        "   is (Hard_Fault /= Fault_None or else Plant_Ns < State.Last_Plant_Ns);\n"
        "\n"
        "   function Select_Actuation_Channel (State : Simplex_Hsm_State) return Actuation_Channel\n"
        "   with\n"
        "     Global         => null,\n"
        "     Contract_Cases =>\n"
        "       (State.Mode = Nominal                                      =>\n"
        "          Select_Actuation_Channel'Result = Channel_Primary_Vla,\n"
        "        State.Mode = Fallback or else State.Mode = Recovery_Dwell =>\n"
        "          Select_Actuation_Channel'Result = Channel_Backup_Safe_Pd,\n"
        "        State.Mode = Fault_Estop                                  =>\n"
        "          Select_Actuation_Channel'Result = Channel_Zero_Brake_Hold);\n"
        "\n"
        "   procedure Reset_Simplex_Hsm\n"
        "     (State : out Simplex_Hsm_State; Dwell_Target : Dwell_Target_Count := 10)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Pre    => not State'Constrained,\n"
        "     Post   =>\n"
        "       State.Mode = Nominal\n"
        "       and then State.Dwell_Target = Dwell_Target\n"
        "       and then State.Last_Plant_Ns = 0\n"
        "       and then State.Last_Vla_Seq = 0\n"
        "       and then State.Last_Vla_Ns = 0;\n"
        "\n"
        "   procedure Step_Simplex_Hsm\n"
        "     (State              : in out Simplex_Hsm_State;\n"
        "      Plant_Ns           : Unsigned_64;\n"
        "      Vla_Seq            : Unsigned_64;\n"
        "      Vla_Ns             : Unsigned_64;\n"
        "      Hard_Fault         : Fault_Reason;\n"
        "      Cbf_Vla_Admissible : Boolean)\n"
        "   with\n"
        "     Global         => null,\n"
        "     Always_Terminates,\n"
        "     Pre            => not State'Constrained,\n"
        "     Post           => State.Dwell_Target = State'Old.Dwell_Target,\n"
        "     Contract_Cases =>\n"
        "       (State.Mode = Fault_Estop                                                       =>\n"
        "          State = State'Old,\n"
        "        State.Mode /= Fault_Estop and then Has_Hard_Trip (State, Plant_Ns, Hard_Fault) =>\n"
        "          State.Mode = Fault_Estop\n"
        "          and then State.Latch_Reason\n"
        "                   = (if Hard_Fault /= Fault_None then Hard_Fault else Fault_Clock_Non_Monotonic)\n"
        "          and then State.Last_Plant_Ns = Plant_Ns,\n"
        "        State.Mode = Nominal\n"
        "        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)\n"
        "        and then Cbf_Vla_Admissible                                                    =>\n"
        "          State.Mode = Nominal\n"
        "          and then State.Last_Plant_Ns = Plant_Ns\n"
        "          and then State.Last_Vla_Seq = Vla_Seq\n"
        "          and then State.Last_Vla_Ns = Vla_Ns,\n"
        "        State.Mode = Nominal\n"
        "        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)\n"
        "        and then not Cbf_Vla_Admissible                                                =>\n"
        "          State.Mode = Fallback and then State.Last_Plant_Ns = Plant_Ns,\n"
        "        State.Mode = Fallback\n"
        "        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)\n"
        "        and then not Cbf_Vla_Admissible                                                =>\n"
        "          State.Mode = Fallback and then State.Last_Plant_Ns = Plant_Ns,\n"
        "        State.Mode = Fallback\n"
        "        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)\n"
        "        and then Cbf_Vla_Admissible\n"
        "        and then State.Dwell_Target = 1                                                =>\n"
        "          State.Mode = Nominal\n"
        "          and then State.Last_Plant_Ns = Plant_Ns\n"
        "          and then State.Last_Vla_Seq = Vla_Seq\n"
        "          and then State.Last_Vla_Ns = Vla_Ns,\n"
        "        State.Mode = Fallback\n"
        "        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)\n"
        "        and then Cbf_Vla_Admissible\n"
        "        and then State.Dwell_Target > 1                                                =>\n"
        "          State.Mode = Recovery_Dwell\n"
        "          and then State.Dwell_Remaining = State'Old.Dwell_Target - 1\n"
        "          and then State.Last_Plant_Ns = Plant_Ns,\n"
        "        State.Mode = Recovery_Dwell\n"
        "        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)\n"
        "        and then not Cbf_Vla_Admissible                                                =>\n"
        "          State.Mode = Fallback and then State.Last_Plant_Ns = Plant_Ns,\n"
        "        State.Mode = Recovery_Dwell\n"
        "        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)\n"
        "        and then Cbf_Vla_Admissible\n"
        "        and then State.Dwell_Remaining > 1                                             =>\n"
        "          State.Mode = Recovery_Dwell\n"
        "          and then State.Dwell_Remaining = State'Old.Dwell_Remaining - 1\n"
        "          and then State.Last_Plant_Ns = Plant_Ns,\n"
        "        State.Mode = Recovery_Dwell\n"
        "        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)\n"
        "        and then Cbf_Vla_Admissible\n"
        "        and then State.Dwell_Remaining = 1                                             =>\n"
        "          State.Mode = Nominal\n"
        "          and then State.Last_Plant_Ns = Plant_Ns\n"
        "          and then State.Last_Vla_Seq = Vla_Seq\n"
        "          and then State.Last_Vla_Ns = Vla_Ns);\n"
        "end Simplex_Variant_Hsm;\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        "package body Simplex_Variant_Hsm\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   function Select_Actuation_Channel (State : Simplex_Hsm_State) return Actuation_Channel is\n"
        "      pragma Unreferenced (State);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Map Nominal, Fallback/Recovery_Dwell, and Fault_Estop channels.\n"
        "      return Channel_Zero_Brake_Hold;\n"
        "   end Select_Actuation_Channel;\n"
        "\n"
        "   procedure Reset_Simplex_Hsm\n"
        "     (State : out Simplex_Hsm_State; Dwell_Target : Dwell_Target_Count := 10) is\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Initialize Nominal variant with Dwell_Target and zeroed timestamps.\n"
        "      State :=\n"
        "        (Mode          => Fault_Estop,\n"
        "         Last_Plant_Ns => 0,\n"
        "         Last_Vla_Seq  => 0,\n"
        "         Last_Vla_Ns   => 0,\n"
        "         Dwell_Target  => Dwell_Target,\n"
        "         Latch_Reason  => Fault_Invalid_Envelope);\n"
        "   end Reset_Simplex_Hsm;\n"
        "\n"
        "   procedure Step_Simplex_Hsm\n"
        "     (State              : in out Simplex_Hsm_State;\n"
        "      Plant_Ns           : Unsigned_64;\n"
        "      Vla_Seq            : Unsigned_64;\n"
        "      Vla_Ns             : Unsigned_64;\n"
        "      Hard_Fault         : Fault_Reason;\n"
        "      Cbf_Vla_Admissible : Boolean)\n"
        "   is\n"
        "      pragma Unreferenced (State, Plant_Ns, Vla_Seq, Vla_Ns, Hard_Fault, Cbf_Vla_Admissible);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Implement all 10 disjoint Simplex HSM variant transitions.\n"
        "      null;\n"
        "   end Step_Simplex_Hsm;\n"
        "\n"
        "end Simplex_Variant_Hsm;\n"
    )
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        "package Test_Simplex_Variant_Hsm is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Nominal_And_Demotion (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Dwell_Hysteresis (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Chatter_Reset (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Absorbing_Fault_Estop (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "end Test_Simplex_Variant_Hsm;\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with AUnit.Assertions;    use AUnit.Assertions;\n"
        "with Interfaces;          use Interfaces;\n"
        "with Simplex_Variant_Hsm; use Simplex_Variant_Hsm;\n"
        "\n"
        "package body Test_Simplex_Variant_Hsm is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Nominal_And_Demotion\'Access, "Tier 1: Nominal & Fallback");\n'
        '      Register_Routine (T, Test_Tier2_Dwell_Hysteresis\'Access, "Tier 2: N_recover dwell");\n'
        '      Register_Routine (T, Test_Tier3_Chatter_Reset\'Access, "Tier 3: Mid-dwell chatter");\n'
        '      Register_Routine (T, Test_Tier4_Absorbing_Fault_Estop\'Access, "Tier 4: Absorbing Estop");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        '      return AUnit.Format ("14 Discriminated Variant-Record Simplex HSM");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Nominal_And_Demotion (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      State : Simplex_Hsm_State;\n"
        "   begin\n"
        "      Reset_Simplex_Hsm (State, Dwell_Target => 3);\n"
        '      Assert (State.Mode = Nominal, "Reset must initialize Nominal mode");\n'
        "      Assert\n"
        '        (Select_Actuation_Channel (State) = Channel_Primary_Vla, "Nominal must select Primary VLA");\n'
        "      Step_Simplex_Hsm (State, 1_000, 1, 1_000, Fault_None, True);\n"
        '      Assert (State.Mode = Nominal and then State.Last_Vla_Seq = 1, "Stay Nominal");\n'
        "      Step_Simplex_Hsm (State, 2_000, 2, 2_000, Fault_None, False);\n"
        '      Assert (State.Mode = Fallback, "CBF violation must demote to Fallback");\n'
        "      Assert\n"
        "        (Select_Actuation_Channel (State) = Channel_Backup_Safe_Pd,\n"
        '         "Fallback must select Backup PD");\n'
        "   end Test_Tier1_Nominal_And_Demotion;\n"
        "\n"
        "   procedure Test_Tier2_Dwell_Hysteresis (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      State : Simplex_Hsm_State;\n"
        "   begin\n"
        "      Reset_Simplex_Hsm (State, Dwell_Target => 3);\n"
        "      Step_Simplex_Hsm (State, 1_000, 1, 1_000, Fault_None, False);\n"
        "      Step_Simplex_Hsm (State, 2_000, 2, 2_000, Fault_None, True);\n"
        '      Assert (State.Mode = Recovery_Dwell and then State.Dwell_Remaining = 2, "Dwell 2");\n'
        "      Step_Simplex_Hsm (State, 3_000, 3, 3_000, Fault_None, True);\n"
        '      Assert (State.Mode = Recovery_Dwell and then State.Dwell_Remaining = 1, "Dwell 1");\n'
        "      Step_Simplex_Hsm (State, 4_000, 4, 4_000, Fault_None, True);\n"
        '      Assert (State.Mode = Nominal and then State.Last_Vla_Seq = 4, "Recovered Nominal");\n'
        "   end Test_Tier2_Dwell_Hysteresis;\n"
        "\n"
        "   procedure Test_Tier3_Chatter_Reset (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      State : Simplex_Hsm_State;\n"
        "   begin\n"
        "      Reset_Simplex_Hsm (State, Dwell_Target => 4);\n"
        "      Step_Simplex_Hsm (State, 1_000, 1, 1_000, Fault_None, False);\n"
        "      Step_Simplex_Hsm (State, 2_000, 2, 2_000, Fault_None, True);\n"
        '      Assert (State.Mode = Recovery_Dwell, "Entered Recovery_Dwell");\n'
        "      Step_Simplex_Hsm (State, 3_000, 3, 3_000, Fault_None, False);\n"
        '      Assert (State.Mode = Fallback, "Mid-dwell violation must reset to Fallback");\n'
        "   end Test_Tier3_Chatter_Reset;\n"
        "\n"
        "   procedure Test_Tier4_Absorbing_Fault_Estop (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      State : Simplex_Hsm_State;\n"
        "   begin\n"
        "      Reset_Simplex_Hsm (State, Dwell_Target => 2);\n"
        "      Step_Simplex_Hsm (State, 5_000, 1, 5_000, Fault_None, True);\n"
        "      --  Clock rewind (4_000 < 5_000) must latch Fault_Estop with Fault_Clock_Non_Monotonic!\n"
        "      Step_Simplex_Hsm (State, 4_000, 2, 4_000, Fault_None, True);\n"
        "      Assert\n"
        "        (State.Mode = Fault_Estop and then State.Latch_Reason = Fault_Clock_Non_Monotonic,\n"
        '         "Clock rewind must latch Fault_Estop");\n'
        "      Assert\n"
        "        (Select_Actuation_Channel (State) = Channel_Zero_Brake_Hold,\n"
        '         "Fault_Estop must engage brake hold");\n'
        "      --  Subsequent healthy ticks must NEVER exit absorbing Fault_Estop!\n"
        "      Step_Simplex_Hsm (State, 9_000, 3, 9_000, Fault_None, True);\n"
        '      Assert (State.Mode = Fault_Estop, "Fault_Estop must be absorbing");\n'
        "   end Test_Tier4_Absorbing_Fault_Estop;\n"
        "\n"
        "end Test_Simplex_Variant_Hsm;\n"
    )
    return CurriculumModule(
        module_id="14",
        order=14,
        slug="14_variant_simplex_hsm_contracts",
        title="Discriminated Variant-Record Simplex HSM & Disjoint Contract_Cases",
        track="spark",
        prefix="SHSM",
        assurance_tier="Gold",
        ada_unit_names=("Simplex_Variant_Hsm",),
        scenario_summary=(
            "Pure SPARK 2014 Gold VLA Simplex safety arbiter (`Nominal | Fallback | "
            "Recovery_Dwell | Fault_Estop`, zero TLA+) enforcing dissipative backup "
            "fallback, N_recover hysteresis dwell countdown, mid-dwell chatter reset, "
            "and permanent absorbing `Fault_Estop` latching."
        ),
        spark_focus=(
            "Defaulted discriminated variant records eliminating illegal state fields by "
            "construction, `Dynamic_Predicate` coupling `Fault_Estop` to non-`Fault_None` "
            "reasons and `Dwell_Remaining <= Dwell_Target`, `not State'Constrained`, and "
            "10-way disjoint/complete Gold `Contract_Cases`."
        ),
        common_trap=(
            "Mutating `State.Mode` piecemeal instead of assigning a complete variant-record "
            "aggregate (`State := (Mode => ..., ...);`), or referencing `State.Dwell_Remaining` "
            "without guarding `State.Mode = Recovery_Dwell and then ...`."
        ),
        ug_citations=(
            "Sec. 5.4.2 Type Predicates (`Dynamic_Predicate`) & Sec. 5.2.3 Contract Cases: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/type_contracts.html#type-predicates",
        ),
        rm_citations=(
            "SPARK RM Sec. 6.1.3 Contract Cases & ACAA LRM 3.8.1 Variant Parts: "
            "http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-3-8-1.html",
        ),
        requirements=(
            RequirementItem(
                req_id="SHSM-REQ-001",
                summary="Preserve `Simplex_Hsm_State` `Dynamic_Predicate` across all transitions without heap allocation.",
                verification="`predicate_check` + `discriminant_check` VCs",
            ),
            RequirementItem(
                req_id="SHSM-REQ-002",
                summary="Latch absorbing `Fault_Estop` on any `Hard_Fault /= Fault_None` or clock rewind `Plant_Ns < State.Last_Plant_Ns`.",
                verification="Disjoint `Contract_Cases` #1 & #2 + Tier 4 test",
            ),
            RequirementItem(
                req_id="SHSM-REQ-003",
                summary="Demote `Nominal -> Fallback` and reset mid-dwell `Recovery_Dwell -> Fallback` whenever `not Cbf_Vla_Admissible`.",
                verification="`Contract_Cases` #4, #5, #8 + Tier 1 & Tier 3 tests",
            ),
            RequirementItem(
                req_id="SHSM-REQ-004",
                summary="Count down `N_recover` consecutive admissible ticks (`Fallback -> Recovery_Dwell -> Nominal`, or direct when `Dwell_Target = 1`).",
                verification="`Contract_Cases` #6, #7, #9, #10 + Tier 2 test",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Variant HSM Record",
                c_cpp_python_view="Flat struct with zombie fields or `std::variant`",
                ada2022_spark_idiom="`type Simplex_Hsm_State (Mode : Simplex_Mode := Nominal) is record ... case Mode is`",
                safety_guarantee="`Dwell_Remaining` and `Latch_Reason` cannot be read in wrong modes.",
            ),
            SyntaxDeltaRow(
                concept="`Dynamic_Predicate`",
                c_cpp_python_view="Runtime `assert()` scattered across transition methods",
                ada2022_spark_idiom="`with Dynamic_Predicate => (if Mode = Fault_Estop then Latch_Reason /= Fault_None) ...`",
                safety_guarantee="Proved automatically on every variant aggregate assignment.",
            ),
        ),
        primer_notes=(
            "Save `Saved_Target : constant Dwell_Target_Count := State.Dwell_Target;` before re-assigning `State` to a new variant aggregate.",
            "Handle `State.Mode = Fault_Estop` and `Has_Hard_Trip` at the top of `Step_Simplex_Hsm` before `case State.Mode is`.",
        ),
        source_files=(
            ExerciseFile(relative_path="src/simplex_variant_hsm.ads", content=ads),
            ExerciseFile(relative_path="src/simplex_variant_hsm.adb", content=adb),
            ExerciseFile(
                relative_path="tests/test_simplex_variant_hsm.ads", content=test_ads
            ),
            ExerciseFile(
                relative_path="tests/test_simplex_variant_hsm.adb", content=test_adb
            ),
            *render_aunit_runner_and_suite("Test_Simplex_Variant_Hsm"),
        ),
    )


MODULES_13_TO_14: tuple[CurriculumModule, ...] = (
    _module_13(),
    _module_14(),
)
