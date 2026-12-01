from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from src.core.event_bus import (
    DamageEvent,
    KillEvent,
    PickupMaterialEvent,
    WaveStartEvent,
)
from src.simulation.stats import StatId

if TYPE_CHECKING:
    from src.simulation.player import Player
    from src.simulation.world import World

HookParams = dict[str, float | int | str | bool]
HookInstaller = Callable[["World", "Player", HookParams, str], None]


@dataclass(slots=True)
class HookRegistry:
    """Declarative registry mapping JSON `hook_id` strings to typed gameplay installers."""

    _installers: dict[str, HookInstaller] = field(default_factory=dict)

    def register(self, hook_id: str, installer: HookInstaller) -> None:
        self._installers[hook_id] = installer

    def has(self, hook_id: str) -> bool:
        return hook_id in self._installers

    def registered_ids(self) -> set[str]:
        return set(self._installers.keys())

    def install(
        self,
        hook_id: str,
        world: World,
        player: Player,
        params: HookParams,
        owner_id: str,
    ) -> bool:
        installer = self._installers.get(hook_id)
        if installer is None:
            return False
        installer(world, player, params, owner_id)
        return True


def _install_bull_explode_on_damage(
    world: World, player: Player, params: HookParams, owner_id: str
) -> None:
    base_radius = float(params.get("radius", 180.0))
    scale = float(params.get("damage_scale", 3.0))
    target_tag = f"p{player.player_id}"

    def _on_damage(ev: DamageEvent) -> None:
        if ev.target_id != target_tag or ev.is_dodged or ev.cancelled or ev.amount <= 0.0:
            return
        p_stats = world.player_stats(player)
        dmg = max(
            12.0,
            (
                15.0
                + p_stats.get(StatId.MELEE_DAMAGE)
                + p_stats.get(StatId.RANGED_DAMAGE)
                + p_stats.get(StatId.ELEMENTAL_DAMAGE)
            )
            * scale,
        )
        world.trigger_explosion(
            x=player.x,
            y=player.y,
            base_radius=base_radius,
            base_damage=dmg,
            owner_player_id=player.player_id,
        )

    world.event_bus.subscribe(DamageEvent, _on_damage, priority=5, owner_id=owner_id)


def _install_wrench_spawn_turret(
    world: World, player: Player, params: HookParams, owner_id: str
) -> None:
    turret_tier = int(params.get("turret_tier", 1))

    def _on_wave_start(_ev: WaveStartEvent) -> None:
        if not player.alive:
            return
        world.spawn_turret_for_player(player, tier=turret_tier)

    world.event_bus.subscribe(WaveStartEvent, _on_wave_start, priority=0, owner_id=owner_id)


