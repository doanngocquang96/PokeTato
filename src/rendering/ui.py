"""GBA/DS Pixel Art UI screens rendered on the native 480x270 canvas:
Character Select (all 18 Pokémon lines), Evolution Cutscene, Level-Up, Shop, Pause & End screens.
"""
from __future__ import annotations

import pygame

from src.config import (
    BIOME_PALETTES,
    CURSED_COLOR,
    GOLD_COLOR,
    HP_COLOR,
    MAT_COLOR,
    MOVE_SET_BONUSES,
    TIER_COLORS,
    UI_BG,
    UI_BORDER,
    UI_MUTED,
    UI_PANEL,
    UI_PANEL_DARK,
    UI_TEXT,
    VIRTUAL_H,
    VIRTUAL_W,
    XP_COLOR,
)
from src.simulation.evolution import next_evolution_info


def draw_panel(surf: pygame.Surface, rect: pygame.Rect, border=UI_BORDER, fill=UI_PANEL) -> None:
    pygame.draw.rect(surf, fill, rect)
    pygame.draw.rect(surf, border, rect, 1)


def draw_button(
    surf: pygame.Surface,
    assets,
    rect: pygame.Rect,
    label: str,
    hover: bool = False,
    fill=(42, 50, 68),
    border=UI_BORDER,
    text_col=UI_TEXT,
    size: str = "xs",
) -> None:
    col = tuple(min(255, c + 18) for c in fill) if hover else fill
    pygame.draw.rect(surf, col, rect)
    pygame.draw.rect(surf, GOLD_COLOR if hover else border, rect, 1)
    t = assets.render_text(label, size, text_col)
    surf.blit(t, (rect.centerx - t.get_width() // 2, rect.centery - t.get_height() // 2))


def wrap_text(assets, text: str, max_w: int, size: str = "xs") -> list[str]:
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for w in words:
        test = f"{cur} {w}".strip()
        if assets.render_text(test, size, shadow=False).get_width() <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


class UIRenderer:
    def __init__(self, assets) -> None:
        self.assets = assets
        self.click_targets: list[tuple[pygame.Rect, str, object]] = []

    def clear_targets(self) -> None:
        self.click_targets.clear()

    def register(self, rect: pygame.Rect, action: str, payload=None) -> None:
        self.click_targets.append((rect, action, payload))

    def hit_test(self, pos: tuple[int, int]) -> tuple[str, object] | None:
        for rect, action, payload in reversed(self.click_targets):
            if rect.collidepoint(pos):
                return action, payload
        return None

    # ------------------------------------------------------------------
    # 1. CHARACTER & BIOME SELECT (ALL 18 POKÉMON LINES + GBA PORTRAITS)
    # ------------------------------------------------------------------
    def draw_char_select(
        self,
        surf: pygame.Surface,
        selected_idx: int,
        biome_id: str,
        mouse: tuple[int, int],
        anim_t: float,
    ) -> None:
        self.clear_targets()
        surf.fill(UI_BG)

        # Header
        title = self.assets.render_text("POKEMON x BROTATO · CHON POKEMON (18 DONG)", "sm", GOLD_COLOR)
        surf.blit(title, (10, 7))
        sub = self.assets.render_text("GBA/DS 480x270 · Tien hoa moi 10 Cap (Lv1 -> Lv10 -> Lv20)", "xs", UI_MUTED)
        surf.blit(sub, (10, 20))

        # Left 6x3 Grid of ALL 18 Pokémon Real 40x40 GBA Portraits (drawn at 34x34 crisp boxes)
        grid_x, grid_y = 10, 35
        cell_w, cell_h = 42, 42
        for idx, line in enumerate(self.assets.pokemon_lines):
            r = idx // 6
            c = idx % 6
            rect = pygame.Rect(grid_x + c * (cell_w + 3), grid_y + r * (cell_h + 4), cell_w, cell_h)
            self.register(rect, "select_char", idx)
            sel = idx == selected_idx
            hov = rect.collidepoint(mouse)
            draw_panel(surf, rect, GOLD_COLOR if sel else (TIER_COLORS[2] if hov else UI_BORDER), UI_PANEL_DARK)
            base_pid = line["stages"][0]["pid"]
            port = self.assets.get_pokemon(base_pid).portrait
            surf.blit(port, (rect.x + 1, rect.y + 1))

        # Bottom-Left Biome Selector (3 Biomes)
        blabel = self.assets.render_text("CHON BAN DO (BIOME):", "xs", UI_MUTED)
        surf.blit(blabel, (10, 179))
        biomes = [("crash_zone", "Crash Zone"), ("the_abyss", "The Abyss"), ("the_jungle", "The Jungle")]
        for i, (bid, bname) in enumerate(biomes):
            brect = pygame.Rect(10 + i * 89, 192, 85, 22)
            self.register(brect, "select_biome", bid)
            active = bid == biome_id
            draw_button(
                surf,
                self.assets,
                brect,
                bname,
                hover=brect.collidepoint(mouse),
                fill=(46, 90, 62) if active else UI_PANEL,
                border=GOLD_COLOR if active else UI_BORDER,
                text_col=GOLD_COLOR if active else UI_TEXT,
            )

        # Controls guide bottom-left
        ctrl = self.assets.render_text("WASD/Mui ten: Di chuyen · Tu dong ban · F11: Full", "xs", UI_MUTED)
        surf.blit(ctrl, (10, 224))
        ctrl2 = self.assets.render_text("Phim test: F5 (+5 Level Tien hoa) · F6 (Boss W20)", "xs", (120, 170, 210))
        surf.blit(ctrl2, (10, 238))

        # Right Preview Panel for Selected Pokémon Line
        line = self.assets.pokemon_lines[selected_idx]
        panel = pygame.Rect(282, 35, 188, 224)
        draw_panel(surf, panel, UI_BORDER, UI_PANEL)

        ln_title = self.assets.render_text(line["label"].upper(), "xs", GOLD_COLOR)
        surf.blit(ln_title, (panel.x + 7, panel.y + 6))

        # Show ALL Evolution Stages animated LIVE (Lv 1 -> Lv 10 -> Lv 20, including Gardevoir/Gallade!)
        stages = line["stages"]
        n_st = len(stages)
        step_w = (panel.w - 10) // n_st
        for si, st in enumerate(stages):
            cx = panel.x + 5 + si * step_w + step_w // 2
            cy = panel.y + 44
            pygame.draw.ellipse(surf, (16, 18, 26), (cx - 10, cy + 12, 20, 5))
            pset = self.assets.get_pokemon(st["pid"])
            fr = pset.get_frame(0, int(anim_t * 5.0))
            surf.blit(fr, (cx - fr.get_width() // 2, cy - fr.get_height() // 2))
            lv_t = self.assets.render_text(f"Lv{st['min_level']}", "xs", GOLD_COLOR)
            surf.blit(lv_t, (cx - lv_t.get_width() // 2, panel.y + 19))
            nm_t = self.assets.render_text(st["name"][:11], "xs", UI_TEXT)
            surf.blit(nm_t, (cx - nm_t.get_width() // 2, panel.y + 64))

        # Starting Move + Slots
        mv_data = self.assets.moves_by_id.get(line["default_move"], self.assets.moves_list[0])
        pygame.draw.line(surf, UI_BORDER, (panel.x + 6, panel.y + 78), (panel.right - 6, panel.y + 78))
        orb = self.assets.pixel_art.get_orb(mv_data.get("icon", "fire"), 1)
        surf.blit(orb, (panel.x + 8, panel.y + 84))
        mt = self.assets.render_text(f"Chieu khoi dau: {mv_data['name']}", "xs", TIER_COLORS[2])
        surf.blit(mt, (panel.x + 27, panel.y + 87))

        # Evolution Passives (Lv 1 / Lv 10 / Lv 20)
        y_cur = panel.y + 105
        for st in stages[:3]:
            prefix = f"Lv{st['min_level']}: "
            lines_txt = wrap_text(self.assets, prefix + st["passive"], panel.w - 14, "xs")
            for lt in lines_txt[:2]:
                ts = self.assets.render_text(lt, "xs", UI_TEXT if st["stage"] == 3 else UI_MUTED)
                surf.blit(ts, (panel.x + 7, y_cur))
                y_cur += 11
            y_cur += 2

        # PLAY button
        play_rect = pygame.Rect(panel.x + 12, panel.bottom - 30, panel.w - 24, 24)
        self.register(play_rect, "start_run", None)
        draw_button(
            surf,
            self.assets,
            play_rect,
            "BAT DAU CHIEN DAU (ENTER)",
            hover=play_rect.collidepoint(mouse),
            fill=(30, 122, 64),
            border=(74, 222, 128),
            text_col=(255, 255, 255),
            size="xs",
        )

    # ------------------------------------------------------------------
    # 2. EVOLUTION CUTSCENE OVERLAY (Lv 10 / Lv 20)
    # ------------------------------------------------------------------
    def draw_evolution_overlay(
        self,
        surf: pygame.Surface,
        old_stage: dict,
        new_stage: dict,
        anim_t: float,
        mouse: tuple[int, int],
    ) -> None:
        self.clear_targets()
        dim = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
        dim.fill((10, 12, 20, 215))
        surf.blit(dim, (0, 0))

        box = pygame.Rect(70, 34, 340, 202)
        draw_panel(surf, box, GOLD_COLOR, UI_PANEL)

        hdr = self.assets.render_text("TIEN HOA THANH CONG!", "md", GOLD_COLOR)
        surf.blit(hdr, (box.centerx - hdr.get_width() // 2, box.y + 10))

        sub = self.assets.render_text(f"{old_stage['name'].upper()}  --->  {new_stage['name'].upper()}", "sm", (255, 255, 255))
        surf.blit(sub, (box.centerx - sub.get_width() // 2, box.y + 30))

        # Old Portrait + Sprite -> Arrow -> New Portrait + Sprite
        old_p = self.assets.get_pokemon(old_stage["pid"])
        new_p = self.assets.get_pokemon(new_stage["pid"])

        # Left (Old)
        surf.blit(old_p.portrait, (box.x + 36, box.y + 52))
        pygame.draw.rect(surf, UI_BORDER, (box.x + 36, box.y + 52, 40, 40), 1)
        of = old_p.get_frame(0, int(anim_t * 4))
        surf.blit(of, (box.x + 102 - of.get_width() // 2, box.y + 72 - of.get_height() // 2))

        arr = self.assets.render_text(">>>", "md", GOLD_COLOR)
        surf.blit(arr, (box.centerx - arr.get_width() // 2, box.y + 64))

        # Right (New with glowing gold frame!)
        pygame.draw.rect(surf, GOLD_COLOR, (box.right - 78, box.y + 50, 44, 44), 2)
        surf.blit(new_p.portrait, (box.right - 76, box.y + 52))
        nf = new_p.get_frame(0, int(anim_t * 6))
        surf.blit(nf, (box.right - 106 - nf.get_width() // 2, box.y + 72 - nf.get_height() // 2))

        # New Passive & Stat Summary
        p_lines = wrap_text(self.assets, f"Noi tai moi: {new_stage['passive']}", box.w - 28, "xs")
        yy = box.y + 108
        for ltxt in p_lines[:2]:
            ts = self.assets.render_text(ltxt, "xs", (74, 222, 128))
            surf.blit(ts, (box.centerx - ts.get_width() // 2, yy))
            yy += 12

        if new_stage.get("move_slots", 6) > old_stage.get("move_slots", 6):
            sl_t = self.assets.render_text(f"MO KHOA {new_stage['move_slots']} O CHIEU THUC!", "sm", GOLD_COLOR)
            surf.blit(sl_t, (box.centerx - sl_t.get_width() // 2, yy + 4))
            yy += 18

        stats_str = "  ".join(f"+{v} {k.replace('_', ' ')}" for k, v in list(new_stage.get("stats", {}).items())[:4])
        st_t = self.assets.render_text(stats_str, "xs", TIER_COLORS[2])
        surf.blit(st_t, (box.centerx - st_t.get_width() // 2, yy + 4))

        btn = pygame.Rect(box.centerx - 64, box.bottom - 30, 128, 22)
        self.register(btn, "close_evo", None)
        draw_button(surf, self.assets, btn, "TIEP TUC (SPACE)", btn.collidepoint(mouse), (30, 122, 64), (74, 222, 128))

    # ------------------------------------------------------------------
    # 3. LEVEL-UP 4-CARD UPGRADE SCREEN
    # ------------------------------------------------------------------
    def draw_level_up(self, surf: pygame.Surface, sim, shop, mouse: tuple[int, int]) -> None:
        self.clear_targets()
        surf.fill(UI_BG)
        hdr = self.assets.render_text(f"LEN CAP! (LV.{sim.player.level}) · CHON 1 NANG CAP", "md", GOLD_COLOR)
        surf.blit(hdr, (VIRTUAL_W // 2 - hdr.get_width() // 2, 18))

        cw, ch = 104, 138
        gap = 10
        start_x = (VIRTUAL_W - (cw * 4 + gap * 3)) // 2
        for i, card in enumerate(shop.level_cards):
            rect = pygame.Rect(start_x + i * (cw + gap), 60, cw, ch)
            self.register(rect, "pick_level", i)
            col = TIER_COLORS.get(card.tier, TIER_COLORS[1])
            hov = rect.collidepoint(mouse)
            draw_panel(surf, rect, GOLD_COLOR if hov else col, (40, 48, 66) if hov else UI_PANEL)
            tt = self.assets.render_text(f"TIER {card.tier}", "xs", col)
            surf.blit(tt, (rect.centerx - tt.get_width() // 2, rect.y + 10))
            val = self.assets.render_text(f"+{card.value}", "lg", (74, 222, 128))
            surf.blit(val, (rect.centerx - val.get_width() // 2, rect.y + 44))
            lb = self.assets.render_text(card.label, "xs", UI_TEXT)
            surf.blit(lb, (rect.centerx - lb.get_width() // 2, rect.y + 76))
            btn = pygame.Rect(rect.x + 12, rect.bottom - 26, rect.w - 24, 18)
            draw_button(surf, self.assets, btn, "CHON", hov, (30, 110, 62), col)

    # ------------------------------------------------------------------
    # 4. BETWEEN-WAVE SHOP UI (MATCHING APPROVED GBA/DS MOCKUP!)
    # ------------------------------------------------------------------
    def draw_shop(self, surf: pygame.Surface, sim, shop, mouse: tuple[int, int], status_msg: str) -> None:
        self.clear_targets()
        surf.fill(UI_BG)
        p = sim.player

        # Top Bar
        hdr = self.assets.render_text(f"SHOP (WAVE {sim.wave})", "sm", UI_TEXT)
        surf.blit(hdr, (8, 7))
        surf.blit(self.assets.pixel_art.props["gem"], (122, 8))
        mt = self.assets.render_text(f"{p.materials}", "sm", MAT_COLOR)
        surf.blit(mt, (132, 6))

        rr_rect = pygame.Rect(184, 4, 86, 17)
        self.register(rr_rect, "reroll", None)
        draw_button(surf, self.assets, rr_rect, f"Reroll ({shop.reroll_cost()})", rr_rect.collidepoint(mouse))

        if status_msg:
            sm = self.assets.render_text(status_msg, "xs", GOLD_COLOR)
            surf.blit(sm, (8, 22))

        # 4 Shop Cards (x: 8..348)
        cw, ch = 82, 134
        gap = 5
        for i, card in enumerate(shop.cards):
            rect = pygame.Rect(8 + i * (cw + gap), 34, cw, ch)
            border = CURSED_COLOR if card.cursed else TIER_COLORS.get(card.tier, TIER_COLORS[1])
            draw_panel(surf, rect, border if not card.sold else (48, 54, 66), UI_PANEL_DARK if card.sold else UI_PANEL)
            if card.sold:
                sd = self.assets.render_text("DA MUA", "xs", UI_MUTED)
                surf.blit(sd, (rect.centerx - sd.get_width() // 2, rect.centery - 5))
                continue

            # Tier / Cursed Badge
            t_lbl = "SHADOW" if card.cursed else f"TIER {card.tier}"
            ts = self.assets.render_text(t_lbl, "xs", border)
            surf.blit(ts, (rect.centerx - ts.get_width() // 2, rect.y + 4))

            nm = self.assets.render_text(card.data["name"][:12], "xs", UI_TEXT)
            surf.blit(nm, (rect.centerx - nm.get_width() // 2, rect.y + 15))

            # Icon box
            ibox = pygame.Rect(rect.centerx - 13, rect.y + 27, 26, 26)
            draw_panel(surf, ibox, border, UI_PANEL_DARK)
            if card.kind == "move":
                orb = self.assets.pixel_art.get_orb(card.data.get("icon", "fire"), card.tier, card.cursed)
                surf.blit(orb, (ibox.centerx - orb.get_width() // 2, ibox.centery - orb.get_height() // 2))
                short_tag = {"rock_steel": "Rock", "ghost_dark": "Ghost", "trap": "Trap", "fighting": "Fight", "electric": "Elec", "psychic": "Psy"}
                tags_s = " / ".join(short_tag.get(t, t.capitalize()) for t in card.data.get("tags", [])[:2])
                tg = self.assets.render_text(tags_s, "xs", TIER_COLORS[2])
                surf.blit(tg, (rect.centerx - tg.get_width() // 2, rect.y + 56))
                dmg = card.data["tiers"][str(card.tier)]["dmg"]
                cd = card.data["tiers"][str(card.tier)]["cd"]
                info = self.assets.render_text(f"DMG {dmg} · {cd}s", "xs", UI_MUTED)
                surf.blit(info, (rect.centerx - info.get_width() // 2, rect.y + 68))
            else:
                pygame.draw.rect(surf, tuple(card.data.get("color", (120, 180, 240))), (ibox.x + 5, ibox.y + 5, 16, 16))
                dlines = wrap_text(self.assets, card.data["desc"], rect.w - 8, "xs")
                for li, dl in enumerate(dlines[:3]):
                    dt = self.assets.render_text(dl, "xs", UI_MUTED)
                    surf.blit(dt, (rect.x + 4, rect.y + 56 + li * 10))

            # Lock & Ban mini buttons
            l_rect = pygame.Rect(rect.x + 4, rect.bottom - 38, 36, 14)
            self.register(l_rect, "lock", i)
            draw_button(surf, self.assets, l_rect, "LOCK" if not card.locked else "LOCKED", l_rect.collidepoint(mouse), (80, 62, 24) if card.locked else UI_PANEL_DARK)

            b_rect = pygame.Rect(rect.right - 36, rect.bottom - 38, 32, 14)
            self.register(b_rect, "ban", i)
            draw_button(surf, self.assets, b_rect, f"BAN", b_rect.collidepoint(mouse), (88, 28, 36), HP_COLOR if shop.bans_left > 0 else UI_MUTED)

            # Buy Button
            buy_rect = pygame.Rect(rect.x + 4, rect.bottom - 20, rect.w - 8, 16)
            self.register(buy_rect, "buy", i)
            can = p.materials >= card.price
            draw_button(
                surf,
                self.assets,
                buy_rect,
                f"MUA ({card.price})",
                buy_rect.collidepoint(mouse) and can,
                (30, 122, 64) if can else (52, 42, 46),
                (74, 222, 128) if can else UI_MUTED,
            )

        # Bottom-Left: Equipped Move Orbs (Click=Combine, Right-Click=Sell) + Set Bonuses
        eq_panel = pygame.Rect(8, 174, 343, 88)
        draw_panel(surf, eq_panel, UI_BORDER, UI_PANEL)
        et = self.assets.render_text(f"CHIEU THUC ({len(p.moves)}/{p.move_slots}) · Trai:Ghep  Phai:Ban", "xs", UI_MUTED)
        surf.blit(et, (eq_panel.x + 6, eq_panel.y + 4))

        for idx in range(p.move_slots):
            sx = eq_panel.x + 6 + idx * 30
            sy = eq_panel.y + 18
            srect = pygame.Rect(sx, sy, 26, 26)
            self.register(srect, "move_slot", idx)
            if idx < len(p.moves):
                mv = p.moves[idx]
                bc = CURSED_COLOR if mv.cursed else TIER_COLORS.get(mv.tier, TIER_COLORS[1])
                draw_panel(surf, srect, GOLD_COLOR if srect.collidepoint(mouse) else bc, UI_PANEL_DARK)
                orb = self.assets.pixel_art.get_orb(mv.data.get("icon", "fire"), mv.tier, mv.cursed)
                surf.blit(orb, (srect.centerx - orb.get_width() // 2, srect.centery - orb.get_height() // 2 - 2))
                tt = self.assets.render_text(f"T{mv.tier}", "xs", bc)
                surf.blit(tt, (srect.x + 2, srect.bottom - 9))
            else:
                draw_panel(surf, srect, (56, 64, 80), UI_PANEL_DARK)

        # Active Move Set Bonuses row
        bx = eq_panel.x + 6
        by = eq_panel.y + 52
        for tag, cnt in sorted(sim.set_counts.items(), key=lambda kv: -kv[1])[:5]:
            meta = MOVE_SET_BONUSES.get(tag)
            if not meta:
                continue
            pill = f"{meta['label']} {cnt}/6"
            col = meta["color"] if cnt >= 2 else UI_MUTED
            ts = self.assets.render_text(pill, "xs", col)
            pw = ts.get_width() + 8
            pygame.draw.rect(surf, UI_PANEL_DARK, (bx, by, pw, 13))
            pygame.draw.rect(surf, col, (bx, by, pw, 13), 1)
            surf.blit(ts, (bx + 4, by + 2))
            bx += pw + 4

        bans_t = self.assets.render_text(f"Luot Ban con lai: {shop.bans_left}  |  Vat pham: {len(p.items)}", "xs", UI_MUTED)
        surf.blit(bans_t, (eq_panel.x + 6, eq_panel.bottom - 14))

        # Right Sidebar: Authentic 40x40 GBA Portrait + Next Evo Bar + Stats + GO Button
        side = pygame.Rect(357, 4, 117, 258)
        draw_panel(surf, side, UI_BORDER, UI_PANEL)
        pset = self.assets.get_pokemon(p.pid)
        surf.blit(pset.portrait, (side.x + 6, side.y + 6))
        pygame.draw.rect(surf, GOLD_COLOR, (side.x + 6, side.y + 6, 40, 40), 1)

        nt = self.assets.render_text(p.name[:10], "xs", UI_TEXT)
        surf.blit(nt, (side.x + 50, side.y + 8))
        lt = self.assets.render_text(f"LV.{p.level}", "xs", GOLD_COLOR)
        surf.blit(lt, (side.x + 50, side.y + 20))

        req_lv, next_nm = next_evolution_info(p.line_data, p.stage_data)
        evo_lbl = f"Evo Lv{req_lv}" if req_lv else "MAX EVO"
        ev_t = self.assets.render_text(evo_lbl, "xs", TIER_COLORS[2] if req_lv else GOLD_COLOR)
        surf.blit(ev_t, (side.x + 50, side.y + 33))

        # Progress bar to Next Evo
        if req_lv:
            prev_lv = p.stage_data["min_level"]
            frac = max(0.0, min(1.0, (p.level - prev_lv) / max(1, req_lv - prev_lv)))
            pygame.draw.rect(surf, UI_PANEL_DARK, (side.x + 6, side.y + 50, side.w - 12, 6))
            pygame.draw.rect(surf, GOLD_COLOR, (side.x + 7, side.y + 51, int((side.w - 14) * frac), 4))
            nt2 = self.assets.render_text(f"-> {next_nm[:14]}", "xs", UI_MUTED)
            surf.blit(nt2, (side.x + 6, side.y + 58))

        # Stat rows
        st = sim.stats
        rows = [
            ("Max HP", st.max_hp),
            ("HP Regen", st.hp_regen),
            ("Life Steal", f"{st.life_steal}%"),
            ("% Damage", f"{st.damage_pct}%"),
            ("Melee", st.melee_damage),
            ("Ranged", st.ranged_damage),
            ("Elemental", st.elemental_damage),
            ("Atk Speed", f"{st.attack_speed}%"),
            ("Crit", f"{st.crit_chance}%"),
            ("Engineer", st.engineering),
            ("Armor", st.armor),
            ("Dodge", f"{st.dodge}%"),
            ("Speed", f"{st.speed}%"),
            ("Luck", st.luck),
            ("Harvest", st.harvesting),
        ]
        sy = side.y + 72
        for k, v in rows:
            kt = self.assets.render_text(k, "xs", UI_MUTED)
            vt = self.assets.render_text(str(v), "xs", (74, 222, 128) if str(v) not in ("0", "0%") else UI_TEXT)
            surf.blit(kt, (side.x + 6, sy))
            surf.blit(vt, (side.right - vt.get_width() - 6, sy))
            sy += 10

        go_rect = pygame.Rect(side.x + 6, side.bottom - 26, side.w - 12, 20)
        self.register(go_rect, "next_wave", None)
        draw_button(
            surf,
            self.assets,
            go_rect,
            f"GO (WAVE {sim.wave + 1})",
            go_rect.collidepoint(mouse),
            (30, 128, 66),
            (74, 222, 128),
            (255, 255, 255),
        )

    # ------------------------------------------------------------------
    # 5. PAUSE / VICTORY / GAME OVER OVERLAYS
    # ------------------------------------------------------------------
    def draw_modal(self, surf: pygame.Surface, title: str, subtitle: str, buttons: list[tuple[str, str]], mouse: tuple[int, int]) -> None:
        self.clear_targets()
        dim = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
        dim.fill((10, 12, 20, 195))
        surf.blit(dim, (0, 0))
        box = pygame.Rect(110, 72, 260, 126)
        draw_panel(surf, box, GOLD_COLOR, UI_PANEL)
        t = self.assets.render_text(title, "md", GOLD_COLOR)
        surf.blit(t, (box.centerx - t.get_width() // 2, box.y + 14))
        s = self.assets.render_text(subtitle, "xs", UI_TEXT)
        surf.blit(s, (box.centerx - s.get_width() // 2, box.y + 38))

        bw = 104
        gap = 12
        total_w = len(buttons) * bw + (len(buttons) - 1) * gap
        sx = box.centerx - total_w // 2
        for i, (lbl, act) in enumerate(buttons):
            r = pygame.Rect(sx + i * (bw + gap), box.bottom - 38, bw, 22)
            self.register(r, act, None)
            draw_button(surf, self.assets, r, lbl, r.collidepoint(mouse), (32, 118, 64) if i == 0 else UI_PANEL_DARK)
