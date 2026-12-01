from __future__ import annotations

import math

import pygame

from src.engine.camera import Camera2D
from src.simulation.entities import ChargerPhase, Enemy, ProjectileOwner, StructureKind
from src.simulation.instances import WeaponInstance
from src.simulation.player import Player
from src.simulation.stats import StatId
from src.simulation.world import BASE_PICKUP_RANGE, World
from src.systems.data_loader import EnemyBehavior, WeaponAttackKind
from src.ui.widgets import TIER_COLORS


class WorldRenderer:
    """Renders arena, trees, structures, telegraphs, enemies, players, weapons, bullets, & VFX."""

    def __init__(self) -> None:
        self.show_debug_gizmos: bool = False
        self._dmg_font = pygame.font.SysFont("consolas", 16, bold=True)
        self._crit_font = pygame.font.SysFont("consolas", 20, bold=True)
        self._text_cache: dict[tuple[str, tuple[int, int, int], bool], pygame.Surface] = {}

    def toggle_debug_gizmos(self) -> None:
        self.show_debug_gizmos = not self.show_debug_gizmos

    def _get_text_surface(
        self, text: str, color: tuple[int, int, int], is_crit: bool
    ) -> pygame.Surface:
        key = (text, color, is_crit)
        surf = self._text_cache.get(key)
        if surf is None:
            if len(self._text_cache) > 512:
                self._text_cache.clear()
            font = self._crit_font if is_crit else self._dmg_font
            surf = font.render(text, True, color)
            self._text_cache[key] = surf
        return surf

    def draw(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        surface.fill((16, 19, 27))
        self._draw_arena(surface, world, camera)

        if self.show_debug_gizmos:
            self._draw_spatial_grid(surface, world, camera)

        self._draw_telegraphs(surface, world, camera)
        self._draw_trees(surface, world, camera)
        self._draw_structures(surface, world, camera)
        self._draw_materials(surface, world, camera)
        self._draw_consumables_and_crates(surface, world, camera)
        self._draw_enemies(surface, world, camera)
        self._draw_players_and_weapons(surface, world, camera)
        self._draw_projectiles(surface, world, camera)
        self._draw_explosions(surface, world, camera)
        self._draw_damage_numbers(surface, world, camera)

    def _draw_arena(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        tl_x, tl_y = camera.world_to_screen(0.0, 0.0)
        rect = pygame.Rect(int(tl_x), int(tl_y), int(world.arena.width), int(world.arena.height))
        pygame.draw.rect(surface, (36, 41, 52), rect)

        tile = 96
        w_int = int(world.arena.width)
        h_int = int(world.arena.height)
        for gx in range(tile, w_int, tile):
            sx, sy0 = camera.world_to_screen(float(gx), 0.0)
            _, sy1 = camera.world_to_screen(float(gx), world.arena.height)
            pygame.draw.line(surface, (44, 50, 63), (int(sx), int(sy0)), (int(sx), int(sy1)), 1)
        for gy in range(tile, h_int, tile):
            sx0, sy = camera.world_to_screen(0.0, float(gy))
            sx1, _ = camera.world_to_screen(world.arena.width, float(gy))
            pygame.draw.line(surface, (44, 50, 63), (int(sx0), int(sy)), (int(sx1), int(sy)), 1)

        pygame.draw.rect(surface, (115, 130, 160), rect, width=4)

    def _draw_spatial_grid(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        cs = world.enemy_grid.cell_size
        for cx, cy in world.enemy_grid.occupied_cells():
            sx, sy = camera.world_to_screen(cx * cs, cy * cs)
            pygame.draw.rect(
                surface, (55, 110, 90), pygame.Rect(int(sx), int(sy), int(cs), int(cs)), width=1
            )

    def _draw_telegraphs(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        for t in world.telegraphs:
            sx, sy = camera.world_to_screen(t.x, t.y)
            progress = 1.0 - (t.remaining_time / max(0.01, t.duration))
            size = int(10 + 7 * math.sin(progress * math.pi))
            color = (240, 65, 65) if int(progress * 10) % 2 == 0 else (255, 145, 120)
            ix, iy = int(sx), int(sy)
            pygame.draw.line(surface, color, (ix - size, iy - size), (ix + size, iy + size), 3)
            pygame.draw.line(surface, color, (ix - size, iy + size), (ix + size, iy - size), 3)

    def _draw_trees(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        for tree in world.trees:
            if not tree.alive:
                continue
            sx, sy = camera.world_to_screen(tree.x, tree.y)
            ix, iy = int(sx), int(sy)
            r = int(tree.radius)
            flashing = tree.hit_flash_timer > 0.0
            # Trunk
            pygame.draw.rect(surface, (112, 76, 46), pygame.Rect(ix - 5, iy + 4, 10, 14))
            # Canopy
            canopy_col = (255, 255, 255) if flashing else (64, 152, 82)
            pygame.draw.circle(surface, canopy_col, (ix, iy - 2), r)
            pygame.draw.circle(surface, (28, 56, 34), (ix, iy - 2), r, width=2)
            if tree.hp < tree.max_hp:
                bar_w = r * 2
                bx = ix - bar_w // 2
                by = iy - r - 10
                ratio = max(0.0, tree.hp / max(1.0, tree.max_hp))
                pygame.draw.rect(surface, (25, 25, 30), pygame.Rect(bx, by, bar_w, 4))
                pygame.draw.rect(
                    surface, (115, 225, 120), pygame.Rect(bx, by, int(bar_w * ratio), 4)
                )

    def _draw_structures(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        for st in world.structures:
            if not st.alive:
                continue
            sx, sy = camera.world_to_screen(st.x, st.y)
            ix, iy = int(sx), int(sy)
            if st.kind == StructureKind.TURRET:
                r = int(st.radius)
                pygame.draw.rect(
                    surface,
                    (72, 168, 210),
                    pygame.Rect(ix - r, iy - r, r * 2, r * 2),
                    border_radius=4,
                )
                pygame.draw.rect(
                    surface,
                    (22, 42, 58),
                    pygame.Rect(ix - r, iy - r, r * 2, r * 2),
                    width=2,
                    border_radius=4,
                )
                bx = ix + int(math.cos(st.aim_angle) * (r + 8))
                by = iy + int(math.sin(st.aim_angle) * (r + 8))
                pygame.draw.line(surface, (225, 240, 250), (ix, iy), (bx, by), 4)
            else:  # LANDMINE
                pygame.draw.circle(surface, (75, 80, 92), (ix, iy), int(st.radius))
                pygame.draw.circle(surface, (25, 28, 34), (ix, iy), int(st.radius), width=2)
                blink = (world.tick_count // 12) % 2 == 0
                led = (255, 70, 70) if blink else (150, 40, 40)
                pygame.draw.circle(surface, led, (ix, iy), 4)

    def _draw_materials(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        for drop in world.materials:
            if not drop.active:
                continue
            sx, sy = camera.world_to_screen(drop.x, drop.y)
            ix, iy = int(sx), int(sy)
            r = int(drop.radius)
            pts = [(ix, iy - r), (ix + r, iy), (ix, iy + r), (ix - r, iy)]
            pygame.draw.polygon(surface, (95, 235, 130), pts)
            pygame.draw.polygon(surface, (20, 65, 35), pts, width=1)

    def _draw_consumables_and_crates(
        self, surface: pygame.Surface, world: World, camera: Camera2D
    ) -> None:
        for fruit in world.consumables:
            if not fruit.active:
                continue
            sx, sy = camera.world_to_screen(fruit.x, fruit.y)
            ix, iy = int(sx), int(sy)
            pygame.draw.circle(surface, (235, 75, 95), (ix, iy), int(fruit.radius))
            pygame.draw.circle(surface, (55, 15, 22), (ix, iy), int(fruit.radius), width=1)
            pygame.draw.circle(surface, (95, 220, 110), (ix + 3, iy - int(fruit.radius)), 3)

        for crate in world.crates:
            if not crate.active:
                continue
            sx, sy = camera.world_to_screen(crate.x, crate.y)
            ix, iy = int(sx), int(sy)
            r = int(crate.radius)
            rect = pygame.Rect(ix - r, iy - r, r * 2, r * 2)
            pygame.draw.rect(surface, (245, 198, 72), rect, border_radius=3)
            pygame.draw.rect(surface, (75, 48, 16), rect, width=2, border_radius=3)
            pygame.draw.line(surface, (75, 48, 16), (ix - r, iy), (ix + r, iy), 2)
            pygame.draw.line(surface, (75, 48, 16), (ix, iy - r), (ix, iy + r), 2)

    def _draw_enemies(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        vw = camera.viewport_width
        vh = camera.viewport_height
        for enemy in world.enemies:
            if not enemy.alive:
                continue
            sx, sy = camera.world_to_screen(enemy.x, enemy.y)
            if sx < -60 or sx > vw + 60 or sy < -60 or sy > vh + 60:
                continue
            self._draw_single_enemy(surface, enemy, int(sx), int(sy))

    def _draw_single_enemy(self, surface: pygame.Surface, enemy: Enemy, ix: int, iy: int) -> None:
        r = int(enemy.radius)
        flashing = enemy.hit_flash_timer > 0.0

        if enemy.behavior == EnemyBehavior.CHASER:
            color = (255, 255, 255) if flashing else (215, 72, 78)
            pygame.draw.circle(surface, color, (ix, iy), r)
            pygame.draw.circle(surface, (35, 15, 18), (ix, iy), r, width=2)
        elif enemy.behavior == EnemyBehavior.SHOOTER:
            color = (255, 255, 255) if flashing else (175, 85, 225)
            pts = [(ix, iy - r - 2), (ix + r + 2, iy), (ix, iy + r + 2), (ix - r - 2, iy)]
            pygame.draw.polygon(surface, color, pts)
            pygame.draw.polygon(surface, (35, 15, 50), pts, width=2)
        elif enemy.behavior == EnemyBehavior.CHARGER:
            winding = enemy.charger_phase == ChargerPhase.WINDUP
            dashing = enemy.charger_phase == ChargerPhase.DASH
            if flashing:
                color = (255, 255, 255)
            elif winding:
                color = (255, 220, 80)
            elif dashing:
                color = (255, 95, 45)
            else:
                color = (235, 138, 52)
            pts = [(ix, iy - r - 3), (ix + r + 2, iy + r), (ix - r - 2, iy + r)]
            pygame.draw.polygon(surface, color, pts)
            pygame.draw.polygon(surface, (45, 22, 10), pts, width=2)
            if winding:
                pygame.draw.circle(surface, (255, 220, 80), (ix, iy), r + 6, width=2)
        elif enemy.behavior in (EnemyBehavior.ELITE, EnemyBehavior.BOSS):
            base_col = (220, 48, 86) if enemy.behavior == EnemyBehavior.BOSS else (195, 60, 150)
            color = (255, 255, 255) if flashing else base_col
            sides = 8 if enemy.behavior == EnemyBehavior.BOSS else 6
            pts = [
                (
                    ix + int(math.cos(math.tau * i / sides) * (r + (4 if i % 2 == 0 else -2))),
                    iy + int(math.sin(math.tau * i / sides) * (r + (4 if i % 2 == 0 else -2))),
                )
                for i in range(sides)
            ]
            pygame.draw.polygon(surface, color, pts)
            pygame.draw.polygon(surface, (255, 215, 110), pts, width=3)

        # Burning indicator ring
        if enemy.burn_remaining > 0.0:
            pygame.draw.circle(surface, (255, 145, 45), (ix, iy), r + 3, width=2)

        if enemy.hp < enemy.max_hp and not enemy.is_boss_or_elite:
            bar_w = max(20, r * 2)
            bar_h = 4
            bx = ix - bar_w // 2
            by = iy - r - 9
            ratio = max(0.0, enemy.hp / max(1.0, enemy.max_hp))
            pygame.draw.rect(surface, (25, 25, 30), pygame.Rect(bx, by, bar_w, bar_h))
            pygame.draw.rect(surface, (235, 65, 65), pygame.Rect(bx, by, int(bar_w * ratio), bar_h))

        if self.show_debug_gizmos:
            pygame.draw.circle(surface, (80, 220, 255), (ix, iy), r, width=1)

    def _draw_players_and_weapons(
        self, surface: pygame.Surface, world: World, camera: Camera2D
    ) -> None:
        for player in world.players:
            if not player.alive:
                continue
            sx, sy = camera.world_to_screen(player.x, player.y)
            ix, iy = int(sx), int(sy)
            r = int(player.radius)

            if self.show_debug_gizmos:
                p_stats = world.player_stats(player)
                pr = int(max(32.0, BASE_PICKUP_RANGE + p_stats.get(StatId.PICKUP_RANGE)))
                pygame.draw.circle(surface, (70, 145, 95), (ix, iy), pr, width=1)

            if player.hit_flash_timer > 0.0:
                body_color = (255, 255, 255)
            elif player.invuln_timer > 0.0 and int(player.invuln_timer * 20) % 2 == 0:
                body_color = (245, 155, 135)
            else:
                body_color = (232, 194, 128)

            body_rect = pygame.Rect(ix - r, iy - int(r * 1.12), r * 2, int(r * 2.24))
            pygame.draw.ellipse(surface, body_color, body_rect)
            pygame.draw.ellipse(surface, (28, 24, 22), body_rect, width=2)

            eye_shift = int(player.facing_x * 4)
            pygame.draw.circle(surface, (24, 24, 28), (ix - 4 + eye_shift, iy - 4), 3)
            pygame.draw.circle(surface, (24, 24, 28), (ix + 5 + eye_shift, iy - 4), 3)

            total_w = len(player.weapons)
            for idx, weapon in enumerate(player.weapons):
                wx, wy = world.weapon_orbit_position(player, idx, total_w)
                self._draw_weapon(surface, world, camera, player, weapon, wx, wy)

    def _draw_weapon(
        self,
        surface: pygame.Surface,
        world: World,
        camera: Camera2D,
        _player: Player,
        weapon: WeaponInstance,
        wx: float,
        wy: float,
    ) -> None:
        cos_a = math.cos(weapon.aim_angle)
        sin_a = math.sin(weapon.aim_angle)
        shift = weapon.thrust_offset - weapon.recoil_offset
        sx, sy = camera.world_to_screen(wx + cos_a * shift, wy + sin_a * shift)

        is_melee = False
        if world.db is not None and weapon.template_id in world.db.weapons:
            is_melee = world.db.weapons[weapon.template_id].attack_kind == WeaponAttackKind.MELEE

        tier_col = TIER_COLORS.get(weapon.tier, (180, 190, 205))
        if is_melee:
            tail_x = sx - cos_a * 10.0
            tail_y = sy - sin_a * 10.0
            tip_x = sx + cos_a * 22.0
            tip_y = sy + sin_a * 22.0
            pygame.draw.line(
                surface, (28, 22, 18), (int(tail_x), int(tail_y)), (int(tip_x), int(tip_y)), 7
            )
            pygame.draw.line(
                surface, tier_col, (int(tail_x), int(tail_y)), (int(tip_x), int(tip_y)), 4
            )
        else:
            back_x = sx - cos_a * 7.0
            back_y = sy - sin_a * 7.0
            muzzle_x = sx + cos_a * 15.0
            muzzle_y = sy + sin_a * 15.0
            pygame.draw.line(
                surface, (22, 24, 30), (int(back_x), int(back_y)), (int(muzzle_x), int(muzzle_y)), 8
            )
            pygame.draw.line(
                surface, tier_col, (int(back_x), int(back_y)), (int(muzzle_x), int(muzzle_y)), 5
            )

    def _draw_projectiles(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        for proj in world.projectiles:
            if not proj.active:
                continue
            sx, sy = camera.world_to_screen(proj.x, proj.y)
            ix, iy = int(sx), int(sy)
            r = max(3, int(proj.radius))
            if proj.owner == ProjectileOwner.PLAYER:
                if proj.is_structure_shot:
                    color = (110, 225, 255)
                elif proj.explosion_radius > 0.0:
                    color = (255, 140, 55)
                elif proj.burn_dps > 0.0:
                    color = (255, 175, 65)
                elif proj.is_crit:
                    color = (255, 232, 95)
                else:
                    color = (255, 245, 185)
                pygame.draw.circle(surface, color, (ix, iy), r)
                pygame.draw.circle(surface, (45, 35, 15), (ix, iy), r, width=1)
            else:
                pygame.draw.circle(surface, (255, 80, 95), (ix, iy), r)
                pygame.draw.circle(surface, (255, 225, 225), (ix, iy), max(2, r - 3))

    def _draw_explosions(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        for exp in world.explosions:
            sx, sy = camera.world_to_screen(exp.x, exp.y)
            progress = min(1.0, exp.elapsed / max(0.01, exp.duration))
            cur_r = max(8, int(exp.radius * (0.45 + 0.55 * progress)))
            color = (255, int(195 * (1.0 - progress * 0.5)), 65)
            pygame.draw.circle(
                surface, color, (int(sx), int(sy)), cur_r, width=max(2, int(6 * (1.0 - progress)))
            )

    def _draw_damage_numbers(self, surface: pygame.Surface, world: World, camera: Camera2D) -> None:
        for num in world.damage_numbers:
            if not num.active:
                continue
            sx, sy = camera.world_to_screen(num.x, num.y)
            if num.is_heal:
                color = (105, 240, 135)
            elif num.is_dodge:
                color = (145, 225, 255)
            elif num.is_player_hit:
                color = (255, 85, 85)
            elif num.is_burn:
                color = (255, 152, 62)
            elif num.is_crit:
                color = (255, 224, 72)
            else:
                color = (242, 242, 246)
            surf = self._get_text_surface(num.text, color, num.is_crit)
            surface.blit(surf, (int(sx - surf.get_width() * 0.5), int(sy)))
