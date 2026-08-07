"""Tunable game parameters and the keys polled by the input loop."""

from pygame.locals import K_LEFT, K_RIGHT, K_SPACE, K_UP, K_r

# -- timing / window ---------------------------------------------------------

FPS = 80
SCREEN_WIDTH, SCREEN_HEIGHT = 800, 600

# -- physics (real-world SI units) -------------------------------------------

# The Moon's surface gravity is used and the lander's mass falls as fuel is
# burnt, so thrust-to-weight ratio (and therefore acceleration) rises over
# time, exactly like a real rocket.
GRAVITY = 1.62                    # Moon surface gravity, m/s^2
PIXELS_PER_METER = 8.0            # world-to-screen scale
DRY_MASS = 1500.0                 # kg, empty lander
FUEL_MASS = 450.0                 # kg, full tank
FUEL_BURN_RATE = 4.0              # kg/s propellant flow rate
EXHAUST_VELOCITY = 2500.0         # m/s effective exhaust velocity
ENGINE_THRUST = FUEL_BURN_RATE * EXHAUST_VELOCITY  # N (= 10 kN)
LANDING_VELOCITY_LIMIT = 3.0      # max touchdown speed, m/s

ROTATION_SPEED = 40.0             # degrees/s while a rotation key is held
LANDING_ORIENTATION_TOLERANCE = 10  # max deviation from upright, degrees
RESET_DELAY = 2.0                   # seconds the result screen is shown
MAX_DT = 0.05                       # clamp for slow frames, seconds

# Default integration step used when no real clock is available (tests).
DEFAULT_DT = 1.0 / FPS

# -- terrain ----------------------------------------------------------------

MOON_HEIGHT = 90             # visible height of the lunar surface strip
PAD_WIDTH = 150              # width of the landing pad
BOULDER_MIN, BOULDER_MAX = 22, 64

# -- input ------------------------------------------------------------------

# Keys whose state is polled each frame; indices into the sequence returned by
# pygame.key.get_pressed().
POLLED_KEYS = (K_r, K_SPACE, K_UP, K_LEFT, K_RIGHT)


def pressed_keys(pressed):
    """Map the sequence from ``pygame.key.get_pressed()`` to pressed key
    constants.

    ``get_pressed()`` returns a scancode-indexed sequence, so its raw indices
    cannot be compared with the ``K_*`` constants; the wrapper's ``__getitem__``
    performs that translation for us.
    """
    return [key for key in POLLED_KEYS if pressed[key]]
