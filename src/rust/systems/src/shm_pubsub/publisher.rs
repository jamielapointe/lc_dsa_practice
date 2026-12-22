//! Wait-free single-publisher handle for shared-memory pub/sub channels.

use crate::shm_pubsub::channel::ShmChannel;
use crate::shm_pubsub::error::ShmPubSubError;
use crate::shm_pubsub::layout::{self, ChannelView};
use crate::shm_pubsub::posix::SharedMemoryRegion;
use core::sync::atomic::Ordering;
use std::sync::Arc;

/// Type alias for [`ShmPublisher`] for Producer/Consumer nomenclature parity.
pub type ShmProducer = ShmPublisher;

/// The exclusive single-publisher handle for a channel. Wait-free.
///
/// Guaranteed to never block, loop on shared state, or invoke syscalls during steady-state
/// operations. Automatically releases the publisher role on `Drop` (SHMPS-REQ-007).
#[derive(Debug)]
pub struct ShmPublisher {
    _region: Arc<SharedMemoryRegion>,
    view: ChannelView,
    next_sequence: u64,
    owner_pid: i64,
}

impl ShmPublisher {
    /// Attaches as the single publisher to `channel`.
    ///
    /// Claims ownership via atomic CAS on `publisher_pid`. If held by a dead process,
    /// safely takes over and recovers sequence numbering past any uncommitted slot (SHMPS-REQ-020).
    ///
    /// # Errors
    /// Returns `PublisherExists` if another live publisher is attached, or `Closed` if closed.
    pub fn attach(channel: &ShmChannel) -> Result<Self, ShmPubSubError> {
        let view = channel.view();
        let header = view.header();

        if header.closed.load(Ordering::Acquire) != 0 {
            return Err(ShmPubSubError::Closed);
        }

        let me = SharedMemoryRegion::current_process_id();
        let mut holder = 0;

        if let Err(actual) =
            header
                .publisher_pid
                .compare_exchange(holder, me, Ordering::AcqRel, Ordering::Acquire)
        {
            holder = actual;
            if holder == me || SharedMemoryRegion::process_alive(holder) {
                return Err(ShmPubSubError::PublisherExists);
            }

            // Holder is dead: attempt takeover CAS.
            if header
                .publisher_pid
                .compare_exchange(holder, me, Ordering::AcqRel, Ordering::Acquire)
                .is_err()
            {
                return Err(ShmPubSubError::PublisherExists);
            }
        }

        let next_sequence = layout::recover_next_sequence(&view);
        Ok(Self {
            _region: Arc::clone(channel.region()),
            view,
            next_sequence,
            owner_pid: me,
        })
    }

    /// Copies `payload` into the next slot and assigns a monotonic sequence number.
    ///
    /// Strictly wait-free (SHMPS-REQ-009, SHMPS-REQ-025): executes in $O(\text{payload})$ steps
    /// with zero system calls, zero mutexes, and zero CAS retry loops.
    ///
    /// # Errors
    /// Returns `PayloadTooLarge` if `payload.len() > slot_size`, or `Closed` if the channel is closed.
    #[allow(clippy::cast_possible_truncation)]
    pub fn publish(&mut self, payload: &[u8]) -> Result<u64, ShmPubSubError> {
        if payload.len() > self.view.slot_size {
            return Err(ShmPubSubError::PayloadTooLarge);
        }

        let header = self.view.header();
        if header.closed.load(Ordering::Relaxed) != 0 {
            return Err(ShmPubSubError::Closed);
        }

        let sequence = self.next_sequence;
        let slot = self.view.slot_for(sequence);

        // (W1) Mark slot in progress with odd sequence.
        slot.header.seq.store((2 * sequence) - 1, Ordering::Relaxed);

        // (W2) Release fence guarantees odd mark is visible before any payload stores.
        core::sync::atomic::fence(Ordering::Release);

        // (W3) Store payload words and size as relaxed atomics.
        layout::store_payload(slot.words, payload);
        slot.header
            .size
            .store(payload.len() as u32, Ordering::Relaxed);

        // (W4) Mark slot committed with even sequence.
        slot.header.seq.store(2 * sequence, Ordering::Release);

        // (W5) Publish head sequence to subscribers.
        header.published.store(sequence, Ordering::Release);

        self.next_sequence = sequence + 1;
        Ok(sequence)
    }

    /// Returns the sequence number that will be assigned to the next sample.
    #[must_use]
    pub const fn next_sequence(&self) -> u64 {
        self.next_sequence
    }

    /// Closes the channel.
    pub fn close(&self) {
        self.view.header().closed.store(1, Ordering::Release);
    }
}

impl Drop for ShmPublisher {
    fn drop(&mut self) {
        // Fork-safety: Only release if this process claimed the role.
        if self.owner_pid == SharedMemoryRegion::current_process_id() {
            let _ = self.view.header().publisher_pid.compare_exchange(
                self.owner_pid,
                0,
                Ordering::Release,
                Ordering::Relaxed,
            );
        }
    }
}
