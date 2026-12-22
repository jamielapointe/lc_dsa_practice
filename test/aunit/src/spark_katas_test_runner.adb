pragma Ada_2022;
with Ada.Command_Line;
with AUnit;
with AUnit.Reporter.Text;
with AUnit.Run;
with Spark_Katas_Suite;

procedure Spark_Katas_Test_Runner is
   use type AUnit.Status;
   function Run is new AUnit.Run.Test_Runner_With_Status (Spark_Katas_Suite.Suite);
   Reporter : AUnit.Reporter.Text.Text_Reporter;
   Outcome  : AUnit.Status;
begin
   Outcome := Run (Reporter);
   if Outcome /= AUnit.Success then
      Ada.Command_Line.Set_Exit_Status (Ada.Command_Line.Failure);
   end if;
end Spark_Katas_Test_Runner;
