//! Single-Producer / Multi-Subscriber (SPMS) Shared-Memory Pub/Sub IPC.
//!
//! Provides lock-free, zero-copy, real-time shared-memory pub/sub communication
//! across threads and processes adhering strictly to `docs/systems/shm_pubsub.md`.

pub mod backoff;
pub mod channel;
pub mod config;
pub mod error;
pub mod layout;
pub mod posix;
pub mod publisher;
pub mod subscriber;

pub use self::backoff::Backoff;
pub use self::channel::ShmChannel;
pub use self::config::{
    MAX_SLOT_COUNT, MAX_SLOT_SIZE, MIN_SLOT_COUNT, ShmConfig, ShmPubSubConfig, ShmReadMode,
    ShmSample,
};
pub use self::error::ShmPubSubError;
pub use self::layout::ChannelView;
pub use self::publisher::{ShmProducer, ShmPublisher};
pub use self::subscriber::{ShmConsumer, ShmSubscriber};
