"""Download authentic GBA/DS PMD 8-direction walk sprites & 40x40 portraits
for all 18 Pokémon evolution lines (55 Pokémon) defined in POKEMON_DESIGN.md.
"""
from __future__ import annotations

import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SPRITE_DIR = BASE_DIR / "assets" / "pokemon" / "sprites"
PORTRAIT_DIR = BASE_DIR / "assets" / "pokemon" / "portraits"
META_PATH = BASE_DIR / "assets" / "pokemon" / "sprite_meta.json"

PMD_BASE = "https://raw.githubusercontent.com/PMDCollab/SpriteCollab/master"
POKEAPI_BW = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-v/black-white"
POKEAPI_DEF = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon"

ALL_PIDS = [
    4, 5, 6,          # Fire: Charmander -> Charmeleon -> Charizard
    7, 8, 9,          # Water: Squirtle -> Wartortle -> Blastoise
    1, 2, 3,          # Grass: Bulbasaur -> Ivysaur -> Venusaur
    66, 67, 68,       # Fighting: Machop -> Machoke -> Machamp
    246, 247, 248,    # Rock/Dark: Larvitar -> Pupitar -> Tyranitar
    443, 444, 445,    # Dragon: Gible -> Gabite -> Garchomp
    147, 148, 149,    # Dragon: Dratini -> Dragonair -> Dragonite
    172, 25, 26,      # Electric: Pichu -> Pikachu -> Raichu
    656, 657, 658,    # Water/Ninja: Froakie -> Frogadier -> Greninja
    252, 253, 254,    # Grass/Blade: Treecko -> Grovyle -> Sceptile
    92, 93, 94,       # Ghost/Curse: Gastly -> Haunter -> Gengar
    280, 281, 282, 475,  # Psychic Branch: Ralts -> Kirlia -> Gardevoir / Gallade
    63, 64, 65,       # Psychic: Abra -> Kadabra -> Alakazam
    81, 82, 462,      # Mecha/Steel: Magnemite -> Magneton -> Magnezone
    374, 375, 376,    # Steel/Psychic: Beldum -> Metang -> Metagross
    633, 634, 635,    # Mutation/Dark: Deino -> Zweilous -> Hydreigon
    137, 233, 474,    # Glitch/Econ: Porygon -> Porygon2 -> Porygon-Z
    440, 113, 242,    # Healer/Tank: Happiny -> Chansey -> Blissey
]


def _download(url: str, dst: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "PokemonBrotatoAssetFetcher/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            dst.write_bytes(resp.read())
        return True
    except Exception:
        return False


def fetch_one(pid: int) -> tuple[int, dict]:
    pid4 = f"{pid:04d}"
    spr_path = SPRITE_DIR / f"{pid4}_walk.png"
    port_path = PORTRAIT_DIR / f"{pid4}_portrait.png"

    meta = {"pid": pid, "walk_file": f"{pid4}_walk.png", "portrait_file": f"{pid4}_portrait.png",
            "frame_w": 32, "frame_h": 32, "frames": 4, "rows": 8, "source": "pmd"}

    # 1. Fetch AnimData.xml to get exact Walk (or Idle) frame dimensions
    xml_url = f"{PMD_BASE}/sprite/{pid4}/AnimData.xml"
    anim_name = "Walk"
    try:
        req = urllib.request.Request(xml_url, headers={"User-Agent": "PokemonBrotatoAssetFetcher/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            root = ET.fromstring(resp.read())
        anims = {a.findtext("Name"): a for a in root.findall(".//Anim")}
        chosen = anims.get("Walk") or anims.get("Idle")
        if chosen is not None:
            anim_name = chosen.findtext("Name") or "Walk"
            copy_of = chosen.findtext("CopyOf")
            if copy_of and copy_of in anims:
                chosen = anims[copy_of]
                anim_name = copy_of
            meta["frame_w"] = int(chosen.findtext("FrameWidth") or 32)
            meta["frame_h"] = int(chosen.findtext("FrameHeight") or 32)
            durs = chosen.findall(".//Duration")
            meta["frames"] = max(1, len(durs))
    except Exception:
        pass

    # 2. Fetch PMD Walk-Anim.png (or chosen anim)
    if not spr_path.exists():
        ok = _download(f"{PMD_BASE}/sprite/{pid4}/{anim_name}-Anim.png", spr_path)
        if not ok and anim_name != "Walk":
            ok = _download(f"{PMD_BASE}/sprite/{pid4}/Walk-Anim.png", spr_path)
        if not ok:
            ok = _download(f"{PMD_BASE}/sprite/{pid4}/Idle-Anim.png", spr_path)
        if not ok:
            # Fallback to Gen 5 / Default front sprite
            ok = _download(f"{POKEAPI_BW}/{pid}.png", spr_path) or _download(f"{POKEAPI_DEF}/{pid}.png", spr_path)
            meta.update({"frame_w": 96, "frame_h": 96, "frames": 1, "rows": 1, "source": "pokeapi_fallback"})

    # 3. Fetch PMD 40x40 GBA Portrait
    if not port_path.exists():
        ok_p = _download(f"{PMD_BASE}/portrait/{pid4}/Normal.png", port_path)
        if not ok_p:
            _download(f"{POKEAPI_BW}/{pid}.png", port_path) or _download(f"{POKEAPI_DEF}/{pid}.png", port_path)
            meta["portrait_fallback"] = True

    return pid, meta


def main() -> None:
    SPRITE_DIR.mkdir(parents=True, exist_ok=True)
    PORTRAIT_DIR.mkdir(parents=True, exist_ok=True)

    results: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(fetch_one, pid): pid for pid in ALL_PIDS}
        for fut in as_completed(futs):
            pid, meta = fut.result()
            results[str(pid)] = meta

    # Verify actual image row counts using PNG IHDR height
    import struct
    for pid_s, m in results.items():
        p = SPRITE_DIR / m["walk_file"]
        if p.exists():
            with p.open("rb") as f:
                f.seek(16)
                w, h = struct.unpack(">II", f.read(8))
            m["img_w"] = w
            m["img_h"] = h
            if m["frame_w"] > 0 and m["frame_h"] > 0:
                m["frames"] = max(1, w // m["frame_w"])
                m["rows"] = max(1, h // m["frame_h"])

    META_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    pmd_ok = sum(1 for m in results.values() if m["source"] == "pmd")
    port_ok = sum(1 for m in results.values() if not m.get("portrait_fallback"))
    print(f"Fetched {len(results)}/{len(ALL_PIDS)} Pokemon: {pmd_ok} PMD 8-dir sprites, {port_ok} PMD 40x40 GBA portraits.")


if __name__ == "__main__":
    main()
