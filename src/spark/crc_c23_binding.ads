pragma Ada_2022;
with Interfaces; use Interfaces;

package Crc_C23_Binding
  with SPARK_Mode => On
is
   Payload_Bytes : constant := 16;
   type Byte_Index is range 0 .. Payload_Bytes - 1;
   type Payload_Array is array (Byte_Index) of Unsigned_8
   with Convention => C, Size => 128, Object_Size => 128, Alignment => 1;

   function Compute_Crc32c (Payload : Payload_Array) return Unsigned_32
   with Global => null;
end Crc_C23_Binding;
