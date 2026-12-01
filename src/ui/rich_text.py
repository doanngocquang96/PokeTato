from __future__ import annotations

import re
from dataclasses import dataclass

import pygame

from src.simulation.stats import StatId
from src.ui.widgets import NEGATIVE_IS_GOOD_STATS, STAT_LABELS

TAG_COLORS: dict[str, tuple[int, int, int]] = {
    "green": (110, 235, 145),
    "red": (248, 105, 105),
    "gold": (250, 212, 100),
    "blue": (115, 190, 255),
    "purple": (200, 130, 255),
    "gray": (170, 180, 200),
    "white": (240, 244, 250),
}

_TOKEN_RE = re.compile(
    r"\[icon:([a-z0-9_]+)\]|\[(green|red|gold|blue|purple|gray|white)\](.*?)\[/\2\]"
)


@dataclass(frozen=True, slots=True)
class RichSpan:
    text: str = ""
    color: tuple[int, int, int] = (232, 236, 244)
    icon_id: str | None = None


def parse_rich_text(
    markup: str, *, default_color: tuple[int, int, int] = (232, 236, 244)
) -> list[RichSpan]:
    """Parse lightweight rich-text markup (`[green]+5[/green] [icon:max_hp] Max HP`) into spans."""
    spans: list[RichSpan] = []
    pos = 0
    for match in _TOKEN_RE.finditer(markup):
        if match.start() > pos:
            spans.append(RichSpan(text=markup[pos : match.start()], color=default_color))
        icon_name = match.group(1)
        color_tag = match.group(2)
        inner_text = match.group(3)
        if icon_name is not None:
            spans.append(RichSpan(icon_id=icon_name))
        elif color_tag is not None and inner_text is not None:
            spans.append(RichSpan(text=inner_text, color=TAG_COLORS[color_tag]))
        pos = match.end()
    if pos < len(markup):
        spans.append(RichSpan(text=markup[pos:], color=default_color))
    return spans


def format_rich_stat_delta(stat: StatId, value: float) -> str:
    """Format a stat modifier as rich-text markup with inline icon & green/red coloring."""
    label = STAT_LABELS.get(stat, str(stat))
    num = int(round(value)) if abs(value - round(value)) < 1e-4 else round(value, 1)
    sign = "+" if value > 0 else ""
    if abs(value) < 1e-6:
        color_tag = "gray"
    else:
        is_good = (value < 0.0) if stat in NEGATIVE_IS_GOOD_STATS else (value > 0.0)
        color_tag = "green" if is_good else "red"
    return f"[{color_tag}]{sign}{num}[/{color_tag}] [icon:{stat.value}] {label}"


