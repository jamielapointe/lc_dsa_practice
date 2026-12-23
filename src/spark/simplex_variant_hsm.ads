pragma Ada_2022;
with Interfaces; use Interfaces;

--  Module 14: Discriminated Variant-Record Simplex HSM with Gold Contract_Cases
--
--  Models the VLA Simplex safety arbiter state machine using an idiomatic Ada 2022
--  discriminated variant record where Dwell_Remaining exists ONLY in Recovery_Dwell
--  and Latch_Reason /= Fault_None exists ONLY in Fault_Estop.

package Simplex_Variant_Hsm
  with SPARK_Mode => On
is
   Max_Recovery_Ticks : constant := 1_000;
   subtype Dwell_Target_Count is Positive range 1 .. Max_Recovery_Ticks;

   type Simplex_Mode is (Nominal, Fallback, Recovery_Dwell, Fault_Estop);

   type Fault_Reason is
     (Fault_None,
      Fault_Invalid_Envelope,
      Fault_Plant_NaN_Or_Invalid,
      Fault_Clock_Non_Monotonic,
      Fault_Hard_Envelope_Breach);

   type Actuation_Channel is (Channel_Primary_Vla, Channel_Backup_Safe_Pd, Channel_Zero_Brake_Hold);

   type Simplex_Hsm_State (Mode : Simplex_Mode := Nominal) is record
      Last_Plant_Ns : Unsigned_64 := 0;
      Last_Vla_Seq  : Unsigned_64 := 0;
      Last_Vla_Ns   : Unsigned_64 := 0;
      Dwell_Target  : Dwell_Target_Count := 10;
      case Mode is
         when Nominal | Fallback =>
            null;

         when Recovery_Dwell =>
            Dwell_Remaining : Dwell_Target_Count := 10;

         when Fault_Estop =>
            Latch_Reason : Fault_Reason := Fault_Plant_NaN_Or_Invalid;
      end case;
   end record
   with
     Dynamic_Predicate =>
       (if Simplex_Hsm_State.Mode = Fault_Estop then Simplex_Hsm_State.Latch_Reason /= Fault_None)
       and then (if Simplex_Hsm_State.Mode = Recovery_Dwell
                 then Simplex_Hsm_State.Dwell_Remaining <= Simplex_Hsm_State.Dwell_Target);

   function Has_Hard_Trip
     (State : Simplex_Hsm_State; Plant_Ns : Unsigned_64; Hard_Fault : Fault_Reason) return Boolean
   is (Hard_Fault /= Fault_None or else Plant_Ns < State.Last_Plant_Ns);

   function Select_Actuation_Channel (State : Simplex_Hsm_State) return Actuation_Channel
   with
     Global         => null,
     Contract_Cases =>
       (State.Mode = Nominal                                      =>
          Select_Actuation_Channel'Result = Channel_Primary_Vla,
        State.Mode = Fallback or else State.Mode = Recovery_Dwell =>
          Select_Actuation_Channel'Result = Channel_Backup_Safe_Pd,
        State.Mode = Fault_Estop                                  =>
          Select_Actuation_Channel'Result = Channel_Zero_Brake_Hold);

   procedure Reset_Simplex_Hsm
     (State : out Simplex_Hsm_State; Dwell_Target : Dwell_Target_Count := 10)
   with
     Global => null,
     Always_Terminates,
     Pre    => not State'Constrained,
     Post   =>
       State.Mode = Nominal
       and then State.Dwell_Target = Dwell_Target
       and then State.Last_Plant_Ns = 0
       and then State.Last_Vla_Seq = 0
       and then State.Last_Vla_Ns = 0;

   procedure Step_Simplex_Hsm
     (State              : in out Simplex_Hsm_State;
      Plant_Ns           : Unsigned_64;
      Vla_Seq            : Unsigned_64;
      Vla_Ns             : Unsigned_64;
      Hard_Fault         : Fault_Reason;
      Cbf_Vla_Admissible : Boolean)
   with
     Global         => null,
     Always_Terminates,
     Pre            => not State'Constrained,
     Post           => State.Dwell_Target = State'Old.Dwell_Target,
     Contract_Cases =>
       --  1. Absorbing Fault_Estop latch: never transitions out without explicit reset
       (State.Mode = Fault_Estop                                                       =>
          State = State'Old,

        --  2. Any hard plant/envelope fault or non-monotonic clock trips Fault_Estop
        State.Mode /= Fault_Estop and then Has_Hard_Trip (State, Plant_Ns, Hard_Fault) =>
          State.Mode = Fault_Estop
          and then State.Latch_Reason
                   = (if Hard_Fault /= Fault_None then Hard_Fault else Fault_Clock_Non_Monotonic)
          and then State.Last_Plant_Ns = Plant_Ns,

        --  3. Healthy Nominal pass-through while VLA satisfies CBF
        State.Mode = Nominal
        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)
        and then Cbf_Vla_Admissible                                                    =>
          State.Mode = Nominal
          and then State.Last_Plant_Ns = Plant_Ns
          and then State.Last_Vla_Seq = Vla_Seq
          and then State.Last_Vla_Ns = Vla_Ns,

        --  4. Nominal -> Fallback demotion on CBF intervention or stale VLA
        State.Mode = Nominal
        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)
        and then not Cbf_Vla_Admissible                                                =>
          State.Mode = Fallback and then State.Last_Plant_Ns = Plant_Ns,

        --  5. Remain in Fallback while VLA remains inadmissible
        State.Mode = Fallback
        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)
        and then not Cbf_Vla_Admissible                                                =>
          State.Mode = Fallback and then State.Last_Plant_Ns = Plant_Ns,

        --  6. Fallback -> Nominal direct recovery when N_recover (Dwell_Target) = 1
        State.Mode = Fallback
        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)
        and then Cbf_Vla_Admissible
        and then State.Dwell_Target = 1                                                =>
          State.Mode = Nominal
          and then State.Last_Plant_Ns = Plant_Ns
          and then State.Last_Vla_Seq = Vla_Seq
          and then State.Last_Vla_Ns = Vla_Ns,

        --  7. Fallback -> Recovery_Dwell hysteresis entry when Dwell_Target > 1
        State.Mode = Fallback
        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)
        and then Cbf_Vla_Admissible
        and then State.Dwell_Target > 1                                                =>
          State.Mode = Recovery_Dwell
          and then State.Dwell_Remaining = State'Old.Dwell_Target - 1
          and then State.Last_Plant_Ns = Plant_Ns,

        --  8. Mid-dwell chatter reset: Recovery_Dwell -> Fallback on VLA violation
        State.Mode = Recovery_Dwell
        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)
        and then not Cbf_Vla_Admissible                                                =>
          State.Mode = Fallback and then State.Last_Plant_Ns = Plant_Ns,

        --  9. Recovery_Dwell countdown step while Dwell_Remaining > 1
        State.Mode = Recovery_Dwell
        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)
        and then Cbf_Vla_Admissible
        and then State.Dwell_Remaining > 1                                             =>
          State.Mode = Recovery_Dwell
          and then State.Dwell_Remaining = State'Old.Dwell_Remaining - 1
          and then State.Last_Plant_Ns = Plant_Ns,

        --  10. Recovery_Dwell -> Nominal promotion after N_recover consecutive ticks
        State.Mode = Recovery_Dwell
        and then not Has_Hard_Trip (State, Plant_Ns, Hard_Fault)
        and then Cbf_Vla_Admissible
        and then State.Dwell_Remaining = 1                                             =>
          State.Mode = Nominal
          and then State.Last_Plant_Ns = Plant_Ns
          and then State.Last_Vla_Seq = Vla_Seq
          and then State.Last_Vla_Ns = Vla_Ns);
end Simplex_Variant_Hsm;
