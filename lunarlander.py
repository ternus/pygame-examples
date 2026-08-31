#!/usr/bin/env python3
"""PyGame Lunar Lander.

A small arcade-style lunar landing simulation written with PyGame.  All
terrain (starfield, cratered moon surface, landing pad, boulders) is
drawn procedurally, so the game has no external asset dependencies beyond
the bundled lander sprites.

Controls
--------
* ``SPACE`` / ``UP`` -- thrust (also launches the craft from the ready screen)
* ``LEFT`` / ``RIGHT`` -- rotate
* ``R`` -- restart

Objective
---------
Pilot the lander down to a gentle touchdown on the lunar surface.  A
touchdown is successful when the craft is upright and slow enough
(velocity below ``LANDING_VELOCITY_LIMIT``).  Touching down in any other
way, or hitting one of the boulders on the surface, destroys the craft.
Landing inside the marked pad is a *perfect* landing.

Physics
-------
Real-world physics in SI units, integrated with a delta-time step so the
simulation behaves identically at any frame rate:

* gravity is the Moon's surface gravity (``1.62 m/s^2``),
* the lander has a dry mass plus a fuel mass that burns at a fixed rate,
* the engine produces a constant thrust in newtons along the craft's
  facing direction; acceleration is ``(thrust - weight) / mass`` and so
  grows as fuel is consumed (real rocket behaviour),
* positions are converted from metres to pixels with ``PIXELS_PER_METER``.

The game rules live in classes that can be unit-tested without a display
window (see ``tests/``); only ``main()`` needs a real window.
"""

import math
import os
import random

import pygame
from pygame.locals import (
    K_LEFT,
    K_RIGHT,
    K_SPACE,
    K_UP,
    K_r,
    QUIT,
    RLEACCEL,
)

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


# ---------------------------------------------------------------------------
# Tunable game parameters
# ---------------------------------------------------------------------------

FPS = 80
SCREEN_WIDTH, SCREEN_HEIGHT = 800, 600

# Real-world physics, SI units.  The Moon's surface gravity is used and the
# lander's mass falls as fuel is burnt, so thrust-to-weight ratio (and
# therefore acceleration) rises over time, exactly like a real rocket.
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

# Terrain.
MOON_HEIGHT = 90             # visible height of the lunar surface strip
PAD_WIDTH = 150              # width of the landing pad
BOULDER_MIN, BOULDER_MAX = 22, 64


# ---------------------------------------------------------------------------
# Asset loading
# ---------------------------------------------------------------------------

