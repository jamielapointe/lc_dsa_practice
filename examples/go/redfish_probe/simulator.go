package redfish

import (
	"bytes"
	"encoding/json/v2"
	"fmt"
	"io"
	"net/http"
	"strings"
	"sync"
	"time"
)

// SimulatedBMCSpec configures initial telemetry and fault/async behavior for one virtual BMC.
type SimulatedBMCSpec struct {
	Host             string
	SystemID         string
	PowerState       string
	Health           HealthState
	GPUCount         int
	InletTempC       float64
	PowerCapWatts    int
	ETagConflicts    int
	AsyncPollSteps   int
	FailAsyncTask    bool
	ResponseDelay    time.Duration
	OmitETagOnSystem bool
}

type asyncTaskState struct {
	id             string
	host           string
	desiredWatts   int
	remainingPolls int
	failOnComplete bool
}

type bmcState struct {
	spec          SimulatedBMCSpec
	version       int
	conflictsLeft int
}

// RackSimulator implements both http.Handler (for httptest.NewTestServer) and
// http.RoundTripper (for zero-socket in-process CLI execution) across virtual rack BMCs.
type RackSimulator struct {
	mu      sync.Mutex
	nodes   map[string]*bmcState
	tasks   map[string]*asyncTaskState
	taskSeq int
}

// NewRackSimulator creates a multi-BMC Redfish simulator routed by request Host header.
func NewRackSimulator(specs []SimulatedBMCSpec) *RackSimulator {
	nodes := make(map[string]*bmcState, len(specs))
	for _, spec := range specs {
		if spec.SystemID == "" {
			spec.SystemID = "System_0"
		}
		if spec.PowerState == "" {
			spec.PowerState = "On"
		}
		if spec.Health == "" {
			spec.Health = HealthOK
		}
		nodes[strings.ToLower(spec.Host)] = &bmcState{
			spec:          spec,
			version:       1,
			conflictsLeft: spec.ETagConflicts,
		}
	}
	return &RackSimulator{
		nodes: nodes,
		tasks: make(map[string]*asyncTaskState),
	}
}

// RoundTrip implements http.RoundTripper so callers can run Redfish HTTP flows
// purely in-memory without allocating loopback TCP sockets.
func (s *RackSimulator) RoundTrip(req *http.Request) (*http.Response, error) {
	if err := req.Context().Err(); err != nil {
		return nil, err
	}
	rw := newMemoryResponseWriter()
	s.ServeHTTP(rw, req)
	if err := req.Context().Err(); err != nil {
		return nil, err
	}
	return rw.toResponse(req), nil
}

// ServeHTTP routes Redfish System_0 GET/PATCH and TaskService GET requests by Host.
func (s *RackSimulator) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	host := strings.ToLower(r.Host)
	if host == "" {
		host = strings.ToLower(r.URL.Host)
	}

	s.mu.Lock()
	node, ok := s.nodes[host]
	var delay time.Duration
	if ok {
		delay = node.spec.ResponseDelay
	}
	s.mu.Unlock()

	if !ok {
		http.Error(w, "unknown BMC host", http.StatusNotFound)
		return
	}
	if err := waitDuration(r.Context(), delay); err != nil {
		return
	}

	if r.URL.Path == "/redfish/v1/Systems/System_0" {
		switch r.Method {
		case http.MethodGet:
			s.handleGetSystem(w, node)
		case http.MethodPatch:
			s.handlePatchSystem(w, r, host, node)
		default:
			w.WriteHeader(http.StatusMethodNotAllowed)
		}
		return
	}

	if taskID, found := strings.CutPrefix(r.URL.Path, "/redfish/v1/TaskService/Tasks/"); found && r.Method == http.MethodGet {
		s.handleGetTask(w, taskID)
		return
	}

	http.NotFound(w, r)
}

func (s *RackSimulator) handleGetSystem(w http.ResponseWriter, node *bmcState) {
	s.mu.Lock()
	etag := formatETag(node.version)
	omitETag := node.spec.OmitETagOnSystem
	payload := SystemResource{
		ID:            node.spec.SystemID,
		PowerState:    node.spec.PowerState,
		Status:        ResourceStatus{Health: node.spec.Health, State: "Enabled"},
		GPUCount:      node.spec.GPUCount,
		InletTempC:    node.spec.InletTempC,
		PowerCapWatts: node.spec.PowerCapWatts,
	}
	s.mu.Unlock()

	w.Header().Set("Content-Type", "application/json")
	if !omitETag {
		w.Header().Set("ETag", etag)
	}
	w.WriteHeader(http.StatusOK)
	_ = json.MarshalWrite(w, &payload, json.Deterministic(true))
}

