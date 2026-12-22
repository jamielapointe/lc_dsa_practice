pragma Ada_2022;

package body Joint_Torque_Limiter
  with SPARK_Mode => On
is

   procedure Clamp_Torques
     (Requested : Torque_Array;
      Limits    : Limit_Array;
      Clamped   : out Torque_Array;
      Saturated : out Sat_Count;
      Ready     : out Boolean) is
   begin
      Clamped := [others => 0.0];
      Saturated := 0;

      for J in Joint_Index loop
         if Requested (J) > Limits (J) then
            Clamped (J) := Limits (J);
            Saturated := @ + 1;
         elsif Requested (J) < -Limits (J) then
            Clamped (J) := -Limits (J);
            Saturated := @ + 1;
         else
            Clamped (J) := Requested (J);
         end if;

         pragma
           Loop_Invariant
             (Saturated <= Natural (J - Joint_Index'First) + 1
                and then (for all K in Joint_Index'First .. J =>
                            Clamped (K) in -Limits (K) .. Limits (K)
                            and then (if Requested (K) > Limits (K)
                                      then Clamped (K) = Limits (K)
                                      elsif Requested (K) < -Limits (K)
                                      then Clamped (K) = -Limits (K)
                                      else Clamped (K) = Requested (K))));
      end loop;

      Ready := True;
   end Clamp_Torques;

   procedure Attenuate_Power_Budget
     (Initial_Mw : Natural; Cap_Mw : Positive; Final_Mw : out Natural; Steps_Used : out Natural) is
   begin
      Final_Mw := Initial_Mw;
      Steps_Used := 0;

      while Final_Mw > Cap_Mw loop
         pragma
           Loop_Invariant
             (Final_Mw > Cap_Mw
                and then Final_Mw <= Initial_Mw
                and then Steps_Used <= Initial_Mw - Final_Mw);
         pragma Loop_Variant (Decreases => Final_Mw);

         Final_Mw := @ / 2;
         Steps_Used := @ + 1;
      end loop;
   end Attenuate_Power_Budget;

end Joint_Torque_Limiter;
