"""Procedural 1:1 native-pixel art surfaces (Move Orbs, Enemies, Bosses, Props)
matched strictly to the 480x270 GBA/DS PMD sprite pixel scale.
"""
from __future__ import annotations

import pygame

from src.config import CURSED_COLOR, TIER_COLORS

PALETTE: dict[str, tuple[int, int, int]] = {
    "K": (16, 18, 28),     # Dark colored outline
    "W": (255, 255, 255),  # Pure white highlight
    "Y": (254, 240, 138),  # Bright yellow
    "G": (74, 222, 128),   # Bright green
    "g": (22, 163, 74),    # Mid green
    "d": (20, 83, 45),     # Dark green
    "L": (163, 230, 53),   # Acid neon lime
    "R": (239, 68, 68),    # Red
    "r": (185, 28, 28),    # Dark red
    "O": (249, 115, 22),   # Orange
    "P": (126, 34, 206),   # Purple
    "p": (168, 85, 247),   # Light purple
    "V": (59, 7, 100),     # Deep violet
    "M": (232, 121, 249),  # Magenta / psychic
    "C": (56, 189, 248),   # Cyan
    "B": (37, 99, 235),    # Blue
    "b": (21, 94, 117),    # Abyss teal
    "n": (15, 52, 74),     # Deep ocean navy
    "S": (148, 163, 184),  # Light steel
    "s": (71, 85, 105),    # Dark steel
    "T": (180, 130, 80),   # Wood / rock tan
    "t": (110, 74, 42),    # Dark wood
}


def surface_from_grid(grid: list[str], scale: int = 1, pal: dict | None = None) -> pygame.Surface:
    p = pal or PALETTE
    h = len(grid)
    w = len(grid[0])
    surf = pygame.Surface((w * scale, h * scale), pygame.SRCALPHA)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == "." or ch == " ":
                continue
            col = p.get(ch)
            if col is not None:
                if scale == 1:
                    surf.set_at((x, y), (*col, 255))
                else:
                    pygame.draw.rect(surf, (*col, 255), (x * scale, y * scale, scale, scale))
    return surf


def make_white_flash(surf: pygame.Surface) -> pygame.Surface:
    mask = pygame.mask.from_surface(surf)
    return mask.to_surface(setcolor=(255, 255, 255, 235), unsetcolor=(0, 0, 0, 0)).convert_alpha()


