pragma Ada_2022;
with Interfaces; use Interfaces;
with Pl011_Registers;

--  Memory-Mapped I/O (MMIO) Hardware Registers in SPARK Ada 2022
--
--  Demonstrates how safety-critical SPARK Ada 2022 accesses ARM64 PL011 UART0
--  registers using Ada 2022 Full_Access_Only and SPARK's 5 volatile properties
--  without raw pointer casts, untyped bitmasks, or unbounded spin loops.

package Uart0_Mmio
  with SPARK_Mode => On, Always_Terminates
is
   subtype Uart_Data_Reg is Pl011_Registers.Uart_Data_Reg;
   subtype Uart_Status_Reg is Pl011_Registers.Uart_Status_Reg;
   subtype Uart_Ctrl_Reg is Pl011_Registers.Uart_Ctrl_Reg;
   subtype Uart_Line_Ctrl_Reg is Pl011_Registers.Uart_Line_Ctrl_Reg;

   DR_Reg    : Uart_Data_Reg renames Pl011_Registers.DR_Reg;
   SR_Reg    : Uart_Status_Reg renames Pl011_Registers.SR_Reg;
   FR_Reg    : Uart_Status_Reg renames Pl011_Registers.FR_Reg;
   CR_Reg    : Uart_Ctrl_Reg renames Pl011_Registers.CR_Reg;
   BAUD_Reg  : Unsigned_32 renames Pl011_Registers.BAUD_Reg;
   FBRD_Reg  : Unsigned_32 renames Pl011_Registers.FBRD_Reg;
   LCR_H_Reg : Uart_Line_Ctrl_Reg renames Pl011_Registers.LCR_H_Reg;

   --  PL011 UARTIBRD is a 16-bit hardware divisor (1 .. 65_535); 13 = 115_200 baud @ 24 MHz.
   subtype Baud_Divisor_Range is Unsigned_32 range 1 .. 65_535;

   procedure Uart0_Init (Baud_Divisor : Baud_Divisor_Range)
   with
     Global  => (Output => (CR_Reg, BAUD_Reg, FBRD_Reg, LCR_H_Reg)),
     Depends => ((CR_Reg, FBRD_Reg, LCR_H_Reg) => null, BAUD_Reg => Baud_Divisor),
     Always_Terminates;

   Max_Tx_Poll_Spins : constant Positive := 10_000;

   procedure Uart0_Putc (Byte : Unsigned_8; Timed_Out : out Boolean)
   with
     Global  => (Input => SR_Reg, In_Out => DR_Reg),
     Depends => (Timed_Out => SR_Reg, DR_Reg => (DR_Reg, SR_Reg, Byte)),
     Always_Terminates;

   procedure Uart0_Puts (Str : String; Timed_Out : out Boolean)
   with
     Global  => (Input => SR_Reg, In_Out => DR_Reg),
     Depends => (Timed_Out => (SR_Reg, Str), DR_Reg => (DR_Reg, SR_Reg, Str)),
     Always_Terminates;

end Uart0_Mmio;
