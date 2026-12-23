pragma Ada_2022;
with Ada.Unchecked_Conversion;
with AUnit.Assertions;  use AUnit.Assertions;
with Cbf_Float_Hygiene; use Cbf_Float_Hygiene;
with Interfaces;        use Interfaces;

package body Test_Cbf_Float_Hygiene is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine
        (T, Test_Tier1_Stopping_Distance_And_Slack'Access, "Tier 1: Stopping CBF & rounding slack");
      Register_Routine
        (T, Test_Tier2_Affine_Nominal_Pass'Access, "Tier 2: Affine CBF nominal pass");
      Register_Routine
        (T,
         Test_Tier3_Backup_Intervention_And_Hard_Breach'Access,
         "Tier 3: Backup intervention & hard envelope breach");
      Register_Routine
        (T, Test_Tier4_Binary64_Nan_Inf_Rejection'Access, "Tier 4: IEEE_Float_64 NaN/Inf shield");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("13 IEEE-754 binary64 CBF Float-Hygiene Lemmas");
   end Name;

   procedure Test_Tier1_Stopping_Distance_And_Slack (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Margin  : Barrier_Margin_64;
      Is_Safe : Boolean;
   begin
      --  2 * 10 * 25 - 20^2 = 500 - 400 = 100.0 >> 1.0E-6 -> safe
      Evaluate_Stopping_Distance_Cbf (25.0, 20.0, 10.0, Conservative_Delta_Fp, Margin, Is_Safe);
      Assert (Is_Safe and then Margin > 99.9, "Clear kinematic stopping margin");

      --  Exact zero raw margin (2 * 10 * 20 - 20^2 = 0.0) rejected by positive rounding slack
      Evaluate_Stopping_Distance_Cbf (20.0, 20.0, 10.0, Conservative_Delta_Fp, Margin, Is_Safe);
      Assert
        (not Is_Safe and then Margin < 0.0,
         "Zero raw margin must be rejected conservatively by delta_fp rounding slack");
   end Test_Tier1_Stopping_Distance_And_Slack;

   procedure Test_Tier2_Affine_Nominal_Pass (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Sample   : constant Raw_Affine_Cbf_Input :=
        (H_Now     => 2.0,
         Alpha     => 0.5,
         Lf_H      => -0.2,
         Lg_H      => 1.0,
         U_Nominal => 0.5,
         U_Backup  => 5.0,
         Delta_Fp  => Conservative_Delta_Fp);
      Decision : Cbf_Gate_Decision;
   begin
      Evaluate_Affine_Cbf_Gate (Sample, Decision);
      Assert (Decision.Status = Cbf_Pass_Nominal, "Nominal VLA torque satisfies affine CBF");
      Assert (Decision.Applied_Torque = 0.5 and then Decision.Certified_Margin > 1.2, "Pass");
   end Test_Tier2_Affine_Nominal_Pass;

   procedure Test_Tier3_Backup_Intervention_And_Hard_Breach
     (T : in out AUnit.Test_Cases.Test_Case'Class)
   is
      pragma Unreferenced (T);
      Intervene_Sample : constant Raw_Affine_Cbf_Input :=
        (H_Now     => 0.5,
         Alpha     => 0.5,
         Lf_H      => -1.0,
         Lg_H      => 1.0,
         U_Nominal => -2.0,
         --  0.25 - 1.0 - 2.0 = -2.75 < 0 (unsafe!)
         U_Backup  => 3.0,
         --  0.25 - 1.0 + 3.0 = +2.25 >= delta_fp (safe backup!)
         Delta_Fp  => Conservative_Delta_Fp);
      Breach_Sample    : constant Raw_Affine_Cbf_Input :=
        (H_Now     => -0.5,
         Alpha     => 0.5,
         Lf_H      => -10.0,
         Lg_H      => 1.0,
         U_Nominal => 2.0,
         U_Backup  => 2.0,
         --  -0.25 - 10.0 + 2.0 = -8.25 < 0 (infeasible even under backup!)
         Delta_Fp  => Conservative_Delta_Fp);
      Decision         : Cbf_Gate_Decision;
   begin
      Evaluate_Affine_Cbf_Gate (Intervene_Sample, Decision);
      Assert
        (Decision.Status = Cbf_Intervene_Backup and then Decision.Applied_Torque = 3.0,
         "Unsafe VLA torque must switch to safe backup torque");

      Evaluate_Affine_Cbf_Gate (Breach_Sample, Decision);
      Assert
        (Decision.Status = Cbf_Fail_Hard_Envelope and then Decision.Applied_Torque = 2.0,
         "Infeasible backup must report Cbf_Fail_Hard_Envelope");
   end Test_Tier3_Backup_Intervention_And_Hard_Breach;

   procedure Test_Tier4_Binary64_Nan_Inf_Rejection (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      --  SAFETY: Suppress caller-side -gnatVa validity check while injecting FP64 NaN/Inf.
      pragma Suppress (Validity_Check);
      --  SAFETY: Intentional IEEE-754 binary64 NaN/Inf bit-pattern injection for negative tests.
      function Bits_To_Float64 is new
        Ada.Unchecked_Conversion (Source => Unsigned_64, Target => IEEE_Float_64);

      Nan_Val  : constant IEEE_Float_64 := Bits_To_Float64 (16#7FF8_0000_0000_0001#);
      Inf_Val  : constant IEEE_Float_64 := Bits_To_Float64 (16#7FF0_0000_0000_0000#);
      Decision : Cbf_Gate_Decision;
   begin
      Evaluate_Affine_Cbf_Gate ((H_Now => Nan_Val, others => <>), Decision);
      Assert
        (Decision.Status = Cbf_Reject_Non_Finite and then Decision.Applied_Torque = 0.0,
         "NaN H_Now must reject");

      Evaluate_Affine_Cbf_Gate ((U_Nominal => Inf_Val, others => <>), Decision);
      Assert
        (Decision.Status = Cbf_Reject_Non_Finite and then Decision.Applied_Torque = 0.0,
         "+Inf U_Nominal must reject");

      Evaluate_Affine_Cbf_Gate ((U_Nominal => 9_999.0, others => <>), Decision);
      Assert
        (Decision.Status = Cbf_Reject_Out_Of_Bounds and then Decision.Applied_Torque = 0.0,
         "Out-of-bounds U_Nominal must reject");
   end Test_Tier4_Binary64_Nan_Inf_Rejection;

end Test_Cbf_Float_Hygiene;
