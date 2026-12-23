pragma Ada_2022;
with Interfaces; use Interfaces;
with System;

package Mmio_Register_Hal
  with SPARK_Mode => On
is
   type UInt4 is mod 2**4 with Size => 4;
   type UInt16 is mod 2**16 with Size => 16;
   type UInt28 is mod 2**28 with Size => 28;

   Healthy_Fifo_Magic : constant Unsigned_32 := 16#A55A_F00D#;

   type Status_Register is record
      Power_Good  : Boolean := True;
      Over_Temp   : Boolean := False;
      Over_Curr   : Boolean := False;
      Watchdog_Ok : Boolean := True;
      Reserved_Lo : UInt4 := 0;
      Fault_Code  : Unsigned_8 := 0;
      Reserved_Hi : UInt16 := 0;
   end record
   with Size => 32, Object_Size => 32, Alignment => 4, Bit_Order => System.Low_Order_First;

   for Status_Register use
     record
       Power_Good at 0 range 0 .. 0;
       Over_Temp at 0 range 1 .. 1;
       Over_Curr at 0 range 2 .. 2;
       Watchdog_Ok at 0 range 3 .. 3;
       Reserved_Lo at 0 range 4 .. 7;
       Fault_Code at 0 range 8 .. 15;
       Reserved_Hi at 0 range 16 .. 31;
     end record;

   type Control_Register is record
      Drive_Enable : Boolean := False;
      Brake_Engage : Boolean := True;
      Clear_Fault  : Boolean := False;
      Heartbeat    : Boolean := False;
      Reserved     : UInt28 := 0;
   end record
   with Size => 32, Object_Size => 32, Alignment => 4, Bit_Order => System.Low_Order_First;

   for Control_Register use
     record
       Drive_Enable at 0 range 0 .. 0;
       Brake_Engage at 0 range 1 .. 1;
       Clear_Fault at 0 range 2 .. 2;
       Heartbeat at 0 range 3 .. 3;
       Reserved at 0 range 4 .. 31;
     end record;

   --  OS-agnostic RAM-backed mock MMIO registers (Full_Access_Only + 5 volatile properties)
   Hw_Status_Reg : Status_Register := (others => <>)
   with
     Volatile,
     Full_Access_Only,
     Async_Writers    => True,
     Async_Readers    => False,
     Effective_Reads  => False,
     Effective_Writes => False;

   Hw_Diag_Fifo_Reg : Unsigned_32 := Healthy_Fifo_Magic
   with
     Volatile,
     Full_Access_Only,
     Async_Writers    => True,
     Async_Readers    => False,
     Effective_Reads  => True,
     Effective_Writes => False;

   Hw_Control_Reg : Control_Register := (others => <>)
   with
     Volatile,
     Full_Access_Only,
     Async_Writers    => False,
     Async_Readers    => True,
     Effective_Reads  => False,
     Effective_Writes => True;

   type Hal_Step_Outcome is (Hal_Drive_Armed, Hal_Fail_Safe_Braked, Hal_Unimplemented);

   procedure Service_Actuator_Hal
     (Commanded_Ctrl : out Control_Register;
      Outcome        : out Hal_Step_Outcome;
      Observed_Fault : out Unsigned_8)
   with
     Global  => (Input => Hw_Status_Reg, In_Out => Hw_Diag_Fifo_Reg, Output => Hw_Control_Reg),
     Depends =>
       (Commanded_Ctrl   => (Hw_Status_Reg, Hw_Diag_Fifo_Reg),
        Outcome          => (Hw_Status_Reg, Hw_Diag_Fifo_Reg),
        Observed_Fault   => Hw_Status_Reg,
        Hw_Diag_Fifo_Reg => Hw_Diag_Fifo_Reg,
        Hw_Control_Reg   => (Hw_Status_Reg, Hw_Diag_Fifo_Reg)),
     Always_Terminates,
     Post    =>
       Outcome /= Hal_Unimplemented
       and then (if Outcome = Hal_Drive_Armed
                 then
                   Commanded_Ctrl.Drive_Enable
                   and then not Commanded_Ctrl.Brake_Engage
                   and then Commanded_Ctrl.Heartbeat
                 else not Commanded_Ctrl.Drive_Enable and then Commanded_Ctrl.Brake_Engage);
end Mmio_Register_Hal;
