from __future__ import annotations

import pygame

from src.persistence.profiles import ProfileManager, ProfileSummary
from src.systems.data_loader import GameDatabase
from src.ui.widgets import UIButton


class ProfilesOverlay:
    """Save Profiles manager overlay: Switch, Create New, Duplicate, Delete independent saves."""

    def __init__(self) -> None:
        self.open: bool = False
        self.selected_index: int = 0
        self._font_title = pygame.font.SysFont("consolas", 26, bold=True)
        self._font_hdr = pygame.font.SysFont("consolas", 17, bold=True)
        self._font_body = pygame.font.SysFont("consolas", 14)
        self._font_sm = pygame.font.SysFont("consolas", 13, bold=True)
        self._buttons: list[UIButton] = []
        self._row_rects: list[tuple[pygame.Rect, int]] = []

    def toggle(self) -> None:
        self.open = not self.open
        if self.open:
            self.selected_index = 0

    def handle_key(self, key: int, manager: ProfileManager, db: GameDatabase) -> bool:
        """Process keyboard shortcuts. Returns True if active profile changed."""
        summaries = manager.list_profiles(db)
        if not summaries:
            return False
        self.selected_index = max(0, min(len(summaries) - 1, self.selected_index))
        selected = summaries[self.selected_index]

        if key in (pygame.K_ESCAPE, pygame.K_p):
            self.open = False
            return False
        if key in (pygame.K_UP, pygame.K_w):
            self.selected_index = (self.selected_index - 1) % len(summaries)
            return False
        if key in (pygame.K_DOWN, pygame.K_s):
            self.selected_index = (self.selected_index + 1) % len(summaries)
            return False
        if key in (pygame.K_RETURN, pygame.K_SPACE):
            manager.switch_profile(selected.profile_id, db)
            self.open = False
            return True
        if key == pygame.K_n:
            new_name = f"Profile {len(summaries) + 1}"
            manager.create_profile(new_name, db, activate=True)
            self.selected_index = len(summaries)
            return True
        if key == pygame.K_d:
            manager.duplicate_profile(
                selected.profile_id, f"{selected.name} Copy", db, activate=False
            )
            return True
        if (
            key in (pygame.K_DELETE, pygame.K_x)
            and len(summaries) > 1
            and manager.delete_profile(selected.profile_id)
        ):
            self.selected_index = max(0, self.selected_index - 1)
            return True
        return False

    def handle_click(self, pos: tuple[int, int], manager: ProfileManager, db: GameDatabase) -> bool:
        """Process mouse clicks. Returns True if active profile changed."""
        summaries = manager.list_profiles(db)
        if not summaries:
            return False
        self.selected_index = max(0, min(len(summaries) - 1, self.selected_index))
        selected = summaries[self.selected_index]

        for btn in self._buttons:
            if not (btn.enabled and btn.rect.collidepoint(pos)):
                continue
            if btn.action_id == "close":
                self.open = False
                return False
            if btn.action_id == "switch":
                manager.switch_profile(selected.profile_id, db)
                self.open = False
                return True
            if btn.action_id == "new":
                manager.create_profile(f"Profile {len(summaries) + 1}", db, activate=True)
                self.selected_index = len(summaries)
                return True
            if btn.action_id == "duplicate":
                manager.duplicate_profile(
                    selected.profile_id, f"{selected.name} Copy", db, activate=False
                )
                return True
            if (
                btn.action_id == "delete"
                and len(summaries) > 1
                and manager.delete_profile(selected.profile_id)
            ):
                self.selected_index = max(0, self.selected_index - 1)
                return True
            return False

        for rect, idx in self._row_rects:
            if rect.collidepoint(pos):
                self.selected_index = idx
                return False
        return False

    def draw(
        self,
        surface: pygame.Surface,
        manager: ProfileManager,
        db: GameDatabase,
        mouse_pos: tuple[int, int],
    ) -> None:
        if not self.open:
            return
        self._buttons.clear()
        self._row_rects.clear()

        summaries: list[ProfileSummary] = manager.list_profiles(db)
        if summaries:
            self.selected_index = max(0, min(len(summaries) - 1, self.selected_index))

        backdrop = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        backdrop.fill((8, 10, 16, 210))
        surface.blit(backdrop, (0, 0))

        w = surface.get_width()
        h = surface.get_height()
        pw = 720
        ph = 480
        panel = pygame.Rect((w - pw) // 2, (h - ph) // 2, pw, ph)
        pygame.draw.rect(surface, (20, 24, 36), panel, border_radius=10)
        pygame.draw.rect(surface, (125, 200, 245), panel, width=2, border_radius=10)

        title = self._font_title.render("SAVE PROFILES", True, (245, 212, 125))
        surface.blit(title, (panel.x + 24, panel.y + 18))

        close_btn = UIButton(
            rect=pygame.Rect(panel.right - 126, panel.y + 16, 102, 32),
            label="[ESC] CLOSE",
            action_id="close",
            accent=(240, 120, 120),
        )
        self._buttons.append(close_btn)
        close_btn.draw(surface, self._font_sm, mouse_pos)

        y = panel.y + 68
        for idx, prof in enumerate(summaries[:6]):
            rrect = pygame.Rect(panel.x + 24, y, pw - 48, 52)
            self._row_rects.append((rrect, idx))
            selected = idx == self.selected_index
            bg = (38, 48, 70) if selected else (28, 32, 46)
            border = (
                (120, 240, 165)
                if prof.is_active
                else ((130, 195, 250) if selected else (68, 76, 98))
            )
            pygame.draw.rect(surface, bg, rrect, border_radius=6)
            pygame.draw.rect(surface, border, rrect, width=2, border_radius=6)

            active_tag = "  [ACTIVE]" if prof.is_active else ""
            run_tag = "  |  RUN SAVED" if prof.has_active_run else ""
            name_s = self._font_hdr.render(f"{prof.name}{active_tag}", True, (245, 248, 252))
            info_s = self._font_body.render(
                f"Max D{prof.highest_danger} | Wins: {prof.total_victories}/{prof.total_runs} | "
                f"Ach: {prof.achievements_count}{run_tag}",
                True,
                (178, 190, 212),
            )
            surface.blit(name_s, (rrect.x + 12, rrect.y + 6))
            surface.blit(info_s, (rrect.x + 12, rrect.y + 28))
            y += 58

        btn_y = panel.bottom - 58
        btns = [
            UIButton(
                rect=pygame.Rect(panel.x + 24, btn_y, 160, 38),
                label="[ENTER] SWITCH",
                action_id="switch",
                accent=(105, 235, 150),
            ),
            UIButton(
                rect=pygame.Rect(panel.x + 196, btn_y, 155, 38),
                label="[N] NEW",
                action_id="new",
                accent=(115, 190, 255),
            ),
            UIButton(
                rect=pygame.Rect(panel.x + 363, btn_y, 165, 38),
                label="[D] DUPLICATE",
                action_id="duplicate",
                accent=(245, 205, 95),
            ),
            UIButton(
                rect=pygame.Rect(panel.x + 540, btn_y, 156, 38),
                label="[X] DELETE",
                action_id="delete",
                enabled=len(summaries) > 1,
                accent=(245, 105, 105),
            ),
        ]
        self._buttons.extend(btns)
        for btn in btns:
            btn.draw(surface, self._font_sm, mouse_pos)
