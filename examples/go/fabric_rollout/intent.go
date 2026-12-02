// Package fabric models a Nebius 3-tier RoCEv2 and BGP EVPN GPU fabric control
// plane with confined os.Root manifest loading, deterministic intent diffing,
// staged Canary-to-FullFabric rollouts with automatic rollback, and drift detection.
package fabric

import (
	"cmp"
	"encoding/json/jsontext"
	"encoding/json/v2"
	"errors"
	"fmt"
	"net/netip"
	"os"
	"slices"
	"unique"
)

// ErrInvalidIntent reports that a decoded or constructed fabric Intent failed validation.
var ErrInvalidIntent = errors.New("fabric: invalid intent manifest")

// Tier classifies a switch tier in a 3-tier Clos GPU cluster fabric.
type Tier string

const (
	// TierLeaf identifies a rail-optimized top-of-rack GPU leaf switch.
	TierLeaf Tier = "leaf"
	// TierSpine identifies a pod spine switch interconnecting rail leaves.
	TierSpine Tier = "spine"
	// TierSuperSpine identifies a cluster aggregation switch interconnecting pods.
	TierSuperSpine Tier = "superspine"
)

// Wave identifies a blast-radius stage in a progressive GPU fabric rollout.
type Wave string

const (
	// Canary targets designated single-rail canary leaf switches first.
	Canary Wave = "canary"
	// RackWave expands leaf mutations across remaining GPU rack leaves.
	RackWave Wave = "rack_wave"
	// FullFabric completes mutations across pod spines, superspines, and decommissions.
	FullFabric Wave = "full_fabric"
)

// Action describes the configuration lifecycle operation applied to a switch.
type Action string

const (
	// ActionCreate provisions a new switch entering the fabric.
	ActionCreate Action = "create"
	// ActionUpdate mutates routing, EVPN, or RoCEv2 state on an active switch.
	ActionUpdate Action = "update"
	// ActionDecommission drains and removes a retired switch from the fabric.
	ActionDecommission Action = "decommission"
)

// InternLabel canonicalizes pod and rack topology strings via unique.Make so
// repeated equality checks across large GPU fabrics run in O(1) pointer comparisons.
func InternLabel(raw string) unique.Handle[string] {
	if raw == "" {
		return unique.Handle[string]{}
	}
	return unique.Make(raw)
}

// LabelValue returns the string underlying h, or the empty string for the zero Handle.
func LabelValue(h unique.Handle[string]) string {
	var zero unique.Handle[string]
	if h == zero {
		return ""
	}
	return h.Value()
}

// EVPNVNI defines an L2/L3 BGP EVPN virtual network instance on a GPU leaf switch.
type EVPNVNI struct {
	VNI            uint32       `json:"vni"`
	VLANID         uint16       `json:"vlanID"`
	Name           string       `json:"name"`
	RouteTarget    string       `json:"routeTarget"`
	AnycastGateway netip.Prefix `json:"anycastGateway,omitzero"`
}

// BGPPeer defines an underlay or EVPN eBGP neighbor session.
type BGPPeer struct {
	PeerAddr    netip.Addr `json:"peerAddr"`
	PeerASN     uint32     `json:"peerASN"`
	EVPNEnabled bool       `json:"evpnEnabled,omitzero"`
	BFDEnabled  bool       `json:"bfdEnabled,omitzero"`
}

// BGPConfig defines switch-level autonomous system and neighbor parameters.
type BGPConfig struct {
	LocalASN uint32     `json:"localASN"`
	RouterID netip.Addr `json:"routerID"`
	Peers    []BGPPeer  `json:"peers,omitzero"`
}

// RoCEv2Profile defines lossless RDMA PFC, ECN, buffer headroom, and jumbo MTU settings.
type RoCEv2Profile struct {
	PFCPriority uint8  `json:"pfcPriority"`
	ECNMinKB    uint32 `json:"ecnMinKB"`
	ECNMaxKB    uint32 `json:"ecnMaxKB"`
	HeadroomKB  uint32 `json:"headroomKB"`
	MTU         uint16 `json:"mtu"`
}

