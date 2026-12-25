pragma Ada_2022;
with Ada.Unchecked_Conversion;
with AUnit.Assertions; use AUnit.Assertions;
with Interfaces;       use Interfaces;
with Interfaces.C;     use Interfaces.C;
with Trajectory_Gate;  use Trajectory_Gate;

package body Test_Trajectory_Gate is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Nominal_Horizon'Access, "Tier 1: Nominal waypoint");
      Register_Routine (T, Test_Tier2_Exact_Lateral_Bound'Access, "Tier 2: Exact v^2*k bound");
      Register_Routine (T, Test_Tier3_Lateral_Accel_Latch'Access, "Tier 3: Lateral G latch");
      Register_Routine (T, Test_Tier4_Nan_Waypoint_Latch'Access, "Tier 4: NaN waypoint");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("11 Lateral-Acceleration Trajectory Gate");
   end Name;

   procedure Test_Tier1_Nominal_Horizon (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Ctx        : Controller_Context := (Max_Lat_Accel => 6.0, Latched => 0);
      Safe_Speed : C_float;
      Status     : int;
   begin
      Spark_Eval_Waypoint
        (Ctx, (Target_Speed_Mps => 15.0, Curvature_Inv_M => 0.02), Safe_Speed, Status);
      Assert (Status = Traj_Ok and then Safe_Speed = 15.0 and then Ctx.Latched = 0, "Nominal");
   end Test_Tier1_Nominal_Horizon;

   procedure Test_Tier2_Exact_Lateral_Bound (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Ctx        : Controller_Context := (Max_Lat_Accel => 6.0, Latched => 0);
      Safe_Speed : C_float;
      Status     : int;
   begin
      Spark_Eval_Waypoint
        (Ctx, (Target_Speed_Mps => 20.0, Curvature_Inv_M => 0.015), Safe_Speed, Status);
      Assert (Status = Traj_Ok and then Safe_Speed = 20.0, "400 * 0.015 = 6.0 exact bound");
   end Test_Tier2_Exact_Lateral_Bound;

   procedure Test_Tier3_Lateral_Accel_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Ctx        : Controller_Context := (Max_Lat_Accel => 6.0, Latched => 0);
      Safe_Speed : C_float;
      Status     : int;
   begin
      Spark_Eval_Waypoint
        (Ctx, (Target_Speed_Mps => 25.0, Curvature_Inv_M => 0.02), Safe_Speed, Status);
      Assert
        (Status = Traj_Err_Lateral_Accel and then Safe_Speed = 0.0 and then Ctx.Latched /= 0,
         "12.5 > 6.0 trips latch");
      Spark_Eval_Waypoint
        (Ctx, (Target_Speed_Mps => 5.0, Curvature_Inv_M => 0.0), Safe_Speed, Status);
      Assert (Status = Traj_Err_Latched, "Latched context rejects subsequent waypoints");
   end Test_Tier3_Lateral_Accel_Latch;

   procedure Test_Tier4_Nan_Waypoint_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      --  SAFETY: Suppress caller-side -gnatVa validity check while injecting NaN into C_float.
      pragma Suppress (Validity_Check);
      --  SAFETY: Intentional IEEE-754 quiet-NaN bit-pattern injection for FFI boundary test.
      function Bits_To_C_Float is new
        Ada.Unchecked_Conversion (Source => Unsigned_32, Target => C_float);

      Ctx        : Controller_Context := (Max_Lat_Accel => 6.0, Latched => 0);
      Safe_Speed : C_float;
      Status     : int;
   begin
      Spark_Eval_Waypoint
        (Ctx,
         (Target_Speed_Mps => Bits_To_C_Float (16#7FC0_0001#), Curvature_Inv_M => 0.0),
         Safe_Speed,
         Status);
      Assert (Status = Traj_Err_Non_Finite and then Ctx.Latched /= 0, "NaN waypoint latched");

      --  Out-of-range unconstrained C_float Controller_Context.Max_Lat_Accel must fail closed
      declare
         Bad_Ctx : Controller_Context := (Max_Lat_Accel => 99.0, Latched => 0);
      begin
         Spark_Eval_Waypoint
           (Bad_Ctx, (Target_Speed_Mps => 5.0, Curvature_Inv_M => 0.0), Safe_Speed, Status);
         Assert
           (Status = Traj_Err_Lateral_Accel and then Bad_Ctx.Latched /= 0 and then Safe_Speed = 0.0,
            "Out-of-range Controller_Context.Max_Lat_Accel must reject and latch");
      end;
   end Test_Tier4_Nan_Waypoint_Latch;

end Test_Trajectory_Gate;
