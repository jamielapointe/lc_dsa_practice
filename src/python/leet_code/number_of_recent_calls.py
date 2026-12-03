"""LeetCode #933: Number of Recent Calls (Easy).

URL: https://leetcode.com/problems/number-of-recent-calls/

You have a ``RecentCounter`` class which counts the number of recent requests within a
certain time frame.

Implement the ``RecentCounter`` class:

* ``RecentCounter()`` initializes the counter with zero recent requests.
* ``ping(t)`` adds a new request at time ``t``, where ``t`` represents some time in
  milliseconds, and returns the number of requests that has happened in the past 3000
  milliseconds (including the new request). Specifically, return the number of requests
  that have happened in the inclusive range ``[t - 3000, t]``.

It is guaranteed that every call to ``ping`` uses a strictly larger value of ``t`` than
the previous call.

Examples:
    1. ``["RecentCounter", "ping", "ping", "ping", "ping"]`` with
       ``[[], [1], [100], [3001], [3002]]`` -> ``[None, 1, 2, 3, 3]``

Constraints:
    * ``1 <= t <= 10**9``
    * Each test case will call ``ping`` with strictly increasing values of ``t``.
    * At most ``10**4`` calls will be made to ``ping``.

Complexity: O(1) amortized time per ``ping`` call and O(W) space (where W <= 3001 is
the number of requests in the active 3000 ms window) using a FIFO queue.
"""

from collections import deque
from typing import Final


WINDOW_MS: Final[int] = 3_000


class RecentCallsCounter:
    """Counts recent requests within a configurable inclusive millisecond window.

    Maintains active request timestamps in a monotonic FIFO ``collections.deque`` so
    expired timestamps strictly less than ``t - window_ms`` are evicted from the front
    in ``O(1)`` amortized time per ``ping``.

    Examples:
        >>> counter = RecentCallsCounter()
        >>> counter.window_ms
        3000
        >>> [counter.ping(t) for t in (1, 100, 3001, 3002)]
        [1, 2, 3, 3]
        >>> len(counter)
        3
    """

    __slots__ = ("_last_timestamp", "_timestamps", "_window_ms")

    def __init__(self, window_ms: int = WINDOW_MS) -> None:
        """Initializes an empty sliding-window request counter.

        Args:
            window_ms: Inclusive lookback window duration in milliseconds
                (must satisfy ``window_ms >= 0``). Defaults to ``WINDOW_MS`` (``3000``).

        Raises:
            ValueError: If ``window_ms < 0``.
        """
        if window_ms < 0:
            message = "window_ms must be greater than or equal to 0."
            raise ValueError(message)
        self._window_ms: int = window_ms
        self._timestamps: deque[int] = deque()
        self._last_timestamp: int = 0

    @property
    def window_ms(self) -> int:
        """The inclusive sliding-window width in milliseconds."""
        return self._window_ms

    def __len__(self) -> int:
        """Returns the number of requests currently retained in the active window."""
        return len(self._timestamps)

    def ping(self, t: int) -> int:
        """Records a request at time ``t`` and returns the count in ``[t - window_ms, t]``.

        Args:
            t: Request timestamp in milliseconds. Must satisfy ``t >= 1`` and be
                strictly greater than any previously recorded timestamp.

        Returns:
            The number of recorded requests within ``[t - window_ms, t]`` inclusive.

        Raises:
            ValueError: If ``t < 1`` or if ``t`` is less than or equal to the previous
                recorded timestamp.
        """
        if t < 1:
            message = "timestamp t must be positive (>= 1)."
            raise ValueError(message)
        if t <= self._last_timestamp:
            message = (
                "timestamp t must be strictly increasing "
                "(greater than previous timestamp)."
            )
            raise ValueError(message)

        cutoff = t - self._window_ms
        timestamps = self._timestamps
        while timestamps and timestamps[0] < cutoff:
            timestamps.popleft()
        timestamps.append(t)
        self._last_timestamp = t
        return len(timestamps)


class RecentCounter:
    """Counts recent requests within an inclusive 3000-millisecond sliding window.

    LeetCode compatibility wrapper delegating to ``RecentCallsCounter(WINDOW_MS)``.

    Examples:
        >>> counter = RecentCounter()
        >>> [counter.ping(t) for t in (1, 100, 3001, 3002)]
        [1, 2, 3, 3]
    """

    __slots__ = ("_counter",)

    def __init__(self) -> None:
        """Initializes the counter with zero recent requests."""
        self._counter: RecentCallsCounter = RecentCallsCounter(WINDOW_MS)

    def ping(self, t: int) -> int:
        """Records a request at time ``t`` and returns the count in ``[t - 3000, t]``.

        Propagates ``ValueError`` from ``RecentCallsCounter.ping`` when ``t < 1`` or
        when ``t`` is not strictly greater than the previous timestamp.

        Args:
            t: Request timestamp in milliseconds. Must be at least ``1`` and strictly
                greater than any previously recorded timestamp.

        Returns:
            The number of requests recorded in the inclusive range ``[t - 3000, t]``.
        """
        return self._counter.ping(t)
