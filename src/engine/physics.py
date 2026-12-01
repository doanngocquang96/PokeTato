from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AABB:
    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height


def circles_overlap(
    ax: float,
    ay: float,
    ar: float,
    bx: float,
    by: float,
    br: float,
) -> bool:
    dx = bx - ax
    dy = by - ay
    r_sum = ar + br
    return dx * dx + dy * dy <= r_sum * r_sum


def circle_separation_vector(
    ax: float,
    ay: float,
    ar: float,
    bx: float,
    by: float,
    br: float,
) -> tuple[float, float]:
    """Return displacement (push_x, push_y) to separate circle A away from circle B.

    Returns (0.0, 0.0) if not overlapping.
    """
    dx = ax - bx
    dy = ay - by
    r_sum = ar + br
    dist_sq = dx * dx + dy * dy
    if dist_sq >= r_sum * r_sum:
        return (0.0, 0.0)
    if dist_sq <= 1e-8:
        # Coincident centers: push along deterministic axis.
        return (r_sum * 0.5, 0.0)
    dist = math.sqrt(dist_sq)
    overlap = r_sum - dist
    inv = overlap / dist
    return (dx * inv, dy * inv)


def circle_aabb_overlap(cx: float, cy: float, radius: float, box: AABB) -> bool:
    closest_x = max(box.x, min(cx, box.right))
    closest_y = max(box.y, min(cy, box.bottom))
    dx = cx - closest_x
    dy = cy - closest_y
    return dx * dx + dy * dy <= radius * radius


def aabb_overlap(a: AABB, b: AABB) -> bool:
    return a.x < b.right and a.right > b.x and a.y < b.bottom and a.bottom > b.y


def point_segment_distance_sq(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> float:
    """Squared distance from point P to line segment AB (used for melee thrust hitboxes)."""
    abx = bx - ax
    aby = by - ay
    apx = px - ax
    apy = py - ay
    ab_len_sq = abx * abx + aby * aby
    if ab_len_sq <= 1e-8:
        return apx * apx + apy * apy
    t = max(0.0, min(1.0, (apx * abx + apy * aby) / ab_len_sq))
    cx = ax + abx * t
    cy = ay + aby * t
    dx = px - cx
    dy = py - cy
    return dx * dx + dy * dy
