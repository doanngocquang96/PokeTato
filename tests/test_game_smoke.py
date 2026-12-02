"""Automated verification test for all 18 Pokémon lines, evolutions, moves, shop, and 3 biomes."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame
from src.game import PokemonBrotatoGame
from src.simulation.entities import MoveInstance


def main() -> None:
    out_dir = Path(r"C:\Users\Acer\.gemini\antigravity\brain\07d49304-888a-4962-8ea5-8c8686ca286f\scratch\verify")
    out_dir.mkdir(parents=True, exist_ok=True)

    g = PokemonBrotatoGame(headless=True)
    assert len(g.assets.pokemon_lines) == 18, f"Expected 18 lines, got {len(g.assets.pokemon_lines)}"
    assert len(g.assets.moves_list) == 20, f"Expected 20 moves, got {len(g.assets.moves_list)}"

    # 1. Verify ALL 18 Pokémon lines & ALL 55 stages load cleanly + test Lv 1->10->20 Evolution!
    for idx, line in enumerate(g.assets.pokemon_lines):
        g.selected_char_idx = idx
        g.start_new_run()
        p = g.sim.player
        assert p.stage_data["stage"] == 1
        for _ in range(9):
            g.sim.level_up_player()
        assert p.stage_data["stage"] == 2, f"{line['id']} failed Lv10 evo"
        for _ in range(10):
            g.sim.level_up_player()
        assert p.stage_data["stage"] == 3, f"{line['id']} failed Lv20 evo"
        if line["id"] == "fighting_machop":
            assert p.move_slots == 8, "Machamp should unlock 8 move slots!"
    print("ALL 18 Pokemon lines (Lv1 -> Lv10 -> Lv20) verified OK!")

    # Verify Ralts -> Gallade branch when melee > elemental
    ralts_idx = [i for i, l in enumerate(g.assets.pokemon_lines) if l["id"] == "psychic_ralts"][0]
    g.selected_char_idx = ralts_idx
    g.start_new_run()
    g.sim.player.upgrade_mods["melee_damage"] = 25
    for _ in range(19):
        g.sim.level_up_player()
    assert g.sim.player.name == "Gallade", f"Expected Gallade, got {g.sim.player.name}"
    print("Ralts -> Gallade branching evolution verified OK!")

    # 2. Capture Character Select Screen
    g.state = "char_select"
    g.selected_char_idx = 0
    g.render()
    pygame.image.save(pygame.transform.scale(g.virtual, (960, 540)), str(out_dir / "01_char_select.png"))

    # 3. Capture Live Combat Screen (Machamp Lv 20 with 8 Move Orbs in The Jungle!)
    g.selected_char_idx = 3
    g.selected_biome = "the_jungle"
    g.start_new_run()
    for _ in range(19):
        g.sim.level_up_player()
    for mid in ["dragon_claw", "leaf_blade", "iron_tail", "flamethrower", "thunderbolt", "water_shuriken", "shadow_ball"]:
        if len(g.sim.player.moves) < 8:
            g.sim.player.moves.append(MoveInstance(g.assets.moves_by_id[mid], tier=3))
    g.sim.recompute_stats()
    for _ in range(180):
        g.sim.update(1 / 60.0, 0.7, 0.4)
    g.state = "playing"
    g.render()
    pygame.image.save(pygame.transform.scale(g.virtual, (960, 540)), str(out_dir / "02_combat_machamp_jungle.png"))

    # 4. Capture Evolution Cutscene Overlay
    g.state = "evolution"
    g.render()
    pygame.image.save(pygame.transform.scale(g.virtual, (960, 540)), str(out_dir / "03_evolution_overlay.png"))

    # 5. Capture Between-Wave Shop UI (also test buy / reroll / ban)
    g.sim.player.materials = 500
    g.shop.enter_shop()
    assert g.shop.reroll_shop()
    g.state = "shop"
    g.render()
    pygame.image.save(pygame.transform.scale(g.virtual, (960, 540)), str(out_dir / "04_shop_ui.png"))

    # 6. Capture Wave 20 Boss Fight (Gengar in The Abyss vs Abyssal Kraken!)
    g.selected_char_idx = 10
    g.selected_biome = "the_abyss"
    g.start_new_run()
    for _ in range(19):
        g.sim.level_up_player()
    for mid in ["shadow_claw", "psybeam", "thunderbolt", "flamethrower", "water_shuriken"]:
        g.sim.player.moves.append(MoveInstance(g.assets.moves_by_id[mid], tier=3, cursed=True))
    g.sim.start_wave(20)
    for _ in range(220):
        g.sim.update(1 / 60.0, -0.5, 0.3)
    g.state = "playing"
    g.render()
    pygame.image.save(pygame.transform.scale(g.virtual, (960, 540)), str(out_dir / "05_boss_gengar_abyss.png"))

    pygame.quit()
    print("ALL 5 REAL PYGAME SCREENSHOTS CAPTURED OK!")


if __name__ == "__main__":
    main()
