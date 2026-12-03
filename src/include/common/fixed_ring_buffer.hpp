#pragma once

/// @file fixed_ring_buffer.hpp
/// @brief Fixed-capacity, non-overwriting FIFO ring buffer for trivially
/// copyable types.
///
/// `common::container::FixedRingBuffer<T>` is a single-threaded circular queue
/// backed by a contiguous buffer allocated once during `create()`. Once
/// constructed, all steady-state operations run in `O(1)` time with zero heap
/// allocations and report empty/full conditions through `std::expected` rather
/// than throwing exceptions.
///
/// Design summary:
///   - Non-overwriting: `push_back()` fails with `kBufferIsFull` when full
///     instead of evicting the oldest element.
///   - Factory-only construction: `create()` validates `capacity >= 1` before
///     allocating backing storage.
///   - Circular indexing: `read_ptr_` tracks the oldest element and
///     `write_ptr_` tracks the next free slot, wrapping at `data_.size()`
///     without integer division. Because `T` is trivially copyable (and
///     therefore trivially destructible), `pop_front()` advances `read_ptr_`
///     without explicit element destruction.
///
/// Memory & complexity:
///   - `create(capacity)`: `O(capacity)` time and one contiguous allocation of
///     `capacity * sizeof(T)` bytes.
///   - All other operations (`is_empty`, `is_full`, `size`, `capacity`,
///     `front`, `back`, `push_back`, `pop_front`): `O(1)` time, zero heap
///     allocations, `noexcept`.
///
/// Thread safety:
///   - Not internally synchronized. Concurrent `const` queries are safe without
///     external locking; any concurrent mutation requires external
///     synchronization.
///
/// Error handling:
///   - Steady-state operations are `noexcept` and report invalid state or
///     arguments via `std::expected<..., RingBufferError>` so callers can
///     compile with `-fno-exceptions`.

#include <concepts>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <type_traits>
#include <vector>

namespace common::container {

/// @brief Error codes returned by `FixedRingBuffer` operations.
enum class RingBufferError : uint8_t {
  /// Invalid configuration argument (e.g., `capacity < 1` passed to
  /// `create()`).
  kInvalidArgument,
  /// Read or removal attempted while the buffer contains no elements.
  kBufferIsEmpty,
  /// Insertion attempted while the buffer is already at capacity.
  kBufferIsFull
};

/// @brief Fixed-capacity FIFO circular buffer backed by contiguous storage.
///
/// Allocates `capacity` contiguous slots once inside `create()` and reuses
/// those slots in circular FIFO order without reallocating or resizing. All
/// accessors and mutators execute in `O(1)` time and return `std::expected` on
/// empty/full conditions.
///
/// Class invariants (for a non-moved-from instance):
///   - `data_.size() >= 1` and never changes after construction.
///   - `0 <= size_ <= data_.size()`.
///   - `0 <= read_ptr_ < data_.size()` and `0 <= write_ptr_ < data_.size()`.
///   - `write_ptr_ == (read_ptr_ + size_) % data_.size()`.
///
/// @tparam T Trivially copyable element type stored in the ring buffer.
template <typename T>
  requires std::is_trivially_copyable_v<T> && std::semiregular<T>
class FixedRingBuffer {
 public:
  /// @brief Creates an empty `FixedRingBuffer` with the requested capacity.
  ///
  /// Performs the sole heap allocation for the buffer's lifetime, sizing the
  /// underlying contiguous storage to exactly `capacity` elements.
  ///
  /// Note: `capacity == 0` and capacities exceeding
  /// `std::vector<T>::max_size()` are rejected with
  /// `RingBufferError::kInvalidArgument`. Physical host OOM during
  /// backing-vector allocation for an otherwise in-range capacity is not caught
  /// so this header compiles cleanly under `-fno-exceptions`.
  ///
  /// @param capacity Maximum number of elements the buffer can hold (must be in
  ///        `[1, std::vector<T>{}.max_size()]`).
  /// @return Initialized empty buffer, or `RingBufferError::kInvalidArgument`
  ///         when `capacity < 1` or `capacity > std::vector<T>{}.max_size()`.
  [[nodiscard]] static auto create(size_t capacity)
      -> std::expected<FixedRingBuffer<T>, RingBufferError> {
    if (capacity < 1uz || capacity > std::vector<T>{}.max_size()) [[unlikely]] {
      return std::unexpected(RingBufferError::kInvalidArgument);
    }
    return FixedRingBuffer(capacity);
  }

