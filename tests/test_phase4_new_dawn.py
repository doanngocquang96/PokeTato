from __future__ import annotations

from pathlib import Path

from src.persistence.profiles import ProfileManager
from src.persistence.progression import ProfileSaveData, ProgressionStore
from src.persistence.run_save import capture_run_snapshot, restore_run_snapshot
from src.simulation.stats import StatId
from src.simulation.world import ArenaBounds, World
from src.systems.between_wave import BetweenWavePhase, BetweenWaveSession
from src.systems.data_loader import load_game_database
from src.systems.shop import ShopOfferKind, ShopSlot
from src.ui.rich_text import format_rich_stat_delta, parse_rich_text

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_ban_system_in_shop_and_crate_and_snapshot_persistence() -> None:
    db = load_game_database(DATA_DIR)
    world = World(seed=401, db=db, max_bans_per_run=2)
    player = world.spawn_player("well_rounded")
    player.materials = 5000
    player.pending_crates = 1

    session = BetweenWaveSession()
    session.enter(world, player)
    assert session.phase == BetweenWavePhase.CRATES
    assert session.current_crate is not None
    crate_banned_id = session.current_crate.item_id

    # Ban #1 in Crate
    recycled = session.ban_crate(world, player)
    assert recycled > 0
    assert crate_banned_id in world.banned_item_ids
    assert world.bans_remaining == 1

    # Ban #2 in Shop
    session.shop.slots = [
        ShopSlot(kind=ShopOfferKind.ITEM, template_id="coffee", tier=1, price=20),
        ShopSlot(kind=ShopOfferKind.ITEM, template_id="helmet", tier=1, price=20),
        ShopSlot(kind=ShopOfferKind.WEAPON, template_id="pistol", tier=1, price=15),
    ]
    assert session.shop.ban_slot(world, 2) is False  # Cannot ban weapon slot
    assert session.shop.ban_slot(world, 0) is True  # Bans coffee
    assert session.shop.slots[0].banned is True
    assert world.bans_remaining == 0
    assert session.shop.ban_slot(world, 1) is False  # Out of bans!

    # Reroll 30 times: neither banned item should ever appear again!
    for _ in range(30):
        assert session.shop.reroll(world, player)
        for slot in session.shop.slots:
            if slot.kind == ShopOfferKind.ITEM:
                assert slot.template_id not in world.banned_item_ids

    # Snapshot persistence preserves bans
    snap = capture_run_snapshot(world, session, next_wave_to_play=2)
    w2 = World(seed=1, db=db)
    s2 = BetweenWaveSession()
    restore_run_snapshot(snap, w2, s2)
    assert w2.banned_item_ids == world.banned_item_ids
    assert w2.bans_used == 2
    assert w2.bans_remaining == 0


def test_weapon_and_item_stats_tracker_and_codex_tracking(tmp_path: Path) -> None:
    db = load_game_database(DATA_DIR)
    world = World(seed=402, arena=ArenaBounds(1200.0, 900.0), db=db)
    p = world.spawn_player("well_rounded")
    p.materials = 100
    world.equip_weapon(p, "pistol")
    world.add_item(p, "piggy_bank")
    world.add_item(p, "lumberjack_shirt")
    world.add_item(p, "pocket_factory")

    world.start_wave(1, duration=20.0)
    # Piggy Bank tracked +20 materials at wave start
    pb = next(it for it in p.items if it.template_id == "piggy_bank")
    assert pb.tracked_materials == 20
    assert pb.tracked_triggers == 1

    # Chop tree -> tracks Lumberjack Shirt & Pocket Factory triggers
    tree = world.trees[0]
    world._damage_tree(tree, 1.0, p.player_id)
    lj = next(it for it in p.items if it.template_id == "lumberjack_shirt")
    pf = next(it for it in p.items if it.template_id == "pocket_factory")
    assert lj.tracked_triggers == 1
    assert pf.tracked_triggers == 1

    # Kill an enemy -> weapon tracks total_damage_dealt & total_kills + Codex enemy kills!
    enemy = world.spawn_enemy_immediate("baby_alien", p.x + 120.0, p.y)
    assert enemy is not None
    for _ in range(90):
        world.step(1.0 / 60.0)
    assert p.weapons[0].total_damage_dealt > 0.0
    assert p.weapons[0].total_kills >= 1
    assert world.enemy_kills_by_id.get("baby_alien", 0) >= 1

    # Codex profile records per-map completion, discovered weapons/items, & enemy kills
    store = ProgressionStore(tmp_path / "profile.json")
    profile = store.load(db)
    world.danger_level = 2
    store.record_progress(profile, world, is_victory=True, run_ended=True)
    reloaded = store.load(db)
    assert reloaded.best_danger_for("well_rounded", "crash_zone") == 2
    assert reloaded.enemy_kill_counts.get("baby_alien", 0) >= 1
    assert "pistol" in reloaded.discovered_weapons
    assert "piggy_bank" in reloaded.discovered_items


