from __future__ import annotations

import time
from pathlib import Path

from src.core.event_bus import LevelUpEvent, WaveEndEvent
from src.core.input import PlayerInput
from src.simulation.entities import ChargerPhase, ProjectileOwner
from src.simulation.world import ArenaBounds, World
from src.systems.data_loader import load_game_database

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_six_orbiting_weapons_ranged_and_melee_kill_enemies_and_drop_materials() -> None:
    db = load_game_database(DATA_DIR)
    world = World(seed=101, arena=ArenaBounds(width=1200.0, height=900.0), db=db)
    player = world.spawn_player("well_rounded")

    # Equip 6 weapons (3 Pistol ranged + 3 Stick melee); 7th must be rejected!
    for i in range(6):
        wid = "pistol" if i % 2 == 0 else "stick"
        assert world.equip_weapon(player, wid) is not None
    assert world.equip_weapon(player, "pistol") is None
    assert len(player.weapons) == 6

    world.start_wave(1, duration=20.0)
    # Place enemies in melee and ranged distance
    world.spawn_enemy_immediate("baby_alien", player.x + 90.0, player.y)
    world.spawn_enemy_immediate("baby_alien", player.x - 240.0, player.y)

    level_ups: list[LevelUpEvent] = []
    world.event_bus.subscribe(LevelUpEvent, level_ups.append)

    for _ in range(180):  # 3 seconds
        world.step(1.0 / 60.0)

    assert world.total_kills >= 2
    assert player.materials > 0 or len(world.materials) > 0
    assert any(w.total_damage_dealt > 0.0 for w in player.weapons)


def test_enemy_behaviors_shooter_and_charger_and_telegraphs() -> None:
    db = load_game_database(DATA_DIR)
    world = World(seed=202, arena=ArenaBounds(width=1200.0, height=900.0), db=db)
    player = world.spawn_player("bull")  # 0 weapons so enemies stay alive to demonstrate AI
    player.godmode = True
    world.start_wave(3, duration=30.0)

    spitter = world.spawn_enemy_immediate("spitter", player.x + 260.0, player.y)
    charger = world.spawn_enemy_immediate("charger", player.x - 200.0, player.y)
    assert spitter is not None and charger is not None

    saw_enemy_bullet = False
    saw_charger_dash = False
    saw_telegraph = False

    for _ in range(210):  # 3.5 seconds
        world.step(1.0 / 60.0)
        if world.telegraphs:
            saw_telegraph = True
        if any(p.owner == ProjectileOwner.ENEMY for p in world.projectiles):
            saw_enemy_bullet = True
        if charger.charger_phase == ChargerPhase.DASH:
            saw_charger_dash = True

    assert saw_telegraph
    assert saw_enemy_bullet
    assert saw_charger_dash


def test_wave_completion_and_multiwave_loop() -> None:
    db = load_game_database(DATA_DIR)
    world = World(seed=303, arena=ArenaBounds(width=1200.0, height=900.0), db=db)
    player = world.spawn_player("well_rounded")
    player.godmode = True
    world.equip_weapon(player, "pistol")
    world.equip_weapon(player, "stick")

    ended_waves: list[int] = []
    world.event_bus.subscribe(WaveEndEvent, lambda e: ended_waves.append(e.wave_number))

    # Play 3 consecutive shortened waves end-to-end
    for wave_num in (1, 2, 3):
        world.start_wave(wave_num, duration=3.0)
        for _ in range(200):  # > 3.0s at 60 Hz
            world.step(1.0 / 60.0, {player.player_id: PlayerInput(move_x=0.3, move_y=0.0)})
            if world.wave_completed:
                break
        assert world.wave_completed
        assert len(world.enemies) == 0
        assert len(world.projectiles) == 0
        assert len(world.materials) == 0  # Auto-banked at wave end

    assert ended_waves == [1, 2, 3]


def test_stress_150_enemies_stays_well_under_60fps_budget() -> None:
    """Phase 1 completion criterion: 100+ simultaneous enemies without dropping below 60 FPS."""
    db = load_game_database(DATA_DIR)
    world = World(seed=777, arena=ArenaBounds(width=1600.0, height=1200.0), db=db)
    player = world.spawn_player("well_rounded")
    player.godmode = True
    for i in range(6):
        world.equip_weapon(player, "pistol" if i % 2 == 0 else "stick")

    world.start_wave(5, duration=40.0)
    spawned = world.spawn_stress_burst(150)
    assert spawned == 150
    assert len(world.enemies) == 150

    ticks = 240  # 4 full seconds of 150-enemy combat with 6 weapons firing
    t0 = time.perf_counter()
    for tick in range(ticks):
        move_x = 1.0 if (tick // 60) % 2 == 0 else -1.0
        world.step(1.0 / 60.0, {player.player_id: PlayerInput(move_x=move_x, move_y=0.25)})
    elapsed = time.perf_counter() - t0
    avg_ms_per_tick = (elapsed / ticks) * 1000.0

    # 60 FPS budget is 16.67ms/tick; simulation should take only a fraction of that!
    assert avg_ms_per_tick < 10.0, f"Sim too slow with 150 enemies: {avg_ms_per_tick:.2f} ms/tick"
    assert world.total_kills > 0
