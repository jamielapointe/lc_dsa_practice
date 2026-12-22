//! Fixed-capacity, thread-safe (MPMC) FIFO queue with zero steady-state heap allocation.
//!
//! Storage lives entirely inline within the struct using const generics, eliminating
//! steady-state heap allocations and making it ideal for deterministic robotics and systems software.

use std::sync::{Condvar, Mutex};
use std::time::{Duration, Instant};

/// Error returned when a push operation fails.
#[must_use]
#[derive(Clone, Debug, Eq, PartialEq, thiserror::Error)]
pub enum PushError<T> {
    /// The queue has reached its maximum configured capacity. Contains the rejected item.
    #[error("queue is full")]
    Full(T),
    /// The queue has been closed and cannot accept new items. Contains the rejected item.
    #[error("queue is closed")]
    Closed(T),
}

impl<T> PushError<T> {
    /// Extracts the rejected item from the error.
    #[must_use]
    pub fn into_inner(self) -> T {
        match self {
            Self::Full(item) | Self::Closed(item) => item,
        }
    }
}

/// Error returned when a timed push operation fails.
#[must_use]
#[derive(Clone, Debug, Eq, PartialEq, thiserror::Error)]
pub enum PushTimeoutError<T> {
    /// Timed out waiting for available queue space. Contains the rejected item.
    #[error("timed out waiting for space")]
    Timeout(T),
    /// The queue has been closed and cannot accept new items. Contains the rejected item.
    #[error("queue is closed")]
    Closed(T),
}

impl<T> PushTimeoutError<T> {
    /// Extracts the rejected item from the error.
    #[must_use]
    pub fn into_inner(self) -> T {
        match self {
            Self::Timeout(item) | Self::Closed(item) => item,
        }
    }
}

/// Error returned when a pop operation fails.
#[must_use]
#[derive(Clone, Copy, Debug, Eq, PartialEq, thiserror::Error)]
pub enum PopError {
    /// The queue contains no items.
    #[error("queue is empty")]
    Empty,
    /// The queue has been closed and all remaining items drained.
    #[error("queue is closed")]
    Closed,
}

/// Error returned when a timed pop operation fails.
#[must_use]
#[derive(Clone, Copy, Debug, Eq, PartialEq, thiserror::Error)]
pub enum PopTimeoutError {
    /// Timed out waiting for an element.
    #[error("timed out waiting for element")]
    Timeout,
    /// The queue has been closed and all remaining items drained.
    #[error("queue is closed")]
    Closed,
}

/// Internal ring buffer state guarded by the mutex.
struct State<T, const CAPACITY: usize> {
    slots: [Option<T>; CAPACITY],
    head: usize,
    count: usize,
    closed: bool,
}

/// Fixed-capacity, thread-safe (MPMC) circular FIFO queue with zero steady-state heap allocations.
///
/// Storage is allocated inline via const generics. Synchronization uses a standard mutex and
/// dual condition variables (`not_empty` and `not_full`), guaranteeing complete memory safety
/// with zero `unsafe` blocks.
pub struct BoundedFifo<T, const CAPACITY: usize> {
    state: Mutex<State<T, CAPACITY>>,
    not_empty: Condvar,
    not_full: Condvar,
}

impl<T, const CAPACITY: usize> Default for BoundedFifo<T, CAPACITY> {
    fn default() -> Self {
        Self::new()
    }
}

impl<T, const CAPACITY: usize> BoundedFifo<T, CAPACITY> {
    /// Constructs a new empty `BoundedFifo`.
    ///
    /// # Panics
    ///
    /// Panics at compile time if `CAPACITY` is zero.
    #[must_use]
    pub const fn new() -> Self {
        const {
            assert!(
                CAPACITY > 0,
                "BoundedFifo capacity must be strictly positive"
            );
        }

        Self {
            state: Mutex::new(State {
                slots: [const { None }; CAPACITY],
                head: 0,
                count: 0,
                closed: false,
            }),
            not_empty: Condvar::new(),
            not_full: Condvar::new(),
        }
    }

    /// Returns the maximum capacity of the queue.
    #[must_use]
    pub const fn capacity(&self) -> usize {
        CAPACITY
    }

    /// Returns the current number of queued elements (snapshot).
    #[must_use]
    pub fn len(&self) -> usize {
        // Fail closed (0 visible items) if a prior waiter panicked while holding the lock.
        self.state.lock().map_or(0, |state| state.count)
    }

