"""All simulation entities for the 480x270 Pokémon x Brotato arena."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MoveInstance:
    data: dict
    tier: int = 1
    cursed: bool = False
    cooldown: float = 0.0
    recoil: float = 0.0
    total_damage: int = 0

    @property
    def move_id(self) -> str:
        return self.data["id"]

    @property
    def name(self) -> str:
        return self.data["name"]

    def tier_cfg(self) -> dict:
        tiers = self.data["tiers"]
        key = str(self.tier)
        if key in tiers:
            return tiers[key]
        return next(iter(tiers.values()))

    def sell_price(self) -> int:
        base = self.tier_cfg().get("price", 18)
        return max(6, int(base * 0.5))


@dataclass
class Player:
    line_data: dict
    stage_data: dict
    x: float
    y: float
    hp: float = 24.0
    xp: float = 0.0
    level: int = 1
    materials: int = 35
    dir_idx: int = 0
    walk_phase: float = 0.0
    invuln_timer: float = 0.0
    hit_flash: float = 0.0
    evo_flash: float = 0.0
    lifesteal_cd: float = 0.0
    regen_accum: float = 0.0
    teleport_cd: float = 0.0
    passive_timer: float = 0.0
    wave_kill_bonus: int = 0
    moves: list[MoveInstance] = field(default_factory=list)
    items: list[dict] = field(default_factory=list)
    upgrade_mods: dict[str, int] = field(default_factory=dict)
    banned_ids: set[str] = field(default_factory=set)
    everstone: bool = False
    pending_levels: int = 0
    pending_evolution: tuple[dict, dict] | None = None

    @property
    def pid(self) -> int:
        return int(self.stage_data["pid"])

    @property
    def name(self) -> str:
        return self.stage_data["name"]

    @property
    def move_slots(self) -> int:
        return int(self.stage_data.get("move_slots", 6))

    @property
    def hurtbox(self) -> float:
        return float(self.stage_data.get("hurtbox", 6))

    @property
    def hooks(self) -> set[str]:
        return set(self.stage_data.get("hooks", []))

    def xp_needed(self) -> float:
        # Tuned so a player naturally hits Lv 10 around Wave 8-9 and Lv 20 around Wave 17-19!
        return float(10 + (self.level - 1) * 7 + int((self.level - 1) ** 1.25))


@dataclass
class Enemy:
    enemy_id: str
    name: str
    ai: str
    x: float
    y: float
    hp: float
    max_hp: float
    damage: float
    speed: float
    radius: float
    xp: int
    mat: int
    cursed: bool = False
    is_boss: bool = False
    is_elite: bool = False
    hit_flash: float = 0.0
    shoot_cd: float = 1.6
    charge_cd: float = 2.4
    charge_vx: float = 0.0
    charge_vy: float = 0.0
    charge_timer: float = 0.0
    burn_timer: float = 0.0
    burn_dps: float = 0.0
    slow_timer: float = 0.0
    poison_timer: float = 0.0
    vx: float = 0.0
    vy: float = 0.0


@dataclass
class Projectile:
    x: float
    y: float
    vx: float
    vy: float
    damage: float
    color: tuple[int, int, int]
    core: tuple[int, int, int]
    radius: float = 3.0
    life: float = 1.2
    from_enemy: bool = False
    crit: bool = False
    pierce: int = 0
    bounces: int = 0
    blast_r: float = 0.0
    knockback: float = 0.0
    status: str | None = None
    homing: bool = False
    boomerang: bool = False
    return_timer: float = 0.0
    source_move: MoveInstance | None = None
    hit_ids: set[int] = field(default_factory=set)


@dataclass
class MeleeSlash:
    x: float
    y: float
    angle: float
    radius: float
    color: tuple[int, int, int]
    core: tuple[int, int, int]
    life: float = 0.22
    max_life: float = 0.22
    thrust: bool = False


@dataclass
class LightningBolt:
    points: list[tuple[float, float]]
    color: tuple[int, int, int]
    life: float = 0.18
    width: int = 2


@dataclass
class Explosion:
    x: float
    y: float
    radius: float
    color: tuple[int, int, int]
    core: tuple[int, int, int]
    life: float = 0.34
    max_life: float = 0.34


@dataclass
class Structure:
    kind: str  # "turret_magnet", "turret_seed", "mine_rock"
    x: float
    y: float
    damage: float
    cooldown: float
    max_cd: float
    range: float
    blast_r: float = 26.0
    source_move: MoveInstance | None = None


@dataclass
class Drop:
    kind: str  # "gem", "berry", "crate", "mecha_gear"
    x: float
    y: float
    value: int = 1
    life: float = 45.0


@dataclass
class SpawnMarker:
    enemy_cfg: dict
    x: float
    y: float
    timer: float = 0.9
    cursed: bool = False
    is_elite: bool = False
    is_boss: bool = False


@dataclass
class Hazard:
    kind: str  # "acid", "hole", "black_hole"
    x: float
    y: float
    rx: float
    ry: float
    life: float = 999.0
    damage: float = 6.0


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    life: float = 0.65
    crit: bool = False
