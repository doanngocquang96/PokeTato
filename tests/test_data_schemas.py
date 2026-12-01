from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from src.systems.data_loader import (
    CharacterDef,
    GameDatabase,
    ItemDef,
    WeaponDef,
    load_game_database,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_load_all_project_data_json() -> None:
    db = load_game_database(DATA_DIR)
    assert {"well_rounded", "one_armed", "bull", "engineer", "demon"}.issubset(db.characters.keys())
    assert {"pistol", "stick", "wrench"}.issubset(db.weapons.keys())
    assert {"weird_food", "gentle_alien", "coupon"}.issubset(db.items.keys())
    assert {"baby_alien", "spitter", "charger"}.issubset(db.enemies.keys())


def test_reject_typo_stat_name_in_item() -> None:
    with pytest.raises(ValidationError):
        ItemDef.model_validate(
            {
                "id": "bad_item",
                "name": "Bad Item",
                "base_price": 10,
                "modifiers": [{"stat": "atack_speed", "value": 5}],  # Typo!
            }
        )


def test_reject_unknown_extra_field() -> None:
    with pytest.raises(ValidationError):
        ItemDef.model_validate(
            {
                "id": "extra_field_item",
                "name": "Extra",
                "base_price": 10,
                "nonexistent_key": True,
            }
        )


def test_reject_duplicate_weapon_tiers() -> None:
    with pytest.raises(ValidationError):
        WeaponDef.model_validate(
            {
                "id": "dup_tier_gun",
                "name": "Dup Gun",
                "attack_kind": "ranged",
                "tags": ["gun"],
                "tiers": [
                    {"tier": 1, "base_damage": 10, "cooldown": 1.0, "range": 300, "base_price": 10},
                    {"tier": 1, "base_damage": 20, "cooldown": 1.0, "range": 300, "base_price": 20},
                ],
            }
        )


def test_reject_unknown_starting_weapon_cross_reference() -> None:
    char = CharacterDef.model_validate(
        {
            "id": "broken_char",
            "name": "Broken",
            "starting_weapon_choices": ["does_not_exist"],
        }
    )
    with pytest.raises(ValidationError):
        GameDatabase(characters={char.id: char}, weapons={}, items={}, enemies={})
