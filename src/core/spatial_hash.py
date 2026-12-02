"""O(1) Spatial Hash Grid for high-FPS collision & Move Orb auto-aim targeting."""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable, TypeVar

T = TypeVar("T")


class SpatialHashGrid:
    def __init__(self, cell_size: int = 48) -> None:
        self.cell_size = cell_size
        self._cells: dict[tuple[int, int], list] = defaultdict(list)

    def clear(self) -> None:
        self._cells.clear()

    def insert(self, obj, x: float, y: float) -> None:
        cx = int(x // self.cell_size)
        cy = int(y // self.cell_size)
        self._cells[(cx, cy)].append(obj)

    def query_radius(self, x: float, y: float, radius: float) -> list:
        r_sq = radius * radius
        min_cx = int((x - radius) // self.cell_size)
        max_cx = int((x + radius) // self.cell_size)
        min_cy = int((y - radius) // self.cell_size)
        max_cy = int((y + radius) // self.cell_size)
        found = []
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                bucket = self._cells.get((cx, cy))
                if not bucket:
                    continue
                for obj in bucket:
                    dx = obj.x - x
                    dy = obj.y - y
                    if dx * dx + dy * dy <= r_sq:
                        found.append(obj)
        return found

    def nearest(self, x: float, y: float, max_radius: float):
        candidates = self.query_radius(x, y, max_radius)
        best = None
        best_d2 = max_radius * max_radius
        for obj in candidates:
            dx = obj.x - x
            dy = obj.y - y
            d2 = dx * dx + dy * dy
            if d2 <= best_d2:
                best_d2 = d2
                best = obj
        return best
