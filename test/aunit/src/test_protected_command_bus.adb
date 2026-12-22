pragma Ada_2022;
with AUnit.Assertions;      use AUnit.Assertions;
with Interfaces;            use Interfaces;
with Protected_Command_Bus; use Protected_Command_Bus;

package body Test_Protected_Command_Bus is

   Shared_Bus : Command_Mailbox;

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Publish_Consume'Access, "Tier 1: Publish");
      Register_Routine (T, Test_Tier2_Sequence_Monotonic'Access, "Tier 2: Seq guard");
      Register_Routine (T, Test_Tier3_Estop_Preemption'Access, "Tier 3: E-Stop");
      Register_Routine (T, Test_Tier4_Empty_Mailbox'Access, "Tier 4: Empty read");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("08 Jorvik Protected Command Bus");
   end Name;

   procedure Test_Tier1_Publish_Consume (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      St    : Bus_Status;
      Out_F : Actuator_Frame;
   begin
      Shared_Bus.Reset_For_Standby;
      Shared_Bus.Publish ((Sequence => 1, Torque_Nm => 32.5), St);
      Assert (St = Bus_Ok and then Shared_Bus.Last_Sequence = 1, "Publish Seq=1");
      Shared_Bus.Consume_Latest (Out_F, St);
      Assert (St = Bus_Ok and then Out_F.Torque_Nm = 32.5, "Consume latest 32.5");
   end Test_Tier1_Publish_Consume;

   procedure Test_Tier2_Sequence_Monotonic (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      St    : Bus_Status;
      Out_F : Actuator_Frame;
   begin
      Shared_Bus.Reset_For_Standby;
      Shared_Bus.Publish ((Sequence => 0, Torque_Nm => 10.0), St);
      Assert (St = Bus_Err_Stale_Sequence, "Initial Seq=0 must reject");
      Shared_Bus.Publish ((Sequence => 10, Torque_Nm => 15.0), St);
      Assert (St = Bus_Ok, "Initial Seq=10 must succeed");
      Shared_Bus.Publish ((Sequence => 10, Torque_Nm => 99.0), St);
      Assert (St = Bus_Err_Stale_Sequence, "Duplicate Seq=10 must reject");
      Shared_Bus.Consume_Latest (Out_F, St);
      Assert (Out_F.Torque_Nm = 15.0, "Stale publish must not overwrite");
   end Test_Tier2_Sequence_Monotonic;

   procedure Test_Tier3_Estop_Preemption (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      St    : Bus_Status;
      Out_F : Actuator_Frame;
   begin
      Shared_Bus.Reset_For_Standby;
      Shared_Bus.Publish ((Sequence => 5, Torque_Nm => 40.0), St);
      Shared_Bus.Trip_Emergency_Stop;
      Assert (Shared_Bus.Is_Latched, "Trip_Emergency_Stop must set Is_Latched");
      Shared_Bus.Consume_Latest (Out_F, St);
      Assert (St = Bus_Err_Estop_Latched and then Out_F = Zero_Frame, "Zero on estop");
      Shared_Bus.Publish ((Sequence => 6, Torque_Nm => 10.0), St);
      Assert (St = Bus_Err_Estop_Latched, "Latched bus must reject Publish");
   end Test_Tier3_Estop_Preemption;

   procedure Test_Tier4_Empty_Mailbox (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      St    : Bus_Status;
      Out_F : Actuator_Frame;
   begin
      Shared_Bus.Reset_For_Standby;
      Shared_Bus.Consume_Latest (Out_F, St);
      Assert (St = Bus_Err_Empty and then Out_F = Zero_Frame, "Empty mailbox");
   end Test_Tier4_Empty_Mailbox;

end Test_Protected_Command_Bus;
