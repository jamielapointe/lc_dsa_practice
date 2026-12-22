pragma Ada_2022;

package body Estop_State_Latch
  with SPARK_Mode => On
is

   procedure Apply_Event
     (Latch : in out Latch_Record; Event : Supervisor_Event; Status : out Latch_Status) is
   begin
      if Latch.Mode = Mode_Fault_Estop then
         Latch := (@ with delta Torque_Perm => False);
         Status :=
           (if Event = Ev_Fault_Trip
            then Latch_Err_Invalid_Transition
            else Latch_Err_Invalid_Transition);
         return;
      end if;

      case Event is
         when Ev_Fault_Trip       =>
            Latch :=
              (@
               with delta
                 Mode        => Mode_Fault_Estop,
                 Fault_Count =>
                   (if Latch.Fault_Count < Max_Fault_Count
                    then Latch.Fault_Count + 1
                    else Max_Fault_Count),
                 Torque_Perm => False);
            Status := Latch_Ok;

         when Ev_Arm_Request      =>
            if Latch.Mode = Mode_Standby then
               Latch := (@ with delta Mode => Mode_Armed, Torque_Perm => False);
               Status := Latch_Ok;
            else
               Latch := (@ with delta Torque_Perm => Latch.Mode = Mode_Active);
               Status := Latch_Err_Invalid_Transition;
            end if;

         when Ev_Activate_Request =>
            if Latch.Mode = Mode_Armed then
               Latch := (@ with delta Mode => Mode_Active, Torque_Perm => True);
               Status := Latch_Ok;
            else
               Latch := (@ with delta Torque_Perm => Latch.Mode = Mode_Active);
               Status := Latch_Err_Invalid_Transition;
            end if;

         when Ev_Disarm_Standby   =>
            if Latch.Mode in Mode_Armed | Mode_Active then
               Latch := (@ with delta Mode => Mode_Standby, Torque_Perm => False);
               Status := Latch_Ok;
            else
               Latch := (@ with delta Torque_Perm => False);
               Status := Latch_Err_Invalid_Transition;
            end if;
      end case;
   end Apply_Event;

   procedure Reset_Fault_Latch
     (Latch : in out Latch_Record; Auth_Key : Unsigned_32; Status : out Latch_Status) is
   begin
      if Latch.Mode /= Mode_Fault_Estop then
         Status :=
           (if Auth_Key = Reset_Auth_Magic
            then Latch_Err_Invalid_Transition
            else Latch_Err_Bad_Reset_Key);
         return;
      end if;

      if Auth_Key /= Reset_Auth_Magic then
         Status := Latch_Err_Bad_Reset_Key;
         return;
      end if;

      Latch := (@ with delta Mode => Mode_Standby, Torque_Perm => False);
      Status := Latch_Ok;
   end Reset_Fault_Latch;

   procedure Step_Global_Supervisor (Event : Supervisor_Event; Status : out Latch_Status) is
   begin
      Apply_Event (Global_Latch, Event, Status);
   end Step_Global_Supervisor;

end Estop_State_Latch;
