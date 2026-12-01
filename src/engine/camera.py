from __future__ import annotations

import math
from dataclasses import dataclass, field

from src.core.rng import SeededRNG


@dataclass(slots=True)
class Camera2D:
    """Smooth 2D follow camera with arena clamping and trauma-based Screen Shake."""

    viewport_width: float
    viewport_height: float
    x: float = 0.0
    y: float = 0.0
    smoothness: float = 10.0
    margin: float = 64.0

    _shake_intensity: float = 0.0
    _shake_remaining: float = 0.0
    _shake_duration: float = 0.0
    _shake_offset_x: float = 0.0
    _shake_offset_y: float = 0.0
    _rng: SeededRNG = field(default_factory=lambda: SeededRNG(777))

    def snap_to(
        self,
        target_x: float,
        target_y: float,
        *,
        arena_width: float,
        arena_height: float,
    ) -> None:
        self.x = target_x
        self.y = target_y
        self._clamp(arena_width, arena_height)

    def add_shake(self, intensity: float, duration: float = 0.16) -> None:
        if intensity <= 0.0 or duration <= 0.0:
            return
        self._shake_intensity = max(self._shake_intensity, intensity)
        self._shake_duration = max(self._shake_duration, duration)
        self._shake_remaining = max(self._shake_remaining, duration)

    def update(
        self,
        dt: float,
        target_x: float,
        target_y: float,
        *,
        arena_width: float,
        arena_height: float,
    ) -> None:
        alpha = 1.0 - math.exp(-self.smoothness * dt)
        self.x += (target_x - self.x) * alpha
        self.y += (target_y - self.y) * alpha
        self._clamp(arena_width, arena_height)

        if self._shake_remaining > 0.0:
            self._shake_remaining = max(0.0, self._shake_remaining - dt)
            ratio = (
                self._shake_remaining / self._shake_duration if self._shake_duration > 0.0 else 0.0
            )
            mag = self._shake_intensity * (ratio * ratio)
            angle = self._rng.uniform(0.0, math.tau)
            self._shake_offset_x = math.cos(angle) * mag
            self._shake_offset_y = math.sin(angle) * mag
            if self._shake_remaining <= 0.0:
                self._shake_intensity = 0.0
                self._shake_duration = 0.0
                self._shake_offset_x = 0.0
                self._shake_offset_y = 0.0
        else:
            self._shake_offset_x = 0.0
            self._shake_offset_y = 0.0

    def _clamp(self, arena_width: float, arena_height: float) -> None:
        half_w = self.viewport_width * 0.5
        half_h = self.viewport_height * 0.5

        if arena_width + self.margin * 2.0 <= self.viewport_width:
            self.x = arena_width * 0.5
        else:
            min_x = half_w - self.margin
            max_x = arena_width - half_w + self.margin
            self.x = max(min_x, min(max_x, self.x))

        if arena_height + self.margin * 2.0 <= self.viewport_height:
            self.y = arena_height * 0.5
        else:
            min_y = half_h - self.margin
            max_y = arena_height - half_h + self.margin
            self.y = max(min_y, min(max_y, self.y))

    def world_to_screen(self, wx: float, wy: float) -> tuple[float, float]:
        sx = wx - (self.x + self._shake_offset_x) + self.viewport_width * 0.5
        sy = wy - (self.y + self._shake_offset_y) + self.viewport_height * 0.5
        return (sx, sy)

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        wx = sx - self.viewport_width * 0.5 + self.x
        wy = sy - self.viewport_height * 0.5 + self.y
        return (wx, wy)
