import json
import pathlib
import sys
import tempfile
import types
import unittest


class _Handler:
    def __init__(self):
        pass


class _Cast:
    @staticmethod
    def cast(value):
        return value


core = types.ModuleType('adsk.core')
for name in (
    'CommandEventHandler', 'CustomEventHandler', 'InputChangedEventHandler',
    'CommandCreatedEventHandler',
):
    setattr(core, name, _Handler)
core.TextBoxCommandInput = _Cast
core.Application = type('Application', (), {'get': staticmethod(lambda: None)})
core.Matrix3D = type(
    'Matrix3D', (), {'create': staticmethod(lambda: object())}
)
core.ValueInput = type(
    'ValueInput', (), {'createByReal': staticmethod(lambda value: value)}
)

fusion = types.ModuleType('adsk.fusion')
fusion.Design = _Cast

adsk = types.ModuleType('adsk')
adsk.core = core
adsk.fusion = fusion
sys.modules.setdefault('adsk', adsk)
sys.modules.setdefault('adsk.core', core)
sys.modules.setdefault('adsk.fusion', fusion)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / 'interactiveCycloidal'))

import fusionUtils


class _Input:
    def __init__(self, value=False, expression='0'):
        self.value = value
        self.expression = expression
        self.isVisible = True


class _Inputs:
    def __init__(self, values):
        self.values = values

    def itemById(self, input_id):
        return self.values.get(input_id)


class _Units:
    @staticmethod
    def evaluateExpression(expression, units):
        return float(expression)


class _Created:
    def __init__(self):
        self.parameters = {}
        self.build_count = 0

    def build(self, app, ui):
        self.build_count += 1


class FusionUtilsParameterTests(unittest.TestCase):
    def test_hidden_advanced_value_uses_fdm_preset_not_old_saved_value(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = pathlib.Path(directory) / 'last_config.json'
            storage.write_text(
                json.dumps({'bearingRaceClearance': 0.001}),
                encoding='utf-8',
            )
            parameters = fusionUtils.Parameters(str(storage))
            parameters.addBoolParameter(
                'advancedToleranceSettings', 'Advanced', False
            )
            parameters.addParameter(
                'bearingRaceClearance', 'mm', 'Race clearance', 0.020,
                advanced=True,
            )

            self.assertAlmostEqual(
                parameters.parameter_dict['bearingRaceClearance'].default_value,
                0.001,
            )
            self.assertAlmostEqual(
                parameters.parameter_dict['bearingRaceClearance'].preset_value,
                0.020,
            )

            inputs = _Inputs({
                'advancedToleranceSettings': _Input(False),
                'bearingRaceClearance': _Input(expression='0.001'),
            })
            command = types.SimpleNamespace(commandInputs=inputs)
            args = types.SimpleNamespace(
                firingEvent=types.SimpleNamespace(sender=command),
                isValidResult=False,
            )
            app = types.SimpleNamespace(
                activeProduct=types.SimpleNamespace(unitsManager=_Units())
            )
            created = _Created()
            fusionUtils.CommandExecuteHandler(
                app, None, created, parameters
            ).notify(args)

            self.assertAlmostEqual(
                created.parameters['bearingRaceClearance'], 0.020
            )
            self.assertEqual(created.build_count, 1)
            self.assertTrue(args.isValidResult)

    def test_visibility_switches_between_simple_modes(self):
        parameters = fusionUtils.Parameters()
        parameters.addBoolParameter(
            'standaloneBearingOnly', 'Standalone', False
        )
        parameters.addBoolParameter(
            'advancedToleranceSettings', 'Advanced', False
        )
        parameters.addBoolParameter(
            'integratedBearings', 'Integrated', True, mode='gearbox'
        )
        parameters.addParameter(
            'gearboxValue', 'mm', 'Gearbox', 1.0, mode='gearbox'
        )
        parameters.addParameter(
            'standaloneValue', 'mm', 'Standalone', 1.0,
            mode='standalone',
        )
        parameters.addParameter(
            'advancedValue', 'mm', 'Advanced', 0.02,
            advanced=True,
        )
        inputs = _Inputs({
            parameter.id: _Input(parameter.default_value)
            for parameter in parameters.parameter_list
        })

        fusionUtils._update_input_visibility(inputs, parameters)
        self.assertTrue(inputs.itemById('gearboxValue').isVisible)
        self.assertFalse(inputs.itemById('standaloneValue').isVisible)
        self.assertFalse(inputs.itemById('advancedValue').isVisible)

        inputs.itemById('standaloneBearingOnly').value = True
        inputs.itemById('advancedToleranceSettings').value = True
        fusionUtils._update_input_visibility(inputs, parameters)
        self.assertFalse(inputs.itemById('gearboxValue').isVisible)
        self.assertTrue(inputs.itemById('standaloneValue').isVisible)
        self.assertTrue(inputs.itemById('advancedValue').isVisible)


if __name__ == '__main__':
    unittest.main()