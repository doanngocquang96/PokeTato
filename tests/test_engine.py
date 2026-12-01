from __future__ import annotations

import pytest

from src.engine.camera import Camera2D
from src.engine.physics import (
    AABB,
    aabb_overlap,
    circle_aabb_overlap,
    circle_separation_vector,
    circles_overlap,
    point_segment_distance_sq,
)
from src.engine.pool import ObjectPool
from src.engine.spatial_hash import SpatialHashGrid


def test_spatial_hash_queries_and_nearest() -> None:
    grid: SpatialHashGrid[str] = SpatialHashGrid(cell_size=64.0)
    grid.insert("a", 10.0, 10.0, 12.0)
    grid.insert("b", 68.0, 12.0, 12.0)  # Across cell boundary
    grid.insert("far", 500.0, 500.0, 10.0)

    near = set(grid.query_radius(20.0, 10.0, 50.0))
    assert near == {"a", "b"}

    box_hits = set(grid.query_aabb(0.0, 0.0, 80.0, 30.0))
    assert box_hits == {"a", "b"}

    assert grid.find_nearest(15.0, 10.0, 200.0) == "a"
    assert grid.find_nearest(15.0, 10.0, 200.0, predicate=lambda s: s != "a") == "b"
    assert grid.find_nearest(15.0, 10.0, 5.0, predicate=lambda s: s == "far") is None


def test_physics_collisions_and_separation() -> None:
    assert circles_overlap(0.0, 0.0, 10.0, 15.0, 0.0, 10.0)
    assert not circles_overlap(0.0, 0.0, 10.0, 25.0, 0.0, 10.0)

    px, py = circle_separation_vector(0.0, 0.0, 10.0, 10.0, 0.0, 10.0)
    assert px == pytest.approx(-10.0)
    assert py == pytest.approx(0.0)

    box = AABB(x=10.0, y=10.0, width=20.0, height=20.0)
    assert circle_aabb_overlap(5.0, 20.0, 6.0, box)
    assert not circle_aabb_overlap(0.0, 20.0, 5.0, box)
    assert aabb_overlap(box, AABB(25.0, 25.0, 10.0, 10.0))
    assert not aabb_overlap(box, AABB(40.0, 40.0, 10.0, 10.0))

    assert point_segment_distance_sq(5.0, 3.0, 0.0, 0.0, 10.0, 0.0) == pytest.approx(9.0)


def test_object_pool_reuse_and_reset() -> None:
    class _Item:
        def __init__(self) -> None:
            self.value = 0

    def _reset(item: _Item) -> None:
        item.value = 0

    pool = ObjectPool(_Item, reset=_reset, initial_capacity=2)
    assert pool.pooled_count == 2
    assert pool.active_count == 0

    a = pool.acquire()
    b = pool.acquire()
    a.value = 99
    assert pool.active_count == 2
    assert pool.total_created == 2

    pool.release(a)
    assert a.value == 0
    c = pool.acquire()
    assert c is a
    assert pool.total_created == 2
    pool.release(b)
    pool.release(c)
    assert pool.active_count == 0


def test_camera_follow_clamp_and_shake_decay() -> None:
    cam = Camera2D(viewport_width=800.0, viewport_height=600.0, margin=40.0)
    cam.snap_to(0.0, 0.0, arena_width=1600.0, arena_height=1200.0)
    assert cam.x == pytest.approx(360.0)
    assert cam.y == pytest.approx(260.0)

    wx, wy = cam.screen_to_world(400.0, 300.0)
    assert (wx, wy) == pytest.approx((cam.x, cam.y))

    cam.add_shake(12.0, duration=0.2)
    cam.update(0.05, 800.0, 600.0, arena_width=1600.0, arena_height=1200.0)
    sx, sy = cam.world_to_screen(cam.x, cam.y)
    # Shake shifts rendered projection away from exact center
    assert (sx, sy) != (400.0, 300.0)

    # After shake expires, projection returns cleanly to center
    for _ in range(20):
        cam.update(0.05, 800.0, 600.0, arena_width=1600.0, arena_height=1200.0)
    sx2, sy2 = cam.world_to_screen(cam.x, cam.y)
    assert (sx2, sy2) == pytest.approx((400.0, 300.0))
