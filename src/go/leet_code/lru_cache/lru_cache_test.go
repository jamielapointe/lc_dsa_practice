package lrucache_test

import (
	"errors"
	"slices"
	"testing"
	"time"

	"github.com/jamielapointe/lc_dsa_practice/src/go/leet_code/lru_cache"
)

type refPair struct {
	key   int
	value int
}

// refSliceLRU is an obviously-correct O(capacity) slice model ordered from most
// recently used (index 0) to least recently used (last index).
type refSliceLRU struct {
	entries  []refPair
	capacity int
}

func newRefSliceLRU(capacity int) *refSliceLRU {
	return &refSliceLRU{
		entries:  make([]refPair, 0, capacity),
		capacity: capacity,
	}
}

func (r *refSliceLRU) get(key int) (int, bool) {
	idx := slices.IndexFunc(r.entries, func(p refPair) bool {
		return p.key == key
	})
	if idx < 0 {
		return 0, false
	}
	hit := r.entries[idx]
	copy(r.entries[1:idx+1], r.entries[:idx])
	r.entries[0] = hit
	return hit.value, true
}

func (r *refSliceLRU) put(key, value int) bool {
	idx := slices.IndexFunc(r.entries, func(p refPair) bool {
		return p.key == key
	})
	if idx >= 0 {
		copy(r.entries[1:idx+1], r.entries[:idx])
		r.entries[0] = refPair{key: key, value: value}
		return false
	}

	evicted := len(r.entries) == r.capacity
	if evicted {
		r.entries = r.entries[:r.capacity-1]
	}
	r.entries = slices.Insert(r.entries, 0, refPair{key: key, value: value})
	return evicted
}

func (r *refSliceLRU) len() int {
	return len(r.entries)
}

func assertCacheGet[K comparable, V comparable](t *testing.T, c *lrucache.Cache[K, V], key K, wantVal V, wantOK bool) {
	t.Helper()
	gotVal, gotOK := c.Get(key)
	if gotOK != wantOK || gotVal != wantVal {
		t.Errorf("Cache.Get(%v) = (%v, %v), want (%v, %v)", key, gotVal, gotOK, wantVal, wantOK)
	}
}

// Tier 1: Official LeetCode #146 canonical operation trace on both Cache and LRUCache.
func TestLRUCache_CanonicalExample(t *testing.T) {
	t.Parallel()

	c, err := lrucache.New[int, int](2)
	if err != nil {
		t.Fatalf("New(2) unexpected error: %v", err)
	}
	lc := lrucache.Constructor(2)

	type step struct {
		name        string
		isPut       bool
		key         int
		value       int
		wantEvicted bool
		wantVal     int
		wantOK      bool
		wantLC      int
		wantLen     int
	}

	steps := []step{
		{name: "put_1_1", isPut: true, key: 1, value: 1, wantEvicted: false, wantLen: 1},
		{name: "put_2_2", isPut: true, key: 2, value: 2, wantEvicted: false, wantLen: 2},
		{name: "get_1_hits", isPut: false, key: 1, wantVal: 1, wantOK: true, wantLC: 1, wantLen: 2},
		{name: "put_3_3_evicts_2", isPut: true, key: 3, value: 3, wantEvicted: true, wantLen: 2},
		{name: "get_2_misses", isPut: false, key: 2, wantVal: 0, wantOK: false, wantLC: -1, wantLen: 2},
		{name: "put_4_4_evicts_1", isPut: true, key: 4, value: 4, wantEvicted: true, wantLen: 2},
		{name: "get_1_misses", isPut: false, key: 1, wantVal: 0, wantOK: false, wantLC: -1, wantLen: 2},
		{name: "get_3_hits", isPut: false, key: 3, wantVal: 3, wantOK: true, wantLC: 3, wantLen: 2},
		{name: "get_4_hits", isPut: false, key: 4, wantVal: 4, wantOK: true, wantLC: 4, wantLen: 2},
	}

	for _, s := range steps {
		if s.isPut {
			gotEvicted := c.Put(s.key, s.value)
			if gotEvicted != s.wantEvicted {
				t.Errorf("%s: Cache.Put(%d, %d) evicted = %v, want %v", s.name, s.key, s.value, gotEvicted, s.wantEvicted)
			}
			lc.Put(s.key, s.value)
		} else {
			assertCacheGet(t, c, s.key, s.wantVal, s.wantOK)
			if gotLC := lc.Get(s.key); gotLC != s.wantLC {
				t.Errorf("%s: LRUCache.Get(%d) = %d, want %d", s.name, s.key, gotLC, s.wantLC)
			}
		}
		if gotLen := c.Len(); gotLen != s.wantLen {
			t.Errorf("%s: Cache.Len() = %d, want %d", s.name, gotLen, s.wantLen)
		}
	}
}

