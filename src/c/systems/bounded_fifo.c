/**
 * @file bounded_fifo.c
 * @brief Implementation of fixed-capacity, thread-safe MPMC bounded FIFO in ISO
 * C23 using CLOCK_MONOTONIC condition waits.
 */

#include "systems/bounded_fifo.h"

#include <errno.h>  // IWYU pragma: keep
#include <pthread.h>
#include <stdckdint.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <time.h>  // IWYU pragma: keep

#include "systems/platform.h"

static constexpr int64_t kNsPerSec = 1'000'000'000LL;

[[nodiscard]] static bool compute_monotonic_deadline(
    int64_t timeout_ns, struct timespec* out_deadline) {
  struct timespec now = {};
  if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
    return false;
  }

  int64_t now_sec_ns = 0;
  int64_t now_ns = 0;
  int64_t deadline_ns = 0;
  if (ckd_mul(&now_sec_ns, (int64_t)now.tv_sec, kNsPerSec) ||
      ckd_add(&now_ns, now_sec_ns, (int64_t)now.tv_nsec) ||
      ckd_add(&deadline_ns, now_ns, timeout_ns)) {
    return false;
  }

  const int64_t target_sec = deadline_ns / kNsPerSec;
  const int64_t target_nsec = deadline_ns % kNsPerSec;
  time_t checked_sec = 0;
  if (ckd_add(&checked_sec, (time_t)0, target_sec)) {
    return false;
  }

  out_deadline->tv_sec = checked_sec;
  out_deadline->tv_nsec = (long)target_nsec;
  return true;
}

[[nodiscard]] static int init_monotonic_cond(pthread_cond_t* cond) {
#if !defined(__APPLE__) && SYSTEMS_HAS_CONDATTR_SETCLOCK
  pthread_condattr_t attr = {};
  int rc = pthread_condattr_init(&attr);
  if (rc != 0) {
    return rc;
  }
  rc = pthread_condattr_setclock(&attr, CLOCK_MONOTONIC);
  if (rc != 0) {
    (void)pthread_condattr_destroy(&attr);
    return rc;
  }
  rc = pthread_cond_init(cond, &attr);
  (void)pthread_condattr_destroy(&attr);
  return rc;
#else
  return pthread_cond_init(cond, nullptr);
#endif
}

[[nodiscard]] static int cond_timedwait_monotonic(
    pthread_cond_t* cond, pthread_mutex_t* mutex,
    const struct timespec* deadline) {
#if !defined(__APPLE__) && SYSTEMS_HAS_CONDATTR_SETCLOCK
  return pthread_cond_timedwait(cond, mutex, deadline);
#else
  struct timespec now = {};
  if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
    return EINVAL;
  }
  if (now.tv_sec > deadline->tv_sec ||
      (now.tv_sec == deadline->tv_sec && now.tv_nsec >= deadline->tv_nsec)) {
    return ETIMEDOUT;
  }

  struct timespec rem = {
      .tv_sec = deadline->tv_sec - now.tv_sec,
      .tv_nsec = deadline->tv_nsec - now.tv_nsec,
  };
  if (rem.tv_nsec < 0L) {
    rem.tv_sec -= 1;
    rem.tv_nsec += (long)kNsPerSec;
  }
  return pthread_cond_timedwait_relative_np(cond, mutex, &rem);
#endif
}

[[nodiscard]] enum bounded_fifo_status bounded_fifo_init(
    struct bounded_fifo* fifo, void* buffer, size_t capacity,
    size_t elem_size) {
  if (fifo == nullptr || buffer == nullptr) {
    return BOUNDED_FIFO_ERR_NULL_PTR;
  }
  if (capacity == 0U || elem_size == 0U) {
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }

  size_t total_bytes = 0U;
  if (ckd_mul(&total_bytes, capacity, elem_size)) {
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }

  fifo->buffer = (uint8_t*)buffer;
  fifo->capacity = capacity;
  fifo->elem_size = elem_size;
  fifo->head = 0U;
  fifo->tail = 0U;
  fifo->count = 0U;
  fifo->closed = false;

  int rc = pthread_mutex_init(&fifo->mutex, nullptr);
  if (rc != 0) {
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }

  rc = init_monotonic_cond(&fifo->not_empty);
  if (rc != 0) {
    (void)pthread_mutex_destroy(&fifo->mutex);
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }

  rc = init_monotonic_cond(&fifo->not_full);
  if (rc != 0) {
    (void)pthread_cond_destroy(&fifo->not_empty);
    (void)pthread_mutex_destroy(&fifo->mutex);
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }

  return BOUNDED_FIFO_OK;
}

void bounded_fifo_destroy(struct bounded_fifo* fifo) {
  if (fifo == nullptr) {
    return;
  }
  (void)pthread_cond_destroy(&fifo->not_full);
  (void)pthread_cond_destroy(&fifo->not_empty);
  (void)pthread_mutex_destroy(&fifo->mutex);
}

