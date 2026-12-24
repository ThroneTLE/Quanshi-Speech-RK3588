"""Read-only planner for bounded MOSS blocks. Milliseconds, half-open times.
No audio truncation or silence removal. Closed regions and retries are singletons.
Queue input must already exclude ineligible rows; mark a barrier across excluded rows.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Clip:
    key: int
    start: int
    end: int
    stream: tuple
    decoded_ms: Optional[int] = None
    protect: bool = False
    boundary: bool = False

    @property
    def stop(self):
        return self.start + (
            self.decoded_ms if self.decoded_ms is not None else self.end - self.start
        )


def plan(a, limit=29800, maxgap=3000, maxitems=40):
    if not 0 < limit <= 30000 or not 0 <= maxgap <= 3000 or maxitems < 1:
        raise ValueError("bounds")
    n = len(a)
    if len(set(x.key for x in a)) != n:
        raise ValueError("duplicate key")
    if any(c.end <= c.start or c.stop <= c.start for c in a):
        raise ValueError("duration")
    tree = [None] * (n + 1)
    tree[n] = ((0, 0, 0), n)
    for i in range(n - 1, -1, -1):
        last = a[i].stop
        gaps = 0
        for j in range(i, min(n, i + maxitems)):
            x = a[j]
            if j > i:
                prev = a[j - 1]
                gap = x.start - prev.end
                if (
                    x.boundary
                    or x.protect
                    or prev.protect
                    or x.stream != prev.stream
                    or gap > maxgap
                    or gap < 0
                    or x.start < last
                ):
                    break
                gaps += max(0, x.start - last)
                last = x.stop
            duration = last - a[i].start
            if duration > limit and i != j:
                break
            blocks = (duration + 29999) // 30000
            cost = tree[j + 1][0]
            # First minimize encoder windows. Next minimize padded silence.
            # For a tie start with a full block, so a shorter decode can drain the queue.
            rank = (
                cost[0] + blocks,
                cost[1] + gaps,
                cost[2] + (limit - duration) * (n - i),
            )
            if tree[i] is None or rank < tree[i][0]:
                tree[i] = rank, j + 1
    out = []
    i = 0
    while i < n:
        j = tree[i][1]
        batch = a[i:j]
        out.append(
            dict(
                ids=[x.key for x in batch],
                start=a[i].start,
                stop=batch[-1].stop,
                offsets=[(x.start - a[i].start, x.stop - a[i].start) for x in batch],
                oversize=batch[-1].stop - a[i].start > limit,
            )
        )
        i = j
    return out
