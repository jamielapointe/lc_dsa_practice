pragma Ada_2022;
with AUnit.Assertions;   use AUnit.Assertions;
with Crc_C23_Binding;    use Crc_C23_Binding;
with Crc_Frame_Verifier; use Crc_Frame_Verifier;
with Interfaces;         use Interfaces;
with Interfaces.C;       use Interfaces.C;

package body Test_Crc_Frame_Verifier is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Valid_Frame'Access, "Tier 1: Valid CRC-32C frame");
      Register_Routine (T, Test_Tier2_Bit_Flip_Corruption'Access, "Tier 2: Single-bit flip");
      Register_Routine (T, Test_Tier3_Bad_Magic'Access, "Tier 3: Bad magic header");
      Register_Routine (T, Test_Tier4_Replay_And_Saturation'Access, "Tier 4: Replay & saturate");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("10 Castagnoli CRC-32C Wire Frame Verifier");
   end Name;

   procedure Test_Tier1_Valid_Frame (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Frame  : Telemetry_Wire_Frame := (Magic => Frame_Magic, Sequence => 1, others => <>);
      State  : Receiver_State := (Last_Seq => 0, Bad_Frames => 0);
      Status : int;
   begin
      for I in Byte_Index loop
         Frame.Payload (I) := Unsigned_8 (I + 1);
      end loop;
      Frame.Expected_Crc := Compute_Crc32c (Frame.Payload);
      Assert (Frame.Expected_Crc /= 0, "CRC-32C must be non-trivial");

      Verify_Wire_Frame (State, Frame, Status);
      Assert (Status = Crc_Ok and then State.Last_Seq = 1 and then State.Bad_Frames = 0, "Pass");
   end Test_Tier1_Valid_Frame;

   procedure Test_Tier2_Bit_Flip_Corruption (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Frame  : Telemetry_Wire_Frame := (Magic => Frame_Magic, Sequence => 2, others => <>);
      State  : Receiver_State := (Last_Seq => 1, Bad_Frames => 0);
      Status : int;
   begin
      Frame.Payload (0) := 16#AA#;
      Frame.Expected_Crc := Compute_Crc32c (Frame.Payload);
      Frame.Payload (7) := @ xor 16#01#;

      Verify_Wire_Frame (State, Frame, Status);
      Assert (Status = Crc_Err_Mismatch and then State.Last_Seq = 1, "Bit flip rejected");
      Assert (State.Bad_Frames = 1, "Bad_Frames incremented");
   end Test_Tier2_Bit_Flip_Corruption;

   procedure Test_Tier3_Bad_Magic (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Frame  : Telemetry_Wire_Frame := (Magic => 16#DEAD_BEEF#, Sequence => 3, others => <>);
      State  : Receiver_State := (Last_Seq => 1, Bad_Frames => 0);
      Status : int;
   begin
      Frame.Expected_Crc := Compute_Crc32c (Frame.Payload);
      Verify_Wire_Frame (State, Frame, Status);
      Assert (Status = Crc_Err_Bad_Magic and then State.Bad_Frames = 1, "Bad magic rejected");
   end Test_Tier3_Bad_Magic;

   procedure Test_Tier4_Replay_And_Saturation (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Frame  : Telemetry_Wire_Frame := (Magic => Frame_Magic, Sequence => 5, others => <>);
      State  : Receiver_State := (Last_Seq => 5, Bad_Frames => Unsigned_32'Last);
      Status : int;
   begin
      Frame.Expected_Crc := Compute_Crc32c (Frame.Payload);
      Verify_Wire_Frame (State, Frame, Status);
      Assert
        (Status = Crc_Err_Seq_Order and then State.Bad_Frames = Unsigned_32'Last,
         "Replay rejected & counter saturated");
   end Test_Tier4_Replay_And_Saturation;

end Test_Crc_Frame_Verifier;
