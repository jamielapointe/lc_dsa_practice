//! Lock-free subscriber handle and seqlock read protocol for shared-memory pub/sub channels.

use crate::shm_pubsub::backoff::Backoff;
use crate::shm_pubsub::channel::ShmChannel;
use crate::shm_pubsub::config::{ShmReadMode, ShmSample};
use crate::shm_pubsub::error::ShmPubSubError;
use crate::shm_pubsub::layout::{self, ChannelView};
use crate::shm_pubsub::posix::SharedMemoryRegion;
use core::sync::atomic::Ordering;
use std::sync::Arc;
use std::time::{Duration, Instant};

/// Type alias for [`ShmSubscriber`] for Producer/Consumer nomenclature parity.
pub type ShmConsumer = ShmSubscriber;

/// Outcome of attempting to read a specific slot in the seqlock protocol.
enum ReadOutcome {
    Ok(usize),
    BufferTooSmall,
    Overwritten,
    NotReady,
}

/// Executes the R1-R4 lock-free seqlock read protocol on one slot.
fn read_slot(view: &ChannelView, sequence: u64, buffer: &mut [u8]) -> ReadOutcome {
    let slot = view.slot_for(sequence);
    let wanted = 2 * sequence;

    // (R1) Initial sequence check (Acquire).
    let v1 = slot.header.seq.load(Ordering::Acquire);
    if v1 != wanted {
        return if v1 > wanted {
            ReadOutcome::Overwritten
        } else {
            ReadOutcome::NotReady
        };
    }

    // (R2) Load size and copy payload words (Relaxed).
    let size = slot.header.size.load(Ordering::Relaxed) as usize;
    let size_plausible = size <= view.slot_size;
    let fits = size_plausible && size <= buffer.len();

    if fits {
        layout::load_payload(slot.words, &mut buffer[..size]);
    }

    // (R3) Acquire fence prevents payload loads from reordering past the second check.
    core::sync::atomic::fence(Ordering::Acquire);

    // (R4) Second sequence check (Relaxed).
    let v2 = slot.header.seq.load(Ordering::Relaxed);
    if v2 != v1 || !size_plausible {
        return ReadOutcome::Overwritten;
    }

    if !fits {
        return ReadOutcome::BufferTooSmall;
    }

    ReadOutcome::Ok(size)
}

/// An independent subscriber handle with a private cursor. Lock-free.
///
/// Holds no shared consumer state: crashing subscribers do not affect other consumers or publisher.
#[derive(Debug)]
pub struct ShmSubscriber {
    _region: Arc<SharedMemoryRegion>,
    view: ChannelView,
    next_sequence: u64,
    mode: ShmReadMode,
    slot_count: usize,
}

impl ShmSubscriber {
    /// Attaches a new subscriber to `channel`.
    ///
    /// Starts at the next sample to be published after attaching (no history replay, A-6).
    ///
    /// # Errors
    /// Returns `ShmPubSubError` if channel cannot be accessed.
    pub fn attach(channel: &ShmChannel, mode: ShmReadMode) -> Result<Self, ShmPubSubError> {
        let view = channel.view();
        let newest = view.header().published.load(Ordering::Acquire);
        let slot_count = view.slot_mask + 1;

        Ok(Self {
            _region: Arc::clone(channel.region()),
            view,
            next_sequence: newest + 1,
            mode,
            slot_count,
        })
    }

    /// Attempts to read the next sample without blocking (SHMPS-REQ-012).
    ///
    /// Detects overruns and torn reads via per-slot seqlocks, skipping to the newest sample.
    ///
    /// # Errors
    /// Returns `WouldBlock` if nothing new is published, `BufferTooSmall` if `buffer` is too small
    /// (sample is not consumed, cursor not advanced), or `Closed` if closed and drained.
    pub fn try_receive(&mut self, buffer: &mut [u8]) -> Result<ShmSample, ShmPubSubError> {
        let header = self.view.header();
        let mut cursor = self.next_sequence;
        let mut missed = 0u64;
        let mut force_newest = false;

        loop {
            // Must load closed BEFORE published (SHMPS-REQ-014 drain semantics).
            let closed = header.closed.load(Ordering::Acquire) != 0;
            let head = header.published.load(Ordering::Acquire);

            if head < cursor {
                return Err(if closed {
                    ShmPubSubError::Closed
                } else {
                    ShmPubSubError::WouldBlock
                });
            }

            let lag = head - cursor;
            let lapped = lag >= self.slot_count as u64;

            if lag > 0 && (lapped || force_newest || self.mode == ShmReadMode::Latest) {
                missed += lag;
                cursor = head;
            }

            match read_slot(&self.view, cursor, buffer) {
                ReadOutcome::Ok(size) => {
                    self.next_sequence = cursor + 1;
                    return Ok(ShmSample {
                        sequence: cursor,
                        size,
                        missed,
                    });
                }
                ReadOutcome::BufferTooSmall => {
                    // Buffer too small does NOT advance cursor or consume sample.
                    return Err(ShmPubSubError::BufferTooSmall);
                }
                ReadOutcome::NotReady => {
                    return Err(if closed {
                        ShmPubSubError::Closed
                    } else {
                        ShmPubSubError::WouldBlock
                    });
                }
                ReadOutcome::Overwritten => {
                    force_newest = true;
                }
            }
        }
    }

