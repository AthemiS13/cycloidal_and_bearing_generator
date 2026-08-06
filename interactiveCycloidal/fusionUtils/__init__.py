"""Fusion command-dialog helpers used by the cycloidal generator."""

import json
import math
import os
import threading
import traceback
import uuid

import adsk.core
import adsk.fusion


# Fusion event objects do not retain their Python handlers. Modern Fusion can
# schedule command creation after run() returns, so this must be module-global.
_handlers = []

# Wait for the user to stop typing before regenerating Fusion preview geometry.
# This is deliberately long enough to enter a multi-digit value comfortably.
PREVIEW_DELAY_SECONDS = 1.25
STATUS_INPUT_ID = '_previewStatus'


def _set_status(inputs, message):
    status = adsk.core.TextBoxCommandInput.cast(
        inputs.itemById(STATUS_INPUT_ID)
    )
    if status:
        status.formattedText = message


class CommandExecuteHandler(adsk.core.CommandEventHandler):
    """Read the dialog values and build the assembly."""

    def __init__(
        self, app, ui, object_class, input_parameters, is_preview=False,
        preview_controller=None,
    ):
        super().__init__()
        self.object_class = object_class
        self.app = app
        self.parameters = input_parameters
        self.ui = ui
        self.is_preview = is_preview
        self.preview_controller = preview_controller

    def notify(self, args):
        try:
            # Fusion also raises executePreview automatically after an input
            # change. Ignore those immediate events; only the debouncer is
            # allowed to authorize one expensive regeneration.
            if self.is_preview and not self.preview_controller.consume_request():
                return

            units_manager = self.app.activeProduct.unitsManager
            inputs = args.firingEvent.sender.commandInputs

            if self.is_preview:
                _set_status(inputs, '<b>Generating preview...</b>')

            for parameter in self.parameters.parameter_list:
                current_input = inputs.itemById(parameter.id)
                advanced_input = inputs.itemById('advancedToleranceSettings')
                use_preset = (
                    parameter.advanced
                    and (not advanced_input or not bool(advanced_input.value))
                )
                if use_preset:
                    value = parameter.preset_value
                elif parameter.kind == 'bool':
                    value = bool(current_input.value)
                else:
                    value = units_manager.evaluateExpression(
                        current_input.expression, parameter.units
                    )
                self.object_class.parameters[parameter.id] = value

            report = self.object_class.build(self.app, self.ui)
            if self.is_preview:
                # Keep preview geometry transactional so Fusion replaces it on
                # the next preview and still performs the final execute on OK.
                args.isValidResult = False
                if report:
                    _set_status(
                        inputs,
                        '<b>Preview updated.</b><br>'
                        + report.replace('&', '&amp;').replace('<', '&lt;')
                        .replace('>', '&gt;').replace('\n', '<br>'),
                    )
                else:
                    _set_status(inputs, '<b>Preview updated.</b>')
            else:
                self.parameters.saveValues(self.object_class.parameters)
                args.isValidResult = True
                if report and self.ui:
                    self.ui.messageBox(report, 'Onshape bearing parameters')
        except Exception as error:
            if self.is_preview:
                _set_status(
                    args.firingEvent.sender.commandInputs,
                    '<b>Preview failed:</b> {}'.format(str(error)),
                )
            elif self.ui:
                self.ui.messageBox('Failed:\n{}'.format(traceback.format_exc()))


class DebouncedPreview:
    """Request Fusion previews on its main thread after typing becomes idle."""

    def __init__(self, app, command, delay=PREVIEW_DELAY_SECONDS):
        self.app = app
        self.command = command
        self.delay = delay
        self.event_id = 'CycloidalDrivePreview-{}'.format(uuid.uuid4().hex)
        self.custom_event = app.registerCustomEvent(self.event_id)
        if not self.custom_event:
            raise RuntimeError('Fusion could not register the preview event.')
        self.timer = None
        self.generation = 0
        self.closed = False
        self.preview_requested = False

    def schedule(self):
        self.generation += 1
        self.preview_requested = False
        _set_status(
            self.command.commandInputs,
            'Waiting {:.2f} s for typing to stop...'.format(self.delay),
        )
        generation = self.generation
        if self.timer:
            self.timer.cancel()
        self.timer = threading.Timer(self.delay, self._fire, (generation,))
        self.timer.daemon = True
        self.timer.start()

    def _fire(self, generation):
        if not self.closed and generation == self.generation:
            self.app.fireCustomEvent(self.event_id, str(generation))

    def execute_if_current(self, generation):
        if self.closed or generation != self.generation:
            return
        self.timer = None
        self.preview_requested = True
        if not self.command.doExecutePreview():
            self.preview_requested = False
            _set_status(
                self.command.commandInputs,
                '<b>Preview failed:</b> Fusion rejected the preview request.',
            )

    def consume_request(self):
        if not self.preview_requested:
            return False
        self.preview_requested = False
        return True

    def close(self):
        self.closed = True
        self.generation += 1
        if self.timer:
            self.timer.cancel()
            self.timer = None
        try:
            self.app.unregisterCustomEvent(self.event_id)
        except Exception:
            pass


