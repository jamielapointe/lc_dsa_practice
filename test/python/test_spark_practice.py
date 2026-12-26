"""Unit and end-to-end Red/Green proof tests for ``scripts.tools.spark_practice``."""

import json
import os
import shutil
from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

import scripts.tools.spark_practice_verify as verify_mod
from scripts.tools.spark_practice import main
from scripts.tools.spark_practice_catalog import (
    CURRICULUM_MODULES,
    REPO_ROOT,
    collect_status_entries,
    list_modules,
    load_practice_state,
    resolve_curriculum_module,
    save_practice_state,
    scaffold_custom_exercise,
    scaffold_module,
    select_next_module,
)
from scripts.tools.spark_practice_models import (
    ACAA_ADA22_AMD1_URL,
    ACAA_ADA22_LRM_TOC_URL,
    ADACORE_SPARK_RM_URL,
    ADACORE_SPARK_UG_URL,
    TRACKS,
)
from scripts.tools.spark_practice_templates import (
    derive_ada_package_name,
    derive_prefix,
    normalize_slug,
)
from scripts.tools.spark_practice_verify import (
    check_exercise_hygiene,
    check_ghost_stripping,
    detect_exercise_track,
    evaluate_test_run,
    make_completed_process,
    parse_gnatprove_out_violations,
    parse_sarif_unproved_vcs,
    parse_unproved_vcs,
    resolve_exercise_dir,
    verify_exercise,
)


