"""Asset loading helpers."""

import os
from typing import Optional, Tuple

import pygame
from pygame.locals import RLEACCEL


def _asset_path(name: str) -> str:
    """Return the absolute path of an image inside the bundled assets dir."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)


def load_image(name: str, colorkey: Optional[int] = None) -> Tuple[pygame.Surface, pygame.Rect]:
    """Load an image, optionally applying a transparent colorkey.

    Returns a ``(surface, rect)`` tuple.  Images with per-pixel alpha are
    converted with ``convert_alpha``; everything else is converted to the
    display format (fast blitting) and, when a colorkey is given, made
    transparent with it.  Raises ``FileNotFoundError`` if the asset cannot
    be found.
    """
    fullname = _asset_path(name)
    try:
        image = pygame.image.load(fullname)
    except pygame.error as exc:
        raise FileNotFoundError("Cannot load image: {}".format(fullname)) from exc
    if image.get_flags() & pygame.SRCALPHA:
        image = image.convert_alpha()
    else:
        image = image.convert()
    if colorkey is not None:
        if colorkey == -1:
            colorkey = image.get_at((0, 0))
        image.set_colorkey(colorkey, RLEACCEL)
    return image, image.get_rect()
