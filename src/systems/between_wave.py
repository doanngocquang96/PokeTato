from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from src.simulation.player import Player
from src.simulation.stats import StatId, StatModifier
from src.simulation.world import World
from src.systems.data_loader import ItemDef
from src.systems.shop import ShopState, roll_tier, scaled_price


class BetweenWavePhase(StrEnum):
    CRATES = "crates"
    LEVEL_UP = "level_up"
    SHOP = "shop"


@dataclass(frozen=True, slots=True)
class CrateOffer:
    item_id: str
    tier: int
    recycle_value: int


@dataclass(frozen=True, slots=True)
class LevelUpOption:
    stat: StatId
    label: str
    value: float
    tier: int


# Authentic Brotato-style Level Up upgrade definitions: (StatId, Display Name, Tier 1..4 values)
LEVEL_UP_POOL: tuple[tuple[StatId, str, tuple[float, float, float, float]], ...] = (
    (StatId.MAX_HP, "Max HP", (3.0, 6.0, 9.0, 12.0)),
    (StatId.HP_REGEN, "HP Regen", (2.0, 3.0, 4.0, 5.0)),
    (StatId.LIFE_STEAL, "Life Steal", (1.0, 2.0, 3.0, 4.0)),
    (StatId.DAMAGE_PCT, "% Damage", (5.0, 8.0, 12.0, 16.0)),
    (StatId.MELEE_DAMAGE, "Melee Damage", (2.0, 4.0, 6.0, 8.0)),
    (StatId.RANGED_DAMAGE, "Ranged Damage", (1.0, 2.0, 3.0, 4.0)),
    (StatId.ELEMENTAL_DAMAGE, "Elemental Damage", (1.0, 2.0, 3.0, 4.0)),
    (StatId.ATTACK_SPEED, "% Attack Speed", (5.0, 10.0, 15.0, 20.0)),
    (StatId.CRIT_CHANCE, "% Crit Chance", (3.0, 5.0, 7.0, 9.0)),
    (StatId.ENGINEERING, "Engineering", (2.0, 3.0, 4.0, 5.0)),
    (StatId.RANGE, "Range", (15.0, 30.0, 45.0, 60.0)),
    (StatId.ARMOR, "Armor", (1.0, 2.0, 3.0, 4.0)),
    (StatId.DODGE, "% Dodge", (3.0, 6.0, 9.0, 12.0)),
    (StatId.SPEED, "% Speed", (3.0, 6.0, 9.0, 12.0)),
    (StatId.LUCK, "Luck", (5.0, 10.0, 15.0, 20.0)),
    (StatId.HARVESTING, "Harvesting", (5.0, 8.0, 10.0, 12.0)),
)


