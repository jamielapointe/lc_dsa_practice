// Command redfish_probe_demo runs a deterministic Nebius out-of-band rack BMC
// Redfish fleet sweep demonstrating bounded sync.WaitGroup.Go concurrency,
// If-Match ETag HTTP 412 conflict recovery, and HTTP 202 task polling.
package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"time"

	redfish "github.com/jamielapointe/lc_dsa_practice/examples/go/redfish_probe"
)

func main() {
	if err := Run(context.Background(), os.Stdout); err != nil {
		fmt.Fprintf(os.Stderr, "redfish_probe_demo failed: %v\n", err)
		os.Exit(1)
	}
}

// Run executes the deterministic Redfish fleet sweep and ETag exhaustion scenarios,
// emitting structured verification records to out.
func Run(ctx context.Context, out io.Writer) error {
	sim := redfish.NewRackSimulator([]redfish.SimulatedBMCSpec{
		{Host: "bmc-r01-n01.oob.internal", Health: redfish.HealthOK, GPUCount: 8, PowerCapWatts: 5600},
		{Host: "bmc-r01-n02.oob.internal", Health: redfish.HealthOK, GPUCount: 8, PowerCapWatts: 5200, ETagConflicts: 1},
		{Host: "bmc-r01-n03.oob.internal", Health: redfish.HealthOK, GPUCount: 8, PowerCapWatts: 5000, AsyncPollSteps: 2},
		{Host: "bmc-r01-n04.oob.internal", Health: redfish.HealthOK, GPUCount: 8, PowerCapWatts: 5400},
		{Host: "bmc-r02-n01.oob.internal", Health: redfish.HealthWarning, GPUCount: 8, PowerCapWatts: 5600},
		{Host: "bmc-r02-n02.oob.internal", Health: redfish.HealthOK, GPUCount: 8, PowerCapWatts: 5600},
		{Host: "bmc-r02-conflict.oob.internal", Health: redfish.HealthOK, GPUCount: 8, PowerCapWatts: 4800, ETagConflicts: 5},
	})

	prober, err := redfish.NewProber(redfish.Config{
		HTTPClient:     &http.Client{Transport: sim},
		MaxConcurrency: new(2),
		RequestTimeout: new(2 * time.Second),
		RetryBackoff:   new(time.Millisecond),
		PollInterval:   new(time.Millisecond),
		MaxETagRetries: new(2),
		MaxTaskPolls:   new(5),
	})
	if err != nil {
		return err
	}

	fleetTargets := []redfish.NodeTarget{
		{NodeID: "gpu-r01-n01", RackID: "rack-01", BaseURL: "http://bmc-r01-n01.oob.internal", DesiredPowerCapWatts: new(5600)},
		{NodeID: "gpu-r01-n02", RackID: "rack-01", BaseURL: "http://bmc-r01-n02.oob.internal", DesiredPowerCapWatts: new(5600)},
		{NodeID: "gpu-r01-n03", RackID: "rack-01", BaseURL: "http://bmc-r01-n03.oob.internal", DesiredPowerCapWatts: new(5600)},
		{NodeID: "gpu-r01-n04", RackID: "rack-01", BaseURL: "http://bmc-r01-n04.oob.internal", DesiredPowerCapWatts: new(5600)},
		{NodeID: "gpu-r02-n01", RackID: "rack-02", BaseURL: "http://bmc-r02-n01.oob.internal"},
		{NodeID: "gpu-r02-n02", RackID: "rack-02", BaseURL: "http://bmc-r02-n02.oob.internal"},
	}

	fleet, err := prober.ProbeFleet(ctx, fleetTargets)
	if err != nil {
		return fmt.Errorf("fleet sweep failed: %w", err)
	}
	if fleet.MaxObservedInFlight > 2 {
		return fmt.Errorf("concurrency bound breached: got %d, want <= 2", fleet.MaxObservedInFlight)
	}

	if _, err := fmt.Fprintf(
		out,
		"[GO_DEMO] demo=redfish_probe scenario=fleet_health_and_etag status=ok nodes=%d healthy=%d degraded=%d etag_retries=%d task_polls=%d max_concurrency=%d\n",
		len(fleet.Reports),
		fleet.HealthyCount,
		fleet.DegradedCount,
		fleet.TotalETagRetries,
		fleet.TotalTaskPolls,
		2,
	); err != nil {
		return err
	}

	// Scenario 2: Persistent concurrent OOB writer triggers HTTP 412 retry budget exhaustion.
	conflictReport, conflictErr := prober.ProbeNode(ctx, redfish.NodeTarget{
		NodeID:               "gpu-r02-conflict",
		RackID:               "rack-02",
		BaseURL:              "http://bmc-r02-conflict.oob.internal",
		DesiredPowerCapWatts: new(5600),
	})
	preErr, ok := errors.AsType[*redfish.PreconditionError](conflictErr)
	if !ok {
		return fmt.Errorf("expected *redfish.PreconditionError, got %v", conflictErr)
	}

	_, err = fmt.Fprintf(
		out,
		"[GO_DEMO] demo=redfish_probe scenario=etag_conflict_exhausted status=ok node=%s code=412 retries=%d attempts=%d\n",
		preErr.NodeID,
		conflictReport.ETagRetries,
		preErr.Attempts,
	)
	return err
}
