from __future__ import annotations

import pygame

from src.persistence.progression import ACHIEVEMENTS, ProfileSaveData
from src.persistence.run_save import RunSnapshot
from src.simulation.stats import StatId
from src.simulation.world import World
from src.systems.data_loader import GameDatabase, WaveKind
from src.systems.difficulty import get_danger_config
from src.ui.widgets import TIER_COLORS, TIER_ROMAN


class GameHUD:
    """In-game HUD (HP, XP, Materials, Danger, Twin Boss Bars, Wave Timer) + Menu/End Overlays."""

    def __init__(self) -> None:
        self._font_sm = pygame.font.SysFont("consolas", 15, bold=True)
        self._font_md = pygame.font.SysFont("consolas", 22, bold=True)
        self._font_lg = pygame.font.SysFont("consolas", 38, bold=True)

    def draw_gameplay_hud(self, surface: pygame.Surface, world: World) -> None:
        w = surface.get_width()
        h = surface.get_height()

        # Top-center: Wave label (standard or Endless) + Danger badge + Horde indicator
        wave_label = (
            f"ENDLESS WAVE {world.wave_number}  (D{world.danger_level})"
            if world.wave_number > 20
            else f"WAVE {world.wave_number} / 20  (D{world.danger_level})"
        )
        wave_surf = self._font_md.render(wave_label, True, (235, 238, 246))
        surface.blit(wave_surf, ((w - wave_surf.get_width()) // 2, 10))

        secs = max(0, int(world.wave_time_remaining + 0.99))
        timer_color = (255, 88, 88) if secs <= 5 else (255, 255, 255)
        timer_surf = self._font_lg.render(f"{secs}", True, timer_color)
        surface.blit(timer_surf, ((w - timer_surf.get_width()) // 2, 34))

        bar_y_cursor = 78
        if world.current_wave_kind == WaveKind.HORDE:
            horde_s = self._font_sm.render("HORDE WAVE!", True, (255, 165, 85))
            surface.blit(horde_s, ((w - horde_s.get_width()) // 2, bar_y_cursor))
            bar_y_cursor += 20

        # Stacked Boss / Elite Health Bars (supports Danger 5 Twin Bosses!)
        bosses = world.active_bosses()
        for boss in bosses[:2]:
            b_w = 420
            b_h = 20
            bx = (w - b_w) // 2
            by = bar_y_cursor
            ratio = max(0.0, min(1.0, boss.hp / max(1.0, boss.max_hp)))
            pygame.draw.rect(surface, (28, 16, 22), pygame.Rect(bx, by, b_w, b_h), border_radius=5)
            pygame.draw.rect(
                surface,
                (225, 48, 82),
                pygame.Rect(bx, by, int(b_w * ratio), b_h),
                border_radius=5,
            )
            pygame.draw.rect(
                surface, (255, 212, 110), pygame.Rect(bx, by, b_w, b_h), width=2, border_radius=5
            )
            b_txt = self._font_sm.render(
                f"{boss.name.upper()}  {int(max(0, boss.hp))}/{int(boss.max_hp)}",
                True,
                (255, 255, 255),
            )
            surface.blit(b_txt, (bx + (b_w - b_txt.get_width()) // 2, by + 2))
            bar_y_cursor += 25

        if not world.players:
            return
        player = world.players[0]
        p_stats = world.player_stats(player)
        max_hp = max(1.0, p_stats.get(StatId.MAX_HP))

        # Top-left: HP bar, XP bar, Materials, Pending Crates
        bar_x = 18
        bar_y = 18
        bar_w = 240
        bar_h = 22

        hp_ratio = max(0.0, min(1.0, player.hp / max_hp))
        hp_rect = pygame.Rect(bar_x, bar_y, bar_w, bar_h)
        pygame.draw.rect(surface, (28, 22, 26), hp_rect, border_radius=4)
        pygame.draw.rect(
            surface,
            (215, 58, 62),
            pygame.Rect(bar_x, bar_y, int(bar_w * hp_ratio), bar_h),
            border_radius=4,
        )
        pygame.draw.rect(surface, (220, 225, 235), hp_rect, width=2, border_radius=4)
        hp_txt = self._font_sm.render(
            f"{int(round(player.hp))} / {int(round(max_hp))}", True, (255, 255, 255)
        )
        surface.blit(hp_txt, (bar_x + (bar_w - hp_txt.get_width()) // 2, bar_y + 3))

        xp_y = bar_y + 28
        xp_h = 18
        xp_needed = player.xp_to_next_level()
        xp_ratio = max(0.0, min(1.0, player.xp / max(1.0, xp_needed)))
        xp_rect = pygame.Rect(bar_x, xp_y, bar_w, xp_h)
        pygame.draw.rect(surface, (22, 28, 24), xp_rect, border_radius=4)
        pygame.draw.rect(
            surface,
            (72, 200, 108),
            pygame.Rect(bar_x, xp_y, int(bar_w * xp_ratio), xp_h),
            border_radius=4,
        )
        pygame.draw.rect(surface, (200, 215, 205), xp_rect, width=2, border_radius=4)
        lv_txt = self._font_sm.render(f"LV.{player.level}", True, (255, 255, 255))
        surface.blit(lv_txt, (bar_x + bar_w - lv_txt.get_width() - 6, xp_y + 1))

        mat_y = xp_y + 26
        pts = [
            (bar_x + 9, mat_y + 2),
            (bar_x + 17, mat_y + 10),
            (bar_x + 9, mat_y + 18),
            (bar_x + 1, mat_y + 10),
        ]
        pygame.draw.polygon(surface, (95, 235, 130), pts)
        mat_txt = self._font_md.render(f"{player.materials}", True, (130, 245, 155))
        surface.blit(mat_txt, (bar_x + 26, mat_y - 2))

        if player.pending_crates > 0:
            crate_txt = self._font_sm.render(
                f"CRATES: {player.pending_crates}", True, (250, 210, 88)
            )
            surface.blit(crate_txt, (bar_x + 115, mat_y + 2))

        # Bottom-left: Weapon slots strip (supports up to 12 slots for Multitasker)
        slots = p_stats.weapon_slots()
        slot_w = 88 if slots <= 6 else 72
        slot_h = 32
        base_y = h - slot_h - 14
        for idx in range(slots):
            sx = 18 + idx * (slot_w + 6)
            if sx + slot_w > w - 16:
                break
            rect = pygame.Rect(sx, base_y, slot_w, slot_h)
            pygame.draw.rect(surface, (22, 26, 36), rect, border_radius=5)
            if idx < len(player.weapons):
                winst = player.weapons[idx]
                border = TIER_COLORS.get(winst.tier, (145, 185, 230))
                pygame.draw.rect(surface, border, rect, width=2, border_radius=5)
                label = f"{winst.template_id[:5].upper()} {TIER_ROMAN.get(winst.tier, '')}"
                txt = self._font_sm.render(label, True, border)
                surface.blit(txt, (sx + (slot_w - txt.get_width()) // 2, base_y + 8))
            else:
                pygame.draw.rect(surface, (70, 78, 95), rect, width=2, border_radius=5)

    def draw_menu(
        self,
        surface: pygame.Surface,
        db: GameDatabase,
        selected_char_id: str,
        selected_danger: int,
        profile: ProfileSaveData,
        saved_run: RunSnapshot | None,
        gamepad_connected: bool,
    ) -> None:
        surface.fill((18, 22, 32))
        w = surface.get_width()
        h = surface.get_height()
        char_def = db.characters[selected_char_id]
        unlocked = profile.is_character_unlocked(selected_char_id)
        best_d = profile.character_best_danger.get(selected_char_id)

        title = self._font_lg.render("GAME A  —  NEW DAWN EDITION", True, (245, 205, 120))
        surface.blit(title, ((w - title.get_width()) // 2, 46))

        meta = self._font_sm.render(
            f"Profile: {profile.profile_name}  |  "
            f"Achievements: {len(profile.unlocked_achievements)}/{len(ACHIEVEMENTS)}  |  "
            f"Chars: {len(profile.unlocked_characters)}/{len(db.characters)}  |  "
            f"Items: {len(profile.unlocked_items)}/{len(db.items)}  |  "
            f"Max D{profile.highest_danger_unlocked}",
            True,
            (165, 182, 212),
        )
        surface.blit(meta, ((w - meta.get_width()) // 2, 102))

        # Character selector
        status_tag = (
            f"  [BEST: D{best_d}]" if best_d is not None else ("" if unlocked else "  [LOCKED]")
        )
        char_col = (140, 235, 175) if unlocked else (225, 110, 110)
        char_line = self._font_md.render(f"<  {char_def.name}{status_tag}  >", True, char_col)
        surface.blit(char_line, ((w - char_line.get_width()) // 2, 185))

        desc = self._font_sm.render(char_def.description, True, (215, 220, 232))
        surface.blit(desc, ((w - desc.get_width()) // 2, 222))

        # Danger 0..5 selector
        dcfg = get_danger_config(selected_danger)
        d_unlocked = selected_danger <= profile.highest_danger_unlocked
        d_col = (255, 205, 95) if d_unlocked else (180, 95, 95)
        d_suffix = "" if d_unlocked else " [LOCKED]"
        danger_line = self._font_md.render(f"^  {dcfg.label}{d_suffix}  v", True, d_col)
        surface.blit(danger_line, ((w - danger_line.get_width()) // 2, 286))

        d_desc = self._font_sm.render(dcfg.description, True, (195, 205, 222))
        surface.blit(d_desc, ((w - d_desc.get_width()) // 2, 322))

        # Start / Resume prompts
        can_start = unlocked and d_unlocked
        prompt_text = (
            "Press ENTER / SPACE to Start Run"
            if can_start
            else "Beat lower Danger or earn Achievements to unlock (F9: Unlock All)"
        )
        prompt = self._font_md.render(
            prompt_text, True, (255, 255, 255) if can_start else (235, 130, 120)
        )
        surface.blit(prompt, ((w - prompt.get_width()) // 2, 396))

        if saved_run is not None:
            res_text = (
                f"Press [R] to RESUME RUN  —  Wave {saved_run.next_wave_to_play} "
                f"(Danger {saved_run.danger_level})"
            )
            res_s = self._font_md.render(res_text, True, (120, 240, 170))
            surface.blit(res_s, ((w - res_s.get_width()) // 2, 446))

        acc = profile.accessibility
        acc_text = (
            f"[C] Codex  |  [P] Save Profiles ({profile.profile_name})  |  "
            f"[A] Accessibility (HP {int(acc.enemy_hp_pct)}% / Dmg {int(acc.enemy_damage_pct)}%)"
        )
        acc_s = self._font_sm.render(acc_text, True, (150, 205, 245))
        surface.blit(acc_s, ((w - acc_s.get_width()) // 2, h - 88))

        hint = (
            "LEFT/RIGHT: Character  |  UP/DOWN: Danger 0-5  |  F9: Unlock All  |  "
            f"Gamepad: {'CONNECTED' if gamepad_connected else 'Not Detected'}"
        )
        hint_surf = self._font_sm.render(hint, True, (150, 165, 190))
        surface.blit(hint_surf, ((w - hint_surf.get_width()) // 2, h - 46))

    def draw_pause(self, surface: pygame.Surface) -> None:
        self._draw_dim_backdrop(surface)
        w = surface.get_width()
        h = surface.get_height()

        panel_w = min(980, w - 60)
        panel_h = min(560, h - 60)
        px = (w - panel_w) // 2
        py = (h - panel_h) // 2
        panel = pygame.Rect(px, py, panel_w, panel_h)
        pygame.draw.rect(surface, (18, 22, 34), panel, border_radius=12)
        pygame.draw.rect(surface, (115, 165, 230), panel, width=2, border_radius=12)

        title = self._font_lg.render("PAUSED", True, (245, 212, 125))
        surface.blit(title, (px + (panel_w - title.get_width()) // 2, py + 18))

        sub = self._font_sm.render(
            "[P / ESC] Resume   |   [C] Codex   |   [A] Accessibility   |   [Q] Main Menu",
            True,
            (130, 240, 170),
        )
        surface.blit(sub, (px + (panel_w - sub.get_width()) // 2, py + 64))

        pygame.draw.line(
            surface, (62, 74, 98), (px + 24, py + 92), (px + panel_w - 24, py + 92), 1
        )

        left_sections: list[tuple[str, list[tuple[str, str]]]] = [
            (
                "IN-GAME CONTROLS",
                [
                    ("WASD / Arrows / Stick", "Move character"),
                    ("Hold LMB / R-Stick", "Manual aim"),
                    ("Right Click (RMB)", "Toggle manual aim"),
                    ("P / ESC", "Pause / Resume"),
                ],
            ),
            (
                "SHOP / CRATE / LEVEL UP",
                [
                    ("1 - 4 / Click", "Buy / Pick / Take-Recycle"),
                    ("R", "Reroll Shop / Level Up"),
                    ("B / BAN Button", "Ban item for current run"),
                    ("Click Weapon", "Select to Combine / Sell"),
                    ("ENTER / SPACE", "Start Next Wave"),
                ],
            ),
        ]

        right_sections: list[tuple[str, list[tuple[str, str]]]] = [
            (
                "MENU & END SCREENS",
                [
                    ("LEFT / RIGHT", "Switch Character (Menu)"),
                    ("UP / DOWN", "Select Danger 0-5 (Menu)"),
                    ("C / P / A", "Codex / Profiles / Access."),
                    ("R", "Resume Saved Run (Menu)"),
                    ("T / E", "Retry Wave / Endless Mode"),
                ],
            ),
            (
                "DEV / TEST HOTKEYS",
                [
                    ("F3", "Toggle Debug HUD"),
                    ("F4", "Spawn +50 Enemies"),
                    ("F5", "Toggle Hitboxes & Grid"),
                    ("F6", "Toggle Godmode"),
                    ("F7", "Skip to end of Wave"),
                    ("F8", "Jump to Wave 20 Boss"),
                    ("F9", "Unlock All (Menu)"),
                    ("F10", "Add +10,000 Materials"),
                ],
            ),
        ]

        col_w = (panel_w - 64) // 2
        self._draw_hotkey_column(surface, px + 24, py + 108, col_w, left_sections)
        self._draw_hotkey_column(surface, px + 40 + col_w, py + 108, col_w, right_sections)

    def _draw_hotkey_column(
        self,
        surface: pygame.Surface,
        x: int,
        start_y: int,
        col_w: int,
        sections: list[tuple[str, list[tuple[str, str]]]],
    ) -> None:
        y = start_y
        for header, rows in sections:
            hdr_s = self._font_sm.render(header, True, (130, 200, 255))
            surface.blit(hdr_s, (x, y))
            y += 22
            pygame.draw.line(surface, (48, 56, 76), (x, y), (x + col_w, y), 1)
            y += 8
            for key_label, desc in rows:
                k_s = self._font_sm.render(key_label, True, (250, 218, 115))
                d_s = self._font_sm.render(desc, True, (220, 226, 238))
                surface.blit(k_s, (x + 4, y))
                surface.blit(d_s, (x + col_w - d_s.get_width() - 4, y))
                y += 23
            y += 14

    def draw_game_over(
        self, surface: pygame.Surface, world: World, *, can_retry_wave: bool
    ) -> None:
        self._draw_dim_backdrop(surface)
        w = surface.get_width()
        h = surface.get_height()
        title = self._font_lg.render("GAME OVER", True, (245, 85, 85))
        stats = self._font_md.render(
            f"Reached Wave {world.wave_number} (Danger {world.danger_level})  |  "
            f"Total Kills: {world.total_kills}",
            True,
            (235, 235, 240),
        )
        surface.blit(title, ((w - title.get_width()) // 2, h // 2 - 92))
        surface.blit(stats, ((w - stats.get_width()) // 2, h // 2 - 28))

        if can_retry_wave:
            retry_s = self._font_md.render(
                f"Press [T] to RETRY WAVE {world.wave_number}", True, (255, 220, 105)
            )
            surface.blit(retry_s, ((w - retry_s.get_width()) // 2, h // 2 + 24))

        sub = self._font_md.render("ENTER / SPACE: New Run  |  ESC: Menu", True, (235, 240, 248))
        surface.blit(sub, ((w - sub.get_width()) // 2, h // 2 + 72))

    def draw_victory(
        self,
        surface: pygame.Surface,
        world: World,
        *,
        new_achievements: list[str],
    ) -> None:
        self._draw_dim_backdrop(surface)
        w = surface.get_width()
        h = surface.get_height()
        title = self._font_lg.render(
            f"VICTORY!  DANGER {world.danger_level} CLEARED!", True, (120, 245, 165)
        )
        final_lv = world.players[0].level if world.players else 1
        stats = self._font_md.render(
            f"Total Kills: {world.total_kills}  |  Final Level: {final_lv}",
            True,
            (245, 232, 165),
        )
        surface.blit(title, ((w - title.get_width()) // 2, h // 2 - 120))
        surface.blit(stats, ((w - stats.get_width()) // 2, h // 2 - 58))

        if new_achievements:
            ach_s = self._font_sm.render(
                f"Unlocked Achievements: {', '.join(new_achievements)}", True, (140, 220, 255)
            )
            surface.blit(ach_s, ((w - ach_s.get_width()) // 2, h // 2 - 14))

        endless = self._font_md.render(
            "Press [E] to CONTINUE IN ENDLESS MODE (Wave 21+)", True, (255, 212, 95)
        )
        sub = self._font_md.render("ENTER / SPACE: Play Again  |  ESC: Menu", True, (240, 244, 250))
        surface.blit(endless, ((w - endless.get_width()) // 2, h // 2 + 34))
        surface.blit(sub, ((w - sub.get_width()) // 2, h // 2 + 82))

    @staticmethod
    def _draw_dim_backdrop(surface: pygame.Surface) -> None:
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((10, 12, 18, 185))
        surface.blit(overlay, (0, 0))
