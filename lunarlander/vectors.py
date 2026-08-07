"""A minimal 2D vector type used by the physics simulation."""

import math
from typing import Optional


class V:
    """A minimal 2D vector.

    Supports initialisation from Cartesian (``x``, ``y``) or polar
    (``angle``, ``magnitude``) form.  Angles are measured in degrees,
    clockwise from "up", matching the screen-space movement rules of the
    lander: angle 0 means straight up and 90 means to the right.
    """

    __slots__ = ("x", "y")

    def __init__(
        self,
        x: float = 0.0,
        y: float = 0.0,
        angle: Optional[float] = None,
        magnitude: Optional[float] = None,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        if angle is not None and magnitude is not None:
            rad = math.radians(angle)
            self.x = magnitude * math.sin(rad)
            self.y = magnitude * math.cos(rad)

    @property
    def magnitude(self) -> float:
        """Length of the vector."""
        return math.hypot(self.x, self.y)

    @property
    def angle(self) -> float:
        """Direction in degrees clockwise from up, normalised to [0, 360)."""
        return math.degrees(math.atan2(self.x, self.y)) % 360.0

    def __add__(self, other: "V") -> "V":
        return V(self.x + other.x, self.y + other.y)

    def __iadd__(self, other: "V") -> "V":
        self.x += other.x
        self.y += other.y
        return self

    def rotate(self, angle: float) -> None:
        """Rotate the vector clockwise by ``angle`` degrees, in place."""
        rad = math.radians(angle)
        c, s = math.cos(rad), math.sin(rad)
        x, y = self.x, self.y
        self.x = x * c - y * s
        self.y = x * s + y * c

    def __eq__(self, other: "V") -> bool:
        return math.isclose(self.x, other.x) and math.isclose(self.y, other.y)

    def __repr__(self) -> str:
        return "V(x={:.2f}, y={:.2f})".format(self.x, self.y)
