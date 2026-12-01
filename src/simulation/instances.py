from __future__ import annotations

from dataclasses import dataclass, field

from src.simulation.stats import ModifierOp, StatModifier


@dataclass(slots=True)
class MechaChipInstance:
    """Upgrade chip attached to a single WeaponInstance (Primal Dread Mecha branch)."""

    chip_id: str
    modifiers: list[StatModifier] = field(default_factory=list)


@dataclass(slots=True)
class WeaponInstance:
    """Mutable per-run weapon instance backed by an immutable WeaponDef template.

    Separating Template (JSON) from Instance lets Curse multipliers, Tier upgrades,
    Mecha chips, and per-weapon damage tracking attach cleanly without mutating JSON data.
    """

    instance_id: str
    template_id: str
    tier: int = 1  # 1..4 (I..IV)
    is_cursed: bool = False
    curse_multiplier: float = 1.0  # >1.0 when cursed
    mecha_chips: list[MechaChipInstance] = field(default_factory=list)
    cooldown_remaining: float = 0.0
    total_damage_dealt: float = 0.0
    total_kills: int = 0
    # Visual / combat runtime state (rendering reads these without mutating sim)
    aim_angle: float = 0.0
    recoil_offset: float = 0.0
    thrust_offset: float = 0.0

    def active_modifiers(self, template_modifiers: list[StatModifier]) -> list[StatModifier]:
        mods: list[StatModifier] = []
        for mod in template_modifiers:
            value = mod.value * self.curse_multiplier if self.is_cursed else mod.value
            mods.append(
                StatModifier(
                    stat=mod.stat,
                    value=value,
                    op=mod.op,
                    source=f"weapon:{self.instance_id}",
                    is_cursed=self.is_cursed,
                )
            )
        for chip in self.mecha_chips:
            mods.extend(chip.modifiers)
        return mods


@dataclass(slots=True)
class ItemInstance:
    """Mutable per-run item instance backed by an immutable ItemDef template.

    Supports Abyssal Terrors Curse scaling and Primal Dread Mutation flags
    (stripping negative stat lines or duplicating item effects).
    """

    instance_id: str
    template_id: str
    is_cursed: bool = False
    curse_multiplier: float = 1.0
    is_mutated: bool = False
    strip_negative_stats: bool = False
    effect_stacks: int = 1
    # Live run Stats Tracker metrics (New Dawn QoL)
    tracked_damage: float = 0.0
    tracked_healing: float = 0.0
    tracked_materials: int = 0
    tracked_triggers: int = 0

    def active_modifiers(self, template_modifiers: list[StatModifier]) -> list[StatModifier]:
        mods: list[StatModifier] = []
        for _ in range(self.effect_stacks):
            for mod in template_modifiers:
                if self.strip_negative_stats and mod.value < 0.0 and mod.op == ModifierOp.ADD:
                    continue
                # Curse boosts positive stats more than negatives (placeholder scaling rule).
                scaled = (
                    mod.value * self.curse_multiplier
                    if (self.is_cursed and mod.value > 0.0)
                    else mod.value
                )
                mods.append(
                    StatModifier(
                        stat=mod.stat,
                        value=scaled,
                        op=mod.op,
                        source=f"item:{self.instance_id}",
                        is_cursed=self.is_cursed,
                        strip_if_negative=self.strip_negative_stats,
                    )
                )
        return mods