// Tier 2: Invalid capacities, capacity=1 edge transitions, negative values, and generic pointer values.
func TestLRUCache_BoundaryAndEdgeCases(t *testing.T) {
	t.Parallel()

	invalidCaps := []int{0, -1, -100}
	for _, capVal := range invalidCaps {
		c, err := lrucache.New[string, int](capVal)
		if c != nil {
			t.Errorf("New(%d) = %v, want nil cache", capVal, c)
		}
		if !errors.Is(err, lrucache.ErrInvalidCapacity) {
			t.Errorf("New(%d) error = %v, want ErrInvalidCapacity", capVal, err)
		}
	}

	t.Run("constructor_panics_on_non_positive_capacity", func(t *testing.T) {
		t.Parallel()
		defer func() {
			rec := recover()
			if rec == nil {
				t.Fatal("Constructor(0) did not panic, want ErrInvalidCapacity panic")
			}
			err, ok := rec.(error)
			if !ok || !errors.Is(err, lrucache.ErrInvalidCapacity) {
				t.Fatalf("Constructor(0) panic = %v, want error wrapping ErrInvalidCapacity", rec)
			}
		}()
		_ = lrucache.Constructor(0)
	})

	t.Run("capacity_one_updates_and_evictions", func(t *testing.T) {
		t.Parallel()
		c, err := lrucache.New[int, int](1)
		if err != nil {
			t.Fatalf("New(1) error = %v", err)
		}
		assertCacheGet(t, c, 99, 0, false)
		if evicted := c.Put(1, -1); evicted {
			t.Errorf("first Put(1, -1) evicted = true, want false")
		}
		// Generic Cache distinguishes stored -1 from a cache miss via bool ok.
		assertCacheGet(t, c, 1, -1, true)

		if evicted := c.Put(1, -2); evicted {
			t.Errorf("in-place Put(1, -2) evicted = true, want false")
		}
		assertCacheGet(t, c, 1, -2, true)

		if evicted := c.Put(2, 20); !evicted {
			t.Errorf("evicting Put(2, 20) evicted = false, want true")
		}
		assertCacheGet(t, c, 1, 0, false)
		assertCacheGet(t, c, 2, 20, true)
	})

	t.Run("generic_string_keys_and_pointer_values", func(t *testing.T) {
		t.Parallel()
		c, err := lrucache.New[string, *int](2)
		if err != nil {
			t.Fatalf("New[string, *int](2) error = %v", err)
		}
		c.Put("alpha", new(10))
		c.Put("beta", new(20))
		// Promote "alpha" by overwriting its value so "beta" becomes least recently used.
		if evicted := c.Put("alpha", new(11)); evicted {
			t.Errorf("Put(alpha) update evicted = true, want false")
		}
		if evicted := c.Put("gamma", new(30)); !evicted {
			t.Errorf("Put(gamma) evicted = false, want true")
		}
		if got, ok := c.Get("beta"); ok || got != nil {
			t.Errorf("Get(beta) = (%v, %v), want (nil, false)", got, ok)
		}
		if got, ok := c.Get("alpha"); !ok || got == nil || *got != 11 {
			t.Fatalf("Get(alpha) = (%v, %v), want (*11, true)", got, ok)
		}
	})
}