def _asset_path(name):
    """Return the absolute path of an image inside the bundled assets dir."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "lunarlander", name)


def load_image(name, colorkey=None):
    """Load an image, optionally applying a transparent colorkey.

    Returns a ``(surface, rect)`` tuple.  The image is converted to the
    display format so blitting is fast.  Raises ``FileNotFoundError`` if
    the asset cannot be found.
    """
    fullname = _asset_path(name)
    try:
        image = pygame.image.load(fullname)
    except pygame.error as exc:
        raise FileNotFoundError("Cannot load image: {}".format(fullname)) from exc
    image = image.convert()
    if colorkey is not None:
        if colorkey == -1:
            colorkey = image.get_at((0, 0))
        image.set_colorkey(colorkey, RLEACCEL)
    return image, image.get_rect()


# ---------------------------------------------------------------------------
# 2D vector helper
# ---------------------------------------------------------------------------

class V:
    """A minimal 2D vector.

    Supports initialisation from Cartesian (``x``, ``y``) or polar
    (``angle``, ``magnitude``) form.  Angles are measured in degrees,
    clockwise from "up", matching the screen-space movement rules of the
    lander: angle 0 means straight up and 90 means to the right.
    """

    __slots__ = ("x", "y")

    def __init__(self, x=0.0, y=0.0, angle=None, magnitude=None):
        self.x = float(x)
        self.y = float(y)
        if angle is not None and magnitude is not None:
            rad = math.radians(angle)
            self.x = magnitude * math.sin(rad)
            self.y = magnitude * math.cos(rad)

    @property
    def magnitude(self):
        """Length of the vector."""
        return math.hypot(self.x, self.y)

    @property
    def angle(self):
        """Direction in degrees clockwise from up, normalised to [0, 360)."""
        return math.degrees(math.atan2(self.x, self.y)) % 360.0

    def __add__(self, other):
        return V(self.x + other.x, self.y + other.y)

    def __iadd__(self, other):
        self.x += other.x
        self.y += other.y
        return self

    def rotate(self, angle):
        """Rotate the vector clockwise by ``angle`` degrees, in place."""
        rad = math.radians(angle)
        c, s = math.cos(rad), math.sin(rad)
        x, y = self.x, self.y
        self.x = x * c - y * s
        self.y = x * s + y * c

    def __eq__(self, other):
        return self.x == other.x and self.y == other.y

    def __repr__(self):
        return "V(x={:.2f}, y={:.2f})".format(self.x, self.y)


# ---------------------------------------------------------------------------
# Procedural terrain
# ---------------------------------------------------------------------------

def make_sky():
    """Generate the static starfield + planet background once."""
    sky = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    rng = random.Random()
    horizon = SCREEN_HEIGHT - MOON_HEIGHT

    top = (6, 8, 26)
    bottom = (24, 30, 60)
    for y in range(SCREEN_HEIGHT):
        t = y / SCREEN_HEIGHT
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        pygame.draw.line(sky, color, (0, y), (SCREEN_WIDTH, y))

    # Soft glow above the horizon.
    for y in range(max(0, horizon - 45), horizon):
        t = (y - (horizon - 45)) / 45.0
        glow = int(36 + 44 * t)
        pygame.draw.line(sky, (glow, glow, glow), (0, y), (SCREEN_WIDTH, y))

    # Stars.
    for _ in range(180):
        x = rng.randrange(0, SCREEN_WIDTH)
        y = rng.randrange(0, horizon)
        if rng.random() < 0.7:
            sky.set_at((x, y), rng.choice([(255, 255, 255), (200, 210, 255), (255, 230, 200)]))
        else:
            pygame.draw.circle(sky, rng.choice([(255, 255, 255), (180, 200, 255)]), (x, y), 1)

    # A distant planet, top-right.
    planet = pygame.Surface((130, 130), pygame.SRCALPHA)
    pygame.draw.circle(planet, (60, 110, 180), (65, 65), 62)
    for px, py, pr in [(48, 48, 24), (80, 58, 20), (55, 84, 28)]:
        pygame.draw.circle(planet, (80, 150, 205), (px, py), pr)
    pygame.draw.circle(planet, (200, 230, 255), (40, 36), 58, 2)
    sky.blit(planet, (SCREEN_WIDTH - 150, 20))
    return sky


def make_moon_surface():
    """Generate a cratered lunar surface strip with a landing pad."""
    w = SCREEN_WIDTH + 20
    h = MOON_HEIGHT
    rng = random.Random()
    moon = pygame.Surface((w, h))

    # Vertical gradient: darker at the horizon, lighter towards the bottom.
    top = (148, 148, 156)
    bottom = (205, 205, 212)
    for y in range(h):
        t = y / h
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        moon.fill(color, (0, y, w, 1))

    # Speckle noise for texture.
    for _ in range(1200):
        x = rng.randrange(0, w)
        y = rng.randrange(0, h)
        d = rng.choice((110, 125, 140, 160, 185, 210))
        moon.set_at((x, y), (d, d, d))

    # Craters: dark bowl, mid-grey floor and a lit rim on the sun side.
    for _ in range(rng.randint(5, 9)):
        cx = rng.randrange(25, w - 25)
        cy = rng.randrange(16, h - 6)
        r = rng.randrange(6, 20)
        pygame.draw.circle(moon, (108, 108, 116), (cx, cy), r)
        pygame.draw.circle(moon, (138, 138, 146), (cx, cy), r - 2)
        pygame.draw.circle(moon, (228, 228, 235), (cx - 2, cy - 2), max(1, r - 4), 1)

    _draw_pad(moon, w, h)
    return moon


def _draw_pad(moon, w, h):
    """Paint a clearly marked landing pad on the surface strip."""
    pad_w = PAD_WIDTH
    x0 = SCREEN_WIDTH // 2 - pad_w // 2
    pad = pygame.Surface((pad_w, h), pygame.SRCALPHA)
    pad.fill((215, 210, 185, 130))

    # Target concentric to the landing surface.
    cx, cy = pad_w // 2, 16
    for radius in (6, 12, 18):
        pygame.draw.circle(pad, (90, 85, 70, 200), (cx, cy), radius, 2)
    pygame.draw.circle(pad, (90, 85, 70, 200), (cx, cy), 2)

    # Dashed edge markers down each side of the pad.
    for yy in range(4, h, 8):
        pygame.draw.line(pad, (120, 115, 95, 200), (2, yy), (6, yy))
        pygame.draw.line(pad, (120, 115, 95, 200), (pad_w - 6, yy), (pad_w - 2, yy))

    moon.blit(pad, (x0, 0))


def make_boulder_image(size, rng):
    """Generate an irregular, shaded rocky boulder as an RGBA surface."""
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    points = []
    for i in range(9):
        a = 2 * math.pi * i / 9
        r = size * 0.5 * rng.uniform(0.70, 1.05)
        points.append((c + r * math.cos(a), c + r * math.sin(a)))

    pygame.draw.polygon(surf, (140, 137, 132), points)
    pygame.draw.polygon(surf, (96, 93, 88), points, 2)
    highlight = [(x - 1, y - 1) for (x, y) in points]
    pygame.draw.polygon(surf, (180, 177, 172), highlight, 1)
    for _ in range(12):
        x = c + rng.randrange(-size // 3, size // 3)
        y = c + rng.randrange(-size // 3, size // 3)
        surf.set_at((x, y), (95, 95, 95))
    return surf


def random_boulder_x(rng=random):
    """Return a surface x-position outside the landing pad."""
    while True:
        x = rng.randint(0, SCREEN_WIDTH)
        if abs(x - SCREEN_WIDTH // 2) > PAD_WIDTH // 2 + 45:
            return x


# ---------------------------------------------------------------------------
# Game objects
# ---------------------------------------------------------------------------

class Lander(pygame.sprite.DirtySprite):
    """The player-controlled lunar lander.

    Handles its own physics (gravity, continuous thrust), rotation, fuel,
    landing detection and the engine flame.  Rotated frames are cached so
    the expensive ``pygame.transform.rotate`` call only runs when the
    orientation actually changes.
    """

    def __init__(self, image=None, flame_image=None):
        super().__init__()
        if image is None:
            image, _ = load_image("lander.jpg", -1)
        if flame_image is None:
            flame_image, _ = load_image("lander_flame.jpg", -1)

        self.original = image
        self.original_flame = flame_image
        self.image = image
        self.rect = image.get_rect(topleft=(SCREEN_WIDTH // 2, 20))

        self.orientation = 0.0
        self.velocity = V()       # metres/second
        self.landed = False
        self.intact = True
        self.fuel = FUEL_MASS     # kilograms of propellant
        self.boosting = False

        # Position is tracked in float so sub-pixel motion accumulates;
        # PyGame rects are integer-only and would swallow small steps.
        self._px, self._py = float(self.rect.centerx), float(self.rect.centery)
        self._prev_rect = self.rect.copy()
        self._rotation_cache = {}

    # -- helpers ------------------------------------------------------------

    def _sync_center(self):
        """Re-read the float position from the (integer) rect after a direct move."""
        self._px, self._py = float(self.rect.centerx), float(self.rect.centery)

    def _rotated(self, img, angle):
        """Return ``img`` rotated by ``angle`` degrees, caching the result."""
        key = (id(img), int(round(angle)))
        rotated = self._rotation_cache.get(key)
        if rotated is None:
            rotated = pygame.transform.rotate(img, angle)
            self._rotation_cache[key] = rotated
        return rotated

    def update_image(self):
        """Refresh the sprite image from the current orientation/engine state."""
        img = self.original_flame if self.boosting else self.original
        rotated = self._rotated(img, -1 * self.orientation)
        self.image = rotated
        self.rect = rotated.get_rect(center=(round(self._px), round(self._py)))

    # -- player actions -----------------------------------------------------

    def set_boosting(self, active):
        """Turn the engine on/off; it only fires while fuel remains."""
        self.boosting = active and self.fuel > 0

    def rotate(self, angle):
        """Rotate the craft by ``angle`` degrees, keeping orientation in [0, 360)."""
        self.orientation = (self.orientation + angle) % 360.0

    @property
    def mass(self):
        """Current lander mass: dry mass plus remaining fuel, in kg."""
        return DRY_MASS + self.fuel

    def physics_update(self, dt):
        """Integrate one physics step of ``dt`` seconds.

        While the engine is on it burns ``FUEL_BURN_RATE`` kg/s of fuel and
        produces ``ENGINE_THRUST`` newtons along the craft's facing
        direction.  Acceleration is ``(thrust - weight) / mass``, so it
        grows as the tank empties.  Coasting falls at the Moon's gravity.
        """
        if self.landed:
            return
        if self.boosting:
            burn = min(FUEL_BURN_RATE * dt, self.fuel)
            self.fuel -= burn
            if self.fuel <= 0:
                self.boosting = False
                self.velocity += V(magnitude=GRAVITY * dt, angle=180)
                return
            accel = ENGINE_THRUST / self.mass - GRAVITY
            self.velocity += V(magnitude=accel * dt, angle=self.orientation)
        else:
            self.velocity += V(magnitude=GRAVITY * dt, angle=180)

    def ok_to_land(self):
        """True when the craft is nearly upright and moving slowly enough."""
        orientation = self.orientation % 360.0
        upright = (
            orientation < LANDING_ORIENTATION_TOLERANCE
            or orientation > 360.0 - LANDING_ORIENTATION_TOLERANCE
        )
        return upright and self.velocity.magnitude < LANDING_VELOCITY_LIMIT

    def check_landed(self, surface):
        """Resolve a touchdown against ``surface`` (a ``Moon`` or ``Boulder``).

        Prevents tunnelling: if the craft crossed the surface's top edge
        since the previous frame, it is snapped back on top instead of
        sinking through it.
        """
        if self.landed:
            return
        if hasattr(surface, "radius"):
            collision = pygame.sprite.collide_circle(self, surface)
        else:
            collision = pygame.sprite.collide_rect(self, surface)
        if not collision:
            return
        if surface.landing_ok and self._prev_rect.bottom <= surface.rect.top <= self.rect.bottom:
            self.rect.bottom = surface.rect.top
        self.landed = True
        self.intact = self.ok_to_land() and surface.landing_ok
        self.velocity = V()
        self._sync_center()

    # -- per-frame update ---------------------------------------------------

    def update(self, dt):
        """Advance the craft by ``dt`` seconds: physics, animation, movement."""
        if self.landed and self.boosting:
            self.landed = False
            self._py -= 5
        self.physics_update(dt)
        self._prev_rect = self.rect.copy()
        self._px += self.velocity.x * dt * PIXELS_PER_METER
        self._py -= self.velocity.y * dt * PIXELS_PER_METER
        self.update_image()
        self.dirty = True

    # -- misc ---------------------------------------------------------------

    def explode(self, surface):
        """Draw a cartoon explosion onto ``surface`` at the craft's position."""
        cx, cy = self.rect.center
        for _ in range(random.randint(20, 40)):
            pygame.draw.line(
                surface,
                (random.randint(190, 255), random.randint(0, 100), random.randint(0, 100)),
                (cx, cy),
                (random.randint(0, SCREEN_WIDTH), random.randint(0, SCREEN_HEIGHT)),
                random.randint(1, 3),
            )

    def stats(self):
        """Return a one-line summary of the craft's current state."""
        if not self.intact:
            status = "Crashed"
        elif self.landed:
            status = "Landed"
        elif self.ok_to_land():
            status = "OK to Land"
        else:
            status = "Not OK"
        return (
            "Vel: %.2f m/s  Orient: %d deg  Fuel: %d kg  Mass: %d kg  Status: %s"
            % (
                self.velocity.magnitude,
                int(self.orientation),
                int(round(self.fuel)),
                int(round(self.mass)),
                status,
            )
        )


