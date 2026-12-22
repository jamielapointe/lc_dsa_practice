pragma Ada_2022;
with AUnit.Assertions;   use AUnit.Assertions;
with Interfaces;         use Interfaces;
with Sensor_Ring_Buffer; use Sensor_Ring_Buffer;

package body Test_Sensor_Ring_Buffer is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Fifo_Order'Access, "Tier 1: FIFO order");
      Register_Routine (T, Test_Tier2_Full_Backpressure'Access, "Tier 2: Full ring");
      Register_Routine (T, Test_Tier3_Empty_Underflow'Access, "Tier 3: Empty pop");
      Register_Routine (T, Test_Tier4_Modular_Wraparound'Access, "Tier 4: Wrap");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("05 Ring Buffer Modular & Ghost");
   end Name;

   procedure Test_Tier1_Fifo_Order (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      R     : Ring_Buffer;
      Ok    : Boolean;
      Out_S : Lidar_Sample;
   begin
      Clear (R);
      Try_Push (R, (Timestamp_Ns => 100, Range_Mm => 1_200), Ok);
      Assert (Ok and then Length (R) = 1, "First push must succeed");
      Try_Push (R, (Timestamp_Ns => 200, Range_Mm => 1_500), Ok);
      Assert (Ok and then Length (R) = 2, "Second push must succeed");
      Try_Pop (R, Out_S, Ok);
      Assert (Ok and then Out_S.Range_Mm = 1_200, "FIFO pop first element");
      Try_Pop (R, Out_S, Ok);
      Assert (Ok and then Out_S.Range_Mm = 1_500, "FIFO pop second element");
   end Test_Tier1_Fifo_Order;

   procedure Test_Tier2_Full_Backpressure (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      R  : Ring_Buffer;
      Ok : Boolean;
   begin
      Clear (R);
      for I in 1 .. Capacity loop
         Try_Push (R, (Timestamp_Ns => Unsigned_64 (I), Range_Mm => 900), Ok);
         Assert (Ok, "Push within capacity must succeed");
      end loop;
      Assert (Is_Full (R), "Ring must report Is_Full at Capacity");
      Try_Push (R, (Timestamp_Ns => 999, Range_Mm => 10), Ok);
      Assert (not Ok and then Length (R) = Capacity, "9th push must reject");
   end Test_Tier2_Full_Backpressure;

   procedure Test_Tier3_Empty_Underflow (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      R     : Ring_Buffer;
      Ok    : Boolean;
      Out_S : Lidar_Sample;
   begin
      Clear (R);
      Try_Pop (R, Out_S, Ok);
      Assert (not Ok and then Out_S = Zero_Sample, "Empty pop must fail cleanly");
   end Test_Tier3_Empty_Underflow;

   procedure Test_Tier4_Modular_Wraparound (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      R     : Ring_Buffer;
      Ok    : Boolean;
      Out_S : Lidar_Sample;
   begin
      Clear (R);
      for Step in Unsigned_32 range 1 .. 20 loop
         Try_Push (R, (Timestamp_Ns => Unsigned_64 (Step), Range_Mm => Step), Ok);
         Assert (Ok, "Wrap-around push failed");
         Try_Pop (R, Out_S, Ok);
         Assert (Ok and then Out_S.Range_Mm = Step, "Wrap-around pop mismatch");
      end loop;
      Assert (Is_Empty (R), "Ring must end empty after 20 push/pop pairs");
   end Test_Tier4_Modular_Wraparound;

end Test_Sensor_Ring_Buffer;
