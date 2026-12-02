package redfish_test

import (
	"bytes"
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"runtime/pprof"
	"strings"
	"sync"
	"testing"
	"testing/synctest"
	"time"
	"uuid"

	redfish "github.com/jamielapointe/lc_dsa_practice/examples/go/redfish_probe"
)

func assertZeroGoroutineLeaks(tb testing.TB) {
	tb.Helper()
	prof := pprof.Lookup("goroutineleak")
	if prof == nil {
		tb.Fatal(`runtime/pprof Lookup("goroutineleak") returned nil`)
	}
	var buf bytes.Buffer
	if err := prof.WriteTo(&buf, 1); err != nil {
		tb.Fatalf("goroutineleak WriteTo() error: %v", err)
	}
	if !strings.Contains(buf.String(), "goroutineleak profile: total 0\n") {
		tb.Fatalf("detected leaked goroutines:\n%s", buf.String())
	}
}

func TestNewProber_ConfigValidation(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name    string
		cfg     redfish.Config
		wantErr bool
	}{
		{
			name:    "zero_value_uses_new_expr_defaults",
			cfg:     redfish.Config{},
			wantErr: false,
		},
		{
			name:    "non_positive_concurrency_rejected",
			cfg:     redfish.Config{MaxConcurrency: new(0)},
			wantErr: true,
		},
		{
			name:    "non_positive_request_timeout_rejected",
			cfg:     redfish.Config{RequestTimeout: new(time.Duration(0))},
			wantErr: true,
		},
		{
			name:    "non_positive_poll_interval_rejected",
			cfg:     redfish.Config{PollInterval: new(time.Duration(0))},
			wantErr: true,
		},
		{
			name:    "negative_etag_retries_rejected",
			cfg:     redfish.Config{MaxETagRetries: new(-1)},
			wantErr: true,
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()
			_, err := redfish.NewProber(tc.cfg)
			if got, want := err != nil, tc.wantErr; got != want {
				t.Errorf("NewProber(%s) err = %v, wantErr %v", tc.name, err, want)
			}
		})
	}
}

func TestProber_SynctestBoundedConcurrencyETagAndAsyncPoll(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		sim := redfish.NewRackSimulator([]redfish.SimulatedBMCSpec{
			{
				Host:          "bmc-r01-n01.oob.internal",
				Health:        redfish.HealthOK,
				GPUCount:      8,
				InletTempC:    24.5,
				PowerCapWatts: 5600,
				ResponseDelay: 100 * time.Millisecond,
			},
			{
				Host:          "bmc-r01-n02.oob.internal",
				Health:        redfish.HealthOK,
				GPUCount:      8,
				PowerCapWatts: 5200,
				ETagConflicts: 1, // Forces one HTTP 412 + RetryBackoff + fresh GET + retry PATCH.
				ResponseDelay: 100 * time.Millisecond,
			},
			{
				Host:           "bmc-r01-n03.oob.internal",
				Health:         redfish.HealthOK,
				GPUCount:       8,
				PowerCapWatts:  5000,
				AsyncPollSteps: 3, // Forces HTTP 202 + 3 PollInterval ticks before TaskCompleted.
				ResponseDelay:  100 * time.Millisecond,
			},
			{
				Host:          "bmc-r01-n04.oob.internal",
				Health:        redfish.HealthWarning,
				GPUCount:      8,
				InletTempC:    44.0,
				PowerCapWatts: 5600,
				ResponseDelay: 100 * time.Millisecond,
			},
		})

		srv := httptest.NewTestServer(t, sim)
		client := srv.Client()

		prober, err := redfish.NewProber(redfish.Config{
			HTTPClient:     client,
			MaxConcurrency: new(2),
			RequestTimeout: new(5 * time.Second),
			RetryBackoff:   new(2 * time.Second),
			PollInterval:   new(4 * time.Second),
			MaxETagRetries: new(2),
			MaxTaskPolls:   new(6),
		})
		if err != nil {
			t.Fatalf("NewProber() unexpected error: %v", err)
		}

		targets := []redfish.NodeTarget{
			{NodeID: "gpu-r01-n01", RackID: "rack-01", BaseURL: "http://bmc-r01-n01.oob.internal", DesiredPowerCapWatts: new(5600)},
			{NodeID: "gpu-r01-n02", RackID: "rack-01", BaseURL: "http://bmc-r01-n02.oob.internal", DesiredPowerCapWatts: new(5600)},
			{NodeID: "gpu-r01-n03", RackID: "rack-01", BaseURL: "http://bmc-r01-n03.oob.internal", DesiredPowerCapWatts: new(5600)},
			{NodeID: "gpu-r01-n04", RackID: "rack-01", BaseURL: "http://bmc-r01-n04.oob.internal"},
		}

		start := time.Now()
		var (
			fleet   redfish.FleetReport
			probErr error
			wg      sync.WaitGroup
		)
		wg.Go(func() {
			fleet, probErr = prober.ProbeFleet(t.Context(), targets)
		})

		// Settle initial goroutines inside the synctest bubble before advancing time.
		synctest.Wait()
		wg.Wait()

		if probErr != nil {
			t.Fatalf("ProbeFleet() unexpected error: %v", probErr)
		}
		// 3 async polls * 4s + retry backoff >= 12s virtual clock elapsed in microseconds of wall time.
		if got, wantMin := time.Since(start), 12*time.Second; got < wantMin {
			t.Errorf("virtual elapsed = %v, want >= %v", got, wantMin)
		}
		if fleet.SweepID == uuid.Nil() {
			t.Error("SweepID = uuid.Nil(), want UUIDv7")
		}
		if got, want := fleet.MaxObservedInFlight, 2; got > want {
			t.Errorf("MaxObservedInFlight = %d, want <= %d", got, want)
		}
		if got, want := fleet.HealthyCount, 3; got != want {
			t.Errorf("HealthyCount = %d, want %d", got, want)
		}
		if got, want := fleet.DegradedCount, 1; got != want {
			t.Errorf("DegradedCount = %d, want %d", got, want)
		}
		if got, want := fleet.TotalETagRetries, 1; got != want {
			t.Errorf("TotalETagRetries = %d, want %d", got, want)
		}
		if got, want := fleet.TotalTaskPolls, 3; got != want {
			t.Errorf("TotalTaskPolls = %d, want %d", got, want)
		}
		if got, want := fleet.Reports[1].PowerCapWatts, 5600; got != want {
			t.Errorf("node 2 PowerCapWatts = %d, want %d", got, want)
		}
		if got, want := fleet.Reports[2].PowerCapWatts, 5600; got != want {
			t.Errorf("node 3 PowerCapWatts = %d, want %d", got, want)
		}
	})
}

