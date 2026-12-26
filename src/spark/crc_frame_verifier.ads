pragma Ada_2022;
with Crc_C23_Binding; use Crc_C23_Binding;
with Interfaces;      use Interfaces;
with Interfaces.C;    use Interfaces.C;

package Crc_Frame_Verifier
  with Pure, SPARK_Mode => On
is
   Frame_Magic : constant Unsigned_32 := 16#4145_4753#; --  ASCII "AEGS"

   Crc_Ok                : constant int := 0;
   Crc_Err_Bad_Magic     : constant int := 1;
   Crc_Err_Seq_Order     : constant int := 2;
   Crc_Err_Mismatch      : constant int := 3;
   Crc_Err_Unimplemented : constant int := -99;

   type Telemetry_Wire_Frame is record
      Magic        : Unsigned_32 := 0;
      Sequence     : Unsigned_32 := 0;
      Expected_Crc : Unsigned_32 := 0;
      Reserved     : Unsigned_32 := 0;
      Payload      : Payload_Array := [others => 0];
   end record
   with Convention => C, Size => 256, Object_Size => 256, Alignment => 4;

   for Telemetry_Wire_Frame use
     record
       Magic at 0 range 0 .. 31;
       Sequence at 4 range 0 .. 31;
       Expected_Crc at 8 range 0 .. 31;
       Reserved at 12 range 0 .. 31;
       Payload at 16 range 0 .. 127;
     end record;

   type Receiver_State is record
      Last_Seq   : Unsigned_32 := 0;
      Bad_Frames : Unsigned_32 := 0;
   end record
   with Convention => C, Size => 64, Object_Size => 64, Alignment => 4;

   for Receiver_State use
     record
       Last_Seq at 0 range 0 .. 31;
       Bad_Frames at 4 range 0 .. 31;
     end record;

   procedure Verify_Wire_Frame
     (State : in out Receiver_State; Frame : Telemetry_Wire_Frame; Status : out int)
   with
     Export        => True,
     Convention    => C,
     External_Name => "spark_verify_wire_frame",
     Global        => null,
     Always_Terminates,
     Post          =>
       Status /= Crc_Err_Unimplemented
       and then (if Status = Crc_Ok
                 then
                   Frame.Magic = Frame_Magic
                   and then Frame.Sequence > State'Old.Last_Seq
                   and then State.Last_Seq = Frame.Sequence
                   and then State.Bad_Frames = State'Old.Bad_Frames
                 else State.Last_Seq = State'Old.Last_Seq);
end Crc_Frame_Verifier;
