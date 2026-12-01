from __future__ import annotations

from enum import StrEnum
from typing import Protocol


class GameStateId(StrEnum):
    MENU = "menu"
    PLAYING = "playing"
    SHOP = "shop"
    PAUSE = "pause"
    GAME_OVER = "game_over"
    VICTORY = "victory"


class GameState(Protocol):
    state_id: GameStateId

    def on_enter(self, previous: GameStateId | None) -> None: ...

    def on_exit(self, next_state: GameStateId) -> None: ...

    def fixed_update(self, dt: float) -> None: ...


class StateMachine:
    """Explicit finite state machine for top-level game flow."""

    def __init__(self) -> None:
        self._states: dict[GameStateId, GameState] = {}
        self._current: GameState | None = None

    @property
    def current(self) -> GameState | None:
        return self._current

    @property
    def current_id(self) -> GameStateId | None:
        return self._current.state_id if self._current is not None else None

    def register(self, state: GameState) -> None:
        self._states[state.state_id] = state

    def transition(self, target: GameStateId) -> None:
        if target not in self._states:
            raise KeyError(f"Unregistered game state: {target}")
        prev_id = self._current.state_id if self._current is not None else None
        if prev_id == target:
            return
        if self._current is not None:
            self._current.on_exit(target)
        self._current = self._states[target]
        self._current.on_enter(prev_id)

    def fixed_update(self, dt: float) -> None:
        if self._current is not None:
            self._current.fixed_update(dt)
