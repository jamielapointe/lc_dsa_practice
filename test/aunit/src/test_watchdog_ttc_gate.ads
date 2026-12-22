pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Watchdog_Ttc_Gate is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Cruise_Clear (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Caution_Boundary (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Emergency_Ttc (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Watchdog_Stale (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Watchdog_Ttc_Gate;
