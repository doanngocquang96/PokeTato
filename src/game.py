"""Main fixed-timestep game controller with 480x270 nearest-neighbor integer scaling."""
from __future__ import annotations

import pygame

from src.config import DEFAULT_SCALE, FIXED_DT, FPS, VIRTUAL_H, VIRTUAL_W
from src.core.asset_loader import AssetManager
from src.rendering.renderer import ArenaRenderer
from src.rendering.ui import UIRenderer
from src.simulation.combat import ArenaSimulation
from src.simulation.shop import ShopSystem


class PokemonBrotatoGame:
    def __init__(self, headless: bool = False) -> None:
        pygame.init()
        pygame.display.set_caption("Pokemon x Brotato · GBA/DS Pixel Edition (480x270)")
        self.headless = headless
        self.fullscreen = False
        self.scale = DEFAULT_SCALE
        flags = pygame.HIDDEN if headless else pygame.RESIZABLE
        self.window = pygame.display.set_mode((VIRTUAL_W * self.scale, VIRTUAL_H * self.scale), flags)
        self.virtual = pygame.Surface((VIRTUAL_W, VIRTUAL_H))
        self.clock = pygame.time.Clock()

        self.assets = AssetManager()
        self.assets.preload_portraits()
        self.renderer = ArenaRenderer(self.assets)
        self.ui = UIRenderer(self.assets)

        self.state = "char_select"  # char_select, playing, evolution, level_up, shop, paused, victory, game_over
        self.selected_char_idx = 0
        self.selected_biome = "crash_zone"
        self.sim: ArenaSimulation | None = None
        self.shop: ShopSystem | None = None
        self.status_msg = ""
        self.anim_t = 0.0
        self.running = True
        self._after_evo_state = "shop"

    def _window_to_virtual(self, pos: tuple[int, int]) -> tuple[int, int]:
        ww, wh = self.window.get_size()
        vx = int(pos[0] * VIRTUAL_W / max(1, ww))
        vy = int(pos[1] * VIRTUAL_H / max(1, wh))
        return vx, vy

    def _toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode((VIRTUAL_W * self.scale, VIRTUAL_H * self.scale), pygame.RESIZABLE)

    def start_new_run(self) -> None:
        line = self.assets.pokemon_lines[self.selected_char_idx]
        self.sim = ArenaSimulation(self.assets, line, self.selected_biome)
        self.shop = ShopSystem(self.sim)
        self.status_msg = ""
        self.state = "playing"

    def _enter_between_wave(self) -> None:
        assert self.sim is not None and self.shop is not None
        # Victory prompt after clearing Wave 20!
        if self.sim.wave == 20:
            self.state = "victory"
            return
        if self.sim.player.pending_evolution is not None:
            self._after_evo_state = "level_up" if self.sim.player.pending_levels > 0 else "shop"
            self.state = "evolution"
            return
        if self.sim.player.pending_levels > 0:
            self.shop.roll_level_upgrades()
            self.state = "level_up"
            return
        self.shop.enter_shop()
        self.status_msg = ""
        self.state = "shop"

    def handle_events(self) -> None:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
                return
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_F11:
                    self._toggle_fullscreen()
                elif ev.key == pygame.K_ESCAPE:
                    if self.state == "playing":
                        self.state = "paused"
                    elif self.state == "paused":
                        self.state = "playing"
                elif self.state == "char_select" and ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.start_new_run()
                elif self.state == "evolution" and ev.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self._finish_evolution_overlay()
                elif self.state == "playing" and self.sim is not None:
                    # Quick QA/Test Hotkeys for testing Evolution (F5) & Wave 20 Boss (F6)
                    if ev.key == pygame.K_F5:
                        for _ in range(5):
                            self.sim.level_up_player()
                    elif ev.key == pygame.K_F6:
                        self.sim.start_wave(20)
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button in (1, 3):
                vpos = self._window_to_virtual(ev.pos)
                hit = self.ui.hit_test(vpos)
                if hit:
                    self._handle_ui_action(hit[0], hit[1], right_click=(ev.button == 3))

    def _finish_evolution_overlay(self) -> None:
        assert self.sim is not None and self.shop is not None
        self.sim.player.pending_evolution = None
        if self._after_evo_state == "level_up" and self.sim.player.pending_levels > 0:
            self.shop.roll_level_upgrades()
            self.state = "level_up"
        else:
            self.shop.enter_shop()
            self.state = "shop"

    def _handle_ui_action(self, action: str, payload, right_click: bool = False) -> None:
        if action == "select_char":
            self.selected_char_idx = int(payload)
        elif action == "select_biome":
            self.selected_biome = str(payload)
        elif action == "start_run":
            self.start_new_run()
        elif action == "close_evo":
            self._finish_evolution_overlay()
        elif action == "pick_level" and self.shop and self.sim:
            self.shop.pick_level_upgrade(int(payload))
            if self.sim.player.pending_levels > 0:
                self.shop.roll_level_upgrades()
            else:
                self.shop.enter_shop()
                self.state = "shop"
        elif action == "reroll" and self.shop:
            if not self.shop.reroll_shop():
                self.status_msg = "Khong du vat lieu de Reroll!"
            else:
                self.status_msg = ""
        elif action == "lock" and self.shop:
            self.shop.toggle_lock(int(payload))
        elif action == "ban" and self.shop:
            if self.shop.ban_card(int(payload)):
                self.status_msg = "Da cam vat pham khoi Shop!"
        elif action == "buy" and self.shop and self.sim:
            ok, msg = self.shop.buy_card(int(payload))
            self.status_msg = msg
            if ok and self.sim.player.pending_evolution is not None:
                self._after_evo_state = "shop"
                self.state = "evolution"
        elif action == "move_slot" and self.shop:
            self.status_msg = self.shop.combine_or_sell_move(int(payload), sell=right_click)
        elif action == "next_wave" and self.sim:
            self.sim.start_wave(self.sim.wave + 1)
            self.state = "playing"
        elif action == "resume":
            self.state = "playing"
        elif action == "continue_endless" and self.sim and self.shop:
            self.shop.enter_shop()
            self.state = "shop"
        elif action == "to_menu":
            self.state = "char_select"

    def step(self, dt: float) -> None:
        self.anim_t += dt
        if self.state == "playing" and self.sim is not None:
            keys = pygame.key.get_pressed()
            mx = (1.0 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0.0) - (
                1.0 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0.0
            )
            my = (1.0 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0.0) - (
                1.0 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0.0
            )
            res = self.sim.update(dt, mx, my)
            if res == "wave_clear":
                self._enter_between_wave()
            elif res == "dead":
                self.state = "game_over"

    def render(self) -> None:
        vmouse = self._window_to_virtual(pygame.mouse.get_pos())
        if self.state == "char_select":
            self.ui.draw_char_select(self.virtual, self.selected_char_idx, self.selected_biome, vmouse, self.anim_t)
        elif self.state == "playing" and self.sim:
            self.ui.clear_targets()
            self.renderer.draw(self.virtual, self.sim)
        elif self.state == "evolution" and self.sim and self.sim.player.pending_evolution:
            self.renderer.draw(self.virtual, self.sim)
            old_st, new_st = self.sim.player.pending_evolution
            self.ui.draw_evolution_overlay(self.virtual, old_st, new_st, self.anim_t, vmouse)
        elif self.state == "level_up" and self.sim and self.shop:
            self.ui.draw_level_up(self.virtual, self.sim, self.shop, vmouse)
        elif self.state == "shop" and self.sim and self.shop:
            self.ui.draw_shop(self.virtual, self.sim, self.shop, vmouse, self.status_msg)
        elif self.state == "paused" and self.sim:
            self.renderer.draw(self.virtual, self.sim)
            self.ui.draw_modal(self.virtual, "TAM DUNG", f"Wave {self.sim.wave} · {self.sim.player.name} Lv.{self.sim.player.level}", [("TIEP TUC", "resume"), ("VE MENU", "to_menu")], vmouse)
        elif self.state == "victory" and self.sim:
            self.renderer.draw(self.virtual, self.sim)
            self.ui.draw_modal(self.virtual, "CHIEN THANG WAVE 20!", f"{self.sim.player.name} Lv.{self.sim.player.level} · Kills: {self.sim.total_kills}", [("ENDLESS (W21)", "continue_endless"), ("VE MENU", "to_menu")], vmouse)
        elif self.state == "game_over" and self.sim:
            self.renderer.draw(self.virtual, self.sim)
            self.ui.draw_modal(self.virtual, "THAT BAI!", f"Dung chan o Wave {self.sim.wave} · Kills: {self.sim.total_kills}", [("CHOI LAI", "start_run"), ("VE MENU", "to_menu")], vmouse)

        # Crisp nearest-neighbor scale to window (preserves razor-sharp 480x270 GBA/DS pixel grid!)
        scaled = pygame.transform.scale(self.virtual, self.window.get_size())
        self.window.blit(scaled, (0, 0))
        pygame.display.flip()

    def run(self) -> None:
        accum = 0.0
        while self.running:
            frame_dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            self.handle_events()
            accum += frame_dt
            while accum >= FIXED_DT:
                self.step(FIXED_DT)
                accum -= FIXED_DT
            self.render()
        pygame.quit()
