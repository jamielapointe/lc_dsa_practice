// Package redfish implements a bounded-concurrency Nebius out-of-band rack BMC
// Redfish health prober and optimistic-concurrency (If-Match ETag, HTTP 412
// retry, and HTTP 202 task polling) power-cap reconciler.
package redfish

import (
	"bytes"
	"context"
	"encoding/json/v2"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"sync"
	"sync/atomic"
	"time"
	"uuid"
)

var (
	// ErrPreconditionFailed reports that optimistic If-Match ETag retries were exhausted.
	ErrPreconditionFailed = errors.New("redfish: ETag precondition retries exhausted")
	// ErrTaskFailed reports that an asynchronous HTTP 202 Redfish BMC task failed or timed out.
	ErrTaskFailed = errors.New("redfish: asynchronous BMC task failed")
)

// HealthState represents the Redfish Status.Health enumeration on a System resource.
type HealthState string

const (
	// HealthOK indicates nominal BMC, thermal, and GPU tray telemetry.
	HealthOK HealthState = "OK"
	// HealthWarning indicates degraded non-fatal thermal, fan, or PSU telemetry.
	HealthWarning HealthState = "Warning"
	// HealthCritical indicates a hardware fault requiring immediate rack triage.
	HealthCritical HealthState = "Critical"
)

// TaskState represents the Redfish TaskService TaskState lifecycle enumeration.
type TaskState string

const (
	// TaskRunning indicates an asynchronous BMC operation is still in progress.
	TaskRunning TaskState = "Running"
	// TaskCompleted indicates an asynchronous BMC operation finished cleanly.
	TaskCompleted TaskState = "Completed"
	// TaskException indicates an asynchronous BMC operation aborted with a fault.
	TaskException TaskState = "Exception"
)

// ResourceStatus models the nested Redfish Status object.
type ResourceStatus struct {
	Health HealthState `json:"Health"`
	State  string      `json:"State"`
}

// SystemResource models the subset of /redfish/v1/Systems/System_0 queried on GPU nodes.
type SystemResource struct {
	ID            string         `json:"Id"`
	PowerState    string         `json:"PowerState"`
	Status        ResourceStatus `json:"Status"`
	GPUCount      int            `json:"GPUCount,omitzero"`
	InletTempC    float64        `json:"InletTempC,omitzero"`
	PowerCapWatts int            `json:"PowerCapWatts,omitzero"`
}

// TaskMonitor models a Redfish /redfish/v1/TaskService/Tasks/<id> poll payload.
type TaskMonitor struct {
	ID        string    `json:"Id"`
	TaskState TaskState `json:"TaskState"`
	Message   string    `json:"Message,omitzero"`
}

// NodeTarget specifies a rack OOB BMC endpoint and optional desired GPU power cap.
type NodeTarget struct {
	NodeID               string
	RackID               string
	BaseURL              string
	DesiredPowerCapWatts *int
}

// NodeReport captures health telemetry and ETag/task convergence counters for one node.
type NodeReport struct {
	NodeID        string
	RackID        string
	Health        HealthState
	PowerState    string
	ETag          string
	PowerCapWatts int
	ETagRetries   int
	TaskPolls     int
	Healthy       bool
	Err           error
}

// FleetReport aggregates outcomes and concurrency telemetry across a ProbeFleet sweep.
type FleetReport struct {
	SweepID             uuid.UUID
	Reports             []NodeReport
	HealthyCount        int
	DegradedCount       int
	TotalETagRetries    int
	TotalTaskPolls      int
	MaxObservedInFlight int
}

// PreconditionError reports an HTTP 412 Precondition Failed retry budget exhaustion.
// Callers extract it via Go 1.26+ errors.AsType[*PreconditionError].
type PreconditionError struct {
	NodeID   string
	Attempts int
	LastETag string
}

// Error formats the precondition failure per Google Go error conventions.
func (e *PreconditionError) Error() string {
	return fmt.Sprintf(
		"%s on node %s after %d attempts (last ETag %q)",
		ErrPreconditionFailed.Error(),
		e.NodeID,
		e.Attempts,
		e.LastETag,
	)
}

// Unwrap exposes ErrPreconditionFailed to errors.Is.
func (e *PreconditionError) Unwrap() error {
	return ErrPreconditionFailed
}

// TaskError reports an HTTP 202 Redfish task failure or poll budget exhaustion.
// Callers extract it via Go 1.26+ errors.AsType[*TaskError].
type TaskError struct {
	NodeID  string
	TaskURI string
	State   TaskState
	Polls   int
	Message string
}

// Error formats the asynchronous task failure per Google Go error conventions.
func (e *TaskError) Error() string {
	return fmt.Sprintf(
		"%s on node %s task %s (state=%s, polls=%d): %s",
		ErrTaskFailed.Error(),
		e.NodeID,
		e.TaskURI,
		e.State,
		e.Polls,
		e.Message,
	)
}