def test_save_profiles_crud_duplication_and_legacy_migration(tmp_path: Path) -> None:
    db = load_game_database(DATA_DIR)

    # Seed a legacy Phase 3 `saves/profile.json` and verify auto-migration!
    legacy = ProfileSaveData(
        profile_name="Legacy Hero", highest_danger_unlocked=3, total_victories=4
    )
    legacy.ensure_defaults(db)
    ProgressionStore(tmp_path / "profile.json").save(legacy)

    mgr = ProfileManager(tmp_path)
    active = mgr.load_active(db)
    assert active.profile_name == "Legacy Hero"
    assert active.highest_danger_unlocked == 3
    assert mgr.delete_profile("default") is False  # Cannot delete last remaining profile!

    # Create fresh profile
    p2_id = mgr.create_profile("Challenge Save", db, activate=True)
    p2 = mgr.load_active(db)
    assert p2.profile_name == "Challenge Save"
    assert p2.highest_danger_unlocked == 0  # Independent from Legacy Hero!

    # Duplicate default profile -> verify deep copy independence
    dup_id = mgr.duplicate_profile("default", "Hero Clone", db, activate=False)
    dup_data = mgr.progression_store(dup_id).load(db)
    assert dup_data.profile_name == "Hero Clone"
    assert dup_data.highest_danger_unlocked == 3
    dup_data.highest_danger_unlocked = 5
    mgr.progression_store(dup_id).save(dup_data)
    assert mgr.progression_store("default").load(db).highest_danger_unlocked == 3

    # Rename & Switch & Delete
    assert mgr.rename_profile(p2_id, "Speedrun", db) is True
    assert mgr.progression_store(p2_id).load(db).profile_name == "Speedrun"
    summaries = mgr.list_profiles(db)
    assert len(summaries) == 3

    assert mgr.delete_profile(p2_id) is True
    assert len(mgr.list_profiles(db)) == 2
    assert mgr.active_profile_id == "default"


def test_rich_text_markup_parser_and_stat_coloring() -> None:
    pos_markup = format_rich_stat_delta(StatId.ATTACK_SPEED, 10.0)
    spans = parse_rich_text(pos_markup)
    assert any(s.text == "+10" and s.color == (110, 235, 145) for s in spans)
    assert any(s.icon_id == "attack_speed" for s in spans)

    # Negative Shop Price is GOOD (green discount)!
    discount_markup = format_rich_stat_delta(StatId.SHOP_PRICE_PCT, -5.0)
    d_spans = parse_rich_text(discount_markup)
    assert any(s.text == "-5" and s.color == (110, 235, 145) for s in d_spans)
    assert any(s.icon_id == "shop_price_pct" for s in d_spans)

    # Negative Dodge is BAD (red)!
    neg_markup = format_rich_stat_delta(StatId.DODGE, -2.0)
    n_spans = parse_rich_text(neg_markup)
    assert any(s.text == "-2" and s.color == (248, 105, 105) for s in n_spans)
