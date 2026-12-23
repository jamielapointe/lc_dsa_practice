pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Tmr_Sensor_Voter is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Healthy_3oo3 (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Extreme_Bounds_And_Scale (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Degraded_2oo3 (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Total_Disagree (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Tmr_Sensor_Voter;
