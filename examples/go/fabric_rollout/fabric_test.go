package fabric_test

import (
	"bytes"
	"context"
	"errors"
	"net/netip"
	"os"
	"path/filepath"
	"slices"
	"testing"
	"testing/synctest"
	"time"
	"uuid"

	fabric "github.com/jamielapointe/lc_dsa_practice/examples/go/fabric_rollout"
)

func buildThreeTierIntent() fabric.Intent {
	podA := fabric.InternLabel("eu-north1-pod-a")
	rack0 := fabric.InternLabel("rack-h200-00")
	rack1 := fabric.InternLabel("rack-h200-01")
	rack2 := fabric.InternLabel("rack-h200-02")

	roce := fabric.RoCEv2Profile{
		PFCPriority: 3,
		ECNMinKB:    256,
		ECNMaxKB:    2048,
		HeadroomKB:  512,
		MTU:         9100,
	}

	makeLeaf := func(id string, rack string, canary bool, octet byte) fabric.Switch {
		rackHandle := rack1
		switch rack {
		case "rack-h200-00":
			rackHandle = rack0
		case "rack-h200-02":
			rackHandle = rack2
		}
		loop := netip.AddrFrom4([4]byte{10, 248, 0, octet})
		vtep := netip.AddrFrom4([4]byte{10, 248, 1, octet})
		return fabric.Switch{
			ID:           id,
			Tier:         fabric.TierLeaf,
			Pod:          podA,
			Rack:         rackHandle,
			Canary:       canary,
			LoopbackAddr: loop,
			VTEPAddr:     vtep,
			UnderlayPrefixes: []netip.Prefix{
				netip.PrefixFrom(netip.AddrFrom4([4]byte{10, 249, octet, 0}), 24),
				netip.MustParsePrefix("fd00:64:10" + string('0'+octet) + "::/64"),
			},
			VNIs: []fabric.EVPNVNI{
				{
					VNI:            10100,
					VLANID:         100,
					Name:           "gpu-rdma-rail",
					RouteTarget:    "65000:10100",
					AnycastGateway: netip.PrefixFrom(netip.AddrFrom4([4]byte{10, 249, octet, 1}), 24),
				},
			},
			BGP: fabric.BGPConfig{
				LocalASN: 65100 + uint32(octet),
				RouterID: loop,
				Peers: []fabric.BGPPeer{
					{
						PeerAddr:    netip.AddrFrom4([4]byte{10, 250, 0, 1}),
						PeerASN:     65010,
						EVPNEnabled: true,
						BFDEnabled:  true,
					},
				},
			},
			RoCEv2: roce,
		}
	}

	spineLoop := netip.MustParseAddr("10.250.0.1")
	spine := fabric.Switch{
		ID:           "spine-pod-a-01",
		Tier:         fabric.TierSpine,
		Pod:          podA,
		LoopbackAddr: spineLoop,
		UnderlayPrefixes: []netip.Prefix{
			netip.MustParsePrefix("10.250.0.0/24"),
		},
		BGP: fabric.BGPConfig{
			LocalASN: 65010,
			RouterID: spineLoop,
			Peers: []fabric.BGPPeer{
				{
					PeerAddr:    netip.MustParseAddr("10.251.0.1"),
					PeerASN:     65000,
					EVPNEnabled: true,
					BFDEnabled:  true,
				},
			},
		},
		RoCEv2: roce,
	}

	superSpineLoop := netip.MustParseAddr("10.251.0.1")
	superSpine := fabric.Switch{
		ID:           "superspine-core-01",
		Tier:         fabric.TierSuperSpine,
		Pod:          podA,
		LoopbackAddr: superSpineLoop,
		UnderlayPrefixes: []netip.Prefix{
			netip.MustParsePrefix("10.251.0.0/24"),
		},
		BGP: fabric.BGPConfig{
			LocalASN: 65000,
			RouterID: superSpineLoop,
		},
		RoCEv2: roce,
	}

	return fabric.Intent{
		FabricID: "nebius-eu-north1-gpu-fabric",
		Revision: 1,
		Switches: []fabric.Switch{
			makeLeaf("leaf-canary-00", "rack-h200-00", true, 1),
			makeLeaf("leaf-rack-01", "rack-h200-01", false, 2),
			makeLeaf("leaf-rack-02", "rack-h200-02", false, 3),
			spine,
			superSpine,
		},
	}
}

