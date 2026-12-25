pragma Ada_2022;
with Interfaces;   use Interfaces;
with Interfaces.C; use Interfaces.C;

package Trajectory_Gate
  with Pure, SPARK_Mode => On
is
   Max_Speed_Mps      : constant := 40.0;
   Max_Curvature_Inv  : constant := 0.50;
   Max_Lat_Accel_Mps2 : constant := 8.0;

   subtype Speed_Scalar is C_float range 0.0 .. Max_Speed_Mps;
   subtype Curvature_Scalar is C_float range -Max_Curvature_Inv .. Max_Curvature_Inv;
   subtype Lat_Accel_Limit is C_float range 0.5 .. Max_Lat_Accel_Mps2;

   Traj_Ok                : constant int := 0;
   Traj_Err_Non_Finite    : constant int := 1;
   Traj_Err_Speed_Bounds  : constant int := 2;
   Traj_Err_Lateral_Accel : constant int := 3;
   Traj_Err_Latched       : constant int := 4;
   Traj_Err_Unimplemented : constant int := -99;

   type Raw_Waypoint is record
      Target_Speed_Mps : C_float := 0.0;
      Curvature_Inv_M  : C_float := 0.0;
   end record
   with Convention => C, Size => 64, Object_Size => 64, Alignment => 4;

   for Raw_Waypoint use
     record
       Target_Speed_Mps at 0 range 0 .. 31;
       Curvature_Inv_M at 4 range 0 .. 31;
     end record;

   type Controller_Context is record
      Max_Lat_Accel : C_float := 6.0;
      Latched       : Unsigned_32 := 0;
   end record
   with Convention => C, Size => 64, Object_Size => 64, Alignment => 4;

   for Controller_Context use
     record
       Max_Lat_Accel at 0 range 0 .. 31;
       Latched at 4 range 0 .. 31;
     end record;

   procedure Validate_Waypoint_Core
     (Ctx        : in out Controller_Context;
      Speed      : Speed_Scalar;
      Curvature  : Curvature_Scalar;
      Safe_Speed : out Speed_Scalar;
      Status     : out int)
   with
     Global => null,
     Always_Terminates,
     Pre    => Ctx.Max_Lat_Accel in Lat_Accel_Limit,
     Post   =>
       Status /= Traj_Err_Unimplemented
       and then Ctx.Max_Lat_Accel = Ctx'Old.Max_Lat_Accel
       and then (if Status = Traj_Ok
                 then
                   Ctx.Latched = 0
                   and then Safe_Speed = Speed
                   and then (Speed * Speed) * abs (Curvature) <= Ctx.Max_Lat_Accel
                 else Ctx.Latched /= 0 and then Safe_Speed = 0.0);

   procedure Spark_Eval_Waypoint
     (Ctx        : in out Controller_Context;
      Wp         : Raw_Waypoint;
      Safe_Speed : out C_float;
      Status     : out int)
   with
     Export              => True,
     Convention          => C,
     External_Name       => "spark_eval_waypoint",
     --  SAFETY: Zero-Trust C++23 FFI boundary; Ctx and Wp are validated
     --  via 'Valid_Scalars before constrained subtype conversion.
     Potentially_Invalid => (Ctx, Wp),
     Global              => null,
     Always_Terminates,
     Post                =>
       Status /= Traj_Err_Unimplemented
       and then Ctx'Valid_Scalars
       and then (if Status = Traj_Ok
                 then
                   Ctx.Latched = 0
                   and then Ctx.Max_Lat_Accel in Lat_Accel_Limit
                   and then Wp'Valid_Scalars
                   and then Safe_Speed in Speed_Scalar
                   and then Safe_Speed = Wp.Target_Speed_Mps
                 else Ctx.Latched /= 0 and then Safe_Speed = 0.0);
end Trajectory_Gate;
