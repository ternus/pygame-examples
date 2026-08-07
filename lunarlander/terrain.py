"""Procedurally drawn lunar surface and its obstacles."""

import math
import random
from typing import Optional

import pygame

from .constants import (
    BOULDER_MAX,
    BOULDER_MIN,
    MOON_HEIGHT,
    PAD_WIDTH,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)


def make_sky() -> pygame.Surface:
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


def make_moon_surface() -> pygame.Surface:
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


def _draw_pad(moon: pygame.Surface, w: int, h: int) -> None:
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


def make_boulder_image(size: int, rng) -> pygame.Surface:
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


def random_boulder_x(rng=random) -> int:
    """Return a surface x-position outside the landing pad."""
    while True:
        x = rng.randint(0, SCREEN_WIDTH)
        if abs(x - SCREEN_WIDTH // 2) > PAD_WIDTH // 2 + 45:
            return x


class Moon(pygame.sprite.DirtySprite):
    """A cratered lunar surface running along the bottom of the screen.

    The whole flat top edge is safe to land on; the marked pad in the
    middle is where a *perfect* landing happens.
    """

    def __init__(self) -> None:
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

    def __init__(self, rng=None, x_pos: Optional[int] = None) -> None:
        super().__init__()
        rng = rng if rng is not None else random
        self.diameter = rng.randint(BOULDER_MIN, BOULDER_MAX)
        self.radius = self.diameter // 2
        self.x_pos = x_pos if x_pos is not None else rng.randint(0, SCREEN_WIDTH)
        self.image = make_boulder_image(self.diameter, rng)
        self.rect = self.image.get_rect(midbottom=(self.x_pos, SCREEN_HEIGHT - MOON_HEIGHT))
        self.landing_ok = False
