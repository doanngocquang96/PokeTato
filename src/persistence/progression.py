from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from src.simulation.world import World
from src.systems.data_loader import GameDatabase
from src.systems.difficulty import AccessibilityConfig

STARTER_CHARACTERS: set[str] = {
    "well_rounded",
    "brawler",
    "crazy",
    "ranger",
    "mage",
    "engineer",
    "bull",
    "one_armed",
    "pacifist",
    "demon",
    "arms_dealer",
}

LOCKED_SIGNATURE_ITEMS: set[str] = {
    "piggy_bank",
    "hunting_trophy",
    "pocket_factory",
    "spicy_sauce",
    "ricochet",
    "retromation_hoodie",
    "giant_belt",
}


@dataclass(frozen=True, slots=True)
class AchievementDef:
    id: str
    name: str
    description: str
    unlock_character: str | None = None
    unlock_item: str | None = None


ACHIEVEMENTS: tuple[AchievementDef, ...] = (
    AchievementDef(
        id="wave_10_reached",
        name="Survivor",
        description="Reach Wave 10 in a single run.",
        unlock_character="chunky",
        unlock_item="piggy_bank",
    ),
    AchievementDef(
        id="kills_100",
        name="Exterminator",
        description="Defeat 100 enemies in a single run.",
        unlock_character="loud",
        unlock_item="spicy_sauce",
    ),
    AchievementDef(
        id="full_arsenal",
        name="Armed to the Teeth",
        description="Equip 6 weapons at the same time.",
        unlock_character="multitasker",
    ),
    AchievementDef(
        id="tier_4_weapon",
        name="Legendary Craft",
        description="Combine a weapon to Tier IV.",
        unlock_character="lucky",
        unlock_item="hunting_trophy",
    ),
    AchievementDef(
        id="first_victory",
        name="Crash Zone Cleared",
        description="Win a run on Danger 0 or higher.",
        unlock_character="mutant",
        unlock_item="pocket_factory",
    ),
    AchievementDef(
        id="danger_1_clear",
        name="Into the Danger",
        description="Win a run on Danger 1 or higher.",
        unlock_item="ricochet",
    ),
    AchievementDef(
        id="danger_3_clear",
        name="Seasoned Potato",
        description="Win a run on Danger 3 or higher.",
        unlock_item="retromation_hoodie",
    ),
    AchievementDef(
        id="danger_5_clear",
        name="Danger 5 Champion",
        description="Defeat the Twin Bosses on Danger 5.",
        unlock_item="giant_belt",
    ),
    AchievementDef(
        id="endless_25",
        name="Beyond the Zone",
        description="Reach Endless Wave 25.",
    ),
)


