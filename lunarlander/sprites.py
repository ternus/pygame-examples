"""The player-controlled lander sprite."""

import random
from typing import Optional

import pygame

from .assets import load_image
from .constants import (
    DRY_MASS,
    EXHAUST_VELOCITY,
    FUEL_BURN_RATE,
    FUEL_MASS,
    GRAVITY,
    LANDING_ORIENTATION_TOLERANCE,
    LANDING_VELOCITY_LIMIT,
    PIXELS_PER_METER,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from .vectors import V


class Lander(pygame.sprite.DirtySprite):
    """The player-controlled lunar lander.

    Handles its own physics (gravity, continuous thrust), rotation, fuel,
    landing detection and the engine flame.  Rotated frames are cached so
    the expensive ``pygame.transform.rotate`` call only runs when the
    orientation actually changes.
    """

    def __init__(
        self,
        image: Optional[pygame.Surface] = None,
        flame_image: Optional[pygame.Surface] = None,
    ) -> None:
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

    def _sync_center(self) -> None:
        """Re-read the float position from the (integer) rect after a direct move."""
        self._px, self._py = float(self.rect.centerx), float(self.rect.centery)

    def _rotated(self, img: pygame.Surface, angle: float) -> pygame.Surface:
        """Return ``img`` rotated by ``angle`` degrees, caching the result."""
        key = (id(img), int(round(angle)))
        rotated = self._rotation_cache.get(key)
        if rotated is None:
            rotated = pygame.transform.rotate(img, angle)
            self._rotation_cache[key] = rotated
        return rotated

    def update_image(self) -> None:
        """Refresh the sprite image from the current orientation/engine state."""
        img = self.original_flame if self.boosting else self.original
        rotated = self._rotated(img, -1 * self.orientation)
        self.image = rotated
        self.rect = rotated.get_rect(center=(round(self._px), round(self._py)))

    def set_boosting(self, active: bool) -> None:
        """Turn the engine on/off; it only fires while fuel remains."""
        self.boosting = active and self.fuel > 0

    def rotate(self, angle: float) -> None:
        """Rotate the craft by ``angle`` degrees, keeping orientation in [0, 360)."""
        self.orientation = (self.orientation + angle) % 360.0

    @property
    def mass(self) -> float:
        """Current lander mass: dry mass plus remaining fuel, in kg."""
        return DRY_MASS + self.fuel

    def physics_update(self, dt: float) -> None:
        """Integrate one physics step of ``dt`` seconds.

        While the engine is on it burns up to ``FUEL_BURN_RATE`` kg/s of fuel.
        If the tank empties mid-step, the fuel that *was* burnt still delivers
        its full impulse for the step: thrust is ``burned / dt * exhaust
        velocity``, so partial steps get partial (not zero) thrust.
        Coasting falls at the Moon's gravity.
        """
        if self.landed:
            return
        if self.boosting:
            burn = min(FUEL_BURN_RATE * dt, self.fuel)
            thrust = burn / dt * EXHAUST_VELOCITY
            self.fuel -= burn
            accel = thrust / self.mass - GRAVITY
            self.velocity += V(magnitude=accel * dt, angle=self.orientation)
            if self.fuel <= 0:
                self.boosting = False
        else:
            self.velocity += V(magnitude=GRAVITY * dt, angle=180)

    def ok_to_land(self) -> bool:
        """True when the craft is nearly upright and moving slowly enough."""
        orientation = self.orientation % 360.0
        upright = (
            orientation < LANDING_ORIENTATION_TOLERANCE
            or orientation > 360.0 - LANDING_ORIENTATION_TOLERANCE
        )
        return upright and self.velocity.magnitude < LANDING_VELOCITY_LIMIT

    def check_landed(self, surface) -> None:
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

    def update(self, dt: float) -> None:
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

    def explode(self, surface) -> None:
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

    def stats(self) -> str:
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