class Moon(pygame.sprite.DirtySprite):
    """A cratered lunar surface running along the bottom of the screen.

    The whole flat top edge is safe to land on; the marked pad in the
    middle is where a *perfect* landing happens.
    """

    def __init__(self):
        super().__init__()
        self.width = SCREEN_WIDTH + 20
        self.height = MOON_HEIGHT
        self.rect = pygame.Rect(-10, SCREEN_HEIGHT - MOON_HEIGHT, self.width, self.height)
        self.image = make_moon_surface()
        self.pad_rect = pygame.Rect(
            SCREEN_WIDTH // 2 - PAD_WIDTH // 2,
            SCREEN_HEIGHT - MOON_HEIGHT,
            PAD_WIDTH,
            MOON_HEIGHT,
        )
        self.landing_ok = True


class Boulder(pygame.sprite.DirtySprite):
    """An irregular rock scattered on the lunar surface.

    Touching a boulder always destroys the craft (``landing_ok`` is
    ``False``).  The surface uses per-pixel alpha and is procedurally
    shaded so it reads as a real rock rather than a flat circle.
    """

    def __init__(self, rng=None, x_pos=None):
        super().__init__()
        rng = rng if rng is not None else random
        self.diameter = rng.randint(BOULDER_MIN, BOULDER_MAX)
        self.radius = self.diameter // 2
        self.x_pos = x_pos if x_pos is not None else rng.randint(0, SCREEN_WIDTH)
        self.image = make_boulder_image(self.diameter, rng)
        self.rect = self.image.get_rect(midbottom=(self.x_pos, SCREEN_HEIGHT - MOON_HEIGHT))
        self.landing_ok = False


