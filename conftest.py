"""Pytest configuration.

Runs PyGame in headless "dummy" mode so the test-suite can execute without
opening a window or using an audio device.  The environment variables are
set before ``pygame`` is imported.
"""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest


@pytest.fixture(scope="session", autouse=True)
def pygame_runtime():
    """Initialise PyGame once per test session and tear it down at the end."""
    pygame.init()
    pygame.display.set_mode((800, 600))
    yield
    pygame.quit()