# --- 16x16 to 36x36 Pixel Enemies & Wave 20 Bosses (all 3 Biomes) ---
ENEMY_GRIDS: dict[str, tuple[list[str], int]] = {
    "alien_chaser": ([
        "....KKKK....",
        "..KKPPPPKK..",
        ".KPPppppPPK.",
        ".KPPWKKWPPK.",
        "KPPPPPPPPPPK",
        "KPVVVVVVVVPK",
        ".KPVVPPVVPK.",
        "..KKP..PKK..",
        "..KK....KK..",
    ], 1),
    "acid_spitter": ([
        "....KKK.....",
        "..KKgggKK...",
        ".KggLLLggK..",
        "KgLLWKKLLgK.",
        "KgLLWKKLLgK.",
        ".KggLLLggK..",
        "..KKdddKK...",
        "....KKK.....",
    ], 1),
    "horned_charger": ([
        ".....K..K...",
        "..KKKP..PK..",
        ".KPPpPPPPPK.",
        "KPPpPWKPPWPK",
        "KPPPPPPPPPPK",
        "KPVVVVVVVPK.",
        ".KKP....PKK.",
        "..KK....KK..",
    ], 1),
    "iron_bruiser": ([
        "...KKKKKK...",
        "..KSSSSSSK..",
        ".KSSKRRKSSK.",
        "KSSSKKKKSSSK",
        "KssPPPPPPssK",
        "KssPPssPPssK",
        ".KssPPPPssK.",
        ".KssK..KssK.",
        "..KK....KK..",
    ], 2),
    "crash_elite": ([
        ".K........K.",
        "KPK.KKKK.KPK",
        ".KKKPPPPKKK.",
        ".KPPWRRWPPK.",
        "KPPPRRRRPPPK",
        "KssPVVVVPssK",
        ".KssPPPPssK.",
        "..KPK..KPK..",
        "..KK....KK..",
    ], 2),
    "alien_overlord": ([
        "..K...KK...K..",
        ".KPK.KYYK.KPK.",
        "..KKKPPPPKKK..",
        ".KPPPYKKYPPPK.",
        "KPPPRWKKWRPPPK",
        "KRRRRPPPPPRRRK",
        "KRRPVVVVVVPRRK",
        ".KPPPRRRRPPPK.",
        "..KPPVVVVPPK..",
        ".KPK.KPPK.KPK.",
        ".KK..KPPK..KK.",
        "......KK......",
    ], 3),
    "abyss_swarmer": ([
        "...KKKKKK...",
        ".KKCCCCCCKK.",
        "KCCWCCCCWCCK",
        "KbbbbbbbbbbK",
        ".KnnbbbbnnK.",
        ".KCK.KCK.KCK",
        "..K...K...K.",
    ], 1),
    "tentacle_spitter": ([
        ".......KK...",
        "....KKKCCK..",
        "..KKbbbbKK..",
        ".KbbCWWCbbK.",
        ".KbbbbbbbbK.",
        "KnnKbbbbKnnK",
        "KnK.KnnK.KnK",
        ".K...KK...K.",
    ], 1),
    "cursed_wraith": ([
        "....K..K....",
        "..KKpKKpKK..",
        ".KpPPppPPpK.",
        ".KpPWKKWPpK.",
        "KpPPWWWWPPpK",
        ".KVVPPPPVVk.".replace("k", "K"),
        "..KKVVVVKK..",
        "....KKKK....",
    ], 2),
    "abyssal_elite": ([
        "...KKKKKK...",
        ".KKssssssKK.",
        "KsSSssssSSsK",
        "KppSPKKPSppK",
        "KppPPPPPPppK",
        ".KssVppVssK.",
        "KssK.KK.KssK",
        ".KK......KK.",
    ], 2),
    "abyssal_kraken": ([
        "....KKKKKK....",
        "..KKbbbbbbKK..",
        ".KbbCCbbCCbbK.",
        "KbbbCWKKWCbbbK",
        "KbbbCCKKCCbbbK",
        ".KbbbbbbbbbbK.",
        ".KpPbbbbbbPpK.",
        "KpPK.KbbK.KPpK",
        "KpK.KbKKbK.KpK",
        "KK..Kp..pK..KK",
    ], 3),
    "stampede_raptor": ([
        "......KKKK..",
        ".....KRRRRK.",
        "....KRRWKRK.",
        "..KKKRRRRKK.",
        ".KRRRRrrrK..",
        "KRRrrrRRK...",
        "..KKr..rKK..",
        "...KK..KK...",
    ], 1),
    "sky_pterosaur": ([
        "K..........K",
        "KgK..KK..KgK",
        "KggKKggKKggK",
        ".KgggYYgggK.",
        "..KKddddKK..",
        "....KddK....",
    ], 2),
    "mecha_dino": ([
        "...K.K.K....",
        "..KSKSKSKK..",
        ".KSSSSSSSSK.",
        "KSSssssSCCCK",
        "KSSsssssSSSK",
        ".KssSSSSssK.",
        "..KsK..KsK..",
        "..KK....KK..",
    ], 2),
    "mutant_acid_dino": ([
        "....K.K.K...",
        "..KKLKLKLK..",
        ".KPPPLLLPPK.",
        "KPPPLWKLPPPK",
        "KPPPLLLLPPPK",
        ".KLLPPPPVLK.",
        "..KPK..KPK..",
        "..KK....KK..",
    ], 2),
    "primal_apex_rex": ([
        "....KKKKKKKK..",
        "...KSSSSSSSSK.",
        "..KSSWRssSSSK.",
        "..KSSRRssSSSK.",
        ".KKSSSSWWWWKK.",
        "KLLGGSSSSSSK..",
        "KGGGGSSCCSSK..",
        ".KKGGSSSSSSK..",
        "...KGGK.KSSK..",
        "...KKK..KKKK..",
    ], 3),
}

# 9x9 Pixel Icons inside Move Orbs
MOVE_ICON_GRIDS: dict[str, list[str]] = {
    "fire": [
        "....O....",
        "...OYO...",
        "..OYYOO..",
        "..OYYYO..",
        ".OYYWYYO.",
        ".OYYWYYO.",
        "..OYYYO..",
        "...OOO...",
    ],
    "water": [
        "....C....",
        "...CCC...",
        "..CCWCC..",
        "..CWCCC..",
        ".CCCCCCC.",
        ".CCBBBCC.",
        "..CCCCC..",
        "...BBB...",
    ],
    "shuriken": [
        "....C....",
        "...CWC...",
        ".C..W..C.",
        "CWWCWCWWC",
        ".C..W..C.",
        "...CWC...",
        "....C....",
        ".........",
    ],
    "seed": [
        "..G......",
        ".GLG..G..",
        "..G..GLG.",
        "......G..",
        "..G......",
        ".GLG..G..",
        "..G..GLG.",
        ".........",
    ],
    "leaf": [
        ".....GG..",
        "....GLGG.",
        "...GLLGG.",
        "..GLWGG..",
        ".GGWGG...",
        ".GGGG....",
        ".gG......",
        "g........",
    ],
    "bolt": [
        "....YY...",
        "...YY....",
        "..YYY....",
        ".YYYYYY..",
        "...YYY...",
        "..YY.....",
        ".YY......",
        ".Y.......",
    ],
    "fist": [
        "..OOOO...",
        ".OYYYYO..",
        ".OYOYOYO.",
        ".OYYYYYO.",
        ".ORRRRRO.",
        "..ORORO..",
        "..OOOOO..",
        ".........",
    ],
    "claw": [
        ".C..C..C.",
        "..C..C..C",
        "..WC.WC.W",
        "...C..C..",
        "...R..R..",
        "..R..R...",
        ".R..R....",
        ".........",
    ],
    "rock": [
        "...TTT...",
        "..TWWTT..",
        ".TTtTTTT.",
        ".TTtttTT.",
        ".TttttTT.",
        "..TTTTT..",
        ".........",
        ".........",
    ],
    "bone": [
        ".WW...WW.",
        "W..W.W..W",
        ".WW...WW.",
        "...WWW...",
        ".WW...WW.",
        "W..W.W..W",
        ".WW...WW.",
        ".........",
    ],
    "psychic": [
        "..MMMMM..",
        ".M.....M.",
        "M..WWW..M",
        "M.WWMWW.M",
        "M..WWW..M",
        ".M.....M.",
        "..MMMMM..",
        ".........",
    ],
    "shadow": [
        "..ppppp..",
        ".pPPPPPp.",
        "pPPWKPWPp",
        "pPPPPPPPp",
        "pPPVVVPPp",
        ".pVVVVVp.",
        "..ppppp..",
        ".........",
    ],
    "meteor": [
        ".....YYO.",
        "....YOO..",
        "...ROO...",
        "..RRR....",
        ".RYRRO...",
        ".RRRRR...",
        "..RRR....",
        ".........",
    ],
    "magnet": [
        ".RR...BB.",
        ".RR...BB.",
        ".SS...SS.",
        ".SS...SS.",
        ".SS...SS.",
        "..SSSSS..",
        "...SSS...",
        ".........",
    ],
    "blast": [
        "....Y....",
        ".O..Y..O.",
        "..OYYYO..",
        "YYYYWYYYY",
        "..OYYYO..",
        ".O..Y..O.",
        "....Y....",
        ".........",
    ],
}

