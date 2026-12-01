from __future__ import annotations

from dataclasses import dataclass

import pytest

from src.core.event_bus import DamageEvent, EventBus, EventRecursionError
from src.core.game_loop import FixedTimestepClock
from src.core.rng import SeededRNG
from src.core.state_machine import GameStateId, StateMachine


def test_seeded_rng_determinism_and_fork() -> None:
    a = SeededRNG(42)
    b = SeededRNG(42)
    assert [a.randint(1, 1000) for _ in range(10)] == [b.randint(1, 1000) for _ in range(10)]

    combat_a = a.fork("combat")
    combat_b = b.fork("combat")
    shop_a = a.fork("shop")
    assert [combat_a.random() for _ in range(5)] == [combat_b.random() for _ in range(5)]
    assert combat_a.seed != shop_a.seed


def test_fixed_timestep_accumulator_and_clamp() -> None:
    clock = FixedTimestepClock(fixed_dt=1.0 / 60.0, max_frame_dt=0.25, max_steps_per_frame=8)
    assert clock.advance(0.01) == 0
    assert clock.advance(0.01) == 1  # 0.02 >= 1/60 (~0.01667)
    assert clock.total_ticks == 1

    # Huge lag spike (5 seconds) must be clamped by max_steps_per_frame.
    steps = clock.advance(5.0)
    assert steps == 8
    assert clock.interpolation_alpha == 0.0


def test_event_bus_priority_and_owner_unsubscribe() -> None:
    bus = EventBus()
    order: list[str] = []

    bus.subscribe(DamageEvent, lambda _e: order.append("low"), priority=0, owner_id="item_1")
    bus.subscribe(DamageEvent, lambda _e: order.append("high"), priority=10, owner_id="item_2")
    bus.subscribe(DamageEvent, lambda _e: order.append("mid"), priority=5, owner_id="item_1")

    bus.emit(DamageEvent(source_id="p0", target_id="e1", amount=10.0))
    assert order == ["high", "mid", "low"]

    removed = bus.unsubscribe_owner("item_1")
    assert removed == 2
    order.clear()
    bus.emit(DamageEvent(source_id="p0", target_id="e1", amount=10.0))
    assert order == ["high"]


def test_event_bus_recursion_guard() -> None:
    bus = EventBus(max_depth=4)

    def recursive_handler(ev: DamageEvent) -> None:
        bus.emit(DamageEvent(source_id=ev.source_id, target_id=ev.target_id, amount=ev.amount))

    bus.subscribe(DamageEvent, recursive_handler)
    with pytest.raises(EventRecursionError):
        bus.emit(DamageEvent(source_id="p0", target_id="e1", amount=5.0))


@dataclass(slots=True)
class _DummyState:
    state_id: GameStateId
    log: list[str]

    def on_enter(self, previous: GameStateId | None) -> None:
        self.log.append(f"enter:{self.state_id}:{previous}")

    def on_exit(self, next_state: GameStateId) -> None:
        self.log.append(f"exit:{self.state_id}:{next_state}")

    def fixed_update(self, dt: float) -> None:
        self.log.append(f"tick:{self.state_id}:{dt:.3f}")


def test_state_machine_transitions() -> None:
    log: list[str] = []
    fsm = StateMachine()
    fsm.register(_DummyState(GameStateId.MENU, log))
    fsm.register(_DummyState(GameStateId.PLAYING, log))

    fsm.transition(GameStateId.MENU)
    fsm.fixed_update(0.016)
    fsm.transition(GameStateId.PLAYING)
    fsm.transition(GameStateId.PLAYING)  # No-op on same state

    assert fsm.current_id == GameStateId.PLAYING
    assert log == [
        "enter:menu:None",
        "tick:menu:0.016",
        "exit:menu:playing",
        "enter:playing:menu",
    ]
