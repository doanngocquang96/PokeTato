"""Brotato-accurate stat aggregation, 12 Move Set Bonuses, and combat formulas."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from src.config import MOVE_SET_BONUSES


STAT_KEYS = (
    "max_hp",
    "hp_regen",
    "life_steal",
    "damage_pct",
    "melee_damage",
    "ranged_damage",
    "elemental_damage",
    "attack_speed",
    "crit_chance",
    "engineering",
    "range",
    "armor",
    "dodge",
    "speed",
    "luck",
    "harvesting",
    "xp_gain",
    "pickup_range",
    "curse",
    "evolution_align",
    "explosion_pct",
)


@dataclass
class StatBlock:
    max_hp: int = 24
    hp_regen: int = 0
    life_steal: int = 0
    damage_pct: int = 0
    melee_damage: int = 0
    ranged_damage: int = 0
    elemental_damage: int = 0
    attack_speed: int = 0
    crit_chance: int = 0
    engineering: int = 0
    range: int = 0
    armor: int = 0
    dodge: int = 0
    speed: int = 0
    luck: int = 0
    harvesting: int = 0
    xp_gain: int = 0
    pickup_range: int = 44
    curse: int = 0
    evolution_align: int = 0
    explosion_pct: int = 0

    def add_dict(self, mods: dict[str, int], mult: float = 1.0) -> None:
        for k, v in mods.items():
            if hasattr(self, k):
                setattr(self, k, int(getattr(self, k) + round(v * mult)))

    def armor_multiplier(self) -> float:
        """Brotato armor formula: armor / (15 + |armor|)."""
        a = self.armor
        if a >= 0:
            return 1.0 - (a / (15.0 + a))
        return 1.0 + (abs(a) / (15.0 + abs(a)))

    def dodge_chance(self, hooks: set[str]) -> float:
        cap = 75 if "ghost_dodge_cap" in hooks else 60
        return max(0.0, min(cap, self.dodge)) / 100.0

    def move_speed_px(self) -> float:
        # Base speed ~76 virtual px/s on 480x270 (snappy Brotato feel)
        pct = max(-40, min(120, self.speed))
        return 78.0 * (1.0 + pct / 100.0)

    def cooldown_scale(self) -> float:
        if self.attack_speed >= 0:
            return 1.0 / (1.0 + self.attack_speed / 100.0)
        return 1.0 + abs(self.attack_speed) / 100.0


def compute_move_set_counts(moves: list) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for mv in moves:
        for tag in mv.data.get("tags", []):
            counts[tag] += 1
    return dict(counts)


def compute_final_stats(
    stage_data: dict,
    level: int,
    upgrade_mods: dict[str, int],
    items: list[dict],
    moves: list,
    hooks: set[str],
    is_final_stage: bool,
) -> tuple[StatBlock, dict[str, int]]:
    sb = StatBlock()
    sb.max_hp += max(0, level - 1)  # +1 Max HP per level (Brotato core rule)

    # Current Pokémon evolution stage modifiers
    sb.add_dict(stage_data.get("stats", {}))
    # Accumulated Level-Up stat upgrades
    sb.add_dict(upgrade_mods)

    # Items
    for it in items:
        mult = 2.0 if (it.get("special") == "eviolite" and not is_final_stage) else 1.0
        sb.add_dict(it.get("stats", {}), mult=mult)

    # 12 Move Set Bonuses (active when holding >= 2 moves of the same tag)
    set_counts = compute_move_set_counts(moves)
    for tag, cnt in set_counts.items():
        if cnt >= 2 and tag in MOVE_SET_BONUSES:
            steps = min(cnt, 6) - 1
            sb.add_dict(MOVE_SET_BONUSES[tag]["per_step"], mult=steps)

    # Dynamic Pokémon passive hooks
    if "speed_to_dmg" in hooks and sb.speed > 0:
        sb.damage_pct += sb.speed // 2
    if "cyborg_link" in hooks and sb.armor > 0:
        sb.engineering += sb.armor // 2

    sb.max_hp = max(8, sb.max_hp)
    return sb, set_counts
