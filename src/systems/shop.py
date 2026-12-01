from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum

from src.core.event_bus import ShopRerollEvent
from src.core.rng import SeededRNG
from src.simulation.instances import WeaponInstance
from src.simulation.player import Player
from src.simulation.stats import StatId, StatModifier
from src.simulation.world import World
from src.systems.data_loader import ItemDef, WeaponDef, WeaponTag
from src.systems.difficulty import compute_endless_scaling
from src.systems.weapon_sets import count_weapon_tags


class ShopOfferKind(StrEnum):
    WEAPON = "weapon"
    ITEM = "item"


@dataclass(slots=True)
class ShopSlot:
    kind: ShopOfferKind
    template_id: str
    tier: int
    price: int
    locked: bool = False
    purchased: bool = False
    banned: bool = False


def roll_tier(wave_number: int, luck: float, rng: SeededRNG) -> int:
    """Brotato-inspired Tier I..IV rarity roll based on Wave number & Luck."""
    w = max(1, wave_number)
    luck_factor = max(0.0, 1.0 + luck / 100.0)

    p4 = 0.0 if w < 8 else min(0.25, ((w - 7) * 0.015) * luck_factor)
    p3 = 0.0 if w < 4 else min(0.35, ((w - 3) * 0.032) * luck_factor)
    p2 = 0.0 if w < 2 else min(0.55, ((w - 1) * 0.065) * luck_factor)

    roll = rng.random()
    if roll < p4:
        return 4
    if roll < p4 + p3:
        return 3
    if roll < p4 + p3 + p2:
        return 2
    return 1


def scaled_price(base_price: int, wave_number: int, shop_price_pct: float) -> int:
    """Compute wave-inflated, endless-scaled & discount-adjusted shop price."""
    inflation = 1.0 + max(0, min(wave_number, 20) - 1) * 0.075
    endless = compute_endless_scaling(wave_number)
    discount = max(0.25, 1.0 + shop_price_pct / 100.0)
    return max(1, int(round(base_price * inflation * endless.shop_price_mult * discount)))


