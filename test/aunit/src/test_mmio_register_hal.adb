pragma Ada_2022;
with Ada.Unchecked_Conversion;
with AUnit.Assertions;  use AUnit.Assertions;
with Interfaces;        use Interfaces;
with Mmio_Register_Hal; use Mmio_Register_Hal;

package body Test_Mmio_Register_Hal is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Nominal_Arm'Access, "Tier 1: Nominal arm");
      Register_Routine (T, Test_Tier2_Bit_Layout'Access, "Tier 2: 32-bit layout");
      Register_Routine (T, Test_Tier3_Thermal_Fault'Access, "Tier 3: Over-temp");
      Register_Routine (T, Test_Tier4_Corrupt_Fifo'Access, "Tier 4: Bad FIFO");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("07 MMIO Volatile Register HAL");
   end Name;

   procedure Test_Tier1_Nominal_Arm (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Ctrl    : Control_Register;
      Outcome : Hal_Step_Outcome;
      Fault   : Unsigned_8;
   begin
      Hw_Status_Reg :=
        (Power_Good  => True,
         Over_Temp   => False,
         Over_Curr   => False,
         Watchdog_Ok => True,
         Reserved_Lo => 0,
         Fault_Code  => 0,
         Reserved_Hi => 0);
      Hw_Diag_Fifo_Reg := Healthy_Fifo_Magic;
      Service_Actuator_Hal (Ctrl, Outcome, Fault);
      Assert (Outcome = Hal_Drive_Armed, "Healthy hardware must arm drive");
      Assert (Ctrl.Drive_Enable and then not Ctrl.Brake_Engage, "Drive enabled");
   end Test_Tier1_Nominal_Arm;

   procedure Test_Tier2_Bit_Layout (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      --  SAFETY: Bit-exact 32-bit Status_Register to Unsigned_32 layout check.
      function To_U32 is new
        Ada.Unchecked_Conversion (Source => Status_Register, Target => Unsigned_32);
      Sample  : constant Status_Register :=
        (Power_Good  => True,
         Over_Temp   => False,
         Over_Curr   => True,
         Watchdog_Ok => False,
         Reserved_Lo => 0,
         Fault_Code  => 16#5A#,
         Reserved_Hi => 0);
      Ctrl    : Control_Register;
      Outcome : Hal_Step_Outcome;
      Fault   : Unsigned_8;
   begin
      Assert (To_U32 (Sample) = 16#0000_5A05#, "Exact 32-bit bitfield encoding");
      Hw_Status_Reg := Sample;
      Hw_Diag_Fifo_Reg := Healthy_Fifo_Magic;
      Service_Actuator_Hal (Ctrl, Outcome, Fault);
      Assert (Outcome = Hal_Fail_Safe_Braked and then Fault = 16#5A#, "Fault 0x5A");
   end Test_Tier2_Bit_Layout;

   procedure Test_Tier3_Thermal_Fault (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Ctrl    : Control_Register;
      Outcome : Hal_Step_Outcome;
      Fault   : Unsigned_8;
   begin
      Hw_Status_Reg :=
        (Power_Good  => True,
         Over_Temp   => True,
         Over_Curr   => False,
         Watchdog_Ok => True,
         Reserved_Lo => 0,
         Fault_Code  => 16#11#,
         Reserved_Hi => 0);
      Hw_Diag_Fifo_Reg := Healthy_Fifo_Magic;
      Service_Actuator_Hal (Ctrl, Outcome, Fault);
      Assert (Outcome = Hal_Fail_Safe_Braked, "Over_Temp must engage brake");
      Assert (Ctrl.Brake_Engage and then not Ctrl.Drive_Enable, "Brake latched");
   end Test_Tier3_Thermal_Fault;

   procedure Test_Tier4_Corrupt_Fifo (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Ctrl    : Control_Register;
      Outcome : Hal_Step_Outcome;
      Fault   : Unsigned_8;
   begin
      Hw_Status_Reg := (others => <>);
      Hw_Diag_Fifo_Reg := 16#0000_0000#;
      Service_Actuator_Hal (Ctrl, Outcome, Fault);
      Assert (Outcome = Hal_Fail_Safe_Braked, "Bad FIFO magic must brake");
      Assert (Ctrl.Brake_Engage and then not Ctrl.Drive_Enable, "Brake active");
   end Test_Tier4_Corrupt_Fifo;

end Test_Mmio_Register_Hal;
