"""Adaptive pacing of playlist downloads ("fast download" option).

The items to download are processed in chunks, each one run by a separate
yt-dlp process (given the URLs of its items) with its own pacing:

- fast bursts (short pauses) alternating with calm chunks (normal pacing);
- as soon as YouTube pushes back (HTTP 429, bot check, timeouts) during a
  burst, the burst is stopped, a cooldown pause is observed and the download
  continues at normal pacing for a while before trying a burst again;
- after ``max_downgrades`` slowdowns, the rest of the playlist stays calm.

Positions are 1-based indices into the list of items still to download.
"""

from dataclasses import dataclass

from .constants import (
    FAST_BURST_ITEMS,
    FAST_CALM_ITEMS,
    FAST_COOLDOWN_SECONDS,
    FAST_MAX_DOWNGRADES,
    FAST_RECOVERY_ITEMS,
)

FAST, SLOW = "fast", "slow"


@dataclass(frozen=True)
class Chunk:
    start: int            # 1-based position in the items to download, inclusive
    end: int              # inclusive
    pace: str             # FAST or SLOW
    pause_before: float   # seconds to wait before starting the chunk

    @property
    def size(self) -> int:
        return self.end - self.start + 1


class AdaptivePacer:
    def __init__(
        self,
        total: int,
        burst: int = FAST_BURST_ITEMS,
        calm: int = FAST_CALM_ITEMS,
        recovery: int = FAST_RECOVERY_ITEMS,
        cooldown: float = FAST_COOLDOWN_SECONDS,
        max_downgrades: int = FAST_MAX_DOWNGRADES,
    ):
        self.total = total
        self.burst, self.calm, self.recovery = burst, calm, recovery
        self.cooldown, self.max_downgrades = cooldown, max_downgrades
        self.mode = FAST
        self.downgrades = 0
        self._next_start = 1
        self._calm_pending = False     # a calm chunk follows every fast burst
        self._recovery_left = 0
        self._pause = 0.0

    def next_chunk(self) -> Chunk | None:
        if self._next_start > self.total:
            return None
        if self.mode == FAST:
            size, pace = (self.calm, SLOW) if self._calm_pending else (self.burst, FAST)
        elif self.downgrades >= self.max_downgrades:
            size, pace = self.total, SLOW
        else:
            size, pace = self._recovery_left, SLOW
        end = min(self.total, self._next_start + max(size, 1) - 1)
        pause, self._pause = self._pause, 0.0
        return Chunk(self._next_start, end, pace, pause)

    def report(self, chunk: Chunk, stopped_at: int | None = None, slowed: bool = False) -> None:
        """
        Record the outcome of *chunk*.

        Args:
            stopped_at: item the chunk was interrupted at because of a slowdown
                (it is downloaded again by the next chunk); ``None`` if completed.
            slowed: slowdown signals were seen in a chunk that ran to completion.
        """
        if stopped_at is not None:
            self._next_start = max(chunk.start, stopped_at)
            self._downgrade()
            self._pause = self.cooldown
            return
        self._next_start = chunk.end + 1
        if slowed:
            if self.mode == FAST:
                self._downgrade()
            else:
                self._recovery_left = self.recovery
        elif self.mode == FAST:
            self._calm_pending = chunk.pace == FAST
        else:
            self._recovery_left -= chunk.size
            if self._recovery_left <= 0 and self.downgrades < self.max_downgrades:
                self.mode, self._calm_pending = FAST, False

    def _downgrade(self) -> None:
        self.downgrades += 1
        self.mode = SLOW
        self._recovery_left = self.recovery
