"""Folder-matched Fusion entry point with visible error reporting."""

import importlib
import os
import sys
import traceback

import adsk.core


def run(context):
    app = adsk.core.Application.get()
    ui = app.userInterface if app else None
    try:
        script_directory = os.path.dirname(os.path.abspath(__file__))
        if script_directory not in sys.path:
            sys.path.insert(0, script_directory)

        from interactiveCycloidal import bearing
        from interactiveCycloidal import bearing_geometry
        from interactiveCycloidal import fusionUtils
        from interactiveCycloidal import geometry
        from interactiveCycloidal import cycloidal

        # Fusion keeps one Python process alive and caches imported modules.
        # Reload the edited source so rerunning never executes a stale version.
        importlib.reload(bearing_geometry)
        importlib.reload(bearing)
        importlib.reload(fusionUtils)
        importlib.reload(geometry)
        importlib.reload(cycloidal)
        cycloidal.run(context)
    except Exception:
        if ui:
            ui.messageBox(
                'Cycloidal generator failed before opening its dialog:\n\n{}'.format(
                    traceback.format_exc()
                )
            )
