from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable
from typing import Generic, TypeVar

T = TypeVar("T")


class SpatialHashGrid(Generic[T]):
    """Uniform spatial hash grid for near-O(1) radius, AABB, and nearest queries.

    Pure Python (no pygame dependency) so simulation and headless tests can use it directly.
    """

    __slots__ = ("_cell_size", "_inv_cell_size", "_cells", "_positions")

    def __init__(self, cell_size: float = 128.0) -> None:
        if cell_size <= 0.0:
            raise ValueError("cell_size must be positive")
        self._cell_size = cell_size
        self._inv_cell_size = 1.0 / cell_size
        self._cells: dict[tuple[int, int], list[T]] = defaultdict(list)
        self._positions: dict[int, tuple[float, float, float]] = {}

    @property
    def cell_size(self) -> float:
        return self._cell_size

    def clear(self) -> None:
        self._cells.clear()
        self._positions.clear()

    def _cell_coord(self, value: float) -> int:
        return math.floor(value * self._inv_cell_size)

    def insert(self, item: T, x: float, y: float, radius: float = 0.0) -> None:
        r = max(0.0, radius)
        min_cx = self._cell_coord(x - r)
        max_cx = self._cell_coord(x + r)
        min_cy = self._cell_coord(y - r)
        max_cy = self._cell_coord(y + r)
        self._positions[id(item)] = (x, y, r)
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                self._cells[(cx, cy)].append(item)

    def query_aabb(self, min_x: float, min_y: float, max_x: float, max_y: float) -> list[T]:
        min_cx = self._cell_coord(min_x)
        max_cx = self._cell_coord(max_x)
        min_cy = self._cell_coord(min_y)
        max_cy = self._cell_coord(max_y)
        seen: set[int] = set()
        results: list[T] = []
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                bucket = self._cells.get((cx, cy))
                if not bucket:
                    continue
                for item in bucket:
                    key = id(item)
                    if key in seen:
                        continue
                    seen.add(key)
                    ix, iy, ir = self._positions[key]
                    if (
                        ix + ir >= min_x
                        and ix - ir <= max_x
                        and iy + ir >= min_y
                        and iy - ir <= max_y
                    ):
                        results.append(item)
        return results

    def query_radius(self, x: float, y: float, radius: float) -> list[T]:
        r = max(0.0, radius)
        min_cx = self._cell_coord(x - r)
        max_cx = self._cell_coord(x + r)
        min_cy = self._cell_coord(y - r)
        max_cy = self._cell_coord(y + r)
        seen: set[int] = set()
        results: list[T] = []
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                bucket = self._cells.get((cx, cy))
                if not bucket:
                    continue
                for item in bucket:
                    key = id(item)
                    if key in seen:
                        continue
                    seen.add(key)
                    ix, iy, ir = self._positions[key]
                    dx = ix - x
                    dy = iy - y
                    limit = r + ir
                    if dx * dx + dy * dy <= limit * limit:
                        results.append(item)
        return results

    def find_nearest(
        self,
        x: float,
        y: float,
        max_range: float,
        *,
        predicate: Callable[[T], bool] | None = None,
    ) -> T | None:
        r = max(0.0, max_range)
        min_cx = self._cell_coord(x - r)
        max_cx = self._cell_coord(x + r)
        min_cy = self._cell_coord(y - r)
        max_cy = self._cell_coord(y + r)
        seen: set[int] = set()
        best: T | None = None
        best_dist_sq = float("inf")
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                bucket = self._cells.get((cx, cy))
                if not bucket:
                    continue
                for item in bucket:
                    key = id(item)
                    if key in seen:
                        continue
                    seen.add(key)
                    if predicate is not None and not predicate(item):
                        continue
                    ix, iy, ir = self._positions[key]
                    dx = ix - x
                    dy = iy - y
                    limit = r + ir
                    dist_sq = dx * dx + dy * dy
                    if dist_sq <= limit * limit and dist_sq < best_dist_sq:
                        best_dist_sq = dist_sq
                        best = item
        return best

    def occupied_cells(self) -> list[tuple[int, int]]:
        return [coord for coord, items in self._cells.items() if items]
