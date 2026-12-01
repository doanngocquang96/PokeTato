from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from src.persistence.progression import ProfileSaveData, ProgressionStore
from src.persistence.run_save import RunSaveStore
from src.systems.data_loader import GameDatabase


class ProfileIndexData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    active_profile_id: str = "default"
    profile_ids: list[str] = Field(default_factory=lambda: ["default"])


@dataclass(frozen=True, slots=True)
class ProfileSummary:
    profile_id: str
    name: str
    highest_danger: int
    total_runs: int
    total_victories: int
    achievements_count: int
    has_active_run: bool
    is_active: bool


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return slug or "profile"


class ProfileManager:
    """Manages multiple independent Save Profiles (create, duplicate, delete, switch, rename).

    Directory layout under `saves_root`:
        saves/
        ├── profiles_index.json
        └── profiles/
            ├── default/
            │   ├── profile.json
            │   └── active_run.json (optional)
            └── challenge_run/
                └── profile.json
    """

    def __init__(self, saves_root: Path) -> None:
        self.saves_root = saves_root
        self.profiles_dir = saves_root / "profiles"
        self.index_path = saves_root / "profiles_index.json"
        self._index: ProfileIndexData = ProfileIndexData()
        self._ensure_initialized()

    def _ensure_initialized(self) -> None:
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        if self.index_path.exists():
            self._index = ProfileIndexData.model_validate_json(
                self.index_path.read_text(encoding="utf-8")
            )
            if not self._index.profile_ids:
                self._index.profile_ids = ["default"]
            if self._index.active_profile_id not in self._index.profile_ids:
                self._index.active_profile_id = self._index.profile_ids[0]
            return

        # Migrate legacy Phase 3 `saves/profile.json` & `saves/active_run.json` seamlessly!
        default_dir = self.profiles_dir / "default"
        default_dir.mkdir(parents=True, exist_ok=True)
        legacy_profile = self.saves_root / "profile.json"
        legacy_run = self.saves_root / "active_run.json"
        if legacy_profile.exists() and not (default_dir / "profile.json").exists():
            shutil.copy2(legacy_profile, default_dir / "profile.json")
        if legacy_run.exists() and not (default_dir / "active_run.json").exists():
            shutil.copy2(legacy_run, default_dir / "active_run.json")

        self._index = ProfileIndexData(active_profile_id="default", profile_ids=["default"])
        self._save_index()

    def _save_index(self) -> None:
        self.saves_root.mkdir(parents=True, exist_ok=True)
        tmp = self.index_path.with_suffix(".tmp")
        tmp.write_text(self._index.model_dump_json(indent=2), encoding="utf-8")
        os.replace(tmp, self.index_path)

    @property
    def active_profile_id(self) -> str:
        return self._index.active_profile_id

    def profile_dir(self, profile_id: str) -> Path:
        return self.profiles_dir / profile_id

    def progression_store(self, profile_id: str | None = None) -> ProgressionStore:
        pid = self._index.active_profile_id if profile_id is None else profile_id
        return ProgressionStore(self.profile_dir(pid) / "profile.json")

    def run_save_store(self, profile_id: str | None = None) -> RunSaveStore:
        pid = self._index.active_profile_id if profile_id is None else profile_id
        return RunSaveStore(self.profile_dir(pid) / "active_run.json")

    def load_active(self, db: GameDatabase) -> ProfileSaveData:
        store = self.progression_store()
        profile = store.load(db)
        if not (self.profile_dir(self.active_profile_id) / "profile.json").exists():
            store.save(profile)
        return profile

    def list_profiles(self, db: GameDatabase) -> list[ProfileSummary]:
        summaries: list[ProfileSummary] = []
        for pid in self._index.profile_ids:
            store = self.progression_store(pid)
            data = store.load(db)
            run_store = self.run_save_store(pid)
            summaries.append(
                ProfileSummary(
                    profile_id=pid,
                    name=data.profile_name,
                    highest_danger=data.highest_danger_unlocked,
                    total_runs=data.total_runs,
                    total_victories=data.total_victories,
                    achievements_count=len(data.unlocked_achievements),
                    has_active_run=run_store.exists(),
                    is_active=(pid == self._index.active_profile_id),
                )
            )
        return summaries

    def _unique_id(self, name: str) -> str:
        base = _slugify(name)
        candidate = base
        counter = 2
        existing = set(self._index.profile_ids)
        while candidate in existing:
            candidate = f"{base}_{counter}"
            counter += 1
        return candidate

    def create_profile(self, name: str, db: GameDatabase, *, activate: bool = True) -> str:
        pid = self._unique_id(name)
        self.profile_dir(pid).mkdir(parents=True, exist_ok=True)
        profile = ProfileSaveData(profile_name=name.strip() or pid)
        profile.ensure_defaults(db)
        self.progression_store(pid).save(profile)
        self._index.profile_ids.append(pid)
        if activate:
            self._index.active_profile_id = pid
        self._save_index()
        return pid

    def duplicate_profile(
        self, source_id: str, new_name: str, db: GameDatabase, *, activate: bool = False
    ) -> str:
        if source_id not in self._index.profile_ids:
            raise KeyError(f"Unknown profile_id: {source_id}")
        new_id = self._unique_id(new_name)
        src_dir = self.profile_dir(source_id)
        dst_dir = self.profile_dir(new_id)
        dst_dir.mkdir(parents=True, exist_ok=True)

        source_data = self.progression_store(source_id).load(db)
        copied_data = source_data.model_copy(deep=True)
        copied_data.profile_name = new_name.strip() or f"{source_data.profile_name} Copy"
        self.progression_store(new_id).save(copied_data)

        src_run = src_dir / "active_run.json"
        if src_run.exists():
            shutil.copy2(src_run, dst_dir / "active_run.json")

        self._index.profile_ids.append(new_id)
        if activate:
            self._index.active_profile_id = new_id
        self._save_index()
        return new_id

    def switch_profile(self, profile_id: str, db: GameDatabase) -> ProfileSaveData:
        if profile_id not in self._index.profile_ids:
            raise KeyError(f"Unknown profile_id: {profile_id}")
        self._index.active_profile_id = profile_id
        self._save_index()
        return self.load_active(db)

    def rename_profile(self, profile_id: str, new_name: str, db: GameDatabase) -> bool:
        if profile_id not in self._index.profile_ids or not new_name.strip():
            return False
        store = self.progression_store(profile_id)
        data = store.load(db)
        data.profile_name = new_name.strip()
        store.save(data)
        return True

    def delete_profile(self, profile_id: str) -> bool:
        """Delete a profile directory. Refuses to delete the last remaining profile."""
        if profile_id not in self._index.profile_ids or len(self._index.profile_ids) <= 1:
            return False
        self._index.profile_ids = [p for p in self._index.profile_ids if p != profile_id]
        if self._index.active_profile_id == profile_id:
            self._index.active_profile_id = self._index.profile_ids[0]
        self._save_index()
        pdir = self.profile_dir(profile_id)
        if pdir.exists():
            shutil.rmtree(pdir)
        return True
