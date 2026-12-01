from __future__ import annotations

from pathlib import Path

import pytest

from src.persistence.progression import ProgressionStore
from src.persistence.run_save import (
    RunSaveStore,
    capture_run_snapshot,
    restore_run_snapshot,
)
from src.simulation.entities import StructureKind
from src.simulation.stats import StatId
from src.simulation.world import ArenaBounds, World
from src.systems.between_wave import BetweenWaveSession
from src.systems.data_loader import EnemyBehavior, WaveKind, load_game_database
from src.systems.difficulty import AccessibilityConfig, compute_endless_scaling
from src.systems.shop import scaled_price

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_crash_zone_20_waves_and_danger5_twin_bosses() -> None:
    db = load_game_database(DATA_DIR)
    assert len(db.waves) == 20
    assert len(db.characters) >= 16
    assert len(db.weapons) >= 18
    assert len(db.items) >= 30

    world = World(seed=500, arena=ArenaBounds(1600.0, 1200.0), db=db, danger_level=5)
    p = world.spawn_player("well_rounded")
    p.godmode = True

    # Danger 5 Horde wave (Wave 12)
    world.start_wave(12, duration=15.0)
    assert world.current_wave_kind == WaveKind.HORDE

    # Danger 5 Wave 20 must spawn TWIN BOSSES!
    world.start_wave(20, duration=90.0)
    for _ in range(90):  # 1.5s so boss telegraphs convert to active bosses
        world.step(1.0 / 60.0)

    bosses = [e for e in world.enemies if e.behavior == EnemyBehavior.BOSS]
    assert len(bosses) == 2
    assert {b.template_id for b in bosses} == {"overlord_boss", "twin_warden_boss"}


def test_accessibility_sliders_and_endless_mode_wave_21_plus() -> None:
    db = load_game_database(DATA_DIR)
    half_acc = AccessibilityConfig(enemy_hp_pct=50.0, enemy_damage_pct=50.0, enemy_speed_pct=50.0)
    w_norm = World(seed=1, db=db, danger_level=0)
    w_easy = World(seed=1, db=db, danger_level=0, accessibility=half_acc)
    w_norm.start_wave(5)
    w_easy.start_wave(5)
    e_norm = w_norm.spawn_enemy_immediate("bruiser", 400.0, 400.0)
    e_easy = w_easy.spawn_enemy_immediate("bruiser", 400.0, 400.0)
    assert e_norm is not None and e_easy is not None
    assert e_easy.max_hp == pytest.approx(e_norm.max_hp * 0.5)
    assert e_easy.damage == pytest.approx(e_norm.damage * 0.5)
    assert e_easy.speed == pytest.approx(e_norm.speed * 0.5)

    # Endless Mode scaling (Wave 21 -> 25)
    s20 = compute_endless_scaling(20)
    s25 = compute_endless_scaling(25)
    assert s25.hp_mult > s20.hp_mult * 3.0
    assert scaled_price(30, 25, 0.0) > scaled_price(30, 20, 0.0)

    # Endless waves complete cleanly without re-triggering standard Wave 20 Victory
    w_endless = World(seed=2, db=db, endless_mode=True)
    p = w_endless.spawn_player("well_rounded")
    p.godmode = True
    w_endless.start_wave(21, duration=1.5)
    for _ in range(110):
        w_endless.step(1.0 / 60.0)
    assert w_endless.wave_completed is True
    assert w_endless.run_victory is False
    assert w_endless.endless_mode is True


