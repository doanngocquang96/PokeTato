"""Between-wave Level-Up upgrades and Brotato Shop (Buy, Lock, Combine, Sell, Ban, Rare Candy)."""
from __future__ import annotations

import random
from dataclasses import dataclass

from src.simulation.entities import MoveInstance


LEVEL_UP_POOL = [
    ("max_hp",           "Max HP",          [3, 6, 9, 12]),
    ("hp_regen",         "HP Regen",        [2, 3, 5, 7]),
    ("life_steal",       "Life Steal",      [2, 3, 5, 7]),
    ("damage_pct",       "% Damage",        [5, 8, 12, 16]),
    ("melee_damage",     "Melee Dmg",       [2, 4, 6, 9]),
    ("ranged_damage",    "Ranged Dmg",      [2, 3, 5, 8]),
    ("elemental_damage", "Elemental Dmg",   [2, 4, 6, 9]),
    ("attack_speed",     "Attack Speed",    [5, 10, 15, 20]),
    ("crit_chance",      "Crit Chance",     [3, 5, 8, 12]),
    ("engineering",      "Engineering",     [2, 4, 6, 9]),
    ("armor",            "Armor",           [1, 2, 3, 4]),
    ("dodge",            "Dodge %",         [3, 6, 9, 12]),
    ("speed",            "Speed %",         [3, 6, 9, 12]),
    ("luck",             "Luck",            [5, 10, 15, 20]),
    ("harvesting",       "Harvesting",      [5, 8, 12, 16]),
    ("xp_gain",          "XP Gain %",       [8, 14, 20, 28]),
]


@dataclass
class LevelUpgradeCard:
    stat_key: str
    label: str
    value: int
    tier: int


@dataclass
class ShopCard:
    kind: str  # "move" or "item"
    data: dict
    tier: int
    price: int
    cursed: bool = False
    locked: bool = False
    sold: bool = False