func (s *RackSimulator) handlePatchSystem(w http.ResponseWriter, r *http.Request, host string, node *bmcState) {
	var patch powerCapPatch
	if err := json.UnmarshalRead(r.Body, &patch); err != nil {
		http.Error(w, "invalid JSON patch", http.StatusBadRequest)
		return
	}
	ifMatch := r.Header.Get("If-Match")

	s.mu.Lock()
	// Simulate concurrent out-of-band BMC revision bump before If-Match check.
	if node.conflictsLeft > 0 {
		node.conflictsLeft--
		node.version++
	}
	currentETag := formatETag(node.version)
	if ifMatch == "" || ifMatch != currentETag {
		w.Header().Set("ETag", currentETag)
		s.mu.Unlock()
		w.WriteHeader(http.StatusPreconditionFailed)
		return
	}

	if node.spec.AsyncPollSteps > 0 {
		s.taskSeq++
		taskID := fmt.Sprintf("task-%d", s.taskSeq)
		s.tasks[taskID] = &asyncTaskState{
			id:             taskID,
			host:           host,
			desiredWatts:   patch.PowerCapWatts,
			remainingPolls: node.spec.AsyncPollSteps,
			failOnComplete: node.spec.FailAsyncTask,
		}
		s.mu.Unlock()

		w.Header().Set("Location", "/redfish/v1/TaskService/Tasks/"+taskID)
		w.WriteHeader(http.StatusAccepted)
		return
	}

	node.spec.PowerCapWatts = patch.PowerCapWatts
	node.version++
	nextETag := formatETag(node.version)
	s.mu.Unlock()

	w.Header().Set("ETag", nextETag)
	w.WriteHeader(http.StatusOK)
}

func (s *RackSimulator) handleGetTask(w http.ResponseWriter, taskID string) {
	s.mu.Lock()
	task, ok := s.tasks[taskID]
	if !ok {
		s.mu.Unlock()
		w.WriteHeader(http.StatusNotFound)
		return
	}

	task.remainingPolls--
	var mon TaskMonitor
	mon.ID = task.id
	if task.remainingPolls > 0 {
		mon.TaskState = TaskRunning
		mon.Message = "applying HGX GPU tray power cap"
	} else if task.failOnComplete {
		mon.TaskState = TaskException
		mon.Message = "VR controller rejected power cap limit"
	} else {
		mon.TaskState = TaskCompleted
		mon.Message = "power cap committed"
		if node, exists := s.nodes[task.host]; exists {
			node.spec.PowerCapWatts = task.desiredWatts
			node.version++
		}
	}
	s.mu.Unlock()

	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	_ = json.MarshalWrite(w, &mon, json.Deterministic(true))
}

func formatETag(version int) string {
	return fmt.Sprintf(`"bmc-rev-%d"`, version)
}

type memoryResponseWriter struct {
	header http.Header
	body   bytes.Buffer
	code   int
}

func newMemoryResponseWriter() *memoryResponseWriter {
	return &memoryResponseWriter{
		header: make(http.Header),
		code:   http.StatusOK,
	}
}

func (m *memoryResponseWriter) Header() http.Header {
	return m.header
}

func (m *memoryResponseWriter) Write(p []byte) (int, error) {
	return m.body.Write(p)
}

func (m *memoryResponseWriter) WriteHeader(statusCode int) {
	m.code = statusCode
}

func (m *memoryResponseWriter) toResponse(req *http.Request) *http.Response {
	return &http.Response{
		Status:        fmt.Sprintf("%d %s", m.code, http.StatusText(m.code)),
		StatusCode:    m.code,
		Proto:         "HTTP/1.1",
		ProtoMajor:    1,
		ProtoMinor:    1,
		Header:        m.header.Clone(),
		Body:          io.NopCloser(bytes.NewReader(m.body.Bytes())),
		ContentLength: int64(m.body.Len()),
		Request:       req,
	}
}
