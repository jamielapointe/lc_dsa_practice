pragma Ada_2022;

package body Protected_Command_Bus
  with SPARK_Mode => On
is

   protected body Command_Mailbox is

      function Is_Latched return Boolean
      is (Estop_Latched);

      function Has_Command return Boolean
      is (Valid_Present);

      function Last_Sequence return Unsigned_64
      is (Latest.Sequence);

      procedure Publish (Frame : Actuator_Frame; Status : out Bus_Status) is
      begin
         if Estop_Latched then
            Status := Bus_Err_Estop_Latched;
         elsif (not Valid_Present and then Frame.Sequence = 0)
           or else (Valid_Present and then Frame.Sequence <= Latest.Sequence)
         then
            Status := Bus_Err_Stale_Sequence;
         else
            Latest := Frame;
            Valid_Present := True;
            Status := Bus_Ok;
         end if;
      end Publish;

      procedure Consume_Latest (Frame : out Actuator_Frame; Status : out Bus_Status) is
      begin
         if Estop_Latched then
            Frame := Zero_Frame;
            Status := Bus_Err_Estop_Latched;
         elsif not Valid_Present then
            Frame := Zero_Frame;
            Status := Bus_Err_Empty;
         else
            Frame := Latest;
            Status := Bus_Ok;
         end if;
      end Consume_Latest;

      procedure Trip_Emergency_Stop is
      begin
         Latest := Zero_Frame;
         Valid_Present := False;
         Estop_Latched := True;
      end Trip_Emergency_Stop;

      procedure Reset_For_Standby is
      begin
         Latest := Zero_Frame;
         Valid_Present := False;
         Estop_Latched := False;
      end Reset_For_Standby;

   end Command_Mailbox;

end Protected_Command_Bus;
