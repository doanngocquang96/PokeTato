from __future__ import annotations

from collections import Counter

from src.simulation.instances import WeaponInstance
from src.simulation.stats import StatId, StatModifier
from src.systems.data_loader import WeaponDef, WeaponTag

# Brotato-inspired Weapon Class Set Bonuses keyed by (tag, count >= 2..6).
# Each entry maps the threshold count (2..6) to the TOTAL cumulative bonus modifiers at that count.
WEAPON_SET_BONUSES: dict[WeaponTag, dict[int, list[tuple[StatId, float]]]] = {
    WeaponTag.PRIMITIVE: {
        2: [(StatId.MAX_HP, 3.0)],
        3: [(StatId.MAX_HP, 6.0)],
        4: [(StatId.MAX_HP, 9.0)],
        5: [(StatId.MAX_HP, 12.0)],
        6: [(StatId.MAX_HP, 15.0)],
    },
    WeaponTag.GUN: {
        2: [(StatId.RANGE, 10.0)],
        3: [(StatId.RANGE, 20.0)],
        4: [(StatId.RANGE, 30.0)],
        5: [(StatId.RANGE, 40.0)],
        6: [(StatId.RANGE, 50.0)],
    },
    WeaponTag.BLADE: {
        2: [(StatId.MELEE_DAMAGE, 1.0)],
        3: [(StatId.MELEE_DAMAGE, 2.0)],
        4: [(StatId.MELEE_DAMAGE, 3.0)],
        5: [(StatId.MELEE_DAMAGE, 4.0)],
        6: [(StatId.MELEE_DAMAGE, 5.0)],
    },
    WeaponTag.PRECISE: {
        2: [(StatId.CRIT_CHANCE, 3.0)],
        3: [(StatId.CRIT_CHANCE, 6.0)],
        4: [(StatId.CRIT_CHANCE, 9.0)],
        5: [(StatId.CRIT_CHANCE, 12.0)],
        6: [(StatId.CRIT_CHANCE, 15.0)],
    },
    WeaponTag.MEDICAL: {
        2: [(StatId.HP_REGEN, 1.0)],
        3: [(StatId.HP_REGEN, 2.0)],
        4: [(StatId.HP_REGEN, 3.0)],
        5: [(StatId.HP_REGEN, 4.0)],
        6: [(StatId.HP_REGEN, 5.0)],
    },
    WeaponTag.TOOL: {
        2: [(StatId.ENGINEERING, 1.0)],
        3: [(StatId.ENGINEERING, 2.0)],
        4: [(StatId.ENGINEERING, 3.0)],
        5: [(StatId.ENGINEERING, 4.0)],
        6: [(StatId.ENGINEERING, 5.0)],
    },
    WeaponTag.ELEMENTAL: {
        2: [(StatId.ELEMENTAL_DAMAGE, 1.0)],
        3: [(StatId.ELEMENTAL_DAMAGE, 2.0)],
        4: [(StatId.ELEMENTAL_DAMAGE, 3.0)],
        5: [(StatId.ELEMENTAL_DAMAGE, 4.0)],
        6: [(StatId.ELEMENTAL_DAMAGE, 5.0)],
    },
    WeaponTag.EXPLOSIVE: {
        2: [(StatId.EXPLOSION_SIZE_PCT, 5.0)],
        3: [(StatId.EXPLOSION_SIZE_PCT, 10.0)],
        4: [(StatId.EXPLOSION_SIZE_PCT, 15.0)],
        5: [(StatId.EXPLOSION_SIZE_PCT, 20.0)],
        6: [(StatId.EXPLOSION_SIZE_PCT, 25.0)],
    },
    WeaponTag.HEAVY: {
        2: [(StatId.DAMAGE_PCT, 5.0)],
        3: [(StatId.DAMAGE_PCT, 10.0)],
        4: [(StatId.DAMAGE_PCT, 15.0)],
        5: [(StatId.DAMAGE_PCT, 20.0)],
        6: [(StatId.DAMAGE_PCT, 25.0)],
    },
    WeaponTag.SUPPORT: {
        2: [(StatId.HARVESTING, 5.0)],
        3: [(StatId.HARVESTING, 10.0)],
        4: [(StatId.HARVESTING, 15.0)],
        5: [(StatId.HARVESTING, 20.0)],
        6: [(StatId.HARVESTING, 25.0)],
    },
    WeaponTag.UNARMED: {
        2: [(StatId.DODGE, 3.0)],
        3: [(StatId.DODGE, 6.0)],
        4: [(StatId.DODGE, 9.0)],
        5: [(StatId.DODGE, 12.0)],
        6: [(StatId.DODGE, 15.0)],
    },
}


def count_weapon_tags(
    weapons: list[WeaponInstance],
    weapon_defs: dict[str, WeaponDef],
) -> dict[WeaponTag, int]:
    counts: Counter[WeaponTag] = Counter()
    for weapon in weapons:
        wdef = weapon_defs.get(weapon.template_id)
        if wdef is None:
            continue
        for tag in set(wdef.tags):
            counts[tag] += 1
    return dict(counts)


def compute_weapon_set_modifiers(
    weapons: list[WeaponInstance],
    weapon_defs: dict[str, WeaponDef],
) -> list[StatModifier]:
    """Compute active StatModifiers granted by holding 2..6 weapons sharing a WeaponTag."""
    counts = count_weapon_tags(weapons, weapon_defs)
    modifiers: list[StatModifier] = []
    for tag, count in counts.items():
        if count < 2:
            continue
        tier_table = WEAPON_SET_BONUSES.get(tag)
        if not tier_table:
            continue
        clamped = min(6, count)
        entries = tier_table.get(clamped)
        if not entries:
            continue
        for stat_id, value in entries:
            modifiers.append(
                StatModifier(
                    stat=stat_id,
                    value=value,
                    source=f"weapon_set:{tag}:{clamped}",
                )
            )
    return modifiers
