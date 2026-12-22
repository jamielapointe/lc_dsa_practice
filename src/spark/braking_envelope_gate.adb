pragma Ada_2022;

package body Braking_Envelope_Gate
  with SPARK_Mode => On
is

   procedure Increment_Processed (Sup : in out Supervisor_State)
   with Global => null, Post => Sup.Estop_Latched = Sup'Old.Estop_Latched
   is
   begin
      if Sup.Processed_Count < Unsigned_32'Last then
         Sup.Processed_Count := @ + 1;
      end if;
   end Increment_Processed;

   procedure Evaluate_Kinematic_Envelope
     (Sup        : in out Supervisor_State;
      Frame_Ns   : Unsigned_64;
      Now_Ns     : Unsigned_64;
      Speed      : Ego_Speed_Scalar;
      Gap        : Gap_Scalar;
      Req_Accel  : Decel_Limit;
      Max_Decel  : Decel_Limit;
      Safe_Accel : out C_float;
      Status     : out int) is
   begin
      if Sup.Estop_Latched /= 0 then
         Safe_Accel := -Max_Decel;
         Status := Pipe_Err_Latched_Estop;
         return;
      end if;

      Increment_Processed (Sup);

      if Now_Ns < Frame_Ns or else Now_Ns - Frame_Ns > Max_Telemetry_Age_Ns then
         Sup.Estop_Latched := 1;
         Safe_Accel := -Max_Decel;
         Status := Pipe_Err_Stale_Frame;
         return;
      end if;

      if Speed * Speed > 2.0 * Max_Decel * Gap then
         Sup.Estop_Latched := 1;
         Safe_Accel := -Max_Decel;
         Status := Pipe_Err_Stopping_Envelope;
         return;
      end if;

      Safe_Accel := Req_Accel;
      Status := Pipe_Ok;
   end Evaluate_Kinematic_Envelope;

   procedure Spark_Supervise_Frame
     (Sup        : in out Supervisor_State;
      Frame      : Telemetry_Frame_64;
      Now_Ns     : Unsigned_64;
      Safe_Accel : out C_float;
      Status     : out int) is
   begin
      if Sup.Estop_Latched /= 0 then
         Safe_Accel := -Max_Decel_Mps2;
         Status := Pipe_Err_Latched_Estop;
         return;
      end if;

      if not Frame'Valid_Scalars then
         Sup.Estop_Latched := 1;
         Safe_Accel := -Max_Decel_Mps2;
         Status := Pipe_Err_Non_Finite;
         return;
      end if;

      if Frame.Ego_Speed_Mps not in Ego_Speed_Scalar
        or else Frame.Obstacle_Gap_M not in Gap_Scalar
        or else Frame.Requested_Accel not in Decel_Limit
        or else Frame.Max_Brake_Decel not in Decel_Limit
      then
         Sup.Estop_Latched := 1;
         Safe_Accel := -Max_Decel_Mps2;
         Status := Pipe_Err_Out_Of_Range;
         return;
      end if;

      Evaluate_Kinematic_Envelope
        (Sup        => Sup,
         Frame_Ns   => Frame.Timestamp_Ns,
         Now_Ns     => Now_Ns,
         Speed      => Frame.Ego_Speed_Mps,
         Gap        => Frame.Obstacle_Gap_M,
         Req_Accel  => Frame.Requested_Accel,
         Max_Decel  => Frame.Max_Brake_Decel,
         Safe_Accel => Safe_Accel,
         Status     => Status);
   end Spark_Supervise_Frame;

end Braking_Envelope_Gate;
