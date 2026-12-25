pragma Ada_2022;
with Abi_Safety_Gate;  use Abi_Safety_Gate;
with Ada.Unchecked_Conversion;
with AUnit.Assertions; use AUnit.Assertions;
with Interfaces;       use Interfaces;
with Interfaces.C;     use Interfaces.C;

package body Test_Abi_Safety_Gate is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Nominal'Access, "Tier 1: Nominal C23 ABI pass-through");
      Register_Routine (T, Test_Tier2_Exact_Boundary'Access, "Tier 2: Exact boundary");
      Register_Routine (T, Test_Tier3_Nan_Ingress_Latch'Access, "Tier 3: NaN C_float shield");
      Register_Routine (T, Test_Tier4_Stale_And_Envelope_Latch'Access, "Tier 4: Stale & latch");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("09 C23-to-SPARK Zero-Trust ABI Gate");
   end Name;

   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Env      : Safety_Envelope := (Max_Steer => 0.50, Max_Accel => 4.0, others => 0);
      Cmd      : constant Raw_Control_Cmd :=
        (Timestamp_Ns => 1_000_000, Steer_Rad => 0.25, Accel_Mps2 => 2.5);
      Safe_Out : Safe_Control_Out;
      Status   : int;
   begin
      Spark_Intercept_Actuation (Env, Cmd, 2_000_000, Safe_Out, Status);
      Assert (Status = Abi_Ok and then Env.Fault_Latch = 0, "Nominal pass");
      Assert (Safe_Out.Steer_Rad = 0.25 and then Safe_Out.Accel_Mps2 = 2.5, "Exact outputs");
   end Test_Tier1_Nominal;

   procedure Test_Tier2_Exact_Boundary (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Env      : Safety_Envelope := (Max_Steer => 0.50, Max_Accel => 4.0, others => 0);
      Cmd      : constant Raw_Control_Cmd :=
        (Timestamp_Ns => 1_000_000, Steer_Rad => -0.50, Accel_Mps2 => 4.0);
      Safe_Out : Safe_Control_Out;
      Status   : int;
   begin
      Spark_Intercept_Actuation (Env, Cmd, 6_000_000, Safe_Out, Status);
      Assert (Status = Abi_Ok and then Safe_Out.Steer_Rad = -0.50, "Exact 5ms &steer bound");
   end Test_Tier2_Exact_Boundary;

   procedure Test_Tier3_Nan_Ingress_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      --  SAFETY: Suppress caller-side -gnatVa validity check while injecting NaN into C_float.
      pragma Suppress (Validity_Check);
      --  SAFETY: Intentional IEEE-754 quiet-NaN bit-pattern injection for FFI boundary test.
      function Bits_To_C_Float is new
        Ada.Unchecked_Conversion (Source => Unsigned_32, Target => C_float);

      Env      : Safety_Envelope := (Max_Steer => 0.50, Max_Accel => 4.0, others => 0);
      Cmd      : constant Raw_Control_Cmd :=
        (Timestamp_Ns => 1_000_000,
         Steer_Rad    => Bits_To_C_Float (16#7FC0_0001#),
         Accel_Mps2   => 1.0);
      Safe_Out : Safe_Control_Out;
      Status   : int;
   begin
      Spark_Intercept_Actuation (Env, Cmd, 2_000_000, Safe_Out, Status);
      Assert (Status = Abi_Err_Non_Finite and then Env.Fault_Latch /= 0, "NaN must latch fault");
      Assert (Safe_Out.Steer_Rad = 0.0 and then Safe_Out.Accel_Mps2 = 0.0, "Zeroed on NaN");
   end Test_Tier3_Nan_Ingress_Latch;

   procedure Test_Tier4_Stale_And_Envelope_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Env      : Safety_Envelope := (Max_Steer => 0.50, Max_Accel => 4.0, others => 0);
      Stale    : constant Raw_Control_Cmd :=
        (Timestamp_Ns => 1_000_000, Steer_Rad => 0.1, Accel_Mps2 => 1.0);
      Fresh    : constant Raw_Control_Cmd :=
        (Timestamp_Ns => 7_000_000, Steer_Rad => 0.1, Accel_Mps2 => 1.0);
      Safe_Out : Safe_Control_Out;
      Status   : int;
   begin
      Spark_Intercept_Actuation (Env, Stale, 6_000_001, Safe_Out, Status);
      Assert (Status = Abi_Err_Stale_Cmd and then Env.Fault_Latch /= 0, "Stale cmd trips latch");
      Spark_Intercept_Actuation (Env, Fresh, 7_500_000, Safe_Out, Status);
      Assert (Status = Abi_Err_Fault_Latched, "Latched envelope rejects fresh commands");

      --  Out-of-range unconstrained C_float envelope wire fields must fail closed and latch
      declare
         Bad_Env : Safety_Envelope := (Max_Steer => 99.0, Max_Accel => 4.0, others => 0);
      begin
         Spark_Intercept_Actuation (Bad_Env, Fresh, 7_500_000, Safe_Out, Status);
         Assert
           (Status = Abi_Err_Envelope_Limit
            and then Bad_Env.Fault_Latch /= 0
            and then Safe_Out.Steer_Rad = 0.0
            and then Safe_Out.Accel_Mps2 = 0.0,
            "Out-of-range Safety_Envelope.Max_Steer must reject and latch");
      end;
   end Test_Tier4_Stale_And_Envelope_Latch;

end Test_Abi_Safety_Gate;
