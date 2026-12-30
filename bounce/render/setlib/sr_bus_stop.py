"""Setlib entry for `sr_bus_stop` delegating to `bounce/render/env_winter_bus_stop.py`."""
import os
import sys

RENDER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RENDER_DIR not in sys.path:
    sys.path.insert(0, RENDER_DIR)

import env_winter_bus_stop  # noqa: E402


def build(rng, lk):
    return env_winter_bus_stop.build(rng, lk)
