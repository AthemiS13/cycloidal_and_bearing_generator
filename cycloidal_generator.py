"""Fusion entry point for the interactive cycloidal-drive assembly generator."""

import importlib

from interactiveCycloidal import bearing
from interactiveCycloidal import bearing_geometry
from interactiveCycloidal import fusionUtils
from interactiveCycloidal import geometry
from interactiveCycloidal import cycloidal


def run(context):
    """Reload every local module, then show the input dialog."""
    # Fusion keeps the Python process alive between script runs. Reload the
    # bearing modules explicitly so installing an update cannot leave V6
    # geometry cached behind the V7 command dialog.
    importlib.reload(fusionUtils)
    importlib.reload(bearing_geometry)
    importlib.reload(bearing)
    importlib.reload(geometry)
    importlib.reload(cycloidal)
    cycloidal.run(context)