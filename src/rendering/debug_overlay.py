from __future__ import annotations

import pygame

from src.core.game_loop import FixedTimestepClock
from src.core.state_machine import GameStateId
from src.simulation.world import World


class DebugOverlay:
    """Lightweight developer HUD (toggle with F3) with line-surface caching."""

    def __init__(self) -> None:
        self.enabled: bool = False
        self._font = pygame.font.SysFont("consolas", 14)
        self._cache: dict[str, pygame.Surface] = {}

    def toggle(self) -> None:
        self.enabled = not self.enabled

    def _render_line(self, text: str, color: tuple[int, int, int]) -> pygame.Surface:
        key = f"{color}:{text}"
        surf = self._cache.get(key)
        if surf is None:
            if len(self._cache) > 512:
                self._cache.clear()
            surf = self._font.render(text, True, color)
            self._cache[key] = surf
        return surf

    def draw(
        self,
        surface: pygame.Surface,
        *,
        fps: float,
        state_id: GameStateId | None,
        clock: FixedTimestepClock,
        world: World,
    ) -> None:
        if not self.enabled:
            return

        lines = [
            f"FPS: {fps:5.1f} | State: {state_id} | Tick: {clock.total_ticks} | Seed: {world.seed}",
            (
                f"Enemies: {len(world.enemies)} (X:{len(world.telegraphs)}) | "
                f"Trees: {len(world.trees)} | Struct: {len(world.structures)} | "
                f"Bullets: {len(world.projectiles)}"
            ),
        ]
        for player in world.players:
            p_stats = world.player_stats(player)
            lines.append(
                f"P{player.player_id + 1} [{player.character_id}] "
                f"Pos=({player.x:6.1f},{player.y:6.1f}) "
                f"Wpn={len(player.weapons)}/{p_stats.weapon_slots()} "
                f"God={player.godmode}"
            )
        lines.append(
            "Dev: F3 HUD | F4 +50 Enm | F5 Grid | F6 God | F7 Skip | F8 W20 | F10 +10k Mat"
        )

        padding = 8
        line_h = 18
        panel_w = 640
        panel_h = padding * 2 + line_h * len(lines)
        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill((12, 16, 24, 195))
        x0 = surface.get_width() - panel_w - 12
        y0 = 12
        surface.blit(panel, (x0, y0))

        y = y0 + padding
        for idx, line in enumerate(lines):
            color = (140, 235, 175) if idx == 0 else (225, 230, 240)
            surface.blit(self._render_line(line, color), (x0 + padding, y))
            y += line_h