func sampleIntent(t *testing.T) fabric.Intent {
	t.Helper()
	return buildThreeTierIntent()
}

func TestDiffIntent_DeterministicWavesAndIdempotence(t *testing.T) {
	t.Parallel()

	base := sampleIntent(t)

	// Reversing slice order must produce an empty idempotent diff.
	shuffled := fabric.Intent{
		FabricID: base.FabricID,
		Revision: base.Revision,
		Switches: slices.Clone(base.Switches),
	}
	slices.Reverse(shuffled.Switches)
	shuffled.Switches[0] = shuffled.Switches[0].Clone()
	slices.Reverse(shuffled.Switches[0].UnderlayPrefixes)
	if plan := fabric.DiffIntent(base, shuffled); !plan.IsEmpty() {
		t.Fatalf("DiffIntent(base, shuffled) = %d changes, want empty plan", len(plan.Changes))
	}

	tests := []struct {
		name      string
		current   fabric.Intent
		mutate    func(desired *fabric.Intent)
		wantOrder []string
		wantWaves []fabric.Wave
	}{
		{
			name:    "day0_3tier_orders_canary_rack_and_full_fabric",
			current: fabric.Intent{FabricID: base.FabricID, Revision: 0},
			mutate:  func(*fabric.Intent) {},
			wantOrder: []string{
				"create:leaf-canary-00",
				"create:leaf-rack-01",
				"create:leaf-rack-02",
				"create:spine-pod-a-01",
				"create:superspine-core-01",
			},
			wantWaves: []fabric.Wave{
				fabric.Canary,
				fabric.RackWave,
				fabric.RackWave,
				fabric.FullFabric,
				fabric.FullFabric,
			},
		},
		{
			name:    "dayN_evpn_update_and_leaf_decommission",
			current: base,
			mutate: func(desired *fabric.Intent) {
				desired.Revision = 2
				desired.Switches[0].RoCEv2.ECNMinKB = 128
				desired.Switches[3].BGP.LocalASN = 65011
				desired.Switches = slices.Delete(desired.Switches, 2, 3) // retire leaf-rack-02
			},
			wantOrder: []string{
				"update:leaf-canary-00",
				"update:spine-pod-a-01",
				"decommission:leaf-rack-02",
			},
			wantWaves: []fabric.Wave{
				fabric.Canary,
				fabric.FullFabric,
				fabric.FullFabric,
			},
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()
			desired := fabric.Intent{
				FabricID: base.FabricID,
				Revision: base.Revision,
				Switches: make([]fabric.Switch, len(base.Switches)),
			}
			for i, sw := range base.Switches {
				desired.Switches[i] = sw.Clone()
			}
			tc.mutate(&desired)

			plan := fabric.DiffIntent(tc.current, desired)
			gotOrder := make([]string, len(plan.Changes))
			gotWaves := make([]fabric.Wave, len(plan.Changes))
			for i, ch := range plan.Changes {
				gotOrder[i] = string(ch.Action) + ":" + ch.SwitchID
				gotWaves[i] = ch.Wave
			}
			if !slices.Equal(gotOrder, tc.wantOrder) {
				t.Errorf("DiffIntent() order = %v, want %v", gotOrder, tc.wantOrder)
			}
			if !slices.Equal(gotWaves, tc.wantWaves) {
				t.Errorf("DiffIntent() waves = %v, want %v", gotWaves, tc.wantWaves)
			}
		})
	}
}

