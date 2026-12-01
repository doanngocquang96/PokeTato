from __future__ import annotations

from pathlib import Path

import pytest

from src.core.input import PlayerInput
from src.simulation.entities import StructureKind
from src.simulation.stats import StatId, StatModifier
from src.simulation.world import ArenaBounds, World
from src.systems.between_wave import BetweenWavePhase, BetweenWaveSession
from src.systems.data_loader import EnemyBehavior, load_game_database
from src.systems.hooks import create_default_hook_registry
from src.systems.shop import ShopOfferKind, ShopSlot

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_all_json_hook_ids_are_registered() -> None:
    """Guard against typos or missing hook implementations in JSON data."""
    db = load_game_database(DATA_DIR)
    registry = create_default_hook_registry()

    for char in db.characters.values():
        for href in char.hooks:
            assert registry.has(href.hook_id), f"Unregistered char hook: {href.hook_id}"
    for weapon in db.weapons.values():
        for href in weapon.hooks:
            assert registry.has(href.hook_id), f"Unregistered weapon hook: {href.hook_id}"
    for item in db.items.values():
        for href in item.hooks:
            assert registry.has(href.hook_id), f"Unregistered item hook: {href.hook_id}"


def test_weapon_set_bonuses_update_dynamically() -> None:
    db = load_game_database(DATA_DIR)
    world = World(seed=10, db=db)
    player = world.spawn_player("well_rounded")

    base_range = world.player_stats(player).get(StatId.RANGE)
    world.equip_weapon(player, "pistol")
    assert world.player_stats(player).get(StatId.RANGE) == base_range

    world.equip_weapon(player, "smg")  # 2 Gun weapons -> +10 Range
    assert world.player_stats(player).get(StatId.RANGE) == pytest.approx(base_range + 10.0)

    world.equip_weapon(player, "medical_gun")  # 3 Gun weapons -> +20 Range
    assert world.player_stats(player).get(StatId.RANGE) == pytest.approx(base_range + 20.0)

    world.remove_weapon(player, 2)  # Back to 2 Gun weapons -> +10 Range
    assert world.player_stats(player).get(StatId.RANGE) == pytest.approx(base_range + 10.0)


def test_hp_regen_life_steal_burn_bounce_and_explosion() -> None:
    db = load_game_database(DATA_DIR)
    world = World(seed=20, arena=ArenaBounds(1200.0, 900.0), db=db)
    player = world.spawn_player("well_rounded")
    player.add_modifier(StatModifier(StatId.HP_REGEN, 15.0))
    player.add_modifier(StatModifier(StatId.LIFE_STEAL, 100.0))
    player.add_modifier(StatModifier(StatId.BOUNCE, 1.0))
    player.add_modifier(StatModifier(StatId.ELEMENTAL_DAMAGE, 10.0))

    world.equip_weapon(player, "wand")
    world.equip_weapon(player, "rocket_launcher")
    world.start_wave(1, duration=20.0)
    player.godmode = True
    player.hp = 5.0

    # Place two tough enemies close together to verify burn, bounce, explosion & life steal
    e1 = world.spawn_enemy_immediate("butcher_elite", player.x + 140.0, player.y)
    e2 = world.spawn_enemy_immediate("butcher_elite", player.x + 210.0, player.y + 10.0)
    assert e1 is not None and e2 is not None

    saw_explosion = False
    saw_burn = False
    for _ in range(180):  # 3 seconds
        world.step(1.0 / 60.0)
        if world.explosions:
            saw_explosion = True
        if e1.burn_remaining > 0.0 or e2.burn_remaining > 0.0:
            saw_burn = True

    assert saw_explosion
    assert saw_burn
    assert player.hp > 5.0  # Healed via HP Regen and/or Life Steal
    assert e1.hp < e1.max_hp and e2.hp < e2.max_hp


def test_bull_explode_hook_and_engineer_structures_and_trees() -> None:
    db = load_game_database(DATA_DIR)
    world = World(seed=30, arena=ArenaBounds(1200.0, 900.0), db=db)
    bull = world.spawn_player("bull")
    world.start_wave(1, duration=20.0)
    assert len(world.trees) >= 3

    # Enemy collides with Bull -> Bull explodes on taking damage!
    chaser = world.spawn_enemy_immediate("baby_alien", bull.x + 5.0, bull.y)
    assert chaser is not None
    world.step(1.0 / 60.0)
    assert len(world.explosions) >= 1
    assert not chaser.alive  # Killed by Bull's on-damage explosion

    # Engineer + Wrench + Landmines -> spawns turret on wave start & landmine detonates on enemy
    world2 = World(seed=31, arena=ArenaBounds(1200.0, 900.0), db=db)
    eng = world2.spawn_player("engineer")
    world2.equip_weapon(eng, "wrench")
    world2.add_item(eng, "landmines")
    world2.start_wave(1, duration=20.0)
    assert any(s.kind == StructureKind.TURRET for s in world2.structures)

    mine = world2.spawn_landmine_for_player(eng, x=400.0, y=400.0)
    victim = world2.spawn_enemy_immediate("baby_alien", 405.0, 400.0)
    assert victim is not None
    world2.step(1.0 / 60.0)
    assert not mine.alive
    assert not victim.alive


