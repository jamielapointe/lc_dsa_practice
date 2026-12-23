pragma Ada_2022;
with Interfaces; use Interfaces;
with System;

package Protected_Command_Bus
  with SPARK_Mode => On
is
   subtype Safe_Torque_Nm is Float range -200.0 .. 200.0;

   type Bus_Status is
     (Bus_Ok, Bus_Err_Stale_Sequence, Bus_Err_Estop_Latched, Bus_Err_Empty, Bus_Err_Unimplemented);

   type Actuator_Frame is record
      Sequence  : Unsigned_64 := 0;
      Torque_Nm : Safe_Torque_Nm := 0.0;
   end record;

   Zero_Frame : constant Actuator_Frame := (Sequence => 0, Torque_Nm => 0.0);

   protected type Command_Mailbox
     (Ceiling : System.Priority := System.Priority'Last)
     with Priority => Ceiling
   is
      function Is_Latched return Boolean;
      function Has_Command return Boolean;
      function Last_Sequence return Unsigned_64;

      procedure Publish (Frame : Actuator_Frame; Status : out Bus_Status)
      with Global => null, Always_Terminates, Post => Status /= Bus_Err_Unimplemented;

      procedure Consume_Latest (Frame : out Actuator_Frame; Status : out Bus_Status)
      with Global => null, Always_Terminates, Post => Status /= Bus_Err_Unimplemented;

      procedure Trip_Emergency_Stop
      with Global => null, Always_Terminates, Post => Is_Latched;

      procedure Reset_For_Standby
      with Global => null, Always_Terminates, Post => not Is_Latched and then not Has_Command;
   private
      Latest        : Actuator_Frame := Zero_Frame;
      Valid_Present : Boolean := False;
      Estop_Latched : Boolean := False;
   end Command_Mailbox;
end Protected_Command_Bus;