@dataclass(slots=True)
class ShopState:
    """Full Brotato-style 4-slot Shop supporting Buy, Sell, Lock, Reroll, and Combine."""

    slot_count: int = 4
    slots: list[ShopSlot] = field(default_factory=list)
    reroll_count: int = 0
    wave_number: int = 1

    def reroll_cost(self) -> int:
        base = max(1, self.wave_number + 1)
        step = max(1, (self.wave_number + 1) // 2)
        return base + self.reroll_count * step

    def can_afford(self, world: World, player: Player, cost: int) -> bool:
        if cost <= 0:
            return True
        if player.materials >= cost:
            return True
        if player.uses_hp_as_currency:
            shortfall = cost - player.materials
            hp_cost = math.ceil(shortfall / max(1, player.materials_per_hp))
            max_hp = world.player_stats(player).get(StatId.MAX_HP)
            return (max_hp - hp_cost) >= 1.0
        return False

    def _spend(self, world: World, player: Player, cost: int) -> bool:
        if not self.can_afford(world, player, cost):
            return False
        if player.materials >= cost:
            player.materials -= cost
            return True
        # Demon HP-as-currency fallback
        shortfall = cost - player.materials
        player.materials = 0
        hp_cost = math.ceil(shortfall / max(1, player.materials_per_hp))
        player.add_modifier(StatModifier(stat=StatId.MAX_HP, value=-float(hp_cost), source="demon"))
        return True

    def prepare_for_wave(self, world: World, player: Player, wave_number: int) -> None:
        """Preserve locked unpurchased slots, roll new offers for all other slots."""
        self.wave_number = wave_number
        self.reroll_count = 0

        kept_locked = [s for s in self.slots if s.locked and not s.purchased]
        # Update prices of locked slots cleanly for the new wave
        p_stats = world.player_stats(player)
        price_pct = p_stats.get(StatId.SHOP_PRICE_PCT)
        if world.db is not None:
            for slot in kept_locked:
                slot.price = self._offer_price(
                    world, slot.kind, slot.template_id, slot.tier, price_pct
                )

        needed = max(0, self.slot_count - len(kept_locked))
        fresh = self._roll_slots(world, player, needed, existing=kept_locked)
        self.slots = kept_locked + fresh

    def reroll(self, world: World, player: Player) -> bool:
        cost = self.reroll_cost()
        if not self._spend(world, player, cost):
            return False
        self.reroll_count += 1
        kept_locked = [s for s in self.slots if s.locked and not s.purchased]
        needed = max(0, self.slot_count - len(kept_locked))
        fresh = self._roll_slots(world, player, needed, existing=kept_locked)
        self.slots = kept_locked + fresh
        world.event_bus.emit(ShopRerollEvent(player_id=player.player_id, cost=cost))
        return True

    def toggle_lock(self, slot_index: int) -> bool:
        if slot_index < 0 or slot_index >= len(self.slots):
            return False
        slot = self.slots[slot_index]
        if slot.purchased or slot.banned:
            return False
        slot.locked = not slot.locked
        return slot.locked

    def ban_slot(self, world: World, slot_index: int) -> bool:
        """Ban an unpurchased Item offer in the Shop for the rest of the run (New Dawn)."""
        if slot_index < 0 or slot_index >= len(self.slots):
            return False
        slot = self.slots[slot_index]
        if slot.purchased or slot.banned or slot.kind != ShopOfferKind.ITEM:
            return False
        if not world.ban_item(slot.template_id):
            return False
        slot.banned = True
        slot.purchased = True
        slot.locked = False
        return True

    def buy(self, world: World, player: Player, slot_index: int) -> bool:
        if slot_index < 0 or slot_index >= len(self.slots):
            return False
        slot = self.slots[slot_index]
        if slot.purchased or not self.can_afford(world, player, slot.price):
            return False

        if slot.kind == ShopOfferKind.ITEM:
            if not self._spend(world, player, slot.price):
                return False
            world.add_item(player, slot.template_id)
            slot.purchased = True
            slot.locked = False
            self._refresh_prices(world, player)
            return True

        # Weapon purchase: equip into free slot, or auto-combine if slots full & match exists!
        p_stats = world.player_stats(player)
        max_slots = p_stats.weapon_slots()
        if max_slots <= 0:
            return False

        if len(player.weapons) < max_slots:
            if not self._spend(world, player, slot.price):
                return False
            equipped = world.equip_weapon(player, slot.template_id, tier=slot.tier)
            if equipped is None:
                return False
            slot.purchased = True
            slot.locked = False
            return True

        # Inventory full: check for matching (template_id, tier < 4) to auto-combine!
        if slot.tier < 4:
            for existing in player.weapons:
                if existing.template_id == slot.template_id and existing.tier == slot.tier:
                    if not self._spend(world, player, slot.price):
                        return False
                    existing.tier += 1
                    player.mark_stats_dirty()
                    world.rebuild_player_hooks(player)
                    slot.purchased = True
                    slot.locked = False
                    return True

        return False

    @staticmethod
    def find_combine_partner(player: Player, weapon_index: int) -> int | None:
        if weapon_index < 0 or weapon_index >= len(player.weapons):
            return None
        target = player.weapons[weapon_index]
        if target.tier >= 4:
            return None
        for idx, other in enumerate(player.weapons):
            if (
                idx != weapon_index
                and other.template_id == target.template_id
                and other.tier == target.tier
            ):
                return idx
        return None

    def combine_weapon(self, world: World, player: Player, weapon_index: int) -> bool:
        partner_idx = self.find_combine_partner(player, weapon_index)
        if partner_idx is None:
            return False
        keep_idx = min(weapon_index, partner_idx)
        drop_idx = max(weapon_index, partner_idx)
        kept = player.weapons[keep_idx]
        dropped = player.weapons[drop_idx]
        kept.tier += 1
        kept.total_damage_dealt += dropped.total_damage_dealt
        if dropped.is_cursed and not kept.is_cursed:
            kept.is_cursed = True
            kept.curse_multiplier = dropped.curse_multiplier
        player.weapons.pop(drop_idx)
        player.mark_stats_dirty()
        world.rebuild_player_hooks(player)
        return True

    def weapon_sell_price(self, world: World, weapon: WeaponInstance) -> int:
        if world.db is None or weapon.template_id not in world.db.weapons:
            return 5
        wdef = world.db.weapons[weapon.template_id]
        base = wdef.tiers[0].base_price
        for t in wdef.tiers:
            if t.tier == weapon.tier:
                base = t.base_price
                break
        return max(1, int(round(base * 0.5)))

    def sell_weapon(self, world: World, player: Player, weapon_index: int) -> int:
        if weapon_index < 0 or weapon_index >= len(player.weapons):
            return 0
        weapon = player.weapons[weapon_index]
        value = self.weapon_sell_price(world, weapon)
        world.remove_weapon(player, weapon_index)
        player.materials += value
        return value

    def _refresh_prices(self, world: World, player: Player) -> None:
        price_pct = world.player_stats(player).get(StatId.SHOP_PRICE_PCT)
        for slot in self.slots:
            if not slot.purchased:
                slot.price = self._offer_price(
                    world, slot.kind, slot.template_id, slot.tier, price_pct
                )

    def _offer_price(
        self,
        world: World,
        kind: ShopOfferKind,
        template_id: str,
        tier: int,
        shop_price_pct: float,
    ) -> int:
        if world.db is None:
            return 15
        if kind == ShopOfferKind.WEAPON and template_id in world.db.weapons:
            wdef = world.db.weapons[template_id]
            base = wdef.tiers[0].base_price
            for t in wdef.tiers:
                if t.tier == tier:
                    base = t.base_price
                    break
            return scaled_price(base, self.wave_number, shop_price_pct)
        if kind == ShopOfferKind.ITEM and template_id in world.db.items:
            return scaled_price(
                world.db.items[template_id].base_price, self.wave_number, shop_price_pct
            )
        return 15

    def _roll_slots(
        self,
        world: World,
        player: Player,
        count: int,
        *,
        existing: list[ShopSlot],
    ) -> list[ShopSlot]:
        if world.db is None or count <= 0:
            return []

        p_stats = world.player_stats(player)
        luck = p_stats.get(StatId.LUCK)
        price_pct = p_stats.get(StatId.SHOP_PRICE_PCT)
        max_slots = p_stats.weapon_slots()

        # Early waves (1-2) and Arms Dealer guarantee at least 2 weapon slots
        existing_weapons = sum(1 for s in existing if s.kind == ShopOfferKind.WEAPON)
        guaranteed_weapons = (
            max(0, 2 - existing_weapons)
            if ((self.wave_number <= 2 or player.destroy_weapons_on_wave_end) and max_slots > 0)
            else 0
        )

        rolled: list[ShopSlot] = []
        used_item_ids = {s.template_id for s in existing if s.kind == ShopOfferKind.ITEM}

        for idx in range(count):
            force_weapon = idx < guaranteed_weapons
            choose_weapon = force_weapon or (max_slots > 0 and world.shop_rng.chance(0.40))

            if choose_weapon and world.db.weapons:
                slot = self._roll_weapon_slot(world, player, luck, price_pct)
                rolled.append(slot)
            else:
                item_slot = self._roll_item_slot(world, player, luck, price_pct, used_item_ids)
                if item_slot is not None:
                    used_item_ids.add(item_slot.template_id)
                    rolled.append(item_slot)
                elif max_slots > 0 and world.db.weapons:
                    rolled.append(self._roll_weapon_slot(world, player, luck, price_pct))
        return rolled

    def _roll_weapon_slot(
        self, world: World, player: Player, luck: float, shop_price_pct: float
    ) -> ShopSlot:
        assert world.db is not None
        tier = roll_tier(self.wave_number, luck, world.shop_rng)
        owned_ids = {w.template_id for w in player.weapons}
        owned_tags: set[WeaponTag] = set(count_weapon_tags(player.weapons, world.db.weapons).keys())

        weapons: list[WeaponDef] = list(world.db.weapons.values())
        weights: list[float] = []
        for wdef in weapons:
            weight = 1.0
            if wdef.id in owned_ids:
                weight *= 3.0
            elif any(tag in owned_tags for tag in wdef.tags):
                weight *= 2.0
            weights.append(weight)

        chosen = world.shop_rng.weighted_choice(weapons, weights)
        available_tiers = [t.tier for t in chosen.tiers]
        resolved_tier = tier if tier in available_tiers else available_tiers[0]
        price = self._offer_price(
            world, ShopOfferKind.WEAPON, chosen.id, resolved_tier, shop_price_pct
        )
        return ShopSlot(
            kind=ShopOfferKind.WEAPON,
            template_id=chosen.id,
            tier=resolved_tier,
            price=price,
        )

    def _roll_item_slot(
        self,
        world: World,
        player: Player,
        luck: float,
        shop_price_pct: float,
        excluded_ids: set[str],
    ) -> ShopSlot | None:
        assert world.db is not None
        target_tier = roll_tier(self.wave_number, luck, world.shop_rng)

        eligible: list[ItemDef] = []
        for idef in world.db.items.values():
            if idef.id in excluded_ids or idef.id in world.banned_item_ids:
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
            return None

        # Prefer items matching rolled tier, falling back smoothly to lower/closest tier
        tier_matches = [it for it in eligible if it.tier == target_tier]
        if not tier_matches:
            tier_matches = [it for it in eligible if it.tier <= target_tier]
        pool = tier_matches if tier_matches else eligible

        chosen = world.shop_rng.choice(pool)
        price = self._offer_price(world, ShopOfferKind.ITEM, chosen.id, chosen.tier, shop_price_pct)
        return ShopSlot(
            kind=ShopOfferKind.ITEM,
            template_id=chosen.id,
            tier=chosen.tier,
            price=price,
        )
