pragma Ada_2022;
with SPARK.Lemmas.Integer_Arithmetic;

package body Tmr_Sensor_Voter
  with SPARK_Mode => On
is

   procedure Vote_Triad
     (Ch_A      : Yaw_Rate_Mdeg_S;
      Ch_B      : Yaw_Rate_Mdeg_S;
      Ch_C      : Yaw_Rate_Mdeg_S;
      Tolerance : Spread_Limit;
      Result    : out Vote_Result)
   is
      Ab_Ok : constant Boolean := Within_Tolerance (Ch_A, Ch_B, Tolerance);
      Bc_Ok : constant Boolean := Within_Tolerance (Ch_B, Ch_C, Tolerance);
      Ac_Ok : constant Boolean := Within_Tolerance (Ch_A, Ch_C, Tolerance);
   begin
      if Ab_Ok and then Bc_Ok and then Ac_Ok then
         Result := (Voted_Rate => (Ch_A + Ch_B + Ch_C) / 3, Health => Voter_Healthy_3oo3);
      elsif Ab_Ok then
         Result := (Voted_Rate => (Ch_A + Ch_B) / 2, Health => Voter_Degraded_Ab);
      elsif Ac_Ok then
         Result := (Voted_Rate => (Ch_A + Ch_C) / 2, Health => Voter_Degraded_Ac);
      elsif Bc_Ok then
         Result := (Voted_Rate => (Ch_B + Ch_C) / 2, Health => Voter_Degraded_Bc);
      else
         Result := (Voted_Rate => 0, Health => Voter_Fault_Disagree);
      end if;
   end Vote_Triad;

   procedure Scale_Monotonic_Pair
     (Low_Rate    : Yaw_Rate_Mdeg_S;
      High_Rate   : Yaw_Rate_Mdeg_S;
      Divisor     : Gain_Divisor;
      Scaled_Low  : out Yaw_Rate_Mdeg_S;
      Scaled_High : out Yaw_Rate_Mdeg_S;
      Valid       : out Boolean) is
   begin
      SPARK.Lemmas.Integer_Arithmetic.Lemma_Div_Is_Monotonic (Low_Rate, High_Rate, Divisor);
      Scaled_Low := Low_Rate / Divisor;
      Scaled_High := High_Rate / Divisor;
      Valid := True;
   end Scale_Monotonic_Pair;

end Tmr_Sensor_Voter;
