from __future__ import annotations

import math
from dataclasses import dataclass, field

from src.core.event_bus import (
    DamageEvent,
    EventBus,
    HealEvent,
    KillEvent,
    LevelUpEvent,
    PickupMaterialEvent,
    WaveEndEvent,
    WaveStartEvent,
)
from src.core.input import PlayerInput
from src.core.rng import SeededRNG
from src.engine.physics import (
    circle_separation_vector,
    circles_overlap,
    point_segment_distance_sq,
)
from src.engine.pool import ObjectPool
from src.engine.spatial_hash import SpatialHashGrid
from src.simulation.entities import (
    ChargerPhase,
    ConsumableDrop,
    CrateDrop,
    DamageNumber,
    Enemy,
    ExplosionVfx,
    MaterialDrop,
    MeleeThrust,
    Projectile,
    ProjectileOwner,
    SpawnTelegraph,
    StructureEntity,
    StructureKind,
    TreeEntity,
    reset_damage_number,
    reset_material_drop,
    reset_projectile,
)
from src.simulation.instances import ItemInstance, WeaponInstance
from src.simulation.player import Player
from src.simulation.stats import ComputedStats, StatId, StatModifier
from src.simulation.wave_spawner import MAX_STANDARD_WAVE, WaveSpawner
from src.systems.data_loader import (
    EnemyBehavior,
    EnemyDef,
    GameDatabase,
    WaveKind,
    WeaponAttackKind,
    WeaponDef,
    WeaponTierStats,
)
from src.systems.difficulty import (
    AccessibilityConfig,
    compute_endless_scaling,
    get_danger_config,
)
from src.systems.hooks import HookRegistry, create_default_hook_registry
from src.systems.weapon_sets import compute_weapon_set_modifiers

BASE_PICKUP_RANGE = 115.0
WEAPON_ORBIT_RADIUS = 38.0
PLAYER_PROJECTILE_SPEED = 660.0
TURRET_PROJECTILE_SPEED = 560.0
ENEMY_PROJECTILE_SPEED = 270.0
LIFE_STEAL_INTERNAL_COOLDOWN = 0.10


@dataclass(slots=True)
class ArenaBounds:
    width: float = 1600.0
    height: float = 1200.0


