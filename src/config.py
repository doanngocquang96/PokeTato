"""Global configuration, 480x270 pixel constants, rarity colors, and 12 Move Set bonuses."""
from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
ASSETS_DIR = ROOT_DIR / "assets"
POKEMON_SPRITES_DIR = ASSETS_DIR / "pokemon" / "sprites"
POKEMON_PORTRAITS_DIR = ASSETS_DIR / "pokemon" / "portraits"
SPRITE_META_PATH = ASSETS_DIR / "pokemon" / "sprite_meta.json"

# Native GBA/DS-inspired virtual pixel resolution (16:9 -> 3x = 1440x810, 4x = 1920x1080)
VIRTUAL_W = 480
VIRTUAL_H = 270
DEFAULT_SCALE = 3
FPS = 60
FIXED_DT = 1.0 / 60.0

# Playable arena dimensions in native virtual pixels
ARENA_W = 704
ARENA_H = 416
ARENA_MARGIN = 20

# Rarity Tier colors (Tier 1..4 + Shadow/Cursed)
TIER_COLORS: dict[int, tuple[int, int, int]] = {
    1: (226, 232, 240),  # Common White-Silver
    2: (56, 189, 248),   # Uncommon Cyan-Blue
    3: (192, 132, 252),  # Rare Purple
    4: (239, 68, 68),    # Legendary Red
}
CURSED_COLOR = (168, 85, 247)
GOLD_COLOR = (253, 224, 71)
HP_COLOR = (239, 68, 68)
XP_COLOR = (34, 197, 94)
MAT_COLOR = (74, 222, 128)

UI_BG = (22, 26, 36)
UI_PANEL = (32, 38, 52)
UI_PANEL_DARK = (18, 22, 30)
UI_BORDER = (78, 92, 118)
UI_TEXT = (244, 247, 252)
UI_MUTED = (156, 168, 190)

# Biome visual palettes
BIOME_PALETTES: dict[str, dict] = {
    "crash_zone": {
        "name": "CRASH ZONE",
        "tile_a": (42, 48, 40),
        "tile_b": (36, 42, 34),
        "border": (74, 86, 70),
        "detail": (54, 62, 50),
    },
    "the_abyss": {
        "name": "THE ABYSS",
        "tile_a": (21, 37, 52),
        "tile_b": (17, 31, 44),
        "border": (46, 82, 112),
        "detail": (32, 58, 80),
    },
    "the_jungle": {
        "name": "THE JUNGLE",
        "tile_a": (33, 44, 29),
        "tile_b": (27, 37, 24),
        "border": (70, 92, 58),
        "detail": (48, 66, 40),
    },
}

# 12 Move Set Bonuses (per count >= 2 up to 6) -> stat bonus per extra matching move
MOVE_SET_BONUSES: dict[str, dict] = {
    "fire":       {"label": "Fire",       "color": (249, 115, 22), "per_step": {"elemental_damage": 2, "damage_pct": 3}},
    "water":      {"label": "Water",      "color": (56, 189, 248), "per_step": {"range": 12, "ranged_damage": 2}},
    "grass":      {"label": "Grass",      "color": (74, 222, 128), "per_step": {"hp_regen": 2, "harvesting": 5}},
    "electric":   {"label": "Electric",   "color": (250, 204, 21), "per_step": {"attack_speed": 6, "speed": 3}},
    "fighting":   {"label": "Fighting",   "color": (239, 68, 68),  "per_step": {"melee_damage": 3, "dodge": 3}},
    "slash":      {"label": "Slash",      "color": (244, 114, 182),"per_step": {"crit_chance": 5}},
    "rock_steel": {"label": "Rock/Steel", "color": (148, 163, 184),"per_step": {"max_hp": 5, "armor": 2}},
    "psychic":    {"label": "Psychic",    "color": (232, 121, 249),"per_step": {"damage_pct": 6, "range": 10}},
    "ghost_dark": {"label": "Ghost/Dark", "color": (168, 85, 247), "per_step": {"life_steal": 3, "dodge": 3, "curse": 2}},
    "dragon":     {"label": "Dragon",     "color": (96, 165, 250), "per_step": {"damage_pct": 5, "max_hp": 4}},
    "trap":       {"label": "Trap/Summon","color": (163, 230, 53), "per_step": {"engineering": 4}},
    "blast":      {"label": "Blast",      "color": (251, 146, 60), "per_step": {"damage_pct": 4, "explosion_pct": 10}},
}

# Wave durations (Wave 1..20, then 60s for Endless)
WAVE_DURATIONS = [
    20, 22, 25, 28, 30,
    32, 35, 38, 40, 42,
    45, 45, 48, 50, 50,
    52, 55, 58, 60, 65,
]
