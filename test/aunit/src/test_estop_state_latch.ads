pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Estop_State_Latch is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Lifecycle (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Counter_Saturation (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Monotonic_Latch (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Authenticated_Reset (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Estop_State_Latch;
