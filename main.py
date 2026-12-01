from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pygame

from src.core.game_loop import FixedTimestepClock
from src.core.input import PlayerInput
from src.core.state_machine import GameStateId, StateMachine
from src.engine.camera import Camera2D
from src.persistence.profiles import ProfileManager
from src.persistence.progression import ProfileSaveData, ProgressionStore
from src.persistence.run_save import (
    RunSaveStore,
    RunSnapshot,
    capture_run_snapshot,
    restore_run_snapshot,
)
from src.rendering.debug_overlay import DebugOverlay
from src.rendering.hud import GameHUD
from src.rendering.pygame_input import (
    CompositeInputSource,
    GamepadInputSource,
    KeyboardMouseInputSource,
)
from src.rendering.world_renderer import WorldRenderer
from src.simulation.world import ArenaBounds, World
from src.systems.between_wave import BetweenWaveSession
from src.systems.data_loader import GameDatabase, load_game_database
from src.ui.accessibility_ui import AccessibilityPanel
from src.ui.between_wave_ui import BetweenWaveUI
from src.ui.codex_ui import CodexScreen
from src.ui.profiles_ui import ProfilesOverlay

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
ARENA_WIDTH = 1600.0
ARENA_HEIGHT = 1200.0


@dataclass(slots=True)
class _NoOpState:
    state_id: GameStateId

    def on_enter(self, previous: GameStateId | None) -> None:
        _ = previous

    def on_exit(self, next_state: GameStateId) -> None:
        _ = next_state

    def fixed_update(self, dt: float) -> None:
        _ = dt


@dataclass(slots=True)
class RunSessionContext:
    profile_manager: ProfileManager
    profile: ProfileSaveData
    progression_store: ProgressionStore
    run_save_store: RunSaveStore
    wave_start_snapshot: RunSnapshot | None = None
    last_new_achievements: list[str] = field(default_factory=list)

    def sync_active_profile(self, db: GameDatabase, world: World) -> RunSnapshot | None:
        self.progression_store = self.profile_manager.progression_store()
        self.run_save_store = self.profile_manager.run_save_store()
        self.profile = self.profile_manager.load_active(db)
        world.accessibility = self.profile.accessibility.model_copy(deep=True)
        world.unlocked_item_ids = set(self.profile.unlocked_items)
        return self.run_save_store.load()


@dataclass(slots=True)
class PlayingState:
    world: World
    camera: Camera2D
    input_sources: dict[int, CompositeInputSource]
    fsm: StateMachine
    between_wave: BetweenWaveSession
    between_wave_ui: BetweenWaveUI
    ctx: RunSessionContext
    state_id: GameStateId = GameStateId.PLAYING

    def on_enter(self, previous: GameStateId | None) -> None:
        _ = previous

    def on_exit(self, next_state: GameStateId) -> None:
        _ = next_state

    def fixed_update(self, dt: float) -> None:
        inputs: dict[int, PlayerInput] = {}
        for player in self.world.players:
            src = self.input_sources.get(player.player_id)
            if src is not None:
                inputs[player.player_id] = src.sample(player_pos=(player.x, player.y))

        self.world.step(dt, inputs)

        shake = self.world.consume_screen_shake()
        if shake > 0.0:
            self.camera.add_shake(shake, duration=0.18)

        tx, ty = self.world.average_player_position()
        self.camera.update(
            dt,
            tx,
            ty,
            arena_width=self.world.arena.width,
            arena_height=self.world.arena.height,
        )

        if self.world.all_players_dead:
            self.ctx.last_new_achievements = self.ctx.progression_store.record_progress(
                self.ctx.profile, self.world, is_victory=False, run_ended=True
            )
            self.ctx.run_save_store.clear()
            self.fsm.transition(GameStateId.GAME_OVER)
        elif self.world.run_victory:
            self.ctx.last_new_achievements = self.ctx.progression_store.record_progress(
                self.ctx.profile, self.world, is_victory=True, run_ended=True
            )
            self.ctx.run_save_store.clear()
            self.fsm.transition(GameStateId.VICTORY)
        elif self.world.wave_completed:
            self.ctx.progression_store.record_progress(
                self.ctx.profile, self.world, is_victory=False, run_ended=False
            )
            if self.world.players:
                self.world.unlocked_item_ids = set(self.ctx.profile.unlocked_items)
                self.between_wave.enter(self.world, self.world.players[0])
                self.between_wave_ui.reset_selection()
                snap = capture_run_snapshot(
                    self.world, self.between_wave, next_wave_to_play=self.world.wave_number + 1
                )
                self.ctx.run_save_store.save(snap)
            self.fsm.transition(GameStateId.SHOP)


