package fabric

import (
	"cmp"
	"context"
	"fmt"
	"slices"
	"sync"
	"time"
)

// DriftKind categorizes an out-of-band discrepancy between desired and observed fabric state.
type DriftKind string

const (
	// DriftSwitch reports an unexpected or missing switch in observed state.
	DriftSwitch DriftKind = "switch"
	// DriftAddressing reports a loopback, VTEP, or underlay prefix discrepancy.
	DriftAddressing DriftKind = "addressing"
	// DriftEVPN reports a missing, unexpected, or mutated BGP EVPN VNI definition.
	DriftEVPN DriftKind = "evpn"
	// DriftBGP reports an autonomous system, router ID, or neighbor discrepancy.
	DriftBGP DriftKind = "bgp"
	// DriftRoCEv2 reports an out-of-band MTU, PFC priority, or ECN watermark drift.
	DriftRoCEv2 DriftKind = "rocev2"
)

// DriftFinding describes one deterministic out-of-band configuration discrepancy.
type DriftFinding struct {
	SwitchID string    `json:"switchID"`
	Kind     DriftKind `json:"kind"`
	Resource string    `json:"resource"`
	Expected string    `json:"expected"`
	Observed string    `json:"observed"`
}

// DriftReport summarizes all discrepancies detected between desired and observed Intent.
type DriftReport struct {
	FabricID string         `json:"fabricID"`
	Findings []DriftFinding `json:"findings,omitzero"`
}

// HasDrift reports whether r contains at least one DriftFinding.
func (r DriftReport) HasDrift() bool {
	return len(r.Findings) > 0
}

// DetectDrift compares desired against observed across switches, netip addresses/prefixes,
// EVPN VNIs, BGP peers, and RoCEv2 profiles, completing in zero allocations when clean.
func DetectDrift(desired, observed Intent) DriftReport {
	var findings []DriftFinding

	for i := range desired.Switches {
		dsw := &desired.Switches[i]
		osw := lookupSwitch(observed.Switches, dsw.ID)
		if osw == nil {
			findings = append(findings, DriftFinding{
				SwitchID: dsw.ID,
				Kind:     DriftSwitch,
				Resource: "switch",
				Expected: "present",
				Observed: "missing",
			})
			continue
		}
		findings = compareSwitchState(findings, dsw, osw)
	}

	for i := range observed.Switches {
		osw := &observed.Switches[i]
		if lookupSwitch(desired.Switches, osw.ID) == nil {
			findings = append(findings, DriftFinding{
				SwitchID: osw.ID,
				Kind:     DriftSwitch,
				Resource: "switch",
				Expected: "absent",
				Observed: "present",
			})
		}
	}

	if len(findings) > 1 {
		slices.SortFunc(findings, func(a, b DriftFinding) int {
			return cmp.Or(
				cmp.Compare(a.SwitchID, b.SwitchID),
				cmp.Compare(a.Kind, b.Kind),
				cmp.Compare(a.Resource, b.Resource),
			)
		})
	}

	return DriftReport{
		FabricID: desired.FabricID,
		Findings: findings,
	}
}

func lookupSwitch(switches []Switch, id string) *Switch {
	for i := range switches {
		if switches[i].ID == id {
			return &switches[i]
		}
	}
	return nil
}

