from __future__ import annotations

import subprocess
import sys

from src.core.input import PlayerInput
from src.simulation.world import ArenaBounds, World


def test_simulation_has_zero_pygame_dependency() -> None:
    """Guarantee headless simulation never imports pygame (even transitively)."""
    code = (
        "import sys; "
        "import src.simulation.world; "
        "assert 'pygame' not in sys.modules, 'Simulation must not import pygame!'"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_headless_multiplayer_deterministic_stepping() -> None:
    def run_sim(seed: int) -> list[tuple[float, float]]:
        world = World(seed=seed, arena=ArenaBounds(width=800.0, height=600.0))
        p0 = world.spawn_player("well_rounded", x=100.0, y=100.0)
        p1 = world.spawn_player("one_armed", x=700.0, y=500.0)
        world.start_wave(1, duration=20.0)

        dt = 1.0 / 60.0
        for _ in range(120):
            world.step(
                dt,
                {
                    p0.player_id: PlayerInput(move_x=1.0, move_y=0.5),
                    p1.player_id: PlayerInput(move_x=-1.0, move_y=-1.0),
                },
            )
        return [(p.x, p.y) for p in world.players]

    run_a = run_sim(seed=999)
    run_b = run_sim(seed=999)
    assert run_a == run_b
    assert run_a[0][0] > 100.0
    assert run_a[1][0] < 700.0


def test_world_arena_clamping_and_deferred_player_lifecycle() -> None:
    world = World(seed=1, arena=ArenaBounds(width=200.0, height=200.0))
    p0 = world.spawn_player("well_rounded", x=190.0, y=100.0)
    world.spawn_player("bull", x=50.0, y=50.0, immediate=False)
    assert len(world.players) == 1

    # Move far right — must clamp to arena.width - radius.
    for _ in range(60):
        world.step(1.0 / 60.0, {p0.player_id: PlayerInput(move_x=1.0, move_y=0.0)})

    assert len(world.players) == 2
    assert p0.x == world.arena.width - p0.radius

    world.queue_remove_player(p0.player_id)
    assert len(world.players) == 2
    world.step(1.0 / 60.0)
    assert len(world.players) == 1