// Unwrap exposes ErrTaskFailed to errors.Is.
func (e *TaskError) Unwrap() error {
	return ErrTaskFailed
}

// Config configures HTTP transport, concurrency, backoff, and polling bounds for Prober.
// Nil pointer fields resolve to DefaultConfig values initialized via Go 1.26+ new(expr).
type Config struct {
	HTTPClient     *http.Client
	MaxConcurrency *int
	RequestTimeout *time.Duration
	RetryBackoff   *time.Duration
	PollInterval   *time.Duration
	MaxETagRetries *int
	MaxTaskPolls   *int
}

// DefaultConfig returns bounded Redfish OOB probing defaults constructed with new(expr).
func DefaultConfig() Config {
	return Config{
		MaxConcurrency: new(4),
		RequestTimeout: new(2 * time.Second),
		RetryBackoff:   new(50 * time.Millisecond),
		PollInterval:   new(100 * time.Millisecond),
		MaxETagRetries: new(2),
		MaxTaskPolls:   new(8),
	}
}

// Prober executes bounded-concurrency Redfish BMC health probes and ETag-guarded updates.
type Prober struct {
	httpClient     *http.Client
	maxConcurrency int
	requestTimeout time.Duration
	retryBackoff   time.Duration
	pollInterval   time.Duration
	maxETagRetries int
	maxTaskPolls   int
}

// NewProber validates cfg and returns an initialized Prober.
func NewProber(cfg Config) (*Prober, error) {
	defaults := DefaultConfig()
	httpClient := cfg.HTTPClient
	if httpClient == nil {
		httpClient = http.DefaultClient
	}
	p := &Prober{
		httpClient:     httpClient,
		maxConcurrency: derefOr(cfg.MaxConcurrency, *defaults.MaxConcurrency),
		requestTimeout: derefOr(cfg.RequestTimeout, *defaults.RequestTimeout),
		retryBackoff:   derefOr(cfg.RetryBackoff, *defaults.RetryBackoff),
		pollInterval:   derefOr(cfg.PollInterval, *defaults.PollInterval),
		maxETagRetries: derefOr(cfg.MaxETagRetries, *defaults.MaxETagRetries),
		maxTaskPolls:   derefOr(cfg.MaxTaskPolls, *defaults.MaxTaskPolls),
	}
	if p.maxConcurrency <= 0 {
		return nil, fmt.Errorf("redfish: maxConcurrency must be positive, got %d", p.maxConcurrency)
	}
	if p.requestTimeout <= 0 {
		return nil, fmt.Errorf("redfish: requestTimeout must be positive, got %v", p.requestTimeout)
	}
	if p.retryBackoff < 0 || p.pollInterval <= 0 {
		return nil, errors.New("redfish: retryBackoff must be >= 0 and pollInterval must be > 0")
	}
	if p.maxETagRetries < 0 || p.maxTaskPolls <= 0 {
		return nil, errors.New("redfish: maxETagRetries must be >= 0 and maxTaskPolls must be > 0")
	}
	return p, nil
}

func derefOr[T any](ptr *T, fallback T) T {
	if ptr != nil {
		return *ptr
	}
	return fallback
}

// ProbeNode queries System_0 health on target and, if DesiredPowerCapWatts differs from
// observed state, reconciles it using If-Match ETag preconditions and HTTP 202 task polling.
func (p *Prober) ProbeNode(ctx context.Context, target NodeTarget) (NodeReport, error) {
	report := NodeReport{
		NodeID: target.NodeID,
		RackID: target.RackID,
	}

	baseURL, err := url.Parse(target.BaseURL)
	if err != nil || baseURL.Scheme == "" || baseURL.Host == "" {
		report.Err = fmt.Errorf("redfish: invalid base URL %q", target.BaseURL)
		return report, report.Err
	}

	systemURL := baseURL.ResolveReference(&url.URL{Path: "/redfish/v1/Systems/System_0"}).String()
	sys, etag, err := p.fetchSystem(ctx, systemURL)
	if err != nil {
		report.Err = err
		return report, err
	}

	if target.DesiredPowerCapWatts != nil && *target.DesiredPowerCapWatts != sys.PowerCapWatts {
		updatedSys, updatedETag, retries, polls, patchErr := p.reconcilePowerCap(
			ctx,
			baseURL,
			systemURL,
			target.NodeID,
			etag,
			*target.DesiredPowerCapWatts,
		)
		report.ETagRetries = retries
		report.TaskPolls = polls
		if patchErr != nil {
			report.Health = sys.Status.Health
			report.PowerState = sys.PowerState
			report.ETag = etag
			report.PowerCapWatts = sys.PowerCapWatts
			report.Err = patchErr
			return report, patchErr
		}
		sys = updatedSys
		etag = updatedETag
	}

	report.Health = sys.Status.Health
	report.PowerState = sys.PowerState
	report.ETag = etag
	report.PowerCapWatts = sys.PowerCapWatts
	report.Healthy = sys.PowerState == "On" && sys.Status.Health == HealthOK
	return report, nil
}

