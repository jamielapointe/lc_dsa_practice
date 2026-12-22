pragma Ada_2022;

package body Av_Telemetry_Shield
  with SPARK_Mode => On
is

   procedure Sanitize_Packet
     (Pkt : Raw_Sensor_Packet; Safe_Out : out Safe_Chassis_State; Status : out Sanitize_Status)
   is
      Centibar_Quantum : constant Brake_Pressure_Bar := 0.01;
   begin
      if not Pkt'Valid_Scalars
        or else not Pkt.Raw_Speed_Mps'Valid
        or else not Pkt.Raw_Steer_Rad'Valid
      then
         Safe_Out := Zero_Safe_State;
         Status := Telemetry_Err_Invalid_Float;
         return;
      end if;

      if Pkt.Raw_Speed_Mps not in Wheel_Speed_Mps
        or else Pkt.Raw_Steer_Rad not in Steer_Angle_Rad
        or else Pkt.Raw_Brake_Cbar not in 0 .. 25_000
      then
         Safe_Out := Zero_Safe_State;
         Status := Telemetry_Err_Out_Of_Range;
         return;
      end if;

      Safe_Out :=
        (Speed_Mps => Pkt.Raw_Speed_Mps,
         Steer_Rad => Pkt.Raw_Steer_Rad,
         Brake_Bar => Centibar_Quantum * Pkt.Raw_Brake_Cbar,
         Next_Seq  => Pkt.Seq + 1);
      Status := Telemetry_Ok;
   end Sanitize_Packet;

   procedure Sanitize_Binary64_Command
     (Pkt         : Raw_Binary64_Packet;
      Bound       : Positive_Torque_Bound_64;
      Safe_Torque : out Safe_Torque_64;
      Status      : out Sanitize_Status) is
   begin
      if not Pkt'Valid_Scalars or else not Pkt.Raw_Torque'Valid then
         Safe_Torque := 0.0;
         Status := Telemetry_Err_Invalid_Float;
         return;
      end if;

      if Pkt.Raw_Torque not in -Bound .. Bound then
         Safe_Torque := 0.0;
         Status := Telemetry_Err_Out_Of_Range;
         return;
      end if;

      Safe_Torque := Pkt.Raw_Torque;
      Status := Telemetry_Ok;
   end Sanitize_Binary64_Command;

end Av_Telemetry_Shield;
