pragma Ada_2022;
with Test_Abi_Safety_Gate;
with Test_Av_Telemetry_Shield;
with Test_Braking_Envelope_Gate;
with Test_Cbf_Float_Hygiene;
with Test_Crc_Frame_Verifier;
with Test_Debug_Pool_Safety;
with Test_Estop_State_Latch;
with Test_Joint_Torque_Limiter;
with Test_Mmio_Register_Hal;
with Test_Protected_Command_Bus;
with Test_Sensor_Ring_Buffer;
with Test_Simplex_Variant_Hsm;
with Test_Tmr_Sensor_Voter;
with Test_Trajectory_Gate;
with Test_Watchdog_Ttc_Gate;

package body Spark_Katas_Suite is

   Pool_Case : aliased Test_Debug_Pool_Safety.Test_Case;
   Mod01     : aliased Test_Av_Telemetry_Shield.Test_Case;
   Mod02     : aliased Test_Estop_State_Latch.Test_Case;
   Mod03     : aliased Test_Joint_Torque_Limiter.Test_Case;
   Mod04     : aliased Test_Watchdog_Ttc_Gate.Test_Case;
   Mod05     : aliased Test_Sensor_Ring_Buffer.Test_Case;
   Mod06     : aliased Test_Tmr_Sensor_Voter.Test_Case;
   Mod07     : aliased Test_Mmio_Register_Hal.Test_Case;
   Mod08     : aliased Test_Protected_Command_Bus.Test_Case;
   Mod09     : aliased Test_Abi_Safety_Gate.Test_Case;
   Mod10     : aliased Test_Crc_Frame_Verifier.Test_Case;
   Mod11     : aliased Test_Trajectory_Gate.Test_Case;
   Mod12     : aliased Test_Braking_Envelope_Gate.Test_Case;
   Mod13     : aliased Test_Cbf_Float_Hygiene.Test_Case;
   Mod14     : aliased Test_Simplex_Variant_Hsm.Test_Case;

   function Suite return AUnit.Test_Suites.Access_Test_Suite is
      Result : constant AUnit.Test_Suites.Access_Test_Suite := AUnit.Test_Suites.New_Suite;
   begin
      Result.Add_Test (Pool_Case'Access);
      Result.Add_Test (Mod01'Access);
      Result.Add_Test (Mod02'Access);
      Result.Add_Test (Mod03'Access);
      Result.Add_Test (Mod04'Access);
      Result.Add_Test (Mod05'Access);
      Result.Add_Test (Mod06'Access);
      Result.Add_Test (Mod07'Access);
      Result.Add_Test (Mod08'Access);
      Result.Add_Test (Mod09'Access);
      Result.Add_Test (Mod10'Access);
      Result.Add_Test (Mod11'Access);
      Result.Add_Test (Mod12'Access);
      Result.Add_Test (Mod13'Access);
      Result.Add_Test (Mod14'Access);
      return Result;
   end Suite;

end Spark_Katas_Suite;