class StatIconBank:
    """Procedural 14x14 crisp vector icons for all Brotato stats (cached pygame.Surfaces)."""

    def __init__(self, size: int = 14) -> None:
        self._size = size
        self._cache: dict[str, pygame.Surface] = {}

    def get(self, icon_id: str) -> pygame.Surface:
        surf = self._cache.get(icon_id)
        if surf is not None:
            return surf
        surf = self._build_icon(icon_id)
        self._cache[icon_id] = surf
        return surf

    def _build_icon(self, icon_id: str) -> pygame.Surface:
        s = self._size
        surf = pygame.Surface((s, s), pygame.SRCALPHA)
        mid = s // 2

        if icon_id == StatId.MAX_HP.value:
            # Red heart
            pygame.draw.circle(surf, (235, 65, 78), (mid - 3, 5), 3)
            pygame.draw.circle(surf, (235, 65, 78), (mid + 3, 5), 3)
            pygame.draw.polygon(surf, (235, 65, 78), [(1, 6), (s - 1, 6), (mid, s - 1)])
        elif icon_id == StatId.HP_REGEN.value:
            # Green medical cross
            pygame.draw.rect(surf, (95, 230, 130), pygame.Rect(mid - 2, 2, 4, s - 4))
            pygame.draw.rect(surf, (95, 230, 130), pygame.Rect(2, mid - 2, s - 4, 4))
        elif icon_id == StatId.LIFE_STEAL.value:
            # Crimson fang/drop
            pygame.draw.polygon(
                surf, (220, 48, 95), [(mid, 1), (s - 2, mid + 2), (mid, s - 1), (2, mid + 2)]
            )
        elif icon_id in (StatId.DAMAGE_PCT.value, StatId.MELEE_DAMAGE.value):
            # Orange/steel sword slash
            pygame.draw.line(surf, (245, 165, 75), (2, s - 2), (s - 2, 2), 3)
            pygame.draw.line(surf, (235, 240, 248), (4, s - 4), (s - 2, 2), 1)
        elif icon_id in (StatId.RANGED_DAMAGE.value, StatId.RANGE.value):
            # Cyan crosshair
            pygame.draw.circle(surf, (110, 205, 255), (mid, mid), 5, width=2)
            pygame.draw.circle(surf, (255, 255, 255), (mid, mid), 1)
        elif icon_id == StatId.ELEMENTAL_DAMAGE.value:
            # Orange flame
            pygame.draw.polygon(
                surf, (255, 135, 45), [(mid, 1), (s - 2, s - 4), (mid, s - 1), (2, s - 4)]
            )
            pygame.draw.circle(surf, (255, 225, 95), (mid, s - 5), 2)
        elif icon_id == StatId.ATTACK_SPEED.value:
            # Yellow lightning bolt
            pygame.draw.polygon(
                surf,
                (255, 225, 80),
                [
                    (mid + 2, 1),
                    (3, mid + 1),
                    (mid, mid + 1),
                    (mid - 2, s - 1),
                    (s - 3, mid - 1),
                    (mid, mid - 1),
                ],
            )
        elif icon_id == StatId.CRIT_CHANCE.value:
            # Gold crit diamond star
            pygame.draw.polygon(
                surf, (255, 210, 65), [(mid, 1), (s - 1, mid), (mid, s - 1), (1, mid)]
            )
        elif icon_id == StatId.ENGINEERING.value:
            # Blue gear/wrench ring
            pygame.draw.circle(surf, (115, 195, 240), (mid, mid), 5, width=2)
            pygame.draw.circle(surf, (220, 235, 250), (mid, mid), 2)
        elif icon_id == StatId.ARMOR.value:
            # Silver shield
            pygame.draw.polygon(
                surf,
                (175, 192, 215),
                [(2, 2), (s - 2, 2), (s - 2, mid + 1), (mid, s - 1), (2, mid + 1)],
            )
        elif icon_id in (StatId.DODGE.value, StatId.SPEED.value):
            # Sky-blue wing / chevron
            pygame.draw.polygon(
                surf, (130, 230, 255), [(2, mid), (s - 2, 2), (mid + 1, mid), (s - 2, s - 2)]
            )
        elif icon_id == StatId.LUCK.value:
            # Four-leaf clover
            for ox, oy in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
                pygame.draw.circle(surf, (95, 235, 130), (mid + ox, mid + oy), 2)
        elif icon_id in (StatId.HARVESTING.value, StatId.SHOP_PRICE_PCT.value):
            # Green/gold coin gem
            pygame.draw.circle(surf, (245, 205, 85), (mid, mid), 5)
            pygame.draw.circle(surf, (90, 65, 20), (mid, mid), 5, width=1)
        elif icon_id in (StatId.EXPLOSION_SIZE_PCT.value, StatId.EXPLOSION_DAMAGE_PCT.value):
            # Bomb blast
            pygame.draw.circle(surf, (255, 115, 55), (mid, mid), 5)
            pygame.draw.circle(surf, (255, 230, 120), (mid, mid), 2)
        elif icon_id == StatId.CURSE.value:
            # Purple curse eye
            pygame.draw.ellipse(surf, (190, 95, 255), pygame.Rect(1, 3, s - 2, s - 6))
            pygame.draw.circle(surf, (35, 15, 55), (mid, mid), 2)
        else:
            # Generic clean badge dot
            pygame.draw.circle(surf, (165, 185, 215), (mid, mid), 4)
        return surf


class RichTextRenderer:
    """Renders parsed rich-text markup lines with inline colored text & stat icons."""

    def __init__(self, font: pygame.font.Font, icon_bank: StatIconBank | None = None) -> None:
        self._font = font
        self._icons = icon_bank or StatIconBank(size=max(12, font.get_height() - 2))

    def measure(self, markup: str) -> tuple[int, int]:
        spans = parse_rich_text(markup)
        total_w = 0
        max_h = self._font.get_height()
        for span in spans:
            if span.icon_id is not None:
                icon = self._icons.get(span.icon_id)
                total_w += icon.get_width() + 2
                max_h = max(max_h, icon.get_height())
            elif span.text:
                tw, th = self._font.size(span.text)
                total_w += tw
                max_h = max(max_h, th)
        return (total_w, max_h)

    def draw(
        self,
        surface: pygame.Surface,
        markup: str,
        x: int,
        y: int,
        *,
        default_color: tuple[int, int, int] = (232, 236, 244),
    ) -> int:
        """Draw rich-text markup at (x, y) and return line height."""
        spans = parse_rich_text(markup, default_color=default_color)
        cursor_x = x
        line_h = self._font.get_height()
        for span in spans:
            if span.icon_id is not None:
                icon = self._icons.get(span.icon_id)
                iy = y + max(0, (line_h - icon.get_height()) // 2)
                surface.blit(icon, (cursor_x, iy))
                cursor_x += icon.get_width() + 2
            elif span.text:
                txt_surf = self._font.render(span.text, True, span.color)
                surface.blit(txt_surf, (cursor_x, y))
                cursor_x += txt_surf.get_width()
        return line_h