// Switch models desired or observed control-plane configuration for one fabric switch.
type Switch struct {
	ID               string                `json:"id"`
	Tier             Tier                  `json:"tier"`
	Pod              unique.Handle[string] `json:"pod"`
	Rack             unique.Handle[string] `json:"rack,omitzero"`
	Canary           bool                  `json:"canary,omitzero"`
	LoopbackAddr     netip.Addr            `json:"loopbackAddr"`
	VTEPAddr         netip.Addr            `json:"vtepAddr,omitzero"`
	UnderlayPrefixes []netip.Prefix        `json:"underlayPrefixes,omitzero"`
	VNIs             []EVPNVNI             `json:"vnis,omitzero"`
	BGP              BGPConfig             `json:"bgp"`
	RoCEv2           RoCEv2Profile         `json:"rocev2"`
}

// Clone returns a deep value copy of s with independent slice backing arrays.
func (s Switch) Clone() Switch {
	out := s
	out.UnderlayPrefixes = slices.Clone(s.UnderlayPrefixes)
	out.VNIs = slices.Clone(s.VNIs)
	out.BGP.Peers = slices.Clone(s.BGP.Peers)
	return out
}

// Intent represents the declarative source-of-truth topology and QoS state for a GPU fabric.
type Intent struct {
	FabricID string   `json:"fabricID"`
	Revision uint64   `json:"revision"`
	Switches []Switch `json:"switches,omitzero"`
}

// ValidateSupernetContainment reports whether sw's loopback, optional VTEP, and
// underlay prefixes reside within supernetV4 or supernetV6 without heap allocations.
func ValidateSupernetContainment(supernetV4, supernetV6 netip.Prefix, sw *Switch) bool {
	if !addrInSupernets(supernetV4, supernetV6, sw.LoopbackAddr) {
		return false
	}
	if sw.VTEPAddr.IsValid() && !addrInSupernets(supernetV4, supernetV6, sw.VTEPAddr) {
		return false
	}
	for _, pfx := range sw.UnderlayPrefixes {
		if !prefixInSupernets(supernetV4, supernetV6, pfx) {
			return false
		}
	}
	return true
}

func addrInSupernets(supernetV4, supernetV6 netip.Prefix, addr netip.Addr) bool {
	if !addr.IsValid() {
		return false
	}
	if addr.Is4() {
		return supernetV4.Contains(addr)
	}
	return supernetV6.Contains(addr)
}

func prefixInSupernets(supernetV4, supernetV6 netip.Prefix, pfx netip.Prefix) bool {
	if !pfx.IsValid() {
		return false
	}
	if pfx.Addr().Is4() {
		return supernetV4.Overlaps(pfx) && pfx.Bits() >= supernetV4.Bits()
	}
	return supernetV6.Overlaps(pfx) && pfx.Bits() >= supernetV6.Bits()
}

func jsonCodecOptions() json.Options {
	marshalHandle := json.MarshalToFunc(func(enc *jsontext.Encoder, h unique.Handle[string]) error {
		return json.MarshalEncode(enc, LabelValue(h))
	})
	unmarshalHandle := json.UnmarshalFromFunc(func(dec *jsontext.Decoder, hp *unique.Handle[string]) error {
		var raw string
		if err := json.UnmarshalDecode(dec, &raw); err != nil {
			return err
		}
		*hp = InternLabel(raw)
		return nil
	})
	return json.JoinOptions(
		json.Deterministic(true),
		json.RejectUnknownMembers(true),
		json.WithMarshalers(marshalHandle),
		json.WithUnmarshalers(unmarshalHandle),
	)
}

// MarshalIntent serializes intent into deterministic canonical JSON v2 bytes.
func MarshalIntent(intent Intent) ([]byte, error) {
	if err := validateIntent(intent); err != nil {
		return nil, err
	}
	data, err := json.Marshal(&intent, jsonCodecOptions(), json.OmitZeroStructFields(true))
	if err != nil {
		return nil, fmt.Errorf("fabric: marshal intent: %v", err)
	}
	return data, nil
}