@dataclass(slots=True)
class BetweenWaveSession:
    """Manages the complete between-wave sequence: Crates -> Level Ups -> Shop."""

    shop: ShopState = field(default_factory=ShopState)
    phase: BetweenWavePhase = BetweenWavePhase.SHOP
    current_crate: CrateOffer | None = None
    level_up_options: list[LevelUpOption] = field(default_factory=list)
    level_up_reroll_count: int = 0
    wave_number: int = 1

    def enter(self, world: World, player: Player) -> None:
        self.wave_number = world.wave_number
        self.level_up_reroll_count = 0
        self.current_crate = None
        self.level_up_options.clear()
        self.shop.prepare_for_wave(world, player, world.wave_number)
        self._advance_phase(world, player)

    def _advance_phase(self, world: World, player: Player) -> None:
        if player.pending_crates > 0 and world.db is not None and world.db.items:
            self.phase = BetweenWavePhase.CRATES
            self.current_crate = self._roll_crate_offer(world, player)
            return

        if player.pending_level_ups > 0:
            self.phase = BetweenWavePhase.LEVEL_UP
            self.current_crate = None
            self.level_up_options = self._roll_level_up_options(world, player)
            return

        self.phase = BetweenWavePhase.SHOP
        self.current_crate = None
        self.level_up_options.clear()

    def _roll_crate_offer(self, world: World, player: Player) -> CrateOffer | None:
        assert world.db is not None
        p_stats = world.player_stats(player)
        luck = p_stats.get(StatId.LUCK)
        price_pct = p_stats.get(StatId.SHOP_PRICE_PCT)
        target_tier = roll_tier(self.wave_number, luck, world.shop_rng)

        eligible: list[ItemDef] = []
        for idef in world.db.items.values():
            if idef.id in world.banned_item_ids:
                continue
            if world.unlocked_item_ids is not None and idef.id not in world.unlocked_item_ids:
                continue
            owned = player.item_count(idef.id)
            if idef.unique and owned >= 1:
                continue
            if idef.max_stacks is not None and owned >= idef.max_stacks:
                continue
            eligible.append(idef)
        if not eligible:
            eligible = list(world.db.items.values())

        matches = [it for it in eligible if it.tier == target_tier]
        if not matches:
            matches = [it for it in eligible if it.tier <= target_tier]
        chosen = world.shop_rng.choice(matches if matches else eligible)
        full_price = scaled_price(chosen.base_price, self.wave_number, price_pct)
        recycle = max(5, int(round(full_price * 0.6)))
        return CrateOffer(item_id=chosen.id, tier=chosen.tier, recycle_value=recycle)

    def take_crate(self, world: World, player: Player) -> bool:
        if self.phase != BetweenWavePhase.CRATES or self.current_crate is None:
            return False
        world.add_item(player, self.current_crate.item_id)
        player.pending_crates = max(0, player.pending_crates - 1)
        self._advance_phase(world, player)
        return True

    def recycle_crate(self, world: World, player: Player) -> int:
        if self.phase != BetweenWavePhase.CRATES or self.current_crate is None:
            return 0
        gold = self.current_crate.recycle_value
        player.materials += gold
        player.pending_crates = max(0, player.pending_crates - 1)
        self._advance_phase(world, player)
        return gold

    def ban_crate(self, world: World, player: Player) -> int:
        """Ban the offered Crate item for the rest of the run and recycle it for materials."""
        if self.phase != BetweenWavePhase.CRATES or self.current_crate is None:
            return 0
        if not world.ban_item(self.current_crate.item_id):
            return 0
        gold = self.current_crate.recycle_value
        player.materials += gold
        player.pending_crates = max(0, player.pending_crates - 1)
        self._advance_phase(world, player)
        return gold

    def level_up_reroll_cost(self) -> int:
        base = max(1, self.wave_number + 1)
        return base + self.level_up_reroll_count * max(1, (self.wave_number + 1) // 2)

    def _roll_level_up_options(self, world: World, player: Player) -> list[LevelUpOption]:
        luck = world.player_stats(player).get(StatId.LUCK)
        pool = list(LEVEL_UP_POOL)
        options: list[LevelUpOption] = []
        for _ in range(min(4, len(pool))):
            idx = world.shop_rng.randint(0, len(pool) - 1)
            stat_id, label, tier_vals = pool.pop(idx)
            tier = roll_tier(self.wave_number, luck, world.shop_rng)
            options.append(
                LevelUpOption(stat=stat_id, label=label, value=tier_vals[tier - 1], tier=tier)
            )
        return options

    def reroll_level_up(self, world: World, player: Player) -> bool:
        if self.phase != BetweenWavePhase.LEVEL_UP:
            return False
        cost = self.level_up_reroll_cost()
        if not self.shop.can_afford(world, player, cost):
            return False
        if player.materials >= cost:
            player.materials -= cost
        else:
            # Delegate Demon HP spend if needed
            if not self.shop._spend(world, player, cost):
                return False
        self.level_up_reroll_count += 1
        self.level_up_options = self._roll_level_up_options(world, player)
        return True

    def pick_level_up(self, world: World, player: Player, option_index: int) -> bool:
        if self.phase != BetweenWavePhase.LEVEL_UP:
            return False
        if option_index < 0 or option_index >= len(self.level_up_options):
            return False
        chosen = self.level_up_options[option_index]
        player.add_modifier(
            StatModifier(
                stat=chosen.stat,
                value=chosen.value,
                source=f"level_up:w{self.wave_number}:{chosen.stat}",
            )
        )
        player.pending_level_ups = max(0, player.pending_level_ups - 1)
        self._advance_phase(world, player)
        return True