class CustomPreviewEventHandler(adsk.core.CustomEventHandler):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller

    def notify(self, args):
        try:
            self.controller.execute_if_current(int(args.additionalInfo))
        except Exception as error:
            _set_status(
                self.controller.command.commandInputs,
                '<b>Preview failed:</b> {}'.format(str(error)),
            )


def _update_input_visibility(inputs, parameters):
    standalone_input = inputs.itemById('standaloneBearingOnly')
    advanced_input = inputs.itemById('advancedToleranceSettings')
    standalone = bool(standalone_input.value) if standalone_input else False
    advanced = bool(advanced_input.value) if advanced_input else False
    integrated_input = inputs.itemById('integratedBearings')
    integrated = bool(integrated_input.value) if integrated_input else False

    for parameter in parameters.parameter_list:
        current_input = inputs.itemById(parameter.id)
        if not current_input:
            continue
        visible = True
        if parameter.mode == 'gearbox':
            visible = not standalone
        elif parameter.mode == 'standalone':
            visible = standalone
        elif parameter.mode == 'integrated':
            visible = not standalone and integrated
        if parameter.advanced and not advanced:
            visible = False
        current_input.isVisible = visible


class InputChangedHandler(adsk.core.InputChangedEventHandler):
    def __init__(self, controller, parameters):
        super().__init__()
        self.controller = controller
        self.parameters = parameters

    def notify(self, args):
        if args.input.id == STATUS_INPUT_ID:
            return
        _update_input_visibility(args.inputs, self.parameters)
        self.controller.schedule()


class CommandDestroyHandler(adsk.core.CommandEventHandler):
    """Release retained event handlers when the command closes."""

    def __init__(self, ui, preview_controller):
        super().__init__()
        self.ui = ui
        self.preview_controller = preview_controller

    def notify(self, args):
        try:
            self.preview_controller.close()
            _handlers.clear()
            adsk.terminate()
        except Exception:
            if self.ui:
                self.ui.messageBox('Failed:\n{}'.format(traceback.format_exc()))


class CommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    """Populate a newly created Fusion command with value inputs."""

    def __init__(self, app, ui, object_class, input_parameters):
        super().__init__()
        self.object_class = object_class
        self.app = app
        self.parameters = input_parameters
        self.ui = ui

    def notify(self, args):
        try:
            command = args.command
            command.isRepeatable = False

            on_execute = CommandExecuteHandler(
                self.app, self.ui, self.object_class, self.parameters
            )
            command.execute.add(on_execute)
            _handlers.append(on_execute)

            preview_controller = DebouncedPreview(self.app, command)

            on_preview = CommandExecuteHandler(
                self.app, self.ui, self.object_class, self.parameters,
                is_preview=True, preview_controller=preview_controller,
            )
            command.executePreview.add(on_preview)
            _handlers.append(on_preview)

            on_custom_preview = CustomPreviewEventHandler(preview_controller)
            preview_controller.custom_event.add(on_custom_preview)
            _handlers.append(on_custom_preview)

            on_input_changed = InputChangedHandler(
                preview_controller, self.parameters
            )
            command.inputChanged.add(on_input_changed)
            _handlers.append(on_input_changed)

            on_destroy = CommandDestroyHandler(self.ui, preview_controller)
            command.destroy.add(on_destroy)
            _handlers.append(on_destroy)

            inputs = command.commandInputs
            for parameter in self.parameters.parameter_list:
                if parameter.kind == 'bool':
                    inputs.addBoolValueInput(
                        parameter.id,
                        parameter.description,
                        True,
                        '',
                        bool(parameter.default_value),
                    )
                else:
                    initial_value = adsk.core.ValueInput.createByReal(
                        parameter.default_value
                    )
                    inputs.addValueInput(
                        parameter.id,
                        parameter.description,
                        parameter.units,
                        initial_value,
                    )

            inputs.addTextBoxCommandInput(
                STATUS_INPUT_ID,
                'Preview status',
                'Waiting for preview...',
                14,
                True,
            )

            _update_input_visibility(inputs, self.parameters)

            # Show an initial model without requiring the user to touch a field.
            preview_controller.schedule()
        except Exception:
            if self.ui:
                self.ui.messageBox('Failed:\n{}'.format(traceback.format_exc()))


