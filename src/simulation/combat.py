"""Core arena combat simulation: waves, enemy AI, auto-aim Move Orbs, passives & hazards."""
from __future__ import annotations

import math
import random

from src.config import (
    ARENA_H,
    ARENA_MARGIN,
    ARENA_W,
    CURSED_COLOR,
    GOLD_COLOR,
    HP_COLOR,
    WAVE_DURATIONS,
)
from src.core.spatial_hash import SpatialHashGrid
from src.simulation.entities import (
    Drop,
    Enemy,
    Explosion,
    FloatingText,
    Hazard,
    LightningBolt,
    MeleeSlash,
    MoveInstance,
    Player,
    Projectile,
    SpawnMarker,
    Structure,
)
from src.simulation.evolution import resolve_stage_for_level
from src.simulation.stats import StatBlock, compute_final_stats


def vec_to_pmd_dir(dx: float, dy: float) -> int:
    """Convert movement vector to PMD 8-direction row index (0=D,1=DR,2=R,3=UR,4=U,5=UL,6=L,7=DL)."""
    deg = (math.degrees(math.atan2(dy, dx)) + 360.0) % 360.0
    if 67.5 <= deg < 112.5:
        return 0
    if 22.5 <= deg < 67.5:
        return 1
    if deg >= 337.5 or deg < 22.5:
        return 2
    if 292.5 <= deg < 337.5:
        return 3
    if 247.5 <= deg < 292.5:
        return 4
    if 202.5 <= deg < 247.5:
        return 5
    if 157.5 <= deg < 202.5:
        return 6
    return 7