func TestProber_ErrorContractsTableDriven(t *testing.T) {
	tests := []struct {
		name           string
		spec           redfish.SimulatedBMCSpec
		target         redfish.NodeTarget
		maxETagRetries int
		maxTaskPolls   int
		checkErr       func(t *testing.T, err error)
	}{
		{
			name: "http_412_exhausts_retry_budget",
			spec: redfish.SimulatedBMCSpec{
				Host:          "bmc-conflict.oob.internal",
				PowerCapWatts: 4800,
				ETagConflicts: 5,
			},
			target:         redfish.NodeTarget{NodeID: "gpu-conflict", RackID: "rack-02", BaseURL: "http://bmc-conflict.oob.internal", DesiredPowerCapWatts: new(5600)},
			maxETagRetries: 2,
			maxTaskPolls:   4,
			checkErr: func(t *testing.T, err error) {
				t.Helper()
				if !errors.Is(err, redfish.ErrPreconditionFailed) {
					t.Fatalf("errors.Is(%v, ErrPreconditionFailed) = false, want true", err)
				}
				preErr, ok := errors.AsType[*redfish.PreconditionError](err)
				if !ok {
					t.Fatalf("errors.AsType[*PreconditionError](%v) = false, want true", err)
				}
				if preErr.Error() == "" {
					t.Error("PreconditionError.Error() = empty")
				}
				if got, want := preErr.Attempts, 3; got != want {
					t.Errorf("Attempts = %d, want %d", got, want)
				}
			},
		},
		{
			name: "http_202_task_exception_returns_typed_task_error",
			spec: redfish.SimulatedBMCSpec{
				Host:           "bmc-task-fail.oob.internal",
				PowerCapWatts:  4800,
				AsyncPollSteps: 2,
				FailAsyncTask:  true,
			},
			target:         redfish.NodeTarget{NodeID: "gpu-task-fail", RackID: "rack-02", BaseURL: "http://bmc-task-fail.oob.internal", DesiredPowerCapWatts: new(5600)},
			maxETagRetries: 1,
			maxTaskPolls:   4,
			checkErr: func(t *testing.T, err error) {
				t.Helper()
				if !errors.Is(err, redfish.ErrTaskFailed) {
					t.Fatalf("errors.Is(%v, ErrTaskFailed) = false, want true", err)
				}
				taskErr, ok := errors.AsType[*redfish.TaskError](err)
				if !ok {
					t.Fatalf("errors.AsType[*TaskError](%v) = false, want true", err)
				}
				if taskErr.Error() == "" {
					t.Error("TaskError.Error() = empty")
				}
				if got, want := taskErr.State, redfish.TaskException; got != want {
					t.Errorf("TaskError.State = %q, want %q", got, want)
				}
			},
		},
		{
			name: "http_202_poll_budget_exhaustion",
			spec: redfish.SimulatedBMCSpec{
				Host:           "bmc-task-slow.oob.internal",
				PowerCapWatts:  4800,
				AsyncPollSteps: 10,
			},
			target:         redfish.NodeTarget{NodeID: "gpu-task-slow", RackID: "rack-02", BaseURL: "http://bmc-task-slow.oob.internal", DesiredPowerCapWatts: new(5600)},
			maxETagRetries: 1,
			maxTaskPolls:   2,
			checkErr: func(t *testing.T, err error) {
				t.Helper()
				taskErr, ok := errors.AsType[*redfish.TaskError](err)
				if !ok {
					t.Fatalf("errors.AsType[*TaskError](%v) = false, want true", err)
				}
				if got, want := taskErr.Polls, 2; got != want {
					t.Errorf("TaskError.Polls = %d, want %d", got, want)
				}
			},
		},
		{
			name: "missing_etag_header_rejected",
			spec: redfish.SimulatedBMCSpec{
				Host:             "bmc-no-etag.oob.internal",
				OmitETagOnSystem: true,
			},
			target:         redfish.NodeTarget{NodeID: "gpu-no-etag", RackID: "rack-02", BaseURL: "http://bmc-no-etag.oob.internal"},
			maxETagRetries: 1,
			maxTaskPolls:   2,
			checkErr: func(t *testing.T, err error) {
				t.Helper()
				if err == nil || !strings.Contains(err.Error(), "missing ETag") {
					t.Errorf("ProbeNode() err = %v, want missing ETag error", err)
				}
			},
		},
		{
			name: "malformed_base_url_rejected",
			spec: redfish.SimulatedBMCSpec{
				Host: "bmc-unused.oob.internal",
			},
			target:         redfish.NodeTarget{NodeID: "gpu-bad-url", RackID: "rack-02", BaseURL: "://bad-url"},
			maxETagRetries: 1,
			maxTaskPolls:   2,
			checkErr: func(t *testing.T, err error) {
				t.Helper()
				if err == nil || !strings.Contains(err.Error(), "invalid base URL") {
					t.Errorf("ProbeNode() err = %v, want invalid base URL error", err)
				}
			},
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				sim := redfish.NewRackSimulator([]redfish.SimulatedBMCSpec{tc.spec})
				srv := httptest.NewTestServer(t, sim)

				prober, err := redfish.NewProber(redfish.Config{
					HTTPClient:     srv.Client(),
					RetryBackoff:   new(10 * time.Millisecond),
					PollInterval:   new(10 * time.Millisecond),
					MaxETagRetries: new(tc.maxETagRetries),
					MaxTaskPolls:   new(tc.maxTaskPolls),
				})
				if err != nil {
					t.Fatalf("NewProber() error: %v", err)
				}

				_, probeErr := prober.ProbeNode(t.Context(), tc.target)
				tc.checkErr(t, probeErr)
			})
		})
	}
}

