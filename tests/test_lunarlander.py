"""Unit tests for the PyGame Lunar Lander.

The suite runs headlessly: ``conftest.py`` sets the SDL dummy drivers and
initialises PyGame before these tests are collected.
"""

import os
import sys

import pygame
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lunarlander as ll
from lunarlander import Boulder, Lander, Moon, V

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def lander():
    return Lander()


@pytest.fixture()
def moon():
    return Moon()


@pytest.fixture()
def surface():
    screen = pygame.display.get_surface()
    if screen is None:
        screen = pygame.display.set_mode((ll.SCREEN_WIDTH, ll.SCREEN_HEIGHT))
    return screen


@pytest.fixture()
def game(surface):
    return ll.LunarLander(surface=surface)


# ---------------------------------------------------------------------------
# Vector math
# ---------------------------------------------------------------------------

def test_vector_defaults():
    v = V()
    assert v.x == 0.0
    assert v.y == 0.0


def test_vector_from_polar_up():
    v = V(magnitude=5, angle=0)
    assert v.x == pytest.approx(0.0, abs=1e-9)
    assert v.y == pytest.approx(5.0)


def test_vector_from_polar_right():
    v = V(magnitude=5, angle=90)
    assert v.x == pytest.approx(5.0)
    assert v.y == pytest.approx(0.0, abs=1e-9)


def test_vector_magnitude():
    assert V(3, 4).magnitude == pytest.approx(5.0)


def test_vector_angle_cardinals():
    assert V(0, 5).angle == pytest.approx(0.0)
    assert V(5, 0).angle == pytest.approx(90.0)
    assert V(0, -5).angle == pytest.approx(180.0)
    assert V(-5, 0).angle == pytest.approx(270.0)


def test_vector_polar_roundtrip():
    assert V(magnitude=10, angle=30).angle == pytest.approx(30.0)


def test_vector_rotate_right_then_up():
    v = V(5, 0)
    v.rotate(90)
    assert v.x == pytest.approx(0.0, abs=1e-6)
    assert v.y == pytest.approx(5.0, abs=1e-6)


def test_vector_rotate_up_then_left():
    v = V(0, 5)
    v.rotate(90)
    assert v.x == pytest.approx(-5.0, abs=1e-6)
    assert v.y == pytest.approx(0.0, abs=1e-6)


def test_vector_add():
    total = V(1, 2) + V(3, 4)
    assert total.x == 4.0
    assert total.y == 6.0


def test_vector_iadd():
    v = V(1, 1)
    v += V(2, 3)
    assert v == V(3, 4)


def test_vector_equality():
    assert V(1, 2) == V(1, 2)
    assert V(1, 2) != V(2, 1)


# ---------------------------------------------------------------------------
# Lander physics
# ---------------------------------------------------------------------------

def test_gravity_pulls_lander_down(lander):
    before = lander.velocity.y
    lander.physics_update(ll.DEFAULT_DT)
    assert lander.velocity.y == pytest.approx(before - ll.GRAVITY * ll.DEFAULT_DT)


def test_gravity_skipped_when_landed(lander):
    lander.landed = True
    before = lander.velocity.y
    lander.physics_update(ll.DEFAULT_DT)
    assert lander.velocity.y == before


def test_mass_includes_fuel(lander):
    assert lander.mass == pytest.approx(ll.DRY_MASS + lander.fuel)
    lander.fuel = 0
    assert lander.mass == pytest.approx(ll.DRY_MASS)


def test_thrust_burns_fuel_and_speeds_up(lander):
    initial_fuel = lander.fuel
    initial_speed = lander.velocity.magnitude
    lander.set_boosting(True)
    lander.update(ll.DEFAULT_DT)
    assert lander.fuel == pytest.approx(initial_fuel - ll.FUEL_BURN_RATE * ll.DEFAULT_DT)
    assert lander.fuel < initial_fuel
    assert lander.velocity.magnitude > initial_speed
    assert lander.boosting is True


def test_engine_out_is_noop(lander):
    lander.fuel = 0
    lander.set_boosting(True)
    assert lander.boosting is False
    lander.update(ll.DEFAULT_DT)
    assert lander.fuel == 0
    # Only gravity acts once the tank is empty.
    assert lander.velocity.y == pytest.approx(-ll.GRAVITY * ll.DEFAULT_DT)