    /// Waits up to `timeout` for a sample using bounded backoff (SHMPS-REQ-013).
    ///
    /// If `Instant::now() + timeout` overflows (for example `Duration::MAX`), the
    /// deadline saturates deterministically to an unbounded wait until a sample arrives
    /// or the channel closes.
    ///
    /// # Errors
    /// Returns `TimedOut` if `timeout` expires, `BufferTooSmall` if `buffer` is smaller than payload,
    /// or `Closed` if the channel is closed.
    pub fn receive_for(
        &mut self,
        buffer: &mut [u8],
        timeout: Duration,
    ) -> Result<ShmSample, ShmPubSubError> {
        self.receive_until(buffer, Instant::now().checked_add(timeout))
    }

    /// Alias for `receive_for`.
    ///
    /// # Errors
    /// Returns `TimedOut` if `timeout` expires, `BufferTooSmall` if `buffer` is smaller than payload,
    /// or `Closed` if the channel is closed.
    pub fn receive_timeout(
        &mut self,
        buffer: &mut [u8],
        timeout: Duration,
    ) -> Result<ShmSample, ShmPubSubError> {
        self.receive_for(buffer, timeout)
    }

    /// Blocks until a sample arrives or the channel is closed (SHMPS-REQ-013).
    ///
    /// # Errors
    /// Returns `BufferTooSmall` if `buffer` is smaller than payload, or `Closed` if channel is closed.
    pub fn receive(&mut self, buffer: &mut [u8]) -> Result<ShmSample, ShmPubSubError> {
        self.receive_until(buffer, None)
    }

    /// Internal polling loop with bounded exponential backoff.
    fn receive_until(
        &mut self,
        buffer: &mut [u8],
        deadline: Option<Instant>,
    ) -> Result<ShmSample, ShmPubSubError> {
        let mut backoff = Backoff::new();
        loop {
            match self.try_receive(buffer) {
                Ok(sample) => return Ok(sample),
                Err(ShmPubSubError::WouldBlock) => {
                    if deadline.is_some_and(|dl| Instant::now() >= dl) {
                        return Err(ShmPubSubError::TimedOut);
                    }
                    backoff.wait(deadline);
                }
                Err(err) => return Err(err),
            }
        }
    }

    /// Returns the sequence number this subscriber expects next.
    #[must_use]
    pub const fn next_sequence(&self) -> u64 {
        self.next_sequence
    }

    /// Returns the active read mode.
    #[must_use]
    pub const fn mode(&self) -> ShmReadMode {
        self.mode
    }
}

#[cfg(test)]
mod tests {
    use super::ShmSubscriber;
    use crate::shm_pubsub::channel::ShmChannel;
    use crate::shm_pubsub::config::{ShmPubSubConfig, ShmReadMode, ShmSample};
    use crate::shm_pubsub::error::ShmPubSubError;
    use crate::shm_pubsub::publisher::ShmPublisher;
    use core::sync::atomic::{AtomicBool, Ordering};
    use std::sync::Arc;
    use std::thread;
    use std::time::Duration;

    #[test]
    fn receive_for_handles_overflowing_durations_without_panicking() {
        let config = ShmPubSubConfig::new(4, 64);
        let Ok(channel) = ShmChannel::create_in_memory("/unit_overflow_timeout", config) else {
            return;
        };
        let Ok(mut subscriber) = ShmSubscriber::attach(&channel, ShmReadMode::InOrder) else {
            return;
        };
        let Ok(mut publisher) = ShmPublisher::attach(&channel) else {
            return;
        };

        let mut buf = [0u8; 64];
        assert_eq!(
            subscriber.receive_for(&mut buf, Duration::ZERO),
            Err(ShmPubSubError::TimedOut)
        );

        assert_eq!(publisher.publish(b"max-timeout-sample"), Ok(1));
        let sample = subscriber.receive_for(&mut buf, Duration::MAX);
        assert_eq!(
            sample,
            Ok(ShmSample {
                sequence: 1,
                size: 18,
                missed: 0,
            })
        );
        assert_eq!(&buf[..18], b"max-timeout-sample");

        let entered = Arc::new(AtomicBool::new(false));
        let entered_worker = Arc::clone(&entered);
        let Ok(reopened) = channel.reopen_in_memory() else {
            return;
        };
        let waiter = thread::spawn(move || {
            let Ok(mut sub) = ShmSubscriber::attach(&reopened, ShmReadMode::InOrder) else {
                return Err(ShmPubSubError::InvalidArgument);
            };
            entered_worker.store(true, Ordering::Release);
            let mut rx = [0u8; 64];
            sub.receive_timeout(&mut rx, Duration::MAX)
        });

        while !entered.load(Ordering::Acquire) {
            thread::yield_now();
        }
        thread::sleep(Duration::from_millis(5));
        channel.close();

        assert_eq!(waiter.join().ok(), Some(Err(ShmPubSubError::Closed)));
    }
}
