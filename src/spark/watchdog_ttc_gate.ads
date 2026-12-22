pragma Ada_2022;
with Interfaces; use Interfaces;

package Watchdog_Ttc_Gate
  with SPARK_Mode => On
is
   Max_Radar_Age_Ns : constant Unsigned_64 := 50_000_000; --  50 ms
   Emergency_Ttc_Ms : constant := 1_200;
   Caution_Ttc_Ms   : constant := 2_500;

   subtype Distance_Mm is Natural range 0 .. 250_000;
   subtype Closing_Mm_Per_S is Natural range 0 .. 80_000;
   subtype Brake_Percent is Natural range 0 .. 100;

   type Brake_Action is
     (Action_Cruise,
      Action_Caution_Brake,
      Action_Emergency_Brake,
      Action_Watchdog_Fault,
      Action_Unimplemented);

   function Is_Radar_Fresh (Sample_Ns : Unsigned_64; Now_Ns : Unsigned_64) return Boolean
   is (Now_Ns >= Sample_Ns and then Now_Ns - Sample_Ns <= Max_Radar_Age_Ns);

   function Ttc_At_Most_Ms
     (Gap_Mm : Distance_Mm; Closing_Rate : Closing_Mm_Per_S; Threshold_Ms : Positive) return Boolean
   is (declare
         Scaled_Gap : constant Unsigned_64 := Unsigned_64 (Gap_Mm) * 1_000;
         Limit_Prod : constant Unsigned_64 :=
           Unsigned_64 (Closing_Rate) * Unsigned_64 (Threshold_Ms);
       begin
         Closing_Rate > 0 and then Scaled_Gap <= Limit_Prod)
   with Pre => Threshold_Ms <= 10_000;

   procedure Evaluate_Ttc
     (Sample_Ns    : Unsigned_64;
      Now_Ns       : Unsigned_64;
      Gap_Mm       : Distance_Mm;
      Closing_Rate : Closing_Mm_Per_S;
      Action       : out Brake_Action;
      Brake_Pct    : out Brake_Percent)
   with
     Global         => null,
     Always_Terminates,
     Contract_Cases =>
       (not Is_Radar_Fresh (Sample_Ns, Now_Ns)                             =>
          Action = Action_Watchdog_Fault and then Brake_Pct = 100,
        Is_Radar_Fresh (Sample_Ns, Now_Ns)
        and then Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Emergency_Ttc_Ms)   =>
          Action = Action_Emergency_Brake and then Brake_Pct = 100,
        Is_Radar_Fresh (Sample_Ns, Now_Ns)
        and then not Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Emergency_Ttc_Ms)
        and then Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Caution_Ttc_Ms)     =>
          Action = Action_Caution_Brake and then Brake_Pct = 50,
        Is_Radar_Fresh (Sample_Ns, Now_Ns)
        and then not Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Caution_Ttc_Ms) =>
          Action = Action_Cruise and then Brake_Pct = 0);
end Watchdog_Ttc_Gate;
