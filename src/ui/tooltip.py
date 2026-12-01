from __future__ import annotations

import pygame

from src.simulation.instances import ItemInstance, WeaponInstance
from src.systems.data_loader import ItemDef, WeaponDef
from src.ui.rich_text import RichTextRenderer, StatIconBank, format_rich_stat_delta
from src.ui.widgets import (
    HOOK_DESCRIPTIONS,
    STAT_LABELS,
    TIER_COLORS,
    TIER_ROMAN,
)


class TooltipRenderer:
    """Rich-Text hover tooltip with inline stat icons and live weapon/item Stats Tracker."""

    def __init__(self) -> None:
        self._font_title = pygame.font.SysFont("consolas", 16, bold=True)
        self._font_body = pygame.font.SysFont("consolas", 13)
        self._icons = StatIconBank(size=13)
        self._rich_body = RichTextRenderer(self._font_body, self._icons)

    def draw_weapon_tooltip(
        self,
        surface: pygame.Surface,
        wdef: WeaponDef,
        tier: int,
        anchor: tuple[int, int],
        *,
        instance: WeaponInstance | None = None,
    ) -> None:
        tier_stats = wdef.tiers[0]
        for t in wdef.tiers:
            if t.tier == tier:
                tier_stats = t
                break

        title = f"{wdef.name} ({TIER_ROMAN.get(tier, str(tier))})"
        border = TIER_COLORS.get(tier, (180, 185, 200))
        lines: list[str] = [
            f"[gray]Type:[/gray] [white]{wdef.attack_kind.upper()}[/white] | "
            f"[blue]{', '.join(wdef.tags)}[/blue]",
            f"[icon:damage_pct] Base Damage: [gold]{tier_stats.base_damage:g}[/gold]",
            f"[icon:attack_speed] Cooldown: [white]{tier_stats.cooldown:.2f}s[/white] | "
            f"[icon:range] Range: [white]{int(tier_stats.range)}[/white]",
            f"[icon:crit_chance] Crit: [gold]x{tier_stats.crit_multiplier:g}[/gold] "
            f"([green]+{tier_stats.crit_chance_bonus:g}%[/green])",
        ]
        if wdef.scaling:
            sc_parts = [
                f"[blue]{int(round(coeff * 100))}%[/blue] [icon:{st.value}] "
                f"{STAT_LABELS.get(st, str(st))}"
                for st, coeff in wdef.scaling.items()
            ]
            lines.append("Scaling: " + ", ".join(sc_parts))

        for mod in wdef.passive_modifiers:
            lines.append(format_rich_stat_delta(mod.stat, mod.value))

        for href in wdef.hooks:
            desc = HOOK_DESCRIPTIONS.get(href.hook_id, href.hook_id)
            lines.append(f"[gold]* {desc}[/gold]")

        if instance is not None:
            dmg_i = int(round(instance.total_damage_dealt))
            lines.append(
                f"[green]Tracker:[/green] Dmg [gold]{dmg_i}[/gold] | "
                f"Kills [green]{instance.total_kills}[/green]"
            )

        self._draw_box(surface, title, lines, border, anchor)

    def draw_item_tooltip(
        self,
        surface: pygame.Surface,
        idef: ItemDef,
        anchor: tuple[int, int],
        *,
        instances: list[ItemInstance] | None = None,
    ) -> None:
        title = f"{idef.name} ({TIER_ROMAN.get(idef.tier, str(idef.tier))})"
        border = TIER_COLORS.get(idef.tier, (180, 185, 200))
        lines: list[str] = [
            f"[gray]Item | Tags: {', '.join(idef.tags) if idef.tags else 'general'}[/gray]"
        ]
        for mod in idef.modifiers:
            lines.append(format_rich_stat_delta(mod.stat, mod.value))
        for href in idef.hooks:
            desc = HOOK_DESCRIPTIONS.get(href.hook_id, href.hook_id)
            lines.append(f"[gold]* {desc}[/gold]")
        if idef.max_stacks is not None:
            lines.append(f"[gray]Max Stacks: {idef.max_stacks}[/gray]")

        if instances:
            dmg = sum(it.tracked_damage for it in instances)
            heal = sum(it.tracked_healing for it in instances)
            mat = sum(it.tracked_materials for it in instances)
            trigs = sum(it.tracked_triggers for it in instances)
            parts: list[str] = []
            if dmg > 0.0:
                parts.append(f"Dmg [gold]{int(round(dmg))}[/gold]")
            if heal > 0.0:
                parts.append(f"Heal [green]+{int(round(heal))}[/green]")
            if mat > 0:
                parts.append(f"Mat [green]+{mat}[/green]")
            if trigs > 0:
                parts.append(f"Procs [blue]{trigs}[/blue]")
            if parts:
                lines.append("[green]Tracker:[/green] " + " | ".join(parts))

        self._draw_box(surface, title, lines, border, anchor)

    def _draw_box(
        self,
        surface: pygame.Surface,
        title: str,
        markup_lines: list[str],
        border_color: tuple[int, int, int],
        anchor: tuple[int, int],
    ) -> None:
        title_surf = self._font_title.render(title, True, border_color)
        pad = 10
        line_dims = [self._rich_body.measure(line) for line in markup_lines]
        max_w = max([title_surf.get_width(), *(dw for dw, _ in line_dims)], default=180)
        total_h = title_surf.get_height() + 6 + sum(dh + 4 for _, dh in line_dims)

        w = max_w + pad * 2
        h = total_h + pad * 2
        x = min(surface.get_width() - w - 12, max(12, anchor[0] + 16))
        y = min(surface.get_height() - h - 12, max(12, anchor[1] + 16))

        box = pygame.Rect(x, y, w, h)
        pygame.draw.rect(surface, (14, 18, 26), box, border_radius=7)
        pygame.draw.rect(surface, border_color, box, width=2, border_radius=7)

        cy = y + pad
        surface.blit(title_surf, (x + pad, cy))
        cy += title_surf.get_height() + 6
        for line in markup_lines:
            lh = self._rich_body.draw(surface, line, x + pad, cy)
            cy += lh + 4
