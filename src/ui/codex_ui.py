from __future__ import annotations

from enum import StrEnum

import pygame

from src.persistence.progression import ProfileSaveData
from src.systems.data_loader import GameDatabase
from src.ui.rich_text import RichTextRenderer, StatIconBank, format_rich_stat_delta
from src.ui.widgets import (
    HOOK_DESCRIPTIONS,
    STAT_LABELS,
    TIER_BG_TINTS,
    TIER_COLORS,
    TIER_ROMAN,
    UIButton,
)


class CodexCategory(StrEnum):
    CHARACTERS = "characters"
    WEAPONS = "weapons"
    ITEMS = "items"
    ENEMIES = "enemies"


class CodexFilter(StrEnum):
    ALL = "all"
    UNLOCKED = "unlocked"
    LOCKED = "locked"


class CodexScreen:
    """New Dawn Encyclopedia: Characters, Weapons, Items, Enemies with filters & map history."""

    def __init__(self) -> None:
        self.open: bool = False
        self.category: CodexCategory = CodexCategory.CHARACTERS
        self.filter_mode: CodexFilter = CodexFilter.ALL
        self.selected_index: int = 0
        self.scroll_offset: int = 0

        self._font_title = pygame.font.SysFont("consolas", 26, bold=True)
        self._font_hdr = pygame.font.SysFont("consolas", 18, bold=True)
        self._font_body = pygame.font.SysFont("consolas", 14)
        self._font_sm = pygame.font.SysFont("consolas", 13, bold=True)
        self._icons = StatIconBank(size=14)
        self._rich = RichTextRenderer(self._font_body, self._icons)

        self._buttons: list[UIButton] = []
        self._row_rects: list[tuple[pygame.Rect, int]] = []

    def toggle(self) -> None:
        self.open = not self.open
        if self.open:
            self.selected_index = 0
            self.scroll_offset = 0

    def _entry_ids(self, db: GameDatabase, profile: ProfileSaveData) -> list[str]:
        if self.category == CodexCategory.CHARACTERS:
            ids = list(db.characters.keys())
            if self.filter_mode == CodexFilter.UNLOCKED:
                ids = [i for i in ids if profile.is_character_unlocked(i)]
            elif self.filter_mode == CodexFilter.LOCKED:
                ids = [i for i in ids if not profile.is_character_unlocked(i)]
            return ids

        if self.category == CodexCategory.WEAPONS:
            ids = list(db.weapons.keys())
            if self.filter_mode == CodexFilter.UNLOCKED:
                ids = [i for i in ids if i in profile.discovered_weapons]
            elif self.filter_mode == CodexFilter.LOCKED:
                ids = [i for i in ids if i not in profile.discovered_weapons]
            return ids

        if self.category == CodexCategory.ITEMS:
            ids = list(db.items.keys())
            if self.filter_mode == CodexFilter.UNLOCKED:
                ids = [i for i in ids if i in profile.unlocked_items]
            elif self.filter_mode == CodexFilter.LOCKED:
                ids = [i for i in ids if i not in profile.unlocked_items]
            return ids

        ids = list(db.enemies.keys())
        if self.filter_mode == CodexFilter.UNLOCKED:
            ids = [i for i in ids if profile.enemy_kill_counts.get(i, 0) > 0]
        elif self.filter_mode == CodexFilter.LOCKED:
            ids = [i for i in ids if profile.enemy_kill_counts.get(i, 0) == 0]
        return ids

    def handle_key(self, key: int, db: GameDatabase, profile: ProfileSaveData) -> None:
        if key in (pygame.K_ESCAPE, pygame.K_c):
            self.open = False
            return
        cats = list(CodexCategory)
        if key == pygame.K_TAB:
            idx = (cats.index(self.category) + 1) % len(cats)
            self._switch_category(cats[idx])
            return
        if key == pygame.K_1:
            self._switch_category(CodexCategory.CHARACTERS)
            return
        if key == pygame.K_2:
            self._switch_category(CodexCategory.WEAPONS)
            return
        if key == pygame.K_3:
            self._switch_category(CodexCategory.ITEMS)
            return
        if key == pygame.K_4:
            self._switch_category(CodexCategory.ENEMIES)
            return
        if key == pygame.K_f:
            modes = list(CodexFilter)
            self.filter_mode = modes[(modes.index(self.filter_mode) + 1) % len(modes)]
            self.selected_index = 0
            self.scroll_offset = 0
            return

        entries = self._entry_ids(db, profile)
        if not entries:
            return
        if key in (pygame.K_UP, pygame.K_w):
            self.selected_index = max(0, self.selected_index - 1)
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.selected_index = min(len(entries) - 1, self.selected_index + 1)
        self._clamp_scroll(len(entries))

    def handle_click(self, pos: tuple[int, int]) -> None:
        for btn in self._buttons:
            if btn.enabled and btn.rect.collidepoint(pos):
                if btn.action_id == "close":
                    self.open = False
                elif btn.action_id.startswith("cat:"):
                    self._switch_category(CodexCategory(btn.action_id.split(":")[1]))
                elif btn.action_id.startswith("flt:"):
                    self.filter_mode = CodexFilter(btn.action_id.split(":")[1])
                    self.selected_index = 0
                    self.scroll_offset = 0
                return
        for rect, idx in self._row_rects:
            if rect.collidepoint(pos):
                self.selected_index = idx
                return

    def _switch_category(self, cat: CodexCategory) -> None:
        self.category = cat
        self.selected_index = 0
        self.scroll_offset = 0

    def _clamp_scroll(self, total: int, visible_rows: int = 13) -> None:
        if self.selected_index < self.scroll_offset:
            self.scroll_offset = self.selected_index
        elif self.selected_index >= self.scroll_offset + visible_rows:
            self.scroll_offset = self.selected_index - visible_rows + 1
        max_off = max(0, total - visible_rows)
        self.scroll_offset = max(0, min(max_off, self.scroll_offset))

    def draw(
        self,
        surface: pygame.Surface,
        db: GameDatabase,
        profile: ProfileSaveData,
        mouse_pos: tuple[int, int],
    ) -> None:
        if not self.open:
            return
        self._buttons.clear()
        self._row_rects.clear()

        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((10, 13, 20, 238))
        surface.blit(overlay, (0, 0))

        w = surface.get_width()
        h = surface.get_height()

        title = self._font_title.render("CODEX  —  ENCYCLOPEDIA", True, (245, 212, 125))
        surface.blit(title, (24, 18))

        close_btn = UIButton(
            rect=pygame.Rect(w - 134, 16, 110, 34),
            label="[ESC] CLOSE",
            action_id="close",
            accent=(240, 120, 120),
        )
        self._buttons.append(close_btn)
        close_btn.draw(surface, self._font_sm, mouse_pos)

        # Category tabs
        tab_x = 24
        for idx, cat in enumerate(CodexCategory):
            active = self.category == cat
            btn = UIButton(
                rect=pygame.Rect(tab_x, 60, 150, 34),
                label=f"[{idx + 1}] {cat.upper()}",
                action_id=f"cat:{cat.value}",
                accent=(120, 230, 165) if active else (95, 110, 140),
                bg=(34, 54, 46) if active else (26, 30, 42),
            )
            self._buttons.append(btn)
            btn.draw(surface, self._font_sm, mouse_pos)
            tab_x += 160

        # Filter pills
        flt_x = w - 344
        for flt in CodexFilter:
            active = self.filter_mode == flt
            btn = UIButton(
                rect=pygame.Rect(flt_x, 60, 102, 34),
                label=flt.upper(),
                action_id=f"flt:{flt.value}",
                accent=(245, 205, 95) if active else (85, 96, 120),
                bg=(50, 44, 28) if active else (24, 28, 38),
            )
            self._buttons.append(btn)
            btn.draw(surface, self._font_sm, mouse_pos)
            flt_x += 108

        entries = self._entry_ids(db, profile)
        if entries:
            self.selected_index = max(0, min(len(entries) - 1, self.selected_index))
        else:
            self.selected_index = 0
        visible_rows = 13
        self._clamp_scroll(len(entries), visible_rows)

        # Left list panel
        list_rect = pygame.Rect(24, 110, 430, h - 140)
        pygame.draw.rect(surface, (18, 22, 32), list_rect, border_radius=8)
        pygame.draw.rect(surface, (78, 90, 115), list_rect, width=2, border_radius=8)

        row_h = 40
        for slot_i in range(visible_rows):
            idx = self.scroll_offset + slot_i
            if idx >= len(entries):
                break
            eid = entries[idx]
            ry = list_rect.y + 10 + slot_i * (row_h + 2)
            rrect = pygame.Rect(list_rect.x + 10, ry, list_rect.width - 20, row_h)
            self._row_rects.append((rrect, idx))

            selected = idx == self.selected_index
            label, badge, col = self._row_summary(db, profile, eid)
            bg = (40, 52, 74) if selected else (26, 30, 42)
            pygame.draw.rect(surface, bg, rrect, border_radius=6)
            pygame.draw.rect(
                surface,
                col if selected else (62, 70, 88),
                rrect,
                width=2 if selected else 1,
                border_radius=6,
            )
            ls = self._font_body.render(label[:28], True, (240, 244, 250))
            bs = self._font_sm.render(badge, True, col)
            surface.blit(ls, (rrect.x + 10, rrect.y + 11))
            surface.blit(bs, (rrect.right - bs.get_width() - 10, rrect.y + 12))

        if not entries:
            empty = self._font_hdr.render("No entries match this filter.", True, (150, 160, 180))
            surface.blit(empty, (list_rect.x + 48, list_rect.y + 120))

        # Right inspector panel
        det_rect = pygame.Rect(474, 110, w - 498, h - 140)
        pygame.draw.rect(surface, (18, 22, 32), det_rect, border_radius=8)
        pygame.draw.rect(surface, (95, 115, 150), det_rect, width=2, border_radius=8)
        if entries:
            self._draw_inspector(surface, det_rect, db, profile, entries[self.selected_index])

    def _row_summary(
        self, db: GameDatabase, profile: ProfileSaveData, eid: str
    ) -> tuple[str, str, tuple[int, int, int]]:
        if self.category == CodexCategory.CHARACTERS:
            c = db.characters[eid]
            best = profile.best_danger_for(eid, "crash_zone")
            if best is not None:
                return (c.name, f"CLEAR D{best}", (115, 240, 155))
            if profile.is_character_unlocked(eid):
                return (c.name, "UNLOCKED", (135, 200, 250))
            return (c.name, "LOCKED", (235, 110, 110))
        if self.category == CodexCategory.WEAPONS:
            wdef = db.weapons[eid]
            seen = eid in profile.discovered_weapons
            return (
                wdef.name,
                "SEEN" if seen else "NEW",
                (135, 225, 175) if seen else (165, 175, 195),
            )
        if self.category == CodexCategory.ITEMS:
            idef = db.items[eid]
            unl = eid in profile.unlocked_items
            col = TIER_COLORS.get(idef.tier, (180, 185, 200)) if unl else (210, 100, 100)
            return (idef.name, f"T{TIER_ROMAN[idef.tier]}" if unl else "LOCKED", col)
        edef = db.enemies[eid]
        kills = profile.enemy_kill_counts.get(eid, 0)
        return (edef.name, f"KILLS: {kills}", (245, 190, 115) if kills > 0 else (150, 160, 178))

    def _draw_inspector(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        db: GameDatabase,
        profile: ProfileSaveData,
        eid: str,
    ) -> None:
        x = rect.x + 22
        y = rect.y + 18

        if self.category == CodexCategory.CHARACTERS:
            c = db.characters[eid]
            unlocked = profile.is_character_unlocked(eid)
            hdr = self._font_title.render(
                c.name, True, (130, 240, 170) if unlocked else (240, 115, 115)
            )
            surface.blit(hdr, (x, y))
            y += 38
            y += self._rich.draw(surface, f"[gray]{c.description}[/gray]", x, y) + 12
            for mod in c.modifiers:
                y += self._rich.draw(surface, format_rich_stat_delta(mod.stat, mod.value), x, y) + 6
            for href in c.hooks:
                desc = HOOK_DESCRIPTIONS.get(href.hook_id, href.hook_id)
                y += self._rich.draw(surface, f"[gold]* {desc}[/gold]", x, y) + 6
            y += 14
            y += self._rich.draw(surface, "[blue]COMPLETION HISTORY BY MAP[/blue]", x, y) + 8
            for map_id, map_label in (("crash_zone", "Crash Zone"),):
                best = profile.best_danger_for(eid, map_id)
                badge = (
                    f"[green]Cleared Danger {best}[/green]"
                    if best is not None
                    else "[gray]Not Cleared Yet[/gray]"
                )
                y += self._rich.draw(surface, f"  {map_label}: {badge}", x, y) + 6
            return

        if self.category == CodexCategory.WEAPONS:
            wdef = db.weapons[eid]
            hdr = self._font_title.render(wdef.name, True, (130, 205, 255))
            surface.blit(hdr, (x, y))
            y += 38
            tags_str = ", ".join(wdef.tags)
            y += (
                self._rich.draw(
                    surface,
                    f"Kind: [white]{wdef.attack_kind.upper()}[/white] | "
                    f"Tags: [blue]{tags_str}[/blue]",
                    x,
                    y,
                )
                + 8
            )
            if wdef.scaling:
                sc = ", ".join(
                    f"[blue]{int(v * 100)}%[/blue] [icon:{k.value}] {STAT_LABELS[k]}"
                    for k, v in wdef.scaling.items()
                )
                y += self._rich.draw(surface, f"Scaling: {sc}", x, y) + 10
            for mod in wdef.passive_modifiers:
                y += self._rich.draw(surface, format_rich_stat_delta(mod.stat, mod.value), x, y) + 6
            for href in wdef.hooks:
                desc = HOOK_DESCRIPTIONS.get(href.hook_id, href.hook_id)
                y += self._rich.draw(surface, f"[gold]* {desc}[/gold]", x, y) + 6
            y += 12
            y += self._rich.draw(surface, "[gold]TIER I -> IV SCALING[/gold]", x, y) + 8
            for t in wdef.tiers:
                tcol = TIER_COLORS[t.tier]
                row = pygame.Rect(x, y, rect.width - 44, 30)
                pygame.draw.rect(surface, TIER_BG_TINTS[t.tier], row, border_radius=5)
                pygame.draw.rect(surface, tcol, row, width=1, border_radius=5)
                txt = (
                    f"Tier {TIER_ROMAN[t.tier]}  |  Dmg: {t.base_damage:g}  |  "
                    f"CD: {t.cooldown:.2f}s  |  Range: {int(t.range)}  |  Price: {t.base_price}"
                )
                surface.blit(self._font_body.render(txt, True, (235, 240, 248)), (x + 10, y + 7))
                y += 36
            return

        if self.category == CodexCategory.ITEMS:
            idef = db.items[eid]
            tcol = TIER_COLORS[idef.tier]
            hdr = self._font_title.render(f"{idef.name} (Tier {TIER_ROMAN[idef.tier]})", True, tcol)
            surface.blit(hdr, (x, y))
            y += 38
            unlocked = eid in profile.unlocked_items
            status = (
                "[green]Unlocked in Item Pool[/green]"
                if unlocked
                else "[red]Locked (Unlock via Achievements)[/red]"
            )
            y += (
                self._rich.draw(
                    surface,
                    f"Status: {status}  |  Base Price: [gold]{idef.base_price}[/gold]",
                    x,
                    y,
                )
                + 12
            )
            for mod in idef.modifiers:
                y += self._rich.draw(surface, format_rich_stat_delta(mod.stat, mod.value), x, y) + 6
            for href in idef.hooks:
                desc = HOOK_DESCRIPTIONS.get(href.hook_id, href.hook_id)
                y += self._rich.draw(surface, f"[gold]* {desc}[/gold]", x, y) + 6
            return

        edef = db.enemies[eid]
        hdr = self._font_title.render(edef.name, True, (245, 125, 115))
        surface.blit(hdr, (x, y))
        y += 38
        kills = profile.enemy_kill_counts.get(eid, 0)
        lines = [
            f"Behavior: [gold]{edef.behavior.upper()}[/gold]  |  Pack: [blue]{edef.pack}[/blue]",
            f"[icon:max_hp] Base HP: [white]{edef.base_hp:g}[/white] (+{edef.hp_per_wave:g}/wave)",
            (
                f"[icon:damage_pct] Base Dmg: [red]{edef.damage:g}[/red] "
                f"(+{edef.damage_per_wave:g}/wave)"
            ),
            (
                f"[icon:speed] Speed: [white]{int(edef.speed)} px/s[/white]  |  "
                f"Drops: [green]{edef.material_drop} mat[/green]"
            ),
            f"Total Defeated (This Profile): [green]{kills}[/green]",
        ]
        for ln in lines:
            y += self._rich.draw(surface, ln, x, y) + 8
