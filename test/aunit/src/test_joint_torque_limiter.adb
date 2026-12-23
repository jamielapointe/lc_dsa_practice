pragma Ada_2022;
with AUnit.Assertions;     use AUnit.Assertions;
with Joint_Torque_Limiter; use Joint_Torque_Limiter;

package body Test_Joint_Torque_Limiter is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Nominal'Access, "Tier 1: Nominal 6-DOF");
      Register_Routine (T, Test_Tier2_Exact_Limits'Access, "Tier 2: Exact limits");
      Register_Routine (T, Test_Tier3_Multi_Joint_Clamp'Access, "Tier 3: Clamping");
      Register_Routine (T, Test_Tier4_Power_Attenuation'Access, "Tier 4: Budget");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("03 Bounded Arrays & Loop Invariants");
   end Name;

   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Req   : constant Torque_Array := [10.0, -15.0, 20.0, -5.0, 0.0, 12.0];
      Lim   : constant Limit_Array := [others => 50.0];
      Out_T : Torque_Array;
      Sat   : Sat_Count;
      Ready : Boolean;
   begin
      Clamp_Torques (Req, Lim, Out_T, Sat, Ready);
      Assert (Ready and then Sat = 0, "Nominal torques must not saturate");
      Assert (Out_T = Req, "Nominal torques must pass unchanged");
   end Test_Tier1_Nominal;

   procedure Test_Tier2_Exact_Limits (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Req   : constant Torque_Array := [40.0, -40.0, 0.0, 40.0, -40.0, 0.0];
      Lim   : constant Limit_Array := [others => 40.0];
      Out_T : Torque_Array;
      Sat   : Sat_Count;
      Ready : Boolean;
   begin
      Clamp_Torques (Req, Lim, Out_T, Sat, Ready);
      Assert (Ready and then Sat = 0, "Exact +/-Limit must not count saturated");
      Assert (Out_T (0) = 40.0 and then Out_T (1) = -40.0, "Exact boundary match");
   end Test_Tier2_Exact_Limits;

   procedure Test_Tier3_Multi_Joint_Clamp (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Req   : constant Torque_Array := [90.0, -80.0, 15.0, 60.0, -55.0, 10.0];
      Lim   : constant Limit_Array := [others => 50.0];
      Out_T : Torque_Array;
      Sat   : Sat_Count;
      Ready : Boolean;
   begin
      Clamp_Torques (Req, Lim, Out_T, Sat, Ready);
      Assert (Ready and then Sat = 4, "Expected 4 saturated joints");
      Assert (Out_T (0) = 50.0 and then Out_T (1) = -50.0, "Clamped J0/J1");
      Assert (Out_T (2) = 15.0 and then Out_T (5) = 10.0, "Unclamped J2/J5");
   end Test_Tier3_Multi_Joint_Clamp;

   procedure Test_Tier4_Power_Attenuation (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Final_Mw : Natural;
      Steps    : Natural;
   begin
      Attenuate_Power_Budget (800, 120, Final_Mw, Steps);
      Assert (Final_Mw = 100 and then Steps = 3, "800 -> 400 -> 200 -> 100");
   end Test_Tier4_Power_Attenuation;

end Test_Joint_Torque_Limiter;