def test_mid_frame_fuel_exhaustion_still_thrusts(lander):
    """Fuel exhausted mid-step must still deliver the partial impulse.

    The tank holds enough for half the frame; that half-burn must produce
    thrust for the whole step rather than being discarded, so the velocity
    change is thrust-minus-gravity, not gravity alone.
    """
    burn = ll.FUEL_BURN_RATE * ll.DEFAULT_DT * 0.5
    lander.fuel = burn
    lander.set_boosting(True)
    assert lander.boosting is True
    lander.update(ll.DEFAULT_DT)
    assert lander.fuel == pytest.approx(0.0, abs=1e-9)
    assert lander.boosting is False
    thrust = burn / ll.DEFAULT_DT * ll.EXHAUST_VELOCITY
    assert thrust / ll.DRY_MASS > ll.GRAVITY  # partial burn beats gravity
    accel = thrust / ll.DRY_MASS - ll.GRAVITY
    assert lander.velocity.y == pytest.approx(accel * ll.DEFAULT_DT)


def test_thrust_acceleration_rises_as_fuel_burns(lander):
    lander.set_boosting(True)
    lander.update(ll.DEFAULT_DT)
    accel_full = lander.velocity.magnitude / ll.DEFAULT_DT
    accel_empty = ll.ENGINE_THRUST / ll.DRY_MASS - ll.GRAVITY
    assert accel_empty > accel_full


def test_thrust_lifts_off_when_landed(lander):
    lander.landed = True
    lander._py = 400
    lander.set_boosting(True)
    lander.update(ll.DEFAULT_DT)
    assert not lander.landed
    assert lander._py < 400


def test_ok_to_land_when_upright_and_slow(lander):
    lander.velocity = V(0, -1.0)
    assert lander.ok_to_land()


def test_ok_to_land_rejects_negative_orientation(lander):
    lander.orientation = -20
    assert not lander.ok_to_land()


def test_ok_to_land_rejects_tilted(lander):
    lander.orientation = 45
    lander.velocity = V(0, -1.0)
    assert not lander.ok_to_land()


def test_ok_to_land_rejects_fast(lander):
    lander.velocity = V(0, -ll.LANDING_VELOCITY_LIMIT * 2)
    assert not lander.ok_to_land()


def test_orientation_is_normalised(lander):
    lander.rotate(720)
    assert lander.orientation == pytest.approx(0.0)
    lander.rotate(-15)
    assert lander.orientation == pytest.approx(345.0)


# ---------------------------------------------------------------------------
# Landing / collision
# ---------------------------------------------------------------------------

def test_safe_landing(lander, moon):
    lander.velocity = V(0, -1.5)
    lander.rect.bottom = moon.rect.top + 5
    lander.check_landed(moon)
    assert lander.landed
    assert lander.intact
    assert lander.velocity == V()
    assert lander.rect.bottom == moon.rect.top


def test_hard_landing_crashes(lander, moon):
    lander.velocity = V(0, -ll.LANDING_VELOCITY_LIMIT * 3)
    lander.rect.bottom = moon.rect.top + 5
    lander.check_landed(moon)
    assert lander.landed
    assert not lander.intact


def test_tilted_landing_crashes(lander, moon):
    lander.orientation = 45
    lander.velocity = V(0, -1.0)
    lander.rect.bottom = moon.rect.top + 5
    lander.check_landed(moon)
    assert lander.landed
    assert not lander.intact


def test_boulder_landing_crashes(lander):
    boulder = Boulder()
    lander.rect.center = boulder.rect.center
    lander.velocity = V(0, -1.0)
    lander.check_landed(boulder)
    assert lander.landed
    assert not lander.intact


def test_lander_does_not_tunnel_through_moon(lander, moon):
    lander._prev_rect = lander.rect.copy()
    lander._prev_rect.bottom = moon.rect.top - 5
    lander.rect.bottom = moon.rect.top + 30
    lander.velocity = V(0, -ll.LANDING_VELOCITY_LIMIT * 3)
    lander.check_landed(moon)
    assert lander.landed
    assert lander.rect.bottom == moon.rect.top


def test_check_landed_ignores_remote_surfaces(lander, moon):
    lander.velocity = V(0, -1.0)
    lander.check_landed(moon)
    assert not lander.landed


# ---------------------------------------------------------------------------
# Moon / Boulder
# ---------------------------------------------------------------------------

def test_moon_is_safe_to_land_on(moon):
    assert moon.landing_ok is True


def test_boulder_is_not_safe_to_land_on():
    assert Boulder().landing_ok is False


def test_boulder_has_transparent_background():
    assert Boulder().image.get_flags() & pygame.SRCALPHA


def test_boulders_sit_on_top_of_moon():
    moon = Moon()
    for _ in range(50):
        boulder = Boulder()
        assert boulder.rect.bottom == moon.rect.top


def test_moon_has_landing_pad():
    moon = Moon()
    assert moon.pad_rect.width == ll.PAD_WIDTH
    assert moon.pad_rect.centerx == ll.SCREEN_WIDTH // 2
    assert moon.pad_rect.top == moon.rect.top


