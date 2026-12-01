from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class FixedTimestepClock:
    """Accumulator-based fixed timestep controller (default 60 Hz).

    Decouples simulation stepping from variable display refresh rates (60–144+ FPS)
    and clamps huge frame deltas to prevent the "spiral of death" after window pauses.
    """

    fixed_dt: float = 1.0 / 60.0
    max_frame_dt: float = 0.25
    max_steps_per_frame: int = 8
    _accumulator: float = 0.0
    total_ticks: int = 0
    total_sim_time: float = 0.0

    def advance(self, raw_frame_dt: float) -> int:
        """Accumulate elapsed real time and return how many fixed ticks to run."""
        clamped = min(max(raw_frame_dt, 0.0), self.max_frame_dt)
        self._accumulator += clamped
        steps = 0
        while self._accumulator >= self.fixed_dt and steps < self.max_steps_per_frame:
            self._accumulator -= self.fixed_dt
            steps += 1
            self.total_ticks += 1
            self.total_sim_time += self.fixed_dt
        # If we hit the step cap, drop leftover backlog so simulation recovers smoothly.
        if steps == self.max_steps_per_frame and self._accumulator >= self.fixed_dt:
            self._accumulator = 0.0
        return steps

    @property
    def interpolation_alpha(self) -> float:
        """Fraction [0.0, 1.0) between previous and next simulation tick for rendering."""
        return self._accumulator / self.fixed_dt
