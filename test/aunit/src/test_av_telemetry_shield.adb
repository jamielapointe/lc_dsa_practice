pragma Ada_2022;
with Ada.Unchecked_Conversion;
with AUnit.Assertions;    use AUnit.Assertions;
with Av_Telemetry_Shield; use Av_Telemetry_Shield;
with Interfaces;          use Interfaces;

package body Test_Av_Telemetry_Shield is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Nominal'Access, "Tier 1: Nominal packet & binary64");
      Register_Routine (T, Test_Tier2_Boundaries'Access, "Tier 2: Exact physical bounds");
      Register_Routine
        (T, Test_Tier3_Float32_Nan_Inf_Shield'Access, "Tier 3: Float32 NaN/Inf bit patterns");
      Register_Routine
        (T,
         Test_Tier4_Binary64_Nan_Inf_Shield'Access,
         "Tier 4: IEEE_Float_64 NaN/Inf bit patterns");
      Register_Routine (T, Test_Tier5_Range_Guard'Access, "Tier 5: Finite out-of-range guards");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("01 Strong Types & IEEE-754 NaN Shield");
   end Name;

   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Pkt         : constant Raw_Sensor_Packet :=
        (Raw_Speed_Mps => 22.5, Raw_Steer_Rad => -0.15, Raw_Brake_Cbar => 1_250, Seq => 65_535);
      Safe_Out    : Safe_Chassis_State;
      Safe_Torque : Safe_Torque_64;
      Status      : Sanitize_Status;
   begin
      Sanitize_Packet (Pkt, Safe_Out, Status);
      Assert (Status = Telemetry_Ok, "Nominal packet must return Telemetry_Ok");
      Assert (Safe_Out.Speed_Mps = 22.5, "Speed must match 22.5 m/s");
      Assert (Safe_Out.Steer_Rad = -0.15, "Steering must match -0.15 rad");
      Assert (Safe_Out.Brake_Bar = 12.50, "Fixed-point brake pressure mismatch");
      Assert (Safe_Out.Next_Seq = 0, "16-bit modular counter must wrap to 0");

      Sanitize_Binary64_Command ((Raw_Torque => -42.25), 100.0, Safe_Torque, Status);
      Assert (Status = Telemetry_Ok and then Safe_Torque = -42.25, "Nominal binary64 torque");
   end Test_Tier1_Nominal;

   procedure Test_Tier2_Boundaries (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Pkt         : constant Raw_Sensor_Packet :=
        (Raw_Speed_Mps => 75.0, Raw_Steer_Rad => 0.75, Raw_Brake_Cbar => 25_000, Seq => 41);
      Safe_Out    : Safe_Chassis_State;
      Safe_Torque : Safe_Torque_64;
      Status      : Sanitize_Status;
   begin
      Sanitize_Packet (Pkt, Safe_Out, Status);
      Assert (Status = Telemetry_Ok, "Exact upper boundaries must succeed");
      Assert (Safe_Out.Speed_Mps = 75.0, "Max wheel speed 75.0 must pass");
      Assert (Safe_Out.Brake_Bar = 250.0, "Max brake pressure 250.0 must pass");
      Assert (Safe_Out.Next_Seq = 42, "Sequence must increment to 42");

      Sanitize_Binary64_Command ((Raw_Torque => 500.0), 500.0, Safe_Torque, Status);
      Assert (Status = Telemetry_Ok and then Safe_Torque = 500.0, "Exact binary64 bound");
   end Test_Tier2_Boundaries;

   procedure Test_Tier3_Float32_Nan_Inf_Shield (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      --  SAFETY: Suppress caller-side -gnatVa scalar validity checks while injecting NaN/Inf.
      pragma Suppress (Validity_Check);
      --  SAFETY: Intentional IEEE-754 binary32 NaN/Inf bit-pattern conversion for negative tests.
      function Bits_To_Float is new
        Ada.Unchecked_Conversion (Source => Unsigned_32, Target => Float);

      type Bit_Array_32 is array (Positive range <>) of Unsigned_32;
      Corrupt_Patterns : constant Bit_Array_32 :=
        [16#7FC0_0001#, --  Quiet NaN
         16#7F80_0001#, --  Signaling NaN
         16#FFC0_0001#, --  Negative quiet NaN
         16#7F80_0000#, --  +Infinity
         16#FF80_0000#]; --  -Infinity

      Safe_Out : Safe_Chassis_State;
      Status   : Sanitize_Status;
   begin
      for Bits of Corrupt_Patterns loop
         declare
            Bad_F     : constant Float := Bits_To_Float (Bits);
            Speed_Pkt : constant Raw_Sensor_Packet :=
              (Raw_Speed_Mps => Bad_F, Raw_Steer_Rad => 0.1, Raw_Brake_Cbar => 500, Seq => 10);
            Steer_Pkt : constant Raw_Sensor_Packet :=
              (Raw_Speed_Mps => 10.0, Raw_Steer_Rad => Bad_F, Raw_Brake_Cbar => 500, Seq => 10);
         begin
            Sanitize_Packet (Speed_Pkt, Safe_Out, Status);
            Assert (Status = Telemetry_Err_Invalid_Float, "Float32 speed NaN/Inf must reject");
            Assert (Safe_Out = Zero_Safe_State, "Float32 speed NaN/Inf must zero output");

            Sanitize_Packet (Steer_Pkt, Safe_Out, Status);
            Assert (Status = Telemetry_Err_Invalid_Float, "Float32 steer NaN/Inf must reject");
            Assert (Safe_Out = Zero_Safe_State, "Float32 steer NaN/Inf must zero output");
         end;
      end loop;
   end Test_Tier3_Float32_Nan_Inf_Shield;

   procedure Test_Tier4_Binary64_Nan_Inf_Shield (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      --  SAFETY: Suppress caller-side -gnatVa scalar validity checks while injecting FP64 NaN/Inf.
      pragma Suppress (Validity_Check);
      --  SAFETY: Intentional IEEE-754 binary64 NaN/Inf bit-pattern conversion for negative tests.
      function Bits_To_Float64 is new
        Ada.Unchecked_Conversion (Source => Unsigned_64, Target => IEEE_Float_64);

      type Bit_Array_64 is array (Positive range <>) of Unsigned_64;
      Corrupt_Patterns_64 : constant Bit_Array_64 :=
        [16#7FF8_0000_0000_0001#, --  Quiet NaN
         16#FFF8_0000_0000_0001#, --  Negative quiet NaN
         16#7FF0_0000_0000_0001#, --  Signaling NaN
         16#7FF0_0000_0000_0000#, --  +Infinity
         16#FFF0_0000_0000_0000#]; --  -Infinity

      Safe_Torque : Safe_Torque_64;
      Status      : Sanitize_Status;
   begin
      for Bits of Corrupt_Patterns_64 loop
         Sanitize_Binary64_Command
           ((Raw_Torque => Bits_To_Float64 (Bits)), 120.0, Safe_Torque, Status);
         Assert (Status = Telemetry_Err_Invalid_Float, "IEEE_Float_64 NaN/Inf must reject");
         Assert (Safe_Torque = 0.0, "IEEE_Float_64 NaN/Inf must force 0.0 safe torque");
      end loop;
   end Test_Tier4_Binary64_Nan_Inf_Shield;

   procedure Test_Tier5_Range_Guard (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Pkt         : constant Raw_Sensor_Packet :=
        (Raw_Speed_Mps => 95.0, Raw_Steer_Rad => 0.0, Raw_Brake_Cbar => 1_000, Seq => 7);
      Safe_Out    : Safe_Chassis_State;
      Safe_Torque : Safe_Torque_64;
      Status      : Sanitize_Status;
   begin
      Sanitize_Packet (Pkt, Safe_Out, Status);
      Assert (Status = Telemetry_Err_Out_Of_Range, "95 m/s exceeds 75 m/s cap");
      Assert (Safe_Out = Zero_Safe_State, "Out-of-range must zero outputs");

      Sanitize_Binary64_Command ((Raw_Torque => 250.0), 100.0, Safe_Torque, Status);
      Assert (Status = Telemetry_Err_Out_Of_Range and then Safe_Torque = 0.0, "FP64 range guard");
   end Test_Tier5_Range_Guard;

end Test_Av_Telemetry_Shield;
