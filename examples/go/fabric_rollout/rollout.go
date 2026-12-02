package fabric

import (
	"context"
	"errors"
	"fmt"
	"slices"
	"sync"
	"time"
	"uuid"
)

// ErrRolloutRolledBack is wrapped by RollbackError whenever a staged rollout aborts.
var ErrRolloutRolledBack = errors.New("fabric: staged rollout aborted and rolled back")

// WaveTelemetry reports post-wave RoCEv2 lossless fabric and BGP EVPN session metrics.
type WaveTelemetry struct {
	PFCStormCount int
	ECNMarkRatio  float64
	BGPFlapCount  int
	P99RTTMicros  float64
}

// HealthGate evaluates fabric health telemetry after all switches in a wave converge.
type HealthGate interface {
	CheckWave(ctx context.Context, fabricID string, wave Wave, switchIDs []string) (WaveTelemetry, error)
}

// Applier mutates target switches during forward waves and restores snapshots on rollback.
type Applier interface {
	Apply(ctx context.Context, change SwitchChange) error
	Restore(ctx context.Context, snapshot Switch, removeCreated bool) error
}

// RolloutConfig configures wave concurrency, soak timers, and RoCEv2/BGP SLO thresholds.
// Nil pointer fields resolve to DefaultRolloutConfig values initialized via new(expr).
type RolloutConfig struct {
	MaxConcurrency  *int
	MaxPFCStorms    *int
	MaxECNMarkRatio *float64
	MaxBGPFlaps     *int
	MaxP99RTTMicros *float64
	WaveSoak        *time.Duration
}

// DefaultRolloutConfig returns production-safe GPU fabric rollout guardrails
// constructed inline with Go 1.26+ new(expr) pointer expressions.
func DefaultRolloutConfig() RolloutConfig {
	return RolloutConfig{
		MaxConcurrency:  new(4),
		MaxPFCStorms:    new(0),
		MaxECNMarkRatio: new(0.01),
		MaxBGPFlaps:     new(0),
		MaxP99RTTMicros: new(25.0),
		WaveSoak:        new(time.Duration(0)),
	}
}

// AuditOutcome identifies a state transition recorded in an AuditEntry.
type AuditOutcome string

const (
	// OutcomeApplied records a successful forward switch mutation.
	OutcomeApplied AuditOutcome = "applied"
	// OutcomeApplyFailed records a failed forward switch mutation.
	OutcomeApplyFailed AuditOutcome = "apply_failed"
	// OutcomeWavePassed records a wave passing its HealthGate checks.
	OutcomeWavePassed AuditOutcome = "wave_passed"
	// OutcomeWaveFailed records a wave failing its HealthGate checks.
	OutcomeWaveFailed AuditOutcome = "wave_failed"
	// OutcomeRolledBack records a successful reverse-order switch restoration.
	OutcomeRolledBack AuditOutcome = "rolled_back"
	// OutcomeRollbackFailed records an error encountered while reverting a switch.
	OutcomeRollbackFailed AuditOutcome = "rollback_failed"
)

// AuditEntry captures a chronologically sortable UUIDv7 control-plane audit event.
type AuditEntry struct {
	EventID   uuid.UUID
	RolloutID uuid.UUID
	Wave      Wave
	SwitchID  string
	Outcome   AuditOutcome
	Detail    string
}

// RolloutSummary reports the completed waves and audit trail of an Engine.Execute run.
type RolloutSummary struct {
	RolloutID      uuid.UUID
	CompletedWaves []Wave
	AppliedCount   int
	AuditLog       []AuditEntry
}

// RollbackError reports why a rollout halted on FailedWave along with the reverse-ordered
// switch IDs restored during automatic rollback. Callers inspect it via errors.AsType[*RollbackError].
type RollbackError struct {
	RolloutID      uuid.UUID
	FabricID       string
	FailedWave     Wave
	Reason         string
	Telemetry      WaveTelemetry
	CompletedWaves []Wave
	RolledBackIDs  []string
	RollbackErrs   []error
	AuditLog       []AuditEntry
	Cause          error
}

// Error formats the rollout failure and rollback summary per Google Go error conventions.
func (e *RollbackError) Error() string {
	if e.Cause != nil {
		return fmt.Sprintf(
			"%s on wave %s (%d reverted): %s: %v",
			ErrRolloutRolledBack.Error(),
			e.FailedWave,
			len(e.RolledBackIDs),
			e.Reason,
			e.Cause,
		)
	}
	return fmt.Sprintf(
		"%s on wave %s (%d reverted): %s",
		ErrRolloutRolledBack.Error(),
		e.FailedWave,
		len(e.RolledBackIDs),
		e.Reason,
	)
}

// Unwrap exposes ErrRolloutRolledBack, Cause, and any secondary rollback errors to errors.Is and errors.AsType.
func (e *RollbackError) Unwrap() []error {
	errs := make([]error, 0, 2+len(e.RollbackErrs))
	errs = append(errs, ErrRolloutRolledBack)
	if e.Cause != nil {
		errs = append(errs, e.Cause)
	}
	errs = append(errs, e.RollbackErrs...)
	return errs
}