// ProbeFleet probes all targets concurrently using sync.WaitGroup.Go gated by a bounded
// semaphore channel of capacity maxConcurrency.
func (p *Prober) ProbeFleet(ctx context.Context, targets []NodeTarget) (FleetReport, error) {
	sweepID := uuid.NewV7()
	if err := ctx.Err(); err != nil {
		return FleetReport{SweepID: sweepID}, fmt.Errorf("redfish: fleet sweep canceled: %w", err)
	}

	reports := make([]NodeReport, len(targets))
	sem := make(chan struct{}, p.maxConcurrency)
	var (
		inFlight    atomic.Int32
		maxInFlight atomic.Int32
		wg          sync.WaitGroup
	)

	for i, target := range targets {
		wg.Go(func() {
			select {
			case sem <- struct{}{}:
				defer func() { <-sem }()
			case <-ctx.Done():
				reports[i] = NodeReport{
					NodeID: target.NodeID,
					RackID: target.RackID,
					Err:    ctx.Err(),
				}
				return
			}

			cur := inFlight.Add(1)
			for {
				prev := maxInFlight.Load()
				if cur <= prev || maxInFlight.CompareAndSwap(prev, cur) {
					break
				}
			}
			defer inFlight.Add(-1)

			rep, _ := p.ProbeNode(ctx, target)
			reports[i] = rep
		})
	}

	wg.Wait()

	summary := FleetReport{
		SweepID:             sweepID,
		Reports:             reports,
		MaxObservedInFlight: int(maxInFlight.Load()),
	}
	for _, rep := range reports {
		summary.TotalETagRetries += rep.ETagRetries
		summary.TotalTaskPolls += rep.TaskPolls
		if rep.Healthy {
			summary.HealthyCount++
		} else {
			summary.DegradedCount++
		}
	}
	if err := ctx.Err(); err != nil {
		return summary, fmt.Errorf("redfish: fleet sweep interrupted: %w", err)
	}
	return summary, nil
}

