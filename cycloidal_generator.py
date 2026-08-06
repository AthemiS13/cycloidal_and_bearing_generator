"""Fusion entry point for the interactive cycloidal-drive assembly generator."""

import importlib

from interactiveCycloidal import fusionUtils
from interactiveCycloidal import geometry
from interactiveCycloidal import cycloidal


def run(context):
    """Reload local modules during development, then show the input dialog."""
    importlib.reload(fusionUtils)
    importlib.reload(geometry)
    importlib.reload(cycloidal)
    cycloidal.run(context)
