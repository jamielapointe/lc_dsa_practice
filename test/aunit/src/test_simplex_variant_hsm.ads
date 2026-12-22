pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Simplex_Variant_Hsm is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Nominal_To_Fallback_And_Dwell_Recovery
     (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Mid_Dwell_Chatter_Reset (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Single_Tick_Dwell_Target (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Absorbing_Fault_Estop_And_Clock_Rewind
     (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Simplex_Variant_Hsm;
