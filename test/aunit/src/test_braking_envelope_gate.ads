pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Braking_Envelope_Gate is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Nominal_Frame (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Stale_Frame (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Stopping_Distance_Latch (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Nan_Telemetry_Shield (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Braking_Envelope_Gate;