class ShopSystem:
    def __init__(self, sim) -> None:
        self.sim = sim
        self.cards: list[ShopCard] = []
        self.level_cards: list[LevelUpgradeCard] = []
        self.reroll_count = 0
        self.bans_left = 4

    def roll_tier(self, wave: int, luck: int, min_tier: int = 1) -> int:
        # Brotato-inspired rarity curve scaling with Wave & Luck
        p4 = min(0.28, max(0.0, (wave - 7) * 0.015 + luck * 0.0018))
        p3 = min(0.38, max(0.0, (wave - 3) * 0.028 + luck * 0.0025))
        p2 = min(0.50, max(0.05, wave * 0.04 + luck * 0.003))
        r = random.random()
        if r < p4:
            t = 4
        elif r < p4 + p3:
            t = 3
        elif r < p4 + p3 + p2:
            t = 2
        else:
            t = 1
        return max(min_tier, t)

    def roll_level_upgrades(self) -> list[LevelUpgradeCard]:
        chosen = random.sample(LEVEL_UP_POOL, 4)
        self.level_cards = []
        for key, label, vals in chosen:
            t = self.roll_tier(self.sim.wave, self.sim.stats.luck)
            self.level_cards.append(LevelUpgradeCard(key, label, vals[t - 1], t))
        return self.level_cards

    def pick_level_upgrade(self, idx: int) -> None:
        if 0 <= idx < len(self.level_cards):
            c = self.level_cards[idx]
            p = self.sim.player
            p.upgrade_mods[c.stat_key] = p.upgrade_mods.get(c.stat_key, 0) + c.value
            p.pending_levels = max(0, p.pending_levels - 1)
            self.sim.recompute_stats(heal_delta=True)

    def reroll_cost(self) -> int:
        base = 4 + self.sim.wave + self.reroll_count * 2
        if "cheap_reroll" in self.sim.player.hooks:
            base = max(2, int(base * 0.65))
        return base

    def enter_shop(self) -> None:
        self.reroll_count = 0
        self.roll_shop(keep_locked=True)

    def roll_shop(self, keep_locked: bool = True) -> None:
        p = self.sim.player
        assets = self.sim.assets
        new_cards: list[ShopCard] = []

        # Preserve locked cards
        locked = [c for c in self.cards if c.locked and not c.sold] if keep_locked else []
        new_cards.extend(locked[:4])

        # Build preferred tags (equipped moves + Pokémon's own types)
        pref_tags = set(p.line_data.get("types", []))
        for mv in p.moves:
            pref_tags.update(mv.data.get("tags", []))

        while len(new_cards) < 4:
            want_move = (len(new_cards) < 2 and len(p.moves) < p.move_slots) or (random.random() < 0.48)
            if want_move:
                # 55% chance to pick from preferred tags (Brotato tag weighting!)
                pool = [m for m in assets.moves_list if m["id"] not in p.banned_ids]
                if random.random() < 0.55:
                    tag_pool = [m for m in pool if set(m.get("tags", [])) & pref_tags]
                    if tag_pool:
                        pool = tag_pool
                mv_data = random.choice(pool or assets.moves_list)
                min_t = int(mv_data.get("min_tier", 1))
                tier = self.roll_tier(self.sim.wave, self.sim.stats.luck, min_tier=min_t)
                while str(tier) not in mv_data["tiers"] and tier < 4:
                    tier += 1
                price = int(mv_data["tiers"][str(tier)]["price"] * (1.0 + self.sim.wave * 0.04))
                cursed = random.random() < min(0.45, self.sim.stats.curse * 0.015)
                if cursed:
                    price = int(price * 1.15)
                new_cards.append(ShopCard("move", mv_data, tier, price, cursed=cursed))
            else:
                pool = [it for it in assets.items_list if it["id"] not in p.banned_ids]
                it_data = random.choice(pool or assets.items_list)
                price = int(it_data["price"] * (1.0 + self.sim.wave * 0.04))
                new_cards.append(ShopCard("item", it_data, int(it_data["tier"]), price))

        self.cards = new_cards

    def reroll_shop(self) -> bool:
        cost = self.reroll_cost()
        if self.sim.player.materials < cost:
            return False
        self.sim.player.materials -= cost
        self.reroll_count += 1
        self.roll_shop(keep_locked=True)
        return True

    def toggle_lock(self, idx: int) -> None:
        if 0 <= idx < len(self.cards) and not self.cards[idx].sold:
            self.cards[idx].locked = not self.cards[idx].locked

    def ban_card(self, idx: int) -> bool:
        if self.bans_left <= 0 or not (0 <= idx < len(self.cards)):
            return False
        c = self.cards[idx]
        if c.sold:
            return False
        self.sim.player.banned_ids.add(c.data["id"])
        self.bans_left -= 1
        c.sold = True
        c.locked = False
        return True

    def buy_card(self, idx: int) -> tuple[bool, str]:
        if not (0 <= idx < len(self.cards)):
            return False, ""
        c = self.cards[idx]
        p = self.sim.player
        if c.sold or p.materials < c.price:
            return False, "Not enough materials"

        if c.kind == "move":
            # Auto-combine if full and matching same-tier move < 4 exists!
            if len(p.moves) >= p.move_slots:
                merged = False
                for mv in p.moves:
                    if mv.move_id == c.data["id"] and mv.tier == c.tier and mv.tier < 4:
                        mv.tier += 1
                        mv.cursed = mv.cursed or c.cursed
                        merged = True
                        break
                if not merged:
                    return False, "Slots full! Combine or sell a Move."
                p.materials -= c.price
                c.sold = True
                c.locked = False
                self.sim.recompute_stats()
                return True, f"Combined to {c.data['name']} Tier {mv.tier}!"

            p.materials -= c.price
            p.moves.append(MoveInstance(data=c.data, tier=c.tier, cursed=c.cursed))
            c.sold = True
            c.locked = False
            self.sim.recompute_stats()
            return True, f"Equipped {c.data['name']}!"

        # Item purchase
        p.materials -= c.price
        c.sold = True
        c.locked = False
        special = c.data.get("special")
        if special == "instant_level":
            evolved = self.sim.level_up_player()
            return True, "RARE CANDY: EVOLVED!" if evolved else f"RARE CANDY: LV.{p.level}!"
        if special == "everstone":
            p.everstone = True
        p.items.append(c.data)
        self.sim.recompute_stats(heal_delta=True)
        return True, f"Bought {c.data['name']}!"

    def combine_or_sell_move(self, slot_idx: int, sell: bool = False) -> str:
        p = self.sim.player
        if not (0 <= slot_idx < len(p.moves)):
            return ""
        mv = p.moves[slot_idx]
        if sell:
            if len(p.moves) <= 1:
                return "Must keep at least 1 Move!"
            val = mv.sell_price()
            p.materials += val
            p.moves.pop(slot_idx)
            self.sim.recompute_stats()
            return f"Sold {mv.name} (+{val})"

        # Try combining with another identical move of same tier < 4
        if mv.tier >= 4:
            return "Already Tier IV!"
        for j, other in enumerate(p.moves):
            if j != slot_idx and other.move_id == mv.move_id and other.tier == mv.tier:
                mv.tier += 1
                mv.cursed = mv.cursed or other.cursed
                p.moves.pop(j)
                self.sim.recompute_stats()
                return f"Combined {mv.name} -> Tier {mv.tier}!"
        return "Need 2 same-tier Moves to combine"