def _has_alire_workspace() -> bool:
    """Check whether `alr` is on PATH and root `alire.toml` is configured.

    Returns:
        ``True`` when live Alire integration tests can execute.
    """
    extra_path = os.pathsep.join([
        os.environ.get("PATH", ""),
        str(Path.home() / ".local" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
    ])
    return (
        shutil.which("alr", path=extra_path) is not None
        and (REPO_ROOT / "alire.toml").is_file()
    )


EXPECTED_CURRICULUM_SLUGS: tuple[str, ...] = (
    "01_strong_types_nan_shield",
    "02_flow_contracts_state_latch",
    "03_bounded_arrays_loop_invariants",
    "04_contract_cases_watchdog_ttc",
    "05_ring_buffer_modular_ghost",
    "06_redundant_sensor_voter_sparklib",
    "07_mmio_volatile_register_hal",
    "08_jorvik_protected_command_bus",
    "09_c23_to_spark_abi_gate",
    "10_spark_calling_c23_crc_driver",
    "11_cpp23_raii_expected_spark_bridge",
    "12_tri_language_zero_copy_pipeline",
    "13_ieee754_cbf_float_hygiene",
    "14_variant_simplex_hsm_contracts",
)

MOD01_GREEN_SOLUTION_ADB = """\
pragma Ada_2022;

package body Av_Telemetry_Shield
  with SPARK_Mode => On
is

   procedure Sanitize_Packet
     (Pkt : Raw_Sensor_Packet; Safe_Out : out Safe_Chassis_State; Status : out Sanitize_Status)
   is
      Centibar_Quantum : constant Brake_Pressure_Bar := 0.01;
   begin
      if not Pkt'Valid_Scalars
        or else not Pkt.Raw_Speed_Mps'Valid
        or else not Pkt.Raw_Steer_Rad'Valid
      then
         Safe_Out := Zero_Safe_State;
         Status := Telemetry_Err_Invalid_Float;
         return;
      end if;

      if Pkt.Raw_Speed_Mps not in Wheel_Speed_Mps
        or else Pkt.Raw_Steer_Rad not in Steer_Angle_Rad
        or else Pkt.Raw_Brake_Cbar not in 0 .. 25_000
      then
         Safe_Out := Zero_Safe_State;
         Status := Telemetry_Err_Out_Of_Range;
         return;
      end if;

      Safe_Out :=
        (Speed_Mps => Pkt.Raw_Speed_Mps,
         Steer_Rad => Pkt.Raw_Steer_Rad,
         Brake_Bar => Centibar_Quantum * Pkt.Raw_Brake_Cbar,
         Next_Seq  => Pkt.Seq + 1);
      Status := Telemetry_Ok;
   end Sanitize_Packet;

   procedure Sanitize_Binary64_Command
     (Pkt         : Raw_Binary64_Packet;
      Bound       : Positive_Torque_Bound_64;
      Safe_Torque : out Safe_Torque_64;
      Status      : out Sanitize_Status) is
   begin
      if not Pkt'Valid_Scalars or else not Pkt.Raw_Torque'Valid then
         Safe_Torque := 0.0;
         Status := Telemetry_Err_Invalid_Float;
         return;
      end if;

      if Pkt.Raw_Torque not in -Bound .. Bound then
         Safe_Torque := 0.0;
         Status := Telemetry_Err_Out_Of_Range;
         return;
      end if;

      Safe_Torque := Pkt.Raw_Torque;
      Status := Telemetry_Ok;
   end Sanitize_Binary64_Command;

end Av_Telemetry_Shield;
"""

MOD11_GREEN_SPARK_ADB = """\
pragma Ada_2022;

package body Trajectory_Gate
  with SPARK_Mode => On
is

   procedure Validate_Waypoint_Core
     (Ctx        : in out Controller_Context;
      Speed      : Speed_Scalar;
      Curvature  : Curvature_Scalar;
      Safe_Speed : out Speed_Scalar;
      Status     : out int)
   is
      Lat_Accel : C_float;
   begin
      if Ctx.Latched /= 0 then
         Safe_Speed := 0.0;
         Status := Traj_Err_Latched;
         return;
      end if;

      Lat_Accel := Speed * Speed * abs (Curvature);
      if Lat_Accel > Ctx.Max_Lat_Accel then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Lateral_Accel;
         return;
      end if;

      Safe_Speed := Speed;
      Status := Traj_Ok;
   end Validate_Waypoint_Core;

   procedure Spark_Eval_Waypoint
     (Ctx        : in out Controller_Context;
      Wp         : Raw_Waypoint;
      Safe_Speed : out C_float;
      Status     : out int)
   is
      Verified_Speed : Speed_Scalar;
   begin
      if not Ctx'Valid_Scalars then
         Ctx := (Max_Lat_Accel => 6.0, Latched => 1);
         Safe_Speed := 0.0;
         Status := Traj_Err_Non_Finite;
         return;
      end if;

      if Ctx.Latched /= 0 then
         Safe_Speed := 0.0;
         Status := Traj_Err_Latched;
         return;
      end if;

      if not Wp'Valid_Scalars then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Non_Finite;
         return;
      end if;

      if Wp.Target_Speed_Mps not in Speed_Scalar or else Wp.Curvature_Inv_M not in Curvature_Scalar
      then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Speed_Bounds;
         return;
      end if;

      Validate_Waypoint_Core
        (Ctx        => Ctx,
         Speed      => Wp.Target_Speed_Mps,
         Curvature  => Wp.Curvature_Inv_M,
         Safe_Speed => Verified_Speed,
         Status     => Status);
      Safe_Speed := Verified_Speed;
   end Spark_Eval_Waypoint;

end Trajectory_Gate;
"""

MOD11_GREEN_CPP23_BODY = """\
#include "trajectory_controller.hpp"

namespace aegis::av {

SparkTrajectoryController::SparkTrajectoryController(
    float max_lat_accel_mps2) noexcept
    : ctx_{.max_lat_accel = max_lat_accel_mps2, .latched = 0U} {}

std::expected<HorizonSummary, TrajectoryError>
SparkTrajectoryController::EvaluateHorizon(
    std::span<const spark_raw_waypoint> waypoints) noexcept {
  if (waypoints.empty()) {
    return std::unexpected(TrajectoryError::kEmptyHorizon);
  }
  if (ctx_.latched != 0U) {
    return std::unexpected(TrajectoryError::kFaultLatched);
  }

  float max_speed = 0.0F;
  uint32_t count = 0U;
  for (spark_raw_waypoint const& wp : waypoints) {
    float approved_speed = 0.0F;
    int32_t raw_status = 0;
    spark_eval_waypoint(&ctx_, &wp, &approved_speed, &raw_status);
    if (raw_status != 0) {
      return std::unexpected(static_cast<TrajectoryError>(raw_status));
    }
    if (approved_speed > max_speed) {
      max_speed = approved_speed;
    }
    ++count;
  }
  return HorizonSummary{
      .max_approved_speed_mps = max_speed,
      .approved_count = count,
  };
}

bool SparkTrajectoryController::IsLatched() const noexcept {
  return ctx_.latched != 0U;
}

}  // namespace aegis::av
"""

MOD13_GREEN_SOLUTION_ADB = """\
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
"""

MOD14_GREEN_SOLUTION_ADB = """\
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
"""


@pytest.mark.unit
def test_curriculum_catalog_contract_invariants() -> None:
    """Verify exact 14 curriculum module slugs, 4 tracks, and AdaCore citations."""
    assert tuple(m.slug for m in CURRICULUM_MODULES) == EXPECTED_CURRICULUM_SLUGS
    assert TRACKS == ("spark", "spark-c23", "spark-cpp23", "spark-c23-cpp23")
    assert len(list_modules("spark")) == 10
    assert len(list_modules("spark-c23")) == 2
    assert len(list_modules("spark-cpp23")) == 1
    assert len(list_modules("spark-c23-cpp23")) == 1

    for mod in CURRICULUM_MODULES:
        assert len(mod.requirements) == 4
        assert all(
            req.req_id.startswith(f"{mod.prefix}-REQ-") for req in mod.requirements
        )
        assert mod.ug_citations
        assert mod.rm_citations
        assert all("live/wave" not in c for c in (*mod.ug_citations, *mod.rm_citations))
        assert ADACORE_SPARK_UG_URL.startswith(
            "https://docs.adacore.com/spark2014-docs/html/ug/"
        )
        assert ADACORE_SPARK_RM_URL.startswith(
            "https://docs.adacore.com/spark2014-docs/html/lrm/"
        )
        assert ACAA_ADA22_AMD1_URL.startswith("http://www.ada-auth.org/")
        assert ACAA_ADA22_LRM_TOC_URL.startswith("http://www.ada-auth.org/")


@pytest.mark.unit
def test_module_resolution_and_identifier_helpers() -> None:
    """Verify module lookup by ID/slug and slug/package/prefix normalization."""
    assert resolve_curriculum_module("01").slug == "01_strong_types_nan_shield"
    assert resolve_curriculum_module("1").slug == "01_strong_types_nan_shield"
    assert (
        resolve_curriculum_module("c23_to_spark_abi_gate").slug
        == "09_c23_to_spark_abi_gate"
    )
    assert (
        resolve_curriculum_module("12_tri_language_zero_copy_pipeline").module_id
        == "12"
    )
    assert resolve_curriculum_module("13").slug == "13_ieee754_cbf_float_hygiene"
    assert resolve_curriculum_module("variant_simplex_hsm_contracts").module_id == "14"

    with pytest.raises(ValueError, match="Unknown curriculum module"):
        resolve_curriculum_module("99_nonexistent")

    assert normalize_slug("  AV--Lidar Brake!! ") == "av_lidar_brake"
    with pytest.raises(ValueError, match="Invalid exercise slug"):
        normalize_slug("12345")

    assert derive_ada_package_name("01_wheel_torque_gate") == "Wheel_Torque_Gate"
    assert derive_prefix("lidar_ttc_monitor") == "LTM"
    assert derive_prefix("brake", "aeb-01") == "AEB01"
    with pytest.raises(ValueError, match="Invalid --prefix"):
        derive_prefix("brake", "123")


@pytest.mark.unit
def test_cli_list_next_and_scaffold_lifecycle(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify CLI subcommands list, next, and scaffold progression."""
    assert main(["list"]) == 0
    plain_list = capsys.readouterr().out
    assert "13_ieee754_cbf_float_hygiene" in plain_list
    assert "14_variant_simplex_hsm_contracts" in plain_list

    assert main(["list", "--track", "spark-c23", "--json"]) == 0
    list_payload = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert list_payload["count"] == 2

    assert main(["next", "--output-dir", str(tmp_path)]) == 0
    assert "01_strong_types_nan_shield" in capsys.readouterr().out

    assert main(["next", "--output-dir", str(tmp_path), "--json"]) == 0
    next_before = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert next_before["progression_state"] == "not_started"
    next_mod = cast("dict[str, object]", next_before["next_module"])
    assert next_mod["slug"] == "01_strong_types_nan_shield"

    assert main(["scaffold", "01", "--output-dir", str(tmp_path), "--json"]) == 0
    scaf_out = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    ex_dir = tmp_path / "01_strong_types_nan_shield"
    assert scaf_out["exercise_dir"] == str(ex_dir)
    assert (ex_dir / "alire.toml").is_file()
    assert (ex_dir / "SPEC.md").is_file()
    assert (ex_dir / "SYNTAX_PRIMER.md").is_file()
    assert (ex_dir / "practice.gpr").is_file()
    assert (ex_dir / "gnat_practice.adc").is_file()

    assert main(["scaffold", "01", "--output-dir", str(tmp_path), "--json"]) == 1
    err_payload = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert "--force" in str(err_payload["error"])

    assert main(["scaffold", "01", "--output-dir", str(tmp_path)]) == 1
    assert "[ERROR]" in capsys.readouterr().err

    assert main(["scaffold", "01", "--output-dir", str(tmp_path), "--force"]) == 0
    capsys.readouterr()

    state = load_practice_state(ex_dir)
    assert state is not None
    save_practice_state(
        ex_dir,
        replace(state, red_verified=True, green_verified=True, green_level=4),
    )

    next_mod_obj, prog_state = select_next_module(output_dir=tmp_path)
    assert prog_state == "not_started"
    assert next_mod_obj is not None
    assert next_mod_obj.slug == "02_flow_contracts_state_latch"


@pytest.mark.unit
def test_cli_scaffold_custom_and_status_reporting(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify custom scenario scaffolding and status aggregation across 14+1 katas."""
    assert (
        main([
            "scaffold-custom",
            "av_wheel_slip_guard",
            "--track",
            "spark-c23",
            "--title",
            "AV Wheel Slip Guard",
            "--prefix",
            "SLIP",
            "--output-dir",
            str(tmp_path),
        ])
        == 0
    )
    capsys.readouterr()

    entries = collect_status_entries(tmp_path)
    assert len(entries) == 15
    custom_rows = [row for row in entries if row["slug"] == "av_wheel_slip_guard"]
    assert len(custom_rows) == 1
    assert custom_rows[0]["is_custom"] is True
    assert custom_rows[0]["track"] == "spark-c23"

    assert main(["status", "--output-dir", str(tmp_path)]) == 0
    assert "av_wheel_slip_guard" in capsys.readouterr().out

    assert main(["status", "--output-dir", str(tmp_path), "--json"]) == 0
    stat_json = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert stat_json["count"] == 15


@pytest.mark.unit
def test_all_14_modules_scaffold_and_pass_hygiene(tmp_path: Path) -> None:
    """Verify every one of the 14 built-in curriculum modules scaffolds cleanly."""
    for mod in CURRICULUM_MODULES:
        ex_dir = scaffold_module(mod, output_dir=tmp_path)
        hygiene = check_exercise_hygiene(ex_dir)
        assert hygiene.passed is True, f"{mod.slug}: {hygiene.diagnostics}"
        gpr_text = (ex_dir / "practice.gpr").read_text(encoding="utf-8")
        assert '"-ffp-contract=off"' in gpr_text


@pytest.mark.unit
def test_scaffolded_gpr_adc_and_alire_invariants(tmp_path: Path) -> None:
    """Verify upgraded GPR, ADC, Alire, CMake, and Zero-Trust FFI kata templates."""
    ex_dir = scaffold_module(resolve_curriculum_module("05"), output_dir=tmp_path)
    alire_toml_text = (ex_dir / "alire.toml").read_text(encoding="utf-8")
    assert 'gnat = ">=16.1"' in alire_toml_text
    assert 'gnatprove = ">=16.2.0"' in alire_toml_text

    practice_gpr_text = (ex_dir / "practice.gpr").read_text(encoding="utf-8")
    assert (
        'for Local_Configuration_Pragmas use "gnat_practice.adc";' in practice_gpr_text
    )
    assert '"-gnato11"' in practice_gpr_text
    assert '"-ffp-contract=off"' in practice_gpr_text
    assert '"-gnato13"' not in practice_gpr_text
    assert '"-gnaty-d"' not in practice_gpr_text
    assert '"-fstack-usage"' in practice_gpr_text
    assert '"-Wstack-usage=4096"' in practice_gpr_text
    assert '"-gnatR2jms"' in practice_gpr_text
    assert '"--checks-as-errors=on"' in practice_gpr_text
    assert '"--proof-warnings=on"' in practice_gpr_text

    adc_text = (ex_dir / "gnat_practice.adc").read_text(encoding="utf-8")
    assert "Assertions => Minimized" in adc_text
    assert "No_Finalization" in adc_text
    assert "No_Controlled_Parts" not in adc_text
    assert "No_Local_Allocators" in adc_text
    assert "No_Anonymous_Allocators" in adc_text

    tests_gpr_text = (ex_dir / "practice_tests.gpr").read_text(encoding="utf-8")
    assert 'for Local_Configuration_Pragmas use "gnat_test.adc";' in tests_gpr_text
    assert "package Format is" in tests_gpr_text
    assert '"-gnato13"' in tests_gpr_text
    assert '"-Sin"' in tests_gpr_text
    assert "Initialize_Scalars" in (ex_dir / "gnat_test.adc").read_text(
        encoding="utf-8"
    )
    assert "Ghost => Static" in (ex_dir / "src" / "sensor_ring_buffer.ads").read_text(
        encoding="utf-8"
    )

    _, ffi_dir = scaffold_custom_exercise(
        slug="custom_zero_trust_gate",
        track="spark-c23",
        output_dir=tmp_path,
    )
    cmake_text = (ffi_dir / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "CONFIGURE_DEPENDS" in cmake_text
    assert "${CMAKE_CURRENT_SOURCE_DIR}/gnat_practice.adc" in cmake_text
    ffi_ads = (ffi_dir / "src" / "custom_zero_trust_gate.ads").read_text(
        encoding="utf-8"
    )
    assert "Potentially_Invalid => (Ctx, Pkt)" in ffi_ads
    assert "--  SAFETY:" in ffi_ads


@pytest.mark.unit
def test_hygiene_checks_reject_missing_files_and_ada2022_header(tmp_path: Path) -> None:
    """Verify scaffold hygiene checks reject missing files and missing pragma Ada_2022."""
    mod01 = resolve_curriculum_module("01")
    ex_dir = scaffold_module(mod01, output_dir=tmp_path)
    assert detect_exercise_track(ex_dir) == "spark"
    assert resolve_exercise_dir("01", output_dir=tmp_path) == ex_dir
    assert check_exercise_hygiene(ex_dir).passed is True

    with pytest.raises(FileNotFoundError, match="not found"):
        resolve_exercise_dir("nonexistent_kata_slug", output_dir=tmp_path)

    ads_path = ex_dir / "src" / "av_telemetry_shield.ads"
    orig_ads = ads_path.read_text(encoding="utf-8")
    ads_path.write_text(
        orig_ads.replace("pragma Ada_2022;\n", ""),
        encoding="utf-8",
    )
    missing_ada22 = check_exercise_hygiene(ex_dir)
    assert missing_ada22.passed is False
    assert "pragma Ada_2022;" in missing_ada22.diagnostics
    failed_verify = verify_exercise(str(ex_dir), phase="red", repo_root=tmp_path)
    assert failed_verify.passed is False
    ads_path.write_text(orig_ads, encoding="utf-8")

    spec_path = ex_dir / "SPEC.md"
    orig_spec = spec_path.read_text(encoding="utf-8")
    spec_path.unlink()
    missing_spec = check_exercise_hygiene(ex_dir)
    assert missing_spec.passed is False
    assert "SPEC.md" in missing_spec.diagnostics
    spec_path.write_text(orig_spec, encoding="utf-8")

    assert check_ghost_stripping(ex_dir).passed is True


@pytest.mark.unit
def test_red_green_test_oracles_and_gnatprove_parsers(tmp_path: Path) -> None:
    """Verify red/green test runner oracles and structured gnatprove.out / SARIF parsers."""
    leaked_proc = make_completed_process(0, stdout="OK")
    leaked_step = evaluate_test_run(
        leaked_proc,
        phase="red",
        command=("runner",),
        harness_label="AUnit",
    )
    assert leaked_step.passed is False
    assert "ANTI-SPOILER VIOLATION" in leaked_step.summary

    green_ok_step = evaluate_test_run(
        leaked_proc,
        phase="green",
        command=("runner",),
        harness_label="AUnit",
    )
    assert green_ok_step.passed is True

    crash_proc = make_completed_process(139, stderr="Segmentation fault")
    crash_step = evaluate_test_run(
        crash_proc,
        phase="red",
        command=("runner",),
        harness_label="GTest",
    )
    assert crash_step.passed is False

    assert parse_unproved_vcs(tmp_path / "missing.out") == (False, 0)
    gp_out = tmp_path / "gnatprove.out"
    gp_out.write_text("Total  12  12 (100%)  .  .\n", encoding="utf-8")
    assert parse_unproved_vcs(gp_out) == (True, 0)
    gp_out.write_text("Total  12  10 (83%)   .  2\n", encoding="utf-8")
    assert parse_unproved_vcs(gp_out) == (True, 2)
    gp_out.write_text("Total  4  3 (75%)  .  .  1 (25%)\n", encoding="utf-8")
    assert parse_unproved_vcs(gp_out) == (True, 1)

    # Structural gnatprove.out audit: clean, exempt Module 10 C-import body, and violations
    assert parse_gnatprove_out_violations(tmp_path / "missing.out") == []
    gp_out.write_text(
        "Total  4  3 (75%)  1 (25%)  .  .\n"
        "  Crc_C23_Binding at crc_c23_binding.ads:4 skipped; body is SPARK_Mode => Off\n"
        "  Crc_C23_Binding.Compute_Crc32c at crc_c23_binding.ads:12 skipped; body is SPARK_Mode => Off\n",
        encoding="utf-8",
    )
    assert parse_gnatprove_out_violations(gp_out) == []

    gp_out.write_text(
        "Total  4  2 (50%)  .  1 (25%)  .\n"
        "  B.P at b.ads:3 skipped; body is SPARK_Mode => Off\n"
        "  Crc_C23_Binding at crc_c23_binding.ads:4 skipped; spec is SPARK_Mode => Off\n"
        "   Justified check messages:\n"
        "   pragma Assume statements:\n",
        encoding="utf-8",
    )
    out_violations = parse_gnatprove_out_violations(gp_out)
    assert len(out_violations) == 5
    assert any("Justified check count" in v for v in out_violations)
    assert any("B.P" in v for v in out_violations)
    assert any("spec is SPARK_Mode => Off" in v for v in out_violations)
    assert any("pragma Annotate" in v for v in out_violations)
    assert any("pragma Assume" in v for v in out_violations)

    assert parse_sarif_unproved_vcs(tmp_path / "missing.sarif") == (False, 0, 0)
    gp_sarif = tmp_path / "gnatprove.sarif"
    gp_sarif.write_text('{"version":"2.1.0","runs":[{"results":[]}]}', encoding="utf-8")
    assert parse_sarif_unproved_vcs(gp_sarif) == (True, 0, 0)

    # Passing checks + GNATprove external disabled-warning suppression -> (True, 0, 0)
    gp_sarif.write_text(
        json.dumps({
            "version": "2.1.0",
            "runs": [
                {
                    "results": [
                        {
                            "ruleId": "VC_POSTCONDITION",
                            "kind": "pass",
                            "level": "none",
                        },
                        {
                            "ruleId": "operator-reassociation",
                            "kind": "open",
                            "level": "warning",
                            "suppressions": [{"kind": "external"}],
                        },
                    ]
                }
            ],
        }),
        encoding="utf-8",
    )
    assert parse_sarif_unproved_vcs(gp_sarif) == (True, 0, 0)

    # Structured level=error, kind=fail, kind=open VC_*, properties status/severity,
    # justified VC waiver, and unsuppressed/rejected warnings
    gp_sarif.write_text(
        json.dumps({
            "version": "2.1.0",
            "runs": [
                {
                    "results": [
                        {"level": "error", "ruleId": "VC_POSTCONDITION"},
                        {"kind": "fail", "level": "none", "ruleId": "VC_RANGE_CHECK"},
                        {
                            "kind": "open",
                            "level": "none",
                            "ruleId": "VC_OVERFLOW_CHECK",
                        },
                        {"level": "none", "properties": {"status": "unproved"}},
                        {"level": "none", "properties": {"severity": "medium"}},
                        {
                            "ruleId": "VC_POSTCONDITION",
                            "kind": "pass",
                            "level": "none",
                            "suppressions": [
                                {"kind": "external", "justification": "skip"}
                            ],
                        },
                        {
                            "ruleId": "UNINITIALIZED",
                            "kind": "pass",
                            "level": "none",
                            "suppressions": [
                                {"kind": "external", "justification": "waived flow"}
                            ],
                        },
                        {
                            "ruleId": "GLOBAL_WRONG",
                            "kind": "pass",
                            "level": "none",
                            "suppressions": [{"kind": "inSource"}],
                        },
                        {"level": "warning", "ruleId": "unused-var"},
                        {
                            "level": "warning",
                            "ruleId": "other-warn",
                            "suppressions": [
                                {"kind": "external", "status": "rejected"}
                            ],
                        },
                    ]
                }
            ],
        }),
        encoding="utf-8",
    )
    assert parse_sarif_unproved_vcs(gp_sarif) == (True, 8, 2)


@pytest.mark.unit
def test_custom_scaffolding_track_detection_without_state(tmp_path: Path) -> None:
    """Verify track inference fallback when .practice_state.json is removed."""
    for track in TRACKS:
        slug = f"infer_{track.replace('-', '_')}"
        _, ex_dir = scaffold_custom_exercise(
            slug=slug,
            track=track,
            output_dir=tmp_path,
        )
        (ex_dir / ".practice_state.json").unlink()
        assert detect_exercise_track(ex_dir) == track


def _mock_locate_tool(name: str, _env: dict[str, str]) -> str:
    """Typed mock tool locator for unit testing without Alire installed.

    Returns:
        Synthetic executable path under ``/mock/``.
    """
    return f"/mock/{name}"


@pytest.mark.unit
def test_mocked_verify_pipeline_spark_and_cmake_tracks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify full `verify_exercise` orchestration across spark and CMake tracks without alr."""
    spark_dir = scaffold_module(resolve_curriculum_module("13"), output_dir=tmp_path)
    _, cmake_dir = scaffold_custom_exercise(
        slug="mock_cmake_gate",
        track="spark-cpp23",
        output_dir=tmp_path,
    )

    monkeypatch.setattr(verify_mod, "_locate_tool", _mock_locate_tool)

    def _fake_red_run(
        cmd: list[str],
        *,
        cwd: Path,
        env: dict[str, str],
        timeout: float = 180.0,
    ) -> object:
        _ = (cwd, env, timeout)
        joined = " ".join(cmd)
        if "practice_test_runner" in joined or "practice_gtest_runner" in joined:
            return make_completed_process(1, stdout="ASSERT FAIL: red stub")
        return make_completed_process(0, stdout="OK")

    monkeypatch.setattr(verify_mod, "_run_cmd", _fake_red_run)

    # CLI verify in text and JSON modes for red phase across both tracks.
    assert main(["verify", str(spark_dir), "--phase", "red"]) == 0
    assert "[PASS]" in capsys.readouterr().out

    assert main(["verify", str(cmake_dir), "--phase", "red", "--json"]) == 0
    cmake_red = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert cmake_red["passed"] is True

    # Green phase mocked run with SARIF + gnatprove.out emitted cleanly.
    def _fake_green_run(
        cmd: list[str],
        *,
        cwd: Path,
        env: dict[str, str],
        timeout: float = 180.0,
    ) -> object:
        _ = (cwd, env, timeout)
        joined = " ".join(cmd)
        if "gnatprove" in joined:
            for root in (spark_dir, cmake_dir):
                gp_dir = root / "obj" / "Check" / "lib" / "gnatprove"
                gp_dir.mkdir(parents=True, exist_ok=True)
                (gp_dir / "gnatprove.out").write_text(
                    "Total  18  18 (100%)  .  .\n",
                    encoding="utf-8",
                )
                (gp_dir / "gnatprove.sarif").write_text(
                    '{"version":"2.1.0","runs":[{"results":[]}]}',
                    encoding="utf-8",
                )
        return make_completed_process(0, stdout="100% passed")

    monkeypatch.setattr(verify_mod, "_run_cmd", _fake_green_run)
    assert main(["verify", str(spark_dir), "--phase", "green", "--level", "4"]) == 0
    assert "[PASS]" in capsys.readouterr().out
    assert main(["verify", str(cmake_dir), "--phase", "green", "--level", "4"]) == 0
    capsys.readouterr()

    # Verify green phase fails closed if gnatprove.out reports a skipped SPARK_Mode => Off body
    # or justified check even when gnatprove exits 0 with empty SARIF results.
    def _fake_green_skipped_body(
        cmd: list[str],
        *,
        cwd: Path,
        env: dict[str, str],
        timeout: float = 180.0,
    ) -> object:
        _ = (cwd, env, timeout)
        if "gnatprove" in " ".join(cmd):
            gp_dir = spark_dir / "obj" / "Check" / "lib" / "gnatprove"
            gp_dir.mkdir(parents=True, exist_ok=True)
            (gp_dir / "gnatprove.out").write_text(
                "Total  18  18 (100%)  .  .\n"
                "  Cbf_Float_Hygiene.Evaluate_Affine_Cbf_Gate at cbf_float_hygiene.ads:117 "
                "skipped; body is SPARK_Mode => Off\n",
                encoding="utf-8",
            )
            (gp_dir / "gnatprove.sarif").write_text(
                '{"version":"2.1.0","runs":[{"results":[]}]}',
                encoding="utf-8",
            )
        return make_completed_process(0, stdout="OK")

    monkeypatch.setattr(verify_mod, "_run_cmd", _fake_green_skipped_body)
    rep_skipped = verify_exercise(
        str(spark_dir), phase="green", level=4, repo_root=tmp_path
    )
    assert rep_skipped.passed is False
    assert any(
        s.name == "gnatprove"
        and not s.passed
        and "Unexpected skipped SPARK entity" in s.diagnostics
        for s in rep_skipped.steps
    )

    # Check ghost-symbol leak failure path via mocked nm output.
    obj_dir = spark_dir / "obj"
    obj_dir.mkdir(parents=True, exist_ok=True)
    (obj_dir / "dummy.o").write_bytes(b"obj")

    def _fake_nm_leak(
        cmd: list[str],
        *,
        cwd: Path,
        env: dict[str, str],
        timeout: float = 180.0,
    ) -> object:
        _ = (cmd, cwd, env, timeout)
        return make_completed_process(
            0,
            stdout="00000000 T _cbf___ghost_leaked_helper\n",
        )

    monkeypatch.setattr(verify_mod, "_run_cmd", _fake_nm_leak)
    leak_res = check_ghost_stripping(spark_dir)
    assert leak_res.passed is False
    assert "leaked ghost symbol" in leak_res.summary


@pytest.mark.unit
def test_mocked_verify_failure_branches_and_completed_curriculum(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify format/compile/CMake failure branches and all-modules-completed `next`."""
    ex_dir = scaffold_module(resolve_curriculum_module("14"), output_dir=tmp_path)
    _, cmake_dir = scaffold_custom_exercise(
        slug="mock_fail_cmake",
        track="spark-c23",
        output_dir=tmp_path,
    )
    monkeypatch.setattr(verify_mod, "_locate_tool", _mock_locate_tool)

    def _fake_fmt_fail(
        cmd: list[str],
        *,
        cwd: Path,
        env: dict[str, str],
        timeout: float = 180.0,
    ) -> object:
        _ = (cwd, env, timeout)
        if "gnatformat" in cmd:
            return make_completed_process(1, stderr="gnatformat diff")
        return make_completed_process(0)

    # 1. gnatformat failure branch -> non-zero CLI exit + diagnostics on stderr.
    monkeypatch.setattr(verify_mod, "_run_cmd", _fake_fmt_fail)
    assert main(["verify", str(ex_dir), "--phase", "red"]) == 1
    captured = capsys.readouterr()
    assert "[FAIL]" in captured.out
    assert "gnatformat diff" in captured.err

    # 1b. Alire post-fetch failure branch.
    def _fake_post_fetch_fail(
        cmd: list[str],
        *,
        cwd: Path,
        env: dict[str, str],
        timeout: float = 180.0,
    ) -> object:
        _ = (cwd, env, timeout)
        if "--stop-after=post-fetch" in cmd or "--validation" in cmd:
            return make_completed_process(1, stderr="alire post-fetch failed")
        return make_completed_process(0)

    monkeypatch.setattr(verify_mod, "_run_cmd", _fake_post_fetch_fail)
    rep_pf = verify_exercise(str(ex_dir), phase="red", repo_root=tmp_path)
    assert rep_pf.passed is False
    assert any(not s.passed and s.name == "alire_post_fetch" for s in rep_pf.steps)

    # 2. CMake configure failure branch.
    def _fail_cmake_cfg(
        cmd: list[str],
        *,
        cwd: Path,
        env: dict[str, str],
        timeout: float = 180.0,
    ) -> object:
        _ = (cwd, env, timeout)
        if cmd[0].endswith("cmake"):
            return make_completed_process(1, stderr="CMake error")
        return make_completed_process(0)

    monkeypatch.setattr(verify_mod, "_run_cmd", _fail_cmake_cfg)
    rep_cmake = verify_exercise(str(cmake_dir), phase="red", repo_root=tmp_path)
    assert rep_cmake.passed is False
    assert any(not s.passed and s.name == "test_build" for s in rep_cmake.steps)

    # 3. Mark both spark-c23 modules green and verify `next --track spark-c23` reports completed.
    for mod in list_modules("spark-c23"):
        mdir = scaffold_module(mod, output_dir=tmp_path)
        st = load_practice_state(mdir)
        assert st is not None
        save_practice_state(mdir, replace(st, red_verified=True, green_verified=True))
    assert main(["next", "--track", "spark-c23", "--output-dir", str(tmp_path)]) == 0
    assert "green_verified" in capsys.readouterr().out


@pytest.mark.integration
@pytest.mark.skipif(
    not _has_alire_workspace(),
    reason="Requires Alire (alr) and configured workspace alire.toml",
)
def test_end_to_end_mod01_nan_shield_red_to_green(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """End-to-end test: scaffold Module 01, verify red, solve, verify green level=4."""
    assert (
        main([
            "scaffold",
            "01_strong_types_nan_shield",
            "--output-dir",
            str(tmp_path),
        ])
        == 0
    )
    capsys.readouterr()
    ex_dir = tmp_path / "01_strong_types_nan_shield"

    assert main(["verify", str(ex_dir), "--phase", "red", "--json"]) == 0
    red_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert red_report["passed"] is True

    assert (
        main(["verify", str(ex_dir), "--phase", "green", "--level", "2", "--json"]) == 1
    )
    premature_green = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert premature_green["passed"] is False

    (ex_dir / "src" / "av_telemetry_shield.adb").write_text(
        MOD01_GREEN_SOLUTION_ADB,
        encoding="utf-8",
    )

    assert main(["verify", str(ex_dir), "--phase", "red", "--json"]) == 1
    spoiler_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert spoiler_report["passed"] is False

    assert (
        main(["verify", str(ex_dir), "--phase", "green", "--level", "4", "--json"]) == 0
    )
    green_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert green_report["passed"] is True
    assert green_report["unproved_vcs"] == 0

    final_state = load_practice_state(ex_dir)
    assert final_state is not None
    assert final_state.red_verified is True
    assert final_state.green_verified is True
    assert final_state.green_level == 4


@pytest.mark.integration
@pytest.mark.skipif(
    not _has_alire_workspace(),
    reason="Requires Alire (alr) and configured workspace alire.toml",
)
def test_end_to_end_mod13_cbf_and_mod14_simplex_hsm_red_to_green(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """End-to-end test: scaffold Modules 13 & 14, verify red, solve, prove Gold level=4."""
    for slug, adb_rel, solution in (
        (
            "13_ieee754_cbf_float_hygiene",
            "src/cbf_float_hygiene.adb",
            MOD13_GREEN_SOLUTION_ADB,
        ),
        (
            "14_variant_simplex_hsm_contracts",
            "src/simplex_variant_hsm.adb",
            MOD14_GREEN_SOLUTION_ADB,
        ),
    ):
        assert main(["scaffold", slug, "--output-dir", str(tmp_path)]) == 0
        capsys.readouterr()
        ex_dir = tmp_path / slug

        assert main(["verify", str(ex_dir), "--phase", "red", "--json"]) == 0
        red_rep = cast("dict[str, object]", json.loads(capsys.readouterr().out))
        assert red_rep["passed"] is True

        (ex_dir / adb_rel).write_text(solution, encoding="utf-8")
        assert (
            main(["verify", str(ex_dir), "--phase", "green", "--level", "4", "--json"])
            == 0
        )
        green_rep = cast("dict[str, object]", json.loads(capsys.readouterr().out))
        assert green_rep["passed"] is True
        assert green_rep["unproved_vcs"] == 0


@pytest.mark.integration
@pytest.mark.skipif(
    not _has_alire_workspace(),
    reason="Requires Alire (alr) and configured workspace alire.toml",
)
def test_end_to_end_cpp23_spark_ffi_red_to_green_proof_and_gtest(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """End-to-end polyglot FFI test: scaffold Module 11, verify red, solve, verify green."""
    assert (
        main([
            "scaffold",
            "11_cpp23_raii_expected_spark_bridge",
            "--output-dir",
            str(tmp_path),
        ])
        == 0
    )
    capsys.readouterr()
    ex_dir = tmp_path / "11_cpp23_raii_expected_spark_bridge"

    assert main(["verify", str(ex_dir), "--phase", "red", "--json"]) == 0
    red_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert red_report["passed"] is True

    (ex_dir / "src" / "trajectory_gate.adb").write_text(
        MOD11_GREEN_SPARK_ADB,
        encoding="utf-8",
    )
    (ex_dir / "cpp_src" / "trajectory_controller.cpp").write_text(
        MOD11_GREEN_CPP23_BODY,
        encoding="utf-8",
    )

    assert (
        main(["verify", str(ex_dir), "--phase", "green", "--level", "4", "--json"]) == 0
    )
    green_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert green_report["passed"] is True
    assert green_report["unproved_vcs"] == 0
