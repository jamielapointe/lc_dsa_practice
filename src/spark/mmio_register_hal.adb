pragma Ada_2022;

package body Mmio_Register_Hal
  with SPARK_Mode => On
is

   procedure Service_Actuator_Hal
     (Commanded_Ctrl : out Control_Register;
      Outcome        : out Hal_Step_Outcome;
      Observed_Fault : out Unsigned_8)
   is
      Snap_Status : Status_Register;
      Fifo_Word   : Unsigned_32;
   begin
      Snap_Status := Hw_Status_Reg;
      Fifo_Word := Hw_Diag_Fifo_Reg;
      Observed_Fault := Snap_Status.Fault_Code;

      if Snap_Status.Power_Good
        and then Snap_Status.Watchdog_Ok
        and then not Snap_Status.Over_Temp
        and then not Snap_Status.Over_Curr
        and then Snap_Status.Fault_Code = 0
        and then Fifo_Word = Healthy_Fifo_Magic
      then
         Commanded_Ctrl :=
           (Drive_Enable => True,
            Brake_Engage => False,
            Clear_Fault  => False,
            Heartbeat    => True,
            Reserved     => 0);
         Outcome := Hal_Drive_Armed;
      else
         Commanded_Ctrl :=
           (Drive_Enable => False,
            Brake_Engage => True,
            Clear_Fault  => False,
            Heartbeat    => False,
            Reserved     => 0);
         Outcome := Hal_Fail_Safe_Braked;
      end if;

      Hw_Control_Reg := Commanded_Ctrl;
   end Service_Actuator_Hal;

end Mmio_Register_Hal;
