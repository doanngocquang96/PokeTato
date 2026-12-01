from __future__ import annotations

import math

import pygame

from src.core.input import PlayerInput
from src.engine.camera import Camera2D


class KeyboardMouseInputSource:
    """Samples Keyboard (WASD/Arrows) + optional Mouse manual aim (LMB hold or RMB toggle)."""

    def __init__(
        self,
        camera: Camera2D | None = None,
        *,
        use_arrows_only: bool = False,
    ) -> None:
        self._camera = camera
        self._use_arrows_only = use_arrows_only
        self.manual_aim_toggled: bool = False

    def toggle_manual_aim(self) -> None:
        self.manual_aim_toggled = not self.manual_aim_toggled

    def sample(self) -> PlayerInput:
        keys = pygame.key.get_pressed()
        mx = 0.0
        my = 0.0
        if self._use_arrows_only:
            if keys[pygame.K_LEFT]:
                mx -= 1.0
            if keys[pygame.K_RIGHT]:
                mx += 1.0
            if keys[pygame.K_UP]:
                my -= 1.0
            if keys[pygame.K_DOWN]:
                my += 1.0
        else:
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                mx -= 1.0
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                mx += 1.0
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                my -= 1.0
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                my += 1.0

        aim_x: float | None = None
        aim_y: float | None = None
        mouse_buttons = pygame.mouse.get_pressed(num_buttons=3)
        if self._camera is not None and (mouse_buttons[0] or self.manual_aim_toggled):
            sx, sy = pygame.mouse.get_pos()
            aim_x, aim_y = self._camera.screen_to_world(float(sx), float(sy))

        return PlayerInput(
            move_x=mx,
            move_y=my,
            manual_aim_x=aim_x,
            manual_aim_y=aim_y,
            confirm_pressed=bool(keys[pygame.K_RETURN] or keys[pygame.K_SPACE]),
            cancel_pressed=bool(keys[pygame.K_ESCAPE]),
        )


class GamepadInputSource:
    """Samples a connected pygame Joystick (left stick / D-pad move, right stick aim)."""

    def __init__(self, device_index: int = 0, *, deadzone: float = 0.22) -> None:
        self._device_index = device_index
        self._deadzone = deadzone
        self._joystick: pygame.joystick.JoystickType | None = None
        self.refresh_device()

    def refresh_device(self) -> None:
        if not pygame.joystick.get_init():
            pygame.joystick.init()
        if self._device_index < pygame.joystick.get_count():
            joy = pygame.joystick.Joystick(self._device_index)
            if not joy.get_init():
                joy.init()
            self._joystick = joy
        else:
            self._joystick = None

    @property
    def connected(self) -> bool:
        return self._joystick is not None and self._joystick.get_init()

    def sample(self, *, player_pos: tuple[float, float] = (0.0, 0.0)) -> PlayerInput:
        if self._joystick is None or not self._joystick.get_init():
            return PlayerInput()

        mx = 0.0
        my = 0.0
        num_axes = self._joystick.get_numaxes()
        if num_axes >= 2:
            ax = float(self._joystick.get_axis(0))
            ay = float(self._joystick.get_axis(1))
            if math.hypot(ax, ay) >= self._deadzone:
                mx, my = ax, ay

        if self._joystick.get_numhats() > 0:
            hx, hy = self._joystick.get_hat(0)
            if hx != 0 or hy != 0:
                mx = float(hx)
                my = float(-hy)

        aim_x: float | None = None
        aim_y: float | None = None
        if num_axes >= 4:
            rx = float(self._joystick.get_axis(2))
            ry = float(self._joystick.get_axis(3))
            if math.hypot(rx, ry) >= self._deadzone + 0.08:
                aim_x = player_pos[0] + rx * 300.0
                aim_y = player_pos[1] + ry * 300.0

        num_buttons = self._joystick.get_numbuttons()
        confirm = bool(num_buttons > 0 and self._joystick.get_button(0))
        cancel = bool(num_buttons > 1 and self._joystick.get_button(1))
        pause = bool(num_buttons > 7 and self._joystick.get_button(7))

        return PlayerInput(
            move_x=mx,
            move_y=my,
            manual_aim_x=aim_x,
            manual_aim_y=aim_y,
            confirm_pressed=confirm,
            cancel_pressed=cancel,
            pause_pressed=pause,
        )


class CompositeInputSource:
    """Combines Keyboard+Mouse and an optional Gamepad into one seamless PlayerInput."""

    def __init__(
        self,
        keyboard_mouse: KeyboardMouseInputSource,
        gamepad: GamepadInputSource | None = None,
    ) -> None:
        self.keyboard_mouse = keyboard_mouse
        self.gamepad = gamepad

    def sample(self, *, player_pos: tuple[float, float] = (0.0, 0.0)) -> PlayerInput:
        kb = self.keyboard_mouse.sample()
        if self.gamepad is None or not self.gamepad.connected:
            return kb
        gp = self.gamepad.sample(player_pos=player_pos)
        move_x = gp.move_x if abs(gp.move_x) > 0.01 else kb.move_x
        move_y = gp.move_y if abs(gp.move_y) > 0.01 else kb.move_y
        aim_x = gp.manual_aim_x if gp.manual_aim_x is not None else kb.manual_aim_x
        aim_y = gp.manual_aim_y if gp.manual_aim_y is not None else kb.manual_aim_y
        return PlayerInput(
            move_x=move_x,
            move_y=move_y,
            manual_aim_x=aim_x,
            manual_aim_y=aim_y,
            confirm_pressed=kb.confirm_pressed or gp.confirm_pressed,
            cancel_pressed=kb.cancel_pressed or gp.cancel_pressed,
            pause_pressed=kb.pause_pressed or gp.pause_pressed,
        )


# Backwards-compatible alias for Phase 0 code.
KeyboardInputSource = KeyboardMouseInputSource
