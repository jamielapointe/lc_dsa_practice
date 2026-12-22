pragma Ada_2022;
with AUnit.Assertions;    use AUnit.Assertions;
with Interfaces;          use Interfaces;
with Simplex_Variant_Hsm; use Simplex_Variant_Hsm;

package body Test_Simplex_Variant_Hsm is

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine
        (T,
         Test_Tier1_Nominal_To_Fallback_And_Dwell_Recovery'Access,
         "Tier 1: Nominal -> Fallback -> N_recover Dwell -> Nominal");
      Register_Routine
        (T, Test_Tier2_Mid_Dwell_Chatter_Reset'Access, "Tier 2: Mid-dwell chatter reset");
      Register_Routine
        (T, Test_Tier3_Single_Tick_Dwell_Target'Access, "Tier 3: N_recover=1 direct recovery");
      Register_Routine
        (T,
         Test_Tier4_Absorbing_Fault_Estop_And_Clock_Rewind'Access,
         "Tier 4: Absorbing Fault_Estop & clock rewind");
   end Register_Tests;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("14 Discriminated Variant-Record Simplex HSM");
   end Name;

   procedure Test_Tier1_Nominal_To_Fallback_And_Dwell_Recovery
     (T : in out AUnit.Test_Cases.Test_Case'Class)
   is
      pragma Unreferenced (T);
      Hsm : Simplex_Hsm_State;
   begin
      Reset_Simplex_Hsm (Hsm, Dwell_Target => 3);
      Assert (Hsm.Mode = Nominal, "Reset starts in Nominal");
      Assert (Select_Actuation_Channel (Hsm) = Channel_Primary_Vla, "Nominal uses VLA");

      --  Tick 1: Healthy VLA pass-through
      Step_Simplex_Hsm (Hsm, 1_000, 1, 900, Fault_None, Cbf_Vla_Admissible => True);
      Assert (Hsm.Mode = Nominal and then Hsm.Last_Vla_Seq = 1, "Stay Nominal");

      --  Tick 2: CBF intervention trips Nominal -> Fallback
      Step_Simplex_Hsm (Hsm, 2_000, 2, 1_900, Fault_None, Cbf_Vla_Admissible => False);
      Assert (Hsm.Mode = Fallback, "CBF violation demotes Nominal -> Fallback");
      Assert (Select_Actuation_Channel (Hsm) = Channel_Backup_Safe_Pd, "Fallback uses backup PD");

      --  Tick 3 (1/3 recovery): Fallback -> Recovery_Dwell (Dwell_Remaining = 2)
      Step_Simplex_Hsm (Hsm, 3_000, 3, 2_900, Fault_None, Cbf_Vla_Admissible => True);
      Assert (Hsm.Mode = Recovery_Dwell and then Hsm.Dwell_Remaining = 2, "Dwell 2 remaining");
      Assert
        (Select_Actuation_Channel (Hsm) = Channel_Backup_Safe_Pd,
         "Recovery_Dwell keeps backup PD active until full hysteresis completes");

      --  Tick 4 (2/3 recovery): Recovery_Dwell (Dwell_Remaining = 1)
      Step_Simplex_Hsm (Hsm, 4_000, 4, 3_900, Fault_None, Cbf_Vla_Admissible => True);
      Assert (Hsm.Mode = Recovery_Dwell and then Hsm.Dwell_Remaining = 1, "Dwell 1 remaining");

      --  Tick 5 (3/3 recovery): Recovery_Dwell -> Nominal
      Step_Simplex_Hsm (Hsm, 5_000, 5, 4_900, Fault_None, Cbf_Vla_Admissible => True);
      Assert (Hsm.Mode = Nominal and then Hsm.Last_Vla_Seq = 5, "Promoted back to Nominal");
   end Test_Tier1_Nominal_To_Fallback_And_Dwell_Recovery;

   procedure Test_Tier2_Mid_Dwell_Chatter_Reset (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Hsm : Simplex_Hsm_State;
   begin
      Reset_Simplex_Hsm (Hsm, Dwell_Target => 4);
      Step_Simplex_Hsm (Hsm, 1_000, 1, 900, Fault_None, Cbf_Vla_Admissible => False);
      Assert (Hsm.Mode = Fallback, "Enter Fallback");

      Step_Simplex_Hsm (Hsm, 2_000, 2, 1_900, Fault_None, Cbf_Vla_Admissible => True);
      Assert (Hsm.Mode = Recovery_Dwell and then Hsm.Dwell_Remaining = 3, "Dwell 3");

      Step_Simplex_Hsm (Hsm, 3_000, 3, 2_900, Fault_None, Cbf_Vla_Admissible => True);
      Assert (Hsm.Mode = Recovery_Dwell and then Hsm.Dwell_Remaining = 2, "Dwell 2");

      --  Chatter violation mid-dwell must drop back to Fallback and wipe dwell progress!
      Step_Simplex_Hsm (Hsm, 4_000, 4, 3_900, Fault_None, Cbf_Vla_Admissible => False);
      Assert (Hsm.Mode = Fallback, "Mid-dwell violation resets to Fallback");

      --  Re-entering dwell must start fresh at Dwell_Target - 1 = 3!
      Step_Simplex_Hsm (Hsm, 5_000, 5, 4_900, Fault_None, Cbf_Vla_Admissible => True);
      Assert (Hsm.Mode = Recovery_Dwell and then Hsm.Dwell_Remaining = 3, "Fresh 3 remaining");
   end Test_Tier2_Mid_Dwell_Chatter_Reset;

   procedure Test_Tier3_Single_Tick_Dwell_Target (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Hsm : Simplex_Hsm_State;
   begin
      Reset_Simplex_Hsm (Hsm, Dwell_Target => 1);
      Step_Simplex_Hsm (Hsm, 1_000, 1, 900, Fault_None, Cbf_Vla_Admissible => False);
      Assert (Hsm.Mode = Fallback, "Fallback");
      Step_Simplex_Hsm (Hsm, 2_000, 2, 1_900, Fault_None, Cbf_Vla_Admissible => True);
      Assert (Hsm.Mode = Nominal, "N_recover=1 transitions Fallback -> Nominal in 1 tick");
   end Test_Tier3_Single_Tick_Dwell_Target;

   procedure Test_Tier4_Absorbing_Fault_Estop_And_Clock_Rewind
     (T : in out AUnit.Test_Cases.Test_Case'Class)
   is
      pragma Unreferenced (T);
      Hsm : Simplex_Hsm_State;
   begin
      Reset_Simplex_Hsm (Hsm, Dwell_Target => 5);
      Step_Simplex_Hsm (Hsm, 10_000, 1, 9_000, Fault_None, Cbf_Vla_Admissible => True);

      --  Non-monotonic plant timestamp trips Fault_Clock_Non_Monotonic
      Step_Simplex_Hsm (Hsm, 9_999, 2, 9_500, Fault_None, Cbf_Vla_Admissible => True);
      Assert
        (Hsm.Mode = Fault_Estop and then Hsm.Latch_Reason = Fault_Clock_Non_Monotonic,
         "Clock rewind trips Fault_Estop");
      Assert
        (Select_Actuation_Channel (Hsm) = Channel_Zero_Brake_Hold,
         "Fault_Estop engages zero-torque brake hold");

      --  Absorbing invariant: subsequent healthy or faulty ticks cannot alter State
      Step_Simplex_Hsm (Hsm, 20_000, 3, 19_000, Fault_None, Cbf_Vla_Admissible => True);
      Assert
        (Hsm.Mode = Fault_Estop and then Hsm.Latch_Reason = Fault_Clock_Non_Monotonic,
         "Fault_Estop is strictly absorbing");
      Step_Simplex_Hsm
        (Hsm, 30_000, 4, 29_000, Fault_Hard_Envelope_Breach, Cbf_Vla_Admissible => False);
      Assert
        (Hsm.Mode = Fault_Estop and then Hsm.Latch_Reason = Fault_Clock_Non_Monotonic,
         "Original Latch_Reason is preserved monotonically");
   end Test_Tier4_Absorbing_Fault_Estop_And_Clock_Rewind;

end Test_Simplex_Variant_Hsm;