// UnmarshalIntent parses JSON v2 bytes into a validated, prefix-normalized Intent.
func UnmarshalIntent(data []byte) (Intent, error) {
	var intent Intent
	if err := json.Unmarshal(data, &intent, jsonCodecOptions()); err != nil {
		return Intent{}, fmt.Errorf("%w: decode JSON v2: %v", ErrInvalidIntent, err)
	}
	for i := range intent.Switches {
		sw := &intent.Switches[i]
		for j, pfx := range sw.UnderlayPrefixes {
			sw.UnderlayPrefixes[j] = pfx.Masked()
		}
	}
	if err := validateIntent(intent); err != nil {
		return Intent{}, err
	}
	return intent, nil
}

func validateIntent(intent Intent) error {
	if intent.FabricID == "" {
		return fmt.Errorf("%w: fabricID must not be empty", ErrInvalidIntent)
	}
	seen := make(map[string]struct{}, len(intent.Switches))
	for i := range intent.Switches {
		sw := &intent.Switches[i]
		if sw.ID == "" {
			return fmt.Errorf("%w: switch at index %d has empty ID", ErrInvalidIntent, i)
		}
		if _, dup := seen[sw.ID]; dup {
			return fmt.Errorf("%w: duplicate switch ID %q", ErrInvalidIntent, sw.ID)
		}
		seen[sw.ID] = struct{}{}
		switch sw.Tier {
		case TierLeaf, TierSpine, TierSuperSpine:
		default:
			return fmt.Errorf("%w: switch %q has unsupported tier %q", ErrInvalidIntent, sw.ID, sw.Tier)
		}
		if !sw.LoopbackAddr.IsValid() {
			return fmt.Errorf("%w: switch %q has invalid loopbackAddr", ErrInvalidIntent, sw.ID)
		}
	}
	return nil
}

// SaveIntentToRoot writes intent as canonical JSON v2 confined strictly inside
// rootDir via os.OpenRoot, rejecting relative "../" escapes and external symlinks.
func SaveIntentToRoot(rootDir, relPath string, intent Intent) error {
	payload, err := MarshalIntent(intent)
	if err != nil {
		return err
	}
	root, err := os.OpenRoot(rootDir)
	if err != nil {
		return fmt.Errorf("fabric: open manifest root: %w", err)
	}
	defer root.Close()

	if err := root.WriteFile(relPath, payload, 0o600); err != nil {
		return fmt.Errorf("fabric: write confined manifest %q: %w", relPath, err)
	}
	return nil
}

// LoadIntentFromRoot loads and validates a JSON v2 Intent confined strictly inside
// rootDir via os.OpenRoot so untrusted relative manifest paths cannot escape rootDir.
func LoadIntentFromRoot(rootDir, relPath string) (Intent, error) {
	root, err := os.OpenRoot(rootDir)
	if err != nil {
		return Intent{}, fmt.Errorf("fabric: open manifest root: %w", err)
	}
	defer root.Close()

	raw, err := root.ReadFile(relPath)
	if err != nil {
		return Intent{}, fmt.Errorf("fabric: read confined manifest %q: %w", relPath, err)
	}
	return UnmarshalIntent(raw)
}

// SwitchChange describes one ordered switch mutation inside a rollout Plan.
type SwitchChange struct {
	SwitchID string  `json:"switchID"`
	Action   Action  `json:"action"`
	Wave     Wave    `json:"wave"`
	Summary  string  `json:"summary"`
	Before   *Switch `json:"before,omitzero"`
	After    *Switch `json:"after,omitzero"`
}

// Plan holds the deterministic, wave-ordered switch mutations converging current to desired.
type Plan struct {
	FabricID     string         `json:"fabricID"`
	FromRevision uint64         `json:"fromRevision"`
	ToRevision   uint64         `json:"toRevision"`
	Changes      []SwitchChange `json:"changes,omitzero"`
}

// IsEmpty reports whether p requires zero switch mutations.
func (p Plan) IsEmpty() bool {
	return len(p.Changes) == 0
}