def test_special_characters_pacifist_arms_dealer_multitasker_and_item_hooks() -> None:
    db = load_game_database(DATA_DIR)

    # 1. Pacifist gains bonus materials from surviving enemies at wave end
    w_pac = World(seed=60, db=db)
    pac = w_pac.spawn_player("pacifist")
    pac.godmode = True
    w_pac.start_wave(1, duration=0.5)
    for i in range(10):
        w_pac.spawn_enemy_immediate("baby_alien", 150.0 + i * 25.0, 150.0)
    for _ in range(40):
        w_pac.step(1.0 / 60.0)
    assert w_pac.wave_completed
    assert pac.materials >= 6  # ~10 * 0.65 = 7 materials from surviving enemies!

    # 2. Arms Dealer destroys equipped weapons at wave end + shop guarantees weapons
    w_ad = World(seed=61, db=db)
    ad = w_ad.spawn_player("arms_dealer")
    ad.godmode = True
    w_ad.equip_weapon(ad, "shotgun")
    w_ad.equip_weapon(ad, "pistol")
    w_ad.start_wave(5, duration=0.2)
    for _ in range(20):
        w_ad.step(1.0 / 60.0)
    assert len(ad.weapons) == 0  # Destroyed at wave end!
    session = BetweenWaveSession()
    session.enter(w_ad, ad)
    weapon_offers = [s for s in session.shop.slots if s.kind.value == "weapon"]
    assert len(weapon_offers) >= 2

    # 3. Multitasker holds 12 weapons and gets -5% damage per weapon
    w_mt = World(seed=62, db=db)
    mt = w_mt.spawn_player("multitasker")
    for _ in range(12):
        assert w_mt.equip_weapon(mt, "stick") is not None
    assert w_mt.equip_weapon(mt, "stick") is None
    # Base +20% damage + (12 * -5%) = -40%
    assert w_mt.player_stats(mt).get(StatId.DAMAGE_PCT) == pytest.approx(-40.0)

    # 4. Piggy Bank interest + Lumberjack Shirt 1-hit tree + Pocket Factory turret on tree kill
    w_hooks = World(seed=63, db=db)
    p = w_hooks.spawn_player("well_rounded")
    p.materials = 100
    w_hooks.add_item(p, "piggy_bank")
    w_hooks.add_item(p, "lumberjack_shirt")
    w_hooks.add_item(p, "pocket_factory")
    w_hooks.start_wave(3, duration=20.0)
    assert p.materials == 120  # +20% interest at wave start!
    assert len(w_hooks.trees) >= 1
    tree = w_hooks.trees[0]
    w_hooks._damage_tree(tree, 1.0, p.player_id)  # 1 damage kills tree via Lumberjack Shirt!
    assert not tree.alive
    assert any(s.kind == StructureKind.TURRET for s in w_hooks.structures)  # Pocket Factory!


def test_meta_progression_achievements_resume_run_and_retry_wave(tmp_path: Path) -> None:
    db = load_game_database(DATA_DIR)
    prog_store = ProgressionStore(tmp_path / "profile.json")
    run_store = RunSaveStore(tmp_path / "active_run.json")

    profile = prog_store.load(db)
    assert profile.highest_danger_unlocked == 0
    assert "chunky" not in profile.unlocked_characters

    world = World(seed=88, db=db, danger_level=0)
    p = world.spawn_player("well_rounded")
    p.materials = 150
    p.level = 7
    world.wave_number = 20
    world.total_kills = 140
    for _ in range(6):
        world.equip_weapon(p, "pistol", tier=4)
    world.add_item(p, "coffee")

    # Record Victory -> unlocks Danger 1 + achievements + characters + signature items
    earned = prog_store.record_progress(profile, world, is_victory=True, run_ended=True)
    assert "Crash Zone Cleared" in earned
    assert "Survivor" in earned
    assert "Exterminator" in earned
    assert "Armed to the Teeth" in earned
    assert "Legendary Craft" in earned

    reloaded_profile = prog_store.load(db)
    assert reloaded_profile.highest_danger_unlocked == 1
    assert reloaded_profile.character_best_danger["well_rounded"] == 0
    assert "chunky" in reloaded_profile.unlocked_characters
    assert "pocket_factory" in reloaded_profile.unlocked_items

    # Resume Run & Retry Wave round-trip via RunSnapshot
    session = BetweenWaveSession()
    session.enter(world, p)
    session.shop.toggle_lock(0)
    locked_id = session.shop.slots[0].template_id

    snap = capture_run_snapshot(world, session, next_wave_to_play=21)
    run_store.save(snap)
    loaded_snap = run_store.load()
    assert loaded_snap is not None

    fresh_world = World(seed=1, db=db)
    fresh_session = BetweenWaveSession()
    restore_run_snapshot(loaded_snap, fresh_world, fresh_session)

    assert fresh_world.seed == 88
    assert fresh_world.total_kills == 140
    assert len(fresh_world.players) == 1
    rp = fresh_world.players[0]
    assert rp.materials == 150
    assert rp.level == 7
    assert len(rp.weapons) == 6
    assert rp.weapons[0].tier == 4
    assert rp.item_count("coffee") == 1
    assert fresh_session.shop.slots[0].locked is True
    assert fresh_session.shop.slots[0].template_id == locked_id
