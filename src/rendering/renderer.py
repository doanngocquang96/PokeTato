"""Native 480x270 pixel arena renderer: 8-dir PMD sprites, Move Orbs, pixel VFX & GBA HUD."""
from __future__ import annotations

import math
import random
import pygame

from src.config import (
    ARENA_H,
    ARENA_MARGIN,
    ARENA_W,
    BIOME_PALETTES,
    CURSED_COLOR,
    GOLD_COLOR,
    HP_COLOR,
    MAT_COLOR,
    TIER_COLORS,
    UI_BORDER,
    UI_PANEL,
    UI_PANEL_DARK,
    VIRTUAL_H,
    VIRTUAL_W,
    XP_COLOR,
)


class ArenaRenderer:
    def __init__(self, assets) -> None:
        self.assets = assets
        self._bg_cache: dict[str, pygame.Surface] = {}

    def _get_arena_bg(self, biome_id: str) -> pygame.Surface:
        if biome_id in self._bg_cache:
            return self._bg_cache[biome_id]
        pal = BIOME_PALETTES[biome_id]
        surf = pygame.Surface((ARENA_W, ARENA_H))
        for ty in range(0, ARENA_H, 16):
            for tx in range(0, ARENA_W, 16):
                col = pal["tile_a"] if ((tx // 16 + ty // 16) % 2 == 0) else pal["tile_b"]
                pygame.draw.rect(surf, col, (tx, ty, 16, 16))
        rng = random.Random(hash(biome_id) & 0xFFFF)
        # Subtle pixel pebbles & floor cracks
        for _ in range(70):
            px = rng.randint(ARENA_MARGIN, ARENA_W - ARENA_MARGIN - 8)
            py = rng.randint(ARENA_MARGIN, ARENA_H - ARENA_MARGIN - 8)
            w = rng.randint(2, 6)
            pygame.draw.rect(surf, pal["detail"], (px, py, w, 1))
            if rng.random() < 0.35:
                pygame.draw.rect(surf, pal["detail"], (px + 1, py + 1, max(1, w - 2), 1))
        # Crisp arena boundary frame
        pygame.draw.rect(surf, pal["border"], (ARENA_MARGIN - 3, ARENA_MARGIN - 3, ARENA_W - 2 * ARENA_MARGIN + 6, ARENA_H - 2 * ARENA_MARGIN + 6), 3)
        pygame.draw.rect(surf, (16, 18, 26), (ARENA_MARGIN - 4, ARENA_MARGIN - 4, ARENA_W - 2 * ARENA_MARGIN + 8, ARENA_H - 2 * ARENA_MARGIN + 8), 1)
        self._bg_cache[biome_id] = surf.convert()
        return self._bg_cache[biome_id]

    def draw(self, surface: pygame.Surface, sim) -> None:
        p = sim.player
        # Camera follows player, clamped smoothly to arena bounds
        cam_x = int(p.x - VIRTUAL_W // 2)
        cam_y = int(p.y - VIRTUAL_H // 2)
        cam_x = max(0, min(ARENA_W - VIRTUAL_W, cam_x))
        cam_y = max(0, min(ARENA_H - VIRTUAL_H, cam_y))
        if sim.shake > 0.2:
            cam_x += random.randint(-int(sim.shake), int(sim.shake))
            cam_y += random.randint(-int(sim.shake), int(sim.shake))

        bg = self._get_arena_bg(sim.biome_id)
        surface.blit(bg, (-cam_x, -cam_y))

        # Abyss ambient rising bubbles
        if sim.biome_id == "the_abyss":
            for i in range(14):
                bx = int((i * 53 + sim.time * 9) % ARENA_W) - cam_x
                by = int(ARENA_H - ((sim.time * 18 + i * 37) % ARENA_H)) - cam_y
                if 0 <= bx < VIRTUAL_W and 0 <= by < VIRTUAL_H:
                    pygame.draw.rect(surface, (56, 189, 248), (bx, by, 2, 2))

        # Hazards (Jungle Acid, Holes, Gardevoir Black Holes)
        for hz in sim.hazards:
            hx, hy = int(hz.x - cam_x), int(hz.y - cam_y)
            if hz.kind == "acid":
                pygame.draw.ellipse(surface, (77, 124, 15), (hx - hz.rx, hy - hz.ry, hz.rx * 2, hz.ry * 2))
                pygame.draw.ellipse(surface, (132, 204, 22), (hx - hz.rx + 3, hy - hz.ry + 2, hz.rx * 2 - 6, hz.ry * 2 - 4))
            elif hz.kind == "hole":
                pygame.draw.ellipse(surface, (12, 16, 10), (hx - hz.rx, hy - hz.ry, hz.rx * 2, hz.ry * 2))
                pygame.draw.ellipse(surface, (62, 78, 52), (hx - hz.rx, hy - hz.ry, hz.rx * 2, hz.ry * 2), 1)
            elif hz.kind == "black_hole":
                pulse = int(math.sin(sim.time * 12) * 3)
                r = int(hz.rx) + pulse
                pygame.draw.circle(surface, (168, 85, 247), (hx, hy), r, 2)
                pygame.draw.circle(surface, (59, 7, 100), (hx, hy), max(4, r - 4))
                pygame.draw.circle(surface, (18, 12, 28), (hx, hy), max(2, r - 9))

        # Red X Spawn Markers
        for m in sim.markers:
            mx, my = int(m.x - cam_x), int(m.y - cam_y)
            col = CURSED_COLOR if m.cursed else (239, 68, 68)
            sz = 6 if (m.is_boss or m.is_elite) else 4
            pygame.draw.line(surface, col, (mx - sz, my - sz), (mx + sz, my + sz), 2)
            pygame.draw.line(surface, col, (mx + sz, my - sz), (mx - sz, my + sz), 2)

        # Drops (Gems, Berries, Crates, Mecha Gears)
        for d in sim.drops:
            spr = self.assets.pixel_art.props.get(d.kind, self.assets.pixel_art.props["gem"])
            dx, dy = int(d.x - cam_x - spr.get_width() // 2), int(d.y - cam_y - spr.get_height() // 2)
            surface.blit(spr, (dx, dy))

        # Structures (Turrets & Stealth Rock Mines)
        for st in sim.structures:
            spr = self.assets.pixel_art.props.get(st.kind, self.assets.pixel_art.props["turret_magnet"])
            sx, sy = int(st.x - cam_x - spr.get_width() // 2), int(st.y - cam_y - spr.get_height() // 2)
            surface.blit(spr, (sx, sy))

        # Enemies
        for e in sim.enemies:
            ex, ey = int(e.x - cam_x), int(e.y - cam_y)
            if ex < -40 or ex > VIRTUAL_W + 40 or ey < -40 or ey > VIRTUAL_H + 40:
                continue
            if e.cursed:
                pygame.draw.circle(surface, CURSED_COLOR, (ex, ey), int(e.radius + 3), 1)
            # Ground shadow
            pygame.draw.ellipse(surface, (14, 16, 22), (ex - int(e.radius * 0.8), ey + int(e.radius * 0.55), int(e.radius * 1.6), 4))
            spr = (
                self.assets.pixel_art.enemies_flash.get(e.enemy_id)
                if e.hit_flash > 0
                else self.assets.pixel_art.enemies.get(e.enemy_id)
            )
            if spr is None:
                spr = self.assets.pixel_art.enemies["alien_chaser"]
            surface.blit(spr, (ex - spr.get_width() // 2, ey - spr.get_height() // 2))
            if e.burn_timer > 0:
                pygame.draw.rect(surface, (249, 115, 22), (ex - 2, ey - int(e.radius) - 4, 3, 3))
            if e.is_elite and not e.is_boss:
                bw = 22
                fill = int(bw * max(0.0, e.hp / e.max_hp))
                pygame.draw.rect(surface, (16, 18, 28), (ex - bw // 2 - 1, ey - int(e.radius) - 6, bw + 2, 4))
                pygame.draw.rect(surface, HP_COLOR, (ex - bw // 2, ey - int(e.radius) - 5, fill, 2))

        # Player Pokémon (Authentic 8-direction PMD sprite!)
        px, py = int(p.x - cam_x), int(p.y - cam_y)
        # Passive Auras
        if "shadow_aura" in p.hooks or "poison_aura" in p.hooks or "sandstorm_aura" in p.hooks:
            acol = CURSED_COLOR if "shadow_aura" in p.hooks else ((74, 222, 128) if "poison_aura" in p.hooks else (214, 184, 120))
            pygame.draw.circle(surface, acol, (px, py), 66, 1)

        pygame.draw.ellipse(surface, (12, 14, 20), (px - 9, py + 8, 18, 5))
        pset = self.assets.get_pokemon(p.pid)
        frame = pset.get_frame(p.dir_idx, int(p.walk_phase), flash=(p.hit_flash > 0 or p.evo_flash > 0.25))
        surface.blit(frame, (px - frame.get_width() // 2, py - frame.get_height() // 2 - 2))

        # Orbiting Pixel Move Orbs (6 or 8 for Machamp!)
        n = len(p.moves)
        if n > 0:
            orbit_r = 22.0 + (4.0 if n > 6 else 0.0)
            for i, mv in enumerate(p.moves):
                ang = sim.time * 1.45 + (i * math.tau) / n
                r = orbit_r - mv.recoil
                ox = int(p.x + math.cos(ang) * r - cam_x)
                oy = int(p.y + math.sin(ang) * (r * 0.8) - cam_y)
                orb_surf = self.assets.pixel_art.get_orb(mv.data.get("icon", "fire"), mv.tier, mv.cursed)
                surface.blit(orb_surf, (ox - orb_surf.get_width() // 2, oy - orb_surf.get_height() // 2))

        # Melee Slashes
        for sl in sim.slashes:
            sx, sy = int(sl.x - cam_x), int(sl.y - cam_y)
            if sl.thrust:
                ex = int(sx + math.cos(sl.angle) * sl.radius)
                ey = int(sy + math.sin(sl.angle) * sl.radius)
                pygame.draw.line(surface, sl.color, (sx, sy), (ex, ey), 4)
                pygame.draw.line(surface, sl.core, (sx, sy), (ex, ey), 2)
            else:
                pts = []
                for k in range(-4, 5):
                    a = sl.angle + k * 0.24
                    pts.append((int(sx + math.cos(a) * sl.radius * 0.7), int(sy + math.sin(a) * sl.radius * 0.7)))
                pygame.draw.lines(surface, sl.color, False, pts, 4)
                pygame.draw.lines(surface, sl.core, False, pts, 2)

        # Lightning Bolts & Laser Beams
        for b in sim.bolts:
            if len(b.points) >= 2:
                pts = []
                for idx_pt in range(len(b.points) - 1):
                    x1, y1 = b.points[idx_pt]
                    x2, y2 = b.points[idx_pt + 1]
                    pts.append((int(x1 - cam_x), int(y1 - cam_y)))
                    if b.width <= 2:  # jagged lightning midpoint
                        mx = (x1 + x2) / 2 + random.uniform(-6, 6)
                        my = (y1 + y2) / 2 + random.uniform(-6, 6)
                        pts.append((int(mx - cam_x), int(my - cam_y)))
                pts.append((int(b.points[-1][0] - cam_x), int(b.points[-1][1] - cam_y)))
                pygame.draw.lines(surface, b.color, False, pts, b.width + 1)
                pygame.draw.lines(surface, (255, 255, 255), False, pts, max(1, b.width - 1))

        # Projectiles
        for pr in sim.projectiles:
            bx, by = int(pr.x - cam_x), int(pr.y - cam_y)
            r = max(2, int(pr.radius))
            pygame.draw.circle(surface, (16, 18, 28), (bx, by), r + 1)
            pygame.draw.circle(surface, pr.color, (bx, by), r)
            pygame.draw.circle(surface, pr.core, (bx, by), max(1, r - 2))

        # Pixel Explosions
        for ex in sim.explosions:
            prog = 1.0 - (ex.life / ex.max_life)
            cx, cy = int(ex.x - cam_x), int(ex.y - cam_y)
            r = max(3, int(ex.radius * (0.35 + prog * 0.75)))
            col = (255, 255, 255) if prog < 0.25 else (ex.core if prog < 0.55 else ex.color)
            pygame.draw.circle(surface, col, (cx, cy), r, 0 if prog < 0.5 else 3)

        # Floating Damage Numbers
        for fl in sim.floats:
            fx, fy = int(fl.x - cam_x), int(fl.y - cam_y)
            ts = self.assets.render_text(fl.text, "sm" if fl.crit else "xs", fl.color)
            surface.blit(ts, (fx - ts.get_width() // 2, fy))

        # --- GBA-STYLE IN-GAME HUD ---
        self._draw_hud(surface, sim)

    def _draw_hud(self, surface: pygame.Surface, sim) -> None:
        p = sim.player
        pset = self.assets.get_pokemon(p.pid)

        # Top-Left Authentic GBA Portrait & Status Box
        pygame.draw.rect(surface, UI_PANEL_DARK, (5, 5, 142, 44))
        pygame.draw.rect(surface, UI_BORDER, (5, 5, 142, 44), 1)
        # 40x40 Authentic GBA Portrait
        surface.blit(pset.portrait, (7, 7))
        pygame.draw.rect(surface, UI_BORDER, (7, 7, 40, 40), 1)

        # Name + HP + XP
        name_s = self.assets.render_text(p.name.upper(), "xs", (255, 255, 255))
        surface.blit(name_s, (51, 7))
        lv_s = self.assets.render_text(f"LV.{p.level}", "xs", GOLD_COLOR)
        surface.blit(lv_s, (143 - lv_s.get_width(), 7))

        # HP Bar
        hp_w = 92
        hp_fill = int(hp_w * max(0.0, min(1.0, p.hp / max(1, sim.stats.max_hp))))
        pygame.draw.rect(surface, (12, 14, 22), (51, 18, hp_w, 9))
        pygame.draw.rect(surface, HP_COLOR, (52, 19, max(0, hp_fill - 2), 7))
        hp_txt = self.assets.render_text(f"{int(p.hp)}/{sim.stats.max_hp}", "xs", (255, 255, 255))
        surface.blit(hp_txt, (51 + (hp_w - hp_txt.get_width()) // 2, 18))

        # XP Bar
        xp_fill = int(hp_w * max(0.0, min(1.0, p.xp / max(1.0, p.xp_needed()))))
        pygame.draw.rect(surface, (12, 14, 22), (51, 29, hp_w, 6))
        pygame.draw.rect(surface, XP_COLOR, (52, 30, max(0, xp_fill - 2), 4))

        # Materials & Curse
        surface.blit(self.assets.pixel_art.props["gem"], (51, 38))
        mat_s = self.assets.render_text(f"{p.materials}", "xs", MAT_COLOR)
        surface.blit(mat_s, (60, 37))
        if sim.stats.curse > 0:
            cur_s = self.assets.render_text(f"CURSE {sim.stats.curse}", "xs", CURSED_COLOR)
            surface.blit(cur_s, (96, 37))

        # Top-Center Wave & Countdown Timer
        bname = BIOME_PALETTES[sim.biome_id]["name"]
        w_txt = self.assets.render_text(f"{bname} · WAVE {sim.wave}", "sm", (244, 247, 252))
        surface.blit(w_txt, (VIRTUAL_W // 2 - w_txt.get_width() // 2, 6))
        t_col = HP_COLOR if sim.wave_timer <= 5.5 else GOLD_COLOR
        t_txt = self.assets.render_text(f"{int(math.ceil(sim.wave_timer))}", "md", t_col)
        surface.blit(t_txt, (VIRTUAL_W // 2 - t_txt.get_width() // 2, 18))

        # Top-Right tiny hotkey hints
        hint = self.assets.render_text("ESC:Pause  F5:+5Lv  F6:Boss", "xs", (140, 154, 178))
        surface.blit(hint, (VIRTUAL_W - hint.get_width() - 6, 6))

        # Bottom-Left Equipped Move Orb Mini-Slots (6 or 8 for Machamp!)
        cols = 4 if p.move_slots > 6 else 3
        for idx in range(p.move_slots):
            r = idx // cols
            c = idx % cols
            bx = 6 + c * 19
            by = VIRTUAL_H - 42 + r * 19
            pygame.draw.rect(surface, UI_PANEL_DARK, (bx, by, 17, 17))
            if idx < len(p.moves):
                mv = p.moves[idx]
                bcol = CURSED_COLOR if mv.cursed else TIER_COLORS.get(mv.tier, TIER_COLORS[1])
                pygame.draw.rect(surface, bcol, (bx, by, 17, 17), 1)
                orb_s = self.assets.pixel_art.get_orb(mv.data.get("icon", "fire"), mv.tier, mv.cursed)
                surface.blit(orb_s, (bx + 1, by + 1))
            else:
                pygame.draw.rect(surface, (55, 64, 82), (bx, by, 17, 17), 1)

        # Bottom-Center Wave 20 Boss HP Bar
        boss = sim.active_boss()
        if boss:
            bw = 210
            bx = (VIRTUAL_W - bw) // 2
            by = VIRTUAL_H - 22
            pygame.draw.rect(surface, UI_PANEL_DARK, (bx - 2, by - 11, bw + 4, 24))
            pygame.draw.rect(surface, UI_BORDER, (bx - 2, by - 11, bw + 4, 24), 1)
            bt = self.assets.render_text(f"BOSS: {boss.name.upper()}", "xs", GOLD_COLOR)
            surface.blit(bt, (VIRTUAL_W // 2 - bt.get_width() // 2, by - 10))
            fill = int(bw * max(0.0, boss.hp / boss.max_hp))
            pygame.draw.rect(surface, (18, 12, 24), (bx, by + 1, bw, 9))
            pygame.draw.rect(surface, HP_COLOR, (bx + 1, by + 2, max(0, fill - 2), 7))
            pct = self.assets.render_text(f"{int(100 * boss.hp / boss.max_hp)}%", "xs", (255, 255, 255))
            surface.blit(pct, (VIRTUAL_W // 2 - pct.get_width() // 2, by + 1))