[[nodiscard]] enum bounded_fifo_status bounded_fifo_try_push(
    struct bounded_fifo* fifo, const void* elem) {
  if (fifo == nullptr || elem == nullptr) {
    return BOUNDED_FIFO_ERR_NULL_PTR;
  }

  if (pthread_mutex_lock(&fifo->mutex) != 0) {
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }
  if (fifo->closed) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_CLOSED;
  }
  if (fifo->count == fifo->capacity) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_FULL;
  }

  const size_t offset = fifo->tail * fifo->elem_size;
  memcpy(fifo->buffer + offset, elem, fifo->elem_size);
  fifo->tail = (fifo->tail + 1U) % fifo->capacity;
  fifo->count++;

  (void)pthread_cond_signal(&fifo->not_empty);
  (void)pthread_mutex_unlock(&fifo->mutex);
  return BOUNDED_FIFO_OK;
}

[[nodiscard]] enum bounded_fifo_status bounded_fifo_push(
    struct bounded_fifo* fifo, const void* elem) {
  if (fifo == nullptr || elem == nullptr) {
    return BOUNDED_FIFO_ERR_NULL_PTR;
  }

  if (pthread_mutex_lock(&fifo->mutex) != 0) {
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }
  while (!fifo->closed && fifo->count == fifo->capacity) {
    if (pthread_cond_wait(&fifo->not_full, &fifo->mutex) != 0) {
      (void)pthread_mutex_unlock(&fifo->mutex);
      return BOUNDED_FIFO_ERR_INVALID_ARG;
    }
  }

  if (fifo->closed) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_CLOSED;
  }

  const size_t offset = fifo->tail * fifo->elem_size;
  memcpy(fifo->buffer + offset, elem, fifo->elem_size);
  fifo->tail = (fifo->tail + 1U) % fifo->capacity;
  fifo->count++;

  (void)pthread_cond_signal(&fifo->not_empty);
  (void)pthread_mutex_unlock(&fifo->mutex);
  return BOUNDED_FIFO_OK;
}

[[nodiscard]] enum bounded_fifo_status bounded_fifo_push_for(
    struct bounded_fifo* fifo, const void* elem, int64_t timeout_ns) {
  if (fifo == nullptr || elem == nullptr) {
    return BOUNDED_FIFO_ERR_NULL_PTR;
  }

  if (pthread_mutex_lock(&fifo->mutex) != 0) {
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }
  if (fifo->closed) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_CLOSED;
  }

  if (fifo->count < fifo->capacity) {
    const size_t offset = fifo->tail * fifo->elem_size;
    memcpy(fifo->buffer + offset, elem, fifo->elem_size);
    fifo->tail = (fifo->tail + 1U) % fifo->capacity;
    fifo->count++;
    (void)pthread_cond_signal(&fifo->not_empty);
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_OK;
  }

  if (timeout_ns <= 0) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_TIMED_OUT;
  }

  struct timespec deadline = {};
  if (!compute_monotonic_deadline(timeout_ns, &deadline)) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }

  while (!fifo->closed && fifo->count == fifo->capacity) {
    const int rc =
        cond_timedwait_monotonic(&fifo->not_full, &fifo->mutex, &deadline);
    if (rc == ETIMEDOUT) {
      break;
    }
    if (rc != 0) {
      (void)pthread_mutex_unlock(&fifo->mutex);
      return BOUNDED_FIFO_ERR_INVALID_ARG;
    }
  }

  if (fifo->closed) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_CLOSED;
  }
  if (fifo->count == fifo->capacity) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_TIMED_OUT;
  }

  const size_t offset = fifo->tail * fifo->elem_size;
  memcpy(fifo->buffer + offset, elem, fifo->elem_size);
  fifo->tail = (fifo->tail + 1U) % fifo->capacity;
  fifo->count++;

  (void)pthread_cond_signal(&fifo->not_empty);
  (void)pthread_mutex_unlock(&fifo->mutex);
  return BOUNDED_FIFO_OK;
}

[[nodiscard]] enum bounded_fifo_status bounded_fifo_try_pop(
    struct bounded_fifo* fifo, void* out_elem) {
  if (fifo == nullptr || out_elem == nullptr) {
    return BOUNDED_FIFO_ERR_NULL_PTR;
  }

  if (pthread_mutex_lock(&fifo->mutex) != 0) {
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }
  if (fifo->count == 0U) {
    enum bounded_fifo_status status =
        fifo->closed ? BOUNDED_FIFO_ERR_CLOSED : BOUNDED_FIFO_ERR_EMPTY;
    (void)pthread_mutex_unlock(&fifo->mutex);
    return status;
  }

  const size_t offset = fifo->head * fifo->elem_size;
  memcpy(out_elem, fifo->buffer + offset, fifo->elem_size);
  fifo->head = (fifo->head + 1U) % fifo->capacity;
  fifo->count--;

  (void)pthread_cond_signal(&fifo->not_full);
  (void)pthread_mutex_unlock(&fifo->mutex);
  return BOUNDED_FIFO_OK;
}

