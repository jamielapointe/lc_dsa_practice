pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Protected_Command_Bus is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Publish_Consume (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Sequence_Monotonic (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Estop_Preemption (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Empty_Mailbox (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Protected_Command_Bus;
