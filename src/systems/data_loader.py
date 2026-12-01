from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.simulation.stats import ModifierOp, StatId, StatModifier


class ContentPack(StrEnum):
    BASE = "base"
    ABYSSAL_TERRORS = "abyssal_terrors"
    PRIMAL_DREAD = "primal_dread"


class WeaponTag(StrEnum):
    PRIMITIVE = "primitive"
    GUN = "gun"
    BLADE = "blade"
    PRECISE = "precise"
    MEDICAL = "medical"
    TOOL = "tool"
    ELEMENTAL = "elemental"
    EXPLOSIVE = "explosive"
    HEAVY = "heavy"
    SUPPORT = "support"
    UNARMED = "unarmed"


class WeaponAttackKind(StrEnum):
    MELEE = "melee"
    RANGED = "ranged"
    STRUCTURE = "structure"


class ModifierDef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stat: StatId
    value: float
    op: ModifierOp = ModifierOp.ADD

    def to_runtime(self, source: str) -> StatModifier:
        return StatModifier(stat=self.stat, value=self.value, op=self.op, source=source)


class HookRef(BaseModel):
    """Declarative reference to a registered gameplay hook (e.g. bull_explode_on_hit)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    hook_id: str = Field(min_length=1)
    params: dict[str, float | int | str | bool] = Field(default_factory=dict)


class WeaponTierStats(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tier: Literal[1, 2, 3, 4]
    base_damage: float = Field(ge=0.0)
    cooldown: float = Field(gt=0.0)
    range: float = Field(gt=0.0)
    crit_multiplier: float = Field(default=2.0, ge=1.0)
    crit_chance_bonus: float = Field(default=0.0, ge=0.0, le=100.0)
    knockback: float = Field(default=0.0, ge=0.0)
    base_price: int = Field(gt=0)


class WeaponDef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1)
    pack: ContentPack = ContentPack.BASE
    attack_kind: WeaponAttackKind
    tags: list[WeaponTag] = Field(min_length=1)
    scaling: dict[StatId, float] = Field(default_factory=dict)
    passive_modifiers: list[ModifierDef] = Field(default_factory=list)
    hooks: list[HookRef] = Field(default_factory=list)
    tiers: list[WeaponTierStats] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def validate_unique_tiers(self) -> WeaponDef:
        tier_numbers = [t.tier for t in self.tiers]
        if len(set(tier_numbers)) != len(tier_numbers):
            raise ValueError(f"Weapon '{self.id}' has duplicate tier definitions")
        return self


class ItemDef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1)
    pack: ContentPack = ContentPack.BASE
    tier: Literal[1, 2, 3, 4] = 1
    base_price: int = Field(gt=0)
    unique: bool = False
    max_stacks: int | None = Field(default=None, ge=1)
    tags: list[str] = Field(default_factory=list)
    modifiers: list[ModifierDef] = Field(default_factory=list)
    hooks: list[HookRef] = Field(default_factory=list)
    can_be_cursed: bool = True
    can_be_mutated: bool = True


class CharacterDef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1)
    pack: ContentPack = ContentPack.BASE
    description: str = ""
    modifiers: list[ModifierDef] = Field(default_factory=list)
    starting_weapon_choices: list[str] = Field(default_factory=list)
    hooks: list[HookRef] = Field(default_factory=list)


class EnemyBehavior(StrEnum):
    CHASER = "chaser"
    SHOOTER = "shooter"
    CHARGER = "charger"
    ELITE = "elite"
    BOSS = "boss"


class WaveKind(StrEnum):
    NORMAL = "normal"
    HORDE = "horde"
    ELITE = "elite"
    BOSS = "boss"


class WaveDef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    wave: int = Field(ge=1, le=20)
    kind: WaveKind = WaveKind.NORMAL
    duration: float = Field(gt=0.0)
    spawn_interval: float = Field(gt=0.0)
    group_min: int = Field(ge=1)
    group_max: int = Field(ge=1)
    max_active: int = Field(ge=1)
    base_trees: int = Field(default=3, ge=0)
    enemy_weights: dict[str, float] = Field(min_length=1)


class EnemyDef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1)
    pack: ContentPack = ContentPack.BASE
    behavior: EnemyBehavior
    base_hp: float = Field(gt=0.0)
    hp_per_wave: float = Field(default=0.0, ge=0.0)
    damage: float = Field(ge=0.0)
    damage_per_wave: float = Field(default=0.0, ge=0.0)
    speed: float = Field(ge=0.0)
    radius: float = Field(gt=0.0)
    material_drop: int = Field(default=1, ge=0)
    can_fly: bool = False  # Ready for Primal Dread Jungle holes/obstacles


class GameDatabase(BaseModel):
    """Validated in-memory catalog of all static JSON content."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    characters: dict[str, CharacterDef]
    weapons: dict[str, WeaponDef]
    items: dict[str, ItemDef]
    enemies: dict[str, EnemyDef]
    waves: dict[int, WaveDef] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_cross_references(self) -> GameDatabase:
        for char in self.characters.values():
            for weapon_id in char.starting_weapon_choices:
                if weapon_id not in self.weapons:
                    raise ValueError(
                        f"Character '{char.id}' references unknown starting weapon '{weapon_id}'"
                    )
        for wave_def in self.waves.values():
            for enemy_id in wave_def.enemy_weights:
                if enemy_id not in self.enemies:
                    raise ValueError(f"Wave {wave_def.wave} references unknown enemy '{enemy_id}'")
        return self


class _HasId(Protocol):
    id: str


_ModelT = TypeVar("_ModelT", bound=BaseModel)
_IdModelT = TypeVar("_IdModelT", bound=_HasId)


def _load_collection(path: Path, model_cls: type[_ModelT]) -> list[_ModelT]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{path} must contain a JSON array")
    return [model_cls.model_validate(entry) for entry in raw]


def _index_by_id(entries: list[_IdModelT], label: str) -> dict[str, _IdModelT]:
    result: dict[str, _IdModelT] = {}
    for item in entries:
        if item.id in result:
            raise ValueError(f"Duplicate {label} id: '{item.id}'")
        result[item.id] = item
    return result


def load_game_database(data_dir: Path) -> GameDatabase:
    """Load and strictly validate all JSON content files from `data_dir`."""
    characters_raw = _load_collection(data_dir / "characters.json", CharacterDef)
    weapons_raw = _load_collection(data_dir / "weapons.json", WeaponDef)
    items_raw = _load_collection(data_dir / "items.json", ItemDef)
    enemies_raw = _load_collection(data_dir / "enemies.json", EnemyDef)

    waves_map: dict[int, WaveDef] = {}
    waves_path = data_dir / "waves.json"
    if waves_path.exists():
        waves_raw = _load_collection(waves_path, WaveDef)
        for wdef in waves_raw:
            if wdef.wave in waves_map:
                raise ValueError(f"Duplicate wave definition: {wdef.wave}")
            waves_map[wdef.wave] = wdef

    return GameDatabase(
        characters=_index_by_id(characters_raw, "character"),
        weapons=_index_by_id(weapons_raw, "weapon"),
        items=_index_by_id(items_raw, "item"),
        enemies=_index_by_id(enemies_raw, "enemy"),
        waves=waves_map,
    )
