pragma Ada_2022;

package body Uart0_Mmio
  with SPARK_Mode => On
is

   procedure Uart0_Init (Baud_Divisor : Baud_Divisor_Range) is
   begin
      CR_Reg :=
        (Enable     => False,
         Tx_En      => False,
         Rx_En      => False,
         Reserved_1 => 0,
         Loopback   => False,
         Reserved_2 => 0);

      BAUD_Reg := Baud_Divisor;
      FBRD_Reg := 0;

      LCR_H_Reg :=
        (Brk      => False,
         Pen      => False,
         Eps      => False,
         Stp2     => False,
         Fen      => True,
         Wlen     => 3,
         Sps      => False,
         Reserved => 0);

      --  Keep Rx_En disabled while DR_Reg is modeled strictly Tx-only (Async_Writers => False).
      CR_Reg :=
        (Enable     => True,
         Tx_En      => True,
         Rx_En      => False,
         Reserved_1 => 0,
         Loopback   => False,
         Reserved_2 => 0);
   end Uart0_Init;

   procedure Uart0_Putc (Byte : Unsigned_8; Timed_Out : out Boolean) is
      Current_Status : Uart_Status_Reg;
   begin
      for Spin in 1 .. Max_Tx_Poll_Spins loop
         Current_Status := SR_Reg;

         if not Current_Status.Tx_Full then
            DR_Reg := (Data => Byte, Reserved => 0);
            Timed_Out := False;
            return;
         end if;

         pragma Loop_Invariant (Current_Status.Tx_Full);
      end loop;

      Timed_Out := True;
   end Uart0_Putc;

   procedure Uart0_Puts (Str : String; Timed_Out : out Boolean) is
      Char_Timed_Out : Boolean;
   begin
      Timed_Out := False;
      for Idx in Str'Range loop
         Uart0_Putc (Byte => Character'Pos (Str (Idx)), Timed_Out => Char_Timed_Out);
         if Char_Timed_Out then
            Timed_Out := True;
            return;
         end if;

         pragma Loop_Invariant (not Char_Timed_Out and then not Timed_Out);
      end loop;
   end Uart0_Puts;

end Uart0_Mmio;
