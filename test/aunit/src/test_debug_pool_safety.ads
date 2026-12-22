pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Debug_Pool_Safety is

   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Scoped_Raii_Zero_Leak (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Explicit_Release_Idempotent_Finalize
     (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Batch_Allocations_Zero_Water_Mark (T : in out AUnit.Test_Cases.Test_Case'Class);

end Test_Debug_Pool_Safety;