func TestProber_CancellationLeavesZeroGoroutineLeaks(t *testing.T) {
	sim := redfish.NewRackSimulator([]redfish.SimulatedBMCSpec{
		{Host: "bmc-01.oob.internal", PowerCapWatts: 4800, AsyncPollSteps: 20},
		{Host: "bmc-02.oob.internal", PowerCapWatts: 4800, AsyncPollSteps: 20},
		{Host: "bmc-03.oob.internal", PowerCapWatts: 4800, AsyncPollSteps: 20},
		{Host: "bmc-04.oob.internal", PowerCapWatts: 4800, AsyncPollSteps: 20},
	})
	srv := httptest.NewTestServer(t, sim)

	prober, err := redfish.NewProber(redfish.Config{
		HTTPClient:     srv.Client(),
		MaxConcurrency: new(2),
		PollInterval:   new(50 * time.Millisecond),
		MaxTaskPolls:   new(20),
	})
	if err != nil {
		t.Fatalf("NewProber() error: %v", err)
	}

	targets := []redfish.NodeTarget{
		{NodeID: "n1", RackID: "r1", BaseURL: "http://bmc-01.oob.internal", DesiredPowerCapWatts: new(5600)},
		{NodeID: "n2", RackID: "r1", BaseURL: "http://bmc-02.oob.internal", DesiredPowerCapWatts: new(5600)},
		{NodeID: "n3", RackID: "r1", BaseURL: "http://bmc-03.oob.internal", DesiredPowerCapWatts: new(5600)},
		{NodeID: "n4", RackID: "r1", BaseURL: "http://bmc-04.oob.internal", DesiredPowerCapWatts: new(5600)},
	}

	ctx, cancel := context.WithCancel(t.Context())
	var (
		fleetErr error
		wg       sync.WaitGroup
	)
	wg.Go(func() {
		_, fleetErr = prober.ProbeFleet(ctx, targets)
	})
	cancel()
	wg.Wait()

	if !errors.Is(fleetErr, context.Canceled) {
		t.Errorf("ProbeFleet(canceled) err = %v, want context.Canceled", fleetErr)
	}

	srv.Close()
	assertZeroGoroutineLeaks(t)
}

