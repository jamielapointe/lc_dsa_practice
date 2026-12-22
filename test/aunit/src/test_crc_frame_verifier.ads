pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Crc_Frame_Verifier is
   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Tier1_Valid_Frame (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier2_Bit_Flip_Corruption (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier3_Bad_Magic (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Tier4_Replay_And_Saturation (T : in out AUnit.Test_Cases.Test_Case'Class);
end Test_Crc_Frame_Verifier;