func TestIntentRootConfinement_SaveLoadAndTraversalRejection(t *testing.T) {
	t.Parallel()

	rootDir := t.TempDir()
	subDir := filepath.Join(rootDir, "manifests")
	if err := os.MkdirAll(subDir, 0o750); err != nil {
		t.Fatalf("MkdirAll() error: %v", err)
	}

	intent := sampleIntent(t)
	// Supply non-canonical host bits to verify UnmarshalIntent masks prefixes.
	intent.Switches[0].UnderlayPrefixes[0] = netip.MustParsePrefix("10.249.1.77/24")

	if err := fabric.SaveIntentToRoot(rootDir, "manifests/pod-a.json", intent); err != nil {
		t.Fatalf("SaveIntentToRoot() unexpected error: %v", err)
	}

	loaded, err := fabric.LoadIntentFromRoot(rootDir, "manifests/pod-a.json")
	if err != nil {
		t.Fatalf("LoadIntentFromRoot() unexpected error: %v", err)
	}
	if got, want := loaded.Switches[0].UnderlayPrefixes[0], netip.MustParsePrefix("10.249.1.0/24"); got != want {
		t.Errorf("loaded masked prefix = %v, want %v", got, want)
	}
	if got, want := loaded.Switches[0].Pod, fabric.InternLabel("eu-north1-pod-a"); got != want {
		t.Errorf("loaded interned Pod = %v, want %v", got, want)
	}

	rawA, err := fabric.MarshalIntent(loaded)
	if err != nil {
		t.Fatalf("MarshalIntent() error: %v", err)
	}
	rawB, err := fabric.MarshalIntent(loaded)
	if err != nil {
		t.Fatalf("MarshalIntent() second call error: %v", err)
	}
	if !bytes.Equal(rawA, rawB) {
		t.Error("MarshalIntent() produced non-deterministic bytes")
	}

	outsideFile := filepath.Join(t.TempDir(), "escape.json")
	if err := os.WriteFile(outsideFile, rawA, 0o600); err != nil {
		t.Fatalf("WriteFile() error: %v", err)
	}
	escapeLink := filepath.Join(rootDir, "escape-link.json")
	if err := os.Symlink(outsideFile, escapeLink); err != nil {
		t.Fatalf("Symlink() error: %v", err)
	}

	traversalPaths := []string{
		"../outside.json",
		"/etc/passwd",
		"escape-link.json",
	}
	for _, badPath := range traversalPaths {
		if _, err := fabric.LoadIntentFromRoot(rootDir, badPath); err == nil {
			t.Errorf("LoadIntentFromRoot(%q) = nil, want os.Root confinement error", badPath)
		}
		if err := fabric.SaveIntentToRoot(rootDir, badPath, loaded); err == nil {
			t.Errorf("SaveIntentToRoot(%q) = nil, want os.Root confinement error", badPath)
		}
	}

	invalidPayloads := []struct {
		name string
		raw  string
	}{
		{name: "unknown_field", raw: `{"fabricID":"f","revision":1,"rogue":true}`},
		{name: "empty_fabric_id", raw: `{"fabricID":"","revision":1}`},
		{name: "bad_tier", raw: `{"fabricID":"f","switches":[{"id":"s1","tier":"tor","loopbackAddr":"10.0.0.1"}]}`},
		{name: "duplicate_switch", raw: `{"fabricID":"f","switches":[{"id":"s1","tier":"leaf","loopbackAddr":"10.0.0.1"},{"id":"s1","tier":"leaf","loopbackAddr":"10.0.0.2"}]}`},
	}
	for _, tc := range invalidPayloads {
		t.Run(tc.name, func(t *testing.T) {
			if _, err := fabric.UnmarshalIntent([]byte(tc.raw)); !errors.Is(err, fabric.ErrInvalidIntent) {
				t.Errorf("UnmarshalIntent(%s) error = %v, want ErrInvalidIntent", tc.name, err)
			}
		})
	}
}