    /// Returns `true` if the queue is currently empty (snapshot).
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }

    /// Returns `true` if the queue is currently full (snapshot).
    #[must_use]
    pub fn is_full(&self) -> bool {
        self.len() >= CAPACITY
    }

    /// Returns `true` once [`BoundedFifo::close`] has been called (snapshot).
    #[must_use]
    pub fn is_closed(&self) -> bool {
        // Fail closed if the internal mutex was poisoned.
        self.state.lock().map_or(true, |state| state.closed)
    }

    /// Closes the queue, preventing subsequent pushes and waking all blocked threads.
    ///
    /// Consumers may continue draining any remaining elements until empty. If the internal
    /// mutex was poisoned by a panic, the queue already fails closed on all operations and
    /// `close` wakes any waiting threads without accessing the poisoned state.
    pub fn close(&self) {
        if let Ok(mut state) = self.state.lock() {
            state.closed = true;
        }
        self.not_empty.notify_all();
        self.not_full.notify_all();
    }

    /// Attempts to enqueue an element without blocking.
    ///
    /// # Errors
    ///
    /// Returns [`PushError::Closed`] if the queue is closed.
    /// Returns [`PushError::Full`] if the queue is already at capacity.
    /// In both error cases, ownership of `item` is returned in the error payload.
    pub fn try_push(&self, item: T) -> Result<(), PushError<T>> {
        let Ok(mut state) = self.state.lock() else {
            return Err(PushError::Closed(item));
        };

        if state.closed {
            return Err(PushError::Closed(item));
        }

        if state.count >= CAPACITY {
            return Err(PushError::Full(item));
        }

        let tail = (state.head + state.count) % CAPACITY;
        state.slots[tail] = Some(item);
        state.count += 1;
        core::mem::drop(state);

        self.not_empty.notify_one();
        Ok(())
    }

    /// Enqueues an element, blocking the calling thread while the queue is full.
    ///
    /// # Errors
    ///
    /// Returns [`PushError::Closed`] with the unconsumed item if the queue is closed
    /// before or while waiting.
    pub fn push(&self, item: T) -> Result<(), PushError<T>> {
        let Ok(mut state) = self.state.lock() else {
            return Err(PushError::Closed(item));
        };

        while !state.closed && state.count >= CAPACITY {
            state = match self.not_full.wait(state) {
                Ok(guard) => guard,
                Err(_) => return Err(PushError::Closed(item)),
            };
        }

        if state.closed {
            return Err(PushError::Closed(item));
        }

        let tail = (state.head + state.count) % CAPACITY;
        state.slots[tail] = Some(item);
        state.count += 1;
        core::mem::drop(state);

        self.not_empty.notify_one();
        Ok(())
    }

    /// Enqueues an element, blocking until space is available or the timeout expires.
    ///
    /// # Errors
    ///
    /// Returns [`PushTimeoutError::Closed`] with `item` if the queue is closed.
    /// Returns [`PushTimeoutError::Timeout`] with `item` if `timeout` expires before space becomes available.
    pub fn push_timeout(&self, item: T, timeout: Duration) -> Result<(), PushTimeoutError<T>> {
        let start = Instant::now();
        let Ok(mut state) = self.state.lock() else {
            return Err(PushTimeoutError::Closed(item));
        };

        while !state.closed && state.count >= CAPACITY {
            let elapsed = start.elapsed();
            let Some(remaining) = timeout.checked_sub(elapsed) else {
                return Err(PushTimeoutError::Timeout(item));
            };
            let Ok((guard, wait_res)) = self.not_full.wait_timeout(state, remaining) else {
                return Err(PushTimeoutError::Closed(item));
            };
            state = guard;
            if wait_res.timed_out() && !state.closed && state.count >= CAPACITY {
                return Err(PushTimeoutError::Timeout(item));
            }
        }

        if state.closed {
            return Err(PushTimeoutError::Closed(item));
        }

        let tail = (state.head + state.count) % CAPACITY;
        state.slots[tail] = Some(item);
        state.count += 1;
        core::mem::drop(state);

        self.not_empty.notify_one();
        Ok(())
    }

    /// Attempts to dequeue the oldest element without blocking.
    ///
    /// # Errors
    ///
    /// Returns [`PopError::Empty`] if the queue currently contains no elements.
    /// Returns [`PopError::Closed`] if the queue is closed and completely drained.
    pub fn try_pop(&self) -> Result<T, PopError> {
        let Ok(mut state) = self.state.lock() else {
            return Err(PopError::Closed);
        };

        if state.count > 0 {
            let head = state.head;
            let item = state.slots[head].take();
            state.head = (head + 1) % CAPACITY;
            state.count -= 1;
            core::mem::drop(state);

            self.not_full.notify_one();
            item.ok_or(PopError::Empty)
        } else if state.closed {
            Err(PopError::Closed)
        } else {
            Err(PopError::Empty)
        }
    }

    /// Dequeues the oldest element, blocking the calling thread while the queue is empty.
    ///
    /// # Errors
    ///
    /// Returns [`PopError::Closed`] once the queue is closed and completely drained.
    pub fn pop(&self) -> Result<T, PopError> {
        let Ok(mut state) = self.state.lock() else {
            return Err(PopError::Closed);
        };

        while !state.closed && state.count == 0 {
            state = match self.not_empty.wait(state) {
                Ok(guard) => guard,
                Err(_) => return Err(PopError::Closed),
            };
        }

        if state.count > 0 {
            let head = state.head;
            let item = state.slots[head].take();
            state.head = (head + 1) % CAPACITY;
            state.count -= 1;
            core::mem::drop(state);

            self.not_full.notify_one();
            item.ok_or(PopError::Closed)
        } else {
            Err(PopError::Closed)
        }
    }

    /// Dequeues the oldest element, blocking until an element is available or the timeout expires.
    ///
    /// # Errors
    ///
    /// Returns [`PopTimeoutError::Closed`] if the queue is closed and drained.
    /// Returns [`PopTimeoutError::Timeout`] if `timeout` expires before an element is enqueued.
    pub fn pop_timeout(&self, timeout: Duration) -> Result<T, PopTimeoutError> {
        let start = Instant::now();
        let Ok(mut state) = self.state.lock() else {
            return Err(PopTimeoutError::Closed);
        };

        while !state.closed && state.count == 0 {
            let elapsed = start.elapsed();
            let Some(remaining) = timeout.checked_sub(elapsed) else {
                return Err(PopTimeoutError::Timeout);
            };
            let Ok((guard, wait_res)) = self.not_empty.wait_timeout(state, remaining) else {
                return Err(PopTimeoutError::Closed);
            };
            state = guard;
            if wait_res.timed_out() && !state.closed && state.count == 0 {
                return Err(PopTimeoutError::Timeout);
            }
        }

        if state.count > 0 {
            let head = state.head;
            let item = state.slots[head].take();
            state.head = (head + 1) % CAPACITY;
            state.count -= 1;
            core::mem::drop(state);

            self.not_full.notify_one();
            item.ok_or(PopTimeoutError::Closed)
        } else {
            Err(PopTimeoutError::Closed)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{BoundedFifo, PopError, PopTimeoutError, PushError, PushTimeoutError};
    use core::sync::atomic::{AtomicUsize, Ordering};
    use std::sync::Arc;
    use std::thread;
    use std::time::Duration;

    #[derive(Debug)]
    struct TrackedItem {
        id: i32,
        drops: Arc<AtomicUsize>,
    }

    impl Drop for TrackedItem {
        fn drop(&mut self) {
            self.drops.fetch_add(1, Ordering::SeqCst);
        }
    }

    fn closed_push_id(res: Result<(), PushError<TrackedItem>>) -> Option<i32> {
        match res {
            Err(PushError::Closed(item)) => Some(item.id),
            Ok(()) | Err(PushError::Full(_)) => None,
        }
    }

    fn closed_push_timeout_id(res: Result<(), PushTimeoutError<TrackedItem>>) -> Option<i32> {
        match res {
            Err(PushTimeoutError::Closed(item)) => Some(item.id),
            Ok(()) | Err(PushTimeoutError::Timeout(_)) => None,
        }
    }

    #[cfg(panic = "unwind")]
    #[allow(clippy::panic)]
    fn poison_fifo<T: Send + 'static, const CAPACITY: usize>(fifo: &Arc<BoundedFifo<T, CAPACITY>>) {
        let fifo_worker = Arc::clone(fifo);
        let handle = thread::spawn(move || {
            let _guard = fifo_worker.state.lock();
            panic!("simulated worker panic while holding BoundedFifo mutex");
        });
        assert!(handle.join().is_err());
        assert!(fifo.state.is_poisoned());
    }

    #[cfg(panic = "unwind")]
    #[test]
    fn poisoned_mutex_fails_closed_across_all_operations() {
        let drops = Arc::new(AtomicUsize::new(0));
        {
            let fifo = Arc::new(BoundedFifo::<TrackedItem, 4>::new());
            assert!(
                fifo.try_push(TrackedItem {
                    id: 1,
                    drops: Arc::clone(&drops),
                })
                .is_ok()
            );

            poison_fifo(&fifo);

            assert!(fifo.is_closed());
            assert_eq!(fifo.len(), 0);
            assert!(fifo.is_empty());
            assert!(!fifo.is_full());

            // `close()` must not touch poisoned mutex state and must remain fail-closed.
            fifo.close();
            assert!(fifo.is_closed());

            let item_try = TrackedItem {
                id: 10,
                drops: Arc::clone(&drops),
            };
            assert_eq!(closed_push_id(fifo.try_push(item_try)), Some(10));

            let item_push = TrackedItem {
                id: 20,
                drops: Arc::clone(&drops),
            };
            assert_eq!(closed_push_id(fifo.push(item_push)), Some(20));

            let item_timed = TrackedItem {
                id: 30,
                drops: Arc::clone(&drops),
            };
            assert_eq!(
                closed_push_timeout_id(fifo.push_timeout(item_timed, Duration::from_millis(10))),
                Some(30)
            );

            assert_eq!(fifo.try_pop().err(), Some(PopError::Closed));
            assert_eq!(fifo.pop().err(), Some(PopError::Closed));
            assert_eq!(
                fifo.pop_timeout(Duration::from_millis(10)).err(),
                Some(PopTimeoutError::Closed)
            );
        }

        // All 4 items (1 pre-enqueued + 3 rejected) must drop exactly once.
        assert_eq!(drops.load(Ordering::SeqCst), 4);
    }

    #[cfg(panic = "unwind")]
    #[test]
    fn poisoned_mutex_wakes_blocked_waiters_on_close() {
        let full_fifo = Arc::new(BoundedFifo::<i32, 1>::new());
        assert_eq!(full_fifo.try_push(1), Ok(()));

        let prod_ready = Arc::new(AtomicUsize::new(0));
        let f_push = Arc::clone(&full_fifo);
        let r_push = Arc::clone(&prod_ready);
        let push_waiter = thread::spawn(move || {
            r_push.fetch_add(1, Ordering::SeqCst);
            f_push.push(2)
        });

        let f_push_timed = Arc::clone(&full_fifo);
        let r_push_timed = Arc::clone(&prod_ready);
        let push_timed_waiter = thread::spawn(move || {
            r_push_timed.fetch_add(1, Ordering::SeqCst);
            f_push_timed.push_timeout(3, Duration::from_secs(5))
        });

        while prod_ready.load(Ordering::SeqCst) < 2 {
            thread::yield_now();
        }
        thread::sleep(Duration::from_millis(15));

        poison_fifo(&full_fifo);
        full_fifo.close();

        assert_eq!(push_waiter.join().ok(), Some(Err(PushError::Closed(2))));
        assert_eq!(
            push_timed_waiter.join().ok(),
            Some(Err(PushTimeoutError::Closed(3)))
        );

        let empty_fifo = Arc::new(BoundedFifo::<i32, 1>::new());
        let cons_ready = Arc::new(AtomicUsize::new(0));
        let f_pop = Arc::clone(&empty_fifo);
        let r_pop = Arc::clone(&cons_ready);
        let pop_waiter = thread::spawn(move || {
            r_pop.fetch_add(1, Ordering::SeqCst);
            f_pop.pop()
        });

        let f_pop_timed = Arc::clone(&empty_fifo);
        let r_pop_timed = Arc::clone(&cons_ready);
        let pop_timed_waiter = thread::spawn(move || {
            r_pop_timed.fetch_add(1, Ordering::SeqCst);
            f_pop_timed.pop_timeout(Duration::from_secs(5))
        });

        while cons_ready.load(Ordering::SeqCst) < 2 {
            thread::yield_now();
        }
        thread::sleep(Duration::from_millis(15));

        poison_fifo(&empty_fifo);
        empty_fifo.close();

        assert_eq!(pop_waiter.join().ok(), Some(Err(PopError::Closed)));
        assert_eq!(
            pop_timed_waiter.join().ok(),
            Some(Err(PopTimeoutError::Closed))
        );
    }
}