def _start_wave_with_retry_snapshot(
    world: World,
    wave_number: int,
    camera: Camera2D,
    between_wave: BetweenWaveSession,
    ctx: RunSessionContext,
) -> None:
    ctx.wave_start_snapshot = capture_run_snapshot(
        world, between_wave, next_wave_to_play=wave_number
    )
    world.start_wave(wave_number)
    tx, ty = world.average_player_position()
    camera.snap_to(tx, ty, arena_width=world.arena.width, arena_height=world.arena.height)


def _start_new_run(
    world: World,
    db: GameDatabase,
    character_id: str,
    danger_level: int,
    camera: Camera2D,
    between_wave: BetweenWaveSession,
    ctx: RunSessionContext,
) -> None:
    world.players.clear()
    world.total_kills = 0
    world.enemy_kills_by_id.clear()
    world.banned_item_ids.clear()
    world.bans_used = 0
    world.map_id = "crash_zone"
    world.danger_level = danger_level
    world.endless_mode = False
    world.accessibility = ctx.profile.accessibility.model_copy(deep=True)
    world.unlocked_item_ids = set(ctx.profile.unlocked_items)
    between_wave.shop.slots.clear()
    ctx.last_new_achievements = []

    player = world.spawn_player(character_id)
    char_def = db.characters[character_id]
    if char_def.starting_weapon_choices:
        world.equip_weapon(player, char_def.starting_weapon_choices[0])

    _start_wave_with_retry_snapshot(world, 1, camera, between_wave, ctx)


def _begin_next_wave(
    world: World,
    camera: Camera2D,
    fsm: StateMachine,
    between_wave: BetweenWaveSession,
    ctx: RunSessionContext,
) -> None:
    next_wave = world.wave_number + 1
    _start_wave_with_retry_snapshot(world, next_wave, camera, between_wave, ctx)
    fsm.transition(GameStateId.PLAYING)


