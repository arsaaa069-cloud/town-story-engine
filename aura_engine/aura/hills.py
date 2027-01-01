"""Height of the ground on the battlefield (war.py). Without Blender, so the film file can use it too."""
import math


def hill(x, y):
    s = lambda a, b, v: (lambda u: u * u * (3 - 2 * u))(max(0, min(1, (v - a) / (b - a)))); q = s(62, 350, -y)
    return 47 * q + 20 * s(95, 270, abs(x)) * s(20, 160, -y) + q * 2.2 * math.sin(x * .031 + 1) * math.cos(y * .027)