# ---------------------------------------------------------------------------
# World initialisation / game loop
# ---------------------------------------------------------------------------

def initialize():
    """Create a fresh lander, moon, boulders and the sprite group for them.

    Boulders are kept clear of the landing pad so a perfect landing stays
    possible.  The moon is added first so it renders behind the lander.
    """
    lander = Lander()
    moon = Moon()
    boulders = [Boulder(x_pos=random_boulder_x()) for _ in range(random.randint(2, 4))]
    sprites = pygame.sprite.RenderPlain([moon] + boulders + [lander])
    return lander, moon, boulders, sprites


class LunarLander:
    """Top-level game object: owns the screen, the sprites and the loop.

    Runs a small state machine:

    * ``"ready"`` -- the craft floats at the top; press SPACE to launch.
    * ``"playing"`` -- physics and input are live.
    * ``"result"`` -- the touchdown has been resolved; shown for
      ``RESET_DELAY`` seconds, then the world is rebuilt in ``"ready"``.

    ``step`` advances the simulation by a single frame and is kept separate
    from rendering so the game can be driven headlessly in tests.
    """

    def __init__(self, surface=None, fps=FPS):
        self.fps = fps
        self.width, self.height = SCREEN_WIDTH, SCREEN_HEIGHT
        if surface is None:
            surface = pygame.display.set_mode((self.width, self.height))
        self.screen = surface
        self.clock = pygame.time.Clock()
        self.font_small = pygame.font.Font(None, 14)
        self.font_large = pygame.font.Font(None, 36)
        self._sky = make_sky()
        self.running = True
        self.state = "ready"
        self.reset_timer = 0.0
        self._explosion = None
        self._perfect = False
        self.reset()

    def reset(self):
        """Restart the world and return to the ready screen."""
        self.lander, self.moon, self.boulders, self.sprites = initialize()
        self.state = "ready"
        self.reset_timer = 0.0
        self._explosion = None
        self._perfect = False

    def handle_input(self, keys, dt):
        """Translate a list of pressed key constants into game actions."""
        if K_r in keys:
            self.reset()
        if self.state == "ready":
            if K_SPACE in keys or K_UP in keys:
                self.state = "playing"
            return
        if self.state == "result":
            return
        thrusting = K_SPACE in keys or K_UP in keys
        self.lander.set_boosting(thrusting)
        if K_LEFT in keys:
            self.lander.rotate(-ROTATION_SPEED * dt)
        if K_RIGHT in keys:
            self.lander.rotate(ROTATION_SPEED * dt)

    def step(self, keys=None, events=None, dt=DEFAULT_DT):
        """Advance the simulation by ``dt`` seconds.

        ``keys`` is an iterable of pressed key constants (e.g. built from
        ``pygame.key.get_pressed()``); ``events`` is a list of pygame events.
        """
        dt = min(dt, MAX_DT)
        if events:
            for event in events:
                if event.type == QUIT:
                    self.running = False
        if not self.running:
            return
        if keys is not None:
            self.handle_input(keys, dt)

        if self.state == "playing":
            self.lander.check_landed(self.moon)
            for boulder in self.boulders:
                self.lander.check_landed(boulder)
            self.sprites.update(dt)
            if self.lander.landed:
                self.state = "result"
                self._perfect = self.moon.pad_rect.collidepoint(
                    self.lander.rect.centerx, self.lander.rect.bottom
                )
        elif self.state == "result":
            self.reset_timer += dt
            if self.reset_timer >= RESET_DELAY:
                self.reset()

    # -- rendering ----------------------------------------------------------

    def draw(self):
        """Render one frame to the screen."""
        self.screen.blit(self._sky, (0, 0))
        self._draw_stats()
        self._draw_hud()
        self.sprites.draw(self.screen)

        if self.state == "ready":
            self.render_center_text("Press SPACE to launch", (200, 210, 255))
            self.render_below("SPACE/UP: thrust    LEFT/RIGHT: rotate    R: restart", (160, 170, 210))
        elif self.state == "result":
            if not self.lander.intact:
                if self._explosion is None:
                    self._explosion = pygame.Surface((self.width, self.height))
                    self.lander.explode(self._explosion)
                self.screen.blit(self._explosion, (0, 0))
                self.render_center_text("Kaboom! Your craft is destroyed.", (255, 120, 120))
            else:
                message = "Perfect landing!" if self._perfect else "You landed safely!"
                self.render_center_text(message, (150, 255, 150))

    def _draw_stats(self):
        """Draw the detailed status line across the top of the screen."""
        text = self.font_small.render(self.lander.stats(), 1, (220, 225, 240))
        textpos = text.get_rect(centerx=self.width // 2)
        self.screen.blit(text, textpos)

    def _draw_hud(self):
        """Draw the fuel bar (top-left) and altitude/speed (top-right)."""
        margin = 12
        bar_w, bar_h = 140, 10
        ratio = max(0.0, min(1.0, self.lander.fuel / FUEL_MASS))
        pygame.draw.rect(self.screen, (20, 22, 40), (margin, margin, bar_w, bar_h + 18))
        pygame.draw.rect(self.screen, (90, 95, 110), (margin + 2, margin + 2, bar_w - 4, bar_h))
        color = (120, 255, 150) if ratio > 0.25 else (255, 140, 80)
        pygame.draw.rect(self.screen, color, (margin + 2, margin + 2, int((bar_w - 4) * ratio), bar_h))
        label = self.font_small.render("FUEL kg", 1, (200, 210, 230))
        self.screen.blit(label, (margin + 2, margin + bar_h + 6))

        altitude_m = max(0, self.moon.rect.top - self.lander.rect.bottom) / PIXELS_PER_METER
        hud = self.font_small.render(
            "ALT %.0f m   SPD %.2f m/s" % (altitude_m, self.lander.velocity.magnitude),
            1,
            (200, 210, 230),
        )
        self.screen.blit(hud, (self.width - hud.get_width() - margin, margin))

    def render_center_text(self, txt, color):
        """Blit ``txt`` centred on the screen."""
        text = self.font_large.render(txt, 1, color)
        textpos = text.get_rect(center=(self.width // 2, self.height // 2))
        self.screen.blit(text, textpos)

    def render_below(self, txt, color):
        """Blit small ``txt`` just below the screen centre."""
        text = self.font_small.render(txt, 1, color)
        textpos = text.get_rect(center=(self.width // 2, self.height // 2 + 40))
        self.screen.blit(text, textpos)

    def run(self):
        """Run the main game loop until the window is closed."""
        while self.running:
            dt = self.clock.tick(self.fps) / 1000.0
            events = pygame.event.get()
            pressed = pygame.key.get_pressed()
            keys = pressed_keys(pressed)
            self.step(keys=keys, events=events, dt=dt)
            if not self.running:
                break
            self.draw()
            pygame.display.flip()


def main():
    """Entry point: initialise PyGame, open a window and play."""
    pygame.init()
    try:
        screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("PyGame Lunar Lander")
        LunarLander(surface=screen).run()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
