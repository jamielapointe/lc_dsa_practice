pragma Ada_2022;

package Joint_Torque_Limiter
  with SPARK_Mode => On
is
   Dof_Count     : constant := 6;
   Max_Torque_Nm : constant := 500.0;

   type Joint_Index is range 0 .. Dof_Count - 1;
   subtype Torque_Nm is Float range -Max_Torque_Nm .. Max_Torque_Nm;
   subtype Limit_Nm is Float range 0.0 .. Max_Torque_Nm;
   subtype Sat_Count is Natural range 0 .. Dof_Count;

   type Torque_Array is array (Joint_Index) of Torque_Nm;
   type Limit_Array is array (Joint_Index) of Limit_Nm;

   procedure Clamp_Torques
     (Requested : Torque_Array;
      Limits    : Limit_Array;
      Clamped   : out Torque_Array;
      Saturated : out Sat_Count;
      Ready     : out Boolean)
   with
     Global => null,
     Always_Terminates,
     Post   =>
       Ready
       and then (for all J in Joint_Index =>
                   Clamped (J) in -Limits (J) .. Limits (J)
                   and then (if Requested (J) > Limits (J)
                             then Clamped (J) = Limits (J)
                             elsif Requested (J) < -Limits (J)
                             then Clamped (J) = -Limits (J)
                             else Clamped (J) = Requested (J)));

   procedure Attenuate_Power_Budget
     (Initial_Mw : Natural; Cap_Mw : Positive; Final_Mw : out Natural; Steps_Used : out Natural)
   with
     Global => null,
     Always_Terminates,
     Pre    => Initial_Mw <= 1_000_000,
     Post   => Final_Mw <= Cap_Mw and then Final_Mw <= Initial_Mw;
end Joint_Torque_Limiter;
