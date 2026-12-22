pragma Ada_2022;
with Interfaces; use Interfaces;

package Av_Telemetry_Shield
  with SPARK_Mode => On
is
   --  Constrained IEEE-754 binary32 & binary64 subtypes statically forbid NaN and +/-Inf
   subtype Wheel_Speed_Mps is Float range -15.0 .. 75.0;
   subtype Steer_Angle_Rad is Float range -0.75 .. 0.75;

   Max_Torque_Limit_64 : constant := 500.0;
   subtype Safe_Torque_64 is IEEE_Float_64 range -Max_Torque_Limit_64 .. Max_Torque_Limit_64;
   subtype Positive_Torque_Bound_64 is IEEE_Float_64 range 0.0 .. Max_Torque_Limit_64;

   --  Deterministic fixed-point hydraulic brake pressure (0.01 bar exact Small)
   type Brake_Pressure_Bar is delta 0.01 range 0.0 .. 250.0 with Small => 0.01;

   --  Wrap-around 16-bit CAN/Ethernet frame sequence counter
   type Frame_Counter is mod 2**16;

   type Sanitize_Status is
     (Telemetry_Ok,
      Telemetry_Err_Invalid_Float,
      Telemetry_Err_Out_Of_Range,
      Telemetry_Err_Unimplemented);

   type Raw_Sensor_Packet is record
      Raw_Speed_Mps  : Float := 0.0;
      Raw_Steer_Rad  : Float := 0.0;
      Raw_Brake_Cbar : Integer := 0;
      Seq            : Frame_Counter := 0;
   end record;

   type Safe_Chassis_State is record
      Speed_Mps : Wheel_Speed_Mps := 0.0;
      Steer_Rad : Steer_Angle_Rad := 0.0;
      Brake_Bar : Brake_Pressure_Bar := 0.0;
      Next_Seq  : Frame_Counter := 0;
   end record;

   type Raw_Binary64_Packet is record
      Raw_Torque : IEEE_Float_64 := 0.0;
   end record;

   Zero_Safe_State : constant Safe_Chassis_State :=
     (Speed_Mps => 0.0, Steer_Rad => 0.0, Brake_Bar => 0.0, Next_Seq => 0);

   procedure Sanitize_Packet
     (Pkt : Raw_Sensor_Packet; Safe_Out : out Safe_Chassis_State; Status : out Sanitize_Status)
   with
     --  SAFETY: Untrusted chassis telemetry packet checked via 'Valid_Scalars and 'Valid
     --  before physical range predicates so IEEE-754 NaN/Inf bit patterns cannot bypass guards.
     Potentially_Invalid => Pkt,
     Global              => null,
     Always_Terminates,
     Post                =>
       Status /= Telemetry_Err_Unimplemented
       and then (if not Pkt'Valid_Scalars then Status = Telemetry_Err_Invalid_Float)
       and then (if Status = Telemetry_Ok
                 then
                   Pkt'Valid_Scalars
                   and then Safe_Out.Speed_Mps = Pkt.Raw_Speed_Mps
                   and then Safe_Out.Steer_Rad = Pkt.Raw_Steer_Rad
                   and then Safe_Out.Next_Seq = Pkt.Seq + 1
                 else Safe_Out = Zero_Safe_State);

   procedure Sanitize_Binary64_Command
     (Pkt         : Raw_Binary64_Packet;
      Bound       : Positive_Torque_Bound_64;
      Safe_Torque : out Safe_Torque_64;
      Status      : out Sanitize_Status)
   with
     --  SAFETY: Untrusted IEEE-754 binary64 actuation packet checked via 'Valid_Scalars and
     --  'Valid prior to range comparisons so NaN and +/-Inf never bypass envelope bounds.
     Potentially_Invalid => Pkt,
     Global              => null,
     Always_Terminates,
     Post                =>
       Status /= Telemetry_Err_Unimplemented
       and then (if not Pkt'Valid_Scalars then Status = Telemetry_Err_Invalid_Float)
       and then (if Status = Telemetry_Ok
                 then
                   Pkt'Valid_Scalars
                   and then Safe_Torque = Pkt.Raw_Torque
                   and then Safe_Torque in -Bound .. Bound
                 else Safe_Torque = 0.0);
end Av_Telemetry_Shield;