def run_game() -> None:
    root = Path(__file__).resolve().parent
    db = load_game_database(root / "data")
    profile_manager = ProfileManager(root / "saves")
    progression_store = profile_manager.progression_store()
    run_save_store = profile_manager.run_save_store()
    profile = profile_manager.load_active(db)
    ctx = RunSessionContext(
        profile_manager=profile_manager,
        profile=profile,
        progression_store=progression_store,
        run_save_store=run_save_store,
    )

    char_ids = list(db.characters.keys())
    selected_char_idx = 0
    selected_danger = 0

    pygame.init()
    pygame.joystick.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("GameA — Phase 4 New Dawn (pygame-ce)")
    pg_clock = pygame.time.Clock()

    camera = Camera2D(viewport_width=float(SCREEN_WIDTH), viewport_height=float(SCREEN_HEIGHT))
    world = World(
        seed=1337,
        arena=ArenaBounds(width=ARENA_WIDTH, height=ARENA_HEIGHT),
        db=db,
        accessibility=ctx.profile.accessibility.model_copy(deep=True),
        unlocked_item_ids=set(ctx.profile.unlocked_items),
    )
    between_wave = BetweenWaveSession()
    between_wave_ui = BetweenWaveUI()
    accessibility_ui = AccessibilityPanel()
    codex_ui = CodexScreen()
    profiles_ui = ProfilesOverlay()

    kb_mouse = KeyboardMouseInputSource(camera=camera)
    gamepad = GamepadInputSource(device_index=0)
    input_sources = {0: CompositeInputSource(kb_mouse, gamepad)}

    fsm = StateMachine()
    fsm.register(_NoOpState(GameStateId.MENU))
    fsm.register(
        PlayingState(
            world=world,
            camera=camera,
            input_sources=input_sources,
            fsm=fsm,
            between_wave=between_wave,
            between_wave_ui=between_wave_ui,
            ctx=ctx,
        )
    )
    fsm.register(_NoOpState(GameStateId.SHOP))
    fsm.register(_NoOpState(GameStateId.PAUSE))
    fsm.register(_NoOpState(GameStateId.GAME_OVER))
    fsm.register(_NoOpState(GameStateId.VICTORY))
    fsm.transition(GameStateId.MENU)

    sim_clock = FixedTimestepClock(fixed_dt=1.0 / 60.0)
    renderer = WorldRenderer()
    hud = GameHUD()
    debug_overlay = DebugOverlay()

    cached_saved_run: RunSnapshot | None = ctx.run_save_store.load()
    running = True
    while running:
        raw_dt = pg_clock.tick(144) / 1000.0
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
                gamepad.refresh_device()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if codex_ui.open:
                    if event.button == 1:
                        codex_ui.handle_click(event.pos)
                    continue
                if profiles_ui.open:
                    if event.button == 1 and profiles_ui.handle_click(
                        event.pos, profile_manager, db
                    ):
                        cached_saved_run = ctx.sync_active_profile(db, world)
                        selected_danger = min(selected_danger, ctx.profile.highest_danger_unlocked)
                    continue
                if accessibility_ui.open:
                    continue
                if event.button == 3 and fsm.current_id == GameStateId.PLAYING:
                    kb_mouse.toggle_manual_aim()
                elif (
                    event.button == 1
                    and fsm.current_id == GameStateId.SHOP
                    and between_wave_ui.handle_click(event.pos, world, between_wave)
                ):
                    _begin_next_wave(world, camera, fsm, between_wave, ctx)
            elif event.type == pygame.KEYDOWN:
                if codex_ui.open:
                    codex_ui.handle_key(event.key, db, ctx.profile)
                    continue
                if profiles_ui.open:
                    if profiles_ui.handle_key(event.key, profile_manager, db):
                        cached_saved_run = ctx.sync_active_profile(db, world)
                        selected_danger = min(selected_danger, ctx.profile.highest_danger_unlocked)
                    continue
                if accessibility_ui.open:
                    if accessibility_ui.handle_key(event.key, ctx.profile.accessibility):
                        world.accessibility = ctx.profile.accessibility.model_copy(deep=True)
                        ctx.progression_store.save(ctx.profile)
                    continue

                state = fsm.current_id

                # Global dev hotkeys
                if event.key == pygame.K_F3:
                    debug_overlay.toggle()
                elif event.key == pygame.K_F5:
                    renderer.toggle_debug_gizmos()
                elif event.key == pygame.K_F4 and state == GameStateId.PLAYING:
                    world.spawn_stress_burst(50)
                elif event.key == pygame.K_F6 and world.players:
                    for p in world.players:
                        p.godmode = not p.godmode
                elif event.key == pygame.K_F7 and state == GameStateId.PLAYING:
                    world.wave_time_remaining = 0.05
                elif event.key == pygame.K_F8 and state == GameStateId.PLAYING:
                    _start_wave_with_retry_snapshot(world, 20, camera, between_wave, ctx)
                elif event.key == pygame.K_F9 and state == GameStateId.MENU:
                    ctx.profile.unlock_all(db)
                    ctx.progression_store.save(ctx.profile)
                elif event.key == pygame.K_F10 and world.players:
                    for p in world.players:
                        p.materials += 10000

                elif state == GameStateId.MENU:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_a:
                        accessibility_ui.toggle()
                    elif event.key == pygame.K_c:
                        codex_ui.toggle()
                    elif event.key == pygame.K_p:
                        profiles_ui.toggle()
                    elif event.key == pygame.K_LEFT:
                        selected_char_idx = (selected_char_idx - 1) % len(char_ids)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        selected_char_idx = (selected_char_idx + 1) % len(char_ids)
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        selected_danger = min(5, selected_danger + 1)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        selected_danger = max(0, selected_danger - 1)
                    elif event.key == pygame.K_r and cached_saved_run is not None:
                        restore_run_snapshot(cached_saved_run, world, between_wave)
                        world.unlocked_item_ids = set(ctx.profile.unlocked_items)
                        if world.players:
                            between_wave.enter(world, world.players[0])
                            between_wave_ui.reset_selection()
                        fsm.transition(GameStateId.SHOP)
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        cid = char_ids[selected_char_idx]
                        if (
                            ctx.profile.is_character_unlocked(cid)
                            and selected_danger <= ctx.profile.highest_danger_unlocked
                        ):
                            _start_new_run(
                                world, db, cid, selected_danger, camera, between_wave, ctx
                            )
                            fsm.transition(GameStateId.PLAYING)

                elif state == GameStateId.PLAYING:
                    if event.key in (pygame.K_p, pygame.K_ESCAPE):
                        fsm.transition(GameStateId.PAUSE)

                elif state == GameStateId.PAUSE:
                    if event.key in (pygame.K_p, pygame.K_ESCAPE):
                        fsm.transition(GameStateId.PLAYING)
                    elif event.key == pygame.K_c:
                        codex_ui.toggle()
                    elif event.key == pygame.K_a:
                        accessibility_ui.toggle()
                    elif event.key == pygame.K_q:
                        cached_saved_run = ctx.run_save_store.load()
                        fsm.transition(GameStateId.MENU)

                elif state == GameStateId.SHOP:
                    if between_wave_ui.handle_key(event.key, world, between_wave):
                        _begin_next_wave(world, camera, fsm, between_wave, ctx)

                elif state == GameStateId.GAME_OVER:
                    can_retry = (
                        ctx.profile.accessibility.retry_wave_enabled
                        and ctx.wave_start_snapshot is not None
                    )
                    if (
                        event.key == pygame.K_t
                        and can_retry
                        and ctx.wave_start_snapshot is not None
                    ):
                        restore_run_snapshot(ctx.wave_start_snapshot, world, between_wave)
                        _start_wave_with_retry_snapshot(
                            world,
                            ctx.wave_start_snapshot.next_wave_to_play,
                            camera,
                            between_wave,
                            ctx,
                        )
                        fsm.transition(GameStateId.PLAYING)
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        _start_new_run(
                            world,
                            db,
                            char_ids[selected_char_idx],
                            selected_danger,
                            camera,
                            between_wave,
                            ctx,
                        )
                        fsm.transition(GameStateId.PLAYING)
                    elif event.key == pygame.K_ESCAPE:
                        cached_saved_run = ctx.run_save_store.load()
                        fsm.transition(GameStateId.MENU)

                elif state == GameStateId.VICTORY:
                    if event.key == pygame.K_e:
                        world.endless_mode = True
                        world.run_victory = False
                        if world.players:
                            between_wave.enter(world, world.players[0])
                            between_wave_ui.reset_selection()
                            snap = capture_run_snapshot(
                                world, between_wave, next_wave_to_play=world.wave_number + 1
                            )
                            ctx.run_save_store.save(snap)
                        fsm.transition(GameStateId.SHOP)
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        _start_new_run(
                            world,
                            db,
                            char_ids[selected_char_idx],
                            selected_danger,
                            camera,
                            between_wave,
                            ctx,
                        )
                        fsm.transition(GameStateId.PLAYING)
                    elif event.key == pygame.K_ESCAPE:
                        cached_saved_run = ctx.run_save_store.load()
                        fsm.transition(GameStateId.MENU)

        steps = sim_clock.advance(raw_dt)
        for _ in range(steps):
            fsm.fixed_update(sim_clock.fixed_dt)

        cur = fsm.current_id
        if cur == GameStateId.MENU:
            hud.draw_menu(
                screen,
                db,
                char_ids[selected_char_idx],
                selected_danger,
                ctx.profile,
                cached_saved_run,
                gamepad.connected,
            )
        else:
            renderer.draw(screen, world, camera)
            if cur == GameStateId.SHOP:
                between_wave_ui.draw(screen, world, between_wave, mouse_pos)
            else:
                hud.draw_gameplay_hud(screen, world)
                if cur == GameStateId.PAUSE:
                    hud.draw_pause(screen)
                elif cur == GameStateId.GAME_OVER:
                    can_retry = (
                        ctx.profile.accessibility.retry_wave_enabled
                        and ctx.wave_start_snapshot is not None
                    )
                    hud.draw_game_over(screen, world, can_retry_wave=can_retry)
                elif cur == GameStateId.VICTORY:
                    hud.draw_victory(screen, world, new_achievements=ctx.last_new_achievements)

        accessibility_ui.draw(screen, ctx.profile.accessibility)
        codex_ui.draw(screen, db, ctx.profile, mouse_pos)
        profiles_ui.draw(screen, profile_manager, db, mouse_pos)
        debug_overlay.draw(
            screen,
            fps=pg_clock.get_fps(),
            state_id=cur,
            clock=sim_clock,
            world=world,
        )
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    run_game()
