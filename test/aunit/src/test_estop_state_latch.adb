pragma Ada_2022;
with AUnit.Assertions;  use AUnit.Assertions;
with Estop_State_Latch; use Estop_State_Latch;

package body Test_Estop_State_Latch is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Tier1_Lifecycle'Access, "Tier 1: Lifecycle");
      Register_Routine (T, Test_Tier2_Counter_Saturation'Access, "Tier 2: Saturation");
      Register_Routine (T, Test_Tier3_Monotonic_Latch'Access, "Tier 3: Fault latch");
      Register_Routine (T, Test_Tier4_Authenticated_Reset'Access, "Tier 4: Auth reset");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("02 Flow Contracts & E-Stop Latch");
   end Name;

   procedure Test_Tier1_Lifecycle (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      L  : Latch_Record := (others => <>);
      St : Latch_Status;
   begin
      Apply_Event (L, Ev_Arm_Request, St);
      Assert (St = Latch_Ok and then L.Mode = Mode_Armed, "Standby -> Armed");
      Apply_Event (L, Ev_Activate_Request, St);
      Assert (St = Latch_Ok and then L.Mode = Mode_Active, "Armed -> Active");
      Assert (L.Torque_Perm, "Active mode must enable Torque_Perm");
      Apply_Event (L, Ev_Disarm_Standby, St);
      Assert (St = Latch_Ok and then L.Mode = Mode_Standby and then not L.Torque_Perm, "Disarm");
   end Test_Tier1_Lifecycle;

   procedure Test_Tier2_Counter_Saturation (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      L  : Latch_Record :=
        (Mode => Mode_Active, Fault_Count => Max_Fault_Count, Torque_Perm => True);
      St : Latch_Status;
   begin
      Apply_Event (L, Ev_Fault_Trip, St);
      Assert (St = Latch_Ok, "Fault trip at Max_Fault_Count must succeed");
      Assert (L.Fault_Count = Max_Fault_Count, "Fault_Count must saturate");
      Assert (L.Mode = Mode_Fault_Estop and then not L.Torque_Perm, "Must latch");
   end Test_Tier2_Counter_Saturation;

   procedure Test_Tier3_Monotonic_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      L  : Latch_Record := (Mode => Mode_Active, Fault_Count => 0, Torque_Perm => True);
      St : Latch_Status;
   begin
      Apply_Event (L, Ev_Fault_Trip, St);
      Assert (L.Mode = Mode_Fault_Estop, "Must enter Mode_Fault_Estop");
      Apply_Event (L, Ev_Arm_Request, St);
      Assert (L.Mode = Mode_Fault_Estop, "Latched E-Stop must ignore arming");
      Assert (not L.Torque_Perm, "Latched E-Stop must keep Torque_Perm False");
   end Test_Tier3_Monotonic_Latch;

   procedure Test_Tier4_Authenticated_Reset (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      L  : Latch_Record := (Mode => Mode_Fault_Estop, Fault_Count => 2, Torque_Perm => False);
      St : Latch_Status;
   begin
      Reset_Fault_Latch (L, 16#DEAD_BEEF#, St);
      Assert (St /= Latch_Ok and then L.Mode = Mode_Fault_Estop, "Reject bad key");
      Reset_Fault_Latch (L, Reset_Auth_Magic, St);
      Assert (St = Latch_Ok and then L.Mode = Mode_Standby, "Reset to Standby");
      Assert (L.Fault_Count = 2, "Historical Fault_Count must be preserved");
   end Test_Tier4_Authenticated_Reset;

end Test_Estop_State_Latch;
