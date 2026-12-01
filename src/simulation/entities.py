from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from src.systems.data_loader import EnemyBehavior


class ProjectileOwner(StrEnum):
    PLAYER = "player"
    ENEMY = "enemy"


class ChargerPhase(StrEnum):
    APPROACH = "approach"
    WINDUP = "windup"
    DASH = "dash"
    RECOVER = "recover"


class StructureKind(StrEnum):
    TURRET = "turret"
    LANDMINE = "landmine"


@dataclass(slots=True)
class SpawnTelegraph:
    """Red X warning indicator before an enemy spawns into the arena."""

    x: float
    y: float
    enemy_id: str
    radius: float
    remaining_time: float = 0.85
    duration: float = 0.85


@dataclass(slots=True)
class Enemy:
    """Active enemy entity in the simulation."""

    entity_id: int
    template_id: str
    name: str
    behavior: EnemyBehavior
    x: float
    y: float
    radius: float
    hp: float
    max_hp: float
    damage: float
    speed: float
    material_drop: int
    vx: float = 0.0
    vy: float = 0.0
    knockback_vx: float = 0.0
    knockback_vy: float = 0.0
    hit_flash_timer: float = 0.0
    ai_timer: float = 0.0
    charger_phase: ChargerPhase = ChargerPhase.APPROACH
    charge_dir_x: float = 0.0
    charge_dir_y: float = 0.0
    # Elemental Burning DoT state
    burn_dps: float = 0.0
    burn_remaining: float = 0.0
    burn_tick_timer: float = 0.0
    burn_owner_player_id: int | None = None
    is_boss_or_elite: bool = False
    alive: bool = True


@dataclass(slots=True)
class Projectile:
    """Pooled projectile for both player ranged weapons, turrets, and enemy shooters."""

    entity_id: int = 0
    owner: ProjectileOwner = ProjectileOwner.PLAYER
    owner_player_id: int | None = None
    weapon_instance_id: str | None = None
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    radius: float = 5.0
    damage: float = 1.0
    is_crit: bool = False
    knockback: float = 0.0
    pierce_left: int = 0
    bounce_left: int = 0
    burn_dps: float = 0.0
    burn_duration: float = 0.0
    explosion_radius: float = 0.0
    is_structure_shot: bool = False
    lifetime: float = 0.0
    hit_enemy_ids: set[int] = field(default_factory=set)
    active: bool = False


def reset_projectile(proj: Projectile) -> None:
    proj.entity_id = 0
    proj.owner = ProjectileOwner.PLAYER
    proj.owner_player_id = None
    proj.weapon_instance_id = None
    proj.x = 0.0
    proj.y = 0.0
    proj.vx = 0.0
    proj.vy = 0.0
    proj.radius = 5.0
    proj.damage = 1.0
    proj.is_crit = False
    proj.knockback = 0.0
    proj.pierce_left = 0
    proj.bounce_left = 0
    proj.burn_dps = 0.0
    proj.burn_duration = 0.0
    proj.explosion_radius = 0.0
    proj.is_structure_shot = False
    proj.lifetime = 0.0
    proj.hit_enemy_ids.clear()
    proj.active = False


@dataclass(slots=True)
class MaterialDrop:
    """Pooled collectible material orb dropped by defeated enemies."""

    entity_id: int = 0
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    value: int = 1
    radius: float = 6.0
    magnet_player_id: int | None = None
    active: bool = False


def reset_material_drop(drop: MaterialDrop) -> None:
    drop.entity_id = 0
    drop.x = 0.0
    drop.y = 0.0
    drop.vx = 0.0
    drop.vy = 0.0
    drop.value = 1
    drop.radius = 6.0
    drop.magnet_player_id = None
    drop.active = False


@dataclass(slots=True)
class TreeEntity:
    """Destructible neutral arena tree that drops Healing Fruits and Crates."""

    entity_id: int
    x: float
    y: float
    radius: float = 20.0
    hp: float = 12.0
    max_hp: float = 12.0
    hit_flash_timer: float = 0.0
    alive: bool = True


@dataclass(slots=True)
class ConsumableDrop:
    """Healing Fruit dropped by Trees or lucky enemies."""

    entity_id: int
    x: float
    y: float
    heal_amount: float = 3.0
    radius: float = 8.0
    magnet_player_id: int | None = None
    active: bool = True


@dataclass(slots=True)
class CrateDrop:
    """Item Crate dropped by Trees, Elites, or lucky kills; opened between waves."""

    entity_id: int
    x: float
    y: float
    radius: float = 11.0
    magnet_player_id: int | None = None
    active: bool = True


@dataclass(slots=True)
class StructureEntity:
    """Player-owned stationary structure (Turret or Landmine) scaling with Engineering."""

    entity_id: int
    kind: StructureKind
    owner_player_id: int
    x: float
    y: float
    radius: float = 14.0
    tier: int = 1
    cooldown: float = 0.0
    aim_angle: float = 0.0
    trigger_radius: float = 28.0
    explosion_radius: float = 105.0
    alive: bool = True


@dataclass(slots=True)
class ExplosionVfx:
    """Short-lived AoE blast visual ring rendered in WorldRenderer."""

    x: float
    y: float
    radius: float
    elapsed: float = 0.0
    duration: float = 0.24


@dataclass(slots=True)
class DamageNumber:
    """Transient floating combat text entry consumed by the renderer."""

    x: float = 0.0
    y: float = 0.0
    vy: float = -48.0
    text: str = ""
    is_crit: bool = False
    is_player_hit: bool = False
    is_dodge: bool = False
    is_heal: bool = False
    is_burn: bool = False
    lifetime: float = 0.55
    max_lifetime: float = 0.55
    active: bool = False


def reset_damage_number(num: DamageNumber) -> None:
    num.x = 0.0
    num.y = 0.0
    num.vy = -48.0
    num.text = ""
    num.is_crit = False
    num.is_player_hit = False
    num.is_dodge = False
    num.is_heal = False
    num.is_burn = False
    num.lifetime = 0.55
    num.max_lifetime = 0.55
    num.active = False


@dataclass(slots=True)
class MeleeThrust:
    """Active melee stab/thrust sweep visual & hit-tracking state."""

    player_id: int
    weapon_instance_id: str
    origin_x: float
    origin_y: float
    dir_x: float
    dir_y: float
    reach: float
    width: float
    damage: float
    is_crit: bool
    knockback: float
    elapsed: float = 0.0
    duration: float = 0.16
    hit_enemy_ids: set[int] = field(default_factory=set)