  /// @brief Returns `true` when the buffer holds no elements (`size() == 0`).
  /// @return `true` if empty; `false` otherwise.
  [[nodiscard]] auto is_empty() const noexcept -> bool { return size_ == 0uz; }

  /// @brief Returns `true` when the buffer is at capacity
  /// (`size() == capacity()`).
  /// @return `true` if full; `false` otherwise.
  [[nodiscard]] auto is_full() const noexcept -> bool {
    return size_ == data_.size();
  }

  /// @brief Returns the number of elements currently stored in the buffer.
  /// @return Active element count in `[0, capacity()]`.
  [[nodiscard]] auto size() const noexcept -> size_t { return size_; }

  /// @brief Returns the fixed maximum number of elements the buffer can hold.
  /// @return Slot capacity fixed at `create()`.
  [[nodiscard]] auto capacity() const noexcept -> size_t {
    return data_.size();
  }

  /// @brief Returns a copy of the oldest (front) element without removing it.
  ///
  /// @return The front element by value, or
  ///         `RingBufferError::kBufferIsEmpty` if the buffer is empty.
  [[nodiscard]] auto front() const noexcept
      -> std::expected<T, RingBufferError> {
    if (is_empty()) [[unlikely]] {
      return std::unexpected(RingBufferError::kBufferIsEmpty);
    }
    return data_[read_ptr_];
  }

  /// @brief Returns a copy of the newest (back) element without removing it.
  ///
  /// @return The most recently pushed element by value, or
  ///         `RingBufferError::kBufferIsEmpty` if the buffer is empty.
  [[nodiscard]] auto back() const noexcept
      -> std::expected<T, RingBufferError> {
    if (is_empty()) [[unlikely]] {
      return std::unexpected(RingBufferError::kBufferIsEmpty);
    }
    // `write_ptr_` points one slot past the newest element; wrap to the end of
    // the backing array when `write_ptr_` is at index 0.
    const auto last =
        (write_ptr_ == 0uz) ? (data_.size() - 1uz) : (write_ptr_ - 1uz);
    return data_[last];
  }

  /// @brief Appends a copy of `value` to the back of the buffer.
  ///
  /// Non-overwriting: if the buffer is already full, no existing element is
  /// modified and `kBufferIsFull` is returned. Executes in `O(1)` time without
  /// allocating.
  ///
  /// @param value Element to copy into the next write slot.
  /// @return Empty expected on success, or `RingBufferError::kBufferIsFull` if
  ///         the buffer is already at capacity.
  [[nodiscard]] auto push_back(T value) noexcept
      -> std::expected<void, RingBufferError> {
    if (is_full()) [[unlikely]] {
      return std::unexpected(RingBufferError::kBufferIsFull);
    }
    data_[write_ptr_] = value;
    // Advance write cursor with branch-based wrap-around (avoids division).
    if (++write_ptr_ == data_.size()) {
      write_ptr_ = 0uz;
    }
    ++size_;
    return {};
  }

  /// @brief Removes the oldest (front) element from the buffer.
  ///
  /// Executes in `O(1)` time without allocating. Because `T` is trivially
  /// copyable (and therefore trivially destructible), the slot is left in
  /// place and reused on a future `push_back()`.
  ///
  /// @return Empty expected on success, or `RingBufferError::kBufferIsEmpty`
  ///         if the buffer is empty.
  [[nodiscard]] auto pop_front() noexcept
      -> std::expected<void, RingBufferError> {
    if (is_empty()) [[unlikely]] {
      return std::unexpected(RingBufferError::kBufferIsEmpty);
    }
    // Advance read cursor with branch-based wrap-around (avoids division).
    if (++read_ptr_ == data_.size()) {
      read_ptr_ = 0uz;
    }
    --size_;
    return {};
  }

 private:
  /// @brief Constructs a buffer with `capacity` value-initialized slots.
  /// @pre `capacity >= 1` (enforced by `create()`).
  explicit FixedRingBuffer(size_t capacity) : data_(capacity) {}

  /// Contiguous backing storage; length is fixed to `capacity` after creation.
  std::vector<T> data_;
  /// Number of active elements currently stored (`0 <= size_ <= data_.size()`).
  size_t size_{0uz};
  /// Index of the oldest (front) element in `[0, data_.size())`.
  size_t read_ptr_{0uz};
  /// Index of the next slot to write in `[0, data_.size())`; invariant:
  /// `write_ptr_ == (read_ptr_ + size_) % data_.size()`.
  size_t write_ptr_{0uz};
};

}  // namespace common::container
