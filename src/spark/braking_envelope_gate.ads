pragma Ada_2022;
with Interfaces;   use Interfaces;
with Interfaces.C; use Interfaces.C;

package Braking_Envelope_Gate
  with Pure, SPARK_Mode => On
is
   Max_Telemetry_Age_Ns : constant Unsigned_64 := 10_000_000; --  10 ms
   Max_Ego_Speed_Mps    : constant := 50.0;
   Max_Obstacle_Gap_M   : constant := 500.0;
   Min_Decel_Mps2       : constant := 1.0;
   Max_Decel_Mps2       : constant := 12.0;

   subtype Ego_Speed_Scalar is C_float range 0.0 .. Max_Ego_Speed_Mps;
   subtype Gap_Scalar is C_float range 0.0 .. Max_Obstacle_Gap_M;
   subtype Decel_Limit is C_float range Min_Decel_Mps2 .. Max_Decel_Mps2;

   Pipe_Ok                    : constant int := 0;
   Pipe_Err_Non_Finite        : constant int := 1;
   Pipe_Err_Out_Of_Range      : constant int := 2;
   Pipe_Err_Stale_Frame       : constant int := 3;
   Pipe_Err_Stopping_Envelope : constant int := 4;
   Pipe_Err_Latched_Estop     : constant int := 5;
   Pipe_Err_Unimplemented     : constant int := -99;

   type Padding_Bytes is array (0 .. 35) of Unsigned_8
   with Convention => C, Size => 288, Object_Size => 288, Alignment => 1;

   --  64-byte cache-line-sized zero-copy telemetry frame matching C23 alignas(64)
   type Telemetry_Frame_64 is record
      Timestamp_Ns    : Unsigned_64 := 0;
      Sequence_Id     : Unsigned_32 := 0;
      Ego_Speed_Mps   : C_float := 0.0;
      Obstacle_Gap_M  : C_float := 0.0;
      Requested_Accel : C_float := 0.0;
      Max_Brake_Decel : C_float := 8.0;
      Pad             : Padding_Bytes := [others => 0];
   end record
   with Convention => C, Size => 512, Object_Size => 512, Alignment => 64;

   for Telemetry_Frame_64 use
     record
       Timestamp_Ns at 0 range 0 .. 63;
       Sequence_Id at 8 range 0 .. 31;
       Ego_Speed_Mps at 12 range 0 .. 31;
       Obstacle_Gap_M at 16 range 0 .. 31;
       Requested_Accel at 20 range 0 .. 31;
       Max_Brake_Decel at 24 range 0 .. 31;
       Pad at 28 range 0 .. 287;
     end record;

   type Supervisor_State is record
      Estop_Latched   : Unsigned_32 := 0;
      Processed_Count : Unsigned_32 := 0;
   end record
   with Convention => C, Size => 64, Object_Size => 64, Alignment => 4;

   for Supervisor_State use
     record
       Estop_Latched at 0 range 0 .. 31;
       Processed_Count at 4 range 0 .. 31;
     end record;

   procedure Evaluate_Kinematic_Envelope
     (Sup        : in out Supervisor_State;
      Frame_Ns   : Unsigned_64;
      Now_Ns     : Unsigned_64;
      Speed      : Ego_Speed_Scalar;
      Gap        : Gap_Scalar;
      Req_Accel  : Decel_Limit;
      Max_Decel  : Decel_Limit;
      Safe_Accel : out C_float;
      Status     : out int)
   with
     Global => null,
     Always_Terminates,
     Post   =>
       Status /= Pipe_Err_Unimplemented
       and then (if Status = Pipe_Ok
                 then
                   Sup.Estop_Latched = 0
                   and then Safe_Accel = Req_Accel
                   and then Speed * Speed <= 2.0 * Max_Decel * Gap
                 else Sup.Estop_Latched /= 0 and then Safe_Accel = -Max_Decel);

   procedure Spark_Supervise_Frame
     (Sup        : in out Supervisor_State;
      Frame      : Telemetry_Frame_64;
      Now_Ns     : Unsigned_64;
      Safe_Accel : out C_float;
      Status     : out int)
   with
     Export              => True,
     Convention          => C,
     External_Name       => "spark_supervise_frame",
     --  SAFETY: Zero-Trust C23/C++23 FFI boundary; Frame resides in caller memory
     --  and its C_float scalars are validated via 'Valid_Scalars before conversion.
     Potentially_Invalid => Frame,
     Global              => null,
     Always_Terminates,
     Post                =>
       Status /= Pipe_Err_Unimplemented
       and then (if Status = Pipe_Ok
                 then
                   Sup.Estop_Latched = 0
                   and then Frame'Valid_Scalars
                   and then Safe_Accel in Decel_Limit
                   and then Safe_Accel = Frame.Requested_Accel
                 else
                   Sup.Estop_Latched /= 0
                   and then Safe_Accel in -Max_Decel_Mps2 .. -Min_Decel_Mps2);
end Braking_Envelope_Gate;