def _install_engineer_spawn_turrets_close(
    world: World, player: Player, _params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.turrets_spawn_close = True


def _install_demon_shop_uses_hp(
    world: World, player: Player, params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.uses_hp_as_currency = True
    player.materials_per_hp = max(1, int(params.get("materials_per_hp", 13)))


def _install_pacifist_end_wave_bonus(
    world: World, player: Player, params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.pacifist_materials_per_enemy += float(params.get("materials_per_enemy", 0.65))


def _install_arms_dealer_destroy_weapons(
    world: World, player: Player, _params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.destroy_weapons_on_wave_end = True


def _install_multitasker_penalty(
    world: World, player: Player, params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.damage_pct_per_weapon += float(params.get("penalty_per_weapon", -5.0))


def _install_lucky_pickup_damage(
    world: World, player: Player, params: HookParams, owner_id: str
) -> None:
    chance = float(params.get("chance", 0.75))
    luck_scale = float(params.get("luck_scale", 0.25))

    def _on_pickup(ev: PickupMaterialEvent) -> None:
        if ev.player_id != player.player_id or not world.combat_rng.chance(chance):
            return
        luck = max(0.0, world.player_stats(player).get(StatId.LUCK))
        dmg = max(1.0, 1.0 + luck * luck_scale)
        world.zap_random_enemy(player.player_id, damage=dmg)

    world.event_bus.subscribe(PickupMaterialEvent, _on_pickup, priority=-5, owner_id=owner_id)


def _install_item_piggy_bank(
    world: World, player: Player, params: HookParams, owner_id: str
) -> None:
    interest_pct = float(params.get("interest_pct", 20.0))

    def _on_wave_start(_ev: WaveStartEvent) -> None:
        if player.materials > 0:
            bonus = int(player.materials * (interest_pct / 100.0))
            if bonus > 0:
                player.materials += bonus
                world.record_item_effect(player, "piggy_bank", materials=bonus, triggers=1)

    world.event_bus.subscribe(WaveStartEvent, _on_wave_start, priority=5, owner_id=owner_id)


def _install_item_cyberball(
    world: World, player: Player, params: HookParams, owner_id: str
) -> None:
    chance = float(params.get("chance", 0.25))
    luck_scale = float(params.get("luck_scale", 0.35))

    def _on_kill(ev: KillEvent) -> None:
        if ev.killer_player_id != player.player_id or not world.combat_rng.chance(chance):
            return
        luck = max(0.0, world.player_stats(player).get(StatId.LUCK))
        dmg = max(2.0, 2.0 + luck * luck_scale)
        if world.zap_random_enemy(player.player_id, damage=dmg):
            world.record_item_effect(player, "cyberball", damage=dmg, triggers=1)

    world.event_bus.subscribe(KillEvent, _on_kill, priority=-6, owner_id=owner_id)


def _install_item_lumberjack_shirt(
    world: World, player: Player, _params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.one_shot_trees = True


def _install_item_pocket_factory(
    world: World, player: Player, _params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.spawn_turret_on_tree_kill = True


def _install_item_spicy_sauce(
    world: World, player: Player, params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.spicy_sauce_radius = max(player.spicy_sauce_radius, float(params.get("radius", 135.0)))
    player.spicy_sauce_hp_scale += float(params.get("hp_scale", 1.0))


def _install_item_adrenaline(
    world: World, player: Player, params: HookParams, owner_id: str
) -> None:
    chance = float(params.get("chance", 0.5))
    heal = float(params.get("heal", 5.0))
    target_tag = f"p{player.player_id}"

    def _on_dodge(ev: DamageEvent) -> None:
        if ev.target_id == target_tag and ev.is_dodged and world.combat_rng.chance(chance):
            healed = world.heal_player(player, heal)
            world.record_item_effect(player, "adrenaline", healing=healed, triggers=1)

    world.event_bus.subscribe(DamageEvent, _on_dodge, priority=0, owner_id=owner_id)


def _install_item_silver_bullet(
    world: World, player: Player, params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.boss_damage_bonus_pct += float(params.get("boss_damage_pct", 25.0))


def _install_item_hunting_trophy(
    world: World, player: Player, params: HookParams, owner_id: str
) -> None:
    chance = float(params.get("chance", 0.33))
    bonus = int(params.get("bonus_materials", 1))

    def _on_kill(ev: KillEvent) -> None:
        if (
            ev.killer_player_id == player.player_id
            and ev.was_crit
            and world.combat_rng.chance(chance)
        ):
            player.materials += bonus
            world.record_item_effect(player, "hunting_trophy", materials=bonus, triggers=1)

    world.event_bus.subscribe(KillEvent, _on_kill, priority=-4, owner_id=owner_id)


def _install_item_tentacle(world: World, player: Player, params: HookParams, owner_id: str) -> None:
    chance = float(params.get("chance", 0.25))
    heal = float(params.get("heal", 1.0))

    def _on_kill(ev: KillEvent) -> None:
        if (
            ev.killer_player_id == player.player_id
            and ev.was_crit
            and world.combat_rng.chance(chance)
        ):
            healed = world.heal_player(player, heal)
            world.record_item_effect(player, "tentacle", healing=healed, triggers=1)

    world.event_bus.subscribe(KillEvent, _on_kill, priority=-4, owner_id=owner_id)


def _install_noop_metadata(
    _world: World, _player: Player, _params: HookParams, _owner_id: str
) -> None:
    # Metadata-driven hooks evaluated directly during weapon firing.
    return


def _install_item_burn_on_hit(
    world: World, player: Player, params: HookParams, owner_id: str
) -> None:
    chance = float(params.get("chance", 0.25))
    base_dps = float(params.get("base_dps", 3.0))
    duration = float(params.get("duration", 3.0))
    src_tag = f"p{player.player_id}"

    def _on_damage(ev: DamageEvent) -> None:
        if ev.source_id != src_tag or ev.cancelled or not ev.target_id.startswith("e"):
            return
        if not world.combat_rng.chance(chance):
            return
        enemy_id = int(ev.target_id[1:])
        enemy = world.get_enemy_by_id(enemy_id)
        if enemy is not None and enemy.alive:
            p_stats = world.player_stats(player)
            dps = max(1.0, base_dps + p_stats.get(StatId.ELEMENTAL_DAMAGE))
            world.apply_burn(enemy, dps=dps, duration=duration, source_player_id=player.player_id)
            world.record_item_effect(player, "scared_sausage", damage=dps * duration, triggers=1)

    world.event_bus.subscribe(DamageEvent, _on_damage, priority=-5, owner_id=owner_id)


def _install_item_explode_on_kill(
    world: World, player: Player, params: HookParams, owner_id: str
) -> None:
    chance = float(params.get("chance", 0.35))
    base_radius = float(params.get("radius", 115.0))
    base_damage = float(params.get("base_damage", 10.0))

    def _on_kill(ev: KillEvent) -> None:
        if ev.killer_player_id != player.player_id:
            return
        if not world.combat_rng.chance(chance):
            return
        enemy_id = int(ev.enemy_id[1:])
        enemy = world.get_enemy_by_id(enemy_id)
        if enemy is None:
            return
        p_stats = world.player_stats(player)
        dmg = max(5.0, base_damage + p_stats.get(StatId.MELEE_DAMAGE) * 0.5)
        hits = world.trigger_explosion(
            x=enemy.x,
            y=enemy.y,
            base_radius=base_radius,
            base_damage=dmg,
            owner_player_id=player.player_id,
        )
        world.record_item_effect(player, "rip_and_tear", damage=dmg * hits, triggers=1)

    world.event_bus.subscribe(KillEvent, _on_kill, priority=-5, owner_id=owner_id)


def _install_item_spawn_landmine(
    world: World, player: Player, params: HookParams, _owner_id: str
) -> None:
    _ = world
    interval = float(params.get("interval", 12.0))
    player.landmine_count += 1
    if player.landmine_interval <= 0.0 or interval < player.landmine_interval:
        player.landmine_interval = interval


def _install_item_extra_trees(
    world: World, player: Player, params: HookParams, _owner_id: str
) -> None:
    _ = world
    player.extra_trees_per_wave += int(params.get("trees", 1))


def create_default_hook_registry() -> HookRegistry:
    registry = HookRegistry()
    registry.register("bull_explode_on_damage", _install_bull_explode_on_damage)
    registry.register("wrench_spawn_turret", _install_wrench_spawn_turret)
    registry.register("engineer_spawn_turrets_close", _install_engineer_spawn_turrets_close)
    registry.register("demon_shop_uses_hp", _install_demon_shop_uses_hp)
    registry.register("pacifist_end_wave_bonus", _install_pacifist_end_wave_bonus)
    registry.register("arms_dealer_destroy_weapons", _install_arms_dealer_destroy_weapons)
    registry.register("multitasker_penalty", _install_multitasker_penalty)
    registry.register("lucky_pickup_damage", _install_lucky_pickup_damage)
    registry.register("stick_bonus_per_stick", _install_noop_metadata)
    registry.register("weapon_burn_on_hit", _install_noop_metadata)
    registry.register("weapon_explosive_hit", _install_noop_metadata)
    registry.register("weapon_multi_pellet", _install_noop_metadata)
    registry.register("item_burn_on_hit", _install_item_burn_on_hit)
    registry.register("item_explode_on_kill", _install_item_explode_on_kill)
    registry.register("item_spawn_landmine", _install_item_spawn_landmine)
    registry.register("item_extra_trees", _install_item_extra_trees)
    registry.register("item_piggy_bank", _install_item_piggy_bank)
    registry.register("item_cyberball", _install_item_cyberball)
    registry.register("item_lumberjack_shirt", _install_item_lumberjack_shirt)
    registry.register("item_pocket_factory", _install_item_pocket_factory)
    registry.register("item_spicy_sauce", _install_item_spicy_sauce)
    registry.register("item_adrenaline", _install_item_adrenaline)
    registry.register("item_silver_bullet", _install_item_silver_bullet)
    registry.register("item_hunting_trophy", _install_item_hunting_trophy)
    registry.register("item_tentacle", _install_item_tentacle)
    return registry
