from __future__ import annotations

import pygame

from src.simulation.player import Player
from src.simulation.stats import StatId
from src.simulation.world import World
from src.systems.weapon_sets import count_weapon_tags
from src.ui.widgets import STAT_LABELS, stat_value_color

PRIMARY_STATS_ORDER: tuple[StatId, ...] = (
    StatId.MAX_HP,
    StatId.HP_REGEN,
    StatId.LIFE_STEAL,
    StatId.DAMAGE_PCT,
    StatId.MELEE_DAMAGE,
    StatId.RANGED_DAMAGE,
    StatId.ELEMENTAL_DAMAGE,
    StatId.ATTACK_SPEED,
    StatId.CRIT_CHANCE,
    StatId.ENGINEERING,
    StatId.RANGE,
    StatId.ARMOR,
    StatId.DODGE,
    StatId.SPEED,
    StatId.LUCK,
    StatId.HARVESTING,
)

SECONDARY_STATS_ORDER: tuple[StatId, ...] = (
    StatId.PIERCE,
    StatId.BOUNCE,
    StatId.EXPLOSION_SIZE_PCT,
    StatId.CONSUMABLE_HEAL,
    StatId.SHOP_PRICE_PCT,
)


class StatsPanel:
    """Right-hand 16+ Stats + active Weapon Set Bonus sidebar."""

    def __init__(self) -> None:
        self._font_title = pygame.font.SysFont("consolas", 17, bold=True)
        self._font_row = pygame.font.SysFont("consolas", 14)

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        world: World,
        player: Player,
    ) -> None:
        pygame.draw.rect(surface, (20, 24, 34), rect, border_radius=8)
        pygame.draw.rect(surface, (82, 92, 118), rect, width=2, border_radius=8)

        x = rect.x + 12
        y = rect.y + 10
        right_x = rect.right - 12

        title = self._font_title.render(
            f"STATS  ({player.character_id.upper()})", True, (245, 212, 130)
        )
        surface.blit(title, (x, y))
        y += 26

        p_stats = world.player_stats(player)
        for stat in PRIMARY_STATS_ORDER:
            val = p_stats.get(stat)
            label_surf = self._font_row.render(STAT_LABELS[stat], True, (205, 212, 224))
            val_int = int(round(val))
            color = stat_value_color(stat, val) if stat != StatId.MAX_HP else (235, 240, 250)
            val_surf = self._font_row.render(f"{val_int}", True, color)
            surface.blit(label_surf, (x, y))
            surface.blit(val_surf, (right_x - val_surf.get_width(), y))
            y += 19

        y += 6
        pygame.draw.line(surface, (60, 68, 86), (x, y), (right_x, y), 1)
        y += 8

        for stat in SECONDARY_STATS_ORDER:
            val = p_stats.get(stat)
            if abs(val) < 1e-4:
                continue
            label_surf = self._font_row.render(STAT_LABELS[stat], True, (175, 185, 205))
            val_surf = self._font_row.render(
                f"{int(round(val)):+d}", True, stat_value_color(stat, val)
            )
            surface.blit(label_surf, (x, y))
            surface.blit(val_surf, (right_x - val_surf.get_width(), y))
            y += 18

        # Active Weapon Set Bonuses
        if world.db is not None and player.weapons and y < rect.bottom - 44:
            counts = count_weapon_tags(player.weapons, world.db.weapons)
            active_sets = [(tag, cnt) for tag, cnt in counts.items() if cnt >= 2]
            if active_sets:
                y += 6
                hdr = self._font_title.render("WEAPON SETS", True, (130, 215, 255))
                surface.blit(hdr, (x, y))
                y += 22
                for tag, cnt in active_sets:
                    if y > rect.bottom - 20:
                        break
                    line = self._font_row.render(f"{tag.upper()} ({cnt})", True, (125, 235, 165))
                    surface.blit(line, (x, y))
                    y += 18