[[nodiscard]] enum bounded_fifo_status bounded_fifo_pop(
    struct bounded_fifo* fifo, void* out_elem) {
  if (fifo == nullptr || out_elem == nullptr) {
    return BOUNDED_FIFO_ERR_NULL_PTR;
  }

  if (pthread_mutex_lock(&fifo->mutex) != 0) {
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }
  while (!fifo->closed && fifo->count == 0U) {
    if (pthread_cond_wait(&fifo->not_empty, &fifo->mutex) != 0) {
      (void)pthread_mutex_unlock(&fifo->mutex);
      return BOUNDED_FIFO_ERR_INVALID_ARG;
    }
  }

  if (fifo->count == 0U) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_CLOSED;
  }

  const size_t offset = fifo->head * fifo->elem_size;
  memcpy(out_elem, fifo->buffer + offset, fifo->elem_size);
  fifo->head = (fifo->head + 1U) % fifo->capacity;
  fifo->count--;

  (void)pthread_cond_signal(&fifo->not_full);
  (void)pthread_mutex_unlock(&fifo->mutex);
  return BOUNDED_FIFO_OK;
}

[[nodiscard]] enum bounded_fifo_status bounded_fifo_pop_for(
    struct bounded_fifo* fifo, void* out_elem, int64_t timeout_ns) {
  if (fifo == nullptr || out_elem == nullptr) {
    return BOUNDED_FIFO_ERR_NULL_PTR;
  }

  if (pthread_mutex_lock(&fifo->mutex) != 0) {
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }
  if (fifo->count > 0U) {
    const size_t offset = fifo->head * fifo->elem_size;
    memcpy(out_elem, fifo->buffer + offset, fifo->elem_size);
    fifo->head = (fifo->head + 1U) % fifo->capacity;
    fifo->count--;
    (void)pthread_cond_signal(&fifo->not_full);
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_OK;
  }

  if (fifo->closed) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_CLOSED;
  }

  if (timeout_ns <= 0) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_TIMED_OUT;
  }

  struct timespec deadline = {};
  if (!compute_monotonic_deadline(timeout_ns, &deadline)) {
    (void)pthread_mutex_unlock(&fifo->mutex);
    return BOUNDED_FIFO_ERR_INVALID_ARG;
  }

  while (!fifo->closed && fifo->count == 0U) {
    const int rc =
        cond_timedwait_monotonic(&fifo->not_empty, &fifo->mutex, &deadline);
    if (rc == ETIMEDOUT) {
      break;
    }
    if (rc != 0) {
      (void)pthread_mutex_unlock(&fifo->mutex);
      return BOUNDED_FIFO_ERR_INVALID_ARG;
    }
  }

  if (fifo->count == 0U) {
    const enum bounded_fifo_status status =
        fifo->closed ? BOUNDED_FIFO_ERR_CLOSED : BOUNDED_FIFO_ERR_TIMED_OUT;
    (void)pthread_mutex_unlock(&fifo->mutex);
    return status;
  }

  const size_t offset = fifo->head * fifo->elem_size;
  memcpy(out_elem, fifo->buffer + offset, fifo->elem_size);
  fifo->head = (fifo->head + 1U) % fifo->capacity;
  fifo->count--;

  (void)pthread_cond_signal(&fifo->not_full);
  (void)pthread_mutex_unlock(&fifo->mutex);
  return BOUNDED_FIFO_OK;
}

void bounded_fifo_close(struct bounded_fifo* fifo) {
  if (fifo == nullptr) {
    return;
  }

  if (pthread_mutex_lock(&fifo->mutex) != 0) {
    return;
  }
  fifo->closed = true;
  (void)pthread_cond_broadcast(&fifo->not_empty);
  (void)pthread_cond_broadcast(&fifo->not_full);
  (void)pthread_mutex_unlock(&fifo->mutex);
}

[[nodiscard]] bool bounded_fifo_is_closed(struct bounded_fifo* fifo) {
  if (fifo == nullptr) {
    return false;
  }
  if (pthread_mutex_lock(&fifo->mutex) != 0) {
    return false;
  }
  const bool closed = fifo->closed;
  (void)pthread_mutex_unlock(&fifo->mutex);
  return closed;
}

[[nodiscard]] size_t bounded_fifo_size(struct bounded_fifo* fifo) {
  if (fifo == nullptr) {
    return 0U;
  }
  if (pthread_mutex_lock(&fifo->mutex) != 0) {
    return 0U;
  }
  const size_t count = fifo->count;
  (void)pthread_mutex_unlock(&fifo->mutex);
  return count;
}

[[nodiscard]] size_t bounded_fifo_capacity(const struct bounded_fifo* fifo) {
  if (fifo == nullptr) {
    return 0U;
  }
  return fifo->capacity;
}

[[nodiscard]] bool bounded_fifo_is_empty(struct bounded_fifo* fifo) {
  return bounded_fifo_size(fifo) == 0U;
}

[[nodiscard]] bool bounded_fifo_is_full(struct bounded_fifo* fifo) {
  if (fifo == nullptr) {
    return false;
  }
  return bounded_fifo_size(fifo) == fifo->capacity;
}
