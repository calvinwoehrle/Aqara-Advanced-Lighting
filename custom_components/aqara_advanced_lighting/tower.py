"""Translate partial segment edits into the complete frame a T1 Tower consumes."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from itertools import groupby

from .const import T1_TOWER_SEGMENTS
from .models import RGBColor, SegmentColor
from .payload_builder import encode_rgb_color
from .segment_utils import parse_segment_range

_OFF = RGBColor(0, 0, 0)


class TowerFrame:
    """Last successfully sent layout for one lamp, starting at the bottom."""

    def __init__(self) -> None:
        self._colors = [_OFF] * T1_TOWER_SEGMENTS
        self._lock = asyncio.Lock()

    @asynccontextmanager
    async def edit(self, segments: list[SegmentColor]) -> AsyncIterator[list[RGBColor]]:
        """Commit the frame only after the caller's transport succeeds."""
        async with self._lock:
            colors = self._colors.copy()
            for segment in segments:
                indices = parse_segment_range(segment.segment, T1_TOWER_SEGMENTS)
                if not indices or not all(1 <= i <= T1_TOWER_SEGMENTS for i in indices):
                    raise ValueError(f"Invalid Tower segment: {segment.segment}")
                for i in indices:
                    colors[i - 1] = segment.color
            yield colors
            self._colors = colors


def encode_tower_frame(colors: list[RGBColor]) -> bytes:
    """Encode top-down runs as version 1.0 + CBOR {0:3, 1:4, 15:n, 16:runs}."""
    runs = []
    for xy, group in groupby(
        None if color == _OFF else encode_rgb_color(color) for color in reversed(colors)
    ):
        count = sum(1 for _ in group)
        # A colored run has {4: packed XY, 9: length}; an off run omits key 4.
        entry = b"\xa1" if xy is None else b"\xa2\x04\x1a" + xy
        runs.append(entry + bytes((9, count)))
    # With just 18 zones, all run lengths and the array size fit one CBOR byte.
    return (
        b"\x01\x00\xa4\x00\x03\x01\x04\x0f"
        + bytes((len(runs), 16, 0x80 + len(runs)))
        + b"".join(runs)
    )