func compareSwitchState(findings []DriftFinding, dsw, osw *Switch) []DriftFinding {
	if dsw.LoopbackAddr != osw.LoopbackAddr {
		findings = append(findings, DriftFinding{
			SwitchID: dsw.ID,
			Kind:     DriftAddressing,
			Resource: "loopbackAddr",
			Expected: dsw.LoopbackAddr.String(),
			Observed: osw.LoopbackAddr.String(),
		})
	}
	if dsw.VTEPAddr != osw.VTEPAddr {
		findings = append(findings, DriftFinding{
			SwitchID: dsw.ID,
			Kind:     DriftAddressing,
			Resource: "vtepAddr",
			Expected: dsw.VTEPAddr.String(),
			Observed: osw.VTEPAddr.String(),
		})
	}
	for _, pfx := range dsw.UnderlayPrefixes {
		if !slices.Contains(osw.UnderlayPrefixes, pfx) {
			findings = append(findings, DriftFinding{
				SwitchID: dsw.ID,
				Kind:     DriftAddressing,
				Resource: "underlayPrefix:" + pfx.String(),
				Expected: "advertised",
				Observed: "missing",
			})
		}
	}
	for _, pfx := range osw.UnderlayPrefixes {
		if !slices.Contains(dsw.UnderlayPrefixes, pfx) {
			findings = append(findings, DriftFinding{
				SwitchID: dsw.ID,
				Kind:     DriftAddressing,
				Resource: "underlayPrefix:" + pfx.String(),
				Expected: "absent",
				Observed: "advertised",
			})
		}
	}

	findings = compareVNIs(findings, dsw, osw)

	if dsw.BGP.LocalASN != osw.BGP.LocalASN || dsw.BGP.RouterID != osw.BGP.RouterID || !slices.Equal(dsw.BGP.Peers, osw.BGP.Peers) {
		findings = append(findings, DriftFinding{
			SwitchID: dsw.ID,
			Kind:     DriftBGP,
			Resource: "bgp",
			Expected: fmt.Sprintf("asn=%d,routerID=%s,peers=%d", dsw.BGP.LocalASN, dsw.BGP.RouterID, len(dsw.BGP.Peers)),
			Observed: fmt.Sprintf("asn=%d,routerID=%s,peers=%d", osw.BGP.LocalASN, osw.BGP.RouterID, len(osw.BGP.Peers)),
		})
	}

	if dsw.RoCEv2 != osw.RoCEv2 {
		findings = append(findings, DriftFinding{
			SwitchID: dsw.ID,
			Kind:     DriftRoCEv2,
			Resource: "rocev2",
			Expected: formatRoCEv2(dsw.RoCEv2),
			Observed: formatRoCEv2(osw.RoCEv2),
		})
	}

	return findings
}

func compareVNIs(findings []DriftFinding, dsw, osw *Switch) []DriftFinding {
	for i := range dsw.VNIs {
		dv := &dsw.VNIs[i]
		ov := lookupVNI(osw.VNIs, dv.VNI)
		if ov == nil {
			findings = append(findings, DriftFinding{
				SwitchID: dsw.ID,
				Kind:     DriftEVPN,
				Resource: fmt.Sprintf("vni:%d", dv.VNI),
				Expected: dv.Name,
				Observed: "missing",
			})
			continue
		}
		if *dv != *ov {
			findings = append(findings, DriftFinding{
				SwitchID: dsw.ID,
				Kind:     DriftEVPN,
				Resource: fmt.Sprintf("vni:%d", dv.VNI),
				Expected: fmt.Sprintf("vlan=%d,name=%s,rt=%s,gw=%s", dv.VLANID, dv.Name, dv.RouteTarget, dv.AnycastGateway),
				Observed: fmt.Sprintf("vlan=%d,name=%s,rt=%s,gw=%s", ov.VLANID, ov.Name, ov.RouteTarget, ov.AnycastGateway),
			})
		}
	}
	for i := range osw.VNIs {
		ov := &osw.VNIs[i]
		if lookupVNI(dsw.VNIs, ov.VNI) == nil {
			findings = append(findings, DriftFinding{
				SwitchID: dsw.ID,
				Kind:     DriftEVPN,
				Resource: fmt.Sprintf("vni:%d", ov.VNI),
				Expected: "absent",
				Observed: ov.Name,
			})
		}
	}
	return findings
}

func lookupVNI(vnis []EVPNVNI, vni uint32) *EVPNVNI {
	for i := range vnis {
		if vnis[i].VNI == vni {
			return &vnis[i]
		}
	}
	return nil
}

func formatRoCEv2(p RoCEv2Profile) string {
	return fmt.Sprintf("pfc=%d,ecn=%d..%dKB,headroom=%dKB,mtu=%d", p.PFCPriority, p.ECNMinKB, p.ECNMaxKB, p.HeadroomKB, p.MTU)
}

// SimulatedFabric provides a concurrency-safe in-memory Applier and HealthGate
// for deterministic rollout testing and CLI demonstrations.
type SimulatedFabric struct {
	mu            sync.Mutex
	switches      map[string]Switch
	applyOrder    []string
	restoreOrder  []string
	applyDelay    time.Duration
	waveTelemetry map[Wave]WaveTelemetry
	waveErrors    map[Wave]error
	applyErrors   map[string]error
	restoreErrors map[string]error
}

