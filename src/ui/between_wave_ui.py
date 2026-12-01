from __future__ import annotations

import pygame

from src.simulation.player import Player
from src.simulation.world import World
from src.systems.between_wave import BetweenWavePhase, BetweenWaveSession
from src.systems.shop import ShopOfferKind
from src.ui.stats_panel import StatsPanel
from src.ui.tooltip import TooltipRenderer
from src.ui.widgets import (
    HOOK_DESCRIPTIONS,
    TIER_BG_TINTS,
    TIER_COLORS,
    TIER_ROMAN,
    UIButton,
    format_stat_delta,
    stat_value_color,
)


class BetweenWaveUI:
    """Interactive mouse + keyboard UI for Crate Opening, Level Up (4 cards), and Full Shop."""

    def __init__(self) -> None:
        self._font_title = pygame.font.SysFont("consolas", 28, bold=True)
        self._font_hdr = pygame.font.SysFont("consolas", 18, bold=True)
        self._font_body = pygame.font.SysFont("consolas", 14)
        self._font_sm = pygame.font.SysFont("consolas", 13, bold=True)

        self._stats_panel = StatsPanel()
        self._tooltip = TooltipRenderer()
        self._buttons: list[UIButton] = []
        self._weapon_rects: list[tuple[pygame.Rect, int]] = []
        self._item_rects: list[tuple[pygame.Rect, str]] = []
        self._shop_card_rects: list[tuple[pygame.Rect, int]] = []
        self.selected_weapon_idx: int | None = None

    def reset_selection(self) -> None:
        self.selected_weapon_idx = None

    def draw(
        self,
        surface: pygame.Surface,
        world: World,
        session: BetweenWaveSession,
        mouse_pos: tuple[int, int],
    ) -> None:
        if not world.players:
            return
        player = world.players[0]
        self._buttons.clear()
        self._weapon_rects.clear()
        self._item_rects.clear()
        self._shop_card_rects.clear()

        # Dimmed arena background
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((12, 15, 22, 228))
        surface.blit(overlay, (0, 0))

        w = surface.get_width()
        h = surface.get_height()

        # Right-hand detailed 16+ Stats Sidebar
        sidebar_w = 270
        sidebar_rect = pygame.Rect(w - sidebar_w - 16, 16, sidebar_w, h - 32)
        self._stats_panel.draw(surface, sidebar_rect, world, player)

        main_w = w - sidebar_w - 44

        # Header bar
        currency_label = (
            f"Materials: {player.materials}  (Demon HP Shop)"
            if player.uses_hp_as_currency
            else f"Materials: {player.materials}"
        )
        hdr = self._font_hdr.render(
            f"WAVE {session.wave_number} COMPLETE   |   {currency_label}   |   "
            f"LV.{player.level}   |   Bans: {world.bans_remaining}/{world.max_bans_per_run}",
            True,
            (130, 245, 160),
        )
        surface.blit(hdr, (20, 18))

        if session.phase == BetweenWavePhase.CRATES:
            self._draw_crate_phase(surface, world, session, main_w, mouse_pos)
        elif session.phase == BetweenWavePhase.LEVEL_UP:
            self._draw_level_up_phase(surface, world, player, session, main_w, mouse_pos)
        else:
            self._draw_shop_phase(surface, world, player, session, main_w, h, mouse_pos)

        # Hover tooltips on top of everything
        self._draw_hover_tooltip(surface, world, player, session, mouse_pos)

    def _draw_crate_phase(
        self,
        surface: pygame.Surface,
        world: World,
        session: BetweenWaveSession,
        main_w: int,
        mouse_pos: tuple[int, int],
    ) -> None:
        offer = session.current_crate
        if offer is None or world.db is None or offer.item_id not in world.db.items:
            return
        idef = world.db.items[offer.item_id]

        title = self._font_title.render("ITEM FOUND IN CRATE!", True, (250, 212, 96))
        surface.blit(title, (20 + (main_w - title.get_width()) // 2, 74))

        card_w = 420
        card_h = 270
        card = pygame.Rect(20 + (main_w - card_w) // 2, 134, card_w, card_h)
        border = TIER_COLORS.get(offer.tier, (180, 185, 200))
        pygame.draw.rect(
            surface, TIER_BG_TINTS.get(offer.tier, (32, 36, 46)), card, border_radius=10
        )
        pygame.draw.rect(surface, border, card, width=3, border_radius=10)

        cy = card.y + 18
        name_surf = self._font_hdr.render(
            f"{idef.name} ({TIER_ROMAN.get(idef.tier, str(idef.tier))})", True, border
        )
        surface.blit(name_surf, (card.x + 18, cy))
        cy += 34

        for mod in idef.modifiers:
            txt = format_stat_delta(mod.stat, mod.value)
            s = self._font_body.render(txt, True, stat_value_color(mod.stat, mod.value))
            surface.blit(s, (card.x + 18, cy))
            cy += 22
        for href in idef.hooks:
            desc = HOOK_DESCRIPTIONS.get(href.hook_id, href.hook_id)
            s = self._font_body.render(f"* {desc}", True, (245, 200, 120))
            surface.blit(s, (card.x + 18, cy))
            cy += 22

        take_btn = UIButton(
            rect=pygame.Rect(card.x + 14, card.bottom - 56, 124, 40),
            label="[1] TAKE",
            action_id="crate:take",
            accent=(95, 220, 135),
        )
        rec_btn = UIButton(
            rect=pygame.Rect(card.x + 146, card.bottom - 56, 140, 40),
            label=f"[2] REC (+{offer.recycle_value})",
            action_id="crate:recycle",
            accent=(240, 180, 75),
        )
        ban_btn = UIButton(
            rect=pygame.Rect(card.x + 294, card.bottom - 56, 112, 40),
            label=f"[B] BAN ({world.bans_remaining})",
            action_id="crate:ban",
            enabled=world.bans_remaining > 0,
            accent=(245, 105, 105),
        )
        self._buttons.extend([take_btn, rec_btn, ban_btn])
        take_btn.draw(surface, self._font_sm, mouse_pos)
        rec_btn.draw(surface, self._font_sm, mouse_pos)
        ban_btn.draw(surface, self._font_sm, mouse_pos)

    def _draw_level_up_phase(
        self,
        surface: pygame.Surface,
        world: World,
        player: Player,
        session: BetweenWaveSession,
        main_w: int,
        mouse_pos: tuple[int, int],
    ) -> None:
        title = self._font_title.render(
            f"LEVEL UP!  (Remaining: {player.pending_level_ups})", True, (130, 235, 165)
        )
        surface.blit(title, (20 + (main_w - title.get_width()) // 2, 68))

        gap = 16
        card_w = (main_w - gap * 3) // 4
        card_h = 240
        start_y = 134

        for idx, opt in enumerate(session.level_up_options):
            cx = 20 + idx * (card_w + gap)
            rect = pygame.Rect(cx, start_y, card_w, card_h)
            border = TIER_COLORS.get(opt.tier, (180, 185, 200))
            pygame.draw.rect(
                surface, TIER_BG_TINTS.get(opt.tier, (32, 36, 46)), rect, border_radius=8
            )
            pygame.draw.rect(surface, border, rect, width=3, border_radius=8)

            tier_txt = self._font_sm.render(
                f"TIER {TIER_ROMAN.get(opt.tier, str(opt.tier))}", True, border
            )
            surface.blit(tier_txt, (cx + (card_w - tier_txt.get_width()) // 2, start_y + 18))

            val_txt = self._font_title.render(f"+{int(round(opt.value))}", True, (115, 240, 150))
            surface.blit(val_txt, (cx + (card_w - val_txt.get_width()) // 2, start_y + 68))

            lbl = self._font_hdr.render(opt.label, True, (240, 242, 248))
            surface.blit(lbl, (cx + (card_w - lbl.get_width()) // 2, start_y + 118))

            btn = UIButton(
                rect=pygame.Rect(cx + 14, rect.bottom - 50, card_w - 28, 36),
                label=f"[{idx + 1}] CHOOSE",
                action_id=f"lvl:{idx}",
                accent=border,
            )
            self._buttons.append(btn)
            btn.draw(surface, self._font_sm, mouse_pos)

        reroll_cost = session.level_up_reroll_cost()
        can_reroll = session.shop.can_afford(world, player, reroll_cost)
        rr_btn = UIButton(
            rect=pygame.Rect(20 + (main_w - 220) // 2, start_y + card_h + 26, 220, 42),
            label=f"[R] REROLL (-{reroll_cost})",
            action_id="lvl:reroll",
            enabled=can_reroll,
            accent=(240, 200, 90),
        )
        self._buttons.append(rr_btn)
        rr_btn.draw(surface, self._font_sm, mouse_pos)

    def _draw_shop_phase(
        self,
        surface: pygame.Surface,
        world: World,
        player: Player,
        session: BetweenWaveSession,
        main_w: int,
        screen_h: int,
        mouse_pos: tuple[int, int],
    ) -> None:
        title = self._font_title.render(
            f"SHOP  (Wave {session.wave_number})", True, (245, 212, 125)
        )
        surface.blit(title, (20, 52))

        # Top-right of main area: Reroll & Go Next Wave buttons
        rr_cost = session.shop.reroll_cost()
        rr_btn = UIButton(
            rect=pygame.Rect(20 + main_w - 375, 50, 170, 38),
            label=f"[R] REROLL (-{rr_cost})",
            action_id="shop:reroll",
            enabled=session.shop.can_afford(world, player, rr_cost),
            accent=(245, 200, 90),
        )
        go_btn = UIButton(
            rect=pygame.Rect(20 + main_w - 195, 50, 195, 38),
            label=f"[ENTER] WAVE {session.wave_number + 1} >",
            action_id="shop:next_wave",
            accent=(95, 230, 140),
            bg=(28, 52, 38),
        )
        self._buttons.extend([rr_btn, go_btn])
        rr_btn.draw(surface, self._font_sm, mouse_pos)
        go_btn.draw(surface, self._font_sm, mouse_pos)

        # 4 Shop Offer Cards
        gap = 14
        card_w = (main_w - gap * 3) // 4
        card_h = 250
        cards_y = 104

        for idx, slot in enumerate(session.shop.slots):
            cx = 20 + idx * (card_w + gap)
            rect = pygame.Rect(cx, cards_y, card_w, card_h)
            self._shop_card_rects.append((rect, idx))

            if slot.purchased or slot.banned:
                pygame.draw.rect(surface, (20, 22, 28), rect, border_radius=8)
                pygame.draw.rect(
                    surface,
                    (115, 52, 56) if slot.banned else (52, 56, 66),
                    rect,
                    width=2,
                    border_radius=8,
                )
                status_txt = "BANNED" if slot.banned else "SOLD"
                status_col = (235, 95, 95) if slot.banned else (95, 102, 118)
                sold = self._font_hdr.render(status_txt, True, status_col)
                surface.blit(
                    sold,
                    (cx + (card_w - sold.get_width()) // 2, cards_y + card_h // 2 - 12),
                )
                continue

            border = TIER_COLORS.get(slot.tier, (180, 185, 200))
            pygame.draw.rect(
                surface, TIER_BG_TINTS.get(slot.tier, (32, 36, 46)), rect, border_radius=8
            )
            pygame.draw.rect(surface, border, rect, width=2, border_radius=8)

            name, sub_lines = self._slot_summary(world, slot.kind, slot.template_id, slot.tier)
            name_s = self._font_sm.render(
                f"{name} ({TIER_ROMAN.get(slot.tier, str(slot.tier))})", True, border
            )
            surface.blit(name_s, (cx + 10, cards_y + 12))

            kind_s = self._font_body.render(slot.kind.upper(), True, (165, 175, 198))
            surface.blit(kind_s, (cx + 10, cards_y + 32))

            ly = cards_y + 58
            for text, col in sub_lines[:4]:
                line_s = self._font_body.render(text[:26], True, col)
                surface.blit(line_s, (cx + 10, ly))
                ly += 20

            affordable = session.shop.can_afford(world, player, slot.price)
            buy_btn = UIButton(
                rect=pygame.Rect(cx + 10, rect.bottom - 78, card_w - 20, 32),
                label=f"[{idx + 1}] BUY ({slot.price})",
                action_id=f"shop:buy:{idx}",
                enabled=affordable,
                accent=(95, 225, 135),
            )
            if slot.kind == ShopOfferKind.ITEM:
                half_w = (card_w - 26) // 2
                lock_btn = UIButton(
                    rect=pygame.Rect(cx + 10, rect.bottom - 40, half_w, 28),
                    label="LOCKED" if slot.locked else "LOCK",
                    action_id=f"shop:lock:{idx}",
                    accent=(250, 205, 90) if slot.locked else (115, 128, 155),
                    bg=(54, 46, 26) if slot.locked else (30, 34, 46),
                )
                ban_btn = UIButton(
                    rect=pygame.Rect(cx + 16 + half_w, rect.bottom - 40, half_w, 28),
                    label="BAN",
                    action_id=f"shop:ban:{idx}",
                    enabled=world.bans_remaining > 0,
                    accent=(240, 100, 100),
                    bg=(52, 26, 30),
                )
                self._buttons.extend([buy_btn, lock_btn, ban_btn])
                buy_btn.draw(surface, self._font_sm, mouse_pos)
                lock_btn.draw(surface, self._font_sm, mouse_pos)
                ban_btn.draw(surface, self._font_sm, mouse_pos)
            else:
                lock_btn = UIButton(
                    rect=pygame.Rect(cx + 10, rect.bottom - 40, card_w - 20, 28),
                    label="LOCKED" if slot.locked else "LOCK",
                    action_id=f"shop:lock:{idx}",
                    accent=(250, 205, 90) if slot.locked else (115, 128, 155),
                    bg=(54, 46, 26) if slot.locked else (30, 34, 46),
                )
                self._buttons.extend([buy_btn, lock_btn])
                buy_btn.draw(surface, self._font_sm, mouse_pos)
                lock_btn.draw(surface, self._font_sm, mouse_pos)

        # Equipped Weapons Strip (click to Combine / Sell)
        wpn_y = cards_y + card_h + 24
        max_slots = world.player_stats(player).weapon_slots()
        wpn_hdr = self._font_hdr.render(
            f"WEAPONS ({len(player.weapons)}/{max_slots}) — Click weapon to Combine / Sell",
            True,
            (225, 232, 244),
        )
        surface.blit(wpn_hdr, (20, wpn_y))

        slot_y = wpn_y + 28
        slot_w = 138
        slot_h = 64
        for idx in range(max(1, max_slots)):
            sx = 20 + idx * (slot_w + 10)
            if sx + slot_w > 20 + main_w:
                break
            rect = pygame.Rect(sx, slot_y, slot_w, slot_h)
            if idx < len(player.weapons):
                winst = player.weapons[idx]
                self._weapon_rects.append((rect, idx))
                selected = self.selected_weapon_idx == idx
                border = (
                    (255, 235, 110) if selected else TIER_COLORS.get(winst.tier, (180, 185, 200))
                )
                pygame.draw.rect(
                    surface, TIER_BG_TINTS.get(winst.tier, (30, 34, 44)), rect, border_radius=6
                )
                pygame.draw.rect(surface, border, rect, width=3 if selected else 2, border_radius=6)
                wname = (
                    world.db.weapons[winst.template_id].name
                    if world.db and winst.template_id in world.db.weapons
                    else winst.template_id
                )
                lbl1 = self._font_sm.render(
                    f"{wname[:12]} {TIER_ROMAN.get(winst.tier, '')}", True, border
                )
                can_comb = session.shop.find_combine_partner(player, idx) is not None
                lbl2 = self._font_body.render(
                    "CAN COMBINE!" if can_comb else f"Dmg: {int(winst.total_damage_dealt)}",
                    True,
                    (120, 245, 160) if can_comb else (175, 185, 200),
                )
                surface.blit(lbl1, (sx + 8, slot_y + 10))
                surface.blit(lbl2, (sx + 8, slot_y + 34))
            else:
                pygame.draw.rect(surface, (20, 23, 30), rect, border_radius=6)
                pygame.draw.rect(surface, (58, 64, 78), rect, width=1, border_radius=6)

        # Selected weapon Combine / Sell action bar
        action_y = slot_y + slot_h + 12
        if self.selected_weapon_idx is not None and self.selected_weapon_idx < len(player.weapons):
            sel_idx = self.selected_weapon_idx
            can_combine = session.shop.find_combine_partner(player, sel_idx) is not None
            sell_val = session.shop.weapon_sell_price(world, player.weapons[sel_idx])
            comb_btn = UIButton(
                rect=pygame.Rect(20, action_y, 200, 34),
                label="COMBINE -> TIER UP",
                action_id=f"wpn:combine:{sel_idx}",
                enabled=can_combine,
                accent=(115, 235, 165),
            )
            sell_btn = UIButton(
                rect=pygame.Rect(232, action_y, 170, 34),
                label=f"SELL (+{sell_val})",
                action_id=f"wpn:sell:{sel_idx}",
                accent=(245, 115, 115),
            )
            self._buttons.extend([comb_btn, sell_btn])
            comb_btn.draw(surface, self._font_sm, mouse_pos)
            sell_btn.draw(surface, self._font_sm, mouse_pos)

        # Owned Items compact strip
        items_y = action_y + 48
        if items_y < screen_h - 46:
            ihdr = self._font_hdr.render(f"ITEMS ({len(player.items)})", True, (205, 215, 232))
            surface.blit(ihdr, (20, items_y))
            ix = 20
            iy = items_y + 26
            counts: dict[str, int] = {}
            for it in player.items:
                counts[it.template_id] = counts.get(it.template_id, 0) + 1
            for tpl_id, cnt in counts.items():
                tier = world.db.items[tpl_id].tier if world.db and tpl_id in world.db.items else 1
                label = f"{tpl_id[:10]} x{cnt}" if cnt > 1 else tpl_id[:12]
                pill_w = 112
                if ix + pill_w > 20 + main_w:
                    ix = 20
                    iy += 30
                    if iy > screen_h - 32:
                        break
                prect = pygame.Rect(ix, iy, pill_w, 24)
                self._item_rects.append((prect, tpl_id))
                border = TIER_COLORS.get(tier, (170, 175, 190))
                pygame.draw.rect(surface, (26, 30, 42), prect, border_radius=5)
                pygame.draw.rect(surface, border, prect, width=1, border_radius=5)
                ts = self._font_body.render(label, True, (225, 230, 242))
                surface.blit(ts, (ix + 6, iy + 4))
                ix += pill_w + 8

    def _slot_summary(
        self, world: World, kind: ShopOfferKind, template_id: str, tier: int
    ) -> tuple[str, list[tuple[str, tuple[int, int, int]]]]:
        if world.db is None:
            return (template_id, [])
        if kind == ShopOfferKind.WEAPON and template_id in world.db.weapons:
            wdef = world.db.weapons[template_id]
            tstats = wdef.tiers[0]
            for t in wdef.tiers:
                if t.tier == tier:
                    tstats = t
                    break
            lines = [
                (f"Dmg: {tstats.base_damage:g} | CD: {tstats.cooldown:.2f}s", (235, 240, 248)),
                (f"Tags: {', '.join(wdef.tags)}", (155, 195, 240)),
            ]
            for mod in wdef.passive_modifiers:
                lines.append(
                    (format_stat_delta(mod.stat, mod.value), stat_value_color(mod.stat, mod.value))
                )
            return (wdef.name, lines)
        if kind == ShopOfferKind.ITEM and template_id in world.db.items:
            idef = world.db.items[template_id]
            lines = [
                (format_stat_delta(m.stat, m.value), stat_value_color(m.stat, m.value))
                for m in idef.modifiers
            ]
            for href in idef.hooks:
                lines.append((HOOK_DESCRIPTIONS.get(href.hook_id, href.hook_id), (245, 200, 120)))
            return (idef.name, lines)
        return (template_id, [])

    def _draw_hover_tooltip(
        self,
        surface: pygame.Surface,
        world: World,
        player: Player,
        session: BetweenWaveSession,
        mouse_pos: tuple[int, int],
    ) -> None:
        if world.db is None:
            return
        for rect, idx in self._weapon_rects:
            if rect.collidepoint(mouse_pos) and idx < len(player.weapons):
                winst = player.weapons[idx]
                wdef = world.db.weapons.get(winst.template_id)
                if wdef is not None:
                    self._tooltip.draw_weapon_tooltip(
                        surface, wdef, winst.tier, mouse_pos, instance=winst
                    )
                    return

        for rect, tpl_id in self._item_rects:
            if rect.collidepoint(mouse_pos) and tpl_id in world.db.items:
                owned_insts = [it for it in player.items if it.template_id == tpl_id]
                self._tooltip.draw_item_tooltip(
                    surface, world.db.items[tpl_id], mouse_pos, instances=owned_insts
                )
                return

        if session.phase == BetweenWavePhase.SHOP:
            for rect, idx in self._shop_card_rects:
                if rect.collidepoint(mouse_pos) and idx < len(session.shop.slots):
                    slot = session.shop.slots[idx]
                    if slot.purchased:
                        continue
                    if slot.kind == ShopOfferKind.WEAPON and slot.template_id in world.db.weapons:
                        self._tooltip.draw_weapon_tooltip(
                            surface, world.db.weapons[slot.template_id], slot.tier, mouse_pos
                        )
                        return
                    if slot.kind == ShopOfferKind.ITEM and slot.template_id in world.db.items:
                        self._tooltip.draw_item_tooltip(
                            surface, world.db.items[slot.template_id], mouse_pos
                        )
                        return

    def handle_click(
        self,
        pos: tuple[int, int],
        world: World,
        session: BetweenWaveSession,
    ) -> bool:
        """Process left click. Returns True when user chooses to start the next wave."""
        if not world.players:
            return False
        player = world.players[0]

        for btn in self._buttons:
            if btn.enabled and btn.rect.collidepoint(pos):
                return self._dispatch_action(btn.action_id, world, player, session)

        for rect, idx in self._weapon_rects:
            if rect.collidepoint(pos):
                self.selected_weapon_idx = None if self.selected_weapon_idx == idx else idx
                return False

        return False

    def handle_key(
        self,
        key: int,
        world: World,
        session: BetweenWaveSession,
    ) -> bool:
        """Process keyboard shortcuts. Returns True when user chooses to start the next wave."""
        if not world.players:
            return False
        player = world.players[0]

        if session.phase == BetweenWavePhase.CRATES:
            if key in (pygame.K_1, pygame.K_RETURN, pygame.K_SPACE):
                session.take_crate(world, player)
            elif key in (pygame.K_2, pygame.K_r):
                session.recycle_crate(world, player)
            elif key == pygame.K_b:
                session.ban_crate(world, player)
            return False

        if session.phase == BetweenWavePhase.LEVEL_UP:
            if key == pygame.K_1:
                session.pick_level_up(world, player, 0)
            elif key == pygame.K_2:
                session.pick_level_up(world, player, 1)
            elif key == pygame.K_3:
                session.pick_level_up(world, player, 2)
            elif key == pygame.K_4:
                session.pick_level_up(world, player, 3)
            elif key == pygame.K_r:
                session.reroll_level_up(world, player)
            return False

        # SHOP phase shortcuts
        if key in (pygame.K_RETURN, pygame.K_SPACE):
            self.selected_weapon_idx = None
            return True
        if key == pygame.K_r:
            session.shop.reroll(world, player)
        elif key == pygame.K_1:
            session.shop.buy(world, player, 0)
        elif key == pygame.K_2:
            session.shop.buy(world, player, 1)
        elif key == pygame.K_3:
            session.shop.buy(world, player, 2)
        elif key == pygame.K_4:
            session.shop.buy(world, player, 3)
        return False

    def _dispatch_action(
        self,
        action_id: str,
        world: World,
        player: Player,
        session: BetweenWaveSession,
    ) -> bool:
        if action_id == "crate:take":
            session.take_crate(world, player)
        elif action_id == "crate:recycle":
            session.recycle_crate(world, player)
        elif action_id == "crate:ban":
            session.ban_crate(world, player)
        elif action_id == "lvl:reroll":
            session.reroll_level_up(world, player)
        elif action_id.startswith("lvl:"):
            session.pick_level_up(world, player, int(action_id.split(":")[1]))
        elif action_id == "shop:reroll":
            session.shop.reroll(world, player)
        elif action_id == "shop:next_wave":
            self.selected_weapon_idx = None
            return True
        elif action_id.startswith("shop:buy:"):
            session.shop.buy(world, player, int(action_id.split(":")[2]))
        elif action_id.startswith("shop:lock:"):
            session.shop.toggle_lock(int(action_id.split(":")[2]))
        elif action_id.startswith("shop:ban:"):
            session.shop.ban_slot(world, int(action_id.split(":")[2]))
        elif action_id.startswith("wpn:combine:"):
            idx = int(action_id.split(":")[2])
            if session.shop.combine_weapon(world, player, idx):
                self.selected_weapon_idx = None
        elif action_id.startswith("wpn:sell:"):
            idx = int(action_id.split(":")[2])
            session.shop.sell_weapon(world, player, idx)
            self.selected_weapon_idx = None
        return False