@dataclass(slots=True)
class World:
    """Headless simulation container.

    Guarantees:
    - Zero dependency on pygame / rendering / audio.
    - Multi-player ready from Day 1 (`players: list[Player]`).
    - Deterministic via local `SeededRNG` (separate forked streams per subsystem).
    - SpatialHashGrid + ObjectPools for 60+ FPS with 100+ simultaneous enemies.
    - Full Phase 2 combat: 16+ stats, HookRegistry, Weapon Set Bonuses, Trees,
      Consumables, Crates, Turrets/Landmines, Burn/Bounce/Explosions, Elites & Wave 20 Boss.
    """

    seed: int = 1337
    arena: ArenaBounds = field(default_factory=ArenaBounds)
    db: GameDatabase | None = None
    event_bus: EventBus = field(default_factory=EventBus)
    hook_registry: HookRegistry = field(default_factory=create_default_hook_registry)

    rng: SeededRNG = field(init=False)
    combat_rng: SeededRNG = field(init=False)
    shop_rng: SeededRNG = field(init=False)
    spawn_rng: SeededRNG = field(init=False)

    players: list[Player] = field(default_factory=list)
    enemies: list[Enemy] = field(default_factory=list)
    trees: list[TreeEntity] = field(default_factory=list)
    structures: list[StructureEntity] = field(default_factory=list)
    telegraphs: list[SpawnTelegraph] = field(default_factory=list)
    projectiles: list[Projectile] = field(default_factory=list)
    melee_thrusts: list[MeleeThrust] = field(default_factory=list)
    materials: list[MaterialDrop] = field(default_factory=list)
    consumables: list[ConsumableDrop] = field(default_factory=list)
    crates: list[CrateDrop] = field(default_factory=list)
    explosions: list[ExplosionVfx] = field(default_factory=list)
    damage_numbers: list[DamageNumber] = field(default_factory=list)

    wave_spawner: WaveSpawner = field(default_factory=WaveSpawner)
    map_id: str = "crash_zone"
    danger_level: int = 0
    endless_mode: bool = False
    accessibility: AccessibilityConfig = field(default_factory=AccessibilityConfig)
    unlocked_item_ids: set[str] | None = None
    banned_item_ids: set[str] = field(default_factory=set)
    max_bans_per_run: int = 5
    bans_used: int = 0
    enemy_kills_by_id: dict[str, int] = field(default_factory=dict)
    wave_number: int = 1
    current_wave_kind: WaveKind = WaveKind.NORMAL
    wave_time_remaining: float = 20.0
    wave_active: bool = False
    wave_completed: bool = False
    run_victory: bool = False
    tick_count: int = 0
    total_kills: int = 0
    pending_screen_shake: float = 0.0

    item_modifier_lookup: dict[str, list[StatModifier]] = field(default_factory=dict)
    weapon_modifier_lookup: dict[str, list[StatModifier]] = field(default_factory=dict)

    enemy_grid: SpatialHashGrid[Enemy] = field(default_factory=lambda: SpatialHashGrid(128.0))
    material_grid: SpatialHashGrid[MaterialDrop] = field(
        default_factory=lambda: SpatialHashGrid(128.0)
    )
    projectile_pool: ObjectPool[Projectile] = field(
        default_factory=lambda: ObjectPool(Projectile, reset=reset_projectile, initial_capacity=128)
    )
    material_pool: ObjectPool[MaterialDrop] = field(
        default_factory=lambda: ObjectPool(
            MaterialDrop, reset=reset_material_drop, initial_capacity=128
        )
    )
    damage_number_pool: ObjectPool[DamageNumber] = field(
        default_factory=lambda: ObjectPool(
            DamageNumber, reset=reset_damage_number, initial_capacity=64
        )
    )

    _next_entity_id: int = 1
    _next_weapon_uid: int = 1
    _next_item_uid: int = 1
    _enemy_by_id: dict[int, Enemy] = field(default_factory=dict)
    _pending_players: list[Player] = field(default_factory=list)
    _pending_remove_player_ids: set[int] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.rng = SeededRNG(self.seed)
        self.combat_rng = self.rng.fork("combat")
        self.shop_rng = self.rng.fork("shop")
        self.spawn_rng = self.rng.fork("spawn")
        if self.db is not None:
            for item_id, item_def in self.db.items.items():
                self.item_modifier_lookup.setdefault(
                    item_id,
                    [m.to_runtime(source=f"item_tpl:{item_id}") for m in item_def.modifiers],
                )
            for wid, w_def in self.db.weapons.items():
                self.weapon_modifier_lookup.setdefault(
                    wid,
                    [m.to_runtime(source=f"weapon_tpl:{wid}") for m in w_def.passive_modifiers],
                )

    def _alloc_id(self) -> int:
        eid = self._next_entity_id
        self._next_entity_id += 1
        return eid

    @property
    def bans_remaining(self) -> int:
        return max(0, self.max_bans_per_run - self.bans_used)

    def ban_item(self, item_id: str) -> bool:
        """Ban an item template for the rest of the current run (New Dawn Ban system)."""
        if self.bans_remaining <= 0 or item_id in self.banned_item_ids:
            return False
        self.banned_item_ids.add(item_id)
        self.bans_used += 1
        return True

    def record_item_effect(
        self,
        player: Player,
        template_id: str,
        *,
        damage: float = 0.0,
        healing: float = 0.0,
        materials: int = 0,
        triggers: int = 1,
    ) -> None:
        """Attribute combat/economy effectiveness to the first matching ItemInstance."""
        for item in player.items:
            if item.template_id == template_id:
                item.tracked_damage += max(0.0, damage)
                item.tracked_healing += max(0.0, healing)
                item.tracked_materials += max(0, materials)
                item.tracked_triggers += max(0, triggers)
                return

    def get_enemy_by_id(self, entity_id: int) -> Enemy | None:
        return self._enemy_by_id.get(entity_id)

    def active_bosses(self) -> list[Enemy]:
        return [e for e in self.enemies if e.alive and e.is_boss_or_elite]

    def consume_screen_shake(self) -> float:
        shake = self.pending_screen_shake
        self.pending_screen_shake = 0.0
        return shake

    @property
    def all_players_dead(self) -> bool:
        return bool(self.players) and all(not p.alive for p in self.players)

    def average_player_position(self) -> tuple[float, float]:
        alive = [p for p in self.players if p.alive]
        targets = alive if alive else self.players
        if not targets:
            return (self.arena.width * 0.5, self.arena.height * 0.5)
        sx = sum(p.x for p in targets) / len(targets)
        sy = sum(p.y for p in targets) / len(targets)
        return (sx, sy)

    def player_stats(self, player: Player) -> ComputedStats:
        extra: list[StatModifier] = []
        if self.db is not None and player.weapons:
            extra.extend(compute_weapon_set_modifiers(player.weapons, self.db.weapons))
        if abs(player.damage_pct_per_weapon) > 1e-6 and player.weapons:
            extra.append(
                StatModifier(
                    stat=StatId.DAMAGE_PCT,
                    value=player.damage_pct_per_weapon * len(player.weapons),
                    source="character:weapon_count_penalty",
                )
            )
        return player.stats(
            item_modifier_lookup=self.item_modifier_lookup,
            weapon_modifier_lookup=self.weapon_modifier_lookup,
            extra_modifiers=extra if extra else None,
        )

    def rebuild_player_hooks(self, player: Player) -> None:
        """Cleanly reinstall all character, weapon, and item hooks for a player."""
        owner_key = f"player_hooks:{player.player_id}"
        self.event_bus.unsubscribe_owner(owner_key)
        player.reset_hook_flags()
        if self.db is None:
            return

        char_def = self.db.characters.get(player.character_id)
        if char_def is not None:
            for href in char_def.hooks:
                self.hook_registry.install(href.hook_id, self, player, href.params, owner_key)

        for weapon in player.weapons:
            wdef = self.db.weapons.get(weapon.template_id)
            if wdef is None:
                continue
            for href in wdef.hooks:
                params = dict(href.params)
                if href.hook_id == "wrench_spawn_turret":
                    params["turret_tier"] = weapon.tier
                self.hook_registry.install(href.hook_id, self, player, params, owner_key)

        for item in player.items:
            idef = self.db.items.get(item.template_id)
            if idef is None:
                continue
            for _ in range(item.effect_stacks):
                for href in idef.hooks:
                    self.hook_registry.install(href.hook_id, self, player, href.params, owner_key)

    def spawn_player(
        self,
        character_id: str,
        *,
        x: float | None = None,
        y: float | None = None,
        base_modifiers: list[StatModifier] | None = None,
        immediate: bool = True,
    ) -> Player:
        existing_ids = {p.player_id for p in self.players} | {
            p.player_id for p in self._pending_players
        }
        player_id = 0
        while player_id in existing_ids:
            player_id += 1

        px = self.arena.width * 0.5 if x is None else x
        py = self.arena.height * 0.5 if y is None else y
        player = Player(player_id=player_id, character_id=character_id, x=px, y=py)
        if base_modifiers is not None:
            player.permanent_modifiers.extend(base_modifiers)
        elif self.db is not None and character_id in self.db.characters:
            char_def = self.db.characters[character_id]
            player.permanent_modifiers.extend(
                m.to_runtime(source=f"character:{char_def.id}") for m in char_def.modifiers
            )
        computed = self.player_stats(player)
        player.hp = computed.get(StatId.MAX_HP)

        if immediate:
            self.players.append(player)
        else:
            self._pending_players.append(player)
        self.rebuild_player_hooks(player)
        return player

    def equip_weapon(
        self, player: Player, template_id: str, *, tier: int = 1
    ) -> WeaponInstance | None:
        """Equip a weapon instance if player has an available weapon slot."""
        p_stats = self.player_stats(player)
        if len(player.weapons) >= p_stats.weapon_slots():
            return None
        uid = f"w_{self._next_weapon_uid}"
        self._next_weapon_uid += 1
        weapon = WeaponInstance(instance_id=uid, template_id=template_id, tier=tier)
        player.weapons.append(weapon)
        player.mark_stats_dirty()
        self.rebuild_player_hooks(player)
        return weapon

    def remove_weapon(self, player: Player, weapon_index: int) -> WeaponInstance | None:
        if weapon_index < 0 or weapon_index >= len(player.weapons):
            return None
        removed = player.weapons.pop(weapon_index)
        player.mark_stats_dirty()
        self.rebuild_player_hooks(player)
        return removed

    def add_item(
        self,
        player: Player,
        template_id: str,
        *,
        is_cursed: bool = False,
        curse_multiplier: float = 1.0,
    ) -> ItemInstance:
        uid = f"i_{self._next_item_uid}"
        self._next_item_uid += 1
        inst = ItemInstance(
            instance_id=uid,
            template_id=template_id,
            is_cursed=is_cursed,
            curse_multiplier=curse_multiplier,
        )
        player.items.append(inst)
        player.mark_stats_dirty()
        self.rebuild_player_hooks(player)
        return inst

    def queue_remove_player(self, player_id: int) -> None:
        self._pending_remove_player_ids.add(player_id)

    def start_wave(self, wave_number: int, duration: float | None = None) -> None:
        self._clear_wave_entities()
        wave_defs = self.db.waves if self.db is not None else None
        spec = self.wave_spawner.reset_for_wave(
            wave_number, danger_level=self.danger_level, wave_defs=wave_defs
        )
        self.wave_number = wave_number
        self.current_wave_kind = spec.kind
        self.wave_time_remaining = spec.duration if duration is None else duration
        self.wave_active = True
        self.wave_completed = False
        if wave_number <= MAX_STANDARD_WAVE:
            self.run_victory = False
        else:
            self.endless_mode = True

        cx = self.arena.width * 0.5
        cy = self.arena.height * 0.5
        spacing = 56.0
        extra_trees = 0
        for idx, player in enumerate(self.players):
            offset = (idx - (len(self.players) - 1) * 0.5) * spacing
            player.x = max(player.radius, min(self.arena.width - player.radius, cx + offset))
            player.y = cy
            player.alive = True
            player.invuln_timer = 0.0
            player.hit_flash_timer = 0.0
            player.hp_regen_timer = 0.0
            player.life_steal_cooldown = 0.0
            player.landmine_timer = 1.5
            extra_trees += player.extra_trees_per_wave
            p_stats = self.player_stats(player)
            player.hp = p_stats.get(StatId.MAX_HP)
            for w in player.weapons:
                w.cooldown_remaining = 0.0
                w.recoil_offset = 0.0
                w.thrust_offset = 0.0

        self._spawn_wave_trees(spec.base_tree_count + extra_trees)
        self.event_bus.emit(WaveStartEvent(wave_number=wave_number))

    def _spawn_wave_trees(self, count: int) -> None:
        margin = 90.0
        for _ in range(max(0, count)):
            tx = self.spawn_rng.uniform(margin, max(margin + 1.0, self.arena.width - margin))
            ty = self.spawn_rng.uniform(margin, max(margin + 1.0, self.arena.height - margin))
            hp = 10.0 + self.wave_number * 2.5
            self.trees.append(TreeEntity(entity_id=self._alloc_id(), x=tx, y=ty, hp=hp, max_hp=hp))

    def spawn_turret_for_player(
        self, player: Player, *, tier: int = 1, x: float | None = None, y: float | None = None
    ) -> StructureEntity:
        cx = self.arena.width * 0.5
        cy = self.arena.height * 0.5
        if x is not None and y is not None:
            sx = max(50.0, min(self.arena.width - 50.0, x))
            sy = max(50.0, min(self.arena.height - 50.0, y))
        elif player.turrets_spawn_close:
            angle = self.spawn_rng.uniform(0.0, math.tau)
            dist = self.spawn_rng.uniform(60.0, 150.0)
            sx = max(70.0, min(self.arena.width - 70.0, cx + math.cos(angle) * dist))
            sy = max(70.0, min(self.arena.height - 70.0, cy + math.sin(angle) * dist))
        else:
            sx = self.spawn_rng.uniform(110.0, max(111.0, self.arena.width - 110.0))
            sy = self.spawn_rng.uniform(110.0, max(111.0, self.arena.height - 110.0))
        turret = StructureEntity(
            entity_id=self._alloc_id(),
            kind=StructureKind.TURRET,
            owner_player_id=player.player_id,
            x=sx,
            y=sy,
            tier=tier,
            cooldown=0.35,
        )
        self.structures.append(turret)
        return turret

    def zap_random_enemy(self, player_id: int, *, damage: float) -> bool:
        """Deal instant Luck-scaled damage to a random alive enemy (Lucky / Cyberball)."""
        alive = [e for e in self.enemies if e.alive]
        if not alive:
            return False
        target = self.combat_rng.choice(alive)
        self._apply_damage_to_enemy(
            enemy=target,
            amount=max(1.0, damage),
            is_crit=False,
            knockback=0.0,
            dir_x=0.0,
            dir_y=0.0,
            attacker_player_id=player_id,
            weapon_instance_id=None,
            allow_life_steal=False,
        )
        return True

    def spawn_landmine_for_player(
        self, player: Player, *, x: float | None = None, y: float | None = None
    ) -> StructureEntity:
        sx = self.spawn_rng.uniform(90.0, max(91.0, self.arena.width - 90.0)) if x is None else x
        sy = self.spawn_rng.uniform(90.0, max(91.0, self.arena.height - 90.0)) if y is None else y
        mine = StructureEntity(
            entity_id=self._alloc_id(),
            kind=StructureKind.LANDMINE,
            owner_player_id=player.player_id,
            x=sx,
            y=sy,
            radius=10.0,
            trigger_radius=30.0,
            explosion_radius=110.0,
        )
        self.structures.append(mine)
        return mine

    def spawn_enemy_immediate(self, enemy_id: str, x: float, y: float) -> Enemy | None:
        if self.db is None or enemy_id not in self.db.enemies:
            return None
        edef = self.db.enemies[enemy_id]
        enemy = self._build_enemy(edef, x, y)
        self.enemies.append(enemy)
        self._enemy_by_id[enemy.entity_id] = enemy
        return enemy

    def spawn_stress_burst(self, count: int) -> int:
        if self.db is None or not self.db.enemies:
            return 0
        telegraphs = self.wave_spawner.create_telegraphs(
            count,
            players=self.players,
            arena_width=self.arena.width,
            arena_height=self.arena.height,
            enemy_defs=self.db.enemies,
            rng=self.spawn_rng,
        )
        spawned = 0
        for t in telegraphs:
            if self.spawn_enemy_immediate(t.enemy_id, t.x, t.y) is not None:
                spawned += 1
        return spawned

    def _build_enemy(self, edef: EnemyDef, x: float, y: float) -> Enemy:
        wave_idx = max(0, self.wave_number - 1)
        danger = get_danger_config(self.danger_level)
        endless = compute_endless_scaling(self.wave_number)
        hp_scale = danger.enemy_hp_mult * endless.hp_mult * self.accessibility.hp_scale
        dmg_scale = danger.enemy_damage_mult * endless.damage_mult * self.accessibility.damage_scale
        spd_scale = endless.speed_mult * self.accessibility.speed_scale

        max_hp = max(1.0, (edef.base_hp + edef.hp_per_wave * wave_idx) * hp_scale)
        damage = max(1.0, (edef.damage + edef.damage_per_wave * wave_idx) * dmg_scale)
        speed = max(10.0, edef.speed * spd_scale)
        is_boss = edef.behavior in (EnemyBehavior.ELITE, EnemyBehavior.BOSS)
        ai_timer = (
            self.spawn_rng.uniform(0.6, 1.4)
            if edef.behavior == EnemyBehavior.SHOOTER
            else (1.8 if is_boss else 0.0)
        )
        return Enemy(
            entity_id=self._alloc_id(),
            template_id=edef.id,
            name=edef.name,
            behavior=edef.behavior,
            x=max(edef.radius, min(self.arena.width - edef.radius, x)),
            y=max(edef.radius, min(self.arena.height - edef.radius, y)),
            radius=edef.radius,
            hp=max_hp,
            max_hp=max_hp,
            damage=damage,
            speed=speed,
            material_drop=edef.material_drop,
            ai_timer=ai_timer,
            is_boss_or_elite=is_boss,
        )

    @staticmethod
    def weapon_orbit_position(player: Player, index: int, total: int) -> tuple[float, float]:
        if total <= 0:
            return (player.x, player.y)
        angle = (math.tau * index / total) - (math.pi * 0.5)
        return (
            player.x + math.cos(angle) * WEAPON_ORBIT_RADIUS,
            player.y + math.sin(angle) * WEAPON_ORBIT_RADIUS,
        )

    def apply_burn(
        self, enemy: Enemy, *, dps: float, duration: float, source_player_id: int | None
    ) -> None:
        if not enemy.alive or dps <= 0.0 or duration <= 0.0:
            return
        enemy.burn_dps = max(enemy.burn_dps, dps)
        enemy.burn_remaining = max(enemy.burn_remaining, duration)
        enemy.burn_owner_player_id = source_player_id
        if enemy.burn_tick_timer <= 0.0:
            enemy.burn_tick_timer = 0.5

    def trigger_explosion(
        self,
        *,
        x: float,
        y: float,
        base_radius: float,
        base_damage: float,
        owner_player_id: int | None,
        use_engineering_only: bool = False,
    ) -> int:
        """Detonate an AoE explosion affecting enemies & trees within scaled radius."""
        size_mult = 1.0
        dmg_mult = 1.0
        if owner_player_id is not None:
            owner = self._find_player(owner_player_id)
            if owner is not None:
                p_stats = self.player_stats(owner)
                size_mult = max(0.3, 1.0 + p_stats.get(StatId.EXPLOSION_SIZE_PCT) / 100.0)
                if not use_engineering_only:
                    dmg_mult = max(
                        0.2,
                        (1.0 + p_stats.get(StatId.EXPLOSION_DAMAGE_PCT) / 100.0)
                        * (1.0 + p_stats.get(StatId.DAMAGE_PCT) / 100.0),
                    )
                else:
                    dmg_mult = max(0.2, 1.0 + p_stats.get(StatId.EXPLOSION_DAMAGE_PCT) / 100.0)

        radius = base_radius * size_mult
        final_damage = max(1.0, base_damage * dmg_mult)
        self.explosions.append(ExplosionVfx(x=x, y=y, radius=radius))
        self.pending_screen_shake = max(self.pending_screen_shake, min(10.0, radius * 0.045))

        hits = 0
        for enemy in self.enemy_grid.query_radius(x, y, radius):
            if not enemy.alive:
                continue
            dx = enemy.x - x
            dy = enemy.y - y
            dist = math.hypot(dx, dy)
            ndx = dx / dist if dist > 1e-4 else 1.0
            ndy = dy / dist if dist > 1e-4 else 0.0
            self._apply_damage_to_enemy(
                enemy=enemy,
                amount=final_damage,
                is_crit=False,
                knockback=14.0,
                dir_x=ndx,
                dir_y=ndy,
                attacker_player_id=owner_player_id,
                weapon_instance_id=None,
                allow_life_steal=False,
            )
            hits += 1

        for tree in self.trees:
            if tree.alive and circles_overlap(x, y, radius, tree.x, tree.y, tree.radius):
                self._damage_tree(tree, final_damage, owner_player_id)

        return hits

    def heal_player(self, player: Player, amount: float) -> float:
        if not player.alive or amount <= 0.0:
            return 0.0
        max_hp = self.player_stats(player).get(StatId.MAX_HP)
        before = player.hp
        player.hp = min(max_hp, player.hp + amount)
        healed = player.hp - before
        if healed > 0.0:
            self.event_bus.emit(HealEvent(player_id=player.player_id, amount=healed))
            self._spawn_damage_number(
                x=player.x,
                y=player.y - player.radius - 6.0,
                text=f"+{max(1, int(round(healed)))}",
                is_heal=True,
            )
        return healed

    def _find_player(self, player_id: int) -> Player | None:
        for p in self.players:
            if p.player_id == player_id:
                return p
        return None

    def step(self, dt: float, inputs: dict[int, PlayerInput] | None = None) -> None:
        """Advance simulation by one fixed timestep `dt`."""
        self.tick_count += 1
        input_map = inputs or {}

        self._update_players(dt, input_map)
        self._update_spawner_and_telegraphs(dt)
        self._rebuild_spatial_grids()
        self._update_weapons(dt, input_map)
        self._update_structures(dt)
        self._update_melee_thrusts(dt)
        self._update_projectiles(dt)
        self._update_enemies(dt)
        self._update_trees(dt)
        self._update_materials(dt)
        self._update_consumables_and_crates(dt)
        self._update_explosions_and_damage_numbers(dt)
        self._cleanup_dead_entities()
        self._flush_deferred()

        if self.wave_active and not self.all_players_dead:
            if self.wave_time_remaining > 0.0:
                self.wave_time_remaining = max(0.0, self.wave_time_remaining - dt)
            if self.wave_time_remaining <= 0.0:
                self._complete_wave()

    def _update_players(self, dt: float, input_map: dict[int, PlayerInput]) -> None:
        for player in self.players:
            if not player.alive:
                continue
            if player.invuln_timer > 0.0:
                player.invuln_timer = max(0.0, player.invuln_timer - dt)
            if player.hit_flash_timer > 0.0:
                player.hit_flash_timer = max(0.0, player.hit_flash_timer - dt)
            if player.life_steal_cooldown > 0.0:
                player.life_steal_cooldown = max(0.0, player.life_steal_cooldown - dt)

            p_stats = self.player_stats(player)

            # Passive HP Regen (authentic tick-based formula)
            regen = p_stats.get(StatId.HP_REGEN)
            if regen > 0.0 and player.hp < p_stats.get(StatId.MAX_HP):
                interval = 5.0 / (1.0 + max(0.0, regen - 1.0) * 0.22)
                player.hp_regen_timer += dt
                if player.hp_regen_timer >= interval:
                    player.hp_regen_timer -= interval
                    self.heal_player(player, 1.0)
            else:
                player.hp_regen_timer = 0.0

            # Periodic Landmine spawning (from Landmines item hook)
            if self.wave_active and player.landmine_count > 0 and player.landmine_interval > 0.0:
                player.landmine_timer -= dt
                if player.landmine_timer <= 0.0:
                    player.landmine_timer = player.landmine_interval / max(1, player.landmine_count)
                    self.spawn_landmine_for_player(player)

            p_input = input_map.get(player.player_id)
            if p_input is None:
                continue
            dx, dy = p_input.normalized_move()
            if dx != 0.0 or dy != 0.0:
                if abs(dx) > 1e-4:
                    player.facing_x = 1.0 if dx > 0.0 else -1.0
                speed = p_stats.move_speed_px_per_sec()
                player.x = max(
                    player.radius,
                    min(self.arena.width - player.radius, player.x + dx * speed * dt),
                )
                player.y = max(
                    player.radius,
                    min(self.arena.height - player.radius, player.y + dy * speed * dt),
                )

    def _update_spawner_and_telegraphs(self, dt: float) -> None:
        if self.wave_active and self.db is not None and self.db.enemies:
            danger = get_danger_config(self.danger_level)
            enemy_pct = sum(
                self.player_stats(p).get(StatId.ENEMY_COUNT_PCT) for p in self.players if p.alive
            )
            new_telegraphs = self.wave_spawner.update(
                dt,
                wave_time_remaining=self.wave_time_remaining,
                active_enemy_count=len(self.enemies),
                pending_telegraph_count=len(self.telegraphs),
                players=self.players,
                arena_width=self.arena.width,
                arena_height=self.arena.height,
                enemy_defs=self.db.enemies,
                rng=self.spawn_rng,
                enemy_count_multiplier=(1.0 + enemy_pct / 100.0) * danger.enemy_count_mult,
            )
            if new_telegraphs:
                self.telegraphs.extend(new_telegraphs)

        if not self.telegraphs:
            return

        remaining: list[SpawnTelegraph] = []
        for t in self.telegraphs:
            t.remaining_time -= dt
            if t.remaining_time <= 0.0:
                self.spawn_enemy_immediate(t.enemy_id, t.x, t.y)
            else:
                remaining.append(t)
        self.telegraphs = remaining

    def _rebuild_spatial_grids(self) -> None:
        self.enemy_grid.clear()
        for enemy in self.enemies:
            if enemy.alive:
                self.enemy_grid.insert(enemy, enemy.x, enemy.y, enemy.radius)

        self.material_grid.clear()
        for drop in self.materials:
            if drop.active:
                self.material_grid.insert(drop, drop.x, drop.y, drop.radius)

    def _get_weapon_tier(self, wdef: WeaponDef, tier: int) -> WeaponTierStats:
        for t in wdef.tiers:
            if t.tier == tier:
                return t
        return wdef.tiers[0]

    def _nearest_tree(self, x: float, y: float, max_range: float) -> TreeEntity | None:
        best: TreeEntity | None = None
        best_d2 = max_range * max_range
        for tree in self.trees:
            if not tree.alive:
                continue
            dx = tree.x - x
            dy = tree.y - y
            d2 = dx * dx + dy * dy
            if d2 <= best_d2:
                best_d2 = d2
                best = tree
        return best

    def _update_weapons(self, dt: float, input_map: dict[int, PlayerInput]) -> None:
        if self.db is None:
            return
        for player in self.players:
            if not player.alive or not player.weapons:
                continue
            p_stats = self.player_stats(player)
            p_input = input_map.get(player.player_id)
            total_w = len(player.weapons)

            for idx, weapon in enumerate(player.weapons):
                if weapon.cooldown_remaining > 0.0:
                    weapon.cooldown_remaining = max(0.0, weapon.cooldown_remaining - dt)
                if weapon.recoil_offset > 0.0:
                    weapon.recoil_offset = max(0.0, weapon.recoil_offset - 55.0 * dt)
                if weapon.thrust_offset > 0.0:
                    weapon.thrust_offset = max(0.0, weapon.thrust_offset - 520.0 * dt)

                wdef = self.db.weapons.get(weapon.template_id)
                if wdef is None:
                    continue
                tier_stats = self._get_weapon_tier(wdef, weapon.tier)
                wx, wy = self.weapon_orbit_position(player, idx, total_w)

                range_scale = 0.5 if wdef.attack_kind == WeaponAttackKind.MELEE else 1.0
                eff_range = max(60.0, tier_stats.range + p_stats.get(StatId.RANGE) * range_scale)

                manual_aim = (
                    p_input is not None
                    and p_input.manual_aim_x is not None
                    and p_input.manual_aim_y is not None
                )
                target_enemy: Enemy | None = None
                target_tree: TreeEntity | None = None
                aim_dx = 0.0
                aim_dy = 0.0
                has_aim = False

                if manual_aim and p_input is not None:
                    assert p_input.manual_aim_x is not None
                    assert p_input.manual_aim_y is not None
                    aim_dx = p_input.manual_aim_x - wx
                    aim_dy = p_input.manual_aim_y - wy
                    dist = math.hypot(aim_dx, aim_dy)
                    if dist > 1e-4:
                        aim_dx /= dist
                        aim_dy /= dist
                        weapon.aim_angle = math.atan2(aim_dy, aim_dx)
                        has_aim = True
                else:
                    target_enemy = self.enemy_grid.find_nearest(
                        wx, wy, eff_range, predicate=lambda e: e.alive
                    )
                    if target_enemy is not None:
                        aim_dx = target_enemy.x - wx
                        aim_dy = target_enemy.y - wy
                    else:
                        target_tree = self._nearest_tree(wx, wy, eff_range)
                        if target_tree is not None:
                            aim_dx = target_tree.x - wx
                            aim_dy = target_tree.y - wy
                    if target_enemy is not None or target_tree is not None:
                        dist = math.hypot(aim_dx, aim_dy)
                        if dist > 1e-4:
                            aim_dx /= dist
                            aim_dy /= dist
                            weapon.aim_angle = math.atan2(aim_dy, aim_dx)
                            has_aim = True

                if not has_aim or weapon.cooldown_remaining > 0.0:
                    continue
                if not manual_aim and target_enemy is None and target_tree is None:
                    continue

                atk_spd_mult = max(0.25, 1.0 + p_stats.get(StatId.ATTACK_SPEED) / 100.0)
                weapon.cooldown_remaining = tier_stats.cooldown / atk_spd_mult

                raw_dmg = tier_stats.base_damage
                for stat_id, coeff in wdef.scaling.items():
                    raw_dmg += p_stats.get(stat_id) * coeff

                # Weapon-specific declarative hooks (Stick bonus, burn, blast, multi-pellet)
                burn_dps = 0.0
                burn_duration = 0.0
                explosion_radius = 0.0
                pellets = 1
                spread_deg = 0.0
                for href in wdef.hooks:
                    if href.hook_id == "stick_bonus_per_stick":
                        per_copy = float(href.params.get("damage_per_copy", 4.0))
                        extra_copies = max(
                            0,
                            sum(1 for w in player.weapons if w.template_id == weapon.template_id)
                            - 1,
                        )
                        raw_dmg += per_copy * extra_copies
                    elif href.hook_id == "weapon_burn_on_hit":
                        burn_dps = max(
                            1.0,
                            float(href.params.get("base_dps", 4.0))
                            + p_stats.get(StatId.ELEMENTAL_DAMAGE),
                        )
                        burn_duration = float(href.params.get("duration", 3.5))
                    elif href.hook_id == "weapon_explosive_hit":
                        explosion_radius = float(href.params.get("radius", 110.0))
                    elif href.hook_id == "weapon_multi_pellet":
                        pellets = max(1, int(href.params.get("pellets", 1)))
                        spread_deg = float(href.params.get("spread_deg", 18.0))

                if weapon.is_cursed:
                    raw_dmg *= weapon.curse_multiplier
                dmg_pct_mult = max(0.2, 1.0 + p_stats.get(StatId.DAMAGE_PCT) / 100.0)
                damage = max(1.0, raw_dmg * dmg_pct_mult)

                crit_prob = (p_stats.get(StatId.CRIT_CHANCE) + tier_stats.crit_chance_bonus) / 100.0
                is_crit = self.combat_rng.chance(crit_prob)
                if is_crit:
                    damage *= tier_stats.crit_multiplier

                knockback = max(0.0, tier_stats.knockback + p_stats.get(StatId.KNOCKBACK))

                if wdef.attack_kind == WeaponAttackKind.RANGED:
                    base_angle = math.atan2(aim_dy, aim_dx)
                    spread_rad = math.radians(spread_deg)
                    for p_idx in range(pellets):
                        offset = (
                            0.0 if pellets == 1 else ((p_idx / (pellets - 1)) - 0.5) * spread_rad
                        )
                        ang = base_angle + offset
                        self._fire_player_projectile(
                            player=player,
                            weapon=weapon,
                            wx=wx,
                            wy=wy,
                            dir_x=math.cos(ang),
                            dir_y=math.sin(ang),
                            damage=damage,
                            is_crit=is_crit,
                            knockback=knockback,
                            pierce=max(0, int(p_stats.get(StatId.PIERCE))),
                            bounce=max(0, int(p_stats.get(StatId.BOUNCE))),
                            burn_dps=burn_dps,
                            burn_duration=burn_duration,
                            explosion_radius=explosion_radius,
                            eff_range=eff_range,
                        )
                    weapon.recoil_offset = 7.0
                elif wdef.attack_kind == WeaponAttackKind.MELEE:
                    reach = min(eff_range, 165.0)
                    self.melee_thrusts.append(
                        MeleeThrust(
                            player_id=player.player_id,
                            weapon_instance_id=weapon.instance_id,
                            origin_x=wx,
                            origin_y=wy,
                            dir_x=aim_dx,
                            dir_y=aim_dy,
                            reach=reach,
                            width=22.0,
                            damage=damage,
                            is_crit=is_crit,
                            knockback=knockback,
                        )
                    )
                    weapon.thrust_offset = min(reach * 0.42, 54.0)

    def _update_structures(self, dt: float) -> None:
        if not self.structures:
            return
        for struct in self.structures:
            if not struct.alive:
                continue
            owner = self._find_player(struct.owner_player_id)
            eng = self.player_stats(owner).get(StatId.ENGINEERING) if owner is not None else 0.0

            if struct.kind == StructureKind.TURRET:
                if struct.cooldown > 0.0:
                    struct.cooldown = max(0.0, struct.cooldown - dt)
                if struct.cooldown > 0.0:
                    continue
                target = self.enemy_grid.find_nearest(
                    struct.x, struct.y, 420.0, predicate=lambda e: e.alive
                )
                if target is None:
                    continue
                dx = target.x - struct.x
                dy = target.y - struct.y
                dist = math.hypot(dx, dy)
                if dist <= 1e-4:
                    continue
                ndx = dx / dist
                ndy = dy / dist
                struct.aim_angle = math.atan2(ndy, ndx)
                struct.cooldown = max(0.32, 0.92 - (struct.tier - 1) * 0.14)

                # Authentic Brotato rule: Structures scale with Engineering, NOT % Damage.
                dmg = max(1.0, (8.0 + eng * 0.8) * (1.0 + (struct.tier - 1) * 0.35))
                proj = self.projectile_pool.acquire()
                proj.entity_id = self._alloc_id()
                proj.owner = ProjectileOwner.PLAYER
                proj.owner_player_id = struct.owner_player_id
                proj.weapon_instance_id = None
                proj.x = struct.x + ndx * 12.0
                proj.y = struct.y + ndy * 12.0
                proj.vx = ndx * TURRET_PROJECTILE_SPEED
                proj.vy = ndy * TURRET_PROJECTILE_SPEED
                proj.radius = 5.0
                proj.damage = dmg
                proj.is_structure_shot = True
                proj.lifetime = 0.85
                proj.active = True
                self.projectiles.append(proj)

            elif struct.kind == StructureKind.LANDMINE:
                nearby = self.enemy_grid.query_radius(struct.x, struct.y, struct.trigger_radius)
                if any(e.alive for e in nearby):
                    struct.alive = False
                    mine_dmg = max(8.0, 12.0 + eng * 1.2)
                    self.trigger_explosion(
                        x=struct.x,
                        y=struct.y,
                        base_radius=struct.explosion_radius,
                        base_damage=mine_dmg,
                        owner_player_id=struct.owner_player_id,
                        use_engineering_only=True,
                    )

        self.structures = [s for s in self.structures if s.alive]

    def _fire_player_projectile(
        self,
        *,
        player: Player,
        weapon: WeaponInstance,
        wx: float,
        wy: float,
        dir_x: float,
        dir_y: float,
        damage: float,
        is_crit: bool,
        knockback: float,
        pierce: int,
        bounce: int,
        burn_dps: float,
        burn_duration: float,
        explosion_radius: float,
        eff_range: float,
    ) -> None:
        proj = self.projectile_pool.acquire()
        proj.entity_id = self._alloc_id()
        proj.owner = ProjectileOwner.PLAYER
        proj.owner_player_id = player.player_id
        proj.weapon_instance_id = weapon.instance_id
        proj.x = wx + dir_x * 12.0
        proj.y = wy + dir_y * 12.0
        proj.vx = dir_x * PLAYER_PROJECTILE_SPEED
        proj.vy = dir_y * PLAYER_PROJECTILE_SPEED
        proj.radius = 7.0 if explosion_radius > 0.0 else 5.5
        proj.damage = damage
        proj.is_crit = is_crit
        proj.knockback = knockback
        proj.pierce_left = pierce
        proj.bounce_left = bounce
        proj.burn_dps = burn_dps
        proj.burn_duration = burn_duration
        proj.explosion_radius = explosion_radius
        proj.lifetime = max(0.25, (eff_range * 1.15) / PLAYER_PROJECTILE_SPEED)
        proj.active = True
        self.projectiles.append(proj)

    def _fire_enemy_projectile(
        self, enemy: Enemy, dir_x: float, dir_y: float, *, speed: float = ENEMY_PROJECTILE_SPEED
    ) -> None:
        proj = self.projectile_pool.acquire()
        proj.entity_id = self._alloc_id()
        proj.owner = ProjectileOwner.ENEMY
        proj.owner_player_id = None
        proj.weapon_instance_id = None
        proj.x = enemy.x + dir_x * (enemy.radius + 4.0)
        proj.y = enemy.y + dir_y * (enemy.radius + 4.0)
        proj.vx = dir_x * speed
        proj.vy = dir_y * speed
        proj.radius = 6.5
        proj.damage = enemy.damage
        proj.lifetime = 3.2
        proj.active = True
        self.projectiles.append(proj)

    def _update_melee_thrusts(self, dt: float) -> None:
        if not self.melee_thrusts:
            return
        active_thrusts: list[MeleeThrust] = []
        for thrust in self.melee_thrusts:
            thrust.elapsed += dt
            progress = min(1.0, thrust.elapsed / thrust.duration)
            ext = (progress * 2.0) if progress <= 0.5 else (2.0 - progress * 2.0)
            tip_x = thrust.origin_x + thrust.dir_x * (thrust.reach * ext)
            tip_y = thrust.origin_y + thrust.dir_y * (thrust.reach * ext)

            min_x = min(thrust.origin_x, tip_x) - thrust.width
            max_x = max(thrust.origin_x, tip_x) + thrust.width
            min_y = min(thrust.origin_y, tip_y) - thrust.width
            max_y = max(thrust.origin_y, tip_y) + thrust.width

            candidates = self.enemy_grid.query_aabb(min_x, min_y, max_x, max_y)
            for enemy in candidates:
                if not enemy.alive or enemy.entity_id in thrust.hit_enemy_ids:
                    continue
                hit_r = thrust.width + enemy.radius
                dist_sq = point_segment_distance_sq(
                    enemy.x, enemy.y, thrust.origin_x, thrust.origin_y, tip_x, tip_y
                )
                if dist_sq <= hit_r * hit_r:
                    thrust.hit_enemy_ids.add(enemy.entity_id)
                    self._apply_damage_to_enemy(
                        enemy=enemy,
                        amount=thrust.damage,
                        is_crit=thrust.is_crit,
                        knockback=thrust.knockback,
                        dir_x=thrust.dir_x,
                        dir_y=thrust.dir_y,
                        attacker_player_id=thrust.player_id,
                        weapon_instance_id=thrust.weapon_instance_id,
                    )

            for tree in self.trees:
                if not tree.alive or tree.entity_id in thrust.hit_enemy_ids:
                    continue
                hit_r = thrust.width + tree.radius
                dist_sq = point_segment_distance_sq(
                    tree.x, tree.y, thrust.origin_x, thrust.origin_y, tip_x, tip_y
                )
                if dist_sq <= hit_r * hit_r:
                    thrust.hit_enemy_ids.add(tree.entity_id)
                    self._damage_tree(tree, thrust.damage, thrust.player_id)

            if thrust.elapsed < thrust.duration:
                active_thrusts.append(thrust)
        self.melee_thrusts = active_thrusts

    def _update_projectiles(self, dt: float) -> None:
        if not self.projectiles:
            return
        kept: list[Projectile] = []
        for proj in self.projectiles:
            if not proj.active:
                self.projectile_pool.release(proj)
                continue

            proj.x += proj.vx * dt
            proj.y += proj.vy * dt
            proj.lifetime -= dt

            out_of_bounds = (
                proj.x < -proj.radius
                or proj.x > self.arena.width + proj.radius
                or proj.y < -proj.radius
                or proj.y > self.arena.height + proj.radius
            )
            if proj.lifetime <= 0.0 or out_of_bounds:
                proj.active = False
                self.projectile_pool.release(proj)
                continue

            if proj.owner == ProjectileOwner.PLAYER:
                candidates = self.enemy_grid.query_radius(proj.x, proj.y, proj.radius)
                speed = math.hypot(proj.vx, proj.vy)
                dir_x = proj.vx / speed if speed > 1e-4 else 1.0
                dir_y = proj.vy / speed if speed > 1e-4 else 0.0
                hit_something = False

                for enemy in candidates:
                    if not enemy.alive or enemy.entity_id in proj.hit_enemy_ids:
                        continue
                    if circles_overlap(proj.x, proj.y, proj.radius, enemy.x, enemy.y, enemy.radius):
                        proj.hit_enemy_ids.add(enemy.entity_id)
                        hit_something = True
                        self._apply_damage_to_enemy(
                            enemy=enemy,
                            amount=proj.damage,
                            is_crit=proj.is_crit,
                            knockback=proj.knockback,
                            dir_x=dir_x,
                            dir_y=dir_y,
                            attacker_player_id=proj.owner_player_id,
                            weapon_instance_id=proj.weapon_instance_id,
                            allow_life_steal=not proj.is_structure_shot,
                        )
                        if proj.burn_dps > 0.0 and enemy.alive:
                            self.apply_burn(
                                enemy,
                                dps=proj.burn_dps,
                                duration=proj.burn_duration,
                                source_player_id=proj.owner_player_id,
                            )
                        if proj.explosion_radius > 0.0:
                            self.trigger_explosion(
                                x=proj.x,
                                y=proj.y,
                                base_radius=proj.explosion_radius,
                                base_damage=proj.damage * 0.75,
                                owner_player_id=proj.owner_player_id,
                            )

                        if proj.pierce_left > 0:
                            proj.pierce_left -= 1
                            proj.damage = max(1.0, proj.damage * 0.75)
                        elif proj.bounce_left > 0:
                            proj.bounce_left -= 1
                            hit_ids = proj.hit_enemy_ids

                            def _unhit_enemy(e: Enemy, seen: set[int] = hit_ids) -> bool:
                                return e.alive and e.entity_id not in seen

                            next_target = self.enemy_grid.find_nearest(
                                proj.x,
                                proj.y,
                                280.0,
                                predicate=_unhit_enemy,
                            )
                            if next_target is not None:
                                bdx = next_target.x - proj.x
                                bdy = next_target.y - proj.y
                                bdist = math.hypot(bdx, bdy)
                                if bdist > 1e-4:
                                    proj.vx = (bdx / bdist) * speed
                                    proj.vy = (bdy / bdist) * speed
                                    proj.lifetime = max(proj.lifetime, 0.45)
                                    break
                            proj.active = False
                            break
                        else:
                            proj.active = False
                            break

                # Also allow player projectiles to chop arena Trees
                if proj.active and not hit_something:
                    for tree in self.trees:
                        if not tree.alive or tree.entity_id in proj.hit_enemy_ids:
                            continue
                        if circles_overlap(
                            proj.x, proj.y, proj.radius, tree.x, tree.y, tree.radius
                        ):
                            proj.hit_enemy_ids.add(tree.entity_id)
                            self._damage_tree(tree, proj.damage, proj.owner_player_id)
                            if proj.pierce_left > 0:
                                proj.pierce_left -= 1
                            else:
                                proj.active = False
                            break
            else:
                for player in self.players:
                    if not player.alive:
                        continue
                    if circles_overlap(
                        proj.x, proj.y, proj.radius, player.x, player.y, player.radius
                    ):
                        self._apply_damage_to_player(player, proj.damage, source_id="enemy_bullet")
                        proj.active = False
                        break

            if proj.active:
                kept.append(proj)
            else:
                self.projectile_pool.release(proj)
        self.projectiles = kept

    def _try_life_steal(self, player_id: int | None) -> None:
        if player_id is None:
            return
        player = self._find_player(player_id)
        if player is None or not player.alive or player.life_steal_cooldown > 0.0:
            return
        p_stats = self.player_stats(player)
        ls = p_stats.get(StatId.LIFE_STEAL)
        if ls <= 0.0 or player.hp >= p_stats.get(StatId.MAX_HP):
            return
        if self.combat_rng.chance(min(1.0, ls / 100.0)):
            player.life_steal_cooldown = LIFE_STEAL_INTERNAL_COOLDOWN
            self.heal_player(player, 1.0)

    def _apply_damage_to_enemy(
        self,
        *,
        enemy: Enemy,
        amount: float,
        is_crit: bool,
        knockback: float,
        dir_x: float,
        dir_y: float,
        attacker_player_id: int | None,
        weapon_instance_id: str | None,
        allow_life_steal: bool = True,
        is_burn: bool = False,
    ) -> None:
        scaled_amount = amount
        if enemy.is_boss_or_elite and attacker_player_id is not None:
            owner = self._find_player(attacker_player_id)
            if owner is not None and owner.boss_damage_bonus_pct > 0.0:
                scaled_amount *= 1.0 + owner.boss_damage_bonus_pct / 100.0

        ev = DamageEvent(
            source_id=f"p{attacker_player_id}" if attacker_player_id is not None else None,
            target_id=f"e{enemy.entity_id}",
            amount=scaled_amount,
            is_crit=is_crit,
        )
        self.event_bus.emit(ev)
        if ev.cancelled or not enemy.alive:
            return

        enemy.hp -= ev.amount
        enemy.hit_flash_timer = 0.09
        if knockback > 0.0:
            kb_resist = 0.25 if enemy.is_boss_or_elite else 1.0
            impulse = knockback * 11.0 * kb_resist
            enemy.knockback_vx += dir_x * impulse
            enemy.knockback_vy += dir_y * impulse

        if allow_life_steal and not is_burn:
            self._try_life_steal(attacker_player_id)

        if attacker_player_id is not None and weapon_instance_id is not None:
            owner = self._find_player(attacker_player_id)
            if owner is not None:
                for w in owner.weapons:
                    if w.instance_id == weapon_instance_id:
                        w.total_damage_dealt += ev.amount
                        break

        self._spawn_damage_number(
            x=enemy.x,
            y=enemy.y - enemy.radius,
            text=str(max(1, int(round(ev.amount)))),
            is_crit=is_crit,
            is_burn=is_burn,
        )

        if enemy.hp <= 0.0:
            enemy.alive = False
            self.total_kills += 1
            self.enemy_kills_by_id[enemy.template_id] = (
                self.enemy_kills_by_id.get(enemy.template_id, 0) + 1
            )
            if attacker_player_id is not None and weapon_instance_id is not None:
                killer = self._find_player(attacker_player_id)
                if killer is not None:
                    for w in killer.weapons:
                        if w.instance_id == weapon_instance_id:
                            w.total_kills += 1
                            break
            if is_crit or enemy.is_boss_or_elite:
                self.pending_screen_shake = max(
                    self.pending_screen_shake, 9.0 if enemy.is_boss_or_elite else 2.5
                )
            self._drop_materials(enemy)
            self._maybe_drop_enemy_loot(enemy, attacker_player_id)
            self.event_bus.emit(
                KillEvent(
                    killer_player_id=attacker_player_id,
                    enemy_id=f"e{enemy.entity_id}",
                    was_crit=is_crit,
                )
            )
            # Killing all Wave 20 Bosses (including D5 Twin Bosses) immediately completes Wave 20!
            if (
                enemy.behavior == EnemyBehavior.BOSS
                and self.wave_number == MAX_STANDARD_WAVE
                and self.wave_active
                and not any(e.alive and e.behavior == EnemyBehavior.BOSS for e in self.enemies)
                and not any(t.enemy_id.endswith("_boss") for t in self.telegraphs)
            ):
                self.wave_time_remaining = 0.0

    def _maybe_drop_enemy_loot(self, enemy: Enemy, killer_player_id: int | None) -> None:
        luck = 0.0
        if killer_player_id is not None:
            owner = self._find_player(killer_player_id)
            if owner is not None:
                luck = self.player_stats(owner).get(StatId.LUCK)

        if enemy.is_boss_or_elite:
            self.crates.append(CrateDrop(entity_id=self._alloc_id(), x=enemy.x, y=enemy.y))
            return

        crate_chance = max(0.005, min(0.10, 0.012 + luck * 0.0008))
        fruit_chance = max(0.01, min(0.12, 0.025 + luck * 0.001))
        if self.combat_rng.chance(crate_chance):
            self.crates.append(CrateDrop(entity_id=self._alloc_id(), x=enemy.x, y=enemy.y))
        elif self.combat_rng.chance(fruit_chance):
            self.consumables.append(
                ConsumableDrop(entity_id=self._alloc_id(), x=enemy.x, y=enemy.y, heal_amount=3.0)
            )

    def _damage_tree(self, tree: TreeEntity, damage: float, attacker_player_id: int | None) -> None:
        if not tree.alive:
            return
        owner = self._find_player(attacker_player_id) if attacker_player_id is not None else None
        if owner is not None and owner.one_shot_trees:
            tree.hp = 0.0
            self.record_item_effect(owner, "lumberjack_shirt", triggers=1)
        else:
            tree.hp -= damage
        tree.hit_flash_timer = 0.09
        if tree.hp <= 0.0:
            tree.alive = False
            luck = self.player_stats(owner).get(StatId.LUCK) if owner is not None else 0.0
            self.consumables.append(
                ConsumableDrop(entity_id=self._alloc_id(), x=tree.x, y=tree.y, heal_amount=3.0)
            )
            crate_prob = max(0.10, min(0.75, 0.22 + luck * 0.005))
            if self.combat_rng.chance(crate_prob):
                self.crates.append(CrateDrop(entity_id=self._alloc_id(), x=tree.x + 14.0, y=tree.y))
            if owner is not None and owner.spawn_turret_on_tree_kill:
                self.spawn_turret_for_player(owner, tier=1, x=tree.x, y=tree.y)
                self.record_item_effect(owner, "pocket_factory", triggers=1)

    def _apply_damage_to_player(self, player: Player, raw_damage: float, *, source_id: str) -> None:
        if not player.alive or player.invuln_timer > 0.0 or player.godmode:
            return
        p_stats = self.player_stats(player)

        if self.combat_rng.chance(p_stats.effective_dodge_chance()):
            player.invuln_timer = 0.25
            self.event_bus.emit(
                DamageEvent(
                    source_id=source_id,
                    target_id=f"p{player.player_id}",
                    amount=0.0,
                    is_dodged=True,
                )
            )
            self._spawn_damage_number(
                x=player.x, y=player.y - player.radius - 4.0, text="DODGE", is_dodge=True
            )
            return

        final_damage = max(1.0, round(raw_damage * p_stats.armor_damage_multiplier()))
        ev = DamageEvent(
            source_id=source_id,
            target_id=f"p{player.player_id}",
            amount=final_damage,
        )
        self.event_bus.emit(ev)
        if ev.cancelled:
            return

        player.hp = max(0.0, player.hp - ev.amount)
        player.invuln_timer = 0.50
        player.hit_flash_timer = 0.16
        self.pending_screen_shake = max(self.pending_screen_shake, 8.0)

        self._spawn_damage_number(
            x=player.x,
            y=player.y - player.radius - 4.0,
            text=f"-{int(round(ev.amount))}",
            is_player_hit=True,
        )
        if player.hp <= 0.0:
            player.alive = False

    def _drop_materials(self, enemy: Enemy) -> None:
        if enemy.material_drop <= 0:
            return
        drop = self.material_pool.acquire()
        drop.entity_id = self._alloc_id()
        drop.x = enemy.x
        drop.y = enemy.y
        angle = self.combat_rng.uniform(0.0, math.tau)
        speed = self.combat_rng.uniform(45.0, 95.0)
        drop.vx = math.cos(angle) * speed
        drop.vy = math.sin(angle) * speed
        drop.value = enemy.material_drop
        drop.magnet_player_id = None
        drop.active = True
        self.materials.append(drop)

    def _spawn_damage_number(
        self,
        *,
        x: float,
        y: float,
        text: str,
        is_crit: bool = False,
        is_player_hit: bool = False,
        is_dodge: bool = False,
        is_heal: bool = False,
        is_burn: bool = False,
    ) -> None:
        if len(self.damage_numbers) >= 120:
            return
        num = self.damage_number_pool.acquire()
        num.x = x + self.combat_rng.uniform(-6.0, 6.0)
        num.y = y
        num.vy = -56.0 if is_crit else -42.0
        num.text = text
        num.is_crit = is_crit
        num.is_player_hit = is_player_hit
        num.is_dodge = is_dodge
        num.is_heal = is_heal
        num.is_burn = is_burn
        num.max_lifetime = 0.58 if is_crit else 0.45
        num.lifetime = num.max_lifetime
        num.active = True
        self.damage_numbers.append(num)

    def _nearest_alive_player(self, x: float, y: float) -> Player | None:
        best: Player | None = None
        best_dist_sq = float("inf")
        for p in self.players:
            if not p.alive:
                continue
            dx = p.x - x
            dy = p.y - y
            d2 = dx * dx + dy * dy
            if d2 < best_dist_sq:
                best_dist_sq = d2
                best = p
        return best

    def _update_enemies(self, dt: float) -> None:
        if not self.enemies:
            return
        kb_decay = math.exp(-10.0 * dt)

        for enemy in self.enemies:
            if not enemy.alive:
                continue
            if enemy.hit_flash_timer > 0.0:
                enemy.hit_flash_timer = max(0.0, enemy.hit_flash_timer - dt)

            # Elemental Burning DoT
            if enemy.burn_remaining > 0.0:
                enemy.burn_remaining = max(0.0, enemy.burn_remaining - dt)
                enemy.burn_tick_timer -= dt
                if enemy.burn_tick_timer <= 0.0:
                    enemy.burn_tick_timer += 0.5
                    self._apply_damage_to_enemy(
                        enemy=enemy,
                        amount=max(1.0, enemy.burn_dps * 0.5),
                        is_crit=False,
                        knockback=0.0,
                        dir_x=0.0,
                        dir_y=0.0,
                        attacker_player_id=enemy.burn_owner_player_id,
                        weapon_instance_id=None,
                        allow_life_steal=False,
                        is_burn=True,
                    )
                    if not enemy.alive:
                        continue
                if enemy.burn_remaining <= 0.0:
                    enemy.burn_dps = 0.0

            target = self._nearest_alive_player(enemy.x, enemy.y)
            if target is not None:
                dx = target.x - enemy.x
                dy = target.y - enemy.y
                dist = math.hypot(dx, dy)
                ndx = dx / dist if dist > 1e-4 else 0.0
                ndy = dy / dist if dist > 1e-4 else 0.0

                if enemy.behavior == EnemyBehavior.CHASER:
                    enemy.vx = ndx * enemy.speed
                    enemy.vy = ndy * enemy.speed

                elif enemy.behavior == EnemyBehavior.SHOOTER:
                    preferred_dist = 270.0
                    if dist > preferred_dist + 35.0:
                        enemy.vx = ndx * enemy.speed
                        enemy.vy = ndy * enemy.speed
                    elif dist < preferred_dist - 65.0:
                        enemy.vx = -ndx * enemy.speed * 0.65
                        enemy.vy = -ndy * enemy.speed * 0.65
                    else:
                        enemy.vx = -ndy * enemy.speed * 0.35
                        enemy.vy = ndx * enemy.speed * 0.35
                    enemy.ai_timer -= dt
                    if enemy.ai_timer <= 0.0 and dist <= 520.0:
                        enemy.ai_timer = 2.0
                        self._fire_enemy_projectile(enemy, ndx, ndy)

                elif enemy.behavior == EnemyBehavior.CHARGER:
                    if enemy.charger_phase == ChargerPhase.APPROACH:
                        enemy.vx = ndx * enemy.speed * 0.65
                        enemy.vy = ndy * enemy.speed * 0.65
                        if dist <= 285.0:
                            enemy.charger_phase = ChargerPhase.WINDUP
                            enemy.ai_timer = 0.52
                            enemy.charge_dir_x = ndx
                            enemy.charge_dir_y = ndy
                    elif enemy.charger_phase == ChargerPhase.WINDUP:
                        enemy.vx = 0.0
                        enemy.vy = 0.0
                        enemy.ai_timer -= dt
                        if enemy.ai_timer <= 0.0:
                            enemy.charger_phase = ChargerPhase.DASH
                            enemy.ai_timer = 0.42
                    elif enemy.charger_phase == ChargerPhase.DASH:
                        enemy.vx = enemy.charge_dir_x * enemy.speed * 2.5
                        enemy.vy = enemy.charge_dir_y * enemy.speed * 2.5
                        enemy.ai_timer -= dt
                        if enemy.ai_timer <= 0.0:
                            enemy.charger_phase = ChargerPhase.RECOVER
                            enemy.ai_timer = 0.72
                    else:
                        enemy.vx = ndx * enemy.speed * 0.25
                        enemy.vy = ndy * enemy.speed * 0.25
                        enemy.ai_timer -= dt
                        if enemy.ai_timer <= 0.0:
                            enemy.charger_phase = ChargerPhase.APPROACH

                elif enemy.behavior in (EnemyBehavior.ELITE, EnemyBehavior.BOSS):
                    enemy.vx = ndx * enemy.speed
                    enemy.vy = ndy * enemy.speed
                    enemy.ai_timer -= dt
                    if enemy.ai_timer <= 0.0:
                        is_final = enemy.behavior == EnemyBehavior.BOSS
                        enemy.ai_timer = 2.4 if is_final else 3.0
                        count = 8 if is_final else 5
                        base_angle = math.atan2(ndy, ndx)
                        for i in range(count):
                            ang = base_angle + (math.tau * i / count)
                            self._fire_enemy_projectile(
                                enemy, math.cos(ang), math.sin(ang), speed=245.0
                            )

            sep_x = 0.0
            sep_y = 0.0
            neighbors = self.enemy_grid.query_radius(enemy.x, enemy.y, enemy.radius * 1.15)
            checks = 0
            for other in neighbors:
                if other is enemy or not other.alive:
                    continue
                px, py = circle_separation_vector(
                    enemy.x, enemy.y, enemy.radius, other.x, other.y, other.radius
                )
                sep_x += px
                sep_y += py
                checks += 1
                if checks >= 6:
                    break

            enemy.x += (enemy.vx + enemy.knockback_vx) * dt + sep_x * 0.35
            enemy.y += (enemy.vy + enemy.knockback_vy) * dt + sep_y * 0.35
            enemy.knockback_vx *= kb_decay
            enemy.knockback_vy *= kb_decay

            enemy.x = max(enemy.radius, min(self.arena.width - enemy.radius, enemy.x))
            enemy.y = max(enemy.radius, min(self.arena.height - enemy.radius, enemy.y))

        for player in self.players:
            if not player.alive or player.invuln_timer > 0.0:
                continue
            nearby = self.enemy_grid.query_radius(player.x, player.y, player.radius + 4.0)
            for enemy in nearby:
                if not enemy.alive:
                    continue
                if circles_overlap(
                    player.x, player.y, player.radius, enemy.x, enemy.y, enemy.radius
                ):
                    self._apply_damage_to_player(
                        player, enemy.damage, source_id=f"e{enemy.entity_id}"
                    )
                    break

    def _update_trees(self, dt: float) -> None:
        if not self.trees:
            return
        for tree in self.trees:
            if tree.hit_flash_timer > 0.0:
                tree.hit_flash_timer = max(0.0, tree.hit_flash_timer - dt)
        self.trees = [t for t in self.trees if t.alive]

    def _update_materials(self, dt: float) -> None:
        if not self.materials:
            return
        drag = math.exp(-7.5 * dt)

        for player in self.players:
            if not player.alive:
                continue
            p_stats = self.player_stats(player)
            pickup_r = max(32.0, BASE_PICKUP_RANGE + p_stats.get(StatId.PICKUP_RANGE))
            nearby_drops = self.material_grid.query_radius(player.x, player.y, pickup_r)
            for drop in nearby_drops:
                if drop.active and drop.magnet_player_id is None:
                    drop.magnet_player_id = player.player_id

        player_by_id = {p.player_id: p for p in self.players if p.alive}
        kept: list[MaterialDrop] = []
        for drop in self.materials:
            if not drop.active:
                self.material_pool.release(drop)
                continue

            if drop.magnet_player_id is not None:
                target = player_by_id.get(drop.magnet_player_id)
                if target is None:
                    drop.magnet_player_id = None
                else:
                    dx = target.x - drop.x
                    dy = target.y - drop.y
                    dist = math.hypot(dx, dy)
                    if dist <= target.radius + drop.radius + 6.0:
                        self._collect_material(target, drop.value)
                        drop.active = False
                        self.material_pool.release(drop)
                        continue
                    pull_speed = 540.0
                    drop.x += (dx / dist) * pull_speed * dt
                    drop.y += (dy / dist) * pull_speed * dt
            else:
                drop.x += drop.vx * dt
                drop.y += drop.vy * dt
                drop.vx *= drag
                drop.vy *= drag
                drop.x = max(12.0, min(self.arena.width - 12.0, drop.x))
                drop.y = max(12.0, min(self.arena.height - 12.0, drop.y))

            kept.append(drop)
        self.materials = kept

    def _update_consumables_and_crates(self, dt: float) -> None:
        alive_players = [p for p in self.players if p.alive]
        if not alive_players:
            return

        # Healing Fruits (magnetize when player is missing HP)
        kept_fruits: list[ConsumableDrop] = []
        for fruit in self.consumables:
            if not fruit.active:
                continue
            collected = False
            for p in alive_players:
                p_stats = self.player_stats(p)
                if p.hp >= p_stats.get(StatId.MAX_HP):
                    continue
                pickup_r = max(48.0, BASE_PICKUP_RANGE + p_stats.get(StatId.PICKUP_RANGE))
                dx = p.x - fruit.x
                dy = p.y - fruit.y
                dist = math.hypot(dx, dy)
                if dist <= p.radius + fruit.radius + 6.0:
                    heal = max(1.0, fruit.heal_amount + p_stats.get(StatId.CONSUMABLE_HEAL))
                    self.heal_player(p, heal)
                    if p.spicy_sauce_radius > 0.0 and p.spicy_sauce_hp_scale > 0.0:
                        sauce_dmg = max(10.0, p_stats.get(StatId.MAX_HP) * p.spicy_sauce_hp_scale)
                        hits = self.trigger_explosion(
                            x=p.x,
                            y=p.y,
                            base_radius=p.spicy_sauce_radius,
                            base_damage=sauce_dmg,
                            owner_player_id=p.player_id,
                        )
                        self.record_item_effect(
                            p, "spicy_sauce", damage=sauce_dmg * hits, triggers=1
                        )
                    fruit.active = False
                    collected = True
                    break
                if dist <= pickup_r:
                    fruit.x += (dx / dist) * 420.0 * dt
                    fruit.y += (dy / dist) * 420.0 * dt
                    break
            if not collected:
                kept_fruits.append(fruit)
        self.consumables = kept_fruits

        # Item Crates (always magnetize within pickup range)
        kept_crates: list[CrateDrop] = []
        for crate in self.crates:
            if not crate.active:
                continue
            collected = False
            for p in alive_players:
                p_stats = self.player_stats(p)
                pickup_r = max(48.0, BASE_PICKUP_RANGE + p_stats.get(StatId.PICKUP_RANGE))
                dx = p.x - crate.x
                dy = p.y - crate.y
                dist = math.hypot(dx, dy)
                if dist <= p.radius + crate.radius + 6.0:
                    p.pending_crates += 1
                    crate.active = False
                    collected = True
                    break
                if dist <= pickup_r:
                    crate.x += (dx / dist) * 440.0 * dt
                    crate.y += (dy / dist) * 440.0 * dt
                    break
            if not collected:
                kept_crates.append(crate)
        self.crates = kept_crates

    def _collect_material(self, player: Player, amount: int) -> None:
        if amount <= 0:
            return
        p_stats = self.player_stats(player)
        player.materials += amount
        self.event_bus.emit(PickupMaterialEvent(player_id=player.player_id, amount=amount))

        xp_mult = max(0.1, 1.0 + p_stats.get(StatId.XP_GAIN_PCT) / 100.0)
        gained_levels = player.grant_xp(amount * xp_mult)
        for _ in range(gained_levels):
            self.event_bus.emit(LevelUpEvent(player_id=player.player_id, new_level=player.level))

    def _update_explosions_and_damage_numbers(self, dt: float) -> None:
        if self.explosions:
            kept_exp: list[ExplosionVfx] = []
            for exp in self.explosions:
                exp.elapsed += dt
                if exp.elapsed < exp.duration:
                    kept_exp.append(exp)
            self.explosions = kept_exp

        if self.damage_numbers:
            kept_num: list[DamageNumber] = []
            for num in self.damage_numbers:
                num.y += num.vy * dt
                num.lifetime -= dt
                if num.lifetime <= 0.0:
                    num.active = False
                    self.damage_number_pool.release(num)
                else:
                    kept_num.append(num)
            self.damage_numbers = kept_num

    def _cleanup_dead_entities(self) -> None:
        if self.enemies:
            alive: list[Enemy] = []
            for enemy in self.enemies:
                if enemy.alive:
                    alive.append(enemy)
                else:
                    self._enemy_by_id.pop(enemy.entity_id, None)
            self.enemies = alive

    def _complete_wave(self) -> None:
        alive_players = [p for p in self.players if p.alive]
        surviving_enemies = sum(1 for e in self.enemies if e.alive)

        if alive_players:
            # Pacifist bonus BEFORE clearing surviving enemies!
            for p in alive_players:
                if p.pacifist_materials_per_enemy > 0.0 and surviving_enemies > 0:
                    bonus = max(1, int(round(surviving_enemies * p.pacifist_materials_per_enemy)))
                    self._collect_material(p, bonus)

            # Vacuum remaining materials & crates
            for idx, drop in enumerate(self.materials):
                if drop.active:
                    recipient = alive_players[idx % len(alive_players)]
                    self._collect_material(recipient, drop.value)
                    drop.active = False
                self.material_pool.release(drop)
            self.materials.clear()

            for idx, crate in enumerate(self.crates):
                if crate.active:
                    alive_players[idx % len(alive_players)].pending_crates += 1
                    crate.active = False
            self.crates.clear()

            # Apply Harvesting payout & +5% growth per wave (authentic Brotato rule)
            for p in alive_players:
                harvesting = int(round(self.player_stats(p).get(StatId.HARVESTING)))
                if harvesting > 0:
                    self._collect_material(p, harvesting)
                    growth = max(1, math.ceil(harvesting * 0.05))
                    p.add_modifier(
                        StatModifier(stat=StatId.HARVESTING, value=float(growth), source="harvest")
                    )

                # Arms Dealer destroys all equipped weapons at wave end!
                if p.destroy_weapons_on_wave_end and p.weapons:
                    p.weapons.clear()
                    p.mark_stats_dirty()
                    self.rebuild_player_hooks(p)

        self._clear_wave_entities()
        self.wave_active = False
        self.wave_completed = True
        if self.wave_number == MAX_STANDARD_WAVE and not self.endless_mode:
            self.run_victory = True
        self.event_bus.emit(WaveEndEvent(wave_number=self.wave_number))

    def _clear_wave_entities(self) -> None:
        self.enemies.clear()
        self._enemy_by_id.clear()
        self.trees.clear()
        self.structures.clear()
        self.telegraphs.clear()
        self.melee_thrusts.clear()
        self.consumables.clear()
        self.crates.clear()
        self.explosions.clear()
        for proj in self.projectiles:
            proj.active = False
            self.projectile_pool.release(proj)
        self.projectiles.clear()
        for drop in self.materials:
            drop.active = False
            self.material_pool.release(drop)
        self.materials.clear()
        for num in self.damage_numbers:
            num.active = False
            self.damage_number_pool.release(num)
        self.damage_numbers.clear()

    def _flush_deferred(self) -> None:
        if self._pending_players:
            self.players.extend(self._pending_players)
            self._pending_players.clear()
        if self._pending_remove_player_ids:
            self.players = [
                p for p in self.players if p.player_id not in self._pending_remove_player_ids
            ]
            self._pending_remove_player_ids.clear()
