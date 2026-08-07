"""PyGame Lunar Lander: a realistic lunar landing simulation.

Re-exports the public API so both ``import lunarlander`` and
``from lunarlander import Lander`` work directly from the package.
"""

from .assets import load_image
from .constants import (
    BOULDER_MAX,
    BOULDER_MIN,
    DEFAULT_DT,
    DRY_MASS,
    ENGINE_THRUST,
    EXHAUST_VELOCITY,
    FPS,
    FUEL_BURN_RATE,
    FUEL_MASS,
    GRAVITY,
    LANDING_ORIENTATION_TOLERANCE,
    LANDING_VELOCITY_LIMIT,
    MAX_DT,
    MOON_HEIGHT,
    PAD_WIDTH,
    PIXELS_PER_METER,
    POLLED_KEYS,
    RESET_DELAY,
    ROTATION_SPEED,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    pressed_keys,
)
from .game import LunarLander, initialize, main
from .sprites import Lander
from .terrain import (
    Boulder,
    Moon,
    make_boulder_image,
    make_moon_surface,
    make_sky,
    random_boulder_x,
)
from .vectors import V

__all__ = [
    "BOULDER_MAX",
    "BOULDER_MIN",
    "Boulder",
    "DEFAULT_DT",
    "DRY_MASS",
    "ENGINE_THRUST",
    "EXHAUST_VELOCITY",
    "FPS",
    "FUEL_BURN_RATE",
    "FUEL_MASS",
    "GRAVITY",
    "LANDING_ORIENTATION_TOLERANCE",
    "LANDING_VELOCITY_LIMIT",
    "Lander",
    "LunarLander",
    "MAX_DT",
    "MOON_HEIGHT",
    "Moon",
    "PAD_WIDTH",
    "PIXELS_PER_METER",
    "POLLED_KEYS",
    "RESET_DELAY",
    "ROTATION_SPEED",
    "SCREEN_HEIGHT",
    "SCREEN_WIDTH",
    "V",
    "initialize",
    "load_image",
    "main",
    "make_boulder_image",
    "make_moon_surface",
    "make_sky",
    "pressed_keys",
    "random_boulder_x",
]
