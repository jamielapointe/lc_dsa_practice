// Package lrucache implements a generic O(1) Least Recently Used (LRU) cache
// and its LeetCode #146 compatibility wrapper.
//
// URL: https://leetcode.com/problems/lru-cache/
// Difficulty: Medium
// Time complexity: O(1) average for Get, Put, and Len.
// Space complexity: O(capacity) entries in a hash map and intrusive ring.
package lrucache

import (
	"errors"
	"fmt"
)

// ErrInvalidCapacity reports that a non-positive cache capacity was requested.
var ErrInvalidCapacity = errors.New("lrucache: capacity must be positive")

type entry[K comparable, V any] struct {
	prev  *entry[K, V]
	next  *entry[K, V]
	key   K
	value V
}

// Cache implements a fixed-capacity generic Least Recently Used (LRU) cache
// backed by a hash map and an intrusive sentinel doubly linked ring. Cache hits
// and in-place updates perform zero heap allocations, and evicted entries clear
// their key and value fields immediately so referenced objects are not retained.
type Cache[K comparable, V any] struct {
	items    map[K]*entry[K, V]
	sentinel entry[K, V]
	capacity int
}

// New creates an empty Cache capable of storing up to capacity entries.
// It returns an error wrapping ErrInvalidCapacity when capacity <= 0.
func New[K comparable, V any](capacity int) (*Cache[K, V], error) {
	if capacity <= 0 {
		return nil, fmt.Errorf("%w: got %d", ErrInvalidCapacity, capacity)
	}
	c := &Cache[K, V]{
		items:    make(map[K]*entry[K, V], min(capacity, 1024)),
		capacity: capacity,
	}
	c.sentinel.next = &c.sentinel
	c.sentinel.prev = &c.sentinel
	return c, nil
}

// Len returns the number of entries currently stored in c.
func (c *Cache[K, V]) Len() int {
	return len(c.items)
}

// Get retrieves the value associated with key and promotes the entry to most
// recently used in zero allocations. When key is absent, Get returns the zero
// value of V and false.
func (c *Cache[K, V]) Get(key K) (V, bool) {
	node, ok := c.items[key]
	if !ok {
		var zero V
		return zero, false
	}
	c.moveToFront(node)
	return node.value, true
}

// Put inserts or updates key with value and marks it as most recently used.
// When inserting a new key at full capacity, Put evicts the least recently used
// entry, zeroes its key and value fields, and returns evicted == true.
func (c *Cache[K, V]) Put(key K, value V) (evicted bool) {
	if node, ok := c.items[key]; ok {
		node.value = value
		c.moveToFront(node)
		return false
	}

	if len(c.items) == c.capacity {
		victim := c.evictLRU()
		victim.key = key
		victim.value = value
		c.pushFront(victim)
		c.items[key] = victim
		return true
	}

	node := &entry[K, V]{
		key:   key,
		value: value,
	}
	c.pushFront(node)
	c.items[key] = node
	return false
}

func (c *Cache[K, V]) evictLRU() *entry[K, V] {
	victim := c.sentinel.prev
	c.unlink(victim)
	delete(c.items, victim.key)
	var zeroK K
	var zeroV V
	victim.key = zeroK
	victim.value = zeroV
	return victim
}

func (c *Cache[K, V]) moveToFront(node *entry[K, V]) {
	if c.sentinel.next == node {
		return
	}
	c.unlink(node)
	c.pushFront(node)
}

func (c *Cache[K, V]) pushFront(node *entry[K, V]) {
	first := c.sentinel.next
	node.prev = &c.sentinel
	node.next = first
	first.prev = node
	c.sentinel.next = node
}

func (c *Cache[K, V]) unlink(node *entry[K, V]) {
	node.prev.next = node.next
	node.next.prev = node.prev
	node.prev = nil
	node.next = nil
}

// LRUCache adapts Cache[int, int] to the official LeetCode #146 type and
// method signatures, returning -1 on cache misses.
type LRUCache struct {
	cache *Cache[int, int]
}

// Constructor initializes an LRUCache with positive capacity as specified by
// LeetCode #146. It panics with an error wrapping ErrInvalidCapacity if
// capacity <= 0.
func Constructor(capacity int) LRUCache {
	c, err := New[int, int](capacity)
	if err != nil {
		panic(err)
	}
	return LRUCache{cache: c}
}

// Get returns the value mapped to key and marks key as most recently used, or
// returns -1 when key is absent.
func (c *LRUCache) Get(key int) int {
	val, ok := c.cache.Get(key)
	if !ok {
		return -1
	}
	return val
}

// Put inserts or updates key with value, evicting the least recently used entry
// when the cache is at capacity.
func (c *LRUCache) Put(key int, value int) {
	c.cache.Put(key, value)
}
