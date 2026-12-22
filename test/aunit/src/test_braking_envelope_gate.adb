pragma Ada_2022;
with Ada.Unchecked_Conversion;
with AUnit.Assertions;      use AUnit.Assertions;
with Braking_Envelope_Gate; use Braking_Envelope_Gate;
with Interfaces;            use Interfaces;
with Interfaces.C;          use Interfaces.C;

package body Test_Braking_Envelope_Gate is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Nominal_Frame'Access, "Tier 1: Nominal 64B frame");
      Register_Routine (T, Test_Tier2_Stale_Frame'Access, "Tier 2: Stale 10ms watchdog");
      Register_Routine (T, Test_Tier3_Stopping_Distance_Latch'Access, "Tier 3: Stopping envelope");
      Register_Routine (T, Test_Tier4_Nan_Telemetry_Shield'Access, "Tier 4: NaN 64B frame");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("12 Cache-Line Braking Envelope Gate");
   end Name;

   procedure Test_Tier1_Nominal_Frame (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Sup        : Supervisor_State := (Estop_Latched => 0, Processed_Count => 0);
      Frame      : constant Telemetry_Frame_64 :=
        (Timestamp_Ns    => 1_000_000,
         Sequence_Id     => 11,
         Ego_Speed_Mps   => 20.0,
         Obstacle_Gap_M  => 60.0,
         Requested_Accel => 2.5,
         Max_Brake_Decel => 8.0,
         Pad             => [others => 0]);
      Safe_Accel : C_float;
      Status     : int;
   begin
      Spark_Supervise_Frame (Sup, Frame, 5_000_000, Safe_Accel, Status);
      Assert (Status = Pipe_Ok and then Safe_Accel = 2.5, "Nominal pass");
      Assert (Sup.Processed_Count = 1 and then Sup.Estop_Latched = 0, "Processed 1 frame");
   end Test_Tier1_Nominal_Frame;

   procedure Test_Tier2_Stale_Frame (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Sup        : Supervisor_State := (Estop_Latched => 0, Processed_Count => 0);
      Frame      : constant Telemetry_Frame_64 :=
        (Timestamp_Ns    => 1_000_000,
         Sequence_Id     => 1,
         Ego_Speed_Mps   => 10.0,
         Obstacle_Gap_M  => 100.0,
         Requested_Accel => 1.5,
         Max_Brake_Decel => 8.0,
         Pad             => [others => 0]);
      Safe_Accel : C_float;
      Status     : int;
   begin
      Spark_Supervise_Frame (Sup, Frame, 12_000_000, Safe_Accel, Status);
      Assert (Status = Pipe_Err_Stale_Frame and then Safe_Accel = -8.0, "Stale frame max brake");
   end Test_Tier2_Stale_Frame;

   procedure Test_Tier3_Stopping_Distance_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Sup        : Supervisor_State := (Estop_Latched => 0, Processed_Count => 0);
      Bad_Frame  : constant Telemetry_Frame_64 :=
        (Timestamp_Ns    => 2_000_000,
         Sequence_Id     => 1,
         Ego_Speed_Mps   => 30.0,
         Obstacle_Gap_M  => 40.0,
         Requested_Accel => 2.0,
         Max_Brake_Decel => 8.0,
         Pad             => [others => 0]);
      Good_Frame : constant Telemetry_Frame_64 :=
        (Timestamp_Ns    => 3_000_000,
         Sequence_Id     => 2,
         Ego_Speed_Mps   => 5.0,
         Obstacle_Gap_M  => 100.0,
         Requested_Accel => 1.0,
         Max_Brake_Decel => 8.0,
         Pad             => [others => 0]);
      Safe_Accel : C_float;
      Status     : int;
   begin
      Spark_Supervise_Frame (Sup, Bad_Frame, 4_000_000, Safe_Accel, Status);
      Assert (Status = Pipe_Err_Stopping_Envelope and then Sup.Estop_Latched /= 0, "900 > 640");
      Spark_Supervise_Frame (Sup, Good_Frame, 4_500_000, Safe_Accel, Status);
      Assert (Status = Pipe_Err_Latched_Estop, "Persistent estop latch");
   end Test_Tier3_Stopping_Distance_Latch;

   procedure Test_Tier4_Nan_Telemetry_Shield (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      --  SAFETY: Suppress caller-side -gnatVa validity check while injecting NaN into C_float.
      pragma Suppress (Validity_Check);
      --  SAFETY: Intentional IEEE-754 quiet-NaN bit-pattern injection for FFI boundary test.
      function Bits_To_C_Float is new
        Ada.Unchecked_Conversion (Source => Unsigned_32, Target => C_float);

      Sup        : Supervisor_State := (Estop_Latched => 0, Processed_Count => 0);
      Nan_Frame  : constant Telemetry_Frame_64 :=
        (Timestamp_Ns    => 1_000_000,
         Sequence_Id     => 7,
         Ego_Speed_Mps   => Bits_To_C_Float (16#7FC0_0001#),
         Obstacle_Gap_M  => 80.0,
         Requested_Accel => 1.5,
         Max_Brake_Decel => 8.0,
         Pad             => [others => 0]);
      Safe_Accel : C_float;
      Status     : int;
   begin
      Spark_Supervise_Frame (Sup, Nan_Frame, 2_000_000, Safe_Accel, Status);
      Assert (Status = Pipe_Err_Non_Finite and then Sup.Estop_Latched /= 0, "NaN frame rejected");
   end Test_Tier4_Nan_Telemetry_Shield;

end Test_Braking_Envelope_Gate;