def test_boulders_avoid_landing_pad():
    for _ in range(200):
        x = ll.random_boulder_x()
        assert abs(x - ll.SCREEN_WIDTH // 2) > ll.PAD_WIDTH // 2 + 45


def test_sky_and_moon_surfaces_build():
    assert ll.make_sky().get_size() == (ll.SCREEN_WIDTH, ll.SCREEN_HEIGHT)
    assert ll.make_moon_surface().get_height() == ll.MOON_HEIGHT


# ---------------------------------------------------------------------------
# Game states (headless)
# ---------------------------------------------------------------------------

def test_game_starts_in_ready_state(game):
    assert game.state == "ready"


def test_ready_state_holds_lander(game):
    for _ in range(30):
        game.step(keys=[], dt=ll.DEFAULT_DT)
    assert game.lander.rect.top == 20
    assert game.state == "ready"


def test_launch_starts_playing(game):
    game.handle_input([pygame.K_SPACE], ll.DEFAULT_DT)
    assert game.state == "playing"


def test_pressed_keys_maps_scancodes_to_constants():
    """Regression test: get_pressed() is scancode-indexed, not K_* indexed.

    SDL scancode 44 is the space bar and 80 is the left arrow; those raw
    indices must be translated to K_SPACE / K_LEFT by pressed_keys().
    """
    seq = bytearray(512)
    seq[44] = 1  # space
    seq[80] = 1  # left arrow
    pressed = pygame.key.ScancodeWrapper(bytes(seq))
    keys = ll.pressed_keys(pressed)
    assert pygame.K_SPACE in keys
    assert pygame.K_LEFT in keys
    assert pygame.K_r not in keys
    assert pygame.K_UP not in keys
    assert pygame.K_RIGHT not in keys


def test_game_steps_and_draws_while_playing(game):
    game.handle_input([pygame.K_SPACE], ll.DEFAULT_DT)
    for _ in range(60):
        game.step(keys=[], dt=ll.DEFAULT_DT)
        game.draw()
    assert game.lander.rect.top > 20  # gravity has moved the craft


def test_handle_input_boost_while_playing(game):
    game.handle_input([pygame.K_SPACE], ll.DEFAULT_DT)  # launch
    fuel = game.lander.fuel
    speed = game.lander.velocity.magnitude
    game.step(keys=[pygame.K_SPACE], dt=ll.DEFAULT_DT)  # thrust for one frame
    assert game.lander.fuel < fuel
    assert game.lander.velocity.magnitude > speed
    assert game.lander.boosting is True


def test_boosting_turns_off_when_key_released(game):
    game.handle_input([pygame.K_SPACE], ll.DEFAULT_DT)  # launch
    game.step(keys=[pygame.K_SPACE], dt=ll.DEFAULT_DT)  # thrust for one frame
    assert game.lander.boosting is True
    game.step(keys=[], dt=ll.DEFAULT_DT)                # release the key
    assert game.lander.boosting is False


def test_handle_input_restart(game):
    game.lander.fuel = 0
    game.handle_input([pygame.K_r], ll.DEFAULT_DT)
    assert game.lander.fuel == ll.FUEL_MASS
    assert game.state == "ready"


def test_quit_event_stops_game(game):
    game.step(events=[pygame.event.Event(pygame.QUIT)])
    assert not game.running


def test_auto_reset_after_landing(game):
    game.handle_input([pygame.K_SPACE], ll.DEFAULT_DT)  # launch
    game.lander.rect.bottom = game.moon.rect.top + 5
    game.lander.velocity = V(0, -40)
    game.lander.check_landed(game.moon)
    assert game.lander.landed
    steps = int(ll.RESET_DELAY / ll.DEFAULT_DT) + 2
    for _ in range(steps):
        game.step(keys=[], dt=ll.DEFAULT_DT)
    assert game.state == "ready"
    assert game.lander.rect.top == 20


def test_perfect_landing_detected(game):
    game.handle_input([pygame.K_SPACE], ll.DEFAULT_DT)  # launch
    game.lander.rect.centerx = game.moon.pad_rect.centerx
    game.lander.rect.bottom = game.moon.rect.top + 5
    game.lander.velocity = V(0, -40)
    game.step(keys=[], dt=ll.DEFAULT_DT)
    assert game.state == "result"
    assert game._perfect is True


def test_full_fall_eventually_lands(game):
    game.handle_input([pygame.K_SPACE], ll.DEFAULT_DT)  # launch
    landed = False
    for _ in range(1200):
        game.step(keys=[], dt=ll.DEFAULT_DT)
        if game.lander.landed:
            landed = True
            break
    assert landed
    assert game.lander.rect.bottom <= game.moon.rect.top


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------

def test_load_image_missing_raises():
    with pytest.raises(FileNotFoundError):
        ll.load_image("does_not_exist.jpg")


def test_load_image_returns_surface_and_rect():
    image, rect = ll.load_image("lander.jpg", -1)
    assert image.get_size() == rect.size