// NewSimulatedFabric initializes an in-memory GPU switch fleet from initial.
func NewSimulatedFabric(initial Intent) *SimulatedFabric {
	swMap := make(map[string]Switch, len(initial.Switches))
	for _, sw := range initial.Switches {
		swMap[sw.ID] = sw.Clone()
	}
	return &SimulatedFabric{
		switches:      swMap,
		waveTelemetry: make(map[Wave]WaveTelemetry),
		waveErrors:    make(map[Wave]error),
		applyErrors:   make(map[string]error),
		restoreErrors: make(map[string]error),
	}
}

// SetApplyDelay configures optional virtual or wall-clock per-switch apply latency.
func (f *SimulatedFabric) SetApplyDelay(d time.Duration) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.applyDelay = d
}

// SetWaveTelemetry overrides the WaveTelemetry returned by CheckWave for wave.
func (f *SimulatedFabric) SetWaveTelemetry(wave Wave, telemetry WaveTelemetry) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.waveTelemetry[wave] = telemetry
}

// SetWaveError configures CheckWave to fail with err on wave.
func (f *SimulatedFabric) SetWaveError(wave Wave, err error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.waveErrors[wave] = err
}

// SetApplyError injects an Apply error for switchID.
func (f *SimulatedFabric) SetApplyError(switchID string, err error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.applyErrors[switchID] = err
}

// SetRestoreError injects a Restore error for switchID.
func (f *SimulatedFabric) SetRestoreError(switchID string, err error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.restoreErrors[switchID] = err
}

// Apply mutates the simulated switch state according to change.
func (f *SimulatedFabric) Apply(ctx context.Context, change SwitchChange) error {
	f.mu.Lock()
	delay := f.applyDelay
	injectedErr := f.applyErrors[change.SwitchID]
	f.mu.Unlock()

	if err := waitSoak(ctx, delay); err != nil {
		return err
	}
	if injectedErr != nil {
		return injectedErr
	}

	f.mu.Lock()
	defer f.mu.Unlock()
	f.applyOrder = append(f.applyOrder, change.SwitchID)
	switch change.Action {
	case ActionCreate, ActionUpdate:
		if change.After != nil {
			f.switches[change.SwitchID] = change.After.Clone()
		}
	case ActionDecommission:
		delete(f.switches, change.SwitchID)
	}
	return nil
}

// Restore reverts snapshot or removes a newly created switch during automatic rollback.
func (f *SimulatedFabric) Restore(_ context.Context, snapshot Switch, removeCreated bool) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	if err := f.restoreErrors[snapshot.ID]; err != nil {
		return err
	}
	f.restoreOrder = append(f.restoreOrder, snapshot.ID)
	if removeCreated {
		delete(f.switches, snapshot.ID)
		return nil
	}
	f.switches[snapshot.ID] = snapshot.Clone()
	return nil
}

// CheckWave returns the configured WaveTelemetry or healthy defaults for wave.
func (f *SimulatedFabric) CheckWave(ctx context.Context, _ string, wave Wave, _ []string) (WaveTelemetry, error) {
	if err := ctx.Err(); err != nil {
		return WaveTelemetry{}, err
	}
	f.mu.Lock()
	defer f.mu.Unlock()
	if err := f.waveErrors[wave]; err != nil {
		return f.waveTelemetry[wave], err
	}
	if t, ok := f.waveTelemetry[wave]; ok {
		return t, nil
	}
	return WaveTelemetry{P99RTTMicros: 7.5}, nil
}

// MutateSwitch applies an out-of-band break-glass edit to switchID for drift testing.
func (f *SimulatedFabric) MutateSwitch(switchID string, mutate func(sw *Switch)) bool {
	f.mu.Lock()
	defer f.mu.Unlock()
	sw, ok := f.switches[switchID]
	if !ok {
		return false
	}
	cloned := sw.Clone()
	mutate(&cloned)
	f.switches[switchID] = cloned
	return true
}

// Snapshot exports the current simulated fleet state as a deterministic Intent.
func (f *SimulatedFabric) Snapshot(fabricID string, revision uint64) Intent {
	f.mu.Lock()
	out := make([]Switch, 0, len(f.switches))
	for _, sw := range f.switches {
		out = append(out, sw.Clone())
	}
	f.mu.Unlock()

	slices.SortFunc(out, func(a, b Switch) int {
		return cmp.Compare(a.ID, b.ID)
	})
	return Intent{
		FabricID: fabricID,
		Revision: revision,
		Switches: out,
	}
}

// ApplyOrder returns a copy of the switch IDs mutated via Apply.
func (f *SimulatedFabric) ApplyOrder() []string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return slices.Clone(f.applyOrder)
}
