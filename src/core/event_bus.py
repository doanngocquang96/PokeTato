from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

E = TypeVar("E")
Handler = Callable[[Any], None]


class EventRecursionError(RuntimeError):
    """Raised when nested event emission exceeds the safety depth limit."""


@dataclass(slots=True)
class Subscription:
    event_type: type[Any]
    callback: Handler
    priority: int = 0
    owner_id: str | None = None
    _token: int = 0


@dataclass(slots=True)
class EventBus:
    """Synchronous typed EventBus with priority ordering & recursion protection.

    Design guarantees:
    - Higher ``priority`` runs first (ties preserve registration order).
    - Snapshots subscriber list before iterating so handlers can safely
      subscribe/unsubscribe during dispatch.
    - Tracks nested ``emit`` depth and caps it via ``max_depth`` to prevent
      infinite hook loops (e.g. on_damage -> explosion -> heal -> on_damage).
    - Supports ``unsubscribe_owner(owner_id)`` to cleanly remove all hooks
      when a weapon, item, or character modifier is removed.
    """

    max_depth: int = 16
    _subscribers: dict[type[Any], list[Subscription]] = field(
        default_factory=lambda: defaultdict(list)
    )
    _next_token: int = 0
    _depth: int = 0

    def subscribe(
        self,
        event_type: type[E],
        callback: Callable[[E], None],
        *,
        priority: int = 0,
        owner_id: str | None = None,
    ) -> Subscription:
        self._next_token += 1
        sub = Subscription(
            event_type=event_type,
            callback=callback,
            priority=priority,
            owner_id=owner_id,
            _token=self._next_token,
        )
        bucket = self._subscribers[event_type]
        bucket.append(sub)
        # Higher priority first; FIFO order on equal priority.
        bucket.sort(key=lambda s: (-s.priority, s._token))
        return sub

    def unsubscribe(self, sub: Subscription) -> None:
        bucket = self._subscribers.get(sub.event_type)
        if not bucket:
            return
        self._subscribers[sub.event_type] = [s for s in bucket if s._token != sub._token]

    def unsubscribe_owner(self, owner_id: str) -> int:
        removed = 0
        for event_type, bucket in list(self._subscribers.items()):
            kept = [s for s in bucket if s.owner_id != owner_id]
            removed += len(bucket) - len(kept)
            self._subscribers[event_type] = kept
        return removed

    def emit(self, event: object) -> None:
        if self._depth >= self.max_depth:
            raise EventRecursionError(
                f"EventBus recursion depth exceeded ({self.max_depth}) while emitting "
                f"{type(event).__name__}"
            )
        bucket = self._subscribers.get(type(event))
        if not bucket:
            return
        self._depth += 1
        try:
            for sub in list(bucket):
                sub.callback(event)
        finally:
            self._depth -= 1

    def listener_count(self, event_type: type[Any]) -> int:
        return len(self._subscribers.get(event_type, ()))


# --- Core Gameplay Event Types (extensible across phases) ---


@dataclass(slots=True)
class WaveStartEvent:
    wave_number: int


@dataclass(slots=True)
class WaveEndEvent:
    wave_number: int


@dataclass(slots=True)
class DamageEvent:
    source_id: str | None
    target_id: str
    amount: float
    is_crit: bool = False
    is_dodged: bool = False
    cancelled: bool = False


@dataclass(slots=True)
class HealEvent:
    player_id: int
    amount: float


@dataclass(slots=True)
class KillEvent:
    killer_player_id: int | None
    enemy_id: str
    was_crit: bool = False


@dataclass(slots=True)
class PickupMaterialEvent:
    player_id: int
    amount: int


@dataclass(slots=True)
class LevelUpEvent:
    player_id: int
    new_level: int


@dataclass(slots=True)
class ShopRerollEvent:
    player_id: int
    cost: int
