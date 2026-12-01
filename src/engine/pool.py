from __future__ import annotations

from collections.abc import Callable
from typing import Generic, TypeVar

T = TypeVar("T")


class ObjectPool(Generic[T]):
    """Reusable object pool to minimize GC allocations for bullets, gems, and VFX."""

    __slots__ = ("_factory", "_reset", "_free", "_total_created")

    def __init__(
        self,
        factory: Callable[[], T],
        *,
        reset: Callable[[T], None] | None = None,
        initial_capacity: int = 0,
    ) -> None:
        self._factory = factory
        self._reset = reset
        self._free: list[T] = [factory() for _ in range(initial_capacity)]
        self._total_created = initial_capacity

    @property
    def pooled_count(self) -> int:
        return len(self._free)

    @property
    def total_created(self) -> int:
        return self._total_created

    @property
    def active_count(self) -> int:
        return self._total_created - len(self._free)

    def acquire(self) -> T:
        if self._free:
            return self._free.pop()
        self._total_created += 1
        return self._factory()

    def release(self, obj: T) -> None:
        if self._reset is not None:
            self._reset(obj)
        self._free.append(obj)