class Parameter:
    """Definition of one value input shown in the Fusion command dialog."""

    def __init__(
        self, name, units, description, default_value, kind='value',
        advanced=False, mode='all', preset_value=None,
    ):
        self.id = name
        self.units = units
        self.description = description
        self.default_value = default_value
        self.preset_value = (
            default_value if preset_value is None else preset_value
        )
        self.kind = kind
        self.advanced = advanced
        self.mode = mode


class Parameters:
    """Ordered collection of command input definitions."""

    def __init__(self, storage_path=None):
        self.parameter_list = []
        self.parameter_dict = {}
        self.storage_path = storage_path
        self.saved_values = self._loadValues()

    def _loadValues(self):
        if not self.storage_path or not os.path.isfile(self.storage_path):
            return {}
        try:
            with open(self.storage_path, 'r', encoding='utf-8') as config_file:
                values = json.load(config_file)
            if not isinstance(values, dict):
                return {}
            return {
                key: float(value)
                for key, value in values.items()
                if isinstance(value, (int, float)) and math.isfinite(float(value))
            }
        except (OSError, ValueError, TypeError):
            return {}

    def saveValues(self, values):
        if not self.storage_path:
            return
        try:
            directory = os.path.dirname(self.storage_path)
            if directory:
                os.makedirs(directory, exist_ok=True)
            temporary_path = self.storage_path + '.tmp'
            serializable = {
                key: float(value)
                for key, value in values.items()
                if isinstance(value, (int, float)) and math.isfinite(float(value))
            }
            with open(temporary_path, 'w', encoding='utf-8') as config_file:
                json.dump(serializable, config_file, indent=2, sort_keys=True)
            os.replace(temporary_path, self.storage_path)
            self.saved_values = serializable
        except (OSError, ValueError, TypeError):
            # Preference persistence must never invalidate a valid model.
            pass

    def addParameter(
        self, name, units, description, default_value,
        advanced=False, mode='all',
    ):
        preset_value = default_value
        default_value = self.saved_values.get(name, preset_value)
        parameter = Parameter(
            name, units, description, default_value,
            advanced=advanced, mode=mode, preset_value=preset_value,
        )
        self.parameter_list.append(parameter)
        self.parameter_dict[name] = parameter

    def addBoolParameter(
        self, name, description, default_value,
        advanced=False, mode='all',
    ):
        preset_value = bool(default_value)
        saved_value = self.saved_values.get(name, float(preset_value))
        parameter = Parameter(
            name, '', description, bool(saved_value), kind='bool',
            advanced=advanced, mode=mode, preset_value=preset_value,
        )
        self.parameter_list.append(parameter)
        self.parameter_dict[name] = parameter


def createNewComponent(app):
    """Backward-compatible helper retained for legacy callers."""
    design = adsk.fusion.Design.cast(app.activeProduct)
    return design.rootComponent.occurrences.addNewComponent(
        adsk.core.Matrix3D.create()
    ).component


def run(parameters, command_id, created_object):
    """Register and asynchronously launch the parameter command."""
    global _handlers

    app = adsk.core.Application.get()
    ui = app.userInterface if app else None
    try:
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            ui.messageBox(
                'Open a Fusion Design document, switch to the Design workspace, '
                'and run the script again.'
            )
            return

        # Drop any completed prior invocation before retaining this command's
        # handlers. The list must remain alive after this function returns.
        _handlers.clear()

        command_definitions = ui.commandDefinitions
        command_definition = command_definitions.itemById(command_id)
        if not command_definition:
            command_definition = command_definitions.addButtonDefinition(
                command_id,
                'Create Cycloidal Drive or Bearing',
                'Create a dual-disc cycloidal drive or standalone bearing',
                '',
            )

        on_created = CommandCreatedHandler(
            app, ui, created_object, parameters
        )
        command_definition.commandCreated.add(on_created)
        _handlers.append(on_created)

        # Command execution can now complete asynchronously. Prevent Fusion
        # from terminating this script and releasing the handlers in between.
        adsk.autoTerminate(False)
        if not command_definition.execute():
            raise RuntimeError(
                'Fusion refused to start the cycloidal-drive parameter command.'
            )
    except Exception:
        if ui:
            ui.messageBox('Failed:\n{}'.format(traceback.format_exc()))
        _handlers.clear()
        adsk.terminate()
