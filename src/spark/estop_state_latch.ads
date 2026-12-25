pragma Ada_2022;
with Interfaces; use Interfaces;

package Estop_State_Latch
  with SPARK_Mode => On, Abstract_State => null, Initializes => Global_Latch
is
   Reset_Auth_Magic : constant Unsigned_32 := 16#5AFE_C1EA#;
   Max_Fault_Count  : constant := 1_000_000;

   subtype Fault_Counter is Natural range 0 .. Max_Fault_Count;

   type Drive_Mode is (Mode_Standby, Mode_Armed, Mode_Active, Mode_Fault_Estop);

   type Supervisor_Event is (Ev_Arm_Request, Ev_Activate_Request, Ev_Disarm_Standby, Ev_Fault_Trip);

   type Latch_Status is
     (Latch_Ok, Latch_Err_Invalid_Transition, Latch_Err_Bad_Reset_Key, Latch_Err_Unimplemented);

   type Latch_Record is record
      Mode        : Drive_Mode := Mode_Standby;
      Fault_Count : Fault_Counter := 0;
      Torque_Perm : Boolean := False;
   end record;

   Global_Latch : Latch_Record := (others => <>);

   procedure Apply_Event
     (Latch : in out Latch_Record; Event : Supervisor_Event; Status : out Latch_Status)
   with
     Global  => null,
     Depends => (Latch => (Latch, Event), Status => (Latch, Event)),
     Always_Terminates,
     Post    =>
       Status /= Latch_Err_Unimplemented
       and then (Latch.Torque_Perm = (Latch.Mode = Mode_Active))
       and then (if Latch'Old.Mode = Mode_Fault_Estop
                 then
                   Latch.Mode = Mode_Fault_Estop
                   and then not Latch.Torque_Perm
                   and then Status = Latch_Err_Invalid_Transition
                 elsif Event = Ev_Fault_Trip
                 then
                   Latch
                   = (Latch'Old
                      with delta
                        Mode        => Mode_Fault_Estop,
                        Fault_Count =>
                          (if Latch'Old.Fault_Count < Max_Fault_Count
                           then Latch'Old.Fault_Count + 1
                           else Max_Fault_Count),
                        Torque_Perm => False)
                   and then Status = Latch_Ok);

   procedure Reset_Fault_Latch
     (Latch : in out Latch_Record; Auth_Key : Unsigned_32; Status : out Latch_Status)
   with
     Global  => null,
     Depends => (Latch => (Latch, Auth_Key), Status => (Latch, Auth_Key)),
     Always_Terminates,
     Post    =>
       Status /= Latch_Err_Unimplemented
       and then (if Auth_Key = Reset_Auth_Magic and then Latch'Old.Mode = Mode_Fault_Estop
                 then
                   Latch = (Latch'Old with delta Mode => Mode_Standby, Torque_Perm => False)
                   and then Status = Latch_Ok
                 else Latch = Latch'Old and then Status /= Latch_Ok);

   procedure Step_Global_Supervisor (Event : Supervisor_Event; Status : out Latch_Status)
   with
     Global  => (In_Out => Global_Latch),
     Depends => (Global_Latch => (Global_Latch, Event), Status => (Global_Latch, Event)),
     Always_Terminates,
     Post    =>
       Status /= Latch_Err_Unimplemented
       and then (Global_Latch.Torque_Perm = (Global_Latch.Mode = Mode_Active))
       and then (if Global_Latch'Old.Mode = Mode_Fault_Estop
                 then
                   Global_Latch.Mode = Mode_Fault_Estop
                   and then not Global_Latch.Torque_Perm
                   and then Status = Latch_Err_Invalid_Transition
                 elsif Event = Ev_Fault_Trip
                 then
                   Global_Latch
                   = (Global_Latch'Old
                      with delta
                        Mode        => Mode_Fault_Estop,
                        Fault_Count =>
                          (if Global_Latch'Old.Fault_Count < Max_Fault_Count
                           then Global_Latch'Old.Fault_Count + 1
                           else Max_Fault_Count),
                        Torque_Perm => False)
                   and then Status = Latch_Ok);
end Estop_State_Latch;
