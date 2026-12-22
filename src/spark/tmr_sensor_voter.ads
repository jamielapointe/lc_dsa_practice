pragma Ada_2022;

package Tmr_Sensor_Voter
  with SPARK_Mode => On
is
   Max_Yaw_Mdeg_S : constant := 300_000;
   subtype Yaw_Rate_Mdeg_S is Integer range -Max_Yaw_Mdeg_S .. Max_Yaw_Mdeg_S;
   subtype Spread_Limit is Positive range 1 .. 50_000;
   subtype Gain_Divisor is Positive range 1 .. 1_000;

   type Voter_Health is
     (Voter_Healthy_3oo3,
      Voter_Degraded_Ab,
      Voter_Degraded_Ac,
      Voter_Degraded_Bc,
      Voter_Fault_Disagree,
      Voter_Unimplemented);

   type Vote_Result is record
      Voted_Rate : Yaw_Rate_Mdeg_S := 0;
      Health     : Voter_Health := Voter_Fault_Disagree;
   end record;

   function Within_Tolerance
     (X : Yaw_Rate_Mdeg_S; Y : Yaw_Rate_Mdeg_S; Tolerance : Spread_Limit) return Boolean
   is (abs (X - Y) <= Tolerance);

   procedure Vote_Triad
     (Ch_A      : Yaw_Rate_Mdeg_S;
      Ch_B      : Yaw_Rate_Mdeg_S;
      Ch_C      : Yaw_Rate_Mdeg_S;
      Tolerance : Spread_Limit;
      Result    : out Vote_Result)
   with
     Global => null,
     Always_Terminates,
     Post   =>
       Result.Health /= Voter_Unimplemented
       and then (if Within_Tolerance (Ch_A, Ch_B, Tolerance)
                   and then Within_Tolerance (Ch_B, Ch_C, Tolerance)
                   and then Within_Tolerance (Ch_A, Ch_C, Tolerance)
                 then
                   Result.Health = Voter_Healthy_3oo3
                   and then Result.Voted_Rate = (Ch_A + Ch_B + Ch_C) / 3
                 elsif Within_Tolerance (Ch_A, Ch_B, Tolerance)
                 then
                   Result.Health = Voter_Degraded_Ab and then Result.Voted_Rate = (Ch_A + Ch_B) / 2
                 elsif Within_Tolerance (Ch_A, Ch_C, Tolerance)
                 then
                   Result.Health = Voter_Degraded_Ac and then Result.Voted_Rate = (Ch_A + Ch_C) / 2
                 elsif Within_Tolerance (Ch_B, Ch_C, Tolerance)
                 then
                   Result.Health = Voter_Degraded_Bc and then Result.Voted_Rate = (Ch_B + Ch_C) / 2
                 else Result.Health = Voter_Fault_Disagree and then Result.Voted_Rate = 0);

   procedure Scale_Monotonic_Pair
     (Low_Rate    : Yaw_Rate_Mdeg_S;
      High_Rate   : Yaw_Rate_Mdeg_S;
      Divisor     : Gain_Divisor;
      Scaled_Low  : out Yaw_Rate_Mdeg_S;
      Scaled_High : out Yaw_Rate_Mdeg_S;
      Valid       : out Boolean)
   with
     Global => null,
     Always_Terminates,
     Pre    => Low_Rate <= High_Rate,
     Post   =>
       Valid
       and then Scaled_Low = Low_Rate / Divisor
       and then Scaled_High = High_Rate / Divisor
       and then Scaled_Low <= Scaled_High;
end Tmr_Sensor_Voter;
