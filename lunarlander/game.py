"""The top-level game object and entry point."""

import random
from typing import Iterable, List, Optional, Tuple

import pygame
from pygame.locals import K_LEFT, K_RIGHT, K_SPACE, K_UP, QUIT, K_r

from .constants import (
    DEFAULT_DT,
    FPS,
    FUEL_MASS,
    MAX_DT,
    PIXELS_PER_METER,
    RESET_DELAY,
    ROTATION_SPEED,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    pressed_keys,
)
from .sprites import Lander
from .terrain import Boulder, Moon, make_sky, random_boulder_x


def initialize() -> Tuple[Lander, Moon, List[Boulder], pygame.sprite.Group]:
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

    def __init__(self, surface: Optional[pygame.Surface] = None, fps: int = FPS) -> None:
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

    def reset(self) -> None:
        """Restart the world and return to the ready screen."""
        self.lander, self.moon, self.boulders, self.sprites = initialize()
        self.state = "ready"
        self.reset_timer = 0.0
        self._explosion = None
        self._perfect = False

    def handle_input(self, keys: Iterable[int], dt: float) -> None:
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

    def step(
        self,
        keys: Optional[Iterable[int]] = None,
        events: Optional[list] = None,
        dt: float = DEFAULT_DT,
    ) -> None:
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

    def draw(self) -> None:
        """Render one frame to the screen."""
        self.screen.blit(self._sky, (0, 0))
        self._draw_stats()
        self._draw_hud()
        self.sprites.draw(self.screen)

        if self.state == "ready":
            self.render_center_text("Press SPACE to launch", (200, 210, 255))
            self.render_below(
                "SPACE/UP: thrust    LEFT/RIGHT: rotate    R: restart", (160, 170, 210)
            )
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

    def _draw_stats(self) -> None:
        """Draw the detailed status line across the top of the screen."""
        text = self.font_small.render(self.lander.stats(), 1, (220, 225, 240))
        textpos = text.get_rect(centerx=self.width // 2)
        self.screen.blit(text, textpos)

    def _draw_hud(self) -> None:
        """Draw the fuel bar (top-left) and altitude/speed (top-right)."""
        margin = 12
        bar_w, bar_h = 140, 10
        ratio = max(0.0, min(1.0, self.lander.fuel / FUEL_MASS))
        pygame.draw.rect(self.screen, (20, 22, 40), (margin, margin, bar_w, bar_h + 18))
        pygame.draw.rect(self.screen, (90, 95, 110), (margin + 2, margin + 2, bar_w - 4, bar_h))
        color = (120, 255, 150) if ratio > 0.25 else (255, 140, 80)
        width = int((bar_w - 4) * ratio)
        pygame.draw.rect(self.screen, color, (margin + 2, margin + 2, width, bar_h))
        label = self.font_small.render("FUEL kg", 1, (200, 210, 230))
        self.screen.blit(label, (margin + 2, margin + bar_h + 6))

        altitude_m = max(0, self.moon.rect.top - self.lander.rect.bottom) / PIXELS_PER_METER
        hud = self.font_small.render(
            "ALT %.0f m   SPD %.2f m/s" % (altitude_m, self.lander.velocity.magnitude),
            1,
            (200, 210, 230),
        )
        self.screen.blit(hud, (self.width - hud.get_width() - margin, margin))

    def render_center_text(self, txt: str, color) -> None:
        """Blit ``txt`` centred on the screen."""
        text = self.font_large.render(txt, 1, color)
        textpos = text.get_rect(center=(self.width // 2, self.height // 2))
        self.screen.blit(text, textpos)

    def render_below(self, txt: str, color) -> None:
        """Blit small ``txt`` just below the screen centre."""
        text = self.font_small.render(txt, 1, color)
        textpos = text.get_rect(center=(self.width // 2, self.height // 2 + 40))
        self.screen.blit(text, textpos)

    def run(self) -> None:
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


def main() -> None:
    """Entry point: initialise PyGame, open a window and play."""
    pygame.init()
    try:
        screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("PyGame Lunar Lander")
        LunarLander(surface=screen).run()
    finally:
        pygame.quit()
