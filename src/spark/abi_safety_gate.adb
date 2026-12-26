pragma Ada_2022;

package body Abi_Safety_Gate
  with SPARK_Mode => On
is

   procedure Verify_Core
     (Env       : in out Safety_Envelope;
      Cmd_Ns    : Unsigned_64;
      Now_Ns    : Unsigned_64;
      Steer     : Safe_Steer_Rad;
      Accel     : Safe_Accel_Mps2;
      Out_Steer : out Safe_Steer_Rad;
      Out_Accel : out Safe_Accel_Mps2;
      Status    : out int) is
   begin
      if Env.Fault_Latch /= 0 then
         Out_Steer := 0.0;
         Out_Accel := 0.0;
         Status := Abi_Err_Fault_Latched;
         return;
      end if;

      if Now_Ns < Cmd_Ns or else Now_Ns - Cmd_Ns > Max_Cmd_Age_Ns then
         Env.Fault_Latch := 1;
         Out_Steer := 0.0;
         Out_Accel := 0.0;
         Status := Abi_Err_Stale_Cmd;
         return;
      end if;

      if abs (Steer) > Env.Max_Steer or else abs (Accel) > Env.Max_Accel then
         Env.Fault_Latch := 1;
         Out_Steer := 0.0;
         Out_Accel := 0.0;
         Status := Abi_Err_Envelope_Limit;
         return;
      end if;

      Out_Steer := Steer;
      Out_Accel := Accel;
      Status := Abi_Ok;
   end Verify_Core;

   procedure Spark_Intercept_Actuation
     (Env      : in out Safety_Envelope;
      Cmd_In   : Raw_Control_Cmd;
      Now_Ns   : Unsigned_64;
      Safe_Out : out Safe_Control_Out;
      Status   : out int)
   is
      Verified_Steer : Safe_Steer_Rad;
      Verified_Accel : Safe_Accel_Mps2;
   begin
      if not Env'Valid_Scalars then
         Env := (Max_Steer => 0.50, Max_Accel => 4.0, Fault_Latch => 1, Reserved => 0);
         Safe_Out := (Steer_Rad => 0.0, Accel_Mps2 => 0.0);
         Status := Abi_Err_Non_Finite;
         return;
      end if;

      if Env.Fault_Latch /= 0 then
         Safe_Out := (Steer_Rad => 0.0, Accel_Mps2 => 0.0);
         Status := Abi_Err_Fault_Latched;
         return;
      end if;

      if Env.Max_Steer not in Pos_Steer_Lim or else Env.Max_Accel not in Pos_Accel_Lim then
         Env.Fault_Latch := 1;
         Safe_Out := (Steer_Rad => 0.0, Accel_Mps2 => 0.0);
         Status := Abi_Err_Envelope_Limit;
         return;
      end if;

      if not Cmd_In'Valid_Scalars then
         Env.Fault_Latch := 1;
         Safe_Out := (Steer_Rad => 0.0, Accel_Mps2 => 0.0);
         Status := Abi_Err_Non_Finite;
         return;
      end if;

      if Cmd_In.Steer_Rad not in Safe_Steer_Rad or else Cmd_In.Accel_Mps2 not in Safe_Accel_Mps2
      then
         Env.Fault_Latch := 1;
         Safe_Out := (Steer_Rad => 0.0, Accel_Mps2 => 0.0);
         Status := Abi_Err_Envelope_Limit;
         return;
      end if;

      Verify_Core
        (Env       => Env,
         Cmd_Ns    => Cmd_In.Timestamp_Ns,
         Now_Ns    => Now_Ns,
         Steer     => Cmd_In.Steer_Rad,
         Accel     => Cmd_In.Accel_Mps2,
         Out_Steer => Verified_Steer,
         Out_Accel => Verified_Accel,
         Status    => Status);
      Safe_Out := (Steer_Rad => Verified_Steer, Accel_Mps2 => Verified_Accel);
   end Spark_Intercept_Actuation;

end Abi_Safety_Gate;
