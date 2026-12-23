pragma Ada_2022;
with AUnit.Assertions; use AUnit.Assertions;
with Tmr_Sensor_Voter; use Tmr_Sensor_Voter;

package body Test_Tmr_Sensor_Voter is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Healthy_3oo3'Access, "Tier 1: Healthy 3oo3");
      Register_Routine
        (T, Test_Tier2_Extreme_Bounds_And_Scale'Access, "Tier 2: Extreme bounds & monotonic scale");
      Register_Routine (T, Test_Tier3_Degraded_2oo3'Access, "Tier 3: Degraded 2oo3");
      Register_Routine (T, Test_Tier4_Total_Disagree'Access, "Tier 4: Total disagree");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("06 TMR Sensor Voter & SPARKlib Lemmas");
   end Name;

   procedure Test_Tier1_Healthy_3oo3 (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Res : Vote_Result;
   begin
      Vote_Triad (1_000, 1_020, 980, 100, Res);
      Assert (Res.Health = Voter_Healthy_3oo3 and then Res.Voted_Rate = 1_000, "3oo3 average");
   end Test_Tier1_Healthy_3oo3;

   procedure Test_Tier2_Extreme_Bounds_And_Scale (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Res         : Vote_Result;
      Scaled_Low  : Yaw_Rate_Mdeg_S;
      Scaled_High : Yaw_Rate_Mdeg_S;
      Valid       : Boolean;
   begin
      Vote_Triad (Max_Yaw_Mdeg_S, Max_Yaw_Mdeg_S, Max_Yaw_Mdeg_S, 10, Res);
      Assert (Res.Health = Voter_Healthy_3oo3 and then Res.Voted_Rate = Max_Yaw_Mdeg_S, "Max");

      Scale_Monotonic_Pair (-25_000, 40_000, 100, Scaled_Low, Scaled_High, Valid);
      Assert
        (Valid
         and then Scaled_Low = -250
         and then Scaled_High = 400
         and then Scaled_Low <= Scaled_High,
         "Monotonic scaling");
   end Test_Tier2_Extreme_Bounds_And_Scale;

   procedure Test_Tier3_Degraded_2oo3 (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Res : Vote_Result;
   begin
      Vote_Triad (2_000, 2_040, 90_000, 100, Res);
      Assert (Res.Health = Voter_Degraded_Ab and then Res.Voted_Rate = 2_020, "AB 2oo3");
      Vote_Triad (2_000, 90_000, 2_040, 100, Res);
      Assert (Res.Health = Voter_Degraded_Ac and then Res.Voted_Rate = 2_020, "AC 2oo3");
      Vote_Triad (90_000, 2_000, 2_040, 100, Res);
      Assert (Res.Health = Voter_Degraded_Bc and then Res.Voted_Rate = 2_020, "BC 2oo3");
   end Test_Tier3_Degraded_2oo3;

   procedure Test_Tier4_Total_Disagree (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Res : Vote_Result;
   begin
      Vote_Triad (-50_000, 0, 50_000, 1_000, Res);
      Assert (Res.Health = Voter_Fault_Disagree and then Res.Voted_Rate = 0, "Total disagree");
   end Test_Tier4_Total_Disagree;

end Test_Tmr_Sensor_Voter;
