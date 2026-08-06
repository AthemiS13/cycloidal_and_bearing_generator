import pathlib
import sys
import types
import unittest


class _Body:
    def __init__(self, kind):
        self.kind = kind
        self.name = ''


class _Manager:
    def __init__(self):
        self.sphere_count = 0
        self.boolean_count = 0

    def createCylinderOrCone(self, *args):
        return _Body('cylinder')

    def createTorus(self, *args):
        return _Body('torus')

    def createSphere(self, *args):
        self.sphere_count += 1
        return _Body('sphere-tool')

    def createBox(self, *args):
        return _Body('box-tool')

    def booleanOperation(self, target, tool, operation):
        self.boolean_count += 1
        return True


_MANAGER = _Manager()


class _Factory:
    @staticmethod
    def create(*args):
        return args


class _BaseFeature:
    def __init__(self):
        self.name = ''

    def startEdit(self):
        return True

    def finishEdit(self):
        pass


class _BaseFeatures:
    @staticmethod
    def add():
        return _BaseFeature()


class _Bodies:
    def __init__(self):
        self.items = []

    def add(self, body, base_feature):
        self.items.append(body)
        return body


class _Component:
    def __init__(self):
        self.name = ''
        self.features = types.SimpleNamespace(baseFeatures=_BaseFeatures())
        self.bRepBodies = _Bodies()


class _Occurrences:
    def __init__(self):
        self.components = []

    def addNewComponent(self, transform):
        component = _Component()
        self.components.append(component)
        return types.SimpleNamespace(component=component)


core = types.ModuleType('adsk.core')
core.Point3D = _Factory
core.Vector3D = _Factory
core.Matrix3D = _Factory
core.OrientedBoundingBox3D = _Factory
for _name in (
    'CommandEventHandler', 'CustomEventHandler', 'InputChangedEventHandler',
    'CommandCreatedEventHandler',
):
    setattr(core, _name, type(_name, (), {'__init__': lambda self: None}))
core.TextBoxCommandInput = type(
    'TextBoxCommandInput', (), {'cast': staticmethod(lambda value: value)}
)
core.Application = type(
    'Application', (), {'get': staticmethod(lambda: None)}
)
core.ValueInput = type(
    'ValueInput', (), {'createByReal': staticmethod(lambda value: value)}
)

fusion = types.ModuleType('adsk.fusion')
fusion.BooleanTypes = types.SimpleNamespace(
    DifferenceBooleanType='difference', UnionBooleanType='union'
)
fusion.TemporaryBRepManager = type(
    'TemporaryBRepManager', (), {'get': staticmethod(lambda: _MANAGER)}
)

fusion.Design = type(
    'Design', (), {'cast': staticmethod(lambda value: value)}
)

adsk = types.ModuleType('adsk')
adsk.core = core
adsk.fusion = fusion
sys.modules.setdefault('adsk', adsk)
sys.modules.setdefault('adsk.core', core)
sys.modules.setdefault('adsk.fusion', fusion)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / 'interactiveCycloidal'))

import bearing
import bearing_geometry


def _values():
    return {
        'bearingBallDiameter': 0.595,
        'bearingBallCount': 12.0,
        'bearingRaceClearance': 0.020,
        'bearingRaceSeparation': 0.200,
        'bearingAxialWallThickness': 0.080,
        'bearingCageBallClearance': 0.025,
        'bearingCageRaceClearance': 0.030,
        'bearingCageSplitWidth': 0.100,
        'bearingCageSlotOffset': 0.200,
        'bearingShoulderThickness': 0.040,
        'bearingShoulderWidth': 0.100,
        'bearingAxialClearance': 0.010,
        'standaloneBearingBoreDiameter': 1.500,
        'standaloneBearingPitchDiameter': 4.000,
        'standaloneBearingOuterDiameter': 5.000,
        'standaloneBearingWidth': 0.800,
        'standaloneBearingMinimumRaceWall': 0.100,
        'camWallThickness': 0.300,
    }


class BearingBuilderTests(unittest.TestCase):
    def setUp(self):
        _MANAGER.sphere_count = 0
        _MANAGER.boolean_count = 0

    def test_standalone_persists_exactly_three_parts_and_no_ball_bodies(self):
        parent = types.SimpleNamespace(occurrences=_Occurrences())
        dimensions = bearing_geometry.derive_standalone(_values())
        bearing.create_standalone(parent, dimensions)

        self.assertEqual(len(parent.occurrences.components), 3)
        self.assertEqual(
            [component.name for component in parent.occurrences.components],
            [
                'Standalone bearing - inner race',
                'Standalone bearing - outer race',
                'Standalone bearing - separator cage',
            ],
        )
        persisted_names = [
            body.name
            for component in parent.occurrences.components
            for body in component.bRepBodies.items
        ]
        self.assertEqual(len(persisted_names), 3)
        self.assertFalse(any('ball' in name.lower() for name in persisted_names))
        self.assertEqual(_MANAGER.sphere_count, 12)

    def test_integrated_persists_sleeve_two_outer_races_and_two_cages(self):
        parent = types.SimpleNamespace(occurrences=_Occurrences())
        dimensions = bearing_geometry.derive_integrated(
            _values(),
            eccentricity=0.08,
            shaft_bore_radius=1.415,
            disc_width=1.0,
            disc_gap=0.10,
        )
        bearing.create_integrated(
            parent,
            dimensions,
            eccentricity=0.08,
            disc_thickness=1.0,
            disc_gap=0.10,
            stack_height=2.10,
        )

        self.assertEqual(len(parent.occurrences.components), 5)
        self.assertEqual(_MANAGER.sphere_count, 24)
        self.assertEqual(
            sum(len(component.bRepBodies.items)
                for component in parent.occurrences.components),
            5,
        )


if __name__ == '__main__':
    unittest.main()