from __future__ import annotations

import pytest

from src.simulation.instances import ItemInstance, MechaChipInstance, WeaponInstance
from src.simulation.player import Player
from src.simulation.stats import ModifierOp, StatId, StatModifier, recompute_stats


def test_dodge_cap_and_armor_formula() -> None:
    stats = recompute_stats(
        [
            StatModifier(StatId.DODGE, 85.0),
            StatModifier(StatId.ARMOR, 15.0),
        ]
    )
    assert stats.get(StatId.DODGE) == 60.0
    assert stats.effective_dodge_chance() == pytest.approx(0.6)
    # 15 armor -> 1 / (1 + 15/15) = 0.5 damage taken
    assert stats.armor_damage_multiplier() == pytest.approx(0.5)

    neg_armor = recompute_stats([StatModifier(StatId.ARMOR, -15.0)])
    # -15 armor -> 1 + 15 / (15 + 15) = 1.5 damage taken
    assert neg_armor.armor_damage_multiplier() == pytest.approx(1.5)


def test_weapon_slot_overrides_for_special_characters() -> None:
    one_armed = recompute_stats(
        [
            StatModifier(StatId.WEAPON_SLOTS, 1.0, op=ModifierOp.OVERRIDE),
            StatModifier(StatId.ATTACK_SPEED, 200.0),
        ]
    )
    assert one_armed.weapon_slots() == 1
    assert one_armed.get(StatId.ATTACK_SPEED) == 200.0

    bull = recompute_stats([StatModifier(StatId.WEAPON_SLOTS, 0.0, op=ModifierOp.OVERRIDE)])
    assert bull.weapon_slots() == 0


def test_item_instance_curse_and_mutation_negative_strip() -> None:
    tpl_mods = [
        StatModifier(StatId.CONSUMABLE_HEAL, 2.0),
        StatModifier(StatId.DODGE, -4.0),
    ]
    normal = ItemInstance(instance_id="i1", template_id="weird_food")
    cursed_mutated = ItemInstance(
        instance_id="i2",
        template_id="weird_food",
        is_cursed=True,
        curse_multiplier=1.5,
        is_mutated=True,
        strip_negative_stats=True,
        effect_stacks=2,
    )

    normal_stats = recompute_stats(normal.active_modifiers(tpl_mods))
    assert normal_stats.get(StatId.CONSUMABLE_HEAL) == 2.0
    assert normal_stats.get(StatId.DODGE) == -4.0

    mutated_stats = recompute_stats(cursed_mutated.active_modifiers(tpl_mods))
    # 2.0 * 1.5 * 2 stacks = 6.0; negative Dodge stripped by Mutation!
    assert mutated_stats.get(StatId.CONSUMABLE_HEAL) == pytest.approx(6.0)
    assert mutated_stats.get(StatId.DODGE) == 0.0


def test_weapon_instance_mecha_chip_and_player_dirty_recompute() -> None:
    player = Player(player_id=0, character_id="engineer")
    wrench = WeaponInstance(
        instance_id="w1",
        template_id="wrench",
        is_cursed=True,
        curse_multiplier=2.0,
        mecha_chips=[
            MechaChipInstance(
                chip_id="chip_atk_spd",
                modifiers=[StatModifier(StatId.ATTACK_SPEED, 25.0, source="chip:1")],
            )
        ],
    )
    player.weapons.append(wrench)
    player.mark_stats_dirty()

    lookup = {"wrench": [StatModifier(StatId.ENGINEERING, 2.0)]}
    computed = player.stats(weapon_modifier_lookup=lookup)
    assert computed.get(StatId.ENGINEERING) == pytest.approx(4.0)  # 2 * 2.0 curse
    assert computed.get(StatId.ATTACK_SPEED) == pytest.approx(25.0)
