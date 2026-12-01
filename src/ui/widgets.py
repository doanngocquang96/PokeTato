from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.simulation.stats import StatId

TIER_ROMAN: dict[int, str] = {1: "I", 2: "II", 3: "III", 4: "IV"}

TIER_COLORS: dict[int, tuple[int, int, int]] = {
    1: (165, 175, 190),  # Common Gray
    2: (90, 165, 255),  # Uncommon Blue
    3: (192, 125, 255),  # Rare Purple
    4: (250, 96, 96),  # Legendary Red
}

TIER_BG_TINTS: dict[int, tuple[int, int, int]] = {
    1: (32, 36, 46),
    2: (26, 38, 58),
    3: (42, 28, 56),
    4: (56, 26, 30),
}

STAT_LABELS: dict[StatId, str] = {
    StatId.MAX_HP: "Max HP",
    StatId.HP_REGEN: "HP Regen",
    StatId.LIFE_STEAL: "Life Steal",
    StatId.DAMAGE_PCT: "% Damage",
    StatId.MELEE_DAMAGE: "Melee Dmg",
    StatId.RANGED_DAMAGE: "Ranged Dmg",
    StatId.ELEMENTAL_DAMAGE: "Elem. Dmg",
    StatId.ATTACK_SPEED: "% Atk Spd",
    StatId.CRIT_CHANCE: "% Crit",
    StatId.ENGINEERING: "Engineering",
    StatId.RANGE: "Range",
    StatId.ARMOR: "Armor",
    StatId.DODGE: "% Dodge",
    StatId.SPEED: "% Speed",
    StatId.LUCK: "Luck",
    StatId.HARVESTING: "Harvesting",
    StatId.PICKUP_RANGE: "Pickup Rng",
    StatId.XP_GAIN_PCT: "% XP Gain",
    StatId.EXPLOSION_DAMAGE_PCT: "% Expl Dmg",
    StatId.EXPLOSION_SIZE_PCT: "% Expl Size",
    StatId.KNOCKBACK: "Knockback",
    StatId.PIERCE: "Pierce",
    StatId.BOUNCE: "Bounce",
    StatId.CONSUMABLE_HEAL: "Fruit Heal",
    StatId.WEAPON_SLOTS: "Wpn Slots",
    StatId.ENEMY_COUNT_PCT: "% Enemies",
    StatId.SHOP_PRICE_PCT: "% Shop Price",
    StatId.CURSE: "Curse",
    StatId.EVOLUTION: "Evolution",
}

HOOK_DESCRIPTIONS: dict[str, str] = {
    "bull_explode_on_damage": "Explodes when taking damage",
    "wrench_spawn_turret": "Spawns an Engineering Turret each wave",
    "engineer_spawn_turrets_close": "Turrets spawn clustered near center",
    "demon_shop_uses_hp": "Can pay Shop costs with Max HP",
    "pacifist_end_wave_bonus": "Gains Materials & XP per surviving enemy",
    "arms_dealer_destroy_weapons": "Weapons destroyed at end of wave",
    "multitasker_penalty": "-5% Damage per weapon equipped",
    "lucky_pickup_damage": "Picking up Materials zaps enemies",
    "stick_bonus_per_stick": "+4 Base Damage per extra Stick equipped",
    "weapon_burn_on_hit": "Inflicts Burning DoT (scales w/ Elemental)",
    "weapon_explosive_hit": "Projectiles explode in an AoE blast",
    "weapon_multi_pellet": "Fires multiple pellets in a spread cone",
    "item_burn_on_hit": "25% chance on hit to inflict Burning",
    "item_explode_on_kill": "35% chance on kill to explode",
    "item_spawn_landmine": "Periodically places Engineering Landmines",
    "item_extra_trees": "Spawns extra Trees every wave",
    "item_piggy_bank": "+20% Materials interest at wave start",
    "item_cyberball": "25% chance on kill to zap an enemy (Luck)",
    "item_lumberjack_shirt": "Trees die in 1 hit",
    "item_pocket_factory": "Killing a Tree spawns a Turret",
    "item_spicy_sauce": "Eating a Fruit triggers a Max-HP explosion",
    "item_adrenaline": "50% chance to heal 5 HP on Dodge",
    "item_silver_bullet": "+25% damage vs Elites and Bosses",
    "item_hunting_trophy": "33% chance on crit kill for +1 Material",
    "item_tentacle": "25% chance on crit kill to heal 1 HP",
}

NEGATIVE_IS_GOOD_STATS: set[StatId] = {StatId.SHOP_PRICE_PCT}


def stat_value_color(stat: StatId, value: float) -> tuple[int, int, int]:
    if abs(value) < 1e-6:
        return (205, 212, 224)
    is_good = (value < 0.0) if stat in NEGATIVE_IS_GOOD_STATS else (value > 0.0)
    return (110, 235, 145) if is_good else (248, 105, 105)


def format_stat_delta(stat: StatId, value: float) -> str:
    label = STAT_LABELS.get(stat, str(stat))
    num = int(round(value)) if abs(value - round(value)) < 1e-4 else round(value, 1)
    sign = "+" if value > 0 else ""
    return f"{sign}{num} {label}"


@dataclass(slots=True)
class UIButton:
    rect: pygame.Rect
    label: str
    action_id: str
    enabled: bool = True
    accent: tuple[int, int, int] = (90, 155, 235)
    bg: tuple[int, int, int] = (34, 40, 54)

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        mouse_pos: tuple[int, int],
    ) -> None:
        hovered = self.enabled and self.rect.collidepoint(mouse_pos)
        bg = (
            (min(255, self.bg[0] + 22), min(255, self.bg[1] + 24), min(255, self.bg[2] + 30))
            if hovered
            else (self.bg if self.enabled else (26, 28, 34))
        )
        border = self.accent if self.enabled else (68, 72, 84)
        txt_color = (248, 250, 255) if self.enabled else (120, 126, 138)

        pygame.draw.rect(surface, bg, self.rect, border_radius=6)
        pygame.draw.rect(surface, border, self.rect, width=2, border_radius=6)
        surf = font.render(self.label, True, txt_color)
        tx = self.rect.x + (self.rect.width - surf.get_width()) // 2
        ty = self.rect.y + (self.rect.height - surf.get_height()) // 2
        surface.blit(surf, (tx, ty))
