from __future__ import annotations

import pygame

from src.systems.difficulty import AccessibilityConfig


class AccessibilityPanel:
    """Interactive Accessibility overlay: Enemy HP/Damage/Speed sliders & Retry Wave toggle."""

    def __init__(self) -> None:
        self.open: bool = False
        self.selected_row: int = 0
        self._font_title = pygame.font.SysFont("consolas", 26, bold=True)
        self._font_row = pygame.font.SysFont("consolas", 18, bold=True)
        self._font_hint = pygame.font.SysFont("consolas", 14)

    def toggle(self) -> None:
        self.open = not self.open

    def handle_key(self, key: int, config: AccessibilityConfig) -> bool:
        """Process keyboard navigation. Returns True if config changed."""
        if key in (pygame.K_ESCAPE, pygame.K_a):
            self.open = False
            return False
        if key in (pygame.K_UP, pygame.K_w):
            self.selected_row = (self.selected_row - 1) % 4
            return False
        if key in (pygame.K_DOWN, pygame.K_s):
            self.selected_row = (self.selected_row + 1) % 4
            return False

        delta = 0.0
        if key in (pygame.K_LEFT, pygame.K_a):
            delta = -10.0
        elif key in (pygame.K_RIGHT, pygame.K_d):
            delta = 10.0
        elif key in (pygame.K_RETURN, pygame.K_SPACE) and self.selected_row == 3:
            config.retry_wave_enabled = not config.retry_wave_enabled
            return True

        if delta == 0.0:
            return False

        if self.selected_row == 0:
            config.enemy_hp_pct = max(25.0, min(200.0, config.enemy_hp_pct + delta))
            return True
        if self.selected_row == 1:
            config.enemy_damage_pct = max(25.0, min(200.0, config.enemy_damage_pct + delta))
            return True
        if self.selected_row == 2:
            config.enemy_speed_pct = max(25.0, min(200.0, config.enemy_speed_pct + delta))
            return True
        if self.selected_row == 3:
            config.retry_wave_enabled = not config.retry_wave_enabled
            return True
        return False

    def draw(self, surface: pygame.Surface, config: AccessibilityConfig) -> None:
        if not self.open:
            return

        backdrop = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        backdrop.fill((8, 10, 16, 200))
        surface.blit(backdrop, (0, 0))

        w = surface.get_width()
        h = surface.get_height()
        pw = 580
        ph = 360
        panel = pygame.Rect((w - pw) // 2, (h - ph) // 2, pw, ph)
        pygame.draw.rect(surface, (22, 26, 38), panel, border_radius=10)
        pygame.draw.rect(surface, (115, 185, 245), panel, width=2, border_radius=10)

        title = self._font_title.render("ACCESSIBILITY SETTINGS", True, (245, 212, 125))
        surface.blit(title, (panel.x + (pw - title.get_width()) // 2, panel.y + 22))

        rows: list[tuple[str, str, float | None]] = [
            ("Enemy Health", f"{int(config.enemy_hp_pct)}%", config.enemy_hp_pct),
            ("Enemy Damage", f"{int(config.enemy_damage_pct)}%", config.enemy_damage_pct),
            ("Enemy Speed", f"{int(config.enemy_speed_pct)}%", config.enemy_speed_pct),
            ("Retry Failed Wave", "ON" if config.retry_wave_enabled else "OFF", None),
        ]

        y = panel.y + 84
        for idx, (label, val_txt, pct) in enumerate(rows):
            selected = idx == self.selected_row
            row_rect = pygame.Rect(panel.x + 24, y - 6, pw - 48, 48)
            if selected:
                pygame.draw.rect(surface, (36, 46, 68), row_rect, border_radius=6)
                pygame.draw.rect(surface, (130, 210, 255), row_rect, width=1, border_radius=6)

            l_surf = self._font_row.render(
                label, True, (255, 255, 255) if selected else (200, 208, 222)
            )
            surface.blit(l_surf, (panel.x + 38, y + 6))

            if pct is not None:
                bar_x = panel.x + 255
                bar_y = y + 11
                bar_w = 200
                bar_h = 12
                ratio = (pct - 25.0) / 175.0
                pygame.draw.rect(
                    surface, (16, 20, 28), pygame.Rect(bar_x, bar_y, bar_w, bar_h), border_radius=4
                )
                pygame.draw.rect(
                    surface,
                    (115, 225, 155) if pct <= 100.0 else (245, 125, 95),
                    pygame.Rect(bar_x, bar_y, int(bar_w * ratio), bar_h),
                    border_radius=4,
                )

            v_col = (120, 240, 160) if val_txt in ("ON", "100%") else (245, 210, 115)
            v_surf = self._font_row.render(val_txt, True, v_col)
            surface.blit(v_surf, (panel.right - 38 - v_surf.get_width(), y + 6))
            y += 58

        hint = self._font_hint.render(
            "UP/DOWN: Select  |  LEFT/RIGHT: Adjust (-/+10%)  |  ESC or A: Save & Close",
            True,
            (160, 174, 198),
        )
        surface.blit(hint, (panel.x + (pw - hint.get_width()) // 2, panel.bottom - 32))
