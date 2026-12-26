pragma Ada_2022;
with Interfaces; use Interfaces;

--  Module 13: IEEE-754 binary64 Control Barrier Function (CBF) Float-Hygiene Lemmas
--
--  Formalizes discrete-time kinematic stopping-distance and affine Control Barrier
--  Function margin evaluation in IEEE_Float_64 (-ffp-contract=off), proving finiteness
--  preservation, absence of float overflow/NaN, and conservative rounding-slack
--  enforcement preventing binary64 ULP absorption near h(x) = 0.

package Cbf_Float_Hygiene
  with Pure, SPARK_Mode => On
is
   Max_Distance_M    : constant := 10_000.0;
   Max_Speed_Mps     : constant := 200.0;
   Min_Decel_Mps2    : constant := 0.5;
   Max_Decel_Mps2    : constant := 50.0;
   Min_Slack_64      : constant := 1.0E-9;
   Max_Slack_64      : constant := 1.0;
   Max_Barrier_Abs   : constant := 2.0E6;
   Max_Cbf_State_Abs : constant := 1_000.0;
   Max_Cbf_Gain_Abs  : constant := 100.0;
   Max_Torque_Abs    : constant := 500.0;

   subtype Signed_Distance_64 is IEEE_Float_64 range -Max_Distance_M .. Max_Distance_M;
   subtype Velocity_64 is IEEE_Float_64 range -Max_Speed_Mps .. Max_Speed_Mps;
   subtype Braking_Decel_64 is IEEE_Float_64 range Min_Decel_Mps2 .. Max_Decel_Mps2;
   subtype Rounding_Slack_64 is IEEE_Float_64 range Min_Slack_64 .. Max_Slack_64;
   subtype Barrier_Margin_64 is IEEE_Float_64 range -Max_Barrier_Abs .. Max_Barrier_Abs;

   subtype Class_K_Alpha_64 is IEEE_Float_64 range 0.0 .. 1.0;
   subtype Cbf_State_64 is IEEE_Float_64 range -Max_Cbf_State_Abs .. Max_Cbf_State_Abs;
   subtype Cbf_Gain_64 is IEEE_Float_64 range -Max_Cbf_Gain_Abs .. Max_Cbf_Gain_Abs;
   subtype Torque_64 is IEEE_Float_64 range -Max_Torque_Abs .. Max_Torque_Abs;

   Conservative_Delta_Fp : constant Rounding_Slack_64 := 1.0E-6;

   type Cbf_Gate_Status is
     (Cbf_Pass_Nominal,
      Cbf_Intervene_Backup,
      Cbf_Fail_Hard_Envelope,
      Cbf_Reject_Non_Finite,
      Cbf_Reject_Out_Of_Bounds);

   type Raw_Affine_Cbf_Input is record
      H_Now     : IEEE_Float_64 := 0.0;
      Alpha     : IEEE_Float_64 := 0.2;
      Lf_H      : IEEE_Float_64 := 0.0;
      Lg_H      : IEEE_Float_64 := 0.0;
      U_Nominal : IEEE_Float_64 := 0.0;
      U_Backup  : IEEE_Float_64 := 0.0;
      Delta_Fp  : IEEE_Float_64 := Conservative_Delta_Fp;
   end record;

   type Cbf_Gate_Decision is record
      Status           : Cbf_Gate_Status := Cbf_Reject_Non_Finite;
      Applied_Torque   : Torque_64 := 0.0;
      Certified_Margin : Barrier_Margin_64 := 0.0;
   end record;

   --  Ghost Lemma 1: Squaring any bounded binary64 velocity is finite, non-negative,
   --  and bounded by Max_Speed_Mps^2 (40_000.0).
   procedure Lemma_Velocity_Square_Bounded (V : Velocity_64)
   with
     Ghost,
     Global => null,
     Always_Terminates,
     Post   => V * V >= 0.0 and then V * V <= Max_Speed_Mps * Max_Speed_Mps;

   --  Ghost Lemma 2: At |Raw_Margin| <= 1.5E6 (< 2^21, where 1 ULP = 2^-32 ~= 2.33E-10),
   --  subtracting Slack >= 1.0E-9 (> 4 ULPs) never suffers catastrophic ULP absorption,
   --  so fl(Raw_Margin - Slack) >= 0.0 strictly certifies Raw_Margin > 0.0 in IEEE-754 FP64.
   procedure Lemma_Slack_Prevents_Zero_Absorption
     (Raw_Margin : IEEE_Float_64; Slack : Rounding_Slack_64)
   with
     Ghost,
     Global => null,
     Always_Terminates,
     Pre    => Raw_Margin in -1.5E6 .. 1.5E6,
     Post   =>
       Raw_Margin - Slack in Barrier_Margin_64
       and then (if Raw_Margin - Slack >= 0.0 then Raw_Margin > 0.0);

   --  Ghost Lemma 3: Discrete-time affine CBF evaluation ((Alpha * H_Now + Lf_H) + Lg_H * U)
   --  is strictly bounded inside [-52_000.0 .. 52_000.0] without overflow or NaN.
   procedure Lemma_Affine_Margin_Bounded
     (Alpha : Class_K_Alpha_64;
      H_Now : Cbf_State_64;
      Lf_H  : Cbf_State_64;
      Lg_H  : Cbf_Gain_64;
      U_Cmd : Torque_64)
   with
     Ghost,
     Global => null,
     Always_Terminates,
     Post   => ((Alpha * H_Now + Lf_H) + Lg_H * U_Cmd) in -52_000.0 .. 52_000.0;

   --  Division-free stopping-distance CBF: 2 * Max_Decel * Gap_M - Speed_Mps^2 - Slack >= 0.0
   procedure Evaluate_Stopping_Distance_Cbf
     (Gap_M      : Signed_Distance_64;
      Speed_Mps  : Velocity_64;
      Max_Decel  : Braking_Decel_64;
      Slack      : Rounding_Slack_64;
      Margin_Out : out Barrier_Margin_64;
      Is_Safe    : out Boolean)
   with
     Global => null,
     Always_Terminates,
     Post   =>
       Margin_Out = (2.0 * Max_Decel * Gap_M - Speed_Mps * Speed_Mps) - Slack
       and then Is_Safe = (Margin_Out >= 0.0)
       and then (if Is_Safe then 2.0 * Max_Decel * Gap_M - Speed_Mps * Speed_Mps > 0.0);

   --  Zero-Trust binary64 affine CBF actuation filter with dissipative backup fallback
   procedure Evaluate_Affine_Cbf_Gate
     (Raw_Sample : Raw_Affine_Cbf_Input; Decision : out Cbf_Gate_Decision)
   with
     --  SAFETY: Untrusted binary64 sensor/planner CBF packet checked via 'Valid_Scalars
     --  and 'Valid before constrained IEEE_Float_64 arithmetic.
     Potentially_Invalid => Raw_Sample,
     Global              => null,
     Always_Terminates,
     Post                =>
       (if not Raw_Sample'Valid_Scalars then Decision.Status = Cbf_Reject_Non_Finite)
       and then (if Decision.Status = Cbf_Pass_Nominal
                 then
                   Raw_Sample'Valid_Scalars
                   and then Decision.Applied_Torque = Raw_Sample.U_Nominal
                   and then Decision.Certified_Margin >= 0.0
                 elsif Decision.Status = Cbf_Intervene_Backup
                 then
                   Raw_Sample'Valid_Scalars
                   and then Decision.Applied_Torque = Raw_Sample.U_Backup
                   and then Decision.Certified_Margin >= 0.0
                 elsif Decision.Status in Cbf_Reject_Non_Finite | Cbf_Reject_Out_Of_Bounds
                 then Decision.Applied_Torque = 0.0 and then Decision.Certified_Margin = 0.0
                 else
                   Raw_Sample'Valid_Scalars
                   and then Decision.Applied_Torque = Raw_Sample.U_Backup
                   and then Decision.Certified_Margin < 0.0);
end Cbf_Float_Hygiene;
