from __future__ import annotations

from dataclasses import dataclass, field

from src.simulation.instances import ItemInstance, WeaponInstance
from src.simulation.stats import (
    ComputedStats,
    StatCaps,
    StatId,
    StatModifier,
    recompute_stats,
)


@dataclass(slots=True)
class Player:
    """Single player entity inside the multi-player-ready World."""

    player_id: int
    character_id: str
    x: float = 0.0
    y: float = 0.0
    radius: float = 18.0
    hp: float = 10.0
    xp: float = 0.0
    level: int = 1
    materials: int = 0
    pending_level_ups: int = 0
    pending_crates: int = 0
    alive: bool = True
    invuln_timer: float = 0.0
    hit_flash_timer: float = 0.0
    hp_regen_timer: float = 0.0
    life_steal_cooldown: float = 0.0
    facing_x: float = 1.0
    godmode: bool = False

    # Declarative flags toggled by character/item hooks (reset on hook rebuild)
    turrets_spawn_close: bool = False
    uses_hp_as_currency: bool = False
    materials_per_hp: int = 13
    landmine_count: int = 0
    landmine_interval: float = 0.0
    landmine_timer: float = 0.0
    extra_trees_per_wave: int = 0
    pacifist_materials_per_enemy: float = 0.0
    destroy_weapons_on_wave_end: bool = False
    damage_pct_per_weapon: float = 0.0
    one_shot_trees: bool = False
    spawn_turret_on_tree_kill: bool = False
    spicy_sauce_radius: float = 0.0
    spicy_sauce_hp_scale: float = 0.0
    boss_damage_bonus_pct: float = 0.0

    caps: StatCaps = field(default_factory=StatCaps)
    permanent_modifiers: list[StatModifier] = field(default_factory=list)
    weapons: list[WeaponInstance] = field(default_factory=list)
    items: list[ItemInstance] = field(default_factory=list)

    _stats_dirty: bool = True
    _cached_stats: ComputedStats | None = None

    def mark_stats_dirty(self) -> None:
        self._stats_dirty = True

    def reset_hook_flags(self) -> None:
        self.turrets_spawn_close = False
        self.uses_hp_as_currency = False
        self.materials_per_hp = 13
        self.landmine_count = 0
        self.landmine_interval = 0.0
        self.extra_trees_per_wave = 0
        self.pacifist_materials_per_enemy = 0.0
        self.destroy_weapons_on_wave_end = False
        self.damage_pct_per_weapon = 0.0
        self.one_shot_trees = False
        self.spawn_turret_on_tree_kill = False
        self.spicy_sauce_radius = 0.0
        self.spicy_sauce_hp_scale = 0.0
        self.boss_damage_bonus_pct = 0.0

    def add_modifier(self, modifier: StatModifier) -> None:
        self.permanent_modifiers.append(modifier)
        self._stats_dirty = True

    def xp_to_next_level(self) -> float:
        """Authentic Brotato XP curve: (level + 3)^2."""
        return float((self.level + 3) ** 2)

    def grant_xp(self, amount: float) -> int:
        """Add XP and return number of levels gained."""
        if amount <= 0.0:
            return 0
        self.xp += amount
        gained = 0
        while self.xp >= self.xp_to_next_level():
            self.xp -= self.xp_to_next_level()
            self.level += 1
            self.pending_level_ups += 1
            gained += 1
        return gained

    def item_count(self, template_id: str) -> int:
        return sum(1 for it in self.items if it.template_id == template_id)

    def stats(
        self,
        *,
        item_modifier_lookup: dict[str, list[StatModifier]] | None = None,
        weapon_modifier_lookup: dict[str, list[StatModifier]] | None = None,
        extra_modifiers: list[StatModifier] | None = None,
    ) -> ComputedStats:
        if not self._stats_dirty and self._cached_stats is not None:
            return self._cached_stats

        all_mods: list[StatModifier] = list(self.permanent_modifiers)
        if item_modifier_lookup:
            for item in self.items:
                tpl_mods = item_modifier_lookup.get(item.template_id, [])
                all_mods.extend(item.active_modifiers(tpl_mods))
        if weapon_modifier_lookup:
            for weapon in self.weapons:
                tpl_mods = weapon_modifier_lookup.get(weapon.template_id, [])
                all_mods.extend(weapon.active_modifiers(tpl_mods))
        if extra_modifiers:
            all_mods.extend(extra_modifiers)

        computed = recompute_stats(all_mods, caps=self.caps)
        self._cached_stats = computed
        self._stats_dirty = False
        max_hp = computed.get(StatId.MAX_HP)
        if self.hp > max_hp:
            self.hp = max_hp
        return computed
