pragma Ada_2022;
with AUnit.Assertions;  use AUnit.Assertions;
with Watchdog_Ttc_Gate; use Watchdog_Ttc_Gate;

package body Test_Watchdog_Ttc_Gate is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Cruise_Clear'Access, "Tier 1: Clear cruise");
      Register_Routine (T, Test_Tier2_Caution_Boundary'Access, "Tier 2: Caution TTC");
      Register_Routine (T, Test_Tier3_Emergency_Ttc'Access, "Tier 3: Emergency TTC");
      Register_Routine (T, Test_Tier4_Watchdog_Stale'Access, "Tier 4: Watchdog");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("04 Contract_Cases Watchdog & TTC");
   end Name;

   procedure Test_Tier1_Cruise_Clear (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Act : Brake_Action;
      Pct : Brake_Percent;
   begin
      Evaluate_Ttc (10_000_000, 20_000_000, 80_000, 20_000, Act, Pct);
      Assert (Act = Action_Cruise and then Pct = 0, "4.0s TTC should cruise");
   end Test_Tier1_Cruise_Clear;

   procedure Test_Tier2_Caution_Boundary (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Act : Brake_Action;
      Pct : Brake_Percent;
   begin
      Evaluate_Ttc (10_000_000, 60_000_000, 50_000, 20_000, Act, Pct);
      Assert (Act = Action_Caution_Brake and then Pct = 50, "2.5s TTC caution");
   end Test_Tier2_Caution_Boundary;

   procedure Test_Tier3_Emergency_Ttc (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Act : Brake_Action;
      Pct : Brake_Percent;
   begin
      Evaluate_Ttc (10_000_000, 20_000_000, 15_000, 20_000, Act, Pct);
      Assert (Act = Action_Emergency_Brake and then Pct = 100, "0.75s TTC AEB");
   end Test_Tier3_Emergency_Ttc;

   procedure Test_Tier4_Watchdog_Stale (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Act : Brake_Action;
      Pct : Brake_Percent;
   begin
      Evaluate_Ttc (10_000_000, 60_000_001, 100_000, 0, Act, Pct);
      Assert (Act = Action_Watchdog_Fault and then Pct = 100, "Stale >50ms fault");
      Evaluate_Ttc (20_000_000, 19_999_999, 100_000, 0, Act, Pct);
      Assert (Act = Action_Watchdog_Fault and then Pct = 100, "Rewind fault");
   end Test_Tier4_Watchdog_Stale;

end Test_Watchdog_Ttc_Gate;
