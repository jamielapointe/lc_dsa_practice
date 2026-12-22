pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Av_Telemetry_Shield is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Boundaries (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Float32_Nan_Inf_Shield (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Binary64_Nan_Inf_Shield (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier5_Range_Guard (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Av_Telemetry_Shield;
