pragma Ada_2022;
with Interfaces; use Interfaces;

package Sensor_Ring_Buffer
  with SPARK_Mode => On
is
   Capacity : constant := 8;
   subtype Ring_Count is Natural range 0 .. Capacity;

   type Lidar_Sample is record
      Timestamp_Ns : Unsigned_64 := 0;
      Range_Mm     : Unsigned_32 := 0;
   end record;

   Zero_Sample : constant Lidar_Sample := (Timestamp_Ns => 0, Range_Mm => 0);

   type Ring_Buffer is private with Default_Initial_Condition => Is_Empty (Ring_Buffer);

   function Length (Ring : Ring_Buffer) return Ring_Count
   with Global => null;

   function Is_Empty (Ring : Ring_Buffer) return Boolean
   is (Length (Ring) = 0)
   with Global => null;

   function Is_Full (Ring : Ring_Buffer) return Boolean
   is (Length (Ring) = Capacity)
   with Global => null;

   function Ghost_Front (Ring : Ring_Buffer) return Lidar_Sample
   with Ghost => Static, Global => null, Pre => not Is_Empty (Ring);

   procedure Clear (Ring : out Ring_Buffer)
   with Global => null, Always_Terminates, Post => Is_Empty (Ring);

   procedure Try_Push (Ring : in out Ring_Buffer; Sample : Lidar_Sample; Pushed : out Boolean)
   with
     Global => null,
     Always_Terminates,
     Post   =>
       (if Is_Full (Ring'Old)
        then not Pushed and then Length (Ring) = Capacity
        else
          Pushed
          and then Length (Ring) = Length (Ring'Old) + 1
          and then (if Is_Empty (Ring'Old)
                    then Ghost_Front (Ring) = Sample
                    else Ghost_Front (Ring) = Ghost_Front (Ring'Old)));

   procedure Try_Pop (Ring : in out Ring_Buffer; Sample : out Lidar_Sample; Popped : out Boolean)
   with
     Global => null,
     Always_Terminates,
     Post   =>
       (if Is_Empty (Ring'Old)
        then not Popped and then Sample = Zero_Sample and then Is_Empty (Ring)
        else
          Popped
          and then Sample = Ghost_Front (Ring'Old)
          and then Length (Ring) = Length (Ring'Old) - 1);

private
   type Slot_Index is mod Capacity;
   type Sample_Storage is array (Slot_Index) of Lidar_Sample;

   type Ring_Buffer is record
      Slots : Sample_Storage := [others => Zero_Sample];
      Head  : Slot_Index := 0;
      Tail  : Slot_Index := 0;
      Count : Ring_Count := 0;
   end record
   with
     Type_Invariant =>
       Ring_Buffer.Tail = Ring_Buffer.Head + Slot_Index (Ring_Buffer.Count mod Capacity);

   function Length (Ring : Ring_Buffer) return Ring_Count
   is (Ring.Count);

   function Ghost_Front (Ring : Ring_Buffer) return Lidar_Sample
   is (Ring.Slots (Ring.Head));

end Sensor_Ring_Buffer;
