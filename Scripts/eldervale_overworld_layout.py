"""Eldervale's miniature geography in metres along Unreal's world axes."""

from math import exp, hypot, sin


MIN_X, MAX_X = -101, 101
MIN_Y, MAX_Y = -71, 71
BRIDGE_Y = -10
BRIDGE_HALF_LENGTH = 11.5
BRIDGE_HALF_WIDTH = 3.0

LOCATIONS = (
    ("Elderboom", "Elderboom Village", (-60, 18), (-54, 16)),
    ("Whisperwood", "Whisperwood Forest", (-9, 4), (-16, 7)),
    ("Faymere", "Faymere River Village", (66, -28), (60, -24)),
)
DEFAULT_START = (-42, 15)


def river_x(y):
    return 31 + 7 * sin(y / 27) + 3 * sin(y / 11)


BRIDGE_X = river_x(BRIDGE_Y)

ROAD = (
    (-71, 20), (-60, 18), (-52, 16), (-42, 15), (-31, 17), (-20, 12), (-9, 4),
    (2, 1), (14, -7), (BRIDGE_X - 10, BRIDGE_Y), (BRIDGE_X + 11, BRIDGE_Y),
    (46, -13), (56, -21), (66, -28), (74, -31),
)


def smooth(low, high, value):
    t = min(1, max(0, (value - low) / (high - low)))
    return t * t * (3 - 2 * t)


def terrain_height(x, y):
    hills = ((-75, -44, 13, 28, 22), (-32, 51, 10, 23, 20), (4, 53, 17, 15, 17),
             (-14, -52, 15, 19, 19), (66, 42, 25, 27, 26), (98, -8, 15, 22, 29), (76, -63, 9, 20, 17))
    upland = 2.1 + 0.63 * sin(x / 13) * sin(y / 10)
    for cx, cy, height, width, depth in hills:
        upland += height * exp(-((x - cx) / width) ** 2 - ((y - cy) / depth) ** 2)

    near_bridge = abs(x - BRIDGE_X) < 15 and abs(y - BRIDGE_Y) < 7
    if near_bridge:
        strength = (1 - smooth(11, 15, abs(x - BRIDGE_X))) * (1 - smooth(4, 7, abs(y - BRIDGE_Y)))
        upland += (2.05 - upland) * strength

    bank = smooth(3.7, 8.9, abs(x - river_x(y)))
    return -1.6 + (upland + 1.6) * bank


def distance_to_road(x, y):
    nearest = float("inf")
    for (ax, ay), (bx, by) in zip(ROAD, ROAD[1:]):
        dx, dy = bx - ax, by - ay
        along = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)
        along = min(1, max(0, along))
        nearest = min(nearest, hypot(x - ax - dx * along, y - ay - dy * along))
    return nearest