func TestRackSimulator_RoundTripTransportAndSyncPatch(t *testing.T) {
	t.Parallel()

	sim := redfish.NewRackSimulator([]redfish.SimulatedBMCSpec{
		{Host: "bmc-sync.oob.internal", PowerCapWatts: 4800},
	})
	prober, err := redfish.NewProber(redfish.Config{
		HTTPClient: &http.Client{Transport: sim},
	})
	if err != nil {
		t.Fatalf("NewProber() error: %v", err)
	}

	rep, err := prober.ProbeNode(t.Context(), redfish.NodeTarget{
		NodeID:               "gpu-sync",
		RackID:               "rack-01",
		BaseURL:              "http://bmc-sync.oob.internal",
		DesiredPowerCapWatts: new(5600),
	})
	if err != nil {
		t.Fatalf("ProbeNode(sync patch) unexpected error: %v", err)
	}
	if got, want := rep.PowerCapWatts, 5600; got != want {
		t.Errorf("PowerCapWatts = %d, want %d", got, want)
	}
	if !rep.Healthy {
		t.Error("Healthy = false, want true")
	}

	if _, err := prober.ProbeNode(t.Context(), redfish.NodeTarget{
		NodeID:  "gpu-unknown",
		RackID:  "rack-01",
		BaseURL: "http://unknown-bmc.oob.internal",
	}); err == nil {
		t.Error("ProbeNode(unknown BMC) = nil, want HTTP 404 error")
	}
}

func BenchmarkProbeFleet(b *testing.B) {
	sim := redfish.NewRackSimulator([]redfish.SimulatedBMCSpec{
		{Host: "bmc-b1.oob.internal", Health: redfish.HealthOK, PowerCapWatts: 5600},
		{Host: "bmc-b2.oob.internal", Health: redfish.HealthOK, PowerCapWatts: 5600},
		{Host: "bmc-b3.oob.internal", Health: redfish.HealthOK, PowerCapWatts: 5600},
		{Host: "bmc-b4.oob.internal", Health: redfish.HealthOK, PowerCapWatts: 5600},
	})
	client := &http.Client{Transport: sim}

	prober, err := redfish.NewProber(redfish.Config{
		HTTPClient:     client,
		MaxConcurrency: new(4),
	})
	if err != nil {
		b.Fatalf("NewProber() error: %v", err)
	}

	targets := []redfish.NodeTarget{
		{NodeID: "b1", RackID: "r1", BaseURL: "http://bmc-b1.oob.internal"},
		{NodeID: "b2", RackID: "r1", BaseURL: "http://bmc-b2.oob.internal"},
		{NodeID: "b3", RackID: "r1", BaseURL: "http://bmc-b3.oob.internal"},
		{NodeID: "b4", RackID: "r1", BaseURL: "http://bmc-b4.oob.internal"},
	}

	ctx := b.Context()
	b.ReportAllocs()
	for b.Loop() {
		fleet, err := prober.ProbeFleet(ctx, targets)
		if err != nil || fleet.HealthyCount != 4 {
			b.Fatalf("ProbeFleet() = (%d healthy, %v), want (4, nil)", fleet.HealthyCount, err)
		}
	}
}