// Tier 3: Zero-allocation cache hit invariant and recency ordering invariants.
func TestLRUCache_Invariants(t *testing.T) {
	// Note: testing.AllocsPerRun cannot run concurrently with parallel tests.
	c, err := lrucache.New[int, int](8)
	if err != nil {
		t.Fatalf("New(8) error = %v", err)
	}
	for i := range 8 {
		c.Put(i, i*10)
	}

	allocs := testing.AllocsPerRun(100, func() {
		for i := range 8 {
			val, ok := c.Get(i)
			if !ok || val < 0 {
				t.Fatalf("Get(%d) = (%d, %v), want hit", i, val, ok)
			}
			if evicted := c.Put(i, val+1); evicted {
				t.Fatalf("Put(%d) update evicted = true, want false", i)
			}
		}
	})
	if allocs != 0 {
		t.Errorf("cache hits and updates allocated %.2f allocs/op, want 0", allocs)
	}
}

// Tier 4: Stress test matching LeetCode #146 maximum constraints (capacity = 3,000, 200,000 ops).
func TestLRUCache_Stress(t *testing.T) {
	t.Parallel()

	const (
		capacity = 3_000
		totalOps = 200_000
	)
	c, err := lrucache.New[int, int](capacity)
	if err != nil {
		t.Fatalf("New(%d) error = %v", capacity, err)
	}

	start := time.Now()
	for i := range totalOps {
		key := (i * 2654435761) & 4095
		if i%3 == 0 {
			_, _ = c.Get(key)
		} else {
			c.Put(key, i)
		}
	}
	elapsed := time.Since(start)

	if got := c.Len(); got == 0 || got > capacity {
		t.Errorf("Len() = %d, want in (0, %d]", got, capacity)
	}
	if elapsed > 2*time.Second {
		t.Errorf("%d LRU ops took %v, want < 2s", totalOps, elapsed)
	}
}

func FuzzLRUCache(f *testing.F) {
	f.Add(uint8(1), []byte{1, 1, 10, 0, 1, 1, 2, 20, 0, 1, 0, 2})
	f.Add(uint8(2), []byte{1, 1, 1, 1, 2, 2, 0, 1, 1, 3, 3, 0, 2, 1, 4, 4, 0, 1, 0, 3, 0, 4})
	f.Add(uint8(4), []byte{1, 0, 5, 1, 0, 9, 0, 0, 0, 7})

	f.Fuzz(func(t *testing.T, rawCap uint8, ops []byte) {
		capacity := int(rawCap%16) + 1
		c, err := lrucache.New[int, int](capacity)
		if err != nil {
			t.Fatalf("New(%d) error = %v", capacity, err)
		}
		lc := lrucache.Constructor(capacity)
		ref := newRefSliceLRU(capacity)

		for i := 0; i+2 < len(ops); i += 3 {
			isPut := ops[i]&1 == 1
			key := int(ops[i+1] & 31)
			val := int(ops[i+2])

			if isPut {
				gotEvicted := c.Put(key, val)
				lc.Put(key, val)
				wantEvicted := ref.put(key, val)
				if gotEvicted != wantEvicted {
					t.Fatalf("step %d Put(%d, %d) evicted = %v, want %v", i/3, key, val, gotEvicted, wantEvicted)
				}
			} else {
				gotVal, gotOK := c.Get(key)
				gotLC := lc.Get(key)
				wantVal, wantOK := ref.get(key)
				if gotOK != wantOK || gotVal != wantVal {
					t.Fatalf("step %d Cache.Get(%d) = (%d, %v), want (%d, %v)", i/3, key, gotVal, gotOK, wantVal, wantOK)
				}
				wantLC := -1
				if wantOK {
					wantLC = wantVal
				}
				if gotLC != wantLC {
					t.Fatalf("step %d LRUCache.Get(%d) = %d, want %d", i/3, key, gotLC, wantLC)
				}
			}

			if gotLen, wantLen := c.Len(), ref.len(); gotLen != wantLen {
				t.Fatalf("step %d Cache.Len() = %d, want %d", i/3, gotLen, wantLen)
			}
		}
	})
}

func BenchmarkLRUCache(b *testing.B) {
	c, err := lrucache.New[int, int](128)
	if err != nil {
		b.Fatal(err)
	}
	for i := range 128 {
		c.Put(i, i)
	}
	b.ReportAllocs()

	k := 0
	for b.Loop() {
		if k&1 == 0 {
			_, _ = c.Get(k & 255)
		} else {
			c.Put(k&255, k)
		}
		k++
	}
}