func (p *Prober) fetchSystem(ctx context.Context, systemURL string) (SystemResource, string, error) {
	reqCtx, cancel := context.WithTimeout(ctx, p.requestTimeout)
	defer cancel()

	req, err := http.NewRequestWithContext(reqCtx, http.MethodGet, systemURL, nil)
	if err != nil {
		return SystemResource{}, "", fmt.Errorf("redfish: build GET request: %v", err)
	}
	req.Header.Set("Accept", "application/json")

	resp, err := p.httpClient.Do(req)
	if err != nil {
		return SystemResource{}, "", fmt.Errorf("redfish: GET System_0: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		return SystemResource{}, "", fmt.Errorf("redfish: GET System_0 unexpected HTTP %d", resp.StatusCode)
	}

	var sys SystemResource
	if err := json.UnmarshalRead(resp.Body, &sys); err != nil {
		return SystemResource{}, "", fmt.Errorf("redfish: decode System_0 JSON v2: %v", err)
	}
	etag := resp.Header.Get("ETag")
	if etag == "" {
		return SystemResource{}, "", errors.New("redfish: System_0 response missing ETag header")
	}
	return sys, etag, nil
}

type powerCapPatch struct {
	PowerCapWatts int `json:"PowerCapWatts"`
}

func (p *Prober) reconcilePowerCap(
	ctx context.Context,
	baseURL *url.URL,
	systemURL string,
	nodeID string,
	initialETag string,
	desiredWatts int,
) (SystemResource, string, int, int, error) {
	bodyBytes, err := json.Marshal(powerCapPatch{PowerCapWatts: desiredWatts}, json.Deterministic(true))
	if err != nil {
		return SystemResource{}, "", 0, 0, fmt.Errorf("redfish: marshal patch: %v", err)
	}

	currentETag := initialETag
	etagRetries := 0

	for attempt := 0; ; attempt++ {
		statusCode, nextETag, taskLoc, reqErr := p.sendPatch(ctx, systemURL, currentETag, bodyBytes)
		if reqErr != nil {
			return SystemResource{}, currentETag, etagRetries, 0, reqErr
		}

		switch statusCode {
		case http.StatusOK, http.StatusNoContent:
			sys, refreshedETag, fetchErr := p.fetchSystem(ctx, systemURL)
			if fetchErr != nil {
				return SystemResource{}, nextETag, etagRetries, 0, fetchErr
			}
			return sys, refreshedETag, etagRetries, 0, nil

		case http.StatusPreconditionFailed:
			if attempt >= p.maxETagRetries {
				return SystemResource{}, currentETag, etagRetries, 0, &PreconditionError{
					NodeID:   nodeID,
					Attempts: attempt + 1,
					LastETag: currentETag,
				}
			}
			etagRetries++
			if err := waitDuration(ctx, p.retryBackoff); err != nil {
				return SystemResource{}, currentETag, etagRetries, 0, err
			}
			_, refreshedETag, fetchErr := p.fetchSystem(ctx, systemURL)
			if fetchErr != nil {
				return SystemResource{}, currentETag, etagRetries, 0, fetchErr
			}
			currentETag = refreshedETag

		case http.StatusAccepted:
			if taskLoc == "" {
				return SystemResource{}, currentETag, etagRetries, 0, &TaskError{
					NodeID:  nodeID,
					State:   TaskException,
					Message: "HTTP 202 response missing Location header",
				}
			}
			locRef, parseErr := url.Parse(taskLoc)
			if parseErr != nil {
				return SystemResource{}, currentETag, etagRetries, 0, fmt.Errorf("redfish: parse task Location %q: %v", taskLoc, parseErr)
			}
			taskURL := baseURL.ResolveReference(locRef).String()
			polls, pollErr := p.pollTaskUntilDone(ctx, nodeID, taskLoc, taskURL)
			if pollErr != nil {
				return SystemResource{}, currentETag, etagRetries, polls, pollErr
			}
			sys, refreshedETag, fetchErr := p.fetchSystem(ctx, systemURL)
			if fetchErr != nil {
				return SystemResource{}, currentETag, etagRetries, polls, fetchErr
			}
			return sys, refreshedETag, etagRetries, polls, nil

		default:
			return SystemResource{}, currentETag, etagRetries, 0, fmt.Errorf("redfish: PATCH System_0 unexpected HTTP %d", statusCode)
		}
	}
}

func (p *Prober) sendPatch(ctx context.Context, systemURL, ifMatchETag string, payload []byte) (int, string, string, error) {
	reqCtx, cancel := context.WithTimeout(ctx, p.requestTimeout)
	defer cancel()

	req, err := http.NewRequestWithContext(reqCtx, http.MethodPatch, systemURL, bytes.NewReader(payload))
	if err != nil {
		return 0, "", "", fmt.Errorf("redfish: build PATCH request: %v", err)
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("If-Match", ifMatchETag)

	resp, err := p.httpClient.Do(req)
	if err != nil {
		return 0, "", "", fmt.Errorf("redfish: PATCH System_0: %w", err)
	}
	defer resp.Body.Close()

	return resp.StatusCode, resp.Header.Get("ETag"), resp.Header.Get("Location"), nil
}

func (p *Prober) pollTaskUntilDone(ctx context.Context, nodeID, taskURI, taskURL string) (int, error) {
	for poll := 1; poll <= p.maxTaskPolls; poll++ {
		if err := waitDuration(ctx, p.pollInterval); err != nil {
			return poll - 1, err
		}

		reqCtx, cancel := context.WithTimeout(ctx, p.requestTimeout)
		req, err := http.NewRequestWithContext(reqCtx, http.MethodGet, taskURL, nil)
		if err != nil {
			cancel()
			return poll, fmt.Errorf("redfish: build task GET request: %v", err)
		}
		resp, err := p.httpClient.Do(req)
		if err != nil {
			cancel()
			return poll, fmt.Errorf("redfish: poll task %s: %w", taskURI, err)
		}

		var mon TaskMonitor
		decodeErr := json.UnmarshalRead(resp.Body, &mon)
		resp.Body.Close()
		cancel()

		if resp.StatusCode != http.StatusOK {
			return poll, fmt.Errorf("redfish: poll task %s unexpected HTTP %d", taskURI, resp.StatusCode)
		}
		if decodeErr != nil {
			return poll, fmt.Errorf("redfish: decode task %s JSON v2: %v", taskURI, decodeErr)
		}

		switch mon.TaskState {
		case TaskCompleted:
			return poll, nil
		case TaskException:
			return poll, &TaskError{
				NodeID:  nodeID,
				TaskURI: taskURI,
				State:   TaskException,
				Polls:   poll,
				Message: mon.Message,
			}
		case TaskRunning:
		default:
			return poll, &TaskError{
				NodeID:  nodeID,
				TaskURI: taskURI,
				State:   mon.TaskState,
				Polls:   poll,
				Message: "unexpected Redfish TaskState",
			}
		}
	}

	return p.maxTaskPolls, &TaskError{
		NodeID:  nodeID,
		TaskURI: taskURI,
		State:   TaskRunning,
		Polls:   p.maxTaskPolls,
		Message: "poll budget exhausted before task completion",
	}
}

func waitDuration(ctx context.Context, d time.Duration) error {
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