PROP_GRIDS: dict[str, list[str]] = {
    "gem": [
        "..KKK..",
        ".KGWGK.",
        "KGGWGGK",
        "KGGgGGK",
        ".KGgGK.",
        "..KKK..",
    ],
    "berry": [
        "..KgK..",
        ".KRRRK.",
        "KRWRRRK",
        "KRRRRrK",
        ".KrrrK.",
        "..KKK..",
    ],
    "crate": [
        "KKKKKKKKK",
        "KTTTTTTTK",
        "KTtTTTtTK",
        "KTTtttTTK",
        "KTTTTTTTK",
        "KTtTTTtTK",
        "KtttttttK",
        "KKKKKKKKK",
    ],
    "mecha_gear": [
        "..K.K..",
        ".KCCCK.",
        "KCWKWCK",
        ".KCCCK.",
        "..K.K..",
    ],
    "turret_magnet": [
        "..K...K..",
        ".KRK.KBK.",
        ".KSK.KSK.",
        "..KSSSK..",
        "...KSK...",
        "..KssSK..",
        ".KKKKKKK.",
    ],
    "turret_seed": [
        "...KKK...",
        "..KGLGK..",
        ".KGLLGGK.",
        "KGGgLgGGK",
        ".KggGggK.",
        "..KKKKK..",
    ],
    "mine_rock": [
        "....K....",
        "...KSK...",
        ".KKSSSKK.",
        "KSSsOsSSK",
        "KsssssssK",
        "KKKKKKKKK",
    ],
}


def build_move_orb_surface(icon_name: str, tier: int, cursed: bool = False) -> pygame.Surface:
    size = 15
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    ring = CURSED_COLOR if cursed else TIER_COLORS.get(tier, TIER_COLORS[1])
    if cursed:
        pygame.draw.circle(surf, (107, 33, 168, 170), (7, 7), 7)
    pygame.draw.circle(surf, ring, (7, 7), 6)
    pygame.draw.circle(surf, (16, 18, 28), (7, 7), 5)
    pygame.draw.circle(surf, (30, 34, 48), (7, 7), 4)
    grid = MOVE_ICON_GRIDS.get(icon_name, MOVE_ICON_GRIDS["fire"])
    icon = surface_from_grid(grid, scale=1)
    surf.blit(icon, (3, 3))
    return surf


class PixelArtBank:
    """Caches all procedurally built crisp pixel art surfaces."""

    def __init__(self) -> None:
        self.enemies: dict[str, pygame.Surface] = {}
        self.enemies_flash: dict[str, pygame.Surface] = {}
        self.props: dict[str, pygame.Surface] = {}
        self.orbs: dict[tuple[str, int, bool], pygame.Surface] = {}
        self.icons: dict[str, pygame.Surface] = {}

        for eid, (grid, scale) in ENEMY_GRIDS.items():
            s = surface_from_grid(grid, scale=scale).convert_alpha()
            self.enemies[eid] = s
            self.enemies_flash[eid] = make_white_flash(s)

        for pname, grid in PROP_GRIDS.items():
            self.props[pname] = surface_from_grid(grid, scale=1).convert_alpha()

        for iname, grid in MOVE_ICON_GRIDS.items():
            self.icons[iname] = surface_from_grid(grid, scale=2).convert_alpha()

    def get_orb(self, icon_name: str, tier: int, cursed: bool = False) -> pygame.Surface:
        key = (icon_name, tier, cursed)
        if key not in self.orbs:
            self.orbs[key] = build_move_orb_surface(icon_name, tier, cursed).convert_alpha()
        return self.orbs[key]
