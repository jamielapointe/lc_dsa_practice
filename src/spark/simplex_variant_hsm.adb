pragma Ada_2022;

package body Simplex_Variant_Hsm
  with SPARK_Mode => On
is

   function Select_Actuation_Channel (State : Simplex_Hsm_State) return Actuation_Channel is
   begin
      case State.Mode is
         when Nominal                   =>
            return Channel_Primary_Vla;

         when Fallback | Recovery_Dwell =>
            return Channel_Backup_Safe_Pd;

         when Fault_Estop               =>
            return Channel_Zero_Brake_Hold;
      end case;
   end Select_Actuation_Channel;

   procedure Reset_Simplex_Hsm
     (State : out Simplex_Hsm_State; Dwell_Target : Dwell_Target_Count := 10) is
   begin
      State :=
        (Mode          => Nominal,
         Last_Plant_Ns => 0,
         Last_Vla_Seq  => 0,
         Last_Vla_Ns   => 0,
         Dwell_Target  => Dwell_Target);
   end Reset_Simplex_Hsm;

   procedure Step_Simplex_Hsm
     (State              : in out Simplex_Hsm_State;
      Plant_Ns           : Unsigned_64;
      Vla_Seq            : Unsigned_64;
      Vla_Ns             : Unsigned_64;
      Hard_Fault         : Fault_Reason;
      Cbf_Vla_Admissible : Boolean)
   is
      Saved_Target : constant Dwell_Target_Count := State.Dwell_Target;
      subtype Operational_Mode is Simplex_Mode range Nominal .. Recovery_Dwell;
   begin
      if State.Mode = Fault_Estop then
         return;
      end if;

      if Hard_Fault /= Fault_None then
         State :=
           (Mode          => Fault_Estop,
            Last_Plant_Ns => Plant_Ns,
            Last_Vla_Seq  => State.Last_Vla_Seq,
            Last_Vla_Ns   => State.Last_Vla_Ns,
            Dwell_Target  => Saved_Target,
            Latch_Reason  => Hard_Fault);
         return;
      end if;

      if Plant_Ns < State.Last_Plant_Ns then
         State :=
           (Mode          => Fault_Estop,
            Last_Plant_Ns => Plant_Ns,
            Last_Vla_Seq  => State.Last_Vla_Seq,
            Last_Vla_Ns   => State.Last_Vla_Ns,
            Dwell_Target  => Saved_Target,
            Latch_Reason  => Fault_Clock_Non_Monotonic);
         return;
      end if;

      case Operational_Mode'(State.Mode) is
         when Nominal        =>
            if Cbf_Vla_Admissible then
               State :=
                 (Mode          => Nominal,
                  Last_Plant_Ns => Plant_Ns,
                  Last_Vla_Seq  => Vla_Seq,
                  Last_Vla_Ns   => Vla_Ns,
                  Dwell_Target  => Saved_Target);
            else
               State :=
                 (Mode          => Fallback,
                  Last_Plant_Ns => Plant_Ns,
                  Last_Vla_Seq  => State.Last_Vla_Seq,
                  Last_Vla_Ns   => State.Last_Vla_Ns,
                  Dwell_Target  => Saved_Target);
            end if;

         when Fallback       =>
            if not Cbf_Vla_Admissible then
               State :=
                 (Mode          => Fallback,
                  Last_Plant_Ns => Plant_Ns,
                  Last_Vla_Seq  => State.Last_Vla_Seq,
                  Last_Vla_Ns   => State.Last_Vla_Ns,
                  Dwell_Target  => Saved_Target);
            elsif Saved_Target = 1 then
               State :=
                 (Mode          => Nominal,
                  Last_Plant_Ns => Plant_Ns,
                  Last_Vla_Seq  => Vla_Seq,
                  Last_Vla_Ns   => Vla_Ns,
                  Dwell_Target  => Saved_Target);
            else
               State :=
                 (Mode            => Recovery_Dwell,
                  Last_Plant_Ns   => Plant_Ns,
                  Last_Vla_Seq    => Vla_Seq,
                  Last_Vla_Ns     => Vla_Ns,
                  Dwell_Target    => Saved_Target,
                  Dwell_Remaining => Saved_Target - 1);
            end if;

         when Recovery_Dwell =>
            if not Cbf_Vla_Admissible then
               State :=
                 (Mode          => Fallback,
                  Last_Plant_Ns => Plant_Ns,
                  Last_Vla_Seq  => State.Last_Vla_Seq,
                  Last_Vla_Ns   => State.Last_Vla_Ns,
                  Dwell_Target  => Saved_Target);
            elsif State.Dwell_Remaining > 1 then
               State :=
                 (Mode            => Recovery_Dwell,
                  Last_Plant_Ns   => Plant_Ns,
                  Last_Vla_Seq    => Vla_Seq,
                  Last_Vla_Ns     => Vla_Ns,
                  Dwell_Target    => Saved_Target,
                  Dwell_Remaining => State.Dwell_Remaining - 1);
            else
               State :=
                 (Mode          => Nominal,
                  Last_Plant_Ns => Plant_Ns,
                  Last_Vla_Seq  => Vla_Seq,
                  Last_Vla_Ns   => Vla_Ns,
                  Dwell_Target  => Saved_Target);
            end if;
      end case;
   end Step_Simplex_Hsm;

end Simplex_Variant_Hsm;