class ArenaSimulation:
    def __init__(self, assets, line_data: dict, biome_id: str) -> None:
        self.assets = assets
        self.biome_id = biome_id
        self.biome_cfg = assets.biomes_data[biome_id]
        self.wave = 1
        self.wave_timer = float(WAVE_DURATIONS[0])
        self.wave_elapsed = 0.0
        self.spawn_cd = 0.6
        self.stampede_cd = 11.0
        self.time = 0.0
        self.shake = 0.0
        self.boss_spawned = False
        self.elite_spawned = False
        self.pending_crates = 0
        self.total_kills = 0

        start_stage = line_data["stages"][0]
        self.player = Player(
            line_data=line_data,
            stage_data=start_stage,
            x=ARENA_W / 2,
            y=ARENA_H / 2,
        )
        # Equip starting signature move
        default_mv = assets.moves_by_id.get(line_data["default_move"], assets.moves_list[0])
        self.player.moves.append(MoveInstance(data=default_mv, tier=1))
        self.stats = StatBlock()
        self.set_counts: dict[str, int] = {}
        self.recompute_stats(heal_delta=True)
        self.player.hp = float(self.stats.max_hp)

        self.grid = SpatialHashGrid(cell_size=48)
        self.enemies: list[Enemy] = []
        self.projectiles: list[Projectile] = []
        self.slashes: list[MeleeSlash] = []
        self.bolts: list[LightningBolt] = []
        self.explosions: list[Explosion] = []
        self.structures: list[Structure] = []
        self.drops: list[Drop] = []
        self.markers: list[SpawnMarker] = []
        self.hazards: list[Hazard] = []
        self.floats: list[FloatingText] = []

        self.start_wave(1)

    def recompute_stats(self, heal_delta: bool = False) -> None:
        old_max = self.stats.max_hp
        is_final = self.player.stage_data["stage"] >= 3
        self.stats, self.set_counts = compute_final_stats(
            stage_data=self.player.stage_data,
            level=self.player.level,
            upgrade_mods=self.player.upgrade_mods,
            items=self.player.items,
            moves=self.player.moves,
            hooks=self.player.hooks,
            is_final_stage=is_final,
        )
        if heal_delta and self.stats.max_hp > old_max:
            self.player.hp += (self.stats.max_hp - old_max)
        self.player.hp = min(self.player.hp, float(self.stats.max_hp))

    def start_wave(self, wave_num: int) -> None:
        self.wave = wave_num
        dur = WAVE_DURATIONS[wave_num - 1] if wave_num <= len(WAVE_DURATIONS) else 60
        self.wave_timer = float(dur)
        self.wave_elapsed = 0.0
        self.spawn_cd = 0.5
        self.stampede_cd = 10.0
        self.boss_spawned = False
        self.elite_spawned = False
        self.pending_crates = 0
        self.player.wave_kill_bonus = 0
        self.player.x = ARENA_W / 2
        self.player.y = ARENA_H / 2
        self.recompute_stats()
        self.player.hp = float(self.stats.max_hp)

        self.enemies.clear()
        self.projectiles.clear()
        self.slashes.clear()
        self.bolts.clear()
        self.explosions.clear()
        self.structures.clear()
        self.drops.clear()
        self.markers.clear()
        self.hazards.clear()
        self.floats.clear()

        # Spawn Biome Hazards (The Jungle acid puddles & holes)
        if self.biome_id == "the_jungle":
            for _ in range(3):
                hx, hy = self._rand_arena_pos(avoid_center=64)
                self.hazards.append(Hazard("acid", hx, hy, 24, 14))
            for _ in range(2):
                hx, hy = self._rand_arena_pos(avoid_center=74)
                self.hazards.append(Hazard("hole", hx, hy, 18, 12))

        # Spawn wave-start structures from Engineering moves & Magneton/Magnezone hook
        for mv in self.player.moves:
            pat = mv.data["pattern"]
            if pat in ("summon_turret", "summon_healer"):
                self._spawn_structure_from_move(mv)
        if "bonus_turret" in self.player.hooks:
            sx, sy = self._rand_arena_pos(avoid_center=30)
            self.structures.append(
                Structure("turret_magnet", sx, sy, 12 + self.stats.engineering * 1.1, 0.3, 0.55, 160)
            )

        # Initial enemy burst
        for _ in range(4 + min(6, self.wave)):
            self._queue_enemy_spawn()

    def _rand_arena_pos(self, avoid_center: float = 0.0) -> tuple[float, float]:
        for _ in range(12):
            x = random.uniform(ARENA_MARGIN + 22, ARENA_W - ARENA_MARGIN - 22)
            y = random.uniform(ARENA_MARGIN + 22, ARENA_H - ARENA_MARGIN - 22)
            if avoid_center <= 0 or math.hypot(x - ARENA_W / 2, y - ARENA_H / 2) >= avoid_center:
                return x, y
        return ARENA_MARGIN + 40, ARENA_MARGIN + 40

    def _spawn_structure_from_move(self, mv: MoveInstance) -> None:
        cfg = mv.tier_cfg()
        pat = mv.data["pattern"]
        kind = "turret_seed" if pat == "summon_healer" else "turret_magnet"
        sx, sy = self._rand_arena_pos(avoid_center=26)
        dmg = cfg["dmg"] + self.stats.engineering * mv.data.get("scaling", {}).get("engineering", 1.0)
        cd = cfg.get("turret_cd", 0.7)
        if "overclock_turrets" in self.player.hooks:
            cd *= 0.7
        self.structures.append(
            Structure(kind, sx, sy, dmg, random.uniform(0.1, cd), cd, cfg["range"], source_move=mv)
        )

    def _queue_enemy_spawn(self, force_cfg: dict | None = None, is_elite: bool = False, is_boss: bool = False) -> None:
        if force_cfg is None:
            pool = [e for e in self.biome_cfg["enemies"] if e.get("min_wave", 1) <= self.wave]
            if not pool:
                pool = self.biome_cfg["enemies"]
            cfg = random.choice(pool)
        else:
            cfg = force_cfg

        # Spawn away from player
        for _ in range(10):
            x = random.uniform(ARENA_MARGIN + 16, ARENA_W - ARENA_MARGIN - 16)
            y = random.uniform(ARENA_MARGIN + 16, ARENA_H - ARENA_MARGIN - 16)
            if math.hypot(x - self.player.x, y - self.player.y) > 76:
                break

        curse_chance = min(0.45, max(0.0, self.stats.curse * 0.012))
        cursed = bool(cfg.get("cursed")) or (random.random() < curse_chance)
        self.markers.append(SpawnMarker(cfg, x, y, timer=0.85, cursed=cursed, is_elite=is_elite, is_boss=is_boss))

    def _materialize_marker(self, m: SpawnMarker) -> None:
        cfg = m.enemy_cfg
        scale_hp = 1.0 + (self.wave - 1) * 0.24 + (max(0, self.wave - 20) * 0.35)
        scale_dmg = 1.0 + (self.wave - 1) * 0.08
        hp = cfg["hp"] * scale_hp * (1.35 if m.cursed else 1.0)
        dmg = cfg["dmg"] * scale_dmg * (1.2 if m.cursed else 1.0)
        self.enemies.append(
            Enemy(
                enemy_id=cfg["id"],
                name=cfg["name"],
                ai=cfg["ai"],
                x=m.x,
                y=m.y,
                hp=hp,
                max_hp=hp,
                damage=dmg,
                speed=cfg["spd"] * (1.08 if m.cursed else 1.0),
                radius=cfg["r"],
                xp=cfg["xp"],
                mat=cfg["mat"] + (2 if m.cursed else 0),
                cursed=m.cursed,
                is_boss=m.is_boss,
                is_elite=m.is_elite,
                shoot_cd=random.uniform(1.0, 2.2),
                charge_cd=random.uniform(1.8, 3.0),
            )
        )

    def grant_xp(self, amount: float) -> None:
        mult = 1.0 + self.stats.xp_gain / 100.0
        self.player.xp += amount * mult
        while self.player.xp >= self.player.xp_needed():
            self.player.xp -= self.player.xp_needed()
            self.level_up_player()

    def level_up_player(self) -> bool:
        """Increment level, check for Lv 10 / Lv 20 Pokémon Evolution! Returns True if evolved."""
        self.player.level += 1
        self.player.pending_levels += 1
        self.recompute_stats(heal_delta=True)
        self.floats.append(FloatingText(self.player.x, self.player.y - 16, f"LV.{self.player.level}!", GOLD_COLOR, 0.9, True))

        target_stage = resolve_stage_for_level(
            self.player.line_data,
            self.player.level,
            self.player.stage_data["stage"] - 1,
            self.stats,
            everstone_active=self.player.everstone,
        )
        if target_stage["pid"] != self.player.pid:
            old_stage = self.player.stage_data
            self.player.stage_data = target_stage
            self.player.evo_flash = 1.0
            self.player.pending_evolution = (old_stage, target_stage)
            self.recompute_stats(heal_delta=True)
            self.shake = 4.0
            self.explosions.append(Explosion(self.player.x, self.player.y, 44, GOLD_COLOR, (255, 255, 255), 0.45, 0.45))
            self.floats.append(
                FloatingText(self.player.x, self.player.y - 26, f"EVOLVED: {target_stage['name'].upper()}!", GOLD_COLOR, 1.4, True)
            )
            # Push nearby enemies away on evolution
            for e in self.enemies:
                dx, dy = e.x - self.player.x, e.y - self.player.y
                d = math.hypot(dx, dy) or 1.0
                if d < 75:
                    e.vx += (dx / d) * 140
                    e.vy += (dy / d) * 140
            return True
        return False

    def update(self, dt: float, move_x: float, move_y: float) -> str:
        """Step simulation by fixed dt. Returns 'playing', 'wave_clear', or 'dead'."""
        self.time += dt
        self.wave_elapsed += dt
        self.wave_timer = max(0.0, self.wave_timer - dt)
        if self.shake > 0:
            self.shake = max(0.0, self.shake - dt * 14.0)

        p = self.player
        if p.invuln_timer > 0:
            p.invuln_timer = max(0.0, p.invuln_timer - dt)
        if p.hit_flash > 0:
            p.hit_flash = max(0.0, p.hit_flash - dt)
        if p.evo_flash > 0:
            p.evo_flash = max(0.0, p.evo_flash - dt * 1.6)
        if p.lifesteal_cd > 0:
            p.lifesteal_cd = max(0.0, p.lifesteal_cd - dt)
        if p.teleport_cd > 0:
            p.teleport_cd = max(0.0, p.teleport_cd - dt)

        # HP Regen
        if self.stats.hp_regen > 0 and p.hp < self.stats.max_hp:
            rate = 0.2 + self.stats.hp_regen * 0.09
            p.regen_accum += rate * dt
            if p.regen_accum >= 1.0:
                heal = int(p.regen_accum)
                p.regen_accum -= heal
                self._heal_player(heal)

        # Player Movement (8-direction PMD sprite animation!)
        if move_x != 0.0 or move_y != 0.0:
            length = math.hypot(move_x, move_y)
            nx, ny = move_x / length, move_y / length
            spd = self.stats.move_speed_px()
            p.x = max(ARENA_MARGIN + 8, min(ARENA_W - ARENA_MARGIN - 8, p.x + nx * spd * dt))
            p.y = max(ARENA_MARGIN + 8, min(ARENA_H - ARENA_MARGIN - 8, p.y + ny * spd * dt))
            p.dir_idx = vec_to_pmd_dir(nx, ny)
            p.walk_phase += dt * 8.5

        # Check Jungle Hazards (Flying Pokémon like Charizard/Gengar/Magnezone/Hydreigon bypass them!)
        if "flying" not in p.hooks:
            for hz in self.hazards:
                if hz.kind == "acid":
                    dx = (p.x - hz.x) / hz.rx
                    dy = (p.y - hz.y) / hz.ry
                    if dx * dx + dy * dy <= 1.0:
                        self._damage_player(hz.damage)
                elif hz.kind == "hole":
                    dx, dy = p.x - hz.x, p.y - hz.y
                    if (dx / hz.rx) ** 2 + (dy / hz.ry) ** 2 < 1.0:
                        d = math.hypot(dx, dy) or 1.0
                        p.x = hz.x + (dx / d) * hz.rx
                        p.y = hz.y + (dy / d) * hz.ry

        # Rebuild spatial hash for O(1) enemy lookups
        self.grid.clear()
        for e in self.enemies:
            self.grid.insert(e, e.x, e.y)

        # Spawn cadence + Elites + Wave 20 Boss + Jungle Stampede
        self._update_spawning(dt)
        self._update_passives(dt)
        self._update_move_orbs(dt)
        self._update_structures(dt)
        self._update_projectiles(dt)
        self._update_enemies(dt)
        self._update_drops(dt)
        self._update_vfx(dt)

        if p.hp <= 0:
            return "dead"

        if self.wave_timer <= 0.0:
            # Collect remaining gems & apply Harvesting + Porygon Saver interest
            for d in self.drops:
                if d.kind == "gem":
                    p.materials += d.value
                    self.grant_xp(d.value)
            harvest = max(0, self.stats.harvesting)
            if harvest > 0:
                p.materials += harvest
                self.grant_xp(harvest * 0.7)
            if "saver_interest" in p.hooks:
                p.materials += int(p.materials * 0.15)
            return "wave_clear"

        return "playing"

    def _update_spawning(self, dt: float) -> None:
        # Elite on Waves 11, 14, 17
        if not self.elite_spawned and self.wave in (11, 14, 17) and self.wave_elapsed > 6.0:
            self.elite_spawned = True
            self._queue_enemy_spawn(self.biome_cfg["elite"], is_elite=True)
            self.floats.append(FloatingText(self.player.x, self.player.y - 24, "ELITE INCOMING!", (239, 68, 68), 1.3, True))

        # Boss on Wave 20 (and every 10 waves in Endless)
        if not self.boss_spawned and self.wave >= 20 and self.wave % 10 == 0 and self.wave_elapsed > 2.0:
            self.boss_spawned = True
            self._queue_enemy_spawn(self.biome_cfg["boss"], is_boss=True)
            self.floats.append(
                FloatingText(self.player.x, self.player.y - 24, f"BOSS: {self.biome_cfg['boss']['name'].upper()}!", GOLD_COLOR, 1.5, True)
            )

        # Jungle Stampede event!
        if self.biome_id == "the_jungle" and self.wave >= 3:
            self.stampede_cd -= dt
            if self.stampede_cd <= 0:
                self.stampede_cd = random.uniform(12.0, 17.0)
                raptor = self.biome_cfg["enemies"][0]
                sy = random.uniform(ARENA_MARGIN + 40, ARENA_H - ARENA_MARGIN - 40)
                for i in range(4):
                    self.markers.append(SpawnMarker(raptor, ARENA_MARGIN + 18 + i * 16, sy + (i - 1.5) * 14, timer=0.65))
                self.floats.append(FloatingText(self.player.x, self.player.y - 22, "STAMPEDE!", (239, 68, 68), 1.0, True))

        # Regular enemy spawns
        max_enemies = 22 + self.wave * 3
        self.spawn_cd -= dt
        if self.spawn_cd <= 0 and len(self.enemies) + len(self.markers) < max_enemies:
            interval = max(0.32, 1.25 - self.wave * 0.045)
            self.spawn_cd = interval
            batch = 2 if self.wave >= 6 else 1
            if self.wave in (9, 15, 19):
                batch += 1  # Horde waves!
            for _ in range(batch):
                self._queue_enemy_spawn()

        for i in range(len(self.markers) - 1, -1, -1):
            m = self.markers[i]
            m.timer -= dt
            if m.timer <= 0:
                self._materialize_marker(m)
                self.markers.pop(i)

    def _update_passives(self, dt: float) -> None:
        p = self.player
        p.passive_timer += dt
        if p.passive_timer < 0.75:
            return
        p.passive_timer = 0.0

        # Auras: Venusaur poison, Tyranitar sandstorm, Gengar shadow aura
        if "poison_aura" in p.hooks or "sandstorm_aura" in p.hooks or "shadow_aura" in p.hooks:
            aura_r = 68.0
            for e in self.grid.query_radius(p.x, p.y, aura_r):
                dmg = 6 + self.stats.elemental_damage * 0.6 + self.stats.armor * 0.4
                col = (74, 222, 128) if "poison_aura" in p.hooks else (CURSED_COLOR if "shadow_aura" in p.hooks else (214, 184, 120))
                self._damage_enemy(e, dmg, False, col)

        # Blastoise Shell Cannon
        if "shell_cannon" in p.hooks and self.enemies:
            t = self.grid.nearest(p.x, p.y, 200)
            if t:
                ang = math.atan2(t.y - p.y, t.x - p.x)
                dmg = 18 + self.stats.armor * 2.2 + self.stats.ranged_damage
                self.projectiles.append(
                    Projectile(p.x, p.y, math.cos(ang) * 210, math.sin(ang) * 210, dmg, (56, 189, 248), (255, 255, 255), 4.5, 1.1, pierce=3, knockback=20)
                )

        # Gardevoir Psychic Black Hole
        if "black_hole" in p.hooks and random.random() < 0.35 and self.enemies:
            t = random.choice(self.enemies)
            self.hazards.append(Hazard("black_hole", t.x, t.y, 34, 34, life=2.6, damage=12 + self.stats.elemental_damage))

        # Metagross Homing Missiles
        if "homing_missiles" in p.hooks and self.enemies:
            strongest = max(self.enemies, key=lambda e: e.hp)
            ang = math.atan2(strongest.y - p.y, strongest.x - p.x)
            dmg = 22 + self.stats.engineering * 1.4
            self.projectiles.append(
                Projectile(p.x, p.y, math.cos(ang) * 165, math.sin(ang) * 165, dmg, (148, 163, 184), (253, 224, 71), 4.0, 1.4, blast_r=26, homing=True)
            )

        # Update temporary Black Hole hazards
        for i in range(len(self.hazards) - 1, -1, -1):
            hz = self.hazards[i]
            if hz.kind == "black_hole":
                hz.life -= 0.75
                for e in self.grid.query_radius(hz.x, hz.y, hz.rx + 20):
                    dx, dy = hz.x - e.x, hz.y - e.y
                    d = math.hypot(dx, dy) or 1.0
                    e.x += (dx / d) * 14
                    e.y += (dy / d) * 14
                    self._damage_enemy(e, hz.damage, False, (232, 121, 249))
                if hz.life <= 0:
                    self.hazards.pop(i)

    def _compute_move_damage(self, mv: MoveInstance) -> tuple[float, bool]:
        cfg = mv.tier_cfg()
        dmg = float(cfg["dmg"])
        for stat_k, ratio in mv.data.get("scaling", {}).items():
            dmg += getattr(self.stats, stat_k, 0) * ratio
        # % Damage multiplier
        dmg *= max(0.25, 1.0 + self.stats.damage_pct / 100.0)
        # STAB (+10% if move shares type with Pokémon!)
        if set(mv.data.get("tags", [])) & set(self.player.line_data.get("types", [])):
            dmg *= 1.10
        # Shadow / Cursed Move bonus (+30%)
        if mv.cursed:
            dmg *= 1.30
        crit_chance = cfg.get("crit", 0.05) + self.stats.crit_chance / 100.0
        is_crit = random.random() < max(0.0, min(1.0, crit_chance))
        if is_crit:
            cm = cfg.get("crit_m", 1.75)
            if "gallade_crit" in self.player.hooks and mv.data["pattern"].startswith("melee"):
                cm *= 1.4
            dmg *= cm
        return max(1.0, dmg), is_crit

    def _update_move_orbs(self, dt: float) -> None:
        p = self.player
        n = len(p.moves)
        if n == 0:
            return
        orbit_r = 22.0 + (4.0 if n > 6 else 0.0)
        cd_scale = self.stats.cooldown_scale()
        if "battle_bond" in p.hooks and p.wave_kill_bonus > 0:
            cd_scale *= 1.0 / (1.0 + min(50, p.wave_kill_bonus) * 0.01)

        for i, mv in enumerate(p.moves):
            if mv.recoil > 0:
                mv.recoil = max(0.0, mv.recoil - dt * 16.0)
            mv.cooldown -= dt
            if mv.cooldown > 0:
                continue

            pat = mv.data["pattern"]
            if pat in ("summon_turret", "summon_healer"):
                # Turrets already active on arena floor; orb occasionally drops bonus mine/pulse
                mv.cooldown = 4.0
                continue

            ang = self.time * 1.45 + (i * math.tau) / n
            ox = p.x + math.cos(ang) * orbit_r
            oy = p.y + math.sin(ang) * (orbit_r * 0.8)
            cfg = mv.tier_cfg()
            eff_range = cfg["range"] + self.stats.range * (0.45 if pat.startswith("melee") else 0.85)

            if pat == "summon_mine":
                if len([s for s in self.structures if s.kind == "mine_rock"]) < 10:
                    dmg, _ = self._compute_move_damage(mv)
                    self.structures.append(Structure("mine_rock", ox, oy, dmg, 0.0, 0.0, 14.0, cfg.get("blast_r", 26), mv))
                mv.cooldown = max(0.25, cfg["cd"] * cd_scale * 2.2)
                continue

            target = self.grid.nearest(ox, oy, eff_range)
            if not target:
                continue

            mv.cooldown = max(0.10, cfg["cd"] * cd_scale)
            mv.recoil = 3.5
            self._fire_move(mv, ox, oy, target)

    def _fire_move(self, mv: MoveInstance, ox: float, oy: float, target: Enemy) -> None:
        pat = mv.data["pattern"]
        cfg = mv.tier_cfg()
        dmg, is_crit = self._compute_move_damage(mv)
        col = CURSED_COLOR if mv.cursed else tuple(mv.data["color"])
        core = tuple(mv.data["core"])
        ang = math.atan2(target.y - oy, target.x - ox)
        status = mv.data.get("status")
        kb = float(mv.data.get("knockback", 4.0))
        if "knockback_bonus" in self.player.hooks:
            kb *= 1.45

        extra_proj = 2 if "extra_proj_2" in self.player.hooks else (1 if "extra_proj_1" in self.player.hooks else 0)
        extra_pierce = 1 if "pierce_plus_1" in self.player.hooks else 0

        if pat in ("melee_sweep", "melee_thrust", "melee_slam"):
            rad = cfg["range"] * 0.72 + self.stats.range * 0.25
            self.slashes.append(MeleeSlash(ox + math.cos(ang) * (rad * 0.45), oy + math.sin(ang) * (rad * 0.45), ang, rad, col, core, thrust=(pat == "melee_thrust")))
            for e in self.grid.query_radius(ox + math.cos(ang) * (rad * 0.5), oy + math.sin(ang) * (rad * 0.5), rad * 0.85):
                self._damage_enemy(e, dmg, is_crit, core, status=status, knockback=kb, kx=math.cos(ang), ky=math.sin(ang), source_move=mv)
            if pat == "melee_slam":
                br = cfg.get("blast_r", 26) * (1.0 + self.stats.explosion_pct / 100.0)
                self._trigger_explosion(target.x, target.y, br, dmg * 0.65, col, core, mv)

        elif pat == "chain_lightning":
            chains = cfg.get("chains", 2) + (1 if "chain_spark" in self.player.hooks else 0)
            pts = [(ox, oy)]
            hit_set: set[int] = set()
            cur = target
            for _ in range(chains + 1):
                if cur is None:
                    break
                pts.append((cur.x, cur.y))
                hit_set.add(id(cur))
                st = "slow" if "paralyze_slow" in self.player.hooks else status
                self._damage_enemy(cur, dmg, is_crit, (254, 240, 138), status=st, source_move=mv)
                # Jump to nearest unhit enemy
                nxt = None
                best_d = 72.0
                for cand in self.grid.query_radius(cur.x, cur.y, 72.0):
                    if id(cand) not in hit_set:
                        d = math.hypot(cand.x - cur.x, cand.y - cur.y)
                        if d < best_d:
                            best_d = d
                            nxt = cand
                cur = nxt
            self.bolts.append(LightningBolt(pts, col, 0.18, 2 if mv.tier >= 3 else 1))

        elif pat == "laser_beam":
            # Instant piercing line beam (Psybeam / Hydro Pump)
            end_x = ox + math.cos(ang) * (cfg["range"] + self.stats.range * 0.6)
            end_y = oy + math.sin(ang) * (cfg["range"] + self.stats.range * 0.6)
            self.bolts.append(LightningBolt([(ox, oy), (end_x, end_y)], col, 0.16, 3 if mv.tier >= 3 else 2))
            pierce_left = cfg.get("pierce", 4) + extra_pierce
            vx, vy = math.cos(ang), math.sin(ang)
            max_l = cfg["range"] + self.stats.range * 0.6
            for e in self.enemies:
                if pierce_left <= 0:
                    break
                ex, ey = e.x - ox, e.y - oy
                proj = ex * vx + ey * vy
                if 0 <= proj <= max_l:
                    perp = abs(ex * vy - ey * vx)
                    if perp <= e.radius + 7:
                        self._damage_enemy(e, dmg, is_crit, core, status=status, knockback=kb, kx=vx, ky=vy, source_move=mv)
                        pierce_left -= 1

        elif pat == "meteor_strike":
            br = cfg.get("blast_r", 38) * (1.0 + self.stats.explosion_pct / 100.0)
            self._trigger_explosion(target.x, target.y, br, dmg, col, core, mv)
            self.shake = max(self.shake, 2.5)

        elif pat == "shotgun":
            pellets = cfg.get("pellets", 4) + extra_proj
            for k in range(pellets):
                spread = (k - (pellets - 1) / 2.0) * 0.14
                a = ang + spread
                self.projectiles.append(
                    Projectile(ox, oy, math.cos(a) * 195, math.sin(a) * 195, dmg, col, core, 2.5, 0.65, crit=is_crit, pierce=cfg.get("pierce", 1) + extra_pierce, knockback=kb, source_move=mv)
                )

        else:
            # beam_stream, smg_rapid, projectile_bounce, explosive_orb, boomerang, homing_orb
            count = 1 + extra_proj
            spd = 175.0 if pat == "beam_stream" else (210.0 if pat == "smg_rapid" else 185.0)
            for k in range(count):
                spread = (k - (count - 1) / 2.0) * 0.16 + (random.uniform(-0.08, 0.08) if pat in ("smg_rapid", "beam_stream") else 0.0)
                a = ang + spread
                self.projectiles.append(
                    Projectile(
                        x=ox,
                        y=oy,
                        vx=math.cos(a) * spd,
                        vy=math.sin(a) * spd,
                        damage=dmg,
                        color=col,
                        core=core,
                        radius=4.0 if pat in ("explosive_orb", "homing_orb") else (3.5 if mv.tier >= 3 else 2.5),
                        life=0.65 if pat == "beam_stream" else 1.25,
                        crit=is_crit,
                        pierce=cfg.get("pierce", 0) + extra_pierce,
                        bounces=cfg.get("bounces", 0) if (pat == "projectile_bounce" and is_crit) else (1 if pat == "projectile_bounce" else 0),
                        blast_r=(cfg.get("blast_r", 0) * (1.0 + self.stats.explosion_pct / 100.0)) if pat in ("explosive_orb", "homing_orb") else 0.0,
                        knockback=kb,
                        status=status,
                        homing=(pat == "homing_orb"),
                        boomerang=(pat == "boomerang"),
                        return_timer=0.45 if pat == "boomerang" else 0.0,
                        source_move=mv,
                    )
                )

    def _trigger_explosion(self, x: float, y: float, radius: float, dmg: float, col, core, source_move=None) -> None:
        self.explosions.append(Explosion(x, y, radius, col, core))
        for e in self.grid.query_radius(x, y, radius):
            self._damage_enemy(e, dmg, False, core, source_move=source_move)

    def _update_structures(self, dt: float) -> None:
        for i in range(len(self.structures) - 1, -1, -1):
            st = self.structures[i]
            if st.kind == "mine_rock":
                hit = self.grid.nearest(st.x, st.y, 14.0)
                if hit:
                    self._trigger_explosion(st.x, st.y, st.blast_r, st.damage, (251, 146, 60), (254, 240, 138), st.source_move)
                    self.structures.pop(i)
                continue

            st.cooldown -= dt
            if st.cooldown <= 0:
                target = self.grid.nearest(st.x, st.y, st.range)
                if target:
                    st.cooldown = st.max_cd
                    ang = math.atan2(target.y - st.y, target.x - st.x)
                    col = (74, 222, 128) if st.kind == "turret_seed" else (250, 204, 21)
                    pierce = 2 if "overclock_turrets" in self.player.hooks else 0
                    self.projectiles.append(
                        Projectile(st.x, st.y, math.cos(ang) * 190, math.sin(ang) * 190, st.damage, col, (255, 255, 255), 2.5, 0.9, pierce=pierce, source_move=st.source_move)
                    )
                    if st.kind == "turret_seed" and random.random() < 0.20:
                        self.drops.append(Drop("berry", st.x + random.uniform(-12, 12), st.y + random.uniform(-12, 12), value=4))

    def _update_projectiles(self, dt: float) -> None:
        p = self.player
        for i in range(len(self.projectiles) - 1, -1, -1):
            pr = self.projectiles[i]
            pr.life -= dt

            if pr.homing and not pr.from_enemy:
                t = self.grid.nearest(pr.x, pr.y, 120)
                if t:
                    spd = math.hypot(pr.vx, pr.vy) or 160
                    des_x, des_y = t.x - pr.x, t.y - pr.y
                    d = math.hypot(des_x, des_y) or 1.0
                    pr.vx = pr.vx * 0.88 + (des_x / d) * spd * 0.12
                    pr.vy = pr.vy * 0.88 + (des_y / d) * spd * 0.12

            if pr.boomerang:
                pr.return_timer -= dt
                if pr.return_timer <= 0:
                    dx, dy = p.x - pr.x, p.y - pr.y
                    d = math.hypot(dx, dy) or 1.0
                    pr.vx, pr.vy = (dx / d) * 210, (dy / d) * 210
                    if d < 12:
                        self.projectiles.pop(i)
                        continue

            pr.x += pr.vx * dt
            pr.y += pr.vy * dt

            if pr.life <= 0 or pr.x < 0 or pr.x > ARENA_W or pr.y < 0 or pr.y > ARENA_H:
                self.projectiles.pop(i)
                continue

            if pr.from_enemy:
                if math.hypot(pr.x - p.x, pr.y - p.y) <= p.hurtbox + pr.radius:
                    self._damage_player(pr.damage)
                    self.projectiles.pop(i)
                continue

            # Player projectile vs enemies
            destroyed = False
            for e in self.grid.query_radius(pr.x, pr.y, pr.radius + 20):
                if id(e) in pr.hit_ids:
                    continue
                if math.hypot(e.x - pr.x, e.y - pr.y) <= e.radius + pr.radius:
                    pr.hit_ids.add(id(e))
                    spd = math.hypot(pr.vx, pr.vy) or 1.0
                    self._damage_enemy(e, pr.damage, pr.crit, pr.core, status=pr.status, knockback=pr.knockback, kx=pr.vx / spd, ky=pr.vy / spd, source_move=pr.source_move)
                    if pr.blast_r > 0:
                        self._trigger_explosion(pr.x, pr.y, pr.blast_r, pr.damage * 0.6, pr.color, pr.core, pr.source_move)
                    if pr.bounces > 0:
                        pr.bounces -= 1
                        nxt = None
                        best_d = 95.0
                        for cand in self.grid.query_radius(e.x, e.y, 95.0):
                            if id(cand) not in pr.hit_ids:
                                d = math.hypot(cand.x - e.x, cand.y - e.y)
                                if d < best_d:
                                    best_d = d
                                    nxt = cand
                        if nxt:
                            a = math.atan2(nxt.y - pr.y, nxt.x - pr.x)
                            pr.vx, pr.vy = math.cos(a) * spd, math.sin(a) * spd
                            continue
                    if pr.pierce > 0:
                        pr.pierce -= 1
                    else:
                        destroyed = True
                        break
            if destroyed:
                self.projectiles.pop(i)

    def _update_enemies(self, dt: float) -> None:
        p = self.player
        for i in range(len(self.enemies) - 1, -1, -1):
            e = self.enemies[i]
            if e.hit_flash > 0:
                e.hit_flash = max(0.0, e.hit_flash - dt)
            if e.slow_timer > 0:
                e.slow_timer = max(0.0, e.slow_timer - dt)
            if e.burn_timer > 0:
                e.burn_timer -= dt
                e.hp -= e.burn_dps * dt
            if e.hp <= 0:
                self._kill_enemy(i)
                continue

            dx, dy = p.x - e.x, p.y - e.y
            d = math.hypot(dx, dy) or 1.0
            spd = e.speed * (0.55 if e.slow_timer > 0 else 1.0)

            if e.ai == "spitter":
                if d > 115:
                    e.x += (dx / d) * spd * dt
                    e.y += (dy / d) * spd * dt
                elif d < 70:
                    e.x -= (dx / d) * spd * 0.6 * dt
                    e.y -= (dy / d) * spd * 0.6 * dt
                e.shoot_cd -= dt
                if e.shoot_cd <= 0 and d < 220:
                    e.shoot_cd = random.uniform(1.8, 2.7)
                    a = math.atan2(dy, dx)
                    col = (56, 189, 248) if "mecha" in e.enemy_id else (244, 114, 182)
                    self.projectiles.append(Projectile(e.x, e.y, math.cos(a) * 95, math.sin(a) * 95, e.damage, col, (255, 255, 255), 3.0, 2.4, from_enemy=True))

            elif e.ai == "charger":
                if e.charge_timer > 0:
                    e.charge_timer -= dt
                    e.x += e.charge_vx * dt
                    e.y += e.charge_vy * dt
                else:
                    e.x += (dx / d) * spd * 0.65 * dt
                    e.y += (dy / d) * spd * 0.65 * dt
                    e.charge_cd -= dt
                    if e.charge_cd <= 0 and d < 160:
                        e.charge_cd = 2.6
                        e.charge_timer = 0.55
                        e.charge_vx = (dx / d) * (spd * 2.4)
                        e.charge_vy = (dy / d) * (spd * 2.4)

            elif e.ai in ("elite", "boss"):
                e.x += (dx / d) * spd * dt
                e.y += (dy / d) * spd * dt
                e.shoot_cd -= dt
                if e.shoot_cd <= 0:
                    e.shoot_cd = 1.65 if e.is_boss else 2.2
                    count = 12 if e.is_boss else 6
                    base_a = self.time * 1.4
                    col = (244, 114, 182) if self.biome_id == "the_abyss" else (239, 68, 68)
                    for k in range(count):
                        a = base_a + (k * math.tau) / count
                        self.projectiles.append(Projectile(e.x, e.y, math.cos(a) * 82, math.sin(a) * 82, e.damage * 0.85, col, (255, 255, 255), 3.5, 3.0, from_enemy=True))

            else:
                e.x += (dx / d) * spd * dt
                e.y += (dy / d) * spd * dt

            # Apply knockback velocity & clamp inside arena
            e.x += e.vx * dt
            e.y += e.vy * dt
            e.vx *= 0.84
            e.vy *= 0.84
            e.x = max(ARENA_MARGIN + 6, min(ARENA_W - ARENA_MARGIN - 6, e.x))
            e.y = max(ARENA_MARGIN + 6, min(ARENA_H - ARENA_MARGIN - 6, e.y))

            # Contact damage with player
            if math.hypot(e.x - p.x, e.y - p.y) <= e.radius + p.hurtbox:
                self._damage_player(e.damage)

    def _damage_enemy(
        self,
        e: Enemy,
        dmg: float,
        crit: bool,
        col: tuple[int, int, int],
        status: str | None = None,
        knockback: float = 0.0,
        kx: float = 0.0,
        ky: float = 0.0,
        source_move: MoveInstance | None = None,
    ) -> None:
        if e.hp <= 0:
            return
        e.hp -= dmg
        e.hit_flash = 0.11
        if source_move is not None:
            source_move.total_damage += int(dmg)
        if knockback > 0 and not e.is_boss:
            e.vx += kx * knockback * 3.2
            e.vy += ky * knockback * 3.2

        if status == "burn" or "burn_on_hit" in self.player.hooks:
            e.burn_timer = 3.0
            e.burn_dps = max(e.burn_dps, 4.0 + self.stats.elemental_damage * 0.7)
            if "burn_spread" in self.player.hooks:
                for nb in self.grid.query_radius(e.x, e.y, 44):
                    if nb is not e:
                        nb.burn_timer = 2.5
                        nb.burn_dps = max(nb.burn_dps, e.burn_dps * 0.7)
        elif status == "slow":
            e.slow_timer = 1.6

        # Lifesteal with internal cooldown (Brotato accurate!)
        if self.stats.life_steal > 0 and self.player.lifesteal_cd <= 0:
            if random.random() < min(0.6, self.stats.life_steal / 100.0):
                self._heal_player(1)
                self.player.lifesteal_cd = 0.14

        if len(self.floats) < 42:
            self.floats.append(FloatingText(e.x + random.uniform(-4, 4), e.y - 8, f"{int(dmg)}!" if crit else f"{int(dmg)}", GOLD_COLOR if crit else col, 0.55, crit))

        if e.hp <= 0:
            try:
                idx = self.enemies.index(e)
                self._kill_enemy(idx)
            except ValueError:
                pass

    def _kill_enemy(self, idx: int) -> None:
        e = self.enemies.pop(idx)
        self.total_kills += 1
        self.player.wave_kill_bonus += 1
        if "burn_explode" in self.player.hooks and e.burn_timer > 0:
            self._trigger_explosion(e.x, e.y, 32, 16 + self.stats.elemental_damage, (249, 115, 22), (254, 240, 138))

        self.drops.append(Drop("gem", e.x, e.y, value=max(1, e.mat)))
        berry_chance = 0.08 + (0.06 if "extra_berries" in self.player.hooks else 0.0) + self.stats.luck * 0.001
        if random.random() < berry_chance:
            self.drops.append(Drop("berry", e.x + random.uniform(-8, 8), e.y + random.uniform(-8, 8), value=5))
        if e.is_elite or e.is_boss or random.random() < (0.015 + self.stats.luck * 0.0005):
            self.drops.append(Drop("crate", e.x, e.y, value=1))
        if "mecha" in e.enemy_id and random.random() < 0.35:
            self.drops.append(Drop("mecha_gear", e.x + 5, e.y, value=4))

    def _heal_player(self, amount: int) -> None:
        p = self.player
        before = p.hp
        p.hp = min(float(self.stats.max_hp), p.hp + amount)
        overheal = (before + amount) - self.stats.max_hp
        if overheal > 0 and "egg_bomb_overheal" in p.hooks and self.enemies:
            t = random.choice(self.enemies)
            self._trigger_explosion(t.x, t.y, 38, self.stats.max_hp * 0.6, (244, 114, 182), (255, 255, 255))

    def _damage_player(self, raw_dmg: float) -> None:
        p = self.player
        if p.invuln_timer > 0:
            return
        # Dodge check
        if random.random() < self.stats.dodge_chance(p.hooks):
            p.invuln_timer = 0.35
            self.floats.append(FloatingText(p.x, p.y - 14, "DODGE!", (56, 189, 248), 0.7, True))
            if "dodge_counter" in p.hooks:
                t = self.grid.nearest(p.x, p.y, 90)
                if t:
                    ang = math.atan2(t.y - p.y, t.x - p.x)
                    self.slashes.append(MeleeSlash(t.x, t.y, ang, 32, (34, 197, 94), (255, 255, 255)))
                    self._damage_enemy(t, 28 + self.stats.melee_damage * 2, True, (74, 222, 128))
            return

        dmg = max(1.0, raw_dmg * self.stats.armor_multiplier())
        # Kadabra/Alakazam emergency teleport
        if dmg >= p.hp and "emergency_teleport" in p.hooks and p.teleport_cd <= 0:
            p.teleport_cd = 14.0
            p.invuln_timer = 1.0
            p.x, p.y = self._rand_arena_pos()
            self.floats.append(FloatingText(p.x, p.y - 16, "TELEPORT!", (232, 121, 249), 0.9, True))
            return

        p.hp -= dmg
        p.invuln_timer = 0.55
        p.hit_flash = 0.2
        self.shake = 3.2
        self.floats.append(FloatingText(p.x, p.y - 14, f"-{int(dmg)}", HP_COLOR, 0.7, True))

        if "thorns_blast" in p.hooks or "thorns_small" in p.hooks:
            br = 46 if "thorns_blast" in p.hooks else 28
            self._trigger_explosion(p.x, p.y, br, 15 + self.stats.armor * 2.5, (251, 146, 60), (254, 240, 138))

    def _update_drops(self, dt: float) -> None:
        p = self.player
        prange = float(self.stats.pickup_range)
        for i in range(len(self.drops) - 1, -1, -1):
            d = self.drops[i]
            d.life -= dt
            if d.life <= 0:
                self.drops.pop(i)
                continue
            dx, dy = p.x - d.x, p.y - d.y
            dist = math.hypot(dx, dy)
            if dist < prange:
                spd = 175.0
                d.x += (dx / (dist or 1.0)) * spd * dt
                d.y += (dy / (dist or 1.0)) * spd * dt
            if dist < 11.0:
                if d.kind == "gem":
                    p.materials += d.value
                    self.grant_xp(d.value * 1.15)
                elif d.kind == "mecha_gear":
                    p.materials += d.value
                    self.floats.append(FloatingText(p.x, p.y - 12, "+MECHA", (56, 189, 248), 0.6))
                elif d.kind == "berry":
                    if p.hp >= self.stats.max_hp and "overheal_harvest" in p.hooks:
                        p.upgrade_mods["harvesting"] = p.upgrade_mods.get("harvesting", 0) + 2
                        self.recompute_stats()
                    self._heal_player(d.value)
                    self.floats.append(FloatingText(p.x, p.y - 12, f"+{d.value}HP", (74, 222, 128), 0.6))
                elif d.kind == "crate":
                    self.pending_crates += 1
                    p.materials += 12
                    self.floats.append(FloatingText(p.x, p.y - 14, "CRATE!", GOLD_COLOR, 0.8, True))
                self.drops.pop(i)

    def _update_vfx(self, dt: float) -> None:
        for lst in (self.slashes, self.bolts, self.explosions):
            for i in range(len(lst) - 1, -1, -1):
                lst[i].life -= dt
                if lst[i].life <= 0:
                    lst.pop(i)
        for i in range(len(self.floats) - 1, -1, -1):
            self.floats[i].y -= 18 * dt
            self.floats[i].life -= dt
            if self.floats[i].life <= 0:
                self.floats.pop(i)

    def active_boss(self) -> Enemy | None:
        for e in self.enemies:
            if e.is_boss:
                return e
        return None