def test_between_wave_crate_levelup_shop_combine_lock_sell_and_demon() -> None:
    db = load_game_database(DATA_DIR)
    world = World(seed=40, db=db)
    player = world.spawn_player("well_rounded")
    player.materials = 500
    player.pending_crates = 2
    player.pending_level_ups = 1

    session = BetweenWaveSession()
    session.enter(world, player)

    def _phase() -> BetweenWavePhase:
        return session.phase

    # 1. Crate phase: Take first, Recycle second
    assert _phase() == BetweenWavePhase.CRATES
    assert session.take_crate(world, player)
    assert len(player.items) == 1
    assert _phase() == BetweenWavePhase.CRATES
    before_mat = player.materials
    recycled = session.recycle_crate(world, player)
    assert recycled > 0
    assert player.materials == before_mat + recycled

    # 2. Level Up phase: 4 options + Reroll + Pick
    assert _phase() == BetweenWavePhase.LEVEL_UP
    assert len(session.level_up_options) == 4
    assert session.reroll_level_up(world, player)
    assert session.pick_level_up(world, player, 0)

    # 3. Shop phase: Lock persists across reroll & wave, Buy, Combine Tier I->IV, Sell
    assert _phase() == BetweenWavePhase.SHOP
    assert len(session.shop.slots) == 4
    locked_tpl = session.shop.slots[0].template_id
    assert session.shop.toggle_lock(0) is True
    assert session.shop.reroll(world, player) is True
    assert session.shop.slots[0].template_id == locked_tpl
    assert session.shop.slots[0].locked is True

    # Combine two Tier I pistols -> Tier II -> sell
    world.equip_weapon(player, "pistol", tier=1)
    world.equip_weapon(player, "pistol", tier=1)
    assert session.shop.combine_weapon(world, player, 0) is True
    assert len(player.weapons) == 1
    assert player.weapons[0].tier == 2

    sold_for = session.shop.sell_weapon(world, player, 0)
    assert sold_for > 0
    assert len(player.weapons) == 0

    # Demon buys shop slot with Max HP when materials == 0
    demon_world = World(seed=41, db=db)
    demon = demon_world.spawn_player("demon")
    demon.materials = 0
    demon_shop = BetweenWaveSession()
    demon_shop.shop.slots = [
        ShopSlot(kind=ShopOfferKind.ITEM, template_id="coffee", tier=1, price=20)
    ]
    hp_before = demon_world.player_stats(demon).get(StatId.MAX_HP)
    assert demon_shop.shop.buy(demon_world, demon, 0) is True
    assert demon_world.player_stats(demon).get(StatId.MAX_HP) < hp_before


def test_full_wave_1_to_wave_20_victory_run() -> None:
    """Phase 2 completion criterion: complete full Wave 1 -> Wave 20 run with clear Victory."""
    db = load_game_database(DATA_DIR)
    world = World(seed=2026, arena=ArenaBounds(1600.0, 1200.0), db=db, danger_level=1)
    player = world.spawn_player("well_rounded")
    player.godmode = True  # Focus test on full 20-wave progression, elites, boss & shop loop
    world.equip_weapon(player, "pistol")
    world.equip_weapon(player, "stick")

    session = BetweenWaveSession()
    saw_elite = False
    saw_boss = False

    for wave in range(1, 21):
        # Shortened wave duration for fast automated 20-wave integration verification
        world.start_wave(wave, duration=2.5)
        for _ in range(160):
            world.step(1.0 / 60.0, {player.player_id: PlayerInput(move_x=0.4, move_y=0.2)})
            if any(e.behavior == EnemyBehavior.ELITE for e in world.enemies):
                saw_elite = True
            if any(e.behavior == EnemyBehavior.BOSS for e in world.enemies):
                saw_boss = True
            if world.wave_completed:
                break

        assert world.wave_completed, f"Wave {wave} did not complete"
        if wave < 20:
            assert not world.run_victory
            session.enter(world, player)
            while session.phase == BetweenWavePhase.CRATES:
                session.take_crate(world, player)
            while session.phase == BetweenWavePhase.LEVEL_UP:
                session.pick_level_up(world, player, 0)
            assert session.phase == BetweenWavePhase.SHOP
            # Buy first affordable offer if available
            for idx in range(len(session.shop.slots)):
                session.shop.buy(world, player, idx)
        else:
            assert world.run_victory is True

    assert saw_elite
    assert saw_boss
    assert player.materials > 0 or len(player.items) > 0 or len(player.weapons) > 2
