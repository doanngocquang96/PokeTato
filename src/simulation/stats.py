from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class StatId(StrEnum):
    # 16 Core Brotato Stats
    MAX_HP = "max_hp"
    HP_REGEN = "hp_regen"
    LIFE_STEAL = "life_steal"
    DAMAGE_PCT = "damage_pct"
    MELEE_DAMAGE = "melee_damage"
    RANGED_DAMAGE = "ranged_damage"
    ELEMENTAL_DAMAGE = "elemental_damage"
    ATTACK_SPEED = "attack_speed"
    CRIT_CHANCE = "crit_chance"
    ENGINEERING = "engineering"
    RANGE = "range"
    ARMOR = "armor"
    DODGE = "dodge"
    SPEED = "speed"
    LUCK = "luck"
    HARVESTING = "harvesting"

    # Secondary / Combat & Utility Stats
    PICKUP_RANGE = "pickup_range"
    XP_GAIN_PCT = "xp_gain_pct"
    EXPLOSION_DAMAGE_PCT = "explosion_damage_pct"
    EXPLOSION_SIZE_PCT = "explosion_size_pct"
    KNOCKBACK = "knockback"
    PIERCE = "pierce"
    BOUNCE = "bounce"
    CONSUMABLE_HEAL = "consumable_heal"
    WEAPON_SLOTS = "weapon_slots"
    ENEMY_COUNT_PCT = "enemy_count_pct"
    SHOP_PRICE_PCT = "shop_price_pct"

    # DLC Mechanics (Abyssal Terrors + Primal Dread)
    CURSE = "curse"
    EVOLUTION = "evolution"  # Positive -> Mecha branch, Negative -> Mutation branch


class ModifierOp(StrEnum):
    ADD = "add"  # Flat addition (most Brotato stats)
    MUL_PCT = "mul_pct"  # Percentage multiplier on stat gains / totals (e.g. One-Armed +200%)
    OVERRIDE = "override"  # Hard override (e.g. cap changes or forced values)


@dataclass(frozen=True, slots=True)
class StatModifier:
    """Single declarative stat modification coming from a character, item, weapon set, or buff."""

    stat: StatId
    value: float
    op: ModifierOp = ModifierOp.ADD
    source: str = "unknown"
    is_cursed: bool = False
    strip_if_negative: bool = False  # Ready for Primal Dread Mutation branch


DEFAULT_BASE_STATS: dict[StatId, float] = {
    StatId.MAX_HP: 10.0,
    StatId.HP_REGEN: 0.0,
    StatId.LIFE_STEAL: 0.0,
    StatId.DAMAGE_PCT: 0.0,
    StatId.MELEE_DAMAGE: 0.0,
    StatId.RANGED_DAMAGE: 0.0,
    StatId.ELEMENTAL_DAMAGE: 0.0,
    StatId.ATTACK_SPEED: 0.0,
    StatId.CRIT_CHANCE: 0.0,
    StatId.ENGINEERING: 0.0,
    StatId.RANGE: 0.0,
    StatId.ARMOR: 0.0,
    StatId.DODGE: 0.0,
    StatId.SPEED: 0.0,
    StatId.LUCK: 0.0,
    StatId.HARVESTING: 0.0,
    StatId.PICKUP_RANGE: 0.0,
    StatId.XP_GAIN_PCT: 0.0,
    StatId.EXPLOSION_DAMAGE_PCT: 0.0,
    StatId.EXPLOSION_SIZE_PCT: 0.0,
    StatId.KNOCKBACK: 0.0,
    StatId.PIERCE: 0.0,
    StatId.BOUNCE: 0.0,
    StatId.CONSUMABLE_HEAL: 0.0,
    StatId.WEAPON_SLOTS: 6.0,
    StatId.ENEMY_COUNT_PCT: 0.0,
    StatId.SHOP_PRICE_PCT: 0.0,
    StatId.CURSE: 0.0,
    StatId.EVOLUTION: 0.0,
}


@dataclass(frozen=True, slots=True)
class StatCaps:
    """Configurable per-character / per-run stat caps."""

    max_dodge: float = 60.0
    min_max_hp: float = 1.0
    min_speed: float = -50.0
    max_speed: float = 200.0
    min_weapon_slots: int = 0
    max_weapon_slots: int = 12


@dataclass(frozen=True, slots=True)
class ComputedStats:
    """Immutable snapshot of resolved stats after applying all modifiers & caps."""

    values: dict[StatId, float]

    def get(self, stat: StatId) -> float:
        return self.values[stat]

    def effective_dodge_chance(self) -> float:
        """Return dodge probability in [0.0, max_dodge / 100]."""
        return max(0.0, self.values[StatId.DODGE]) / 100.0

    def armor_damage_multiplier(self) -> float:
        """Brotato armor formula:
        - Positive armor: damage taken = 1 / (1 + armor / 15)
        - Negative armor: damage taken = 1 + abs(armor) / (15 + abs(armor))  (up to ~2x)
        """
        armor = self.values[StatId.ARMOR]
        if armor >= 0.0:
            return 1.0 / (1.0 + armor / 15.0)
        neg = -armor
        return 1.0 + (neg / (15.0 + neg))

    def move_speed_px_per_sec(self, base_px_per_sec: float = 260.0) -> float:
        """Convert Speed (%) stat into arena movement speed in pixels/sec."""
        return base_px_per_sec * (1.0 + self.values[StatId.SPEED] / 100.0)

    def weapon_slots(self) -> int:
        return int(self.values[StatId.WEAPON_SLOTS])


def recompute_stats(
    modifiers: Iterable[StatModifier],
    *,
    base: dict[StatId, float] | None = None,
    caps: StatCaps | None = None,
) -> ComputedStats:
    """Pure, deterministic stat computation from base + active modifiers.

    Never mutate stat fields incrementally on Player; always recompute cleanly
    from active modifier sources so equipping/selling/cursing/mutating never drifts.
    """
    resolved_caps = caps or StatCaps()
    totals: dict[StatId, float] = dict(DEFAULT_BASE_STATS)
    if base:
        totals.update(base)

    mul_pct: dict[StatId, float] = {}
    overrides: dict[StatId, float] = {}

    for mod in modifiers:
        if mod.strip_if_negative and mod.value < 0.0 and mod.op == ModifierOp.ADD:
            continue
        if mod.op == ModifierOp.ADD:
            totals[mod.stat] = totals.get(mod.stat, 0.0) + mod.value
        elif mod.op == ModifierOp.MUL_PCT:
            mul_pct[mod.stat] = mul_pct.get(mod.stat, 0.0) + mod.value
        elif mod.op == ModifierOp.OVERRIDE:
            overrides[mod.stat] = mod.value

    for stat, pct in mul_pct.items():
        totals[stat] = totals[stat] * (1.0 + pct / 100.0)

    for stat, value in overrides.items():
        totals[stat] = value

    # Apply global / character caps in one single place.
    totals[StatId.MAX_HP] = max(resolved_caps.min_max_hp, totals[StatId.MAX_HP])
    totals[StatId.DODGE] = min(resolved_caps.max_dodge, totals[StatId.DODGE])
    totals[StatId.SPEED] = max(
        resolved_caps.min_speed, min(resolved_caps.max_speed, totals[StatId.SPEED])
    )
    totals[StatId.WEAPON_SLOTS] = float(
        max(
            resolved_caps.min_weapon_slots,
            min(resolved_caps.max_weapon_slots, int(round(totals[StatId.WEAPON_SLOTS]))),
        )
    )

    return ComputedStats(values=totals)
