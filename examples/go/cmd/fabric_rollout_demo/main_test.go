package main

import (
	"bytes"
	"context"
	"strings"
	"testing"
)

func TestRun_EmitsDeterministicFabricDemoScenarios(t *testing.T) {
	t.Parallel()

	var buf bytes.Buffer
	if err := Run(t.Context(), &buf); err != nil {
		t.Fatalf("Run() unexpected error: %v", err)
	}

	out := buf.String()
	wantLines := []string{
		"[GO_DEMO] demo=fabric_rollout scenario=healthy_rollout status=ok waves=canary,rack_wave,full_fabric ops=4 drift=0",
		"[GO_DEMO] demo=fabric_rollout scenario=rollback_and_drift status=ok failed_wave=rack_wave rolled_back=3 drift_findings=2",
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
