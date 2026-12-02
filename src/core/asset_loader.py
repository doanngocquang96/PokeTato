"""Loads all 55 authentic GBA/DS PMD 8-direction walk sprites & 40x40 GBA portraits,
plus JSON game data and crisp pixel fonts.
"""
from __future__ import annotations

import json
import pygame

from src.config import (
    DATA_DIR,
    POKEMON_PORTRAITS_DIR,
    POKEMON_SPRITES_DIR,
    SPRITE_META_PATH,
)
from src.rendering.pixel_art import PixelArtBank, make_white_flash


class PokemonSpriteSet:
    """8-direction animated PMD pixel sprite set + authentic 40x40 GBA portrait."""

    def __init__(
        self,
        pid: int,
        directions: list[list[pygame.Surface]],
        flash_frames: list[list[pygame.Surface]],
        portrait: pygame.Surface,
    ) -> None:
        self.pid = pid
        # directions[0..7] -> [Down, DownRight, Right, UpRight, Up, UpLeft, Left, DownLeft]
        self.directions = directions
        self.flash_frames = flash_frames
        self.portrait = portrait

    def get_frame(self, dir_idx: int, frame_idx: int, flash: bool = False) -> pygame.Surface:
        d = dir_idx % len(self.directions)
        frames = self.flash_frames[d] if flash else self.directions[d]
        return frames[frame_idx % len(frames)]


class AssetManager:
    def __init__(self) -> None:
        self.pokemon_lines: list[dict] = json.loads((DATA_DIR / "pokemon_lines.json").read_text(encoding="utf-8"))
        self.moves_list: list[dict] = json.loads((DATA_DIR / "moves.json").read_text(encoding="utf-8"))
        self.moves_by_id: dict[str, dict] = {m["id"]: m for m in self.moves_list}
        self.items_list: list[dict] = json.loads((DATA_DIR / "items.json").read_text(encoding="utf-8"))
        self.items_by_id: dict[str, dict] = {it["id"]: it for it in self.items_list}
        self.biomes_data: dict[str, dict] = json.loads((DATA_DIR / "enemies.json").read_text(encoding="utf-8"))

        self.sprite_meta: dict[str, dict] = (
            json.loads(SPRITE_META_PATH.read_text(encoding="utf-8")) if SPRITE_META_PATH.exists() else {}
        )
        self._pokemon_cache: dict[int, PokemonSpriteSet] = {}
        self.pixel_art = PixelArtBank()

        # Crisp pixel-aligned fonts (size >= 9 avoids dropped middle strokes on M/W)
        self.font_xs = self._load_font(9)
        self.font_sm = self._load_font(11)
        self.font_md = self._load_font(14)
        self.font_lg = self._load_font(19)

    @staticmethod
    def _load_font(size: int) -> pygame.font.Font:
        for name in ("tahoma", "segoeui", "arial", "consolas"):
            path = pygame.font.match_font(name, bold=True)
            if path:
                return pygame.font.Font(path, size)
        return pygame.font.Font(None, size + 3)

    def render_text(
        self,
        text: str,
        size: str = "sm",
        color: tuple[int, int, int] = (244, 247, 252),
        shadow: bool = True,
    ) -> pygame.Surface:
        font = getattr(self, f"font_{size}", self.font_sm)
        fg = font.render(text, False, color)
        if not shadow:
            return fg
        bg = font.render(text, False, (12, 14, 22))
        out = pygame.Surface((fg.get_width() + 1, fg.get_height() + 1), pygame.SRCALPHA)
        out.blit(bg, (1, 1))
        out.blit(fg, (0, 0))
        return out

    def get_pokemon(self, pid: int) -> PokemonSpriteSet:
        if pid in self._pokemon_cache:
            return self._pokemon_cache[pid]

        meta = self.sprite_meta.get(str(pid), {})
        walk_file = POKEMON_SPRITES_DIR / meta.get("walk_file", f"{pid:04d}_walk.png")
        port_file = POKEMON_PORTRAITS_DIR / meta.get("portrait_file", f"{pid:04d}_portrait.png")

        # Load authentic 40x40 GBA Portrait
        if port_file.exists():
            portrait = pygame.image.load(str(port_file)).convert_alpha()
            if portrait.get_size() != (40, 40):
                portrait = pygame.transform.scale(portrait, (40, 40))
        else:
            portrait = pygame.Surface((40, 40), pygame.SRCALPHA)
            portrait.fill((60, 70, 90))

        # Load authentic 8-direction PMD Walk-Anim sprite sheet
        directions: list[list[pygame.Surface]] = []
        flash_frames: list[list[pygame.Surface]] = []
        if walk_file.exists():
            sheet = pygame.image.load(str(walk_file)).convert_alpha()
            fw = int(meta.get("frame_w", 32))
            fh = int(meta.get("frame_h", 32))
            cols = max(1, sheet.get_width() // fw)
            rows = max(1, sheet.get_height() // fh)

            for r in range(min(8, rows)):
                row_frames: list[pygame.Surface] = []
                row_flashes: list[pygame.Surface] = []
                for c in range(cols):
                    rect = pygame.Rect(c * fw, r * fh, fw, fh)
                    sub = sheet.subsurface(rect).copy()
                    # Trim empty padding so every Pokémon centers cleanly on its arena position
                    bbox = sub.get_bounding_rect(min_alpha=10)
                    if bbox.width > 0 and bbox.height > 0:
                        trimmed = sub.subsurface(bbox).copy()
                    else:
                        trimmed = sub
                    row_frames.append(trimmed)
                    row_flashes.append(make_white_flash(trimmed))
                directions.append(row_frames)
                flash_frames.append(row_flashes)

        if not directions:
            fallback = pygame.Surface((24, 24), pygame.SRCALPHA)
            pygame.draw.circle(fallback, (249, 115, 22), (12, 12), 10)
            directions = [[fallback]]
            flash_frames = [[make_white_flash(fallback)]]

        # Ensure 8 direction slots exist even if a sheet had fewer rows
        while len(directions) < 8:
            directions.append(directions[0])
            flash_frames.append(flash_frames[0])

        pset = PokemonSpriteSet(pid, directions, flash_frames, portrait)
        self._pokemon_cache[pid] = pset
        return pset

    def preload_portraits(self) -> None:
        """Preload base-stage sprites & portraits for the 18-character select screen."""
        for line in self.pokemon_lines:
            for st in line["stages"]:
                self.get_pokemon(st["pid"])
