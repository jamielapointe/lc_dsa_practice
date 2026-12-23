pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Mmio_Register_Hal is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Nominal_Arm (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Bit_Layout (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Thermal_Fault (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Corrupt_Fifo (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Mmio_Register_Hal;