func TestEngineExecute_WavesRollbackAndSynctest(t *testing.T) {
	t.Run("validation_errors_and_empty_plan", func(t *testing.T) {
		sim := fabric.NewSimulatedFabric(sampleIntent(t))
		if _, err := fabric.NewEngine(nil, sim, fabric.DefaultRolloutConfig()); err == nil {
			t.Error("NewEngine(nil applier) = nil, want error")
		}
		if _, err := fabric.NewEngine(sim, nil, fabric.DefaultRolloutConfig()); err == nil {
			t.Error("NewEngine(nil gate) = nil, want error")
		}
		if _, err := fabric.NewEngine(sim, sim, fabric.RolloutConfig{MaxConcurrency: new(0)}); err == nil {
			t.Error("NewEngine(MaxConcurrency=0) = nil, want error")
		}
		if _, err := fabric.NewEngine(sim, sim, fabric.RolloutConfig{MaxPFCStorms: new(-1)}); err == nil {
			t.Error("NewEngine(MaxPFCStorms=-1) = nil, want error")
		}

		eng, err := fabric.NewEngine(sim, sim, fabric.RolloutConfig{})
		if err != nil {
			t.Fatalf("NewEngine() unexpected error: %v", err)
		}
		summary, err := eng.Execute(t.Context(), fabric.Plan{FabricID: "empty"})
		if err != nil {
			t.Fatalf("Execute(empty) unexpected error: %v", err)
		}
		if summary.RolloutID == uuid.Nil() {
			t.Error("Execute(empty) RolloutID = Nil, want UUIDv7")
		}
	})

	t.Run("healthy_3wave_rollout_inside_synctest_bubble", func(t *testing.T) {
		synctest.Test(t, func(t *testing.T) {
			current := sampleIntent(t)
			desired := sampleIntent(t)
			desired.Revision = 2
			for i := range desired.Switches {
				desired.Switches[i].RoCEv2.HeadroomKB = 1024
			}

			sim := fabric.NewSimulatedFabric(current)
			sim.SetApplyDelay(20 * time.Millisecond)
			eng, err := fabric.NewEngine(sim, sim, fabric.RolloutConfig{
				MaxConcurrency:  new(2),
				MaxECNMarkRatio: new(0.02),
				WaveSoak:        new(10 * time.Second),
			})
			if err != nil {
				t.Fatalf("NewEngine() error: %v", err)
			}

			start := time.Now()
			plan := fabric.DiffIntent(current, desired)
			summary, err := eng.Execute(t.Context(), plan)
			if err != nil {
				t.Fatalf("Execute() unexpected error: %v", err)
			}
			if got, wantMin := time.Since(start), 30*time.Second; got < wantMin {
				t.Errorf("virtual elapsed = %v, want >= %v", got, wantMin)
			}

			wantWaves := []fabric.Wave{fabric.Canary, fabric.RackWave, fabric.FullFabric}
			if !slices.Equal(summary.CompletedWaves, wantWaves) {
				t.Errorf("CompletedWaves = %v, want %v", summary.CompletedWaves, wantWaves)
			}
			if got, want := summary.AppliedCount, 5; got != want {
				t.Errorf("AppliedCount = %d, want %d", got, want)
			}
			if drift := fabric.DetectDrift(desired, sim.Snapshot(desired.FabricID, desired.Revision)); drift.HasDrift() {
				t.Errorf("post-rollout drift = %+v, want none", drift.Findings)
			}
		})
	})

	t.Run("rack_wave_pfc_storm_rolls_back_in_reverse_and_exposes_rollback_error", func(t *testing.T) {
		synctest.Test(t, func(t *testing.T) {
			current := sampleIntent(t)
			desired := sampleIntent(t)
			desired.Revision = 3
			for i := range desired.Switches {
				desired.Switches[i].RoCEv2.MTU = 9216
			}
			// Also add a new canary leaf to verify ActionCreate removal on rollback.
			newCanary := desired.Switches[0].Clone()
			newCanary.ID = "leaf-canary-99"
			newCanary.LoopbackAddr = netip.MustParseAddr("10.248.0.99")
			desired.Switches = append(desired.Switches, newCanary)

			sim := fabric.NewSimulatedFabric(current)
			sim.SetWaveTelemetry(fabric.RackWave, fabric.WaveTelemetry{
				PFCStormCount: 2,
				ECNMarkRatio:  0.08,
				P99RTTMicros:  45.0,
			})

			eng, err := fabric.NewEngine(sim, sim, fabric.RolloutConfig{
				MaxConcurrency: new(2),
				MaxPFCStorms:   new(0),
				WaveSoak:       new(5 * time.Second),
			})
			if err != nil {
				t.Fatalf("NewEngine() error: %v", err)
			}

			_, err = eng.Execute(t.Context(), fabric.DiffIntent(current, desired))
			if !errors.Is(err, fabric.ErrRolloutRolledBack) {
				t.Fatalf("errors.Is(%v, ErrRolloutRolledBack) = false, want true", err)
			}

			rbErr, ok := errors.AsType[*fabric.RollbackError](err)
			if !ok {
				t.Fatalf("errors.AsType[*RollbackError](%v) = false, want true", err)
			}
			if msg := rbErr.Error(); msg == "" {
				t.Error("RollbackError.Error() = empty, want diagnostic string")
			}
			if got, want := rbErr.FailedWave, fabric.RackWave; got != want {
				t.Errorf("FailedWave = %q, want %q", got, want)
			}
			if want := []fabric.Wave{fabric.Canary}; !slices.Equal(rbErr.CompletedWaves, want) {
				t.Errorf("CompletedWaves = %v, want %v", rbErr.CompletedWaves, want)
			}

			wantReverted := []string{"leaf-rack-02", "leaf-rack-01", "leaf-canary-00", "leaf-canary-99"}
			if !slices.Equal(rbErr.RolledBackIDs, wantReverted) {
				t.Errorf("RolledBackIDs = %v, want %v", rbErr.RolledBackIDs, wantReverted)
			}
			if slices.Contains(sim.ApplyOrder(), "spine-pod-a-01") {
				t.Errorf("spine-pod-a-01 was mutated despite RackWave failure: %v", sim.ApplyOrder())
			}

			if drift := fabric.DetectDrift(current, sim.Snapshot(current.FabricID, current.Revision)); drift.HasDrift() {
				t.Errorf("post-rollback fleet has drift: %+v", drift.Findings)
			}
		})
	})

	t.Run("apply_failure_and_restore_error_propagate_via_unwrap", func(t *testing.T) {
		current := sampleIntent(t)
		desired := sampleIntent(t)
		desired.Revision = 4
		for i := range desired.Switches {
			desired.Switches[i].RoCEv2.ECNMaxKB = 4096
		}

		sim := fabric.NewSimulatedFabric(current)
		applyBoom := errors.New("gnmi rpc reset")
		restoreBoom := errors.New("ssh management unreachable")
		sim.SetApplyError("leaf-rack-02", applyBoom)
		sim.SetRestoreError("leaf-canary-00", restoreBoom)

		eng, err := fabric.NewEngine(sim, sim, fabric.DefaultRolloutConfig())
		if err != nil {
			t.Fatalf("NewEngine() error: %v", err)
		}

		_, err = eng.Execute(t.Context(), fabric.DiffIntent(current, desired))
		if err == nil || err.Error() == "" {
			t.Fatalf("Execute() err = %v, want non-empty RollbackError", err)
		}
		if !errors.Is(err, applyBoom) {
			t.Errorf("errors.Is(err, applyBoom) = false, want true (err=%v)", err)
		}
		if !errors.Is(err, restoreBoom) {
			t.Errorf("errors.Is(err, restoreBoom) = false, want true (err=%v)", err)
		}
	})

	t.Run("ecn_bgp_rtt_and_gate_error_guardrails_abort_wave", func(t *testing.T) {
		cases := []struct {
			name      string
			telemetry fabric.WaveTelemetry
			waveErr   error
		}{
			{name: "ecn_spike", telemetry: fabric.WaveTelemetry{ECNMarkRatio: 0.09}},
			{name: "bgp_flaps", telemetry: fabric.WaveTelemetry{BGPFlapCount: 3}},
			{name: "high_rtt", telemetry: fabric.WaveTelemetry{P99RTTMicros: 99.0}},
			{name: "gate_error", waveErr: errors.New("telemetry collector unreachable")},
		}
		for _, tc := range cases {
			t.Run(tc.name, func(t *testing.T) {
				current := sampleIntent(t)
				desired := sampleIntent(t)
				desired.Revision = 6
				desired.Switches[0].RoCEv2.HeadroomKB = 768

				sim := fabric.NewSimulatedFabric(current)
				sim.SetWaveTelemetry(fabric.Canary, tc.telemetry)
				if tc.waveErr != nil {
					sim.SetWaveError(fabric.Canary, tc.waveErr)
				}
				eng, err := fabric.NewEngine(sim, sim, fabric.DefaultRolloutConfig())
				if err != nil {
					t.Fatalf("NewEngine() error: %v", err)
				}
				if _, err := eng.Execute(t.Context(), fabric.DiffIntent(current, desired)); !errors.Is(err, fabric.ErrRolloutRolledBack) {
					t.Errorf("Execute(%s) err = %v, want ErrRolloutRolledBack", tc.name, err)
				}
			})
		}
	})

	t.Run("soak_context_cancellation_triggers_rollback", func(t *testing.T) {
		synctest.Test(t, func(t *testing.T) {
			current := sampleIntent(t)
			desired := sampleIntent(t)
			desired.Revision = 5
			desired.Switches[0].RoCEv2.ECNMinKB = 64

			sim := fabric.NewSimulatedFabric(current)
			eng, err := fabric.NewEngine(sim, sim, fabric.RolloutConfig{
				WaveSoak: new(30 * time.Second),
			})
			if err != nil {
				t.Fatalf("NewEngine() error: %v", err)
			}

			ctx, cancel := context.WithTimeout(t.Context(), 5*time.Second)
			defer cancel()

			_, err = eng.Execute(ctx, fabric.DiffIntent(current, desired))
			rbErr, ok := errors.AsType[*fabric.RollbackError](err)
			if !ok {
				t.Fatalf("errors.AsType[*RollbackError](%v) = false, want true", err)
			}
			if !errors.Is(rbErr, context.DeadlineExceeded) {
				t.Errorf("errors.Is(rbErr, DeadlineExceeded) = false, want true")
			}
			if want := []string{"leaf-canary-00"}; !slices.Equal(rbErr.RolledBackIDs, want) {
				t.Errorf("RolledBackIDs = %v, want %v", rbErr.RolledBackIDs, want)
			}
		})
	})
}

