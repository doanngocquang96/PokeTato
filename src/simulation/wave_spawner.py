from __future__ import annotations

from dataclasses import dataclass, field

from src.core.rng import SeededRNG
from src.simulation.entities import SpawnTelegraph
from src.simulation.player import Player
from src.systems.data_loader import EnemyDef, WaveDef, WaveKind
from src.systems.difficulty import get_danger_config

MAX_STANDARD_WAVE = 20


@dataclass(frozen=True, slots=True)
class WaveSpawnSpec:
    wave_number: int
    kind: WaveKind
    duration: float
    spawn_interval: float
    group_min: int
    group_max: int
    enemy_weights: dict[str, float]
    max_active_enemies: int = 160
    boss_or_elite_ids: tuple[str, ...] = ()
    base_tree_count: int = 3


def resolve_wave_spec(
    wave_number: int,
    *,
    danger_level: int = 0,
    wave_defs: dict[int, WaveDef] | None = None,
) -> WaveSpawnSpec:
    """Resolve Wave 1..20 (from Crash Zone waves.json + Danger 0..5) or Endless Wave 21+."""
    w = max(1, wave_number)
    danger = get_danger_config(danger_level)

    if w <= MAX_STANDARD_WAVE:
        wdef = wave_defs.get(w) if wave_defs else None
        if wdef is not None:
            kind = wdef.kind
            duration = wdef.duration
            spawn_interval = wdef.spawn_interval
            group_min = wdef.group_min
            group_max = wdef.group_max
            max_active = wdef.max_active
            base_trees = wdef.base_trees
            weights = dict(wdef.enemy_weights)
        else:
            kind = WaveKind.BOSS if w == MAX_STANDARD_WAVE else WaveKind.NORMAL
            duration = 90.0 if w == MAX_STANDARD_WAVE else min(60.0, 20.0 + (w - 1) * 3.0)
            spawn_interval = max(0.55, 1.30 - (w - 1) * 0.035)
            group_min = min(10, 2 + w // 2)
            group_max = min(16, 4 + w // 2)
            max_active = 180
            base_trees = 3 if w < 5 else (4 if w < 11 else 5)
            weights = {"baby_alien": 0.5, "spitter": 0.25, "charger": 0.25}

        # Apply Danger Horde overrides
        if w in danger.horde_waves and kind != WaveKind.BOSS:
            kind = WaveKind.HORDE
            spawn_interval = max(0.45, spawn_interval * 0.72)
            group_min = int(round(group_min * 1.35))
            group_max = int(round(group_max * 1.45))
            max_active = max(max_active, 200)

        # Resolve Elites / Bosses by Danger level
        boss_ids: list[str] = []
        if w == MAX_STANDARD_WAVE:
            kind = WaveKind.BOSS
            boss_ids.append("overlord_boss")
            if danger.twin_boss_wave_20:
                boss_ids.append("twin_warden_boss")
        elif w in danger.elite_waves:
            kind = WaveKind.ELITE
            boss_ids.append("colossus_elite" if w >= 17 else "butcher_elite")

        return WaveSpawnSpec(
            wave_number=w,
            kind=kind,
            duration=duration,
            spawn_interval=spawn_interval,
            group_min=group_min,
            group_max=group_max,
            enemy_weights=weights,
            max_active_enemies=max_active,
            boss_or_elite_ids=tuple(boss_ids),
            base_tree_count=base_trees,
        )

    # Endless Mode (Wave 21+): infinite escalation with periodic Elites & Horde waves
    extra = w - MAX_STANDARD_WAVE
    is_elite = extra % 3 == 0
    is_horde = not is_elite and (extra % 2 == 1)
    kind = WaveKind.ELITE if is_elite else (WaveKind.HORDE if is_horde else WaveKind.NORMAL)
    boss_ids = (
        ["overlord_boss", "colossus_elite"]
        if (extra % 5 == 0)
        else (["butcher_elite" if extra % 2 == 0 else "colossus_elite"] if is_elite else [])
    )
    return WaveSpawnSpec(
        wave_number=w,
        kind=kind,
        duration=60.0,
        spawn_interval=max(0.38, (0.58 if is_horde else 0.70) - extra * 0.01),
        group_min=min(18, 9 + extra // 2),
        group_max=min(26, 14 + extra // 2),
        enemy_weights={
            "fly": 0.16,
            "spitter": 0.16,
            "charger": 0.16,
            "bruiser": 0.16,
            "buffer": 0.12,
            "mummy": 0.12,
            "horned_charger": 0.12,
        },
        max_active_enemies=210,
        boss_or_elite_ids=tuple(boss_ids),
        base_tree_count=5,
    )


def get_wave_spec(wave_number: int) -> WaveSpawnSpec:
    return resolve_wave_spec(wave_number)


@dataclass(slots=True)
class WaveSpawner:
    """Drives periodic enemy group telegraphs (`X` warnings) and Elite/Boss spawns across waves."""

    wave_number: int = 1
    spec: WaveSpawnSpec = field(default_factory=lambda: get_wave_spec(1))
    spawn_timer: float = 0.4
    boss_spawned: bool = False
    telegraph_duration: float = 0.85
    safe_player_distance: float = 175.0
    arena_margin: float = 44.0

    def reset_for_wave(
        self,
        wave_number: int,
        *,
        danger_level: int = 0,
        wave_defs: dict[int, WaveDef] | None = None,
    ) -> WaveSpawnSpec:
        self.wave_number = wave_number
        self.spec = resolve_wave_spec(wave_number, danger_level=danger_level, wave_defs=wave_defs)
        self.spawn_timer = 0.35
        self.boss_spawned = False
        return self.spec

    def update(
        self,
        dt: float,
        *,
        wave_time_remaining: float,
        active_enemy_count: int,
        pending_telegraph_count: int,
        players: list[Player],
        arena_width: float,
        arena_height: float,
        enemy_defs: dict[str, EnemyDef],
        rng: SeededRNG,
        enemy_count_multiplier: float = 1.0,
    ) -> list[SpawnTelegraph]:
        if wave_time_remaining <= 1.2 or not enemy_defs:
            return []

        telegraphs: list[SpawnTelegraph] = []

        if not self.boss_spawned and self.spec.boss_or_elite_ids:
            self.boss_spawned = True
            for boss_id in self.spec.boss_or_elite_ids:
                if boss_id not in enemy_defs:
                    continue
                edef = enemy_defs[boss_id]
                sx, sy = self._pick_safe_spot(
                    self.arena_margin,
                    max(self.arena_margin + 1.0, arena_width - self.arena_margin),
                    self.arena_margin,
                    max(self.arena_margin + 1.0, arena_height - self.arena_margin),
                    (self.safe_player_distance + 60.0) ** 2,
                    players,
                    rng,
                )
                telegraphs.append(
                    SpawnTelegraph(
                        x=sx,
                        y=sy,
                        enemy_id=boss_id,
                        radius=edef.radius,
                        remaining_time=0.95,
                        duration=0.95,
                    )
                )

        self.spawn_timer -= dt
        if self.spawn_timer > 0.0:
            return telegraphs

        self.spawn_timer += self.spec.spawn_interval
        current_total = active_enemy_count + pending_telegraph_count + len(telegraphs)
        if current_total >= self.spec.max_active_enemies:
            return telegraphs

        base_count = rng.randint(self.spec.group_min, self.spec.group_max)
        scaled_count = max(1, int(round(base_count * max(0.5, enemy_count_multiplier))))
        count = min(scaled_count, self.spec.max_active_enemies - current_total)
        telegraphs.extend(
            self.create_telegraphs(
                count,
                players=players,
                arena_width=arena_width,
                arena_height=arena_height,
                enemy_defs=enemy_defs,
                rng=rng,
            )
        )
        return telegraphs

    def create_telegraphs(
        self,
        count: int,
        *,
        players: list[Player],
        arena_width: float,
        arena_height: float,
        enemy_defs: dict[str, EnemyDef],
        rng: SeededRNG,
    ) -> list[SpawnTelegraph]:
        valid_ids = [eid for eid in self.spec.enemy_weights if eid in enemy_defs]
        if not valid_ids:
            valid_ids = list(enemy_defs.keys())
        weights = [self.spec.enemy_weights.get(eid, 1.0) for eid in valid_ids]

        telegraphs: list[SpawnTelegraph] = []
        min_x = self.arena_margin
        max_x = max(min_x + 1.0, arena_width - self.arena_margin)
        min_y = self.arena_margin
        max_y = max(min_y + 1.0, arena_height - self.arena_margin)
        safe_sq = self.safe_player_distance * self.safe_player_distance

        for _ in range(max(0, count)):
            enemy_id = rng.weighted_choice(valid_ids, weights)
            enemy_def = enemy_defs[enemy_id]
            sx, sy = self._pick_safe_spot(min_x, max_x, min_y, max_y, safe_sq, players, rng)
            telegraphs.append(
                SpawnTelegraph(
                    x=sx,
                    y=sy,
                    enemy_id=enemy_id,
                    radius=enemy_def.radius,
                    remaining_time=self.telegraph_duration,
                    duration=self.telegraph_duration,
                )
            )
        return telegraphs

    @staticmethod
    def _pick_safe_spot(
        min_x: float,
        max_x: float,
        min_y: float,
        max_y: float,
        safe_sq: float,
        players: list[Player],
        rng: SeededRNG,
    ) -> tuple[float, float]:
        best_x = rng.uniform(min_x, max_x)
        best_y = rng.uniform(min_y, max_y)
        for _ in range(10):
            cx = rng.uniform(min_x, max_x)
            cy = rng.uniform(min_y, max_y)
            too_close = False
            for p in players:
                if not p.alive:
                    continue
                dx = cx - p.x
                dy = cy - p.y
                if dx * dx + dy * dy < safe_sq:
                    too_close = True
                    break
            if not too_close:
                return (cx, cy)
            best_x, best_y = cx, cy
        return (best_x, best_y)
