from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field


class AccessibilityConfig(BaseModel):
    """Persisted accessibility sliders (25%..200%) & Retry Wave toggle."""

    model_config = ConfigDict(extra="forbid")

    enemy_hp_pct: float = Field(default=100.0, ge=25.0, le=200.0)
    enemy_damage_pct: float = Field(default=100.0, ge=25.0, le=200.0)
    enemy_speed_pct: float = Field(default=100.0, ge=25.0, le=200.0)
    retry_wave_enabled: bool = True

    @property
    def hp_scale(self) -> float:
        return self.enemy_hp_pct / 100.0

    @property
    def damage_scale(self) -> float:
        return self.enemy_damage_pct / 100.0

    @property
    def speed_scale(self) -> float:
        return self.enemy_speed_pct / 100.0


@dataclass(frozen=True, slots=True)
class DangerConfig:
    level: int
    label: str
    description: str
    enemy_hp_mult: float
    enemy_damage_mult: float
    enemy_count_mult: float
    elite_waves: tuple[int, ...]
    horde_waves: tuple[int, ...]
    twin_boss_wave_20: bool = False


DANGER_CONFIGS: dict[int, DangerConfig] = {
    0: DangerConfig(
        level=0,
        label="Danger 0",
        description="Standard Crash Zone (1 Boss on Wave 20).",
        enemy_hp_mult=1.0,
        enemy_damage_mult=1.0,
        enemy_count_mult=1.0,
        elite_waves=(),
        horde_waves=(9,),
    ),
    1: DangerConfig(
        level=1,
        label="Danger 1",
        description="New enemies appear, +10% enemy count, Elite on Wave 14.",
        enemy_hp_mult=1.05,
        enemy_damage_mult=1.05,
        enemy_count_mult=1.10,
        elite_waves=(14,),
        horde_waves=(9,),
    ),
    2: DangerConfig(
        level=2,
        label="Danger 2",
        description="+15% enemy HP, +10% dmg, Horde Wave 11, Elite Wave 14.",
        enemy_hp_mult=1.15,
        enemy_damage_mult=1.10,
        enemy_count_mult=1.12,
        elite_waves=(14,),
        horde_waves=(11,),
    ),
    3: DangerConfig(
        level=3,
        label="Danger 3",
        description="+25% HP, +15% dmg, +15% enemies, Elites on Waves 11 & 17.",
        enemy_hp_mult=1.25,
        enemy_damage_mult=1.15,
        enemy_count_mult=1.15,
        elite_waves=(11, 17),
        horde_waves=(12,),
    ),
    4: DangerConfig(
        level=4,
        label="Danger 4",
        description="+35% HP, +25% dmg, +20% enemies, Elites 14 & 18, double Horde.",
        enemy_hp_mult=1.35,
        enemy_damage_mult=1.25,
        enemy_count_mult=1.20,
        elite_waves=(14, 18),
        horde_waves=(11, 15),
    ),
    5: DangerConfig(
        level=5,
        label="Danger 5",
        description="+50% HP, +35% dmg, +25% enemies, 3 Elites & TWIN BOSSES Wave 20!",
        enemy_hp_mult=1.50,
        enemy_damage_mult=1.35,
        enemy_count_mult=1.25,
        elite_waves=(11, 14, 17),
        horde_waves=(12, 16),
        twin_boss_wave_20=True,
    ),
}


def get_danger_config(level: int) -> DangerConfig:
    clamped = max(0, min(5, level))
    return DANGER_CONFIGS[clamped]


@dataclass(frozen=True, slots=True)
class EndlessScaling:
    hp_mult: float
    damage_mult: float
    speed_mult: float
    shop_price_mult: float


def compute_endless_scaling(wave_number: int) -> EndlessScaling:
    """Infinite scaling formula for Endless Mode (Wave 21+)."""
    if wave_number <= 20:
        return EndlessScaling(hp_mult=1.0, damage_mult=1.0, speed_mult=1.0, shop_price_mult=1.0)
    k = wave_number - 20
    return EndlessScaling(
        hp_mult=1.0 + 0.35 * k + 0.045 * (k * k),
        damage_mult=1.0 + 0.18 * k + 0.015 * (k * k),
        speed_mult=min(1.65, 1.0 + 0.025 * k),
        shop_price_mult=1.0 + 0.16 * k + 0.012 * (k * k),
    )
