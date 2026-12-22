pragma Ada_2022;

package body Cbf_Float_Hygiene
  with SPARK_Mode => On
is

   procedure Lemma_Velocity_Square_Bounded (V : Velocity_64) is
      Sq : constant IEEE_Float_64 := V * V;
      pragma Assert (Sq >= 0.0);
      pragma Assert (Sq <= Max_Speed_Mps * Max_Speed_Mps);
   begin
      null;
   end Lemma_Velocity_Square_Bounded;

   procedure Lemma_Slack_Prevents_Zero_Absorption
     (Raw_Margin : IEEE_Float_64; Slack : Rounding_Slack_64)
   is
      Shifted : constant IEEE_Float_64 := Raw_Margin - Slack;
      pragma Assert (Shifted in Barrier_Margin_64);
      pragma Assert (if Shifted >= 0.0 then Raw_Margin > 0.0);
   begin
      null;
   end Lemma_Slack_Prevents_Zero_Absorption;

   procedure Lemma_Affine_Margin_Bounded
     (Alpha : Class_K_Alpha_64;
      H_Now : Cbf_State_64;
      Lf_H  : Cbf_State_64;
      Lg_H  : Cbf_Gain_64;
      U_Cmd : Torque_64)
   is
      Decay_Term : constant IEEE_Float_64 := Alpha * H_Now;
      Drift_Sum  : constant IEEE_Float_64 := Decay_Term + Lf_H;
      Ctrl_Term  : constant IEEE_Float_64 := Lg_H * U_Cmd;
      pragma Assert (Decay_Term in -1_000.0 .. 1_000.0);
      pragma Assert (Drift_Sum in -2_000.0 .. 2_000.0);
      pragma Assert (Ctrl_Term in -50_000.0 .. 50_000.0);
      pragma Assert (Drift_Sum + Ctrl_Term in -52_000.0 .. 52_000.0);
   begin
      null;
   end Lemma_Affine_Margin_Bounded;

   procedure Evaluate_Stopping_Distance_Cbf
     (Gap_M      : Signed_Distance_64;
      Speed_Mps  : Velocity_64;
      Max_Decel  : Braking_Decel_64;
      Slack      : Rounding_Slack_64;
      Margin_Out : out Barrier_Margin_64;
      Is_Safe    : out Boolean)
   is
      Brake_Energy : constant IEEE_Float_64 := 2.0 * Max_Decel * Gap_M;
      Kin_Energy   : constant IEEE_Float_64 := Speed_Mps * Speed_Mps;
      Raw_Margin   : IEEE_Float_64;
   begin
      Lemma_Velocity_Square_Bounded (Speed_Mps);
      pragma Assert (Brake_Energy in -1.0E6 .. 1.0E6);
      Raw_Margin := Brake_Energy - Kin_Energy;
      Lemma_Slack_Prevents_Zero_Absorption (Raw_Margin, Slack);
      Margin_Out := Raw_Margin - Slack;
      Is_Safe := Margin_Out >= 0.0;
   end Evaluate_Stopping_Distance_Cbf;

   procedure Evaluate_Affine_Cbf_Gate
     (Raw_Sample : Raw_Affine_Cbf_Input; Decision : out Cbf_Gate_Decision)
   is
      H_Now          : Cbf_State_64;
      Alpha          : Class_K_Alpha_64;
      Lf_H           : Cbf_State_64;
      Lg_H           : Cbf_Gain_64;
      U_Nominal      : Torque_64;
      U_Backup       : Torque_64;
      Slack          : Rounding_Slack_64;
      Raw_Nom_Margin : IEEE_Float_64;
      Nom_Margin     : Barrier_Margin_64;
      Raw_Bak_Margin : IEEE_Float_64;
      Bak_Margin     : Barrier_Margin_64;
   begin
      if not Raw_Sample'Valid_Scalars
        or else not Raw_Sample.H_Now'Valid
        or else not Raw_Sample.Alpha'Valid
        or else not Raw_Sample.Lf_H'Valid
        or else not Raw_Sample.Lg_H'Valid
        or else not Raw_Sample.U_Nominal'Valid
        or else not Raw_Sample.U_Backup'Valid
        or else not Raw_Sample.Delta_Fp'Valid
      then
         Decision :=
           (Status => Cbf_Reject_Non_Finite, Applied_Torque => 0.0, Certified_Margin => 0.0);
         return;
      end if;

      if Raw_Sample.H_Now not in Cbf_State_64
        or else Raw_Sample.Alpha not in Class_K_Alpha_64
        or else Raw_Sample.Lf_H not in Cbf_State_64
        or else Raw_Sample.Lg_H not in Cbf_Gain_64
        or else Raw_Sample.U_Nominal not in Torque_64
        or else Raw_Sample.U_Backup not in Torque_64
        or else Raw_Sample.Delta_Fp not in Rounding_Slack_64
      then
         Decision :=
           (Status => Cbf_Reject_Out_Of_Bounds, Applied_Torque => 0.0, Certified_Margin => 0.0);
         return;
      end if;

      H_Now := Raw_Sample.H_Now;
      Alpha := Raw_Sample.Alpha;
      Lf_H := Raw_Sample.Lf_H;
      Lg_H := Raw_Sample.Lg_H;
      U_Nominal := Raw_Sample.U_Nominal;
      U_Backup := Raw_Sample.U_Backup;
      Slack := Raw_Sample.Delta_Fp;

      Lemma_Affine_Margin_Bounded (Alpha, H_Now, Lf_H, Lg_H, U_Nominal);
      Raw_Nom_Margin := (Alpha * H_Now + Lf_H) + Lg_H * U_Nominal;
      Lemma_Slack_Prevents_Zero_Absorption (Raw_Nom_Margin, Slack);
      Nom_Margin := Raw_Nom_Margin - Slack;

      if H_Now >= 0.0 and then Nom_Margin >= 0.0 then
         Decision :=
           (Status           => Cbf_Pass_Nominal,
            Applied_Torque   => U_Nominal,
            Certified_Margin => Nom_Margin);
         return;
      end if;

      Lemma_Affine_Margin_Bounded (Alpha, H_Now, Lf_H, Lg_H, U_Backup);
      Raw_Bak_Margin := (Alpha * H_Now + Lf_H) + Lg_H * U_Backup;
      Lemma_Slack_Prevents_Zero_Absorption (Raw_Bak_Margin, Slack);
      Bak_Margin := Raw_Bak_Margin - Slack;

      if Bak_Margin >= 0.0 then
         Decision :=
           (Status           => Cbf_Intervene_Backup,
            Applied_Torque   => U_Backup,
            Certified_Margin => Bak_Margin);
      else
         Decision :=
           (Status           => Cbf_Fail_Hard_Envelope,
            Applied_Torque   => U_Backup,
            Certified_Margin => Bak_Margin);
      end if;
   end Evaluate_Affine_Cbf_Gate;

end Cbf_Float_Hygiene;