class ProfileSaveData(BaseModel):
    """Versioned persistent player profile supporting multi-profile saves & Codex tracking."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = 2
    profile_name: str = "Default"
    highest_danger_unlocked: int = Field(default=0, ge=0, le=5)
    character_best_danger: dict[str, int] = Field(default_factory=dict)
    map_character_best_danger: dict[str, dict[str, int]] = Field(default_factory=dict)
    unlocked_characters: list[str] = Field(default_factory=lambda: sorted(STARTER_CHARACTERS))
    unlocked_items: list[str] = Field(default_factory=list)
    unlocked_achievements: list[str] = Field(default_factory=list)
    enemy_kill_counts: dict[str, int] = Field(default_factory=dict)
    discovered_weapons: list[str] = Field(default_factory=list)
    discovered_items: list[str] = Field(default_factory=list)
    total_runs: int = 0
    total_victories: int = 0
    total_kills: int = 0
    accessibility: AccessibilityConfig = Field(default_factory=AccessibilityConfig)

    def ensure_defaults(self, db: GameDatabase) -> None:
        chars = set(self.unlocked_characters) | (STARTER_CHARACTERS & set(db.characters.keys()))
        self.unlocked_characters = sorted(chars)

        default_items = set(db.items.keys()) - LOCKED_SIGNATURE_ITEMS
        items = set(self.unlocked_items) | default_items
        self.unlocked_items = sorted(items)

        # Backfill crash_zone map completion dictionary from legacy character_best_danger
        cz_map = self.map_character_best_danger.setdefault("crash_zone", {})
        for cid, best in self.character_best_danger.items():
            if best > cz_map.get(cid, -1):
                cz_map[cid] = best

    def best_danger_for(self, character_id: str, map_id: str = "crash_zone") -> int | None:
        val = self.map_character_best_danger.get(map_id, {}).get(character_id)
        if val is not None:
            return val
        if map_id == "crash_zone":
            return self.character_best_danger.get(character_id)
        return None

    def is_character_unlocked(self, character_id: str) -> bool:
        return character_id in self.unlocked_characters

    def unlock_all(self, db: GameDatabase) -> None:
        self.highest_danger_unlocked = 5
        self.unlocked_characters = sorted(db.characters.keys())
        self.unlocked_items = sorted(db.items.keys())


class ProgressionStore:
    """Atomic JSON persistence for meta-progression, unlocks, achievements, & accessibility."""

    def __init__(self, save_path: Path) -> None:
        self.save_path = save_path

    def load(self, db: GameDatabase) -> ProfileSaveData:
        if self.save_path.exists():
            raw = self.save_path.read_text(encoding="utf-8")
            profile = ProfileSaveData.model_validate_json(raw)
        else:
            profile = ProfileSaveData()
        profile.ensure_defaults(db)
        return profile

    def save(self, profile: ProfileSaveData) -> None:
        self.save_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.save_path.with_suffix(".tmp")
        tmp_path.write_text(profile.model_dump_json(indent=2), encoding="utf-8")
        os.replace(tmp_path, self.save_path)

    def record_progress(
        self,
        profile: ProfileSaveData,
        world: World,
        *,
        is_victory: bool,
        run_ended: bool,
    ) -> list[str]:
        """Evaluate achievements & unlocks from current run state; return new achievement names."""
        if run_ended:
            profile.total_runs += 1
            profile.total_kills += world.total_kills
            for enemy_id, cnt in world.enemy_kills_by_id.items():
                profile.enemy_kill_counts[enemy_id] = (
                    profile.enemy_kill_counts.get(enemy_id, 0) + cnt
                )

        disc_weapons = set(profile.discovered_weapons)
        disc_items = set(profile.discovered_items)
        for p in world.players:
            for w in p.weapons:
                disc_weapons.add(w.template_id)
            for it in p.items:
                disc_items.add(it.template_id)
        profile.discovered_weapons = sorted(disc_weapons)
        profile.discovered_items = sorted(disc_items)

        if is_victory:
            profile.total_victories += 1
            next_danger = min(5, world.danger_level + 1)
            if next_danger > profile.highest_danger_unlocked:
                profile.highest_danger_unlocked = next_danger
            map_record = profile.map_character_best_danger.setdefault(world.map_id, {})
            for p in world.players:
                prev = profile.character_best_danger.get(p.character_id, -1)
                if world.danger_level > prev:
                    profile.character_best_danger[p.character_id] = world.danger_level
                prev_map = map_record.get(p.character_id, -1)
                if world.danger_level > prev_map:
                    map_record[p.character_id] = world.danger_level

        unlocked_ach = set(profile.unlocked_achievements)
        unlocked_chars = set(profile.unlocked_characters)
        unlocked_items = set(profile.unlocked_items)
        newly_earned_names: list[str] = []

        max_weapons = max((len(p.weapons) for p in world.players), default=0)
        max_tier = max(
            (w.tier for p in world.players for w in p.weapons),
            default=0,
        )

        conditions: dict[str, bool] = {
            "wave_10_reached": world.wave_number >= 10,
            "kills_100": world.total_kills >= 100,
            "full_arsenal": max_weapons >= 6,
            "tier_4_weapon": max_tier >= 4,
            "first_victory": is_victory,
            "danger_1_clear": is_victory and world.danger_level >= 1,
            "danger_3_clear": is_victory and world.danger_level >= 3,
            "danger_5_clear": is_victory and world.danger_level >= 5,
            "endless_25": world.wave_number >= 25,
        }

        for ach in ACHIEVEMENTS:
            if ach.id not in unlocked_ach and conditions.get(ach.id, False):
                unlocked_ach.add(ach.id)
                newly_earned_names.append(ach.name)
                if ach.unlock_character is not None:
                    unlocked_chars.add(ach.unlock_character)
                if ach.unlock_item is not None:
                    unlocked_items.add(ach.unlock_item)

        profile.unlocked_achievements = sorted(unlocked_ach)
        profile.unlocked_characters = sorted(unlocked_chars)
        profile.unlocked_items = sorted(unlocked_items)
        self.save(profile)
        return newly_earned_names