// DiffIntent computes a deterministic, idempotent Plan from current to desired,
// ordering changes across Canary -> RackWave -> FullFabric waves and then SwitchID.
func DiffIntent(current, desired Intent) Plan {
	curMap := make(map[string]Switch, len(current.Switches))
	for _, sw := range current.Switches {
		curMap[sw.ID] = canonicalSwitch(sw)
	}
	desMap := make(map[string]Switch, len(desired.Switches))
	for _, sw := range desired.Switches {
		desMap[sw.ID] = canonicalSwitch(sw)
	}

	var changes []SwitchChange
	for id, target := range desMap {
		prev, ok := curMap[id]
		if !ok {
			after := target.Clone()
			changes = append(changes, SwitchChange{
				SwitchID: id,
				Action:   ActionCreate,
				Wave:     assignWave(target, ActionCreate),
				Summary:  fmt.Sprintf("provision %s switch %s", target.Tier, id),
				After:    &after,
			})
			continue
		}
		if !switchesEqual(&prev, &target) {
			before := prev.Clone()
			after := target.Clone()
			changes = append(changes, SwitchChange{
				SwitchID: id,
				Action:   ActionUpdate,
				Wave:     assignWave(target, ActionUpdate),
				Summary:  fmt.Sprintf("update %s switch %s", target.Tier, id),
				Before:   &before,
				After:    &after,
			})
		}
	}

	for id, prev := range curMap {
		if _, exists := desMap[id]; !exists {
			before := prev.Clone()
			changes = append(changes, SwitchChange{
				SwitchID: id,
				Action:   ActionDecommission,
				Wave:     FullFabric,
				Summary:  fmt.Sprintf("decommission %s switch %s", prev.Tier, id),
				Before:   &before,
			})
		}
	}

	slices.SortFunc(changes, func(a, b SwitchChange) int {
		return cmp.Or(
			cmp.Compare(waveOrder(a.Wave), waveOrder(b.Wave)),
			cmp.Compare(actionOrder(a.Action), actionOrder(b.Action)),
			cmp.Compare(a.SwitchID, b.SwitchID),
		)
	})

	return Plan{
		FabricID:     desired.FabricID,
		FromRevision: current.Revision,
		ToRevision:   desired.Revision,
		Changes:      changes,
	}
}

func assignWave(sw Switch, action Action) Wave {
	if action == ActionDecommission || sw.Tier != TierLeaf {
		return FullFabric
	}
	if sw.Canary {
		return Canary
	}
	return RackWave
}

func waveOrder(w Wave) int {
	switch w {
	case Canary:
		return 0
	case RackWave:
		return 1
	case FullFabric:
		return 2
	default:
		return 3
	}
}

func actionOrder(a Action) int {
	switch a {
	case ActionCreate:
		return 0
	case ActionUpdate:
		return 1
	case ActionDecommission:
		return 2
	default:
		return 3
	}
}

func canonicalSwitch(sw Switch) Switch {
	out := sw.Clone()
	for i, pfx := range out.UnderlayPrefixes {
		out.UnderlayPrefixes[i] = pfx.Masked()
	}
	slices.SortFunc(out.UnderlayPrefixes, comparePrefix)
	slices.SortFunc(out.VNIs, func(a, b EVPNVNI) int {
		return cmp.Compare(a.VNI, b.VNI)
	})
	slices.SortFunc(out.BGP.Peers, func(a, b BGPPeer) int {
		return a.PeerAddr.Compare(b.PeerAddr)
	})
	return out
}

func comparePrefix(a, b netip.Prefix) int {
	return cmp.Or(
		a.Addr().Compare(b.Addr()),
		cmp.Compare(a.Bits(), b.Bits()),
	)
}

func switchesEqual(a, b *Switch) bool {
	return a.ID == b.ID &&
		a.Tier == b.Tier &&
		a.Pod == b.Pod &&
		a.Rack == b.Rack &&
		a.Canary == b.Canary &&
		a.LoopbackAddr == b.LoopbackAddr &&
		a.VTEPAddr == b.VTEPAddr &&
		a.BGP.LocalASN == b.BGP.LocalASN &&
		a.BGP.RouterID == b.BGP.RouterID &&
		a.RoCEv2 == b.RoCEv2 &&
		slices.Equal(a.UnderlayPrefixes, b.UnderlayPrefixes) &&
		slices.Equal(a.VNIs, b.VNIs) &&
		slices.Equal(a.BGP.Peers, b.BGP.Peers)
}
