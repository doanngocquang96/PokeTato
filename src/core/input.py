from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class PlayerInput:
    """Device-agnostic per-player input snapshot for a single simulation tick.

    Keeping movement & actions as pure values allows keyboard, mouse, gamepad,
    replay files, and automated pytest bots to feed the exact same Simulation.
    """

    move_x: float = 0.0
    move_y: float = 0.0
    manual_aim_x: float | None = None
    manual_aim_y: float | None = None
    confirm_pressed: bool = False
    cancel_pressed: bool = False
    pause_pressed: bool = False

    def normalized_move(self) -> tuple[float, float]:
        length = math.hypot(self.move_x, self.move_y)
        if length <= 1e-6:
            return (0.0, 0.0)
        if length > 1.0:
            return (self.move_x / length, self.move_y / length)
        return (self.move_x, self.move_y)


class InputSource(Protocol):
    def sample(self) -> PlayerInput: ...


@dataclass(slots=True)
class NullInputSource:
    """Default no-op input source (useful for headless tests and idle players)."""

    def sample(self) -> PlayerInput:
        return PlayerInput()
