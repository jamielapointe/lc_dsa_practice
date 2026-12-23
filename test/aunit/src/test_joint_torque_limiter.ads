pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Joint_Torque_Limiter is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Exact_Limits (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Multi_Joint_Clamp (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Power_Attenuation (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Joint_Torque_Limiter;
