pragma Ada_2022;

package body Sensor_Ring_Buffer
  with SPARK_Mode => On
is

   procedure Clear (Ring : out Ring_Buffer) is
   begin
      Ring := (Slots => [others => Zero_Sample], Head => 0, Tail => 0, Count => 0);
   end Clear;

   procedure Try_Push (Ring : in out Ring_Buffer; Sample : Lidar_Sample; Pushed : out Boolean) is
   begin
      if Ring.Count = Capacity then
         Pushed := False;
         return;
      end if;

      Ring.Slots (Ring.Tail) := Sample;
      Ring.Tail := @ + 1;
      Ring.Count := @ + 1;
      Pushed := True;
   end Try_Push;

   procedure Try_Pop (Ring : in out Ring_Buffer; Sample : out Lidar_Sample; Popped : out Boolean) is
   begin
      if Ring.Count = 0 then
         Sample := Zero_Sample;
         Popped := False;
         return;
      end if;

      Sample := Ring.Slots (Ring.Head);
      Ring.Head := @ + 1;
      Ring.Count := @ - 1;
      Popped := True;
   end Try_Pop;

end Sensor_Ring_Buffer;
