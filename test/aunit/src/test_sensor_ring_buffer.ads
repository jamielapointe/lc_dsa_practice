pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Sensor_Ring_Buffer is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Fifo_Order (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Full_Backpressure (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Empty_Underflow (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Modular_Wraparound (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Sensor_Ring_Buffer;
