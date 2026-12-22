//! Named shared-memory channel lifecycle and mapping handle.

use crate::shm_pubsub::config::ShmPubSubConfig;
use crate::shm_pubsub::error::ShmPubSubError;
use crate::shm_pubsub::layout::{self, ChannelView};
use crate::shm_pubsub::posix::{self, SharedMemoryRegion};
use core::sync::atomic::Ordering;
use std::sync::Arc;

/// A process's handle to a named shared-memory channel.
///
/// Owns the underlying `SharedMemoryRegion`. Destroying `ShmChannel` unmaps
/// memory without unlinking the channel name (SHMPS-REQ-019).
#[derive(Clone, Debug)]
pub struct ShmChannel {
    name: String,
    region: Arc<SharedMemoryRegion>,
    view: ChannelView,
}

impl ShmChannel {
    /// Creates, truncates, pre-faults, wires (`mlock`), and initializes a new channel.
    ///
    /// # Errors
    /// Returns `ShmPubSubError` if the name or geometry is invalid, if the channel
    /// already exists, or if memory locking fails.
    pub fn create(name: &str, config: ShmPubSubConfig) -> Result<Self, ShmPubSubError> {
        posix::validate_name(name)?;
        if !config.is_valid() {
            return Err(ShmPubSubError::InvalidArgument);
        }

        let bytes = layout::region_bytes(&config);
        let region = SharedMemoryRegion::create(name, bytes, config.memory_lock)?;
        layout::initialize_layout(region.base(), &config);

        let view = ChannelView {
            base: region.base(),
            slot_mask: config.slot_count - 1,
            slot_size: config.slot_size,
            slot_stride: layout::slot_stride_for(config.slot_size),
        };

        Ok(Self {
            name: name.to_string(),
            region: Arc::new(region),
            view,
        })
    }

    /// Creates an initialized channel backed by a cache-line-aligned in-memory allocation.
    ///
    /// Exercises the identical binary layout, header atomics, and seqlock ring-buffer
    /// invariants as [`ShmChannel::create`] without invoking POSIX `shm_open`/`mmap`,
    /// enabling full strict-provenance verification under Miri.
    ///
    /// # Errors
    /// Returns `ShmPubSubError` if `name` or `config` is invalid or allocation fails.
    pub fn create_in_memory(name: &str, config: ShmPubSubConfig) -> Result<Self, ShmPubSubError> {
        posix::validate_name(name)?;
        if !config.is_valid() {
            return Err(ShmPubSubError::InvalidArgument);
        }

        let bytes = layout::region_bytes(&config);
        let region = SharedMemoryRegion::create_in_memory(bytes)?;
        layout::initialize_layout(region.base(), &config);

        let view = ChannelView {
            base: region.base(),
            slot_mask: config.slot_count - 1,
            slot_size: config.slot_size,
            slot_stride: layout::slot_stride_for(config.slot_size),
        };

        Ok(Self {
            name: name.to_string(),
            region: Arc::new(region),
            view,
        })
    }

    /// Re-validates and opens an independent handle over this channel's backing region,
    /// discovering geometry from the shared `ChannelHeader` just like [`ShmChannel::open`].
    ///
    /// # Errors
    /// Returns `ShmPubSubError::LayoutMismatch` if the header magic, version, or geometry is invalid.
    pub fn reopen_in_memory(&self) -> Result<Self, ShmPubSubError> {
        posix::prefault_by_reading(self.region.base(), self.region.size());
        Self::from_existing_region(&self.name, Arc::clone(&self.region))
    }

    /// Opens and maps an existing channel, discovering its geometry from the header.
    ///
    /// # Errors
    /// Returns `ShmPubSubError` if the name is invalid, the channel is missing,
    /// the segment is corrupt/incompatible, or memory locking fails.
    pub fn open(name: &str) -> Result<Self, ShmPubSubError> {
        Self::open_with_options(name, true)
    }

    /// Opens an existing channel with explicit control over `memory_lock`.
    ///
    /// # Errors
    /// Returns `ShmPubSubError` if the name is invalid, the channel is missing,
    /// the segment is corrupt/incompatible, or memory locking fails.
    pub fn open_with_options(name: &str, memory_lock: bool) -> Result<Self, ShmPubSubError> {
        posix::validate_name(name)?;
        let region = SharedMemoryRegion::open(name, memory_lock)?;
        Self::from_existing_region(name, Arc::new(region))
    }

    /// Validates an existing mapped region's header and constructs a `ShmChannel`.
    #[allow(unsafe_code, clippy::cast_ptr_alignment)]
    fn from_existing_region(
        name: &str,
        region: Arc<SharedMemoryRegion>,
    ) -> Result<Self, ShmPubSubError> {
        if !layout::layout_is_valid(region.base(), region.size()) {
            return Err(ShmPubSubError::LayoutMismatch);
        }

        // SAFETY:
        // 1. `layout_is_valid` verified that `region.base()` is non-null, `region.size() >= HEADER_BYTES`,
        //    and `magic == MAGIC` with `Acquire` ordering.
        // 2. Geometry fields (`slot_count`, `slot_size`, `slot_stride`) are immutable after `magic` is published.
        let header = unsafe { &*(region.base().cast::<layout::ChannelHeader>()) };
        let slot_count = header.slot_count as usize;
        let slot_size = header.slot_size as usize;
        let slot_stride = header.slot_stride as usize;

        let view = ChannelView {
            base: region.base(),
            slot_mask: slot_count - 1,
            slot_size,
            slot_stride,
        };

        Ok(Self {
            name: name.to_string(),
            region,
            view,
        })
    }

    /// Unlinks the named channel from the POSIX shared-memory filesystem (SHMPS-REQ-006).
    ///
    /// # Errors
    /// Returns `NotFound` if no segment with this name exists, or `OsError`.
    pub fn unlink(name: &str) -> Result<(), ShmPubSubError> {
        SharedMemoryRegion::unlink(name)
    }

    /// Returns the name this channel was opened with.
    #[must_use]
    pub fn name(&self) -> &str {
        &self.name
    }

    /// Returns the geometry configuration of this channel.
    #[must_use]
    pub fn config(&self) -> ShmPubSubConfig {
        let header = self.view.header();
        ShmPubSubConfig {
            slot_count: header.slot_count as usize,
            slot_size: header.slot_size as usize,
            memory_lock: true,
        }
    }

    /// Closes the channel for all processes: stops publishing, wakes blocked readers,
    /// and allows readers to drain committed samples (SHMPS-REQ-014).
    pub fn close(&self) {
        self.view.header().closed.store(1, Ordering::Release);
    }

    /// Returns whether any process has called `close()`.
    #[must_use]
    pub fn is_closed(&self) -> bool {
        self.view.header().closed.load(Ordering::Acquire) != 0
    }

    /// Internal accessor for the channel's view.
    #[must_use]
    pub const fn view(&self) -> ChannelView {
        self.view
    }

    /// Package-internal accessor to retain shared-memory mapping ownership in handles.
    #[must_use]
    pub(super) const fn region(&self) -> &Arc<SharedMemoryRegion> {
        &self.region
    }
}
