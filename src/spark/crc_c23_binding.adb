pragma Ada_2022;

package body Crc_C23_Binding
  with SPARK_Mode => On
is
   Castagnoli_Reflected_Poly : constant Unsigned_32 := 16#82F6_3B78#;

   function Compute_Crc32c (Payload : Payload_Array) return Unsigned_32 is
      Crc : Unsigned_32 := 16#FFFF_FFFF#;
   begin
      for Idx in Byte_Index loop
         Crc := @ xor Unsigned_32 (Payload (Idx));
         for Bit in 1 .. 8 loop
            if (Crc and 1) /= 0 then
               Crc := Shift_Right (Crc, 1) xor Castagnoli_Reflected_Poly;
            else
               Crc := Shift_Right (Crc, 1);
            end if;
         end loop;
      end loop;
      return Crc xor 16#FFFF_FFFF#;
   end Compute_Crc32c;

end Crc_C23_Binding;
