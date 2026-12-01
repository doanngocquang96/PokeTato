from __future__ import annotations

import random
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


class SeededRNG:
    """Deterministic local random number generator.

    Simulation code must NEVER import or call the global ``random`` module.
    Use ``SeededRNG`` instances (and ``fork`` for independent subsystems like
    shop rolls vs. combat crits) so any run can be replayed deterministically.
    """

    def __init__(self, seed: int) -> None:
        self._seed = seed
        self._rng = random.Random(seed)

    @property
    def seed(self) -> int:
        return self._seed

    def fork(self, salt: str) -> SeededRNG:
        """Derive a deterministic child RNG for an isolated subsystem."""
        # Deterministic FNV-1a-style mix (avoid Python's randomized hash()).
        acc = 2166136261 ^ (self._seed & 0xFFFFFFFF)
        for ch in salt.encode("utf-8"):
            acc = ((acc ^ ch) * 16777619) & 0xFFFFFFFF
        child_seed = (self._rng.getrandbits(32) ^ acc) & 0xFFFFFFFF
        return SeededRNG(child_seed)

    def random(self) -> float:
        return self._rng.random()

    def uniform(self, a: float, b: float) -> float:
        return self._rng.uniform(a, b)

    def randint(self, a: int, b: int) -> int:
        return self._rng.randint(a, b)

    def chance(self, probability: float) -> bool:
        """Return True with given probability clamped to [0.0, 1.0]."""
        if probability <= 0.0:
            return False
        if probability >= 1.0:
            return True
        return self._rng.random() < probability

    def choice(self, seq: Sequence[T]) -> T:
        return self._rng.choice(seq)

    def weighted_choice(self, items: Sequence[T], weights: Sequence[float]) -> T:
        if len(items) != len(weights) or not items:
            raise ValueError("items and weights must be non-empty and equal length")
        return self._rng.choices(items, weights=weights, k=1)[0]
