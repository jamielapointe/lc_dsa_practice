pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Cbf_Float_Hygiene is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Stopping_Distance_And_Slack (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Affine_Nominal_Pass (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Backup_Intervention_And_Hard_Breach
     (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Binary64_Nan_Inf_Rejection (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Cbf_Float_Hygiene;
