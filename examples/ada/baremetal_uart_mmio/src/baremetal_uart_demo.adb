pragma Ada_2022;
with Interfaces;          use Interfaces;
with Simplex_Variant_Hsm; use Simplex_Variant_Hsm;
with Uart0_Mmio;

procedure Baremetal_Uart_Demo with SPARK_Mode => On, No_Return, Program_Exit => True is
   procedure C_Qemu_Exit (Status : Integer_32)
   with
     --  SAFETY: Bare-metal ARM64 semihosting SYS_EXIT routine (qemu_exit.c) exits QEMU cleanly.
     Import        => True,
     Convention    => C,
     External_Name => "qemu_exit",
     No_Return,
     Global        => null,
     Always_Terminates,
     Program_Exit  => True;

   Hsm       : Simplex_Hsm_State;
   Timed_Out : Boolean;
begin
   Uart0_Mmio.Uart0_Init (Baud_Divisor => 115_200);

   Uart0_Mmio.Uart0_Puts
     (Str       => "[SPARK_MMIO] Booting bare-metal ARM64 PL011 safety kata" & ASCII.LF,
      Timed_Out => Timed_Out);
   if Timed_Out then
      C_Qemu_Exit (1);
   end if;

   Reset_Simplex_Hsm (Hsm, Dwell_Target => 2);
   if Hsm.Mode = Nominal and then Select_Actuation_Channel (Hsm) = Channel_Primary_Vla then
      Uart0_Mmio.Uart0_Puts (Str => "SIMPLEX_HSM: NOMINAL OK" & ASCII.LF, Timed_Out => Timed_Out);
      if Timed_Out then
         C_Qemu_Exit (1);
      end if;
   end if;

   Step_Simplex_Hsm (Hsm, 1_000, 1, 900, Fault_None, Cbf_Vla_Admissible => False);
   Step_Simplex_Hsm (Hsm, 2_000, 2, 1_900, Fault_None, Cbf_Vla_Admissible => True);
   Step_Simplex_Hsm (Hsm, 3_000, 3, 2_900, Fault_None, Cbf_Vla_Admissible => True);
   if Hsm.Mode = Nominal then
      Uart0_Mmio.Uart0_Puts
        (Str => "SIMPLEX_HSM: DWELL RECOVERY OK" & ASCII.LF, Timed_Out => Timed_Out);
      if Timed_Out then
         C_Qemu_Exit (1);
      end if;
   end if;

   Step_Simplex_Hsm (Hsm, 4_000, 4, 3_900, Fault_Plant_NaN_Or_Invalid, Cbf_Vla_Admissible => False);
   if Hsm.Mode = Fault_Estop and then Hsm.Latch_Reason = Fault_Plant_NaN_Or_Invalid then
      Uart0_Mmio.Uart0_Puts
        (Str => "SIMPLEX_HSM: FAULT_ESTOP LATCHED" & ASCII.LF, Timed_Out => Timed_Out);
      if Timed_Out then
         C_Qemu_Exit (1);
      end if;
   end if;

   C_Qemu_Exit (0);
end Baremetal_Uart_Demo;
