// Command fabric_rollout_demo runs a deterministic Nebius 3-tier RoCEv2 and BGP
// EVPN GPU fabric rollout showcase covering os.OpenRoot manifest loading,
// Canary -> RackWave -> FullFabric execution, automatic rollback, and drift detection.
package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net/netip"
	"os"
	"strings"

	fabric "github.com/jamielapointe/lc_dsa_practice/examples/go/fabric_rollout"
)

func main() {
	if err := Run(context.Background(), os.Stdout); err != nil {
		fmt.Fprintf(os.Stderr, "fabric_rollout_demo failed: %v\n", err)
		os.Exit(1)
	}
}

// Run executes the deterministic GPU fabric rollout and rollback scenarios,
// writing structured verification lines to out.
func Run(ctx context.Context, out io.Writer) error {
	manifestDir, err := os.MkdirTemp("", "nebius-fabric-intent-*")
	if err != nil {
		return fmt.Errorf("create temp manifest dir: %w", err)
	}
	defer os.RemoveAll(manifestDir)

	day1, day2 := buildDemoIntents()
	if err := fabric.SaveIntentToRoot(manifestDir, "day1.json", day1); err != nil {
		return err
	}
	if err := fabric.SaveIntentToRoot(manifestDir, "day2.json", day2); err != nil {
		return err
	}

	loadedDay1, err := fabric.LoadIntentFromRoot(manifestDir, "day1.json")
	if err != nil {
		return err
	}
	loadedDay2, err := fabric.LoadIntentFromRoot(manifestDir, "day2.json")
	if err != nil {
		return err
	}

	supernetV4 := netip.MustParsePrefix("10.248.0.0/14")
	supernetV6 := netip.MustParsePrefix("fd00:64::/32")
	for i := range loadedDay2.Switches {
		if !fabric.ValidateSupernetContainment(supernetV4, supernetV6, &loadedDay2.Switches[i]) {
			return fmt.Errorf("switch %s failed supernet containment", loadedDay2.Switches[i].ID)
		}
	}

	// Scenario 1: Healthy Canary -> RackWave -> FullFabric rollout.
	sim := fabric.NewSimulatedFabric(loadedDay1)
	engine, err := fabric.NewEngine(sim, sim, fabric.RolloutConfig{
		MaxConcurrency:  new(2),
		MaxPFCStorms:    new(0),
		MaxECNMarkRatio: new(0.01),
	})
	if err != nil {
		return err
	}

	plan := fabric.DiffIntent(loadedDay1, loadedDay2)
	summary, err := engine.Execute(ctx, plan)
	if err != nil {
		return fmt.Errorf("healthy rollout failed: %w", err)
	}
	postHealthy := sim.Snapshot(loadedDay2.FabricID, loadedDay2.Revision)
	cleanDrift := fabric.DetectDrift(loadedDay2, postHealthy)
	if cleanDrift.HasDrift() {
		return fmt.Errorf("unexpected post-rollout drift: %+v", cleanDrift.Findings)
	}

	waveNames := make([]string, len(summary.CompletedWaves))
	for i, w := range summary.CompletedWaves {
		waveNames[i] = string(w)
	}
	if _, err := fmt.Fprintf(
		out,
		"[GO_DEMO] demo=fabric_rollout scenario=healthy_rollout status=ok waves=%s ops=%d drift=%d\n",
		strings.Join(waveNames, ","),
		summary.AppliedCount,
		len(cleanDrift.Findings),
	); err != nil {
		return err
	}

	// Scenario 2: Day-3 RackWave RoCEv2 PFC storm -> automatic reverse rollback + OOB drift detection.
	day3 := buildDay3Intent(loadedDay2)
	sim.SetWaveTelemetry(fabric.RackWave, fabric.WaveTelemetry{
		PFCStormCount: 3,
		ECNMarkRatio:  0.05,
		P99RTTMicros:  62.0,
	})

	_, rolloutErr := engine.Execute(ctx, fabric.DiffIntent(loadedDay2, day3))
	rbErr, ok := errors.AsType[*fabric.RollbackError](rolloutErr)
	if !ok {
		return fmt.Errorf("expected *fabric.RollbackError, got %v", rolloutErr)
	}
	if revertDrift := fabric.DetectDrift(loadedDay2, sim.Snapshot(loadedDay2.FabricID, loadedDay2.Revision)); revertDrift.HasDrift() {
		return fmt.Errorf("fleet failed to converge back to day2 after rollback: %+v", revertDrift.Findings)
	}

	// Inject two break-glass out-of-band edits (MTU drop + rogue VNI RT) and detect drift.
	sim.MutateSwitch("leaf-canary-00", func(sw *fabric.Switch) {
		sw.RoCEv2.MTU = 1500
	})
	sim.MutateSwitch("leaf-rack-01", func(sw *fabric.Switch) {
		sw.VNIs[0].RouteTarget = "65000:99999"
	})
	driftReport := fabric.DetectDrift(loadedDay2, sim.Snapshot(loadedDay2.FabricID, loadedDay2.Revision))

	_, err = fmt.Fprintf(
		out,
		"[GO_DEMO] demo=fabric_rollout scenario=rollback_and_drift status=ok failed_wave=%s rolled_back=%d drift_findings=%d\n",
		rbErr.FailedWave,
		len(rbErr.RolledBackIDs),
		len(driftReport.Findings),
	)
	return err
}

