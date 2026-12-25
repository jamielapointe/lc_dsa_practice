pragma Ada_2022;
with Interfaces;   use Interfaces;
with Interfaces.C; use Interfaces.C;

package Abi_Safety_Gate
  with Pure, SPARK_Mode => On
is
   Max_Cmd_Age_Ns : constant Unsigned_64 := 5_000_000;
   Max_Steer_Rad  : constant := 0.70;
   Max_Accel_Mps2 : constant := 8.0;

   subtype Safe_Steer_Rad is C_float range -Max_Steer_Rad .. Max_Steer_Rad;
   subtype Safe_Accel_Mps2 is C_float range -Max_Accel_Mps2 .. Max_Accel_Mps2;
   subtype Pos_Steer_Lim is C_float range 0.0 .. Max_Steer_Rad;
   subtype Pos_Accel_Lim is C_float range 0.0 .. Max_Accel_Mps2;

   Abi_Ok                 : constant int := 0;
   Abi_Err_Null_Ptr       : constant int := -1;
   Abi_Err_Stale_Cmd      : constant int := -2;
   Abi_Err_Non_Finite     : constant int := -3;
   Abi_Err_Envelope_Limit : constant int := -4;
   Abi_Err_Fault_Latched  : constant int := -5;
   Abi_Err_Unimplemented  : constant int := -99;

   type Raw_Control_Cmd is record
      Timestamp_Ns : Unsigned_64 := 0;
      Steer_Rad    : C_float := 0.0;
      Accel_Mps2   : C_float := 0.0;
   end record
   with Convention => C, Size => 128, Object_Size => 128, Alignment => 8;

   for Raw_Control_Cmd use
     record
       Timestamp_Ns at 0 range 0 .. 63;
       Steer_Rad at 8 range 0 .. 31;
       Accel_Mps2 at 12 range 0 .. 31;
     end record;

   type Safe_Control_Out is record
      Steer_Rad  : C_float := 0.0;
      Accel_Mps2 : C_float := 0.0;
   end record
   with Convention => C, Size => 64, Object_Size => 64, Alignment => 4;

   for Safe_Control_Out use
     record
       Steer_Rad at 0 range 0 .. 31;
       Accel_Mps2 at 4 range 0 .. 31;
     end record;

   type Safety_Envelope is record
      Max_Steer   : C_float := 0.50;
      Max_Accel   : C_float := 4.0;
      Fault_Latch : Unsigned_32 := 0;
      Reserved    : Unsigned_32 := 0;
   end record
   with Convention => C, Size => 128, Object_Size => 128, Alignment => 4;

   for Safety_Envelope use
     record
       Max_Steer at 0 range 0 .. 31;
       Max_Accel at 4 range 0 .. 31;
       Fault_Latch at 8 range 0 .. 31;
       Reserved at 12 range 0 .. 31;
     end record;

   procedure Verify_Core
     (Env       : in out Safety_Envelope;
      Cmd_Ns    : Unsigned_64;
      Now_Ns    : Unsigned_64;
      Steer     : Safe_Steer_Rad;
      Accel     : Safe_Accel_Mps2;
      Out_Steer : out Safe_Steer_Rad;
      Out_Accel : out Safe_Accel_Mps2;
      Status    : out int)
   with
     Global => null,
     Always_Terminates,
     Pre    => Env.Max_Steer in Pos_Steer_Lim and then Env.Max_Accel in Pos_Accel_Lim,
     Post   =>
       Status /= Abi_Err_Unimplemented
       and then Env.Max_Steer = Env'Old.Max_Steer
       and then Env.Max_Accel = Env'Old.Max_Accel
       and then (if Status = Abi_Ok
                 then
                   Env.Fault_Latch = 0
                   and then Out_Steer = Steer
                   and then Out_Accel = Accel
                   and then abs (Out_Steer) <= Env.Max_Steer
                   and then abs (Out_Accel) <= Env.Max_Accel
                 else Env.Fault_Latch /= 0 and then Out_Steer = 0.0 and then Out_Accel = 0.0);

   procedure Spark_Intercept_Actuation
     (Env      : in out Safety_Envelope;
      Cmd_In   : Raw_Control_Cmd;
      Now_Ns   : Unsigned_64;
      Safe_Out : out Safe_Control_Out;
      Status   : out int)
   with
     Export              => True,
     Convention          => C,
     External_Name       => "spark_intercept_actuation",
     --  SAFETY: Zero-Trust C23 FFI boundary; Env and Cmd_In are validated
     --  via 'Valid_Scalars before constrained subtype conversion.
     Potentially_Invalid => (Env, Cmd_In),
     Global              => null,
     Always_Terminates,
     Post                =>
       Status /= Abi_Err_Unimplemented
       and then Env'Valid_Scalars
       and then (if Status = Abi_Ok
                 then
                   Env.Fault_Latch = 0
                   and then Env.Max_Steer in Pos_Steer_Lim
                   and then Env.Max_Accel in Pos_Accel_Lim
                   and then Safe_Out.Steer_Rad in Safe_Steer_Rad
                   and then Safe_Out.Accel_Mps2 in Safe_Accel_Mps2
                   and then abs (Safe_Out.Steer_Rad) <= Env.Max_Steer
                   and then abs (Safe_Out.Accel_Mps2) <= Env.Max_Accel
                 else
                   Env.Fault_Latch /= 0
                   and then Safe_Out.Steer_Rad = 0.0
                   and then Safe_Out.Accel_Mps2 = 0.0);
end Abi_Safety_Gate;
