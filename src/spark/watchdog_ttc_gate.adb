pragma Ada_2022;

package body Watchdog_Ttc_Gate
  with SPARK_Mode => On
is

   procedure Evaluate_Ttc
     (Sample_Ns    : Unsigned_64;
      Now_Ns       : Unsigned_64;
      Gap_Mm       : Distance_Mm;
      Closing_Rate : Closing_Mm_Per_S;
      Action       : out Brake_Action;
      Brake_Pct    : out Brake_Percent) is
   begin
      if not Is_Radar_Fresh (Sample_Ns, Now_Ns) then
         Action := Action_Watchdog_Fault;
         Brake_Pct := 100;
      elsif Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Emergency_Ttc_Ms) then
         Action := Action_Emergency_Brake;
         Brake_Pct := 100;
      elsif Ttc_At_Most_Ms (Gap_Mm, Closing_Rate, Caution_Ttc_Ms) then
         Action := Action_Caution_Brake;
         Brake_Pct := 50;
      else
         Action := Action_Cruise;
         Brake_Pct := 0;
      end if;
   end Evaluate_Ttc;

end Watchdog_Ttc_Gate;