func buildDemoIntents() (fabric.Intent, fabric.Intent) {
	pod := fabric.InternLabel("eu-north1-pod-a")
	roceDay1 := fabric.RoCEv2Profile{
		PFCPriority: 3,
		ECNMinKB:    256,
		ECNMaxKB:    2048,
		HeadroomKB:  512,
		MTU:         9100,
	}

	leaf := func(id, rack string, canary bool, idx byte) fabric.Switch {
		loop := netip.AddrFrom4([4]byte{10, 248, 0, idx})
		return fabric.Switch{
			ID:           id,
			Tier:         fabric.TierLeaf,
			Pod:          pod,
			Rack:         fabric.InternLabel(rack),
			Canary:       canary,
			LoopbackAddr: loop,
			VTEPAddr:     netip.AddrFrom4([4]byte{10, 248, 1, idx}),
			UnderlayPrefixes: []netip.Prefix{
				netip.PrefixFrom(netip.AddrFrom4([4]byte{10, 249, idx, 0}), 24),
			},
			VNIs: []fabric.EVPNVNI{
				{
					VNI:            10100,
					VLANID:         100,
					Name:           "gpu-rdma-east-west",
					RouteTarget:    "65000:10100",
					AnycastGateway: netip.PrefixFrom(netip.AddrFrom4([4]byte{10, 249, idx, 1}), 24),
				},
			},
			BGP: fabric.BGPConfig{
				LocalASN: 65100 + uint32(idx),
				RouterID: loop,
				Peers: []fabric.BGPPeer{
					{
						PeerAddr:    netip.MustParseAddr("10.250.0.1"),
						PeerASN:     65010,
						EVPNEnabled: true,
						BFDEnabled:  true,
					},
				},
			},
			RoCEv2: roceDay1,
		}
	}

	spine := fabric.Switch{
		ID:           "spine-pod-a-01",
		Tier:         fabric.TierSpine,
		Pod:          pod,
		LoopbackAddr: netip.MustParseAddr("10.250.0.1"),
		UnderlayPrefixes: []netip.Prefix{
			netip.MustParsePrefix("10.250.0.0/24"),
		},
		BGP: fabric.BGPConfig{
			LocalASN: 65010,
			RouterID: netip.MustParseAddr("10.250.0.1"),
		},
		RoCEv2: roceDay1,
	}

	superSpine := fabric.Switch{
		ID:           "superspine-core-01",
		Tier:         fabric.TierSuperSpine,
		Pod:          pod,
		LoopbackAddr: netip.MustParseAddr("10.251.0.1"),
		UnderlayPrefixes: []netip.Prefix{
			netip.MustParsePrefix("10.251.0.0/24"),
		},
		BGP: fabric.BGPConfig{
			LocalASN: 65000,
			RouterID: netip.MustParseAddr("10.251.0.1"),
		},
		RoCEv2: roceDay1,
	}

	day1 := fabric.Intent{
		FabricID: "nebius-h200-fabric-a",
		Revision: 1,
		Switches: []fabric.Switch{
			leaf("leaf-canary-00", "rack-00", true, 1),
			leaf("leaf-rack-01", "rack-01", false, 2),
			spine,
			superSpine,
		},
	}

	day2 := fabric.Intent{
		FabricID: day1.FabricID,
		Revision: 2,
		Switches: []fabric.Switch{
			leaf("leaf-canary-00", "rack-00", true, 1),
			leaf("leaf-rack-01", "rack-01", false, 2),
			leaf("leaf-rack-02", "rack-02", false, 3), // newly provisioned rack leaf
			spine.Clone(),
			superSpine.Clone(),
		},
	}
	// Tune lossless headroom across canary, rack-01, and pod spine (4 total ops: 1 Canary, 2 RackWave, 1 FullFabric).
	day2.Switches[0].RoCEv2.HeadroomKB = 1024
	day2.Switches[1].RoCEv2.HeadroomKB = 1024
	day2.Switches[3].RoCEv2.HeadroomKB = 1024

	return day1, day2
}

func buildDay3Intent(day2 fabric.Intent) fabric.Intent {
	day3 := fabric.Intent{
		FabricID: day2.FabricID,
		Revision: 3,
		Switches: make([]fabric.Switch, len(day2.Switches)),
	}
	for i, sw := range day2.Switches {
		day3.Switches[i] = sw.Clone()
		day3.Switches[i].RoCEv2.MTU = 9216
	}
	return day3
}
