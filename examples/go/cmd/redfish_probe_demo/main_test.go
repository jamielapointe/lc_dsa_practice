package main

import (
	"bytes"
	"context"
	"strings"
	"testing"
)

func TestRun_EmitsDeterministicRedfishScenarios(t *testing.T) {
	t.Parallel()

	var buf bytes.Buffer
	if err := Run(t.Context(), &buf); err != nil {
		t.Fatalf("Run() unexpected error: %v", err)
	}

	out := buf.String()
	wantLines := []string{
		"[GO_DEMO] demo=redfish_probe scenario=fleet_health_and_etag status=ok nodes=6 healthy=5 degraded=1 etag_retries=1 task_polls=2 max_concurrency=2",
		"[GO_DEMO] demo=redfish_probe scenario=etag_conflict_exhausted status=ok node=gpu-r02-conflict code=412 retries=2 attempts=3",
	}
	for _, want := range wantLines {
		if !strings.Contains(out, want) {
			t.Errorf("Run() output = %q, missing line %q", out, want)
		}
	}
}

func TestRun_CanceledContextReturnsError(t *testing.T) {
	t.Parallel()

	ctx, cancel := context.WithCancel(t.Context())
	cancel()

	var buf bytes.Buffer
	if err := Run(ctx, &buf); err == nil {
		t.Fatal("Run(canceled ctx) = nil, want error")
	}
}