// Engine executes staged Canary -> RackWave -> FullFabric plans with HealthGate verification
// and reverse-order automatic rollback on failure.
type Engine struct {
	applier         Applier
	gate            HealthGate
	maxConcurrency  int
	maxPFCStorms    int
	maxECNMarkRatio float64
	maxBGPFlaps     int
	maxP99RTTMicros float64
	waveSoak        time.Duration
}

// NewEngine validates dependencies and resolves nil RolloutConfig fields against DefaultRolloutConfig.
func NewEngine(applier Applier, gate HealthGate, cfg RolloutConfig) (*Engine, error) {
	if applier == nil {
		return nil, errors.New("fabric: applier must not be nil")
	}
	if gate == nil {
		return nil, errors.New("fabric: health gate must not be nil")
	}
	defaults := DefaultRolloutConfig()
	resolved := &Engine{
		applier:         applier,
		gate:            gate,
		maxConcurrency:  derefOr(cfg.MaxConcurrency, *defaults.MaxConcurrency),
		maxPFCStorms:    derefOr(cfg.MaxPFCStorms, *defaults.MaxPFCStorms),
		maxECNMarkRatio: derefOr(cfg.MaxECNMarkRatio, *defaults.MaxECNMarkRatio),
		maxBGPFlaps:     derefOr(cfg.MaxBGPFlaps, *defaults.MaxBGPFlaps),
		maxP99RTTMicros: derefOr(cfg.MaxP99RTTMicros, *defaults.MaxP99RTTMicros),
		waveSoak:        derefOr(cfg.WaveSoak, *defaults.WaveSoak),
	}
	if resolved.maxConcurrency <= 0 {
		return nil, fmt.Errorf("fabric: maxConcurrency must be positive, got %d", resolved.maxConcurrency)
	}
	if resolved.maxPFCStorms < 0 || resolved.maxBGPFlaps < 0 || resolved.maxECNMarkRatio < 0 || resolved.maxP99RTTMicros < 0 {
		return nil, errors.New("fabric: guardrail thresholds must be non-negative")
	}
	return resolved, nil
}

func derefOr[T any](ptr *T, fallback T) T {
	if ptr != nil {
		return *ptr
	}
	return fallback
}

// Execute applies plan wave-by-wave (Canary -> RackWave -> FullFabric). Within each wave,
// switches are mutated concurrently via sync.WaitGroup.Go up to maxConcurrency. Any apply,
// soak cancellation, or HealthGate failure triggers reverse-order rollback and returns *RollbackError.
func (e *Engine) Execute(ctx context.Context, plan Plan) (RolloutSummary, error) {
	rolloutID := uuid.NewV7()
	if plan.IsEmpty() {
		return RolloutSummary{RolloutID: rolloutID}, nil
	}

	var (
		applied        []SwitchChange
		completedWaves []Wave
		auditLog       []AuditEntry
	)
	appendAudit := func(wave Wave, switchID string, outcome AuditOutcome, detail string) {
		auditLog = append(auditLog, AuditEntry{
			EventID:   uuid.NewV7(),
			RolloutID: rolloutID,
			Wave:      wave,
			SwitchID:  switchID,
			Outcome:   outcome,
			Detail:    detail,
		})
	}

	for _, wave := range []Wave{Canary, RackWave, FullFabric} {
		waveChanges := changesForWave(plan.Changes, wave)
		if len(waveChanges) == 0 {
			continue
		}

		waveErr, appliedInWave := e.applyWave(ctx, waveChanges, appendAudit)
		applied = append(applied, appliedInWave...)
		if waveErr != nil {
			reverted, rbErrs := e.rollbackReverse(ctx, wave, applied, appendAudit)
			return RolloutSummary{}, &RollbackError{
				RolloutID:      rolloutID,
				FabricID:       plan.FabricID,
				FailedWave:     wave,
				Reason:         "switch configuration apply failed",
				CompletedWaves: completedWaves,
				RolledBackIDs:  reverted,
				RollbackErrs:   rbErrs,
				AuditLog:       slices.Clone(auditLog),
				Cause:          waveErr,
			}
		}

		if err := waitSoak(ctx, e.waveSoak); err != nil {
			appendAudit(wave, "", OutcomeWaveFailed, "context canceled during wave soak")
			reverted, rbErrs := e.rollbackReverse(ctx, wave, applied, appendAudit)
			return RolloutSummary{}, &RollbackError{
				RolloutID:      rolloutID,
				FabricID:       plan.FabricID,
				FailedWave:     wave,
				Reason:         "context canceled during wave soak",
				CompletedWaves: completedWaves,
				RolledBackIDs:  reverted,
				RollbackErrs:   rbErrs,
				AuditLog:       slices.Clone(auditLog),
				Cause:          err,
			}
		}

		switchIDs := make([]string, len(waveChanges))
		for i, ch := range waveChanges {
			switchIDs[i] = ch.SwitchID
		}
		telemetry, gateErr := e.gate.CheckWave(ctx, plan.FabricID, wave, switchIDs)
		if reason := e.checkGuardrails(telemetry, gateErr); reason != "" {
			appendAudit(wave, "", OutcomeWaveFailed, reason)
			reverted, rbErrs := e.rollbackReverse(ctx, wave, applied, appendAudit)
			return RolloutSummary{}, &RollbackError{
				RolloutID:      rolloutID,
				FabricID:       plan.FabricID,
				FailedWave:     wave,
				Reason:         reason,
				Telemetry:      telemetry,
				CompletedWaves: completedWaves,
				RolledBackIDs:  reverted,
				RollbackErrs:   rbErrs,
				AuditLog:       slices.Clone(auditLog),
				Cause:          gateErr,
			}
		}

		appendAudit(wave, "", OutcomeWavePassed, fmt.Sprintf("verified %d switches", len(switchIDs)))
		completedWaves = append(completedWaves, wave)
	}

	return RolloutSummary{
		RolloutID:      rolloutID,
		CompletedWaves: completedWaves,
		AppliedCount:   len(applied),
		AuditLog:       slices.Clone(auditLog),
	}, nil
}

