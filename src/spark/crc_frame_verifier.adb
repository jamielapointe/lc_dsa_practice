pragma Ada_2022;

package body Crc_Frame_Verifier
  with SPARK_Mode => On
is

   procedure Saturate_Bad_Frames (State : in out Receiver_State)
   with
     Global => null,
     Post   =>
       State.Last_Seq = State'Old.Last_Seq
       and then State.Bad_Frames
                = (if State'Old.Bad_Frames < Unsigned_32'Last
                   then State'Old.Bad_Frames + 1
                   else Unsigned_32'Last)
   is
   begin
      if State.Bad_Frames < Unsigned_32'Last then
         State.Bad_Frames := @ + 1;
      end if;
   end Saturate_Bad_Frames;

   procedure Verify_Wire_Frame
     (State : in out Receiver_State; Frame : Telemetry_Wire_Frame; Status : out int) is
   begin
      if Frame.Magic /= Frame_Magic then
         Saturate_Bad_Frames (State);
         Status := Crc_Err_Bad_Magic;
         return;
      end if;

      if Frame.Sequence <= State.Last_Seq then
         Saturate_Bad_Frames (State);
         Status := Crc_Err_Seq_Order;
         return;
      end if;

      if Compute_Crc32c (Frame.Payload) /= Frame.Expected_Crc then
         Saturate_Bad_Frames (State);
         Status := Crc_Err_Mismatch;
         return;
      end if;

      State.Last_Seq := Frame.Sequence;
      Status := Crc_Ok;
   end Verify_Wire_Frame;

end Crc_Frame_Verifier;