func TestDetectDrift_CategoriesAndSupernetContainment(t *testing.T) {
	t.Parallel()

	desired := sampleIntent(t)
	supernetV4 := netip.MustParsePrefix("10.248.0.0/14")
	supernetV6 := netip.MustParsePrefix("fd00:64::/32")

	for i := range desired.Switches {
		if !fabric.ValidateSupernetContainment(supernetV4, supernetV6, &desired.Switches[i]) {
			t.Errorf("ValidateSupernetContainment(%s) = false, want true", desired.Switches[i].ID)
		}
	}

	outOfBounds := desired.Switches[0].Clone()
	outOfBounds.VTEPAddr = netip.MustParseAddr("192.168.10.5")
	if fabric.ValidateSupernetContainment(supernetV4, supernetV6, &outOfBounds) {
		t.Error("ValidateSupernetContainment(out-of-supernet VTEP) = true, want false")
	}

	observed := sampleIntent(t)
	observed.Switches[0].VNIs[0].RouteTarget = "65000:99999"
	observed.Switches[1].RoCEv2.MTU = 1500
	observed.Switches[2].BGP.LocalASN = 65999
	observed.Switches[3].LoopbackAddr = netip.MustParseAddr("10.250.9.9")
	observed.Switches = slices.Delete(observed.Switches, 4, 5) // drop superspine-core-01
	rogue := desired.Switches[0].Clone()
	rogue.ID = "leaf-rogue-88"
	observed.Switches = append(observed.Switches, rogue)

	report := fabric.DetectDrift(desired, observed)
	if !report.HasDrift() {
		t.Fatal("DetectDrift() HasDrift = false, want true")
	}

	gotKinds := make([]string, len(report.Findings))
	for i, f := range report.Findings {
		gotKinds[i] = f.SwitchID + ":" + string(f.Kind)
	}
	wantKinds := []string{
		"leaf-canary-00:evpn",
		"leaf-rack-01:rocev2",
		"leaf-rack-02:bgp",
		"leaf-rogue-88:switch",
		"spine-pod-a-01:addressing",
		"superspine-core-01:switch",
	}
	if !slices.Equal(gotKinds, wantKinds) {
		t.Errorf("DetectDrift() findings = %v, want %v", gotKinds, wantKinds)
	}

	sim := fabric.NewSimulatedFabric(desired)
	if sim.MutateSwitch("missing-switch", func(*fabric.Switch) {}) {
		t.Error("MutateSwitch(missing) = true, want false")
	}
	if !sim.MutateSwitch("leaf-canary-00", func(sw *fabric.Switch) {
		sw.VTEPAddr = netip.MustParseAddr("10.248.1.200")
		sw.UnderlayPrefixes = []netip.Prefix{netip.MustParsePrefix("10.249.200.0/24")}
		sw.VNIs = []fabric.EVPNVNI{{VNI: 20200, VLANID: 200, Name: "extra-vni", RouteTarget: "65000:20200"}}
	}) {
		t.Error("MutateSwitch(leaf-canary-00) = false, want true")
	}
	if !fabric.DetectDrift(desired, sim.Snapshot(desired.FabricID, desired.Revision)).HasDrift() {
		t.Error("DetectDrift(mutated sim) = false, want true")
	}
}

func BenchmarkDiffIntent(b *testing.B) {
	current := buildThreeTierIntent()
	desired := buildThreeTierIntent()
	desired.Revision = 2
	desired.Switches[0].RoCEv2.HeadroomKB = 1024
	desired.Switches[3].BGP.LocalASN = 65012

	b.ReportAllocs()
	for b.Loop() {
		plan := fabric.DiffIntent(current, desired)
		if len(plan.Changes) != 2 {
			b.Fatalf("len(plan.Changes) = %d, want 2", len(plan.Changes))
		}
	}
}

func BenchmarkDetectDriftClean(b *testing.B) {
	desired := buildThreeTierIntent()
	observed := buildThreeTierIntent()
	supernetV4 := netip.MustParsePrefix("10.248.0.0/14")
	supernetV6 := netip.MustParsePrefix("fd00:64::/32")

	b.ReportAllocs()
	for b.Loop() {
		for i := range desired.Switches {
			if !fabric.ValidateSupernetContainment(supernetV4, supernetV6, &desired.Switches[i]) {
				b.Fatal("containment failed")
			}
		}
		if report := fabric.DetectDrift(desired, observed); report.HasDrift() {
			b.Fatal("unexpected drift")
		}
	}
}