func (e *Engine) applyWave(
	ctx context.Context,
	changes []SwitchChange,
	appendAudit func(Wave, string, AuditOutcome, string),
) (error, []SwitchChange) {
	sem := make(chan struct{}, e.maxConcurrency)
	errs := make([]error, len(changes))
	executed := make([]bool, len(changes))
	var wg sync.WaitGroup

	for i, ch := range changes {
		wg.Go(func() {
			select {
			case sem <- struct{}{}:
				defer func() { <-sem }()
			case <-ctx.Done():
				errs[i] = ctx.Err()
				return
			}
			executed[i] = true
			errs[i] = e.applier.Apply(ctx, ch)
		})
	}
	wg.Wait()

	var (
		firstErr error
		applied  []SwitchChange
	)
	for i, ch := range changes {
		if errs[i] != nil {
			appendAudit(ch.Wave, ch.SwitchID, OutcomeApplyFailed, errs[i].Error())
			if firstErr == nil {
				firstErr = errs[i]
			}
			continue
		}
		if executed[i] {
			applied = append(applied, ch)
			appendAudit(ch.Wave, ch.SwitchID, OutcomeApplied, ch.Summary)
		}
	}
	return firstErr, applied
}

func (e *Engine) checkGuardrails(t WaveTelemetry, gateErr error) string {
	if gateErr != nil {
		return "health gate check failed"
	}
	if t.PFCStormCount > e.maxPFCStorms {
		return fmt.Sprintf("RoCEv2 PFC storms %d exceeded max %d", t.PFCStormCount, e.maxPFCStorms)
	}
	if t.ECNMarkRatio > e.maxECNMarkRatio {
		return fmt.Sprintf("ECN mark ratio %.4f exceeded max %.4f", t.ECNMarkRatio, e.maxECNMarkRatio)
	}
	if t.BGPFlapCount > e.maxBGPFlaps {
		return fmt.Sprintf("BGP EVPN flaps %d exceeded max %d", t.BGPFlapCount, e.maxBGPFlaps)
	}
	if e.maxP99RTTMicros > 0 && t.P99RTTMicros > e.maxP99RTTMicros {
		return fmt.Sprintf("p99 RTT %.2fus exceeded max %.2fus", t.P99RTTMicros, e.maxP99RTTMicros)
	}
	return ""
}

func (e *Engine) rollbackReverse(
	ctx context.Context,
	failedWave Wave,
	applied []SwitchChange,
	appendAudit func(Wave, string, AuditOutcome, string),
) ([]string, []error) {
	rbCtx := context.WithoutCancel(ctx)
	reverted := make([]string, 0, len(applied))
	var rbErrs []error

	for _, ch := range slices.Backward(applied) {
		var (
			snapshot      Switch
			removeCreated bool
		)
		if ch.Action == ActionCreate && ch.After != nil {
			snapshot = *ch.After
			removeCreated = true
		} else if ch.Before != nil {
			snapshot = *ch.Before
		}

		if err := e.applier.Restore(rbCtx, snapshot, removeCreated); err != nil {
			rbErrs = append(rbErrs, fmt.Errorf("restore switch %s: %w", ch.SwitchID, err))
			appendAudit(failedWave, ch.SwitchID, OutcomeRollbackFailed, err.Error())
			continue
		}
		reverted = append(reverted, ch.SwitchID)
		appendAudit(failedWave, ch.SwitchID, OutcomeRolledBack, fmt.Sprintf("reverted %s from %s", ch.Action, ch.Wave))
	}
	return reverted, rbErrs
}

func changesForWave(changes []SwitchChange, wave Wave) []SwitchChange {
	var out []SwitchChange
	for _, ch := range changes {
		if ch.Wave == wave {
			out = append(out, ch)
		}
	}
	return out
}

func waitSoak(ctx context.Context, d time.Duration) error {
	if d <= 0 {
		return ctx.Err()
	}
	timer := time.NewTimer(d)
	defer timer.Stop()
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-timer.C:
		return nil
	}
}
