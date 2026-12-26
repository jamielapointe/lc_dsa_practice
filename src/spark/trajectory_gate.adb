pragma Ada_2022;

package body Trajectory_Gate
  with SPARK_Mode => On
is

   procedure Validate_Waypoint_Core
     (Ctx        : in out Controller_Context;
      Speed      : Speed_Scalar;
      Curvature  : Curvature_Scalar;
      Safe_Speed : out Speed_Scalar;
      Status     : out int)
   is
      Lat_Accel : C_float;
   begin
      if Ctx.Latched /= 0 then
         Safe_Speed := 0.0;
         Status := Traj_Err_Latched;
         return;
      end if;

      Lat_Accel := (Speed * Speed) * abs (Curvature);
      if Lat_Accel > Ctx.Max_Lat_Accel then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Lateral_Accel;
         return;
      end if;

      Safe_Speed := Speed;
      Status := Traj_Ok;
   end Validate_Waypoint_Core;

   procedure Spark_Eval_Waypoint
     (Ctx        : in out Controller_Context;
      Wp         : Raw_Waypoint;
      Safe_Speed : out C_float;
      Status     : out int)
   is
      Verified_Speed : Speed_Scalar;
   begin
      if not Ctx'Valid_Scalars then
         Ctx := (Max_Lat_Accel => 6.0, Latched => 1);
         Safe_Speed := 0.0;
         Status := Traj_Err_Non_Finite;
         return;
      end if;

      if Ctx.Latched /= 0 then
         Safe_Speed := 0.0;
         Status := Traj_Err_Latched;
         return;
      end if;

      if Ctx.Max_Lat_Accel not in Lat_Accel_Limit then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Lateral_Accel;
         return;
      end if;

      if not Wp'Valid_Scalars then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Non_Finite;
         return;
      end if;

      if Wp.Target_Speed_Mps not in Speed_Scalar or else Wp.Curvature_Inv_M not in Curvature_Scalar
      then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Speed_Bounds;
         return;
      end if;

      Validate_Waypoint_Core
        (Ctx        => Ctx,
         Speed      => Wp.Target_Speed_Mps,
         Curvature  => Wp.Curvature_Inv_M,
         Safe_Speed => Verified_Speed,
         Status     => Status);
      Safe_Speed := Verified_Speed;
   end Spark_Eval_Waypoint;

end Trajectory_Gate;
