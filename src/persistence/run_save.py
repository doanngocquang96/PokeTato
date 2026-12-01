from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from src.simulation.instances import ItemInstance, MechaChipInstance, WeaponInstance
from src.simulation.player import Player
from src.simulation.stats import ModifierOp, StatId, StatModifier
from src.simulation.world import World
from src.systems.between_wave import BetweenWaveSession
from src.systems.difficulty import AccessibilityConfig
from src.systems.shop import ShopOfferKind, ShopSlot


class SavedModifier(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stat: StatId
    value: float
    op: ModifierOp = ModifierOp.ADD
    source: str = "saved"
    is_cursed: bool = False
    strip_if_negative: bool = False


class SavedMechaChip(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chip_id: str
    modifiers: list[SavedModifier] = Field(default_factory=list)


class SavedWeapon(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instance_id: str
    template_id: str
    tier: int = 1
    is_cursed: bool = False
    curse_multiplier: float = 1.0
    total_damage_dealt: float = 0.0
    total_kills: int = 0
    mecha_chips: list[SavedMechaChip] = Field(default_factory=list)


class SavedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instance_id: str
    template_id: str
    is_cursed: bool = False
    curse_multiplier: float = 1.0
    is_mutated: bool = False
    strip_negative_stats: bool = False
    effect_stacks: int = 1
    tracked_damage: float = 0.0
    tracked_healing: float = 0.0
    tracked_materials: int = 0
    tracked_triggers: int = 0


class SavedPlayer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    player_id: int
    character_id: str
    hp: float
    xp: float
    level: int
    materials: int
    pending_level_ups: int = 0
    pending_crates: int = 0
    permanent_modifiers: list[SavedModifier] = Field(default_factory=list)
    weapons: list[SavedWeapon] = Field(default_factory=list)
    items: list[SavedItem] = Field(default_factory=list)


class SavedShopSlot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: ShopOfferKind
    template_id: str
    tier: int
    price: int
    locked: bool = False
    purchased: bool = False
    banned: bool = False


class RunSnapshot(BaseModel):
    """Complete serializable mid-run snapshot for Resume Run & Retry Wave."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = 1
    seed: int
    map_id: str = "crash_zone"
    danger_level: int = 0
    endless_mode: bool = False
    wave_number: int = 1
    next_wave_to_play: int = 1
    total_kills: int = 0
    banned_item_ids: list[str] = Field(default_factory=list)
    max_bans_per_run: int = 5
    bans_used: int = 0
    accessibility: AccessibilityConfig = Field(default_factory=AccessibilityConfig)
    players: list[SavedPlayer] = Field(default_factory=list)
    shop_slots: list[SavedShopSlot] = Field(default_factory=list)


def _dump_mod(m: StatModifier) -> SavedModifier:
    return SavedModifier(
        stat=m.stat,
        value=m.value,
        op=m.op,
        source=m.source,
        is_cursed=m.is_cursed,
        strip_if_negative=m.strip_if_negative,
    )


def _load_mod(m: SavedModifier) -> StatModifier:
    return StatModifier(
        stat=m.stat,
        value=m.value,
        op=m.op,
        source=m.source,
        is_cursed=m.is_cursed,
        strip_if_negative=m.strip_if_negative,
    )


def capture_run_snapshot(
    world: World,
    between_wave: BetweenWaveSession,
    *,
    next_wave_to_play: int,
) -> RunSnapshot:
    saved_players: list[SavedPlayer] = []
    for p in world.players:
        saved_weapons = [
            SavedWeapon(
                instance_id=w.instance_id,
                template_id=w.template_id,
                tier=w.tier,
                is_cursed=w.is_cursed,
                curse_multiplier=w.curse_multiplier,
                total_damage_dealt=w.total_damage_dealt,
                total_kills=w.total_kills,
                mecha_chips=[
                    SavedMechaChip(
                        chip_id=c.chip_id,
                        modifiers=[_dump_mod(m) for m in c.modifiers],
                    )
                    for c in w.mecha_chips
                ],
            )
            for w in p.weapons
        ]
        saved_items = [
            SavedItem(
                instance_id=it.instance_id,
                template_id=it.template_id,
                is_cursed=it.is_cursed,
                curse_multiplier=it.curse_multiplier,
                is_mutated=it.is_mutated,
                strip_negative_stats=it.strip_negative_stats,
                effect_stacks=it.effect_stacks,
                tracked_damage=it.tracked_damage,
                tracked_healing=it.tracked_healing,
                tracked_materials=it.tracked_materials,
                tracked_triggers=it.tracked_triggers,
            )
            for it in p.items
        ]
        saved_players.append(
            SavedPlayer(
                player_id=p.player_id,
                character_id=p.character_id,
                hp=p.hp,
                xp=p.xp,
                level=p.level,
                materials=p.materials,
                pending_level_ups=p.pending_level_ups,
                pending_crates=p.pending_crates,
                permanent_modifiers=[_dump_mod(m) for m in p.permanent_modifiers],
                weapons=saved_weapons,
                items=saved_items,
            )
        )

    saved_slots = [
        SavedShopSlot(
            kind=s.kind,
            template_id=s.template_id,
            tier=s.tier,
            price=s.price,
            locked=s.locked,
            purchased=s.purchased,
            banned=s.banned,
        )
        for s in between_wave.shop.slots
    ]

    return RunSnapshot(
        seed=world.seed,
        map_id=world.map_id,
        danger_level=world.danger_level,
        endless_mode=world.endless_mode,
        wave_number=world.wave_number,
        next_wave_to_play=next_wave_to_play,
        total_kills=world.total_kills,
        banned_item_ids=sorted(world.banned_item_ids),
        max_bans_per_run=world.max_bans_per_run,
        bans_used=world.bans_used,
        accessibility=world.accessibility.model_copy(deep=True),
        players=saved_players,
        shop_slots=saved_slots,
    )


def restore_run_snapshot(
    snapshot: RunSnapshot,
    world: World,
    between_wave: BetweenWaveSession,
) -> None:
    world.seed = snapshot.seed
    world.map_id = snapshot.map_id
    world.danger_level = snapshot.danger_level
    world.endless_mode = snapshot.endless_mode
    world.wave_number = snapshot.wave_number
    world.total_kills = snapshot.total_kills
    world.banned_item_ids = set(snapshot.banned_item_ids)
    world.max_bans_per_run = snapshot.max_bans_per_run
    world.bans_used = snapshot.bans_used
    world.accessibility = snapshot.accessibility.model_copy(deep=True)
    world.players.clear()

    for sp in snapshot.players:
        p = Player(
            player_id=sp.player_id,
            character_id=sp.character_id,
            x=world.arena.width * 0.5,
            y=world.arena.height * 0.5,
            hp=sp.hp,
            xp=sp.xp,
            level=sp.level,
            materials=sp.materials,
            pending_level_ups=sp.pending_level_ups,
            pending_crates=sp.pending_crates,
            permanent_modifiers=[_load_mod(m) for m in sp.permanent_modifiers],
            weapons=[
                WeaponInstance(
                    instance_id=w.instance_id,
                    template_id=w.template_id,
                    tier=w.tier,
                    is_cursed=w.is_cursed,
                    curse_multiplier=w.curse_multiplier,
                    total_damage_dealt=w.total_damage_dealt,
                    total_kills=w.total_kills,
                    mecha_chips=[
                        MechaChipInstance(
                            chip_id=c.chip_id,
                            modifiers=[_load_mod(m) for m in c.modifiers],
                        )
                        for c in w.mecha_chips
                    ],
                )
                for w in sp.weapons
            ],
            items=[
                ItemInstance(
                    instance_id=it.instance_id,
                    template_id=it.template_id,
                    is_cursed=it.is_cursed,
                    curse_multiplier=it.curse_multiplier,
                    is_mutated=it.is_mutated,
                    strip_negative_stats=it.strip_negative_stats,
                    effect_stacks=it.effect_stacks,
                    tracked_damage=it.tracked_damage,
                    tracked_healing=it.tracked_healing,
                    tracked_materials=it.tracked_materials,
                    tracked_triggers=it.tracked_triggers,
                )
                for it in sp.items
            ],
        )
        p.mark_stats_dirty()
        world.players.append(p)
        world.rebuild_player_hooks(p)
        world.player_stats(p)

    between_wave.shop.wave_number = snapshot.wave_number
    between_wave.shop.slots = [
        ShopSlot(
            kind=s.kind,
            template_id=s.template_id,
            tier=s.tier,
            price=s.price,
            locked=s.locked,
            purchased=s.purchased,
            banned=s.banned,
        )
        for s in snapshot.shop_slots
    ]


class RunSaveStore:
    """Atomic persistence for `active_run.json` (Resume Run)."""

    def __init__(self, save_path: Path) -> None:
        self.save_path = save_path

    def exists(self) -> bool:
        return self.save_path.exists()

    def save(self, snapshot: RunSnapshot) -> None:
        self.save_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.save_path.with_suffix(".tmp")
        tmp.write_text(snapshot.model_dump_json(indent=2), encoding="utf-8")
        os.replace(tmp, self.save_path)

    def load(self) -> RunSnapshot | None:
        if not self.save_path.exists():
            return None
        return RunSnapshot.model_validate_json(self.save_path.read_text(encoding="utf-8"))

    def clear(self) -> None:
        if self.save_path.exists():
            self.save_path.unlink()
